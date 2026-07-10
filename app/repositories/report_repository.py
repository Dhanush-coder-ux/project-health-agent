from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ReportRecord


class ReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, record: ReportRecord) -> ReportRecord:
        self._session.add(record)
        await self._session.commit()
        await self._session.refresh(record)
        return record

    async def get_latest_for_project(self, project_id: int) -> ReportRecord | None:
        result = await self._session.execute(
            select(ReportRecord)
            .where(ReportRecord.project_id == project_id)
            .order_by(ReportRecord.generated_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_all(self) -> list[ReportRecord]:
        result = await self._session.execute(
            select(ReportRecord).order_by(ReportRecord.generated_at.desc())
        )
        return list(result.scalars().all())
