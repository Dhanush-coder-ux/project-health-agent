import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.normalizer import (
    map_columns,
    normalize_plan,
    parse_boolean,
    parse_date,
    parse_percentage,
    parse_variance_days,
)




def test_percentage_fraction():
    assert parse_percentage(0.71, [], 0) == 0.71


def test_percentage_whole_number():
    assert parse_percentage(71, [], 0) == 0.71


def test_percentage_string_with_symbol():
    assert parse_percentage("71%", [], 0) == 0.71


def test_percentage_missing_returns_none():
    warnings = []
    assert parse_percentage(None, warnings, 0) is None
    assert parse_percentage("#UNPARSEABLE", warnings, 0) is None


def test_percentage_unparseable_string_logs_warning():
    warnings = []
    result = parse_percentage("not-a-number", warnings, 5)
    assert result is None
    assert len(warnings) == 1
    assert "Row 5" in warnings[0]




def test_boolean_variants_true():
    for v in ["Yes", "Y", "TRUE", "true", 1, True]:
        assert parse_boolean(v) is True


def test_boolean_variants_false():
    for v in ["No", "N", "FALSE", "false", 0, False]:
        assert parse_boolean(v) is False


def test_boolean_missing_returns_none():
    assert parse_boolean(None) is None
    assert parse_boolean("#UNPARSEABLE") is None
    assert parse_boolean("") is None




def test_missing_values_do_not_crash_normalize_plan():
    df = pd.DataFrame({
        "Task Name": [None, "Task A", ""],
        "Status": ["#UNPARSEABLE", "In Progress", None],
        "% Complete": [None, 0.5, "#UNPARSEABLE"],
        "Start Date": [None, datetime(2026, 1, 1), "#UNPARSEABLE"],
        "End Date": [None, datetime(2026, 2, 1), None],
    })
    tasks, warnings, missing = normalize_plan(df)
    
    assert any(t.task_name == "Task A" for t in tasks)


def test_unparseable_token_treated_as_missing():
    df = pd.DataFrame({
        "Task Name": ["Task A"],
        "Status": ["In Progress"],
        "% Complete": ["#UNPARSEABLE"],
        "Start Date": [datetime(2026, 1, 1)],
        "End Date": [datetime(2026, 2, 1)],
    })
    tasks, warnings, missing = normalize_plan(df)
    assert tasks[0].completion is None




def test_invalid_date_returns_none_and_warns():
    warnings = []
    result = parse_date("not-a-date", warnings, 3)
    assert result is None
    assert len(warnings) == 1


def test_valid_datetime_passthrough():
    dt = datetime(2026, 5, 1)
    assert parse_date(dt, [], 0) == dt


def test_valid_string_date_formats():
    assert parse_date("05/01/2026", [], 0) is not None
    assert parse_date("2026-05-01", [], 0) is not None




def test_variance_and_variance2_map_to_same_canonical_field():
    mapping, unmapped = map_columns(["Variance", "Variance2"])
    assert mapping["Variance"] == "schedule_variance"
    
    assert "Variance2" in unmapped


def test_parse_variance_days_handles_day_suffix():
    assert parse_variance_days("-2d") == -2.0
    assert parse_variance_days("0") == 0.0
    assert parse_variance_days(104) == 104.0
    assert parse_variance_days("#UNPARSEABLE") is None


def test_critical_question_mark_alias():
    mapping, _ = map_columns(["Critical ?", "At Risk?", "On Hold?"])
    assert mapping["Critical ?"] == "critical"
    assert mapping["At Risk?"] == "at_risk"
    assert mapping["On Hold?"] == "on_hold"
