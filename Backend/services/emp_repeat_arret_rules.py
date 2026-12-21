

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import db
from models import DataQualityNote, ProductionLine, RepeatArretAlert


EMP_ARRET_MACHINE_CODES = [
    "CCC1", "CCC2", "CCC3", "DFC8",
    "EPC1", "EPC2", "EPC3", "EPC4", "EPC5", "EPC6", "EPC7", "EPC8",
    "EPL2", "EPL3", "EPL4", "EPL5",
]


EMP_CAUSE_COLUMNS = [
    "arret_accumulateur",
    "attente_decision_qualite",
    "coupure_courant",
    "dechargement_dechets",
    "defaut_qualite",
    "maintenance_broyeur",
    "manque_boxe_palettes",
    "manque_equipement",
    "manque_produits",
    "mauvaises_qualite_d_emballage",
    "nettoyage_fin_de_poste",
    "nettoyage_pl",
    "pression_d_air_faible",
    "reglage_process",
    "ruban",
    "curatif",
    "preventif",
    "chgt_de_bobine",
    "chgt_de_format",
    "chgt_dfc",
    "chgt_pl",
    "chgt_pl_1",
    "echantillons",
    "bobine_nettoyage_fardeleuse",
]

REPEAT_ARRET_WINDOW_DAYS = 14
REPEAT_ARRET_MIN_OCCURRENCES = 3
REPEAT_ARRET_SEVERITY_THRESHOLDS = {"critical": 5, "warning": 3}
DEPARTEMENT = "empaquetage"
MINUTES_TO_HOURS = 1.0 / 60.0


def _severity_for_count(nb_fois: int) -> str:
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    if nb_fois >= REPEAT_ARRET_SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    return "normal"


def fetch_machine_history(machine_code: str, window_start: date, window_end: date) -> list[dict[str, Any]]:
    """Fetch all rows for machine_code within the window from emp_arrets_machines."""
    cols = ", ".join(f'"{c}"' for c in EMP_CAUSE_COLUMNS)
    rows = db.session.execute(
        text(
            f"SELECT date, {cols} FROM emp_arrets_machines "
            "WHERE machine = :machine AND date >= :start AND date <= :end "
            "ORDER BY date ASC"
        ),
        {"machine": machine_code, "start": window_start, "end": window_end},
    ).fetchall()
    col_names = ["date"] + EMP_CAUSE_COLUMNS
    return [dict(zip(col_names, row)) for row in rows]


def evaluate_emp_repeat_arrets(machine_code: str, as_of_date: date | None = None) -> list[dict[str, Any]]:
    """Evaluate repeat-arret rule for one Empaquetage machine over a rolling window."""
    line = ProductionLine.query.filter_by(code=machine_code).first()
    if line is None:
        db.session.add(DataQualityNote(
            source="emp_repeat_arret_rules",
            note_type="unknown_machine_code",
            detail=f"machine_code={machine_code!r} not found in lignes table",
        ))
        return []

    if as_of_date is None:
        result = db.session.execute(
            text("SELECT MAX(date) FROM emp_arrets_machines WHERE machine = :m"),
            {"m": machine_code},
        ).scalar()
        if result is None:
            return []
        as_of_date = cast(date, result)

    window_start = as_of_date - timedelta(days=REPEAT_ARRET_WINDOW_DAYS - 1)
    rows = fetch_machine_history(machine_code, window_start, as_of_date)
    if not rows:
        return []

    results: list[dict[str, Any]] = []
    for cause in EMP_CAUSE_COLUMNS:
        active_days = [row[cause] for row in rows if (row.get(cause) or 0) > 0]
        nb_fois = len(active_days)
        if nb_fois < REPEAT_ARRET_MIN_OCCURRENCES:
            continue
        results.append({
            "ligne_id":        line.id,
            "cause":           cause,
            "window_days":     REPEAT_ARRET_WINDOW_DAYS,
            "window_start":    window_start,
            "window_end":      as_of_date,
            "nb_fois":         nb_fois,
            "total_duration_h": sum(active_days) * MINUTES_TO_HOURS,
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


def run_emp_repeat_arret_detection(
    machine_codes: list[str] | None = None,
    as_of_date: date | None = None,
) -> dict[str, Any]:
    """Top-level entry point. Evaluate + upsert for each Empaquetage machine. Idempotent."""
    codes = machine_codes or EMP_ARRET_MACHINE_CODES
    summary: dict[str, Any] = {}
    for code in codes:
        results = evaluate_emp_repeat_arrets(code, as_of_date=as_of_date)
        for result in results:
            _upsert_repeat_arret(result)
        summary[code] = {"flags": len(results), "causes": [r["cause"] for r in results]}
    db.session.commit()
    return summary
