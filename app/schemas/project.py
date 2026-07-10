from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ProjectSummary(BaseModel):
    id: int
    project_name: str
    source_file: str
    rag_status: str
    risk_score: float
    confidence_score: float
    project_completion: Optional[float]
    analyzed_at: datetime

    model_config = {"from_attributes": True}


class ProjectDetail(ProjectSummary):
    latest_report: Optional[dict] = None
