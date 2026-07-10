from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

from app.main import app

from src import (
    comment_intelligence,
    data_quality,
    monthly_synthesis,
    normalizer,
    parser,
    ppt_generator,
    rag_engine,
    reasoning,
    signal_extractor,
)
from src.models import WeeklyHealthReport

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("project_health_agent.main")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
WEEKLY_DIR = BASE_DIR / "outputs" / "weekly"
MONTHLY_DIR = BASE_DIR / "outputs" / "monthly"


def process_workbook(path: Path) -> WeeklyHealthReport:
    logger.info("Processing %s", path.name)

    parsed = parser.parse_workbook(path)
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
    milestone_evidence = signal_extractor.extract_milestone_signal(tasks, metrics.todays_date)
    task_health_evidence = signal_extractor.extract_task_health_signal(tasks, summary)
    critical_evidence = signal_extractor.extract_critical_task_signal(tasks)
    budget_evidence = signal_extractor.extract_budget_signal(summary, tasks)

    ai_signals = comment_intelligence.analyze_comments(tasks, parsed.comments)

    signal_scores = rag_engine.compute_signal_scores(
        schedule_evidence, milestone_evidence, task_health_evidence,
        critical_evidence, budget_evidence, ai_signals,
    )
    risk_score, top_drivers = rag_engine.calculate_final_risk(signal_scores)
    rag_status = rag_engine.classify_rag(risk_score)
    confidence_score = rag_engine.calculate_confidence(signal_scores, dq)

    project_name = summary.get("project_name") or _infer_project_name(tasks) or path.stem

    executive_summary = reasoning.generate_executive_summary(
        project_name, rag_status, risk_score, confidence_score, metrics, top_drivers, ai_signals,
    )
    recommended_actions = reasoning.generate_recommendations(rag_status, signal_scores, ai_signals)

    report = WeeklyHealthReport(
        project_name=project_name,
        source_file=path.name,
        rag_status=rag_status,
        risk_score=risk_score,
        confidence_score=confidence_score,
        project_completion=metrics.pct_complete,
        primary_risk_drivers=top_drivers or ["No single dominant risk driver identified."],
        executive_summary=executive_summary,
        recommended_actions=recommended_actions,
        signal_scores=signal_scores,
        ai_extracted_signals=ai_signals,
        project_metrics=metrics,
        data_quality=dq,
    )
    return report


def _infer_project_name(tasks) -> str | None:
    for t in tasks:
        if t.task_name and ("implementation" in t.task_name.lower() or "project" in t.task_name.lower()):
            return t.task_name
    return tasks[0].task_name if tasks else None


def save_weekly_report(report: WeeklyHealthReport) -> Path:
    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in report.project_name).strip().replace(" ", "_")
    out_path = WEEKLY_DIR / f"{safe_name or Path(report.source_file).stem}_weekly_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report.model_dump_json(indent=2))
    return out_path


def main():
    print("=" * 70)
    print("PROJECT HEALTH REPORTING AGENT")
    print("=" * 70)

    excel_files = parser.discover_excel_files(DATA_DIR)
    if not excel_files:
        print(f"No Excel files found in {DATA_DIR}. Add .xlsx project plans and re-run.")
        return

    print(f"\nDiscovered {len(excel_files)} Excel file(s) in data/:")
    for f in excel_files:
        print(f"  - {f.name}")

    weekly_reports_data = []
    for f in excel_files:
        try:
            report = process_workbook(f)
        except Exception as exc:
            logger.error("Failed to process %s: %s", f.name, exc, exc_info=True)
            print(f"\n[ERROR] Failed to process {f.name}: {exc}")
            continue
        out_path = save_weekly_report(report)
        weekly_reports_data.append(json.loads(report.model_dump_json()))

        print(f"\n--- {report.project_name} ({f.name}) ---")
        print(f"  RAG Status:       {report.rag_status}")
        print(f"  Risk Score:       {report.risk_score}/100")
        print(f"  Confidence:       {report.confidence_score}/100")
        completion_txt = f"{report.project_completion*100:.0f}%" if report.project_completion is not None else "n/a"
        print(f"  Completion:       {completion_txt}")
        print(f"  Comment method:   {report.ai_extracted_signals.method}")
        print(f"  Report saved:     {out_path.relative_to(BASE_DIR)}")

    if not weekly_reports_data:
        print("\nNo weekly reports were generated - aborting monthly synthesis and PPT generation.")
        return

    print("\n" + "-" * 70)
    print("MONTHLY SYNTHESIS: cross-project trend analysis")
    print("-" * 70)
    synthesis = monthly_synthesis.synthesize_portfolio(weekly_reports_data)
    for t in synthesis["trends"]:
        print(f"  - {t}")
    if not synthesis["trends"]:
        print("  (no cross-project trends identified)")

    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    synthesis_path = MONTHLY_DIR / "portfolio_synthesis.json"
    with open(synthesis_path, "w", encoding="utf-8") as f:
        json.dump(synthesis, f, indent=2)

    print("\n" + "-" * 70)
    print("EXECUTIVE POWERPOINT GENERATION")
    print("-" * 70)
    ppt_path = MONTHLY_DIR / "executive_portfolio_report.pptx"
    ppt_generator.build_presentation(weekly_reports_data, synthesis, ppt_path)
    print(f"  PPTX saved: {ppt_path.relative_to(BASE_DIR)}")

    print("\n" + "=" * 70)
    print("RUN COMPLETE")
    print("=" * 70)
    print(f"Weekly JSON reports: {len(weekly_reports_data)} in outputs/weekly/")
    print(f"Monthly synthesis:   outputs/monthly/portfolio_synthesis.json")
    print(f"Executive deck:      outputs/monthly/executive_portfolio_report.pptx")


if __name__ == "__main__":
    import sys

    if "--api" in sys.argv:
        import uvicorn

        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
        )
    else:
        main()
