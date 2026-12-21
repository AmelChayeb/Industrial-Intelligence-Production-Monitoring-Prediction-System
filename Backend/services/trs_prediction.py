from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql.elements import ColumnElement

from database import db
import models



MIN_ROWS_RF       = 90   # ~3 months
MIN_ROWS_BASELINE = 14   # ~2 weeks

#range outside this is bad data
TRS_RATIO_BOUNDS = (0.0, 1.5)

# 200 trees = stable confidence interval via tree variance
RF_PARAMS: dict[str, Any] = dict(
    n_estimators  = 200,
    max_depth     = 8,
    min_samples_leaf = 5,
    random_state  = 42,
    n_jobs        = -1,
)

TEST_DAYS = 30
PC_LINES  = ["CC1", "CC2", "PC1", "PC2", "PC3", "PC4", "PL2", "PL3"]
EMP_LINES = [
    "ECC1", "ECC3",
    "EPC1", "EPC2", "EPC3", "EPC4", "EPC5", "EPC6", "EPC7", "EPC8", "EPC9",
    "EPL2", "EPL3", "EPL4", "EPL5",
]
PS_LINES  = ["Lasagne", "Hlallem", "Nouasser 1", "Nouasser 2",
             "STORCI Cannelonni", "STORCI Tag"]

#EMP/PS only have trs_jour
FEATURES_PC = [
    "trs_lag1", "trs_lag2", "trs_lag3", "trs_lag7",
    "trs_roll7_mean", "trs_roll7_std",
    "arret_cur_lag1", "arret_prev_lag1", "temps_arret_lag1",
    "dow", "dom", "woy",
]
FEATURES_SIMPLE = [
    "trs_lag1", "trs_lag2", "trs_lag3", "trs_lag7",
    "trs_roll7_mean", "trs_roll7_std",
    "dow", "dom", "woy",
]

def _criterion(expr: Any) -> ColumnElement[bool]:
    return cast(ColumnElement[bool], expr)
def _order_key(expr: Any) -> Any:
    return expr


# Data fetching load trs for each departmnt
def _fetch_pc(ligne_code: str) -> tuple[pd.DataFrame, int | None]:
    ligne = models.ProductionLine.query.filter(
        _criterion(models.ProductionLine.code == ligne_code)
    ).first()
    if not ligne:
        return pd.DataFrame(), None

    rows = [
        {
            "date":                  r.date,
            "trs_jour":              r.trs_jour,
            "temps_arret":           r.temps_arret,
            "arrets_curative_jour":  r.arrets_curative_jour,
            "arrets_preventif_jour": r.arrets_preventif_jour,
        }
        for r in (
            models.TRSRecord.query
            .filter(_criterion(models.TRSRecord.ligne_id == ligne.id))
            .order_by(_order_key(models.TRSRecord.date))
            .all()
        )
    ]
    return pd.DataFrame(rows), ligne.id


def _fetch_emp(ligne_code: str) -> tuple[pd.DataFrame, int | None]:
    rows = [
        {"date": r.date, "trs_jour": r.trs_jour}
        for r in (
            models.EmpTRSRecord.query
            .filter(_criterion(models.EmpTRSRecord.ligne == ligne_code))
            .order_by(models.EmpTRSRecord.date)
            .all()
        )
    ]
    ligne = models.ProductionLine.query.filter(
        _criterion(models.ProductionLine.code == ligne_code)
    ).first()
    return pd.DataFrame(rows), (ligne.id if ligne else None)


def _fetch_ps(ligne_code: str) -> tuple[pd.DataFrame, int | None]:
    rows = [
        {"date": r.date, "trs_jour": r.trs_jour}
        for r in (
            models.PatesSpecialesTrsJourProd.query
            .filter(_criterion(models.PatesSpecialesTrsJourProd.ligne == ligne_code))
            .order_by(models.PatesSpecialesTrsJourProd.date)
            .all()
        )
    ]
    ligne = models.ProductionLine.query.filter(
        _criterion(models.ProductionLine.code == ligne_code)
    ).first()
    return pd.DataFrame(rows), (ligne.id if ligne else None)

#prepare ml
def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])   # convert dates to a consistent date format
    df = df.sort_values("date").reset_index(drop=True)

    #Get TRS from previous days
    df["trs_lag1"] = df["trs_jour"].shift(1)
    df["trs_lag2"] = df["trs_jour"].shift(2)
    df["trs_lag3"] = df["trs_jour"].shift(3)
    df["trs_lag7"] = df["trs_jour"].shift(7)

    # Calculate the average TRS and variation over the previous 7 days
    df["trs_roll7_mean"] = df["trs_jour"].shift(1).rolling(7).mean()
    df["trs_roll7_std"]  = df["trs_jour"].shift(1).rolling(7).std()

    # Maintenance signals for pates std
    if "arrets_curative_jour" in df.columns:
        df["arret_cur_lag1"]   = df["arrets_curative_jour"].fillna(0).shift(1)
    if "arrets_preventif_jour" in df.columns:
        df["arret_prev_lag1"]  = df["arrets_preventif_jour"].fillna(0).shift(1)
    if "temps_arret" in df.columns:
        df["temps_arret_lag1"] = df["temps_arret"].fillna(0).shift(1)

    # Calendar infos
    df["dow"] = df["date"].dt.dayofweek
    df["dom"] = df["date"].dt.day
    df["woy"] = df["date"].dt.isocalendar().week.astype(int)

    return df


# RandomForest training

def _train_rf(
    df: pd.DataFrame,
    feature_cols: list[str],
) -> tuple[RandomForestRegressor, float | None, list[str]]:
    # Drop rows where we don't have the target
    df_clean = df.dropna(subset=["trs_jour", "trs_lag1", "trs_roll7_mean"])

    # Only use feature columns
    used = [c for c in feature_cols if c in df_clean.columns]

    X = df_clean[used].fillna(0)
    y = df_clean["trs_jour"]

    # Train / test split
    split    = max(0, len(X) - TEST_DAYS)
    X_train  = X.iloc[:split]
    X_test   = X.iloc[split:]
    y_train  = y.iloc[:split]
    y_test   = y.iloc[split:]
 # Create the Random Forest model.
    model = RandomForestRegressor(**RF_PARAMS)
#train model using data historical
    model.fit(X_train.to_numpy(), y_train.to_numpy())

    #calculate model errors
    mae_test = None
    if len(X_test) >= 5:
        mae_test = float(np.mean(np.abs(model.predict(X_test.to_numpy()) - y_test.to_numpy())))

    return model, mae_test, used


#Confidence interval from tree variance

def _ci_from_trees(
    model: RandomForestRegressor,
    X_pred: pd.DataFrame,
) -> tuple[float, float, float]:
    # Get the prediction from every tree in the Random Forest.
    votes = np.array([tree.predict(X_pred.values)[0] for tree in model.estimators_])
    return float(np.mean(votes)), float(np.percentile(votes, 10)), float(np.percentile(votes, 90))


#DOW baseline for MIN_ROWS_RF data

def _baseline_dow(
    df: pd.DataFrame,
    next_date: date,
) -> tuple[float, float | None, float | None]:
# Predict tomorrow using the historical average
    df = df.copy()
    df["dow"] = pd.to_datetime(df["date"]).dt.dayofweek
    group = df[df["dow"] == next_date.weekday()]["trs_jour"].dropna()
#calcul avg and variation
    if len(group) >= 2:
        pred    = float(group.mean())
        std     = float(group.std())
        return pred, float(max(0.0, pred - std)), float(min(1.0, pred + std))

    return float(df["trs_jour"].dropna().mean()), None, None



def _upsert(row: dict) -> None:
    """Insert or update one prediction row"""
    table = cast(Any, models.TrsPrediction).__table__

    stmt = pg_insert(table).values(**row)
    stmt = stmt.on_conflict_do_update(
        index_elements=["departement", "ligne_code", "prediction_date"],
        set_={
            "predicted_trs_jour": stmt.excluded.predicted_trs_jour,
            "ci_low":             stmt.excluded.ci_low,
            "ci_high":            stmt.excluded.ci_high,
            "model_type":         stmt.excluded.model_type,
            "mae_test":           stmt.excluded.mae_test,
            "model_run_at":       stmt.excluded.model_run_at,
        },
    )
    db.session.execute(stmt)


def _predict_line(
    ligne_code:   str,
    ligne_id:     int | None,
    departement:  str,
    df:           pd.DataFrame,
    feature_cols: list[str],
) -> dict | None:

    df = df.dropna(subset=["trs_jour"])
    lo, hi = TRS_RATIO_BOUNDS
    df = df[df["trs_jour"].between(lo, hi)]

    if len(df) < MIN_ROWS_BASELINE:
        print(f"  [{departement}] {ligne_code} — skipped (only {len(df)} rows)")
        return None

    last_date = pd.to_datetime(df["date"].max()).date()
    next_date = last_date + timedelta(days=1)    # J+1
    now       = pd.Timestamp.utcnow()

    if len(df) >= MIN_ROWS_RF:
        #fake row for tomorrow
        fake = pd.DataFrame([{"date": pd.Timestamp(next_date), "trs_jour": np.nan}])
        df_ext   = pd.concat([df, fake], ignore_index=True)
        df_feats = _build_features(df_ext)

        df_train = df_feats.iloc[:-1]            # all except the fake tomorrow
        model, mae_test, used = _train_rf(df_train, feature_cols)

        X_pred = df_feats.iloc[[-1]][used].fillna(0)
        pred, ci_low, ci_high = _ci_from_trees(model, X_pred)

        model_type = "random_forest"
        print(
            f"  [{departement}] {ligne_code} — "
            f"RF  pred={pred*100:.1f}%  "
            f"CI=[{ci_low*100:.1f}%–{ci_high*100:.1f}%]  "
            f"MAE={f'{mae_test*100:.2f}%' if mae_test else 'n/a'}  "
            f"({len(df)} rows)"
        )

    else:
        pred, ci_low, ci_high = _baseline_dow(df, next_date)
        mae_test   = None
        model_type = "baseline_dow"
        print(
            f"  [{departement}] {ligne_code} — "
            f"DOW pred={pred*100:.1f}%  "
            f"({len(df)} rows — RF needs {MIN_ROWS_RF})"
        )

    return {
        "ligne_id":           ligne_id,
        "ligne_code":         ligne_code,
        "departement":        departement,
        "prediction_date":    next_date,
        "predicted_trs_jour": round(float(pred),    4),
        "ci_low":             round(float(ci_low),  4) if ci_low  is not None else None,
        "ci_high":            round(float(ci_high), 4) if ci_high is not None else None,
        "model_type":         model_type,
        "mae_test":           round(float(mae_test), 4) if mae_test is not None else None,
        "model_run_at":       now,
    }


def run_trs_prediction(departements: list[str] | None = None) -> dict:
    if departements is None:
        departements = ["PC", "EMP", "PS"]

    # Map department code to lines
    dept_config: dict[str, tuple] = {
        "PC":  (PC_LINES,  _fetch_pc,  FEATURES_PC),
        "EMP": (EMP_LINES, _fetch_emp, FEATURES_SIMPLE),
        "PS":  (PS_LINES,  _fetch_ps,  FEATURES_SIMPLE),
    }

    summary: dict[str, dict] = {}

    for dept in departements:
        if dept not in dept_config:
            continue

        lines, fetch_fn, feature_cols = dept_config[dept]
        print(f"\n--- TRS Prediction : {dept} ({len(lines)} lignes) ---")

        predicted  = 0
        skipped    = 0
        mae_list: list[float] = []

        for ligne_code in lines:
            df, ligne_id = fetch_fn(ligne_code)

            if df.empty:
                print(f"  [{dept}] {ligne_code} — no data in DB")
                skipped += 1
                continue

            result = _predict_line(ligne_code, ligne_id, dept, df, feature_cols)

            if result is None:
                skipped += 1
                continue

            _upsert(result)
            predicted += 1

            if result["mae_test"] is not None:
                mae_list.append(result["mae_test"])

        db.session.commit()

        summary[dept] = {
            "lines_predicted": predicted,
            "lines_skipped":   skipped,
            "avg_mae":         round(float(np.mean(mae_list)), 4) if mae_list else None,
        }

    return summary
