"""Pydantic v2 schemas for deterministic resume scoring and ATS compatibility reports."""

from typing import Literal
import uuid

from pydantic import BaseModel, Field


class CategoryScoreOut(BaseModel):
    """Explainable deterministic score for a single rubric category."""

    rule_id: str
    key: str
    label: str
    awarded_points: float = Field(ge=0.0)
    max_points: float = Field(ge=0.0)
    explanation: str
    positive_findings: list[str] = Field(default_factory=list)
    improvement_opportunities: list[str] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)


class ResumeScoreReportOut(BaseModel):
    """Complete deterministic Resume Quality Score report (0–100)."""

    total_score: int = Field(ge=0, le=100)
    rubric_used: Literal["fresher_v1", "standard_v1"]
    scoring_version: str = "v1.0.0"
    categories: list[CategoryScoreOut] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    improvement_checklist: list[str] = Field(default_factory=list)


class ATSIssueOut(BaseModel):
    """Single deterministic ATS compatibility check result."""

    key: str
    title: str
    passed: bool
    severity: Literal["critical", "warning", "info"]
    message: str
    suggested_correction: str | None = None
    supporting_evidence: list[str] = Field(default_factory=list)


class ATSCompatibilityReportOut(BaseModel):
    """Independent ATS compatibility assessment with explicit limitation disclosure."""

    ats_score: int = Field(ge=0, le=100)
    overall_status: Literal["good", "fair", "needs_work"]
    issues: list[ATSIssueOut] = Field(default_factory=list)
    limitation_notice: str


class ScoreAnalysisRequest(BaseModel):
    """Request payload to run deterministic scoring and ATS checks on a saved analysis."""

    rubric_mode: Literal["auto", "fresher_v1", "standard_v1"] = "auto"
    optional_jd_text: str | None = Field(default=None, max_length=15000)


class ScoredAnalysisResponse(BaseModel):
    """Combined deterministic Resume Score + ATS Compatibility response."""

    analysis_id: uuid.UUID
    source_filename: str
    resume_score: ResumeScoreReportOut
    ats_report: ATSCompatibilityReportOut
