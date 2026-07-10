from __future__ import annotations

COLUMN_ALIASES: dict[str, list[str]] = {
    "task_name": ["task name", "taskname", "task"],
    "status": ["status", "task status"],
    "completion": ["% complete", "completion", "percent complete", "pct complete"],
    "start_date": ["start date", "start"],
    "end_date": ["end date", "finish", "finish date"],
    "schedule_variance": ["variance", "variance2", "schedule variance"],
    "schedule_health": ["schedule health"],
    "rag": ["rag", "rag status"],
    "at_risk": ["at risk?", "at risk"],
    "on_hold": ["on hold?", "on hold"],
    "critical": ["critical ?", "critical?", "critical"],
    "comments": ["comments", "comment"],
    "status_comment": ["status comment", "status comments"],
    "milestone": ["milestone", "is milestone", "phase/milestone"],
    "project_name": ["project name"],
    "project_manager": ["project manager"],
    "not_applicable": ["not applicable?", "not applicable"],
    "duration": ["duration"],
    "predecessors": ["predecessors"],
    "total_float": ["total float"],
    "baseline_start": ["baseline start", "baseline start date", "baseline start2"],
    "baseline_finish": ["baseline finish", "baseline end date", "baseline finish2"],
    "owner": ["owner"],
    "assigned_to": ["assigned to"],
    "priority": ["priority"],
    "area": ["area"],
}

SUMMARY_ALIASES: dict[str, list[str]] = {
    "project_name": ["project name"],
    "project_manager": ["project manager"],
    "project_start_date": ["project start date"],
    "project_end_date": ["project end date"],
    "not_started_count": ["not started"],
    "in_progress_count": ["in progress"],
    "completed_count": ["completed"],
    "on_hold_count": ["on hold"],
    "at_risk_level": ["at risk"],
    "project_stage": ["project stage"],
    "pct_complete": ["% complete"],
    "schedule_health": ["schedule health"],
    "todays_date": ["today's date", "todays date"],
    "target_start_date": ["target start date"],
    "target_end_date": ["target end date"],
    "schedule_delta": ["schedule delta"],
    "duration": ["duration"],
    "target_dates_variance": ["target dates variance"],
    "schedule_variance": ["schedule variance"],
    "project_status": ["project status"],
}

SIGNAL_WEIGHTS: dict[str, float] = {
    "schedule_risk": 0.25,
    "milestone_risk": 0.15,
    "blocker_dependency_risk": 0.20,
    "task_health_risk": 0.15,
    "critical_task_risk": 0.10,
    "stakeholder_sentiment_risk": 0.15,
    "budget_risk": 0.10,
}

RAG_THRESHOLDS = {
    "GREEN_MAX": 30,
    "AMBER_MAX": 60,
}

CONFIDENCE_WEIGHTS = {
    "signal_availability": 0.45,
    "row_completeness": 0.35,
    "parse_quality": 0.20,
}

BLOCKER_KEYWORDS = [
    "blocked", "blocker", "waiting on", "pending", "yet to receive",
    "yet to recieve", "not received", "delay", "delayed", "hold",
    "stuck", "awaiting", "tbd", "remain to complete", "remaining",
]

DEPENDENCY_KEYWORDS = [
    "depends on", "dependent on", "dependency", "predecessor",
    "before this", "after completion of", "parallel", "impacted",
]

URGENCY_HIGH_KEYWORDS = [
    "urgent", "asap", "immediately", "critical", "escalate", "overdue",
    "need meeting", "need to have", "before july", "before this date",
]

URGENCY_MEDIUM_KEYWORDS = [
    "soon", "pending", "review", "need to", "remain", "need",
]

NEGATIVE_SENTIMENT_KEYWORDS = [
    "concern", "issue", "problem", "risk", "delay", "delayed", "impacted",
    "blocked", "escalate", "repeating", "not received", "yet to",
    "remain to complete",
]

POSITIVE_SENTIMENT_KEYWORDS = [
    "on track", "completed", "covered all sessions", "as per schedule",
    "as per scheduled agenda", "resolved", "closed", "sign off received",
]

RISK_THEME_KEYWORDS = {
    "schedule_pressure": ["delay", "impacted", "parallel", "onsite workshop", "date"],
    "data_readiness": ["sample", "data", "mapping", "field mapping"],
    "stakeholder_coordination": ["meeting", "calendar", "review", "@"],
    "scope_change": ["repeating", "name need to be changed", "change"],
}
