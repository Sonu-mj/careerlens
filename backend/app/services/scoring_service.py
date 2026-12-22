"""Deterministic scoring orchestration service persisting score & ATS breakdowns."""

import uuid

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.schemas.parser import LayoutSignalsOut
from app.schemas.scoring import (
    ATSCompatibilityReportOut,
    ResumeScoreReportOut,
    ScoreAnalysisRequest,
    ScoredAnalysisResponse,
)
from app.scoring.ats_analyzer import analyze_ats_compatibility
from app.scoring.resume_scorer import score_resume_profile
from app.services.profile_service import get_or_create_profile
from app.services.resume_service import get_user_analysis, get_user_analysis_detail


def score_saved_analysis(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
    payload: ScoreAnalysisRequest,
) -> ScoredAnalysisResponse:
    """Compute and persist deterministic Resume Quality Score and ATS diagnostics."""
    record = get_user_analysis(db, user_id, analysis_id)
    detail = get_user_analysis_detail(db, user_id, analysis_id)
    user_profile = get_or_create_profile(db, user_id)

    raw_layout = record.structured_summary.get("layout_signals")
    layout_signals = (
        LayoutSignalsOut.model_validate(raw_layout) if isinstance(raw_layout, dict) else None
    )

    resume_score = score_resume_profile(
        detail.extracted_profile,
        layout_signals=layout_signals,
        rubric_mode=payload.rubric_mode,
        profile_experience_level=user_profile.experience_level,
    )
    ats_report = analyze_ats_compatibility(
        detail.extracted_profile,
        layout_signals=layout_signals,
        optional_jd_text=payload.optional_jd_text,
    )

    record.analysis_status = "scored"
    record.rubric_used = resume_score.rubric_used
    record.scoring_version = resume_score.scoring_version
    record.total_score = float(resume_score.total_score)
    record.ats_score = float(ats_report.ats_score)
    record.score_breakdown = resume_score.model_dump()
    record.ats_diagnostics = ats_report.model_dump()
    db.commit()
    db.refresh(record)

    return ScoredAnalysisResponse(
        analysis_id=record.id,
        source_filename=record.source_filename,
        resume_score=resume_score,
        ats_report=ats_report,
    )


def get_saved_score_report(
    db: Session,
    user_id: uuid.UUID,
    analysis_id: uuid.UUID,
) -> ScoredAnalysisResponse:
    """Retrieve previously computed deterministic score and ATS report."""
    record = get_user_analysis(db, user_id, analysis_id)
    if not record.score_breakdown or not record.ats_diagnostics:
        raise AppException(
            code="SCORE_NOT_COMPUTED",
            message="Score report has not been generated for this analysis yet.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return ScoredAnalysisResponse(
        analysis_id=record.id,
        source_filename=record.source_filename,
        resume_score=ResumeScoreReportOut.model_validate(record.score_breakdown),
        ats_report=ATSCompatibilityReportOut.model_validate(record.ats_diagnostics),
    )
