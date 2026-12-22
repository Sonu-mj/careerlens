"""User-scoped resume parsing, AI extraction, and analysis record routes."""

from io import BytesIO
import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.ai.resume_extractor import extract_resume_profile
from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.job import JobMatchResult, LearningRecommendation
from app.models.user import User
from app.reports.pdf_generator import generate_analysis_pdf_bytes
from app.schemas.extraction import (
    ExtractResumeResponse,
    SavedAnalysisDetailOut,
    SaveExtractedAnalysisRequest,
)
from app.schemas.parser import ParsedResumeOut
from app.schemas.resume import ResumeAnalysisListOut, ResumeAnalysisSummaryOut
from app.schemas.scoring import (
    ATSCompatibilityReportOut,
    ResumeScoreReportOut,
    ScoreAnalysisRequest,
    ScoredAnalysisResponse,
)
from app.services.career_service import _to_task_out
from app.services.match_service import _to_match_out
from app.services.parser_service import parse_uploaded_resume
from app.services.resume_service import (
    delete_user_analysis,
    get_user_analysis,
    get_user_analysis_detail,
    list_user_analyses,
    save_reviewed_analysis,
)
from app.services.scoring_service import get_saved_score_report, score_saved_analysis

router = APIRouter(prefix="/resumes", tags=["Resume Records & Parsing"])


def get_gemini_client(settings: Settings = Depends(get_settings)) -> GeminiClientWrapper:
    """Dependency provider for GeminiClientWrapper (easily overridden in tests)."""
    return GeminiClientWrapper(settings)


@router.post(
    "/parse",
    response_model=ParsedResumeOut,
    status_code=status.HTTP_200_OK,
    summary="Validate and parse PDF/DOCX resume in memory without Gemini or disk storage",
)
async def parse_resume_upload(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ParsedResumeOut:
    """Extract text, page metadata, layout signals, and section candidates in memory."""
    return await parse_uploaded_resume(file, settings=settings)


@router.post(
    "/extract",
    response_model=ExtractResumeResponse,
    status_code=status.HTTP_200_OK,
    summary="Parse resume in memory and extract structured intelligence via Gemini for review",
)
async def extract_resume_intelligence(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    ai_client: GeminiClientWrapper = Depends(get_gemini_client),
) -> ExtractResumeResponse:
    """Run Phase 03 parser followed by Gemini structured extraction (no DB write until user reviews)."""
    parsed = await parse_uploaded_resume(file, settings=settings)
    profile = extract_resume_profile(parsed, settings=settings, ai_client=ai_client)
    return ExtractResumeResponse(
        source_filename=parsed.source_filename,
        file_type=parsed.file_type,
        file_size_bytes=parsed.file_size_bytes,
        layout_signals=parsed.layout_signals,
        sections=parsed.sections,
        extracted_profile=profile,
        privacy_notice=parsed.privacy_notice,
    )


@router.post(
    "/analyses",
    response_model=SavedAnalysisDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Save user-reviewed structured resume extraction to authenticated account",
)
async def save_analysis(
    payload: SaveExtractedAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedAnalysisDetailOut:
    """Persist approved structured extraction (never stores raw PDF/DOCX)."""
    return save_reviewed_analysis(db, current_user.id, payload)


@router.get(
    "/analyses",
    response_model=ResumeAnalysisListOut,
    summary="List authenticated user's resume analysis records",
)
async def list_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisListOut:
    """Return paginated resume analysis records belonging strictly to the current user."""
    rows, total = list_user_analyses(db, current_user.id, limit=limit, offset=offset)
    return ResumeAnalysisListOut(
        items=[ResumeAnalysisSummaryOut.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/analyses/{analysis_id}",
    response_model=ResumeAnalysisSummaryOut,
    summary="Get a single resume analysis owned by current user",
)
async def get_analysis(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisSummaryOut:
    """Return a single analysis record if owned by current user; 404 otherwise."""
    record = get_user_analysis(db, current_user.id, analysis_id)
    return ResumeAnalysisSummaryOut.model_validate(record)


@router.get(
    "/analyses/{analysis_id}/detail",
    response_model=SavedAnalysisDetailOut,
    summary="Get full saved structured extraction details owned by current user",
)
async def get_analysis_detail(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedAnalysisDetailOut:
    """Return full extracted profile and metadata if owned by current user; 404 otherwise."""
    return get_user_analysis_detail(db, current_user.id, analysis_id)


@router.delete(
    "/analyses/{analysis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a resume analysis owned by current user",
)
async def remove_analysis(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a resume analysis record owned by current user."""
    delete_user_analysis(db, current_user.id, analysis_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/analyses/{analysis_id}/score",
    response_model=ScoredAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute deterministic Resume Quality Score and ATS report for a saved analysis",
)
async def score_analysis(
    analysis_id: uuid.UUID,
    payload: ScoreAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScoredAnalysisResponse:
    """Run deterministic scoring and independent ATS checks on a user-owned analysis."""
    return score_saved_analysis(db, current_user.id, analysis_id, payload)


@router.get(
    "/analyses/{analysis_id}/score",
    response_model=ScoredAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch computed Resume Quality Score and ATS report",
)
async def read_analysis_score(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScoredAnalysisResponse:
    """Return persisted deterministic score and ATS diagnostics for a user-owned analysis."""
    return get_saved_score_report(db, current_user.id, analysis_id)


@router.get(
    "/analyses/{analysis_id}/report",
    summary="Stream downloadable PDF analysis report from saved user data",
)
async def download_analysis_pdf_report(
    analysis_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Generate and stream a PDF report in memory (never saved to disk)."""
    record = get_user_analysis(db, current_user.id, analysis_id)
    detail = get_user_analysis_detail(db, current_user.id, analysis_id)

    score_report = (
        ResumeScoreReportOut.model_validate(record.score_breakdown)
        if record.score_breakdown
        else None
    )
    ats_report = (
        ATSCompatibilityReportOut.model_validate(record.ats_diagnostics)
        if record.ats_diagnostics
        else None
    )

    match_rows = list(
        db.scalars(
            select(JobMatchResult)
            .where(JobMatchResult.analysis_id == analysis_id, JobMatchResult.user_id == current_user.id)
            .order_by(JobMatchResult.created_at.desc())
        ).all()
    )
    matches = [_to_match_out(m, m.skill_gaps) for m in match_rows]

    roadmap_tasks = []
    if match_rows:
        rec_rows = list(
            db.scalars(
                select(LearningRecommendation)
                .where(LearningRecommendation.match_result_id == match_rows[0].id)
                .order_by(LearningRecommendation.created_at.asc())
            ).all()
        )
        roadmap_tasks = [_to_task_out(r) for r in rec_rows]

    pdf_bytes = generate_analysis_pdf_bytes(
        detail=detail,
        score_report=score_report,
        ats_report=ats_report,
        matches=matches,
        roadmap_tasks=roadmap_tasks,
    )

    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="careerlens-report-{analysis_id}.pdf"'
        },
    )
