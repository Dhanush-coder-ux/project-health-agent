from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import ProjectRecord, ReportRecord
from app.repositories.project_repository import ProjectRepository
from app.repositories.report_repository import ReportRepository
from app.services.analysis_service import analyze_file
from src.models import WeeklyHealthReport

logger = logging.getLogger("project_health_agent.project_service")


async def analyze_and_save(
    filename: str,
    file_bytes: bytes,
    session: AsyncSession,
) -> tuple[WeeklyHealthReport, int]:
    with tempfile.NamedTemporaryFile(
        suffix=".xlsx", delete=False, dir=settings.DATA_DIR
    ) as tmp:
        tmp.write(file_bytes)
        tmp_path = Path(tmp.name)

    try:
        report: WeeklyHealthReport = await analyze_file(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    report_dict = json.loads(report.model_dump_json())

    project_repo = ProjectRepository(session)
    project_record = await project_repo.create(
        ProjectRecord(
            project_name=report.project_name,
            source_file=filename,
            rag_status=report.rag_status,
            risk_score=report.risk_score,
            confidence_score=report.confidence_score,
            project_completion=report.project_completion,
        )
    )

    report_repo = ReportRepository(session)
    await report_repo.create(
        ReportRecord(
            project_id=project_record.id,
            report_json=json.dumps(report_dict),
        )
    )

    _save_weekly_json(report, report_dict)

    logger.info(
        "Saved project id=%d name=%r rag=%s risk=%.1f",
        project_record.id,
        report.project_name,
        report.rag_status,
        report.risk_score,
    )
    return report, project_record.id


def _save_weekly_json(report: WeeklyHealthReport, report_dict: dict) -> None:
    settings.WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    safe = (
        "".join(c if c.isalnum() or c in "-_ " else "_" for c in report.project_name)
        .strip()
        .replace(" ", "_")
    )
    stem = safe or Path(report.source_file).stem
    out = settings.WEEKLY_DIR / f"{stem}_weekly_report.json"
    out.write_text(json.dumps(report_dict, indent=2), encoding="utf-8")
    logger.info("Weekly JSON saved to %s", out)
