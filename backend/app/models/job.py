"""ORM models for job-role templates, custom user JDs, job match results, and skill gaps."""

from datetime import datetime
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType
from app.models.user import utcnow


class JobRoleTemplate(Base):
    """Curated sample job-role requirement template (explicitly not a live vacancy)."""

    __tablename__ = "job_role_templates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    seniority_level: Mapped[str] = mapped_column(String(32), nullable=False)
    is_sample_template: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    preferred_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    project_keywords: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    min_experience_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    required_education_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class UserJobDescription(Base):
    """User-provided custom job description parsed into structured requirements."""

    __tablename__ = "user_job_descriptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    company_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    raw_jd_text: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    preferred_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    project_keywords: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    min_experience_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    required_education_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parse_status: Mapped[str] = mapped_column(String(32), default="parsed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class JobMatchResult(Base):
    """Persisted deterministic job match evaluation against a template or custom JD."""

    __tablename__ = "job_match_results"
    __table_args__ = (
        CheckConstraint(
            "(job_template_id IS NOT NULL AND user_jd_id IS NULL) OR "
            "(job_template_id IS NULL AND user_jd_id IS NOT NULL)",
            name="exactly_one_job_target",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_role_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_jd_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_job_descriptions.id", ondelete="CASCADE"),
        nullable=True,
    )
    target_title: Mapped[str] = mapped_column(String(160), nullable=False)
    matching_version: Mapped[str] = mapped_column(String(20), nullable=False)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    applied_weights: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    component_scores: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    matched_required_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    matched_preferred_skills: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    skill_gaps: Mapped[list["SkillGap"]] = relationship(
        back_populates="match_result",
        cascade="all, delete-orphan",
    )


class SkillGap(Base):
    """Prioritized skill gap identified during a job match evaluation."""

    __tablename__ = "skill_gaps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    match_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_match_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    skill_name: Mapped[str] = mapped_column(String(100), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(100), nullable=False)
    requirement_type: Mapped[str] = mapped_column(String(16), nullable=False)
    priority_level: Mapped[str] = mapped_column(String(16), nullable=False)
    potential_score_gain: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    match_result: Mapped["JobMatchResult"] = relationship(back_populates="skill_gaps")


class LearningRecommendation(Base):
    """Personalized learning roadmap task linked to a job match result."""

    __tablename__ = "learning_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    match_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_match_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    skill_gap_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skill_gaps.id", ondelete="CASCADE"),
        nullable=True,
    )
    phase_label: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    action_steps: Mapped[str] = mapped_column(Text, nullable=False)
    project_idea: Mapped[str | None] = mapped_column(String(255), nullable=True)
    estimated_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(24), default="ai_roadmap", nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    details: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
