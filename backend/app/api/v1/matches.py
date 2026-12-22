"""Job matching, role recommendations, and skill-gap analysis routes."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.matching import (
    EvaluateMatchRequest,
    JobMatchResultOut,
    RoleRecommendationItemOut,
)
from app.services.match_service import (
    delete_user_match,
    evaluate_and_save_match,
    get_user_match,
    list_user_matches,
    recommend_roles_for_analysis,
)

router = APIRouter(prefix="/matches", tags=["Job Matching & Skill Gaps"])


@router.post(
    "/evaluate",
    response_model=JobMatchResultOut,
    status_code=status.HTTP_201_CREATED,
    summary="Run deterministic job match and skill-gap evaluation",
)
async def evaluate_match(
    payload: EvaluateMatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobMatchResultOut:
    """Compare a saved resume analysis against a sample template or custom JD."""
    return evaluate_and_save_match(db, current_user.id, payload)


@router.post(
    "/recommendations",
    response_model=list[RoleRecommendationItemOut],
    summary="Rank curated sample job-role templates for a saved resume analysis",
)
async def recommend_roles(
    analysis_id: uuid.UUID = Query(...),
    limit: int = Query(default=6, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoleRecommendationItemOut]:
    """Return top matching sample role templates with alignment and next actions."""
    return recommend_roles_for_analysis(db, current_user.id, analysis_id, limit=limit)


@router.get(
    "",
    response_model=list[JobMatchResultOut],
    summary="List authenticated user's job match results",
)
async def list_matches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobMatchResultOut]:
    """List saved match results scoped strictly to the current user."""
    return list_user_matches(db, current_user.id)


@router.get(
    "/{match_id}",
    response_model=JobMatchResultOut,
    summary="Get a single job match result owned by current user",
)
async def get_match(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobMatchResultOut:
    """Return a single match result if owned by current user; 404 otherwise."""
    return get_user_match(db, current_user.id, match_id)


@router.delete(
    "/{match_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a job match result owned by current user",
)
async def delete_match(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a user-owned job match result."""
    delete_user_match(db, current_user.id, match_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
