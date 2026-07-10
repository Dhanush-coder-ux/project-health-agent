from __future__ import annotations

import pandas as pd

from .models import DataQualityReport
from .parser import EXCEL_ERROR_TOKENS


def _count_error_cells(df: pd.DataFrame) -> tuple[int, int]:
    error_count = 0
    unparseable_count = 0
    if df.empty:
        return 0, 0
    for col in df.columns:
        for val in df[col]:
            if isinstance(val, str):
                s = val.strip().upper()
                if s == "#UNPARSEABLE":
                    unparseable_count += 1
                elif s in EXCEL_ERROR_TOKENS:
                    error_count += 1
    return error_count, unparseable_count


def analyze_data_quality(
    raw_df: pd.DataFrame,
    normalized_task_count: int,
    normalization_warnings: list[str],
    missing_key_field_counts: dict[str, int],
    parse_warnings: list[str],
) -> DataQualityReport:
    total_rows = len(raw_df)
    error_cells, unparseable_cells = _count_error_cells(raw_df)

    duplicate_warns = [w for w in normalization_warnings if "duplicate" in w.lower()]
    duplicate_rows = 0
    if duplicate_warns:
        try:
            duplicate_rows = int(duplicate_warns[0].split("Detected")[1].split("duplicate")[0].strip())
        except (IndexError, ValueError):
            duplicate_rows = 0

    key_field_count = max(len(missing_key_field_counts), 1)
    total_possible = total_rows * key_field_count if total_rows else 1
    total_missing = sum(missing_key_field_counts.values())
    completeness_ratio = 1.0 - (total_missing / total_possible) if total_possible else 0.0
    completeness_ratio = max(0.0, min(1.0, completeness_ratio))

    total_cells_scanned = total_rows * max(len(raw_df.columns), 1) if total_rows else 1
    error_like_cells = error_cells + unparseable_cells
    parse_quality_ratio = 1.0 - (error_like_cells / total_cells_scanned) if total_cells_scanned else 1.0
    parse_quality_ratio = max(0.0, min(1.0, parse_quality_ratio))

    all_warnings = list(parse_warnings) + [w for w in normalization_warnings if not w.startswith("Row")]
    row_level = [w for w in normalization_warnings if w.startswith("Row")]
    if row_level:
        all_warnings.append(f"{len(row_level)} row-level parsing warnings suppressed for brevity.")

    return DataQualityReport(
        total_rows=total_rows,
        usable_rows=normalized_task_count,
        excel_error_cells=error_cells,
        unparseable_cells=unparseable_cells,
        missing_key_fields=missing_key_field_counts,
        duplicate_rows=duplicate_rows,
        parse_warnings=all_warnings,
        completeness_ratio=round(completeness_ratio, 3),
        parse_quality_ratio=round(parse_quality_ratio, 3),
    )
# data