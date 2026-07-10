from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger("project_health_agent.monthly_synthesis")

SCHEDULE_RISK_THRESHOLD = 30.0
SENTIMENT_CONCERN_THRESHOLD = 55


def load_weekly_reports(weekly_dir: str | Path) -> list[dict]:
    weekly_dir = Path(weekly_dir)
    reports = []
    for f in sorted(weekly_dir.glob("*.json")):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                reports.append(json.load(fh))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Could not load weekly report %s: %s", f, exc)
    return reports


def synthesize_portfolio(reports: list[dict]) -> dict:
    n = len(reports)
    if n == 0:
        return {
            "project_count": 0,
            "rag_distribution": {},
            "trends": [],
            "emerging_risks": [],
            "attention_required": [],
            "recommendations": [],
        }

    rag_distribution: dict[str, int] = {"GREEN": 0, "AMBER": 0, "RED": 0}
    for r in reports:
        rag_distribution[r.get("rag_status", "AMBER")] = rag_distribution.get(r.get("rag_status", "AMBER"), 0) + 1

    trends: list[str] = []

    schedule_flags = []
    for r in reports:
        sched = r.get("signal_scores", {}).get("schedule_risk", {})
        if sched.get("available") and sched.get("score", 0) >= SCHEDULE_RISK_THRESHOLD:
            schedule_flags.append(r["project_name"])
    if schedule_flags:
        if len(schedule_flags) > 1:
            trends.append(f"Schedule risk is elevated in {len(schedule_flags)} of {n} analyzed projects ({', '.join(schedule_flags)}).")
        else:
            trends.append(f"Schedule risk is elevated specifically in {schedule_flags[0]} (project-specific, not a portfolio-wide pattern).")

    blocker_projects = []
    all_blockers: list[str] = []
    for r in reports:
        blockers = r.get("ai_extracted_signals", {}).get("blockers", [])
        if blockers:
            blocker_projects.append(r["project_name"])
            all_blockers.extend(blockers)
    if blocker_projects:
        if len(blocker_projects) > 1:
            trends.append(f"Open blockers were reported in {len(blocker_projects)} of {n} projects ({', '.join(blocker_projects)}), totaling {len(all_blockers)} tracked blocker item(s).")
        else:
            trends.append(f"{len(all_blockers)} blocker(s) reported, isolated to {blocker_projects[0]} (project-specific).")

    dependency_projects = []
    for r in reports:
        deps = r.get("ai_extracted_signals", {}).get("dependency_risks", [])
        if deps:
            dependency_projects.append(r["project_name"])
    if dependency_projects:
        if len(dependency_projects) > 1:
            trends.append(f"Dependency risks recur across {len(dependency_projects)} of {n} projects ({', '.join(dependency_projects)}).")
        else:
            trends.append(f"Dependency risk noted in {dependency_projects[0]} only (project-specific).")

    milestone_flags = []
    for r in reports:
        ms = r.get("signal_scores", {}).get("milestone_risk", {})
        if ms.get("available") and ms.get("score", 0) >= SCHEDULE_RISK_THRESHOLD:
            milestone_flags.append(r["project_name"])
    if milestone_flags:
        if len(milestone_flags) > 1:
            trends.append(f"Milestone slippage is present in {len(milestone_flags)} of {n} projects ({', '.join(milestone_flags)}).")
        else:
            trends.append(f"Milestone slippage identified in {milestone_flags[0]} (project-specific).")

    concerned_projects = []
    for r in reports:
        sent = r.get("ai_extracted_signals", {})
        if sent.get("sentiment_score", 0) >= SENTIMENT_CONCERN_THRESHOLD:
            concerned_projects.append(r["project_name"])
    if concerned_projects:
        if len(concerned_projects) > 1:
            trends.append(f"Stakeholder concern is elevated in {len(concerned_projects)} of {n} projects ({', '.join(concerned_projects)}).")
        else:
            trends.append(f"Stakeholder concern is elevated in {concerned_projects[0]} only (project-specific).")

    low_confidence_projects = [r["project_name"] for r in reports if r.get("confidence_score", 100) < 60]
    if low_confidence_projects:
        if len(low_confidence_projects) > 1:
            trends.append(f"Data visibility is limited (confidence <60) in {len(low_confidence_projects)} of {n} projects ({', '.join(low_confidence_projects)}), reducing certainty of the reported RAG status.")
        else:
            trends.append(f"Data visibility is limited specifically in {low_confidence_projects[0]} (confidence <60, project-specific).")

    emerging_risks = []
    for r in reports:
        urgency = r.get("ai_extracted_signals", {}).get("urgency")
        if urgency == "HIGH":
            drivers = r.get("primary_risk_drivers", [])
            emerging_risks.append(f"{r['project_name']}: high urgency signaled - {drivers[0] if drivers else 'see risk drivers'}")

    attention_required = []
    for r in reports:
        if r.get("rag_status") == "RED":
            attention_required.append(f"{r['project_name']} (RED, risk {r.get('risk_score')}/100)")
        elif r.get("rag_status") == "AMBER" and r.get("confidence_score", 100) < 60:
            attention_required.append(f"{r['project_name']} (AMBER with low data confidence)")

    critical_risk_projects = []
    for r in reports:
        ctr = r.get("signal_scores", {}).get("critical_task_risk", {})
        if ctr.get("available") and ctr.get("score", 0) >= 30:
            critical_risk_projects.append(r["project_name"])

    recommendations = []
    if schedule_flags:
        recommendations.append(f"Prioritize schedule-recovery reviews for {len(schedule_flags)} project(s) showing elevated schedule risk.")
    if blocker_projects:
        recommendations.append("Stand up a weekly blocker-resolution checkpoint with clear ownership for open sign-off or delivery blockers.")
    if dependency_projects:
        recommendations.append("Review cross-team, mapping, or data dependencies and assign owners and closure dates.")
    if critical_risk_projects:
        recommendations.append(f"Review incomplete critical-task exposure and prioritize tasks that may affect upcoming delivery milestones across {len(critical_risk_projects)} project(s).")
    if concerned_projects:
        recommendations.append("Validate stakeholder concerns in the next governance review and link concerns to documented mitigation actions.")
    if low_confidence_projects:
        recommendations.append("Improve status-comment discipline and task-level RAG tagging to raise reporting confidence.")
    if not recommendations:
        recommendations.append("Maintain current governance cadence; no cross-portfolio risk pattern requires escalation this cycle.")

    recommendations = recommendations[:6]

    return {
        "project_count": n,
        "rag_distribution": rag_distribution,
        "trends": trends,
        "emerging_risks": emerging_risks,
        "attention_required": attention_required,
        "recommendations": recommendations,
    }
