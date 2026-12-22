"""Job-role catalog templates and user-provided custom job description routes."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.api.deps import get_current_user
from app.api.v1.resumes import get_gemini_client
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.matching import (
    CreateJobDescriptionRequest,
    JobRoleTemplateOut,
    UserJobDescriptionOut,
)
from app.services.job_service import (
    create_user_job_description,
    delete_user_job_description,
    get_role_template,
    get_user_job_description,
    list_role_templates,
    list_user_job_descriptions,
)

router = APIRouter(prefix="/jobs", tags=["Job Catalog & Custom JDs"])


@router.get(
    "/templates",
    response_model=list[JobRoleTemplateOut],
    summary="List curated sample job-role templates",
)
async def get_templates(
    category: str | None = Query(default=None),
    seniority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobRoleTemplateOut]:
    """Return curated sample job-role requirement templates (not live vacancies)."""
    rows = list_role_templates(db, category=category, seniority=seniority, search=search)
    return [JobRoleTemplateOut.model_validate(r) for r in rows]


@router.get(
    "/templates/{template_id}",
    response_model=JobRoleTemplateOut,
    summary="Get sample job-role template details",
)
async def get_template_detail(
    template_id: uuid.UUID,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobRoleTemplateOut:
    """Return a single curated sample job-role template."""
    return JobRoleTemplateOut.model_validate(get_role_template(db, template_id))


@router.post(
    "/descriptions",
    response_model=UserJobDescriptionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Parse and save a user-provided custom job description",
)
async def create_custom_jd(
    payload: CreateJobDescriptionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_client: GeminiClientWrapper = Depends(get_gemini_client),
) -> UserJobDescriptionOut:
    """Extract structured requirements from pasted JD text and save under user account."""
    jd = create_user_job_description(
        db,
        current_user.id,
        payload,
        settings=settings,
        ai_client=ai_client,
    )
    return UserJobDescriptionOut.model_validate(jd)


@router.get(
    "/descriptions",
    response_model=list[UserJobDescriptionOut],
    summary="List user's saved custom job descriptions",
)
async def list_custom_jds(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserJobDescriptionOut]:
    """List custom JDs owned by the authenticated user."""
    return [
        UserJobDescriptionOut.model_validate(r)
        for r in list_user_job_descriptions(db, current_user.id)
    ]


@router.get(
    "/descriptions/{jd_id}",
    response_model=UserJobDescriptionOut,
    summary="Get a custom job description owned by current user",
)
async def get_custom_jd(
    jd_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserJobDescriptionOut:
    """Return a single custom JD if owned by current user; 404 otherwise."""
    return UserJobDescriptionOut.model_validate(
        get_user_job_description(db, current_user.id, jd_id)
    )


@router.delete(
    "/descriptions/{jd_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a custom job description owned by current user",
)
async def delete_custom_jd(
    jd_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned custom job description."""
    delete_user_job_description(db, current_user.id, jd_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
