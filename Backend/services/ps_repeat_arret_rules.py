from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import db
from models import DataQualityNote, ProductionLine, RepeatArretAlert

PS_ARRET_MACHINE_CODES = [
    "HLALLEM", "ITALPAST 1", "ITALPAST 2", "ITALPAST 3", "PFM", "RC", "STORTCI",
]

REPEAT_ARRET_WINDOW_DAYS = 14
REPEAT_ARRET_MIN_OCCURRENCES = 3
REPEAT_ARRET_SEVERITY_THRESHOLDS = {"critical": 5, "warning": 3}
DEPARTEMENT = "pates_speciales"
MINUTES_TO_HOURS = 1.0 / 60.0


def _severity_for_count(nb_fois: int) -> str:
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    return "normal"


def fetch_machine_history(machine_code: str, window_start: date, window_end: date) -> list[dict[str, Any]]:
    rows = db.session.execute(
        text(
            "SELECT date, cause, minutes_arret FROM pates_speciales_arrets "
            "WHERE machine = :machine AND date >= :start AND date <= :end AND cause IS NOT NULL"
        ),
        {"machine": machine_code, "start": window_start, "end": window_end},
    ).fetchall()
    return [{"date": row[0], "cause": row[1], "minutes_arret": row[2]} for row in rows]


def evaluate_ps_repeat_arrets(machine_code: str, as_of_date: date | None = None) -> list[dict[str, Any]]:
    line = ProductionLine.query.filter_by(code=machine_code).first()
    if line is None:
        db.session.add(DataQualityNote(
            source="ps_repeat_arret_rules",
            note_type="unknown_machine_code",
            detail=f"machine_code={machine_code!r} not found in lignes table — run _seed_phase2_machines()",
        ))
        return []

    if as_of_date is None:
        result = db.session.execute(
            text("SELECT MAX(date) FROM pates_speciales_arrets WHERE machine = :m"),
            {"m": machine_code},
        ).scalar()
        if result is None:
            return []
        as_of_date = cast(date, result)

    window_start = as_of_date - timedelta(days=REPEAT_ARRET_WINDOW_DAYS - 1)
    rows = fetch_machine_history(machine_code, window_start, as_of_date)
    if not rows:
        return []

    by_cause: dict[str, list[float]] = {}
    for row in rows:
        minutes = row["minutes_arret"] or 0
        if minutes <= 0:
            continue
        by_cause.setdefault(row["cause"], []).append(minutes)

    results: list[dict[str, Any]] = []
    for cause, occurrences in by_cause.items():
        nb_fois = len(occurrences)
        if nb_fois < REPEAT_ARRET_MIN_OCCURRENCES:
            continue
        results.append({
            "ligne_id":        line.id,
            "cause":           cause[:50],
            "window_days":     REPEAT_ARRET_WINDOW_DAYS,
            "window_start":    window_start,
            "window_end":      as_of_date,
            "nb_fois":         nb_fois,
            "total_duration_h": sum(occurrences) * MINUTES_TO_HOURS,
            "severity":        _severity_for_count(nb_fois),
            "departement":     DEPARTEMENT,
        })
    return results


def _upsert_repeat_arret(result: dict[str, Any]) -> None:
    table = cast(Any, RepeatArretAlert).__table__
    stmt = pg_insert(table).values(**result)
    update_cols = {k: v for k, v in result.items() if k not in {"ligne_id", "cause", "window_end"}}
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.ligne_id, table.c.cause, table.c.window_end],
        set_=update_cols,
    )
    db.session.execute(stmt)


def run_ps_repeat_arret_detection(
    machine_codes: list[str] | None = None,
    as_of_date: date | None = None,
) -> dict[str, Any]:
    """Top-level entry point. Evaluate + upsert for each Pates Speciales arret machine. Idempotent."""
    codes = machine_codes or PS_ARRET_MACHINE_CODES
    summary: dict[str, Any] = {}
    for code in codes:
        results = evaluate_ps_repeat_arrets(code, as_of_date=as_of_date)
        for result in results:
            _upsert_repeat_arret(result)
        summary[code] = {"flags": len(results), "causes": [r["cause"] for r in results]}
    db.session.commit()
    return summary
