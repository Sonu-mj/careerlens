"""Pydantic v2 schemas for Gemini AI structured resume extraction and user-reviewed persistence."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field

from app.schemas.parser import DetectedSectionOut, LayoutSignalsOut

SkillCategory = Literal[
    "programming_language",
    "framework",
    "database",
    "ai_ml",
    "data_science",
    "cloud_platform",
    "devops",
    "tool",
    "soft_skill",
]

ConfidenceLevel = Literal["high", "medium", "low"]


class ExtractedSkillDTO(BaseModel):
    """Normalized skill with supporting resume evidence and provenance."""

    raw_name: str = Field(min_length=1, max_length=100)
    canonical_name: str = Field(min_length=1, max_length=100)
    category: SkillCategory
    has_evidence: bool = False
    evidence_source: Literal[
        "project", "experience", "internship", "certification", "education", "skills_only"
    ] = "skills_only"
    evidence_snippet: str | None = Field(default=None, max_length=500)
    source_section: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1)
    confidence: ConfidenceLevel = "medium"


class EducationDTO(BaseModel):
    """Extracted education entry with provenance."""

    degree: str = Field(min_length=1, max_length=160)
    field_of_study: str | None = Field(default=None, max_length=160)
    institution: str | None = Field(default=None, max_length=200)
    start_year: int | None = Field(default=None, ge=1950, le=2035)
    end_year: int | None = Field(default=None, ge=1950, le=2035)
    grade_or_gpa: str | None = Field(default=None, max_length=48)
    relevant_coursework: list[str] = Field(default_factory=list)
    evidence_snippet: str | None = Field(default=None, max_length=500)
    source_section: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1)
    confidence: ConfidenceLevel = "medium"


class ProjectDTO(BaseModel):
    """Extracted project entry capturing problem, stack, contribution, and outcomes."""

    title: str = Field(min_length=1, max_length=200)
    problem_solved: str = Field(default="", max_length=1000)
    technologies_used: list[str] = Field(default_factory=list)
    candidate_contribution: str = Field(default="", max_length=1000)
    outcomes: str | None = Field(default=None, max_length=600)
    has_quantified_impact: bool = False
    has_deployment_or_repo: bool = False
    complexity_tier: int = Field(default=1, ge=1, le=3)
    evidence_snippet: str | None = Field(default=None, max_length=500)
    source_section: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1)
    confidence: ConfidenceLevel = "medium"


class ExperienceDTO(BaseModel):
    """Extracted work experience or internship entry."""

    job_title: str = Field(min_length=1, max_length=160)
    organization: str | None = Field(default=None, max_length=200)
    employment_type: Literal["full_time", "internship", "part_time", "freelance"] = "full_time"
    duration_months: int = Field(default=0, ge=0, le=600)
    is_current: bool = False
    responsibilities: list[str] = Field(default_factory=list)
    has_quantified_impact: bool = False
    evidence_snippet: str | None = Field(default=None, max_length=500)
    source_section: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1)
    confidence: ConfidenceLevel = "medium"


class CertificationDTO(BaseModel):
    """Extracted certification, award, or achievement entry."""

    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=160)
    issue_year: int | None = Field(default=None, ge=1970, le=2035)
    entry_type: Literal["certification", "achievement", "hackathon", "award"] = "certification"
    evidence_snippet: str | None = Field(default=None, max_length=500)
    source_section: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1)
    confidence: ConfidenceLevel = "medium"


class ExtractedResumeProfileDTO(BaseModel):
    """Complete structured candidate representation validated from Gemini JSON output."""

    candidate_name: str | None = Field(default=None, max_length=160)
    professional_summary: str | None = Field(default=None, max_length=2000)
    graduation_year: int | None = Field(default=None, ge=1950, le=2035)
    skills: list[ExtractedSkillDTO] = Field(default_factory=list)
    education: list[EducationDTO] = Field(default_factory=list)
    experience: list[ExperienceDTO] = Field(default_factory=list)
    internships: list[ExperienceDTO] = Field(default_factory=list)
    projects: list[ProjectDTO] = Field(default_factory=list)
    certifications: list[CertificationDTO] = Field(default_factory=list)
    achievements: list[CertificationDTO] = Field(default_factory=list)


class ExtractResumeResponse(BaseModel):
    """Response returned by POST /api/v1/resumes/extract for user review before saving."""

    source_filename: str
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int = Field(ge=1)
    layout_signals: LayoutSignalsOut
    sections: list[DetectedSectionOut] = Field(default_factory=list)
    extracted_profile: ExtractedResumeProfileDTO
    privacy_notice: str


class SaveExtractedAnalysisRequest(BaseModel):
    """User-reviewed and optionally corrected extraction payload to persist."""

    source_filename: str = Field(min_length=1, max_length=255)
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int = Field(ge=1)
    layout_signals: LayoutSignalsOut
    extracted_profile: ExtractedResumeProfileDTO


class SavedAnalysisDetailOut(BaseModel):
    """Persisted structured analysis returned after user approval or detail lookup."""

    id: uuid.UUID
    source_filename: str
    file_type: str
    file_size_bytes: int
    analysis_status: str
    rubric_used: str
    scoring_version: str
    total_score: float | None = None
    ats_score: float | None = None
    structured_summary: dict = Field(default_factory=dict)
    extracted_profile: ExtractedResumeProfileDTO
    created_at: datetime
