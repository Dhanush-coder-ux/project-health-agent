from __future__ import annotations

from datetime import datetime
from typing import Optional

from .models import NormalizedTask, ProjectMetrics


def build_project_metrics(tasks: list[NormalizedTask], summary: dict) -> ProjectMetrics:
    total = len(tasks)
    not_started = sum(1 for t in tasks if (t.status or "").lower() == "not started")
    in_progress = sum(1 for t in tasks if (t.status or "").lower() == "in progress")
    completed = sum(1 for t in tasks if (t.status or "").lower() == "completed")
    on_hold = sum(1 for t in tasks if (t.status or "").lower() == "on hold" or t.on_hold is True)
    at_risk = sum(1 for t in tasks if t.at_risk is True)
    critical = sum(1 for t in tasks if t.critical is True)
    milestones = sum(1 for t in tasks if t.milestone_flag is True)

    pct_complete = summary.get("pct_complete")
    if pct_complete is not None:
        try:
            pct_complete = float(pct_complete)
            if pct_complete > 1.0:
                pct_complete = pct_complete / 100.0
        except (TypeError, ValueError):
            pct_complete = None
    if pct_complete is None and total:
        completions = [t.completion for t in tasks if t.completion is not None]
        pct_complete = round(sum(completions) / len(completions), 4) if completions else None

    def _dt(v) -> Optional[datetime]:
        return v if isinstance(v, datetime) else None

    return ProjectMetrics(
        total_tasks=total,
        not_started=not_started,
        in_progress=in_progress,
        completed=completed,
        on_hold=on_hold,
        at_risk_tasks=at_risk,
        critical_tasks=critical,
        milestone_tasks=milestones,
        pct_complete=pct_complete,
        project_start_date=_dt(summary.get("project_start_date")),
        project_end_date=_dt(summary.get("project_end_date")),
        todays_date=_dt(summary.get("todays_date")),
    )


def extract_schedule_signal(tasks: list[NormalizedTask], summary: dict) -> dict:
    healths = [t.schedule_health for t in tasks if t.schedule_health]
    total = len(healths)

    summary_health = summary.get("schedule_health")
    summary_health_score = None
    if summary_health:
        sh = str(summary_health).lower()
        summary_health_score = 100.0 if sh == "red" else (55.0 if sh in ("yellow", "amber") else 0.0)

    summary_at_risk_score = None
    at_risk_level = summary.get("at_risk_level")
    if at_risk_level:
        lvl = str(at_risk_level).lower()
        summary_at_risk_score = {"high": 100.0, "medium": 55.0, "moderate": 55.0, "low": 15.0}.get(lvl)

    if total == 0:
        if summary_health_score is None and summary_at_risk_score is None:
            return {"available": False, "source": "none", "n_tasks": 0}
        parts = [s for s in (summary_health_score, summary_at_risk_score) if s is not None]
        return {
            "available": True,
            "task_level_score": None,
            "summary_level_score": sum(parts) / len(parts),
            "source": "summary_only",
            "n_tasks": 0,
        }

    red = sum(1 for h in healths if h.lower() == "red")
    yellow = sum(1 for h in healths if h.lower() in ("yellow", "amber"))
    variances = [t.schedule_variance_days for t in tasks if t.schedule_variance_days is not None]
    avg_variance = sum(variances) / len(variances) if variances else 0.0

    return {
        "available": True,
        "red_pct": red / total,
        "yellow_pct": yellow / total,
        "avg_variance_days": avg_variance,
        "summary_health_score": summary_health_score,
        "summary_at_risk_score": summary_at_risk_score,
        "source": "task_level",
        "n_tasks": total,
    }


def extract_milestone_signal(tasks: list[NormalizedTask], reference_date: Optional[datetime]) -> dict:
    milestones = [t for t in tasks if t.milestone_flag is True]
    if not milestones:
        return {"available": False, "n_milestones": 0}

    ref = reference_date or datetime.now()
    overdue = 0
    at_risk_milestones = 0
    for m in milestones:
        status = (m.status or "").lower()
        if status != "completed" and m.end_date and m.end_date < ref:
            overdue += 1
        if m.schedule_health and m.schedule_health.lower() in ("red", "yellow", "amber"):
            at_risk_milestones += 1

    return {
        "available": True,
        "n_milestones": len(milestones),
        "overdue_pct": overdue / len(milestones),
        "at_risk_pct": at_risk_milestones / len(milestones),
    }


def extract_task_health_signal(tasks: list[NormalizedTask], summary: dict | None = None) -> dict:
    total = len(tasks)
    summary = summary or {}

    at_risk_level = summary.get("at_risk_level")
    summary_at_risk_score = None
    if at_risk_level:
        lvl = str(at_risk_level).lower()
        summary_at_risk_score = {"high": 100.0, "medium": 55.0, "moderate": 55.0, "low": 15.0}.get(lvl)

    if total == 0:
        if summary_at_risk_score is None:
            return {"available": False}
        return {
            "available": True, "at_risk_pct": 0.0, "on_hold_pct": 0.0,
            "rag_red_pct": 0.0, "rag_yellow_pct": 0.0,
            "summary_at_risk_score": summary_at_risk_score, "source": "summary_only",
        }

    at_risk_flagged = sum(1 for t in tasks if t.at_risk is True)
    on_hold_flagged = sum(1 for t in tasks if t.on_hold is True or (t.status or "").lower() == "on hold")
    rag_red = sum(1 for t in tasks if (t.rag or "").lower() == "red")
    rag_yellow = sum(1 for t in tasks if (t.rag or "").lower() in ("yellow", "amber"))

    has_explicit_flags = any(t.at_risk is not None for t in tasks)
    has_rag = any(t.rag for t in tasks)

    if not has_explicit_flags and not has_rag and summary_at_risk_score is None:
        return {"available": False}

    return {
        "available": True,
        "at_risk_pct": at_risk_flagged / total,
        "on_hold_pct": on_hold_flagged / total,
        "rag_red_pct": rag_red / total,
        "rag_yellow_pct": rag_yellow / total,
        "has_explicit_flags": has_explicit_flags,
        "has_rag": has_rag,
        "summary_at_risk_score": summary_at_risk_score,
        "source": "task_level",
    }


def extract_critical_task_signal(tasks: list[NormalizedTask]) -> dict:
    critical_tasks = [t for t in tasks if t.critical is True]
    if not critical_tasks:
        return {"available": False}

    total = len(critical_tasks)
    incomplete = sum(1 for t in critical_tasks if (t.status or "").lower() != "completed")
    unhealthy = sum(
        1 for t in critical_tasks
        if (t.schedule_health or "").lower() == "red" or (t.rag or "").lower() == "red"
    )
    return {
        "available": True,
        "n_critical": total,
        "incomplete_pct": incomplete / total,
        "unhealthy_pct": unhealthy / total,
    }


def extract_budget_signal(summary: dict, tasks: list[NormalizedTask]) -> dict:
    budget_keys = [k for k in summary.keys() if "budget" in k.lower() or "cost" in k.lower()]
    if not budget_keys:
        return {"available": False}
    return {"available": False, "note": "budget-like fields found but not populated with usable figures"}
