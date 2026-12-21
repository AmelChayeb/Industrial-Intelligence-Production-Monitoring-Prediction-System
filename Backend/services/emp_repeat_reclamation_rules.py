from __future__ import annotations

import unicodedata
from datetime import date, timedelta
from typing import Any, cast

from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import db
from models import EmpReclamation, RepeatReclamationAlert

REPEAT_RECLAMATION_WINDOW_DAYS = 30
REPEAT_RECLAMATION_MIN_OCCURRENCES = 2
REPEAT_RECLAMATION_SEVERITY_THRESHOLDS = {"critical": 4, "warning": 2}  # nb_fois >=
DEPARTEMENT = "empaquetage"


def normalize_text_for_grouping(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.lower().split())


def _severity_for_count(nb_fois: int) -> str:
    if nb_fois >= REPEAT_RECLAMATION_SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    if nb_fois >= REPEAT_RECLAMATION_SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    return "normal"


def evaluate_emp_repeat_reclamations(as_of_date: date | None = None) -> list[dict[str, Any]]:
    rows = EmpReclamation.query.filter(EmpReclamation.date_reclamation.isnot(None)).all()
    if not rows:
        return []

    if as_of_date is None:
        as_of_date = cast(date, max(row.date_reclamation for row in rows))

    window_start = as_of_date - timedelta(days=REPEAT_RECLAMATION_WINDOW_DAYS - 1)
    in_window = [row for row in rows if window_start <= row.date_reclamation <= as_of_date]

    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for row in in_window:
        article_raw = (row.article or "").strip()
        nature_raw = (row.nature_reclamation or "").strip()
        if not article_raw or not nature_raw:
            continue

        key = (normalize_text_for_grouping(article_raw), normalize_text_for_grouping(nature_raw))
        group = groups.setdefault(key, {"article": article_raw, "defaut_qualite": nature_raw, "count": 0})
        group["count"] += 1

    results: list[dict[str, Any]] = []
    for group in groups.values():
        nb_fois = group["count"]
        if nb_fois < REPEAT_RECLAMATION_MIN_OCCURRENCES:
            continue
        results.append(
            {
                "article": group["article"],
                "defaut_qualite": group["defaut_qualite"],
                "window_days": REPEAT_RECLAMATION_WINDOW_DAYS,
                "window_start": window_start,
                "window_end": as_of_date,
                "nb_fois": nb_fois,
                "severity": _severity_for_count(nb_fois),
                "departement": DEPARTEMENT,
            }
        )
    return results


def _upsert_repeat_reclamation(result: dict[str, Any]) -> None:
    table = cast(Any, RepeatReclamationAlert).__table__
    stmt = pg_insert(table).values(**result)
    update_cols = {
        key: value for key, value in result.items() if key not in {"article", "defaut_qualite", "window_end"}
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.article, table.c.defaut_qualite, table.c.window_end],
        set_=update_cols,
    )
    db.session.execute(stmt)


def run_emp_repeat_reclamation_detection(as_of_date: date | None = None) -> dict[str, Any]:
    results = evaluate_emp_repeat_reclamations(as_of_date=as_of_date)
    for result in results:
        _upsert_repeat_reclamation(result)
    db.session.commit()
    return {
        "flags": len(results),
        "pairs": [f"{r['article']} / {r['defaut_qualite']}" for r in results],
    }
