"""ORM models for resume analysis records and supporting structured entities."""

from datetime import datetime
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType
from app.models.user import utcnow


class ResumeAnalysis(Base):
    """Top-level structured resume analysis snapshot (zero raw file bytes stored)."""

    __tablename__ = "resume_analyses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False)
    rubric_used: Mapped[str] = mapped_column(String(32), nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(20), nullable=False)
    total_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ats_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_breakdown: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    ats_diagnostics: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    structured_summary: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="resume_analyses")
    skills: Mapped[list["ExtractedSkill"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
    )
    education_entries: Mapped[list["EducationEntry"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
    )
    project_entries: Mapped[list["ProjectEntry"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
    )
    work_experience_entries: Mapped[list["WorkExperienceEntry"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
    )
    certification_entries: Mapped[list["CertificationEntry"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
    )


class ExtractedSkill(Base):
    """Normalized skill and supporting resume evidence."""

    __tablename__ = "extracted_skills"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    raw_name: Mapped[str] = mapped_column(String(100), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    has_evidence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    evidence_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)

    analysis: Mapped["ResumeAnalysis"] = relationship(back_populates="skills")


class EducationEntry(Base):
    """Extracted education entry for a resume analysis."""

    __tablename__ = "education_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    degree: Mapped[str] = mapped_column(String(160), nullable=False)
    field_of_study: Mapped[str | None] = mapped_column(String(160), nullable=True)
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grade_or_gpa: Mapped[str | None] = mapped_column(String(48), nullable=True)
    relevant_coursework: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)

    analysis: Mapped["ResumeAnalysis"] = relationship(back_populates="education_entries")


class ProjectEntry(Base):
    """Extracted project entry for a resume analysis."""

    __tablename__ = "project_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    tech_stack: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    has_quantified_impact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_deployment_or_repo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    complexity_tier: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    analysis: Mapped["ResumeAnalysis"] = relationship(back_populates="project_entries")


class WorkExperienceEntry(Base):
    """Extracted work or internship experience entry."""

    __tablename__ = "work_experience_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_title: Mapped[str] = mapped_column(String(160), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(200), nullable=True)
    employment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_quantified_impact: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extracted_responsibilities: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)

    analysis: Mapped["ResumeAnalysis"] = relationship(back_populates="work_experience_entries")


class CertificationEntry(Base):
    """Extracted certification, award, or hackathon achievement entry."""

    __tablename__ = "certification_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resume_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    issue_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)

    analysis: Mapped["ResumeAnalysis"] = relationship(back_populates="certification_entries")
