from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
import pandas as pd

logger = logging.getLogger("project_health_agent.parser")

EXCEL_ERROR_TOKENS = {
    "#UNPARSEABLE", "#N/A", "#REF!", "#VALUE!", "#DIV/0!", "#NAME?",
    "#NULL!", "#NUM!", "#####",
}


@dataclass
class ParsedWorkbook:
    source_file: str
    plan_sheet_name: str | None
    plan_df: pd.DataFrame
    summary: dict
    comments: list[str]
    warnings: list[str] = field(default_factory=list)


def _is_error_token(value) -> bool:
    return isinstance(value, str) and value.strip().upper() in EXCEL_ERROR_TOKENS


def _find_plan_sheet(sheet_names: list[str]) -> str | None:
    candidates = [s for s in sheet_names if s.strip().lower() not in {"summary", "comments"}]
    return candidates[0] if candidates else None


def parse_workbook(path: str | Path) -> ParsedWorkbook:
    path = Path(path)
    warnings: list[str] = []

    try:
        wb = openpyxl.load_workbook(path, data_only=True)
    except Exception as exc:
        logger.warning("Failed to open workbook %s: %s", path, exc)
        return ParsedWorkbook(str(path), None, pd.DataFrame(), {}, [], [f"Failed to open workbook: {exc}"])

    sheet_names = wb.sheetnames
    plan_sheet_name = _find_plan_sheet(sheet_names)

    plan_df = pd.DataFrame()
    if plan_sheet_name is None:
        warnings.append("No plan/task sheet found in workbook.")
    else:
        try:
            ws = wb[plan_sheet_name]
            data = list(ws.values)
            if not data:
                warnings.append(f"Plan sheet '{plan_sheet_name}' is empty.")
            else:
                header = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(data[0])]
                rows = data[1:]
                plan_df = pd.DataFrame(rows, columns=header)
        except Exception as exc:
            warnings.append(f"Failed to read plan sheet '{plan_sheet_name}': {exc}")

    summary: dict = {}
    if "Summary" in sheet_names:
        try:
            ws = wb["Summary"]
            for row in ws.iter_rows(values_only=True):
                if not row or row[0] is None:
                    continue
                label = str(row[0]).strip()
                value = row[1] if len(row) > 1 else None
                summary[label] = value
        except Exception as exc:
            warnings.append(f"Failed to read Summary sheet: {exc}")
    else:
        warnings.append("No 'Summary' sheet found; portfolio metrics will rely on the plan sheet only.")

    comments: list[str] = []
    if "Comments" in sheet_names:
        try:
            ws = wb["Comments"]
            for row in ws.iter_rows(values_only=True):
                if not row:
                    continue
                for cell in row:
                    if isinstance(cell, str) and cell.strip() and not _is_error_token(cell):
                        comments.append(cell.strip())
        except Exception as exc:
            warnings.append(f"Failed to read Comments sheet: {exc}")
    else:
        warnings.append("No 'Comments' sheet found.")

    if plan_df.empty:
        warnings.append("Plan sheet produced zero usable rows.")

    logger.info(
        "Parsed %s: plan_sheet=%s rows=%d summary_keys=%d comments=%d warnings=%d",
        path.name, plan_sheet_name, len(plan_df), len(summary), len(comments), len(warnings),
    )

    return ParsedWorkbook(
        source_file=str(path.name),
        plan_sheet_name=plan_sheet_name,
        plan_df=plan_df,
        summary=summary,
        comments=comments,
        warnings=warnings,
    )


def discover_excel_files(data_dir: str | Path) -> list[Path]:
    data_dir = Path(data_dir)
    if not data_dir.exists():
        logger.warning("Data directory %s does not exist.", data_dir)
        return []
    files = sorted(
        p for p in data_dir.glob("*.xlsx")
        if not p.name.startswith("~$")
    )
    return files
