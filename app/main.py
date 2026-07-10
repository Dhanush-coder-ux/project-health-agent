from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routers import health, projects, reports
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.database import engine
from app.db.models import Base

configure_logging()
logger = logging.getLogger("project_health_agent.app")


async def _create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ready.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _create_tables()
    logger.info("Project Health Reporting Agent API started.")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_TITLE,
        version=settings.APP_VERSION,
        description=settings.APP_DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    settings.MONTHLY_DIR.mkdir(parents=True, exist_ok=True)

    PREFIX = "/api/v1"
    app.include_router(health.router, prefix=PREFIX)
    app.include_router(projects.router, prefix=PREFIX)
    app.include_router(reports.router, prefix=PREFIX)

    return app


app = create_app()
