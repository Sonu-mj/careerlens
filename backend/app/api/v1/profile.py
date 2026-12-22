"""Candidate profile routes scoped to the authenticated user."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import ProfileOut, ProfileUpdateRequest
from app.services.profile_service import get_or_create_profile, update_profile

router = APIRouter(prefix="/profile", tags=["Candidate Profile"])


@router.get("", response_model=ProfileOut, summary="Get candidate profile")
async def read_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Retrieve the authenticated user's candidate profile."""
    profile = get_or_create_profile(db, current_user.id)
    return ProfileOut.model_validate(profile)


@router.put("", response_model=ProfileOut, summary="Update candidate profile")
async def save_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Update the authenticated user's candidate profile preferences."""
    profile = update_profile(db, current_user.id, payload)
    return ProfileOut.model_validate(profile)
