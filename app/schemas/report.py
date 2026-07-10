from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class ReportResponse(BaseModel):
    project_id: int
    report: dict[str, Any]
    generated_at: datetime


class PortfolioGenerateResponse(BaseModel):
    project_count: int
    pptx_path: str
    synthesis_path: str
    synthesis: dict[str, Any]
