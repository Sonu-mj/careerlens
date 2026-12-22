"""Pydantic v2 schemas for AI Career Coach, Interview Prep, Roadmap, and What-If Simulator."""

from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator


# --- A. Personalized Learning Roadmap ---


class RoadmapRequest(BaseModel):
    """Request to generate a 7/30/60/90-day prioritized learning roadmap for a match."""

    match_id: uuid.UUID
    plan_days: Literal[7, 30, 60, 90] = 30
    weekly_hours: int = Field(default=10, ge=2, le=50)


class RoadmapTaskDTO(BaseModel):
    """AI-validated roadmap task item."""

    phase_label: str = Field(min_length=1, max_length=48)
    skill_to_develop: str = Field(min_length=1, max_length=100)
    why_it_matters: str = Field(min_length=1, max_length=500)
    learning_objective: str = Field(min_length=1, max_length=500)
    practice_exercise: str = Field(min_length=1, max_length=500)
    mini_project_recommendation: str = Field(min_length=1, max_length=255)
    estimated_hours: int = Field(ge=1, le=200)
    priority_rank: int = Field(default=1, ge=1, le=30)


class RoadmapPlanDTO(BaseModel):
    """Structured AI response wrapper for roadmap generation."""

    tasks: list[RoadmapTaskDTO] = Field(min_length=1, max_length=15)


class RoadmapTaskOut(RoadmapTaskDTO):
    """Persisted roadmap task returned to the client."""

    id: uuid.UUID
    is_completed: bool = False


class RoadmapResponse(BaseModel):
    """Complete learning roadmap response."""

    match_id: uuid.UUID
    target_title: str
    plan_days: Literal[7, 30, 60, 90]
    tasks: list[RoadmapTaskOut] = Field(default_factory=list)
    advisory_note: str = (
        "Recommendations are prioritized by target-role relevance. No external URLs or "
        "official provider endorsements are implied."
    )


class ToggleTaskCompletionRequest(BaseModel):
    """Toggle completion status of a roadmap task."""

    is_completed: bool


# --- B. AI Resume Improvement Assistant ---


AssistantPromptType = Literal[
    "improve_summary",
    "improve_projects",
    "stronger_bullets",
    "identify_weak_areas",
    "recommend_projects",
    "explain_missing_skills",
    "job_tailored_improvements",
    "custom_question",
]


class ResumeAssistantRequest(BaseModel):
    """Request grounded career assistant feedback on a saved resume analysis."""

    analysis_id: uuid.UUID
    match_id: uuid.UUID | None = None
    prompt_type: AssistantPromptType = "improve_summary"
    question: str | None = Field(default=None, max_length=1000)


class BulletSuggestionDTO(BaseModel):
    """Grounded rewrite suggestion preserving actual candidate facts."""

    section: str = Field(min_length=1, max_length=80)
    original_text: str = Field(min_length=1, max_length=600)
    suggested_rewrite: str = Field(min_length=1, max_length=800)
    rationale: str = Field(min_length=1, max_length=500)
    verification_prompt: str = Field(min_length=1, max_length=400)


class ResumeAssistantPlanDTO(BaseModel):
    """Structured AI response wrapper for resume assistant."""

    answer: str = Field(min_length=1, max_length=3000)
    suggestions: list[BulletSuggestionDTO] = Field(default_factory=list)


class ResumeAssistantResponse(BaseModel):
    """Grounded assistant response with explicit user-verification notice."""

    analysis_id: uuid.UUID
    prompt_type: AssistantPromptType
    answer: str
    suggestions: list[BulletSuggestionDTO] = Field(default_factory=list)
    verification_notice: str = (
        "Please verify every suggested statement against your actual experience before adding "
        "it to your resume. Never include unverified metrics, outcomes, or claims."
    )


# --- C. Interview Preparation ---


InterviewCategory = Literal[
    "technical",
    "conceptual",
    "project_based",
    "scenario_based",
    "hr",
]


class InterviewPrepRequest(BaseModel):
    """Request tailored interview practice questions."""

    analysis_id: uuid.UUID
    match_id: uuid.UUID | None = None
    difficulty: Literal["fresher", "junior", "mid"] = "fresher"


class InterviewQuestionDTO(BaseModel):
    """Single practice interview question with optional sample answer & explanation."""

    category: InterviewCategory
    question: str = Field(min_length=1, max_length=600)
    focus_area: str = Field(min_length=1, max_length=160)
    sample_answer: str | None = Field(default=None, max_length=1500)
    explanation: str | None = Field(default=None, max_length=800)


class InterviewPrepPlanDTO(BaseModel):
    """Structured AI response wrapper for interview question generation."""

    questions: list[InterviewQuestionDTO] = Field(min_length=1, max_length=20)


class InterviewPrepResponse(BaseModel):
    """Interview preparation response with non-guarantee disclaimer."""

    analysis_id: uuid.UUID
    target_title: str | None = None
    questions: list[InterviewQuestionDTO] = Field(default_factory=list)
    disclaimer: str = (
        "These practice questions are generated from your saved resume and target role for "
        "preparation only; they do not represent guaranteed actual interview questions."
    )


# --- D. What-If Career Simulator ---


class WhatIfSimulateRequest(BaseModel):
    """Run deterministic What-If simulation with hypothetical added skills."""

    analysis_id: uuid.UUID
    match_id: uuid.UUID
    hypothetical_skills: list[str] = Field(min_length=1, max_length=20)

    @field_validator("hypothetical_skills")
    @classmethod
    def clean_skills(cls, value: list[str]) -> list[str]:
        cleaned = [s.strip() for s in value if s and s.strip()]
        if not cleaned:
            raise ValueError("Provide at least one hypothetical skill to simulate.")
        return cleaned


class WhatIfSimulateResponse(BaseModel):
    """Non-destructive projection comparing current vs simulated job match."""

    analysis_id: uuid.UUID
    match_id: uuid.UUID
    target_title: str
    current_match_score: float
    simulated_match_score: float
    match_score_delta: float
    added_skills: list[str] = Field(default_factory=list)
    addressed_requirements: list[str] = Field(default_factory=list)
    remaining_gaps: list[str] = Field(default_factory=list)
    projection_notice: str = (
        "Simulated scores are deterministic projections for career planning only—not "
        "employment guarantees. Your saved resume profile has not been modified."
    )


class ConfirmSimulatedSkillsRequest(BaseModel):
    """Explicit user confirmation to add verified skills to the real saved resume profile."""

    analysis_id: uuid.UUID
    confirmed_skills: list[str] = Field(min_length=1, max_length=20)
    confirm_update: bool = Field(
        description="Must be explicitly true to update the real saved resume profile."
    )

    @field_validator("confirm_update")
    @classmethod
    def must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Explicit confirmation (confirm_update=true) is required.")
        return value
