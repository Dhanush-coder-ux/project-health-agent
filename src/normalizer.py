from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Optional

import pandas as pd

from .config import COLUMN_ALIASES, SUMMARY_ALIASES
from .models import NormalizedTask
from .parser import EXCEL_ERROR_TOKENS

logger = logging.getLogger("project_health_agent.normalizer")

TRUE_TOKENS = {"true", "yes", "y", "1", "1.0"}
FALSE_TOKENS = {"false", "no", "n", "0", "0.0", ""}


def _clean_header(h: str) -> str:
    h = str(h).strip().lower()
    h = h.replace("_", " ")
    h = re.sub(r"[^\w\s%.]", "", h)
    h = re.sub(r"\s+", " ", h).strip()
    return h


def _build_reverse_alias_map() -> dict[str, str]:
    reverse: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            reverse[_clean_header(a)] = canonical
    return reverse


_REVERSE_ALIASES = _build_reverse_alias_map()


def map_columns(raw_columns: list[str]) -> tuple[dict[str, str], list[str]]:
    mapping: dict[str, str] = {}
    unmapped: list[str] = []
    for col in raw_columns:
        cleaned = _clean_header(col)
        canonical = _REVERSE_ALIASES.get(cleaned)
        if canonical is None:
            for alias_clean, canon in _REVERSE_ALIASES.items():
                if cleaned == alias_clean.replace("?", "").strip():
                    canonical = canon
                    break
        if canonical:
            if canonical not in mapping.values():
                mapping[col] = canonical
            else:
                unmapped.append(col)
        else:
            unmapped.append(col)
    return mapping, unmapped


def _is_error_or_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if isinstance(value, str):
        s = value.strip()
        if s == "" or s.upper() in EXCEL_ERROR_TOKENS:
            return True
    return False


def parse_percentage(value: Any, warnings: list[str], row_idx: int) -> Optional[float]:
    if _is_error_or_blank(value):
        return None
    try:
        if isinstance(value, str):
            v = value.strip().replace("%", "")
            num = float(v)
        else:
            num = float(value)
        if num > 1.0:
            num = num / 100.0
        return max(0.0, min(1.0, num))
    except (ValueError, TypeError):
        warnings.append(f"Row {row_idx}: could not parse completion value {value!r}")
        return None


def parse_boolean(value: Any) -> Optional[bool]:
    if _is_error_or_blank(value):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    s = str(value).strip().lower()
    if s in TRUE_TOKENS:
        return True
    if s in FALSE_TOKENS:
        return False
    return None


def parse_date(value: Any, warnings: list[str], row_idx: int) -> Optional[datetime]:
    if _is_error_or_blank(value):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%m/%d/%y", "%d-%b-%Y"):
            try:
                return datetime.strptime(value.strip(), fmt)
            except ValueError:
                continue
        try:
            return pd.to_datetime(value, errors="raise").to_pydatetime()
        except Exception:
            warnings.append(f"Row {row_idx}: could not parse date value {value!r}")
            return None
    return None


def parse_variance_days(value: Any) -> Optional[float]:
    if _is_error_or_blank(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().lower()
    m = re.match(r"^(-?\d+(?:\.\d+)?)\s*d?$", s)
    if m:
        return float(m.group(1))
    return None


def normalize_plan(
    df: pd.DataFrame,
) -> tuple[list[NormalizedTask], list[str], dict[str, int]]:
    warnings: list[str] = []
    if df.empty:
        return [], ["Plan dataframe is empty - no tasks to normalize."], {}

    mapping, unmapped = map_columns(list(df.columns))
    if unmapped:
        logger.debug("Unmapped columns (kept but unused): %s", unmapped)

    key_fields = ["task_name", "status", "completion", "start_date", "end_date"]
    missing_counts = {k: 0 for k in key_fields}

    tasks: list[NormalizedTask] = []
    seen_signatures: set[tuple] = set()
    duplicate_count = 0

    for row_idx, row in df.iterrows():
        record: dict[str, Any] = {}
        for raw_col, canonical in mapping.items():
            record[canonical] = row.get(raw_col)

        task_name = record.get("task_name")
        if _is_error_or_blank(task_name):
            task_name = None
        else:
            task_name = str(task_name).strip()

        status = record.get("status")
        status = None if _is_error_or_blank(status) else str(status).strip()

        completion = parse_percentage(record.get("completion"), warnings, row_idx)
        start_date = parse_date(record.get("start_date"), warnings, row_idx)
        end_date = parse_date(record.get("end_date"), warnings, row_idx)

        for fld, val in [
            ("task_name", task_name), ("status", status), ("completion", completion),
            ("start_date", start_date), ("end_date", end_date),
        ]:
            if val is None:
                missing_counts[fld] += 1

        schedule_variance = parse_variance_days(record.get("schedule_variance"))
        schedule_health = record.get("schedule_health")
        schedule_health = None if _is_error_or_blank(schedule_health) else str(schedule_health).strip()

        rag = record.get("rag")
        rag = None if _is_error_or_blank(rag) else str(rag).strip()

        at_risk = parse_boolean(record.get("at_risk"))
        on_hold = parse_boolean(record.get("on_hold"))
        critical = parse_boolean(record.get("critical"))

        comments_val = record.get("comments")
        comments_val = None if _is_error_or_blank(comments_val) else str(comments_val).strip()

        status_comment_val = record.get("status_comment")
        status_comment_val = None if _is_error_or_blank(status_comment_val) else str(status_comment_val).strip()

        milestone_raw = record.get("milestone")
        milestone_flag: Optional[bool]
        if isinstance(milestone_raw, bool):
            milestone_flag = milestone_raw
        elif _is_error_or_blank(milestone_raw):
            milestone_flag = None
        else:
            milestone_flag = True

        owner = record.get("owner")
        owner = None if _is_error_or_blank(owner) else str(owner).strip()
        priority = record.get("priority")
        priority = None if _is_error_or_blank(priority) else str(priority).strip()
        area = record.get("area")
        area = None if _is_error_or_blank(area) else str(area).strip()

        if task_name is None and status is None and completion is None:
            continue

        signature = (task_name, status, str(start_date), str(end_date))
        if signature in seen_signatures:
            duplicate_count += 1
        else:
            seen_signatures.add(signature)

        try:
            task = NormalizedTask(
                task_name=task_name,
                status=status,
                completion=completion,
                start_date=start_date,
                end_date=end_date,
                schedule_variance_days=schedule_variance,
                schedule_health=schedule_health,
                rag=rag,
                at_risk=at_risk,
                on_hold=on_hold,
                critical=critical,
                comments=comments_val,
                status_comment=status_comment_val,
                milestone_flag=milestone_flag,
                owner=owner,
                priority=priority,
                area=area,
            )
            tasks.append(task)
        except Exception as exc:
            warnings.append(f"Row {row_idx}: failed to build NormalizedTask ({exc})")

    if duplicate_count:
        warnings.append(f"Detected {duplicate_count} duplicate task rows (kept, flagged only).")

    return tasks, warnings, missing_counts


def normalize_summary(raw_summary: dict) -> dict[str, Any]:
    reverse: dict[str, str] = {}
    for canonical, aliases in SUMMARY_ALIASES.items():
        for a in aliases:
            reverse[_clean_header(a)] = canonical

    normalized: dict[str, Any] = {}
    for label, value in raw_summary.items():
        cleaned = _clean_header(label)
        canonical = reverse.get(cleaned)
        if canonical is None:
            continue
        if _is_error_or_blank(value):
            normalized[canonical] = None
        else:
            normalized[canonical] = value
    return normalized
