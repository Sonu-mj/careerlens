"""Services for curated job-role templates and user-provided custom job descriptions."""

import uuid

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.ai.jd_parser import parse_job_description_with_ai
from app.core.config import Settings
from app.core.exceptions import AppException
from app.db.seed import seed_job_role_templates
from app.models.job import JobRoleTemplate, UserJobDescription
from app.schemas.matching import CreateJobDescriptionRequest


def list_role_templates(
    db: Session,
    *,
    category: str | None = None,
    seniority: str | None = None,
    search: str | None = None,
) -> list[JobRoleTemplate]:
    """List curated sample job-role templates (auto-seeding idempotently if empty)."""
    if db.scalar(select(JobRoleTemplate.id).limit(1)) is None:
        seed_job_role_templates(db)

    stmt = select(JobRoleTemplate).order_by(JobRoleTemplate.category, JobRoleTemplate.title)
    if category and category.strip():
        stmt = stmt.where(JobRoleTemplate.category.ilike(category.strip()))
    if seniority and seniority.strip():
        stmt = stmt.where(JobRoleTemplate.seniority_level.ilike(seniority.strip()))
    if search and search.strip():
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(JobRoleTemplate.title.ilike(q), JobRoleTemplate.summary.ilike(q))
        )
    return list(db.scalars(stmt).all())


def get_role_template(db: Session, template_id: uuid.UUID) -> JobRoleTemplate:
    """Fetch a single sample job-role template."""
    if db.scalar(select(JobRoleTemplate.id).limit(1)) is None:
        seed_job_role_templates(db)

    tpl = db.scalar(select(JobRoleTemplate).where(JobRoleTemplate.id == template_id))
    if tpl is None:
        raise AppException(
            code="JOB_TEMPLATE_NOT_FOUND",
            message="Job-role template not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return tpl


def create_user_job_description(
    db: Session,
    user_id: uuid.UUID,
    payload: CreateJobDescriptionRequest,
    *,
    settings: Settings,
    ai_client: GeminiClientWrapper | None = None,
) -> UserJobDescription:
    """Parse and persist a user-provided custom job description."""
    parsed = parse_job_description_with_ai(
        payload.raw_jd_text,
        settings=settings,
        ai_client=ai_client,
    )

    jd = UserJobDescription(
        user_id=user_id,
        title=payload.title,
        company_label=payload.company_label.strip() if payload.company_label else None,
        raw_jd_text=payload.raw_jd_text,
        required_skills=parsed.required_skills,
        preferred_skills=parsed.preferred_skills,
        project_keywords=parsed.project_keywords,
        min_experience_months=parsed.min_experience_months,
        required_education_level=parsed.required_education_level,
        parse_status="parsed",
    )
    db.add(jd)
    db.commit()
    db.refresh(jd)
    return jd


def list_user_job_descriptions(db: Session, user_id: uuid.UUID) -> list[UserJobDescription]:
    """List custom job descriptions owned by user_id."""
    return list(
        db.scalars(
            select(UserJobDescription)
            .where(UserJobDescription.user_id == user_id)
            .order_by(UserJobDescription.created_at.desc())
        ).all()
    )


def get_user_job_description(
    db: Session,
    user_id: uuid.UUID,
    jd_id: uuid.UUID,
) -> UserJobDescription:
    """Fetch a custom JD only if owned by user_id; 404 otherwise."""
    jd = db.scalar(
        select(UserJobDescription).where(
            UserJobDescription.id == jd_id,
            UserJobDescription.user_id == user_id,
        )
    )
    if jd is None:
        raise AppException(
            code="JOB_DESCRIPTION_NOT_FOUND",
            message="Custom job description not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return jd


def delete_user_job_description(
    db: Session,
    user_id: uuid.UUID,
    jd_id: uuid.UUID,
) -> None:
    """Delete a custom job description owned by user_id."""
    jd = get_user_job_description(db, user_id, jd_id)
    db.delete(jd)
    db.commit()
