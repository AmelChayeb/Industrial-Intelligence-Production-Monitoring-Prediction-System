from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy.sql.elements import ColumnElement
from database import db
from models import DailyAggregate, TRSObjectif, TRSRecord


DAILY = cast(Any, DailyAggregate).__table__.c
OBJECTIF = cast(Any, TRSObjectif).__table__.c
TRS = cast(Any, TRSRecord).__table__.c
# db columns
ARRET_COLUMNS = [
    TRS["arret_curatif"],
    TRS["arret_preventif"],
    TRS["arret_programme"],
    TRS["arret_manque_semoule"],
    TRS["arret_manque_silos"],
    TRS["arret_chang_format"],
    TRS["arret_affutage"],
    TRS["arret_reg_papillon"],
    TRS["arret_nettoyage"],
]

# Converts a SQL expression into the expected SQLAlchemy
def _criterion(expression: Any) -> ColumnElement[bool]:
    return cast(ColumnElement[bool], expression)

# Creates a SQLAlchemy database
def _query(*entities: Any) -> Any:
    return cast(Any, db.session.query)(*entities)

# Collects the daily KPI values
def build_daily_kpis(reference_date: date) -> dict[str, Any]:
    target_date = reference_date - timedelta(days=1)
    aggregate = (
        DailyAggregate.query
        .filter(_criterion(DAILY["date"] <= target_date))
        .order_by(DAILY["date"].desc())
        .first()
    )

    if not aggregate:
        return {
            "date": str(reference_date),
            "reference_date": str(reference_date),
            "target_date": str(target_date),
            "data_date": None,
            "period_start": None,
            "trs_jour": None,
            "trs_cumul": None,
            "production_jour": None,
            "production_periode": None,
            "realisation_cumul_pct": None,
            "objectif_mois": None,
            "taux_arret_global_pct": None,
        }

    data_date = aggregate.date
    period_start = data_date.replace(day=1)
    month_end = _month_end(data_date)

    objective = (
        TRSObjectif.query
        .filter(_criterion(OBJECTIF["date"] <= data_date))
        .order_by(OBJECTIF["date"].desc())
        .first()
    )
    objectif_month_start = objective.date.replace(day=1) if objective else period_start
    objectif_month_end = _month_end(objective.date) if objective else month_end

    return {
        "date": str(data_date),
        "reference_date": str(reference_date),
        "target_date": str(target_date),
        "data_date": str(data_date),
        "period_start": str(period_start),
        "objectif_month": str(objectif_month_start)[:7] if objective else None,
        "trs_jour": aggregate.trs_jour,
        "trs_cumul": aggregate.trs_cumul,
        "production_jour": aggregate.production_jour,
        "production_periode": _sum_production_period(period_start, data_date),
        "realisation_cumul_pct": (
            objective.realisation_prod_vs_budjet_cumule if objective else None
        ),
        "objectif_mois": _sum_month_objective(objectif_month_start, objectif_month_end),
        "taux_arret_global_pct": _compute_global_downtime_rate(period_start, data_date),
    }


def _month_end(day: date) -> date:
    if day.month == 12:
        next_month = day.replace(year=day.year + 1, month=1, day=1)
    else:
        next_month = day.replace(month=day.month + 1, day=1)
    return next_month - timedelta(days=1)


def _sum_production_period(period_start: date, data_date: date) -> float | None:
    return (
        _query(db.func.sum(DAILY["production_jour"]))
        .filter(
            _criterion(DAILY["date"] >= period_start),
            _criterion(DAILY["date"] <= data_date),
        )
        .scalar()
    )


def _sum_month_objective(period_start: date, month_end: date) -> float | None:
    return (
        _query(db.func.sum(OBJECTIF["objectif_jour"]))
        .filter(
            _criterion(OBJECTIF["date"] >= period_start),
            _criterion(OBJECTIF["date"] <= month_end),
        )
        .scalar()
    )


def _compute_global_downtime_rate(period_start: date, data_date: date) -> float | None:
    total_arrets = sum(db.func.coalesce(column, 0.0) for column in ARRET_COLUMNS)
    arret_stats = (
        _query(
            db.func.sum(total_arrets),
            db.func.count(db.func.distinct(TRS["date"])),
            db.func.count(db.func.distinct(TRS["ligne_id"])),
        )
        .filter(
            _criterion(TRS["date"] >= period_start),
            _criterion(TRS["date"] <= data_date),
        )
        .first()
    )

    arret_heures = float(arret_stats[0] or 0) if arret_stats else 0.0
    nb_jours = int(arret_stats[1] or 0) if arret_stats else 0
    nb_machines = int(arret_stats[2] or 0) if arret_stats else 0
    denominator = 24.0 * nb_jours * nb_machines
    return (arret_heures / denominator) * 100 if denominator else None
