from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class NormalizedTask(BaseModel):
    task_name: Optional[str] = None
    status: Optional[str] = None
    completion: Optional[float] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    schedule_variance_days: Optional[float] = None
    schedule_health: Optional[str] = None
    rag: Optional[str] = None
    at_risk: Optional[bool] = None
    on_hold: Optional[bool] = None
    critical: Optional[bool] = None
    comments: Optional[str] = None
    status_comment: Optional[str] = None
    milestone_flag: Optional[bool] = None
    owner: Optional[str] = None
    priority: Optional[str] = None
    area: Optional[str] = None

    model_config = {"extra": "ignore"}


class DataQualityReport(BaseModel):
    total_rows: int = 0
    usable_rows: int = 0
    excel_error_cells: int = 0
    unparseable_cells: int = 0
    missing_key_fields: dict[str, int] = Field(default_factory=dict)
    duplicate_rows: int = 0
    parse_warnings: list[str] = Field(default_factory=list)
    completeness_ratio: float = 0.0
    parse_quality_ratio: float = 0.0


class AIExtractedSignals(BaseModel):
    blockers: list[str] = Field(default_factory=list)
    dependency_risks: list[str] = Field(default_factory=list)
    stakeholder_sentiment: str = "UNKNOWN"
    sentiment_score: int = 50
    urgency: str = "LOW"
    risk_themes: list[str] = Field(default_factory=list)
    source_comment_count: int = 0
    method: str = "fallback"


class SignalScore(BaseModel):
    score: float
    weight: float
    available: bool
    evidence: str


class ProjectMetrics(BaseModel):
    total_tasks: int = 0
    not_started: int = 0
    in_progress: int = 0
    completed: int = 0
    on_hold: int = 0
    at_risk_tasks: int = 0
    critical_tasks: int = 0
    milestone_tasks: int = 0
    pct_complete: Optional[float] = None
    project_start_date: Optional[datetime] = None
    project_end_date: Optional[datetime] = None
    todays_date: Optional[datetime] = None


class WeeklyHealthReport(BaseModel):
    project_name: str
    source_file: str
    rag_status: str
    risk_score: float
    confidence_score: float
    project_completion: Optional[float]
    primary_risk_drivers: list[str]
    executive_summary: str
    recommended_actions: list[str]
    signal_scores: dict[str, SignalScore]
    ai_extracted_signals: AIExtractedSignals
    project_metrics: ProjectMetrics
    data_quality: DataQualityReport
    generated_at: datetime = Field(default_factory=datetime.now)
# models