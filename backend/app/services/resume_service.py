"""User-scoped resume analysis persistence, retrieval, and deletion."""

import uuid

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.skill_normalizer import normalize_extracted_profile
from app.core.exceptions import AppException
from app.models.resume import (
    CertificationEntry,
    EducationEntry,
    ExtractedSkill,
    ProjectEntry,
    ResumeAnalysis,
    WorkExperienceEntry,
)
from app.schemas.extraction import (
    CertificationDTO,
    EducationDTO,
    ExperienceDTO,
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    ProjectDTO,
    SavedAnalysisDetailOut,
    SaveExtractedAnalysisRequest,
)


def list_user_analyses(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[ResumeAnalysis], int]:
    """Return paginated resume analysis records strictly owned by user_id."""
    total = (
        db.scalar(
            select(func.count())
            .select_from(ResumeAnalysis)
            .where(ResumeAnalysis.user_id == user_id)
        )
        or 0
    )
    rows = list(
        db.scalars(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.user_id == user_id)
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return rows, int(total)


def get_user_analysis(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
) -> ResumeAnalysis:
    """Fetch a single resume analysis only if owned by user_id; return 404 otherwise."""
    record = db.scalar(
        select(ResumeAnalysis).where(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.user_id == user_id,
        )
    )
    if record is None:
        raise AppException(
            code="ANALYSIS_NOT_FOUND",
            message="Resume analysis record not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return record


def delete_user_analysis(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
) -> None:
    """Delete a resume analysis owned by user_id."""
    record = get_user_analysis(db, user_id, analysis_id)
    db.delete(record)
    db.commit()


def save_reviewed_analysis(
    db: Session,
    user_id: uuid.UUID,
    payload: SaveExtractedAnalysisRequest,
) -> SavedAnalysisDetailOut:
    """Persist user-reviewed structured resume extraction without storing raw files."""
    profile = normalize_extracted_profile(payload.extracted_profile)

    summary_payload = {
        "candidate_name": profile.candidate_name,
        "professional_summary": profile.professional_summary,
        "graduation_year": profile.graduation_year,
        "layout_signals": payload.layout_signals.model_dump(),
        "extracted_profile": profile.model_dump(),
    }

    analysis = ResumeAnalysis(
        user_id=user_id,
        source_filename=payload.source_filename,
        file_type=payload.file_type,
        file_size_bytes=payload.file_size_bytes,
        analysis_status="extracted",
        rubric_used="pending",
        scoring_version="pending",
        total_score=None,
        ats_score=None,
        score_breakdown={},
        ats_diagnostics={},
        structured_summary=summary_payload,
    )
    db.add(analysis)
    db.flush()

    for skill in profile.skills:
        db.add(
            ExtractedSkill(
                analysis_id=analysis.id,
                raw_name=skill.raw_name,
                canonical_name=skill.canonical_name,
                category=skill.category,
                has_evidence=skill.has_evidence,
                evidence_source=skill.evidence_source,
                evidence_snippet=skill.evidence_snippet,
            )
        )

    for edu in profile.education:
        db.add(
            EducationEntry(
                analysis_id=analysis.id,
                degree=edu.degree,
                field_of_study=edu.field_of_study,
                institution=edu.institution,
                start_year=edu.start_year,
                end_year=edu.end_year,
                grade_or_gpa=edu.grade_or_gpa,
                relevant_coursework=edu.relevant_coursework,
            )
        )

    for proj in profile.projects:
        desc_parts = [p for p in [proj.problem_solved, proj.candidate_contribution, proj.outcomes] if p]
        db.add(
            ProjectEntry(
                analysis_id=analysis.id,
                title=proj.title,
                description=" | ".join(desc_parts) or proj.title,
                tech_stack=proj.technologies_used,
                has_quantified_impact=proj.has_quantified_impact,
                has_deployment_or_repo=proj.has_deployment_or_repo,
                complexity_tier=proj.complexity_tier,
            )
        )

    for exp in [*profile.experience, *profile.internships]:
        db.add(
            WorkExperienceEntry(
                analysis_id=analysis.id,
                job_title=exp.job_title,
                organization=exp.organization,
                employment_type=exp.employment_type,
                duration_months=exp.duration_months,
                is_current=exp.is_current,
                has_quantified_impact=exp.has_quantified_impact,
                extracted_responsibilities=exp.responsibilities,
            )
        )

    for cert in [*profile.certifications, *profile.achievements]:
        db.add(
            CertificationEntry(
                analysis_id=analysis.id,
                name=cert.name,
                issuer=cert.issuer,
                issue_year=cert.issue_year,
                entry_type=cert.entry_type,
            )
        )

    db.commit()
    db.refresh(analysis)
    return _to_detail_out(analysis, profile)


def get_user_analysis_detail(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
) -> SavedAnalysisDetailOut:
    """Return full saved structured extraction details scoped to user_id."""
    record = get_user_analysis(db, user_id, analysis_id)
    stored_profile = record.structured_summary.get("extracted_profile")
    if isinstance(stored_profile, dict):
        profile = ExtractedResumeProfileDTO.model_validate(stored_profile)
    else:
        profile = ExtractedResumeProfileDTO(
            candidate_name=record.structured_summary.get("candidate_name"),
            professional_summary=record.structured_summary.get("professional_summary"),
            graduation_year=record.structured_summary.get("graduation_year"),
            skills=[
                ExtractedSkillDTO(
                    raw_name=s.raw_name,
                    canonical_name=s.canonical_name,
                    category=s.category,  # type: ignore[arg-type]
                    has_evidence=s.has_evidence,
                    evidence_source=s.evidence_source or "skills_only",  # type: ignore[arg-type]
                    evidence_snippet=s.evidence_snippet,
                )
                for s in record.skills
            ],
            education=[
                EducationDTO(
                    degree=e.degree,
                    field_of_study=e.field_of_study,
                    institution=e.institution,
                    start_year=e.start_year,
                    end_year=e.end_year,
                    grade_or_gpa=e.grade_or_gpa,
                    relevant_coursework=list(e.relevant_coursework or []),
                )
                for e in record.education_entries
            ],
            projects=[
                ProjectDTO(
                    title=p.title,
                    problem_solved=p.description,
                    technologies_used=list(p.tech_stack or []),
                    has_quantified_impact=p.has_quantified_impact,
                    has_deployment_or_repo=p.has_deployment_or_repo,
                    complexity_tier=p.complexity_tier,
                )
                for p in record.project_entries
            ],
            experience=[
                ExperienceDTO(
                    job_title=w.job_title,
                    organization=w.organization,
                    employment_type=w.employment_type,  # type: ignore[arg-type]
                    duration_months=w.duration_months,
                    is_current=w.is_current,
                    responsibilities=list(w.extracted_responsibilities or []),
                    has_quantified_impact=w.has_quantified_impact,
                )
                for w in record.work_experience_entries
                if w.employment_type != "internship"
            ],
            internships=[
                ExperienceDTO(
                    job_title=w.job_title,
                    organization=w.organization,
                    employment_type="internship",
                    duration_months=w.duration_months,
                    is_current=w.is_current,
                    responsibilities=list(w.extracted_responsibilities or []),
                    has_quantified_impact=w.has_quantified_impact,
                )
                for w in record.work_experience_entries
                if w.employment_type == "internship"
            ],
            certifications=[
                CertificationDTO(
                    name=c.name,
                    issuer=c.issuer,
                    issue_year=c.issue_year,
                    entry_type=c.entry_type,  # type: ignore[arg-type]
                )
                for c in record.certification_entries
                if c.entry_type == "certification"
            ],
            achievements=[
                CertificationDTO(
                    name=c.name,
                    issuer=c.issuer,
                    issue_year=c.issue_year,
                    entry_type=c.entry_type,  # type: ignore[arg-type]
                )
                for c in record.certification_entries
                if c.entry_type != "certification"
            ],
        )
    return _to_detail_out(record, profile)


def _to_detail_out(
    record: ResumeAnalysis,
    profile: ExtractedResumeProfileDTO,
) -> SavedAnalysisDetailOut:
    return SavedAnalysisDetailOut(
        id=record.id,
        source_filename=record.source_filename,
        file_type=record.file_type,
        file_size_bytes=record.file_size_bytes,
        analysis_status=record.analysis_status,
        rubric_used=record.rubric_used,
        scoring_version=record.scoring_version,
        total_score=record.total_score,
        ats_score=record.ats_score,
        structured_summary=record.structured_summary,
        extracted_profile=profile,
        created_at=record.created_at,
    )
