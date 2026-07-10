from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent.parent.parent


class Settings:
    APP_TITLE: str = "Project Health Reporting Agent API"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = (
        "FastAPI backend for deterministic RAG-scored project health reports."
    )

    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'data' / 'project_health.db'}"

    DATA_DIR: Path = BASE_DIR / "data"
    WEEKLY_DIR: Path = BASE_DIR / "outputs" / "weekly"
    MONTHLY_DIR: Path = BASE_DIR / "outputs" / "monthly"

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")


settings = Settings()
