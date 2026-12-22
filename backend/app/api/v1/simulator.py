"""What-If Career Simulator routes (non-mutating projections + explicit confirmation)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.career import (
    ConfirmSimulatedSkillsRequest,
    WhatIfSimulateRequest,
    WhatIfSimulateResponse,
)
from app.schemas.extraction import SavedAnalysisDetailOut
from app.services.career_service import (
    confirm_simulated_skills_to_profile,
    run_what_if_simulation,
)

router = APIRouter(prefix="/simulator", tags=["What-If Career Simulator"])


@router.post(
    "/run",
    response_model=WhatIfSimulateResponse,
    summary="Simulate hypothetical skills against a target job match without mutating profile",
)
async def simulate_skills(
    payload: WhatIfSimulateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WhatIfSimulateResponse:
    """Calculate deterministic projected job match score without altering saved profile."""
    return run_what_if_simulation(db, current_user.id, payload)


@router.post(
    "/confirm-skills",
    response_model=SavedAnalysisDetailOut,
    summary="Explicitly add confirmed skills to the saved resume analysis",
)
async def confirm_skills(
    payload: ConfirmSimulatedSkillsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedAnalysisDetailOut:
    """Update the real saved resume profile only after explicit user confirmation."""
    return confirm_simulated_skills_to_profile(db, current_user.id, payload)
