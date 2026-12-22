"""AI Career Coach routes: learning roadmaps, resume assistant, and interview prep."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.api.deps import get_current_user
from app.api.v1.resumes import get_gemini_client
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limit_ai
from app.db.session import get_db
from app.models.user import User
from app.schemas.career import (
    InterviewPrepRequest,
    InterviewPrepResponse,
    ResumeAssistantRequest,
    ResumeAssistantResponse,
    RoadmapRequest,
    RoadmapResponse,
    RoadmapTaskOut,
    ToggleTaskCompletionRequest,
)
from app.services.career_service import (
    create_and_save_roadmap,
    get_saved_roadmap,
    run_interview_prep,
    run_resume_assistant,
    toggle_roadmap_task_completion,
)

router = APIRouter(prefix="/career", tags=["AI Career Coach"])


@router.post(
    "/roadmap",
    response_model=RoadmapResponse,
    dependencies=[Depends(rate_limit_ai)],
    summary="Generate and persist a 7/30/60/90-day personalized learning roadmap",
)
async def create_roadmap(
    payload: RoadmapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_client: GeminiClientWrapper = Depends(get_gemini_client),
) -> RoadmapResponse:
    """Generate prioritized roadmap tasks grounded in user's match and skill gaps."""
    return create_and_save_roadmap(
        db,
        current_user.id,
        payload,
        settings=settings,
        ai_client=ai_client,
    )


@router.get(
    "/roadmap/{match_id}",
    response_model=RoadmapResponse,
    summary="Get saved learning roadmap for a match",
)
async def read_roadmap(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapResponse:
    """Return persisted roadmap tasks for a user-owned match."""
    return get_saved_roadmap(db, current_user.id, match_id)


@router.patch(
    "/roadmap/tasks/{task_id}",
    response_model=RoadmapTaskOut,
    summary="Mark a roadmap task complete or incomplete",
)
async def update_task_completion(
    task_id: uuid.UUID,
    payload: ToggleTaskCompletionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoadmapTaskOut:
    """Toggle completion status on a user-owned roadmap task."""
    return toggle_roadmap_task_completion(db, current_user.id, task_id, payload.is_completed)


@router.post(
    "/resume-assistant",
    response_model=ResumeAssistantResponse,
    dependencies=[Depends(rate_limit_ai)],
    summary="Run grounded AI resume improvement assistant",
)
async def resume_assistant(
    payload: ResumeAssistantRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_client: GeminiClientWrapper = Depends(get_gemini_client),
) -> ResumeAssistantResponse:
    """Provide grounded resume improvement suggestions without inventing facts or metrics."""
    return run_resume_assistant(
        db,
        current_user.id,
        payload,
        settings=settings,
        ai_client=ai_client,
    )


@router.post(
    "/interview-questions",
    response_model=InterviewPrepResponse,
    dependencies=[Depends(rate_limit_ai)],
    summary="Generate tailored practice interview questions",
)
async def interview_questions(
    payload: InterviewPrepRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_client: GeminiClientWrapper = Depends(get_gemini_client),
) -> InterviewPrepResponse:
    """Generate technical, conceptual, project, scenario, and HR practice questions."""
    return run_interview_prep(
        db,
        current_user.id,
        payload,
        settings=settings,
        ai_client=ai_client,
    )
