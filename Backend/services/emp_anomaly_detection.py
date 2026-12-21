from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql.elements import ColumnElement

from database import db
from models import AnomalyScore, DataQualityNote, ProductionLine


def _criterion(expression: Any) -> ColumnElement[bool]:
    return cast(ColumnElement[bool], expression)


EMP_MACHINE_CODES = [
    "ECC1", "ECC3",
    "EPC1", "EPC2", "EPC3", "EPC4", "EPC5", "EPC6", "EPC7", "EPC8", "EPC9",
    "EPL2", "EPL3", "EPL4", "EPL5",
]

FEATURE_COLUMNS = ["trs_jour", "quantite_produite", "temps_utile"]

ISOLATION_FOREST_PARAMS: dict[str, Any] = dict(n_estimators=200, contamination="auto", random_state=42)
MIN_ROWS_TO_TRAIN = 30
HISTORY_WINDOW_DAYS = 180
Z_SCORE_REASON_THRESHOLD = 1.5
SEVERITY_PERCENTILES = {"critical": 0.05, "warning": 0.15}
DEPARTEMENT = "empaquetage"

# All three features are "bad when low"
REASON_LABELS: dict[str, tuple[str, int]] = {
    "trs_jour":          ("TRS chute anormale",         -1),
    "quantite_produite": ("Production faible anormale", -1),
    "temps_utile":       ("Temps utile anormal",        -1),
}


def fetch_ligne_history(ligne_code: str) -> pd.DataFrame:
    cutoff = date.today() - timedelta(days=HISTORY_WINDOW_DAYS)
    rows = db.session.execute(
        text(
            "SELECT date, trs_jour, quantite_produite, temps_utile "
            "FROM emp_trs_records WHERE ligne = :code AND date >= :cutoff ORDER BY date ASC"
        ),
        {"code": ligne_code, "cutoff": cutoff},
    ).fetchall()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows, columns=["date", "trs_jour", "quantite_produite", "temps_utile"])


def impute_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["trs_jour"]).copy()
    df["quantite_produite"] = df["quantite_produite"].fillna(0.0)
    df["temps_utile"] = df["temps_utile"].fillna(0.0)
    return df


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


def tag_reason(
    row: pd.Series,
    baseline_mean: dict[str, float],
    baseline_std: dict[str, float],
) -> tuple[str, dict[str, float]]:
    z_scores: dict[str, float] = {}
    flagged: list[tuple[str, float]] = []
    for col, (label, bad_direction) in REASON_LABELS.items():
        mean = baseline_mean.get(col, 0.0)
        std = baseline_std.get(col, 0.0)
        z = 0.0 if std == 0 else (float(row[col]) - mean) / std
        z_scores[col] = z
        if bad_direction < 0 and z <= -Z_SCORE_REASON_THRESHOLD:
            flagged.append((label, abs(z)))
        elif bad_direction > 0 and z >= Z_SCORE_REASON_THRESHOLD:
            flagged.append((label, abs(z)))
    flagged.sort(key=lambda item: item[1], reverse=True)
    return ", ".join(label for label, _ in flagged), z_scores


def bucket_severity(score: float, all_scores: list[float]) -> str:
    n = len(all_scores)
    if n == 0:
        return "normal"
    percentile = sum(1 for s in all_scores if s <= score) / n
    if percentile <= SEVERITY_PERCENTILES["critical"]:
        return "critical"
    if percentile <= SEVERITY_PERCENTILES["warning"]:
        return "warning"
    return "normal"


def _upsert_anomaly_score(payload: dict[str, Any]) -> None:
    table = cast(Any, AnomalyScore).__table__
    stmt = pg_insert(table).values(**payload)
    update_cols = {k: v for k, v in payload.items() if k not in {"ligne_id", "date"}}
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.ligne_id, table.c.date],
        set_=update_cols,
    )
    db.session.execute(stmt)


def run_emp_anomaly_detection(machine_codes: list[str] | None = None) -> dict[str, Any]:
    """Top-level entry point for Empaquetage ML anomaly detection.
    Writes to ai_anomaly_scores with departement='empaquetage'. Idempotent."""
    codes = machine_codes or EMP_MACHINE_CODES
    summary: dict[str, Any] = {}

    for code in codes:
        line = ProductionLine.query.filter_by(code=code).first()
        if line is None:
            db.session.add(DataQualityNote(
                source="emp_anomaly_detection",
                note_type="unknown_ligne_code",
                detail=f"ligne_code={code!r} not found in lignes table — run _seed_phase2_machines()",
            ))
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
            reason, _ = tag_reason(row, baseline_mean, baseline_std)
            severity = bucket_severity(float(row["score"]), all_scores)
            is_anomaly = bool(row["is_anomaly"])
            if is_anomaly:
                anomalies_found += 1

            _upsert_anomaly_score({
                "ligne_id":              line.id,
                "date":                  row["date"],
                "trs_jour":              float(row["trs_jour"]),
                "temps_arret":           None,
                "arrets_curative_jour":  None,
                "arrets_preventif_jour": None,
                "trs_jour_baseline_mean": trs_baseline_mean,
                "score":                 float(row["score"]),
                "is_anomaly":            is_anomaly,
                "severity":              severity,
                "reason":                reason or None,
                "departement":           DEPARTEMENT,
            })

        summary[code] = {"rows_scored": int(len(scored)), "anomalies_found": anomalies_found}

    db.session.commit()
    return summary
