from __future__ import annotations

from .config import CONFIDENCE_WEIGHTS, RAG_THRESHOLDS, SIGNAL_WEIGHTS
from .models import AIExtractedSignals, DataQualityReport, SignalScore


def _score_schedule_risk(evidence: dict) -> SignalScore:
    weight = SIGNAL_WEIGHTS["schedule_risk"]
    if not evidence.get("available"):
        return SignalScore(score=0, weight=weight, available=False, evidence="No schedule-health data available.")

    if evidence.get("source") == "summary_only":
        score = evidence.get("summary_level_score", 0.0)
        return SignalScore(
            score=round(score, 1), weight=weight, available=True,
            evidence="Derived from project-level Schedule Health / At Risk fields in Summary sheet only (no task-level breakdown).",
        )

    red_pct = evidence.get("red_pct", 0.0)
    yellow_pct = evidence.get("yellow_pct", 0.0)
    avg_var = evidence.get("avg_variance_days", 0.0) or 0.0

    task_level_score = red_pct * 100 * 0.7 + yellow_pct * 100 * 0.3
    variance_penalty = min(20.0, max(0.0, -avg_var) * 1.5) if avg_var < 0 else 0.0
    task_level_score = min(100.0, task_level_score + variance_penalty)

    summary_scores = [s for s in (evidence.get("summary_health_score"), evidence.get("summary_at_risk_score")) if s is not None]
    if summary_scores:
        summary_avg = sum(summary_scores) / len(summary_scores)
        score = task_level_score * 0.55 + summary_avg * 0.45
    else:
        score = task_level_score

    n = evidence.get("n_tasks", 0)
    ev = (
        f"{red_pct*100:.0f}% of {n} scheduled tasks are Red schedule-health, "
        f"{yellow_pct*100:.0f}% Yellow; avg schedule variance {avg_var:.1f} days"
    )
    if summary_scores:
        ev += "; blended with project-level Schedule Health / At Risk assessment from Summary sheet."
    else:
        ev += "."
    return SignalScore(score=round(min(100.0, score), 1), weight=weight, available=True, evidence=ev)


def _score_milestone_risk(evidence: dict) -> SignalScore:
    weight = SIGNAL_WEIGHTS["milestone_risk"]
    if not evidence.get("available"):
        return SignalScore(score=0, weight=weight, available=False, evidence="No milestone-flagged tasks found.")

    overdue_pct = evidence.get("overdue_pct", 0.0)
    at_risk_pct = evidence.get("at_risk_pct", 0.0)
    score = min(100.0, overdue_pct * 100 * 0.6 + at_risk_pct * 100 * 0.4)
    n = evidence.get("n_milestones", 0)
    ev = f"{overdue_pct*100:.0f}% of {n} milestones are overdue; {at_risk_pct*100:.0f}% flagged red/yellow."
    return SignalScore(score=round(score, 1), weight=weight, available=True, evidence=ev)


def _score_task_health_risk(evidence: dict) -> SignalScore:
    weight = SIGNAL_WEIGHTS["task_health_risk"]
    if not evidence.get("available"):
        return SignalScore(score=0, weight=weight, available=False, evidence="No at-risk/on-hold/RAG flags available at task level.")

    at_risk_pct = evidence.get("at_risk_pct", 0.0)
    on_hold_pct = evidence.get("on_hold_pct", 0.0)
    rag_red_pct = evidence.get("rag_red_pct", 0.0)
    rag_yellow_pct = evidence.get("rag_yellow_pct", 0.0)
    summary_at_risk_score = evidence.get("summary_at_risk_score")

    task_level_score = min(
        100.0,
        at_risk_pct * 100 * 0.35
        + on_hold_pct * 100 * 0.25
        + rag_red_pct * 100 * 0.3
        + rag_yellow_pct * 100 * 0.10,
    )

    if summary_at_risk_score is not None:
        score = task_level_score * 0.5 + summary_at_risk_score * 0.5
    else:
        score = task_level_score

    ev = (
        f"At-risk tasks {at_risk_pct*100:.1f}%, on-hold {on_hold_pct*100:.1f}%, "
        f"task-level RAG Red {rag_red_pct*100:.1f}%, Yellow {rag_yellow_pct*100:.1f}%"
    )
    if summary_at_risk_score is not None:
        ev += f"; blended with project-level 'At Risk' assessment from Summary sheet."
    else:
        ev += "."
    return SignalScore(score=round(min(100.0, score), 1), weight=weight, available=True, evidence=ev)


def _score_critical_task_risk(evidence: dict) -> SignalScore:
    weight = SIGNAL_WEIGHTS["critical_task_risk"]
    if not evidence.get("available"):
        return SignalScore(score=0, weight=weight, available=False, evidence="No tasks flagged Critical.")

    incomplete_pct = evidence.get("incomplete_pct", 0.0)
    unhealthy_pct = evidence.get("unhealthy_pct", 0.0)
    score = min(100.0, incomplete_pct * 100 * 0.5 + unhealthy_pct * 100 * 0.5)
    n = evidence.get("n_critical", 0)
    ev = f"{incomplete_pct*100:.0f}% of {n} critical tasks incomplete; {unhealthy_pct*100:.0f}% flagged red/unhealthy."
    return SignalScore(score=round(score, 1), weight=weight, available=True, evidence=ev)


def _score_stakeholder_sentiment_risk(ai_signals: AIExtractedSignals) -> SignalScore:
    weight = SIGNAL_WEIGHTS["stakeholder_sentiment_risk"]
    if ai_signals.source_comment_count == 0:
        return SignalScore(score=0, weight=weight, available=False, evidence="No comments/status text available to analyze.")

    score = float(max(0, min(100, ai_signals.sentiment_score)))
    ev = (
        f"AI-derived sentiment '{ai_signals.stakeholder_sentiment}' (urgency={ai_signals.urgency}) "
        f"from {ai_signals.source_comment_count} comments via {ai_signals.method} analysis; "
        f"{len(ai_signals.blockers)} blocker(s), {len(ai_signals.dependency_risks)} dependency risk(s) identified."
    )
    return SignalScore(score=round(score, 1), weight=weight, available=True, evidence=ev)


def _score_budget_risk(evidence: dict) -> SignalScore:
    weight = SIGNAL_WEIGHTS["budget_risk"]
    return SignalScore(score=0, weight=weight, available=False, evidence="No real budget/cost data present in source file - signal excluded, not fabricated.")


def _score_blocker_dependency_risk(ai_signals: AIExtractedSignals) -> SignalScore:
    weight = SIGNAL_WEIGHTS["blocker_dependency_risk"]
    if ai_signals.source_comment_count == 0:
        return SignalScore(score=0, weight=weight, available=False, evidence="No comments available to detect blockers/dependencies.")

    n_blockers = len(ai_signals.blockers)
    n_deps = len(ai_signals.dependency_risks)
    urgency_bonus = {"LOW": 0, "MEDIUM": 15, "HIGH": 30}.get(ai_signals.urgency, 0)
    score = min(100.0, n_blockers * 12 + n_deps * 10 + urgency_bonus)
    ev = f"{n_blockers} blocker(s) and {n_deps} dependency risk(s) identified from comments; urgency={ai_signals.urgency}."
    return SignalScore(score=round(score, 1), weight=weight, available=True, evidence=ev)


def compute_signal_scores(
    schedule_evidence: dict,
    milestone_evidence: dict,
    task_health_evidence: dict,
    critical_evidence: dict,
    budget_evidence: dict,
    ai_signals: AIExtractedSignals,
) -> dict[str, SignalScore]:
    return {
        "schedule_risk": _score_schedule_risk(schedule_evidence),
        "milestone_risk": _score_milestone_risk(milestone_evidence),
        "blocker_dependency_risk": _score_blocker_dependency_risk(ai_signals),
        "task_health_risk": _score_task_health_risk(task_health_evidence),
        "critical_task_risk": _score_critical_task_risk(critical_evidence),
        "stakeholder_sentiment_risk": _score_stakeholder_sentiment_risk(ai_signals),
        "budget_risk": _score_budget_risk(budget_evidence),
    }


def calculate_final_risk(signal_scores: dict[str, SignalScore]) -> tuple[float, list[str]]:
    active = {k: s for k, s in signal_scores.items() if s.available}
    if not active:
        return 0.0, ["No signals were available - risk score defaults to 0 (treat with low confidence)."]

    weighted_sum = sum(s.score * s.weight for s in active.values())
    active_weight_total = sum(s.weight for s in active.values())
    final_score = weighted_sum / active_weight_total if active_weight_total else 0.0

    drivers = sorted(active.items(), key=lambda kv: kv[1].score * kv[1].weight, reverse=True)
    top_drivers = [f"{name.replace('_', ' ').title()}: {sig.evidence}" for name, sig in drivers[:3] if sig.score > 10]

    return round(final_score, 1), top_drivers


def classify_rag(final_score: float) -> str:
    if final_score <= RAG_THRESHOLDS["GREEN_MAX"]:
        return "GREEN"
    if final_score <= RAG_THRESHOLDS["AMBER_MAX"]:
        return "AMBER"
    return "RED"


def calculate_confidence(
    signal_scores: dict[str, SignalScore],
    data_quality: DataQualityReport,
) -> float:
    total_signals = len(signal_scores)
    available_signals = sum(1 for s in signal_scores.values() if s.available)
    availability_ratio = available_signals / total_signals if total_signals else 0.0

    confidence = (
        availability_ratio * CONFIDENCE_WEIGHTS["signal_availability"]
        + data_quality.completeness_ratio * CONFIDENCE_WEIGHTS["row_completeness"]
        + data_quality.parse_quality_ratio * CONFIDENCE_WEIGHTS["parse_quality"]
    ) * 100

    return round(max(0.0, min(100.0, confidence)), 1)
