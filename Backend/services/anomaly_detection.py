from __future__ import annotations

from datetime import date as dt_date, timedelta
from typing import Any, cast

import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import asc
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql.elements import ColumnElement

from database import db
from models import AnomalyScore, DataQualityNote, ProductionLine, TRSRecord

HISTORY_WINDOW_DAYS = 180

# Check if the SQL filter is valid
def _criterion(expression: Any) -> ColumnElement[bool]:
    return cast(ColumnElement[bool], expression)


PC_MACHINE_CODES = ["CC1", "CC2", "PC1", "PC2", "PC3", "PC4", "PL2", "PL3"]

FEATURE_COLUMNS = ["trs_jour", "temps_arret", "arrets_curative_jour", "arrets_preventif_jour"]

ISOLATION_FOREST_PARAMS: dict[str, Any] = dict(n_estimators=200, contamination="auto", random_state=42)
MIN_ROWS_TO_TRAIN = 30
Z_SCORE_REASON_THRESHOLD = 1.5
SEVERITY_PERCENTILES = {"critical": 0.05, "warning": 0.15}  # -5%
REASON_LABELS: dict[str, tuple[str, int]] = {
    "trs_jour": ("TRS chute anormale", -1),
    "temps_arret": ("temps d'arret anormal", 1),
    "arrets_curative_jour": ("arret curatif anormal", 1),
    "arrets_preventif_jour": ("arret preventif anormal", 1),
}

# Get the last 180 days of data for one line
def fetch_ligne_history(ligne_code: str) -> pd.DataFrame:
    line = ProductionLine.query.filter_by(code=ligne_code).first()
    if line is None:
        return pd.DataFrame()

    cutoff = dt_date.today() - timedelta(days=HISTORY_WINDOW_DAYS)
    rows = (
        TRSRecord.query.filter(_criterion(TRSRecord.ligne_id == line.id))
        .filter(_criterion(TRSRecord.date >= cutoff))
        .order_by(asc(cast(Any, TRSRecord.date)))
        .all()
    )
    records = [
        {
            "date": row.date,
            "trs_jour": row.trs_jour,
            "temps_arret": row.temps_arret,
            "arrets_curative_jour": row.arrets_curative_jour,
            "arrets_preventif_jour": row.arrets_preventif_jour,
        }
        for row in rows
    ]
    return pd.DataFrame.from_records(records)

# Clean missing values from the data
def impute_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["trs_jour", "temps_arret"]).copy()
    df["arrets_curative_jour"] = df["arrets_curative_jour"].fillna(0.0)
    df["arrets_preventif_jour"] = df["arrets_preventif_jour"].fillna(0.0)
    return df

# Train the model and find anomalies for one line
def train_and_score_ligne(ligne_code: str) -> pd.DataFrame | None:
    raw = fetch_ligne_history(ligne_code)
    if raw.empty:
        return None

    df = impute_features(raw)
    if len(df) < MIN_ROWS_TO_TRAIN:
        return None

    features = df[FEATURE_COLUMNS].to_numpy()
    model = IsolationForest(**ISOLATION_FOREST_PARAMS)
    model.fit(features)

    df = df.copy()
    df["score"] = model.decision_function(features)
    df["is_anomaly"] = model.predict(features) == -1

    df.attrs["baseline_mean"] = {col: float(df[col].mean()) for col in FEATURE_COLUMNS}
    df.attrs["baseline_std"] = {col: float(df[col].std(ddof=0)) for col in FEATURE_COLUMNS}
    return df

# Find the possible reason for an anomaly
def tag_reason(row: pd.Series, baseline_mean: dict[str, float], baseline_std: dict[str, float]) -> tuple[str, dict[str, float]]:
    z_scores: dict[str, float] = {}
    flagged: list[tuple[str, float]] = []

    for col, (label, bad_direction) in REASON_LABELS.items():
        mean = baseline_mean.get(col, 0.0)
        std = baseline_std.get(col, 0.0)
        value = float(row[col])
        z = 0.0 if std == 0 else (value - mean) / std
        z_scores[col] = z

        if bad_direction < 0 and z <= -Z_SCORE_REASON_THRESHOLD:
            flagged.append((label, abs(z)))
        elif bad_direction > 0 and z >= Z_SCORE_REASON_THRESHOLD:
            flagged.append((label, abs(z)))

    flagged.sort(key=lambda item: item[1], reverse=True)
    reason = ", ".join(label for label, _z in flagged)
    return reason, z_scores

# Give the anomaly a severity level
def bucket_severity(score: float, all_scores: list[float]) -> str:
    n = len(all_scores)
    if n == 0:
        return "normal"
    rank = sum(1 for s in all_scores if s <= score)
    percentile = rank / n
    if percentile <= SEVERITY_PERCENTILES["critical"]:
        return "critical"
    if percentile <= SEVERITY_PERCENTILES["warning"]:
        return "warning"
    return "normal"

# Save or update an anomaly in the database
def _upsert_anomaly_score(payload: dict[str, Any]) -> None:
    table = cast(Any, AnomalyScore).__table__
    stmt = pg_insert(table).values(**payload)
    update_cols = {key: value for key, value in payload.items() if key not in {"ligne_id", "date"}}
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.ligne_id, table.c.date],
        set_=update_cols,
    )
    db.session.execute(stmt)

# Run anomaly detection for all production lines
def run_anomaly_detection(machine_codes: list[str] | None = None) -> dict[str, Any]:
    codes = machine_codes or PC_MACHINE_CODES
    summary: dict[str, Any] = {}

    for code in codes:
        line = ProductionLine.query.filter_by(code=code).first()
        if line is None:
            db.session.add(
                DataQualityNote(
                    source="anomaly_detection",
                    note_type="unknown_ligne_code",
                    detail=f"ligne_code={code!r} not found in lignes table, skipped",
                )
            )
            summary[code] = {"rows_scored": 0, "anomalies_found": 0, "skipped_reason": "unknown_ligne_code"}
            continue

        scored = train_and_score_ligne(code)
        if scored is None:
            summary[code] = {"rows_scored": 0, "anomalies_found": 0, "skipped_reason": "insufficient_history"}
            continue

        baseline_mean = scored.attrs["baseline_mean"]
        baseline_std = scored.attrs["baseline_std"]
        all_scores = scored["score"].tolist()
        trs_baseline_mean = baseline_mean["trs_jour"]

        anomalies_found = 0
        for _, row in scored.iterrows():
            reason, _z_scores = tag_reason(row, baseline_mean, baseline_std)
            severity = bucket_severity(float(row["score"]), all_scores)
            is_anomaly = bool(row["is_anomaly"])
            if is_anomaly:
                anomalies_found += 1

            _upsert_anomaly_score(
                {
                    "ligne_id": line.id,
                    "date": row["date"],
                    "trs_jour": float(row["trs_jour"]),
                    "temps_arret": float(row["temps_arret"]),
                    "arrets_curative_jour": float(row["arrets_curative_jour"]),
                    "arrets_preventif_jour": float(row["arrets_preventif_jour"]),
                    "trs_jour_baseline_mean": trs_baseline_mean,
                    "score": float(row["score"]),
                    "is_anomaly": is_anomaly,
                    "severity": severity,
                    "reason": reason or None,
                    "departement": "pates_standards",
                }
            )

        summary[code] = {"rows_scored": int(len(scored)), "anomalies_found": anomalies_found}

    db.session.commit()
    return summary
