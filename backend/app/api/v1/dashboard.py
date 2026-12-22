"""Dashboard summary and analysis history endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import DashboardSummaryOut, HistoryItemOut
from app.services.dashboard_service import get_analysis_history, get_dashboard_summary

router = APIRouter(tags=["Dashboard & History"])


@router.get("/dashboard/summary", response_model=DashboardSummaryOut, summary="Get user dashboard summary")
async def read_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryOut:
    """Return real aggregated scores, trends, top matches, and roadmap progress."""
    return get_dashboard_summary(db, current_user.id)


@router.get("/history", response_model=list[HistoryItemOut], summary="List saved analysis history")
async def read_history(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HistoryItemOut]:
    """Return chronological saved resume analyses owned by current user."""
    return get_analysis_history(db, current_user.id, limit=limit, offset=offset)
