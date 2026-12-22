"""Candidate profile business logic scoped strictly to the authenticated user."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import CandidateProfile
from app.schemas.auth import ProfileUpdateRequest


def get_or_create_profile(db: Session, user_id: uuid.UUID) -> CandidateProfile:
    """Retrieve the authenticated user's profile, creating defaults if missing."""
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    if profile is None:
        profile = CandidateProfile(
            user_id=user_id,
            experience_level="fresher",
            preferred_rubric="auto",
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(
    db: Session,
    user_id: uuid.UUID,
    payload: ProfileUpdateRequest,
) -> CandidateProfile:
    """Update candidate profile preferences for the authenticated user."""
    profile = get_or_create_profile(db, user_id)
    profile.target_role = payload.target_role
    profile.experience_level = payload.experience_level
    profile.preferred_rubric = payload.preferred_rubric
    profile.graduation_year = payload.graduation_year
    profile.current_status = payload.current_status
    db.commit()
    db.refresh(profile)
    return profile
