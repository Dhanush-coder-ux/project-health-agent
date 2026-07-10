"""
API integration tests for the FastAPI backend.

Uses httpx.AsyncClient with an in-memory SQLite database so tests are
self-contained and deterministic - the real pipeline still runs.

Run: pytest tests/test_api.py -v
"""
from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

sys.path.insert(0, str(Path(__file__).parent.parent))

# Use in-memory SQLite for tests (isolated, no leftover state)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Patch settings BEFORE importing the app so engine points to test DB
import app.core.config as _config_mod  # noqa: E402

_config_mod.settings.DATABASE_URL = TEST_DATABASE_URL
# Also ensure DATA_DIR exists for temp file writes during tests
_config_mod.settings.DATA_DIR.mkdir(parents=True, exist_ok=True)

from app.db.database import get_db  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.main import app  # noqa: E402

# ──────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────

test_engine = create_async_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSession = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(autouse=True, scope="function")
async def setup_db():
    """Create all tables before each test and drop afterwards."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture()
async def client():
    """Async HTTP client wired to test DB session."""

    async def override_get_db():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


def _find_sample_xlsx() -> Path | None:
    data_dir = Path(__file__).parent.parent / "data"
    xlsx = list(data_dir.glob("*.xlsx"))
    return xlsx[0] if xlsx else None


# ──────────────────────────────────────────────────────────────
# Tests
# ──────────────────────────────────────────────────────────────


async def test_health_check(client: AsyncClient):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "Project Health" in body["service"]


async def test_list_projects_empty(client: AsyncClient):
    resp = await client.get("/api/v1/projects")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_analyze_rejects_non_xlsx(client: AsyncClient):
    fake = BytesIO(b"not an excel file")
    resp = await client.post(
        "/api/v1/projects/analyze",
        files={"file": ("plan.csv", fake, "text/csv")},
    )
    assert resp.status_code == 422


async def test_analyze_rejects_empty_file(client: AsyncClient):
    empty = BytesIO(b"")
    resp = await client.post(
        "/api/v1/projects/analyze",
        files={"file": ("plan.xlsx", empty, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resp.status_code == 422


async def test_get_project_not_found(client: AsyncClient):
    resp = await client.get("/api/v1/projects/9999")
    assert resp.status_code == 404


async def test_get_report_not_found(client: AsyncClient):
    resp = await client.get("/api/v1/reports/9999")
    assert resp.status_code == 404


async def test_portfolio_generate_requires_reports(client: AsyncClient):
    """Should 422 when no reports exist yet."""
    resp = await client.post("/api/v1/reports/portfolio/generate")
    assert resp.status_code == 422


@pytest.mark.skipif(_find_sample_xlsx() is None, reason="No sample .xlsx in data/")
async def test_full_analysis_pipeline(client: AsyncClient):
    """
    Full round-trip test: upload real Excel → analyze → verify RAG fields,
    then retrieve project and report from DB.
    """
    xlsx_path = _find_sample_xlsx()
    xlsx_bytes = xlsx_path.read_bytes()

    # 1. Upload and analyze
    resp = await client.post(
        "/api/v1/projects/analyze",
        files={
            "file": (
                xlsx_path.name,
                BytesIO(xlsx_bytes),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()

    # Verify required report fields are present
    assert "rag_status" in body
    assert body["rag_status"] in {"GREEN", "AMBER", "RED"}
    assert "risk_score" in body
    assert 0 <= body["risk_score"] <= 100
    assert "confidence_score" in body
    assert 0 <= body["confidence_score"] <= 100
    assert "signal_scores" in body
    assert "project_id" in body

    project_id = body["project_id"]

    # 2. List projects
    resp2 = await client.get("/api/v1/projects")
    assert resp2.status_code == 200
    projects = resp2.json()
    assert len(projects) == 1
    assert projects[0]["rag_status"] in {"GREEN", "AMBER", "RED"}

    # 3. Get single project
    resp3 = await client.get(f"/api/v1/projects/{project_id}")
    assert resp3.status_code == 200
    proj = resp3.json()
    assert proj["project_name"] == body["project_name"]
    assert proj["latest_report"] is not None

    # 4. Get report
    resp4 = await client.get(f"/api/v1/reports/{project_id}")
    assert resp4.status_code == 200
    report = resp4.json()
    assert report["project_id"] == project_id
    assert "rag_status" in report["report"]

    # 5. Portfolio generation
    resp5 = await client.post("/api/v1/reports/portfolio/generate")
    assert resp5.status_code == 200
    portfolio = resp5.json()
    assert portfolio["project_count"] == 1
    assert portfolio["pptx_path"].endswith(".pptx")
    assert "synthesis" in portfolio
