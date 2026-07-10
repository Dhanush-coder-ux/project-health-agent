from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

_ROOT = Path(__file__).parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src import (
    comment_intelligence,
    data_quality,
    normalizer,
    parser,
    rag_engine,
    reasoning,
    signal_extractor,
)
from src.models import WeeklyHealthReport

logger = logging.getLogger("project_health_agent.analysis_service")


def _infer_project_name(tasks) -> str | None:
    for t in tasks:
        if t.task_name and (
            "implementation" in t.task_name.lower()
            or "project" in t.task_name.lower()
        ):
            return t.task_name
    return tasks[0].task_name if tasks else None


def _run_pipeline(file_path: Path) -> WeeklyHealthReport:
    logger.info("Running pipeline for %s", file_path.name)

    parsed = parser.parse_workbook(file_path)
    tasks, norm_warnings, missing_counts = normalizer.normalize_plan(parsed.plan_df)
    summary = normalizer.normalize_summary(parsed.summary)

    dq = data_quality.analyze_data_quality(
        raw_df=parsed.plan_df,
        normalized_task_count=len(tasks),
        normalization_warnings=norm_warnings,
        missing_key_field_counts=missing_counts,
        parse_warnings=parsed.warnings,
    )

    metrics = signal_extractor.build_project_metrics(tasks, summary)

    schedule_evidence = signal_extractor.extract_schedule_signal(tasks, summary)
    milestone_evidence = signal_extractor.extract_milestone_signal(
        tasks, metrics.todays_date
    )
    task_health_evidence = signal_extractor.extract_task_health_signal(tasks, summary)
    critical_evidence = signal_extractor.extract_critical_task_signal(tasks)
    budget_evidence = signal_extractor.extract_budget_signal(summary, tasks)

    ai_signals = comment_intelligence.analyze_comments(tasks, parsed.comments)

    signal_scores = rag_engine.compute_signal_scores(
        schedule_evidence,
        milestone_evidence,
        task_health_evidence,
        critical_evidence,
        budget_evidence,
        ai_signals,
    )
    risk_score, top_drivers = rag_engine.calculate_final_risk(signal_scores)
    rag_status = rag_engine.classify_rag(risk_score)
    confidence_score = rag_engine.calculate_confidence(signal_scores, dq)

    project_name = (
        summary.get("project_name") or _infer_project_name(tasks) or file_path.stem
    )

    executive_summary = reasoning.generate_executive_summary(
        project_name,
        rag_status,
        risk_score,
        confidence_score,
        metrics,
        top_drivers,
        ai_signals,
    )
    recommended_actions = reasoning.generate_recommendations(
        rag_status, signal_scores, ai_signals
    )

    return WeeklyHealthReport(
        project_name=project_name,
        source_file=file_path.name,
        rag_status=rag_status,
        risk_score=risk_score,
        confidence_score=confidence_score,
        project_completion=metrics.pct_complete,
        primary_risk_drivers=top_drivers
        or ["No single dominant risk driver identified."],
        executive_summary=executive_summary,
        recommended_actions=recommended_actions,
        signal_scores=signal_scores,
        ai_extracted_signals=ai_signals,
        project_metrics=metrics,
        data_quality=dq,
    )


async def analyze_file(file_path: Path) -> WeeklyHealthReport:
    return await asyncio.to_thread(_run_pipeline, file_path)
