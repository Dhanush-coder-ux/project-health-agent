from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.repositories.report_repository import ReportRepository
from app.schemas.report import PortfolioGenerateResponse, ReportResponse
from app.services.report_service import generate_portfolio

logger = logging.getLogger("project_health_agent.router.reports")

router = APIRouter(prefix="/reports", tags=["reports"])

DB = Annotated[AsyncSession, Depends(get_db)]


@router.get("/{project_id}", response_model=ReportResponse)
async def get_report(project_id: int, session: DB) -> ReportResponse:
    repo = ReportRepository(session)
    record = await repo.get_latest_for_project(project_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No report found for project {project_id}.",
        )
    return ReportResponse(
        project_id=project_id,
        report=json.loads(record.report_json),
        generated_at=record.generated_at,
    )


@router.post(
    "/portfolio/generate",
    response_model=PortfolioGenerateResponse,
    status_code=status.HTTP_200_OK,
)
async def generate_portfolio_report(session: DB) -> PortfolioGenerateResponse:
    try:
        project_count, pptx_path, synthesis_path, synthesis = await generate_portfolio(
            session
        )
    except Exception as exc:
        logger.error("Portfolio generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Portfolio generation failed: {exc}",
        ) from exc

    if project_count == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No analyzed reports in the database. Upload and analyze projects first.",
        )

    return PortfolioGenerateResponse(
        project_count=project_count,
        pptx_path=pptx_path,
        synthesis_path=synthesis_path,
        synthesis=synthesis,
    )
