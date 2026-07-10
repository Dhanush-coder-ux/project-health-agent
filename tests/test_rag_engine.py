import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models import AIExtractedSignals, DataQualityReport, SignalScore
from src.rag_engine import (
    calculate_confidence,
    calculate_final_risk,
    classify_rag,
    compute_signal_scores,
)




def test_classify_rag_green_boundary():
    assert classify_rag(0) == "GREEN"
    assert classify_rag(30) == "GREEN"


def test_classify_rag_amber_boundary():
    assert classify_rag(30.1) == "AMBER"
    assert classify_rag(60) == "AMBER"


def test_classify_rag_red_boundary():
    assert classify_rag(60.1) == "RED"
    assert classify_rag(100) == "RED"




def test_final_risk_normalizes_over_available_signals_only():
    scores = {
        "a": SignalScore(score=100, weight=0.5, available=True, evidence="e"),
        "b": SignalScore(score=0, weight=0.5, available=False, evidence="unavailable"),
    }
    final, drivers = calculate_final_risk(scores)
    
    assert final == 100.0


def test_final_risk_with_no_available_signals_defaults_to_zero():
    scores = {
        "a": SignalScore(score=0, weight=0.5, available=False, evidence="unavailable"),
        "b": SignalScore(score=0, weight=0.5, available=False, evidence="unavailable"),
    }
    final, drivers = calculate_final_risk(scores)
    assert final == 0.0
    assert "No signals were available" in drivers[0]


def test_final_risk_weighted_average_two_signals():
    scores = {
        "a": SignalScore(score=100, weight=0.25, available=True, evidence="e"),
        "b": SignalScore(score=0, weight=0.25, available=True, evidence="e"),
    }
    final, drivers = calculate_final_risk(scores)
    
    assert final == 50.0




def test_ai_signals_cannot_directly_set_rag_status():
    
    
    
    
    
    ai = AIExtractedSignals(
        blockers=["blocker"] * 5,
        dependency_risks=["dep"] * 5,
        stakeholder_sentiment="CONCERNED",
        sentiment_score=100,
        urgency="HIGH",
        risk_themes=["schedule_pressure"],
        source_comment_count=10,
        method="fallback",
    )
    signal_scores = compute_signal_scores(
        schedule_evidence={"available": False},
        milestone_evidence={"available": False},
        task_health_evidence={"available": False},
        critical_evidence={"available": False},
        budget_evidence={"available": False},
        ai_signals=ai,
    )
    for name, s in signal_scores.items():
        assert 0 <= s.score <= 100
    
    
    import inspect
    sig = inspect.signature(classify_rag)
    assert list(sig.parameters.keys()) == ["final_score"]


def test_confidence_score_bounded_0_100():
    scores = {
        "a": SignalScore(score=50, weight=0.5, available=True, evidence="e"),
        "b": SignalScore(score=50, weight=0.5, available=False, evidence="e"),
    }
    dq = DataQualityReport(
        total_rows=10, usable_rows=10, excel_error_cells=0, unparseable_cells=0,
        missing_key_fields={}, duplicate_rows=0, parse_warnings=[],
        completeness_ratio=0.9, parse_quality_ratio=0.95,
    )
    conf = calculate_confidence(scores, dq)
    assert 0 <= conf <= 100
