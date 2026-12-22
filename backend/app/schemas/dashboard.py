"""Pydantic v2 schemas for dashboard aggregation and analysis history."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field

from app.schemas.resume import ResumeAnalysisSummaryOut


class ScoreTrendPointOut(BaseModel):
    """Chronological resume and ATS score snapshot for Recharts."""

    analysis_id: uuid.UUID
    source_filename: str
    created_at: datetime
    resume_score: float | None = None
    ats_score: float | None = None


class BestMatchSummaryOut(BaseModel):
    """Top saved job match summary for dashboard."""

    match_id: uuid.UUID
    analysis_id: uuid.UUID
    target_title: str
    match_score: float
    created_at: datetime


class RoadmapProgressOut(BaseModel):
    """Aggregate completion progress across saved roadmap tasks."""

    completed: int = 0
    total: int = 0
    percent: int = 0


class DashboardSummaryOut(BaseModel):
    """Aggregated user dashboard metrics derived strictly from real saved data."""

    total_analyses: int = 0
    latest_resume_score: float | None = None
    latest_ats_score: float | None = None
    current_career_goal: str | None = None
    best_matching_roles: list[BestMatchSummaryOut] = Field(default_factory=list)
    strongest_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    roadmap_progress: RoadmapProgressOut = Field(default_factory=RoadmapProgressOut)
    recent_analyses: list[ResumeAnalysisSummaryOut] = Field(default_factory=list)
    score_trends: list[ScoreTrendPointOut] = Field(default_factory=list)


class HistoryItemOut(BaseModel):
    """Unified history item for saved resume analyses."""

    id: uuid.UUID
    source_filename: str
    file_type: str
    analysis_status: str
    rubric_used: str
    total_score: float | None = None
    ats_score: float | None = None
    created_at: datetime
