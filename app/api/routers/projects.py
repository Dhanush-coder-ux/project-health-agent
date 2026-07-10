from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.repositories.project_repository import ProjectRepository
from app.repositories.report_repository import ReportRepository
from app.schemas.project import ProjectDetail, ProjectSummary
from app.services.project_service import analyze_and_save

logger = logging.getLogger("project_health_agent.router.projects")

router = APIRouter(prefix="/projects", tags=["projects"])

DB = Annotated[AsyncSession, Depends(get_db)]


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
async def analyze_project(
    file: UploadFile = File(..., description="Excel project plan (.xlsx)"),
    session: AsyncSession = Depends(get_db),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Only .xlsx files are accepted.",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded file is empty.",
        )

    try:
        report, project_id = await analyze_and_save(
            filename=file.filename,
            file_bytes=file_bytes,
            session=session,
        )
    except Exception as exc:
        logger.error("Analysis failed for %s: %s", file.filename, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis failed: {exc}",
        ) from exc

    result = json.loads(report.model_dump_json())
    result["project_id"] = project_id
    return result


@router.get("", response_model=list[ProjectSummary])
async def list_projects(session: DB) -> list[ProjectSummary]:
    repo = ProjectRepository(session)
    records = await repo.list_all()
    return [ProjectSummary.model_validate(r) for r in records]


@router.get("/{project_id}", response_model=ProjectDetail)
async def get_project(project_id: int, session: DB) -> ProjectDetail:
    project_repo = ProjectRepository(session)
    record = await project_repo.get_by_id(project_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found.",
        )

    report_repo = ReportRepository(session)
    latest = await report_repo.get_latest_for_project(project_id)

    detail = ProjectDetail.model_validate(record)
    if latest:
        detail.latest_report = json.loads(latest.report_json)
    return detail
