from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ProjectRecord


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, record: ProjectRecord) -> ProjectRecord:
        self._session.add(record)
        await self._session.commit()
        await self._session.refresh(record)
        return record

    async def get_by_id(self, project_id: int) -> ProjectRecord | None:
        result = await self._session.execute(
            select(ProjectRecord).where(ProjectRecord.id == project_id)
        )
        return result.scalar_one_or_none()

    async def list_all(self) -> list[ProjectRecord]:
        result = await self._session.execute(
            select(ProjectRecord).order_by(ProjectRecord.analyzed_at.desc())
        )
        return list(result.scalars().all())
