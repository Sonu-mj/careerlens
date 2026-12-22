"""Pydantic v2 schemas for stored resume analysis records."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalysisSummaryOut(BaseModel):
    """Summary representation of a stored resume analysis owned by the current user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_filename: str
    file_type: str
    file_size_bytes: int
    analysis_status: str
    rubric_used: str
    scoring_version: str
    total_score: float | None = None
    ats_score: float | None = None
    created_at: datetime


class ResumeAnalysisListOut(BaseModel):
    """Paginated list of user-owned resume analyses."""

    items: list[ResumeAnalysisSummaryOut] = Field(default_factory=list)
    total: int
    limit: int
    offset: int
