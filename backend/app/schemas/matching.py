"""Pydantic v2 schemas for job-role templates, custom JDs, job matching, and skill gaps."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class JobRoleTemplateOut(BaseModel):
    """Curated sample job-role template (explicitly not an open vacancy)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    category: str
    seniority_level: str
    is_sample_template: bool = True
    notice: str = "Sample job-role template for benchmarking — not an open vacancy."
    summary: str
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    project_keywords: list[str] = Field(default_factory=list)
    min_experience_months: int | None = None
    required_education_level: str | None = None


class ParsedJobDescriptionDTO(BaseModel):
    """Structured JD fields validated from Gemini output."""

    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    project_keywords: list[str] = Field(default_factory=list)
    min_experience_months: int | None = Field(default=None, ge=0, le=240)
    required_education_level: Literal["diploma", "bachelors", "masters", "phd", "any"] | None = None


class CreateJobDescriptionRequest(BaseModel):
    """User-submitted custom job description payload."""

    title: str = Field(min_length=2, max_length=160)
    company_label: str | None = Field(default=None, max_length=160)
    raw_jd_text: str = Field(min_length=50, max_length=15000)

    @field_validator("title", "raw_jd_text")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class UserJobDescriptionOut(BaseModel):
    """Persisted user-provided custom job description."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    company_label: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    project_keywords: list[str] = Field(default_factory=list)
    min_experience_months: int | None = None
    required_education_level: str | None = None
    parse_status: str
    created_at: datetime


class EvaluateMatchRequest(BaseModel):
    """Request to evaluate a saved resume analysis against a template or custom JD."""

    analysis_id: uuid.UUID
    job_template_id: uuid.UUID | None = None
    user_jd_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def check_single_target(self) -> "EvaluateMatchRequest":
        has_tpl = self.job_template_id is not None
        has_jd = self.user_jd_id is not None
        if has_tpl == has_jd:
            raise ValueError("Provide exactly one of job_template_id or user_jd_id.")
        return self


class SkillGapOut(BaseModel):
    """Prioritized skill gap item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    skill_name: str
    canonical_name: str
    requirement_type: Literal["required", "preferred"]
    priority_level: Literal["high", "medium", "low"]
    potential_score_gain: float
    rationale: str


class JobMatchResultOut(BaseModel):
    """Complete deterministic job match and skill-gap breakdown."""

    id: uuid.UUID
    analysis_id: uuid.UUID
    job_template_id: uuid.UUID | None = None
    user_jd_id: uuid.UUID | None = None
    target_title: str
    target_source: Literal["sample_template", "custom_jd"]
    matching_version: str
    match_score: float
    applied_weights: dict[str, float]
    component_scores: dict[str, dict]
    demonstrated_skills: list[str] = Field(default_factory=list)
    partially_demonstrated_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    relevant_projects: list[str] = Field(default_factory=list)
    strong_alignment_areas: list[str] = Field(default_factory=list)
    recommended_next_actions: list[str] = Field(default_factory=list)
    skill_gaps: list[SkillGapOut] = Field(default_factory=list)
    created_at: datetime


class RoleRecommendationItemOut(BaseModel):
    """Single recommended curated role template ranked by deterministic match score."""

    template: JobRoleTemplateOut
    match_score: float
    strong_alignment_areas: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    recommended_next_actions: list[str] = Field(default_factory=list)
    component_scores: dict[str, dict] = Field(default_factory=dict)
