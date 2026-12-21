from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql.elements import ColumnElement

from database import db
from models import DataQualityNote, ProductionLine, RepeatArretAlert, TRSRecord

#check if the sql valid
def _criterion(expression: Any) -> ColumnElement[bool]:
    return cast(ColumnElement[bool], expression)


PC_MACHINE_CODES = ["CC1", "CC2", "PC1", "PC2", "PC3", "PC4", "PL2", "PL3"]

#stop-cause columns exactly
ARRET_CAUSE_COLUMNS = [
    "arret_curatif",
    "arret_preventif",
    "arret_programme",
    "arret_steg",
    "arret_manque_semoule",
    "arret_manque_silos",
    "arret_chang_format",
    "arret_affutage",
    "arret_reg_papillon",
    "arret_nettoyage",
]

REPEAT_ARRET_WINDOW_DAYS = 14
REPEAT_ARRET_MIN_OCCURRENCES = 3
REPEAT_ARRET_SEVERITY_THRESHOLDS = {"critical": 5, "warning": 3}  # nb_fois >=

# Decide the severity from the number of repeated stops
def _severity_for_count(nb_fois: int) -> str:
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    return "normal"

# Check repeated stops for one production line
def evaluate_repeat_arrets(ligne_code: str, as_of_date: date | None = None) -> list[dict[str, Any]]:
    line = ProductionLine.query.filter_by(code=ligne_code).first()
    if line is None:
        db.session.add(
            DataQualityNote(
                source="repeat_arret_rules",
                note_type="unknown_ligne_code",
                detail=f"ligne_code={ligne_code!r} not found in lignes table, skipped",
            )
        )
        return []

    if as_of_date is None:
        latest = (
            db.session.query(db.func.max(TRSRecord.date)) #use latestdata if no datagiven
            .filter(_criterion(TRSRecord.ligne_id == line.id))
            .scalar()
        )
        if latest is None:
            return []
        as_of_date = latest

    assert as_of_date is not None
    # Calculate the first day of the 14-day window
    window_start = as_of_date - timedelta(days=REPEAT_ARRET_WINDOW_DAYS - 1)

    rows = (
        TRSRecord.query.filter(_criterion(TRSRecord.ligne_id == line.id))
        .filter(_criterion(TRSRecord.date >= window_start))
        .filter(_criterion(TRSRecord.date <= as_of_date))
        .all()
    )

    results: list[dict[str, Any]] = []
    # Check every stop cause
    for cause in ARRET_CAUSE_COLUMNS:
        occurrence_values = [getattr(row, cause) for row in rows if (getattr(row, cause) or 0) > 0]
        nb_fois = len(occurrence_values)
        if nb_fois < REPEAT_ARRET_MIN_OCCURRENCES:
            continue
        results.append(
            {
                "ligne_id": line.id,
                "cause": cause,
                "window_days": REPEAT_ARRET_WINDOW_DAYS,
                "window_start": window_start,
                "window_end": as_of_date,
                "nb_fois": nb_fois,
                "total_duration_h": sum(occurrence_values),
                "severity": _severity_for_count(nb_fois),
                "departement": "pates_standards",
            }
        )
    return results

# Save or update a repeated-stop alert
def _upsert_repeat_arret(result: dict[str, Any]) -> None:
    table = cast(Any, RepeatArretAlert).__table__
    stmt = pg_insert(table).values(**result)
    update_cols = {
        key: value for key, value in result.items() if key not in {"ligne_id", "cause", "window_end"}
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.ligne_id, table.c.cause, table.c.window_end],
        set_=update_cols,
    )
    db.session.execute(stmt)

# Run repeated-stop detection for all lines
def run_repeat_arret_detection(
    machine_codes: list[str] | None = None, as_of_date: date | None = None
) -> dict[str, Any]:
    codes = machine_codes or PC_MACHINE_CODES
    summary: dict[str, Any] = {}
    for code in codes:
        results = evaluate_repeat_arrets(code, as_of_date=as_of_date)
        for result in results:
            _upsert_repeat_arret(result)
        summary[code] = {
            "flags": len(results),
            "causes": [r["cause"] for r in results],
        }
    db.session.commit()
    return summary
