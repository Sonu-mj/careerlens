"""Orchestration service for deterministic job matching, skill gaps, and role recommendations."""

import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.matching.matcher import MATCHING_VERSION, JobTargetSpec, evaluate_job_match
from app.models.job import JobMatchResult, SkillGap
from app.schemas.matching import (
    EvaluateMatchRequest,
    JobMatchResultOut,
    JobRoleTemplateOut,
    RoleRecommendationItemOut,
    SkillGapOut,
)
from app.services.job_service import (
    get_role_template,
    get_user_job_description,
    list_role_templates,
)
from app.services.resume_service import get_user_analysis_detail


def evaluate_and_save_match(
    db: Session,
    user_id: uuid.UUID,
    payload: EvaluateMatchRequest,
) -> JobMatchResultOut:
    """Evaluate a saved resume analysis against a sample template or custom JD and persist result."""
    analysis_detail = get_user_analysis_detail(db, user_id, payload.analysis_id)

    if payload.job_template_id is not None:
        tpl = get_role_template(db, payload.job_template_id)
        target = JobTargetSpec(
            title=tpl.title,
            seniority_level=tpl.seniority_level,
            required_skills=list(tpl.required_skills or []),
            preferred_skills=list(tpl.preferred_skills or []),
            project_keywords=list(tpl.project_keywords or []),
            min_experience_months=tpl.min_experience_months,
            required_education_level=tpl.required_education_level,
        )
        target_source = "sample_template"
    else:
        assert payload.user_jd_id is not None
        jd = get_user_job_description(db, user_id, payload.user_jd_id)
        target = JobTargetSpec(
            title=jd.title,
            seniority_level="fresher",
            required_skills=list(jd.required_skills or []),
            preferred_skills=list(jd.preferred_skills or []),
            project_keywords=list(jd.project_keywords or []),
            min_experience_months=jd.min_experience_months,
            required_education_level=jd.required_education_level,
        )
        target_source = "custom_jd"

    evaluation = evaluate_job_match(analysis_detail.extracted_profile, target)

    # Store full deterministic component details inside component_scores JSONB for clean retrieval
    stored_components = {
        **evaluation.component_scores,
        "_meta": {
            "target_source": target_source,
            "demonstrated_skills": evaluation.demonstrated_skills,
            "partially_demonstrated_skills": evaluation.partially_demonstrated_skills,
            "missing_required_skills": evaluation.missing_required_skills,
            "missing_preferred_skills": evaluation.missing_preferred_skills,
            "relevant_projects": evaluation.relevant_projects,
            "strong_alignment_areas": evaluation.strong_alignment_areas,
            "recommended_next_actions": evaluation.recommended_next_actions,
        },
    }

    match_row = JobMatchResult(
        user_id=user_id,
        analysis_id=payload.analysis_id,
        job_template_id=payload.job_template_id,
        user_jd_id=payload.user_jd_id,
        target_title=target.title,
        matching_version=MATCHING_VERSION,
        match_score=evaluation.match_score,
        applied_weights=evaluation.applied_weights,
        component_scores=stored_components,
        matched_required_skills=evaluation.matched_required_skills,
        matched_preferred_skills=evaluation.matched_preferred_skills,
    )
    db.add(match_row)
    db.flush()

    gap_rows: list[SkillGap] = []
    for gap in evaluation.skill_gaps:
        row = SkillGap(
            match_result_id=match_row.id,
            skill_name=gap.skill_name,
            canonical_name=gap.canonical_name,
            requirement_type=gap.requirement_type,
            priority_level=gap.priority_level,
            potential_score_gain=gap.potential_score_gain,
            rationale=gap.rationale,
        )
        db.add(row)
        gap_rows.append(row)

    db.commit()
    db.refresh(match_row)
    return _to_match_out(match_row, gap_rows)


def recommend_roles_for_analysis(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
    limit: int = 6,
) -> list[RoleRecommendationItemOut]:
    """Rank curated sample job-role templates deterministically for a saved resume analysis."""
    analysis_detail = get_user_analysis_detail(db, user_id, analysis_id)
    templates = list_role_templates(db)

    scored: list[RoleRecommendationItemOut] = []
    for tpl in templates:
        target = JobTargetSpec(
            title=tpl.title,
            seniority_level=tpl.seniority_level,
            required_skills=list(tpl.required_skills or []),
            preferred_skills=list(tpl.preferred_skills or []),
            project_keywords=list(tpl.project_keywords or []),
            min_experience_months=tpl.min_experience_months,
            required_education_level=tpl.required_education_level,
        )
        ev = evaluate_job_match(analysis_detail.extracted_profile, target)
        scored.append(
            RoleRecommendationItemOut(
                template=JobRoleTemplateOut.model_validate(tpl),
                match_score=ev.match_score,
                strong_alignment_areas=ev.strong_alignment_areas,
                missing_required_skills=ev.missing_required_skills,
                recommended_next_actions=ev.recommended_next_actions,
                component_scores=ev.component_scores,
            )
        )

    scored.sort(key=lambda item: item.match_score, reverse=True)
    return scored[:limit]


def list_user_matches(db: Session, user_id: uuid.UUID) -> list[JobMatchResultOut]:
    """List saved job match results strictly owned by user_id."""
    rows = list(
        db.scalars(
            select(JobMatchResult)
            .where(JobMatchResult.user_id == user_id)
            .order_by(JobMatchResult.created_at.desc())
        ).all()
    )
    return [_to_match_out(row, row.skill_gaps) for row in rows]


def get_user_match(
    db: Session,
    user_id: uuid.UUID,
    match_id: uuid.UUID,
) -> JobMatchResultOut:
    """Fetch a single match result if owned by user_id; 404 otherwise."""
    row = db.scalar(
        select(JobMatchResult).where(
            JobMatchResult.id == match_id,
            JobMatchResult.user_id == user_id,
        )
    )
    if row is None:
        raise AppException(
            code="MATCH_NOT_FOUND",
            message="Job match result not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _to_match_out(row, row.skill_gaps)


def delete_user_match(
    db: Session,
    user_id: uuid.UUID,
    match_id: uuid.UUID,
) -> None:
    """Delete a match result owned by user_id."""
    row = db.scalar(
        select(JobMatchResult).where(
            JobMatchResult.id == match_id,
            JobMatchResult.user_id == user_id,
        )
    )
    if row is None:
        raise AppException(
            code="MATCH_NOT_FOUND",
            message="Job match result not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    db.delete(row)
    db.commit()


def _to_match_out(row: JobMatchResult, gaps: list[SkillGap]) -> JobMatchResultOut:
    raw_components = dict(row.component_scores or {})
    meta = raw_components.pop("_meta", {}) if isinstance(raw_components, dict) else {}
    target_source = "sample_template" if row.job_template_id is not None else "custom_jd"

    return JobMatchResultOut(
        id=row.id,
        analysis_id=row.analysis_id,
        job_template_id=row.job_template_id,
        user_jd_id=row.user_jd_id,
        target_title=row.target_title,
        target_source=meta.get("target_source", target_source),
        matching_version=row.matching_version,
        match_score=row.match_score,
        applied_weights=row.applied_weights,
        component_scores=raw_components,
        demonstrated_skills=meta.get("demonstrated_skills", []),
        partially_demonstrated_skills=meta.get("partially_demonstrated_skills", []),
        missing_required_skills=meta.get("missing_required_skills", []),
        missing_preferred_skills=meta.get("missing_preferred_skills", []),
        relevant_projects=meta.get("relevant_projects", []),
        strong_alignment_areas=meta.get("strong_alignment_areas", []),
        recommended_next_actions=meta.get("recommended_next_actions", []),
        skill_gaps=[SkillGapOut.model_validate(g) for g in gaps],
        created_at=row.created_at,
    )
