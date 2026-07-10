from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.repositories.report_repository import ReportRepository

logger = logging.getLogger("project_health_agent.report_service")


def _run_portfolio_generation(reports: list[dict]) -> tuple[str, str, dict]:
    from src import monthly_synthesis, ppt_generator

    synthesis = monthly_synthesis.synthesize_portfolio(reports)

    settings.MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    synthesis_path = settings.MONTHLY_DIR / "portfolio_synthesis.json"
    synthesis_path.write_text(json.dumps(synthesis, indent=2), encoding="utf-8")

    ppt_path = settings.MONTHLY_DIR / "executive_portfolio_report.pptx"
    ppt_generator.build_presentation(reports, synthesis, ppt_path)

    return str(ppt_path), str(synthesis_path), synthesis


async def generate_portfolio(session: AsyncSession) -> tuple[int, str, str, dict]:
    report_repo = ReportRepository(session)
    all_records = await report_repo.list_all()

    if not all_records:
        return 0, "", "", {}

    reports = [json.loads(r.report_json) for r in all_records]

    pptx_path, synthesis_path, synthesis = await asyncio.to_thread(
        _run_portfolio_generation, reports
    )

    logger.info(
        "Portfolio generated: %d projects, pptx=%s", len(reports), pptx_path
    )
    return len(reports), pptx_path, synthesis_path, synthesis
