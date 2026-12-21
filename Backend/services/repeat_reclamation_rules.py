from __future__ import annotations

import unicodedata
from datetime import date, timedelta
from typing import Any, cast

import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import db
from models import DataQualityNote, Reclamation, RepeatReclamationAlert

REPEAT_RECLAMATION_WINDOW_DAYS = 30
REPEAT_RECLAMATION_MIN_OCCURRENCES = 2
REPEAT_RECLAMATION_SEVERITY_THRESHOLDS = {"critical": 4, "warning": 2}  # nb_fois >=

MOJIBAKE_MARKER = "�"

#clean text
def normalize_text_for_grouping(value: str | None) -> str:
    if not value:
        return ""
    text = value.replace(MOJIBAKE_MARKER, "")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.lower().split())

#convert the detection text into a date
def parse_detection_date(value: str | None) -> date | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = pd.to_datetime(text, errors="coerce")
    except Exception:
        return None
    if pd.isna(parsed):
        return None
    return parsed.date()

#choose the severity from nb complains
def _severity_for_count(nb_fois: int) -> str:
    if nb_fois >= REPEAT_RECLAMATION_SEVERITY_THRESHOLDS["critical"]:
        return "critical"
    if nb_fois >= REPEAT_RECLAMATION_SEVERITY_THRESHOLDS["warning"]:
        return "warning"
    return "normal"

#find repaeted complaints in last 30DAYS
def evaluate_repeat_reclamations(as_of_date: date | None = None) -> list[dict[str, Any]]:
    rows = Reclamation.query.all()

    parsed: list[tuple[Reclamation, date]] = []
    for row in rows:
        detected = parse_detection_date(row.detection_datetime)
        if detected is None:
            db.session.add(
                DataQualityNote(
                    source="repeat_reclamation_rules",
                    note_type="unparseable_detection_datetime",
                    detail=f"rd_no={row.rd_no!r} detection_datetime={row.detection_datetime!r}",
                )
            )
            continue
        parsed.append((row, detected))

    if not parsed:
        return []

    if as_of_date is None:
        as_of_date = max(detected for _, detected in parsed)

    window_start = as_of_date - timedelta(days=REPEAT_RECLAMATION_WINDOW_DAYS - 1)
    in_window = [(row, detected) for row, detected in parsed if window_start <= detected <= as_of_date]

    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for row, _detected in in_window:
        article_raw = (row.article or "").strip()
        defaut_raw = (row.defaut_qualite or "").strip()
        if not article_raw or not defaut_raw:
            continue

        for raw_value in (article_raw, defaut_raw):
            if MOJIBAKE_MARKER in raw_value:
                db.session.add(
                    DataQualityNote(
                        source="repeat_reclamation_rules",
                        note_type="mojibake_value",
                        detail=f"rd_no={row.rd_no!r} value={raw_value!r}",
                    )
                )

        key = (normalize_text_for_grouping(article_raw), normalize_text_for_grouping(defaut_raw))
        group = groups.setdefault(
            key,
            {
                "article": article_raw,
                "defaut_qualite": defaut_raw,
                "count": 0,
                "_article_clean": MOJIBAKE_MARKER not in article_raw,
                "_defaut_clean": MOJIBAKE_MARKER not in defaut_raw,
            },
        )
        group["count"] += 1
        if MOJIBAKE_MARKER not in article_raw and not group["_article_clean"]:
            group["article"] = article_raw
            group["_article_clean"] = True
        if MOJIBAKE_MARKER not in defaut_raw and not group["_defaut_clean"]:
            group["defaut_qualite"] = defaut_raw
            group["_defaut_clean"] = True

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
                "departement": "pates_standards",
            }
        )
    return results

#save/update
def _upsert_repeat_reclamation(result: dict[str, Any]) -> None:
    table = cast(Any, RepeatReclamationAlert).__table__
    stmt = pg_insert(table).values(**result)
    update_cols = {
        key: value
        for key, value in result.items()
        if key not in {"article", "defaut_qualite", "window_end"}
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=[table.c.article, table.c.defaut_qualite, table.c.window_end],
        set_=update_cols,
    )
    db.session.execute(stmt)


def run_repeat_reclamation_detection(as_of_date: date | None = None) -> dict[str, Any]:
    results = evaluate_repeat_reclamations(as_of_date=as_of_date)
    for result in results:
        _upsert_repeat_reclamation(result)
    db.session.commit()
    return {
        "flags": len(results),
        "pairs": [f"{r['article']} / {r['defaut_qualite']}" for r in results],
    }
