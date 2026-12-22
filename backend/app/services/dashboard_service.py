"""Dashboard aggregation and analysis history service (strictly user-scoped)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import JobMatchResult, LearningRecommendation, SkillGap
from app.models.resume import ExtractedSkill, ResumeAnalysis
from app.schemas.dashboard import (
    BestMatchSummaryOut,
    DashboardSummaryOut,
    HistoryItemOut,
    RoadmapProgressOut,
    ScoreTrendPointOut,
)
from app.schemas.resume import ResumeAnalysisSummaryOut
from app.services.profile_service import get_or_create_profile


def get_dashboard_summary(db: Session, user_id: uuid.UUID) -> DashboardSummaryOut:
    """Compute real dashboard metrics strictly from user's saved database records."""
    profile = get_or_create_profile(db, user_id)

    analyses = list(
        db.scalars(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.user_id == user_id)
            .order_by(ResumeAnalysis.created_at.desc())
        ).all()
    )

    latest = analyses[0] if analyses else None
    latest_resume_score = latest.total_score if latest else None
    latest_ats_score = latest.ats_score if latest else None

    strongest_skills: list[str] = []
    if latest is not None:
        evidenced = list(
            db.scalars(
                select(ExtractedSkill)
                .where(
                    ExtractedSkill.analysis_id == latest.id,
                    ExtractedSkill.has_evidence.is_(True),
                )
                .limit(10)
            ).all()
        )
        strongest_skills = [s.canonical_name for s in evidenced]

    matches = list(
        db.scalars(
            select(JobMatchResult)
            .where(JobMatchResult.user_id == user_id)
            .order_by(JobMatchResult.match_score.desc(), JobMatchResult.created_at.desc())
            .limit(5)
        ).all()
    )

    best_matching_roles = [
        BestMatchSummaryOut(
            match_id=m.id,
            analysis_id=m.analysis_id,
            target_title=m.target_title,
            match_score=m.match_score,
            created_at=m.created_at,
        )
        for m in matches
    ]

    missing_skills: list[str] = []
    if matches:
        top_gaps = list(
            db.scalars(
                select(SkillGap)
                .where(SkillGap.match_result_id == matches[0].id)
                .limit(8)
            ).all()
        )
        missing_skills = [g.canonical_name for g in top_gaps]

    roadmap_rows = list(
        db.scalars(
            select(LearningRecommendation)
            .join(JobMatchResult, LearningRecommendation.match_result_id == JobMatchResult.id)
            .where(JobMatchResult.user_id == user_id)
        ).all()
    )
    total_tasks = len(roadmap_rows)
    completed_tasks = sum(1 for r in roadmap_rows if r.is_completed)
    pct = int(round((completed_tasks / total_tasks) * 100)) if total_tasks > 0 else 0

    chronological = list(reversed(analyses[:12]))
    score_trends = [
        ScoreTrendPointOut(
            analysis_id=a.id,
            source_filename=a.source_filename,
            created_at=a.created_at,
            resume_score=a.total_score,
            ats_score=a.ats_score,
        )
        for a in chronological
    ]

    return DashboardSummaryOut(
        total_analyses=len(analyses),
        latest_resume_score=latest_resume_score,
        latest_ats_score=latest_ats_score,
        current_career_goal=profile.target_role,
        best_matching_roles=best_matching_roles,
        strongest_skills=strongest_skills,
        missing_skills=missing_skills,
        roadmap_progress=RoadmapProgressOut(
            completed=completed_tasks,
            total=total_tasks,
            percent=pct,
        ),
        recent_analyses=[ResumeAnalysisSummaryOut.model_validate(a) for a in analyses[:5]],
        score_trends=score_trends,
    )


def get_analysis_history(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[HistoryItemOut]:
    """Return chronological analysis history owned by user_id."""
    rows = list(
        db.scalars(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.user_id == user_id)
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return [
        HistoryItemOut(
            id=r.id,
            source_filename=r.source_filename,
            file_type=r.file_type,
            analysis_status=r.analysis_status,
            rubric_used=r.rubric_used,
            total_score=r.total_score,
            ats_score=r.ats_score,
            created_at=r.created_at,
        )
        for r in rows
    ]
