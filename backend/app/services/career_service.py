"""Orchestration service for learning roadmaps, career coaching, and What-If simulations."""

import uuid

from fastapi import status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.career_advisor import (
    generate_interview_questions,
    generate_learning_roadmap,
    generate_resume_assistance,
)
from app.ai.client import GeminiClientWrapper
from app.ai.skill_normalizer import normalize_skill_entry
from app.core.config import Settings
from app.core.exceptions import AppException
from app.matching.matcher import JobTargetSpec
from app.matching.simulator import simulate_hypothetical_skills
from app.models.job import JobMatchResult, LearningRecommendation
from app.models.resume import ExtractedSkill
from app.schemas.career import (
    ConfirmSimulatedSkillsRequest,
    InterviewPrepRequest,
    InterviewPrepResponse,
    ResumeAssistantRequest,
    ResumeAssistantResponse,
    RoadmapRequest,
    RoadmapResponse,
    RoadmapTaskOut,
    WhatIfSimulateRequest,
    WhatIfSimulateResponse,
)
from app.schemas.extraction import ExtractedSkillDTO, SavedAnalysisDetailOut
from app.services.job_service import get_role_template, get_user_job_description
from app.services.match_service import get_user_match
from app.services.resume_service import get_user_analysis, get_user_analysis_detail


def create_and_save_roadmap(
    db: Session,
    user_id: uuid.UUID,
    payload: RoadmapRequest,
    *,
    settings: Settings,
    ai_client: GeminiClientWrapper | None = None,
) -> RoadmapResponse:
    """Generate and persist a prioritized learning roadmap for a user-owned match."""
    match_out = get_user_match(db, user_id, payload.match_id)
    analysis_detail = get_user_analysis_detail(db, user_id, match_out.analysis_id)

    plan = generate_learning_roadmap(
        profile=analysis_detail.extracted_profile,
        match_result=match_out,
        plan_days=payload.plan_days,
        weekly_hours=payload.weekly_hours,
        settings=settings,
        ai_client=ai_client,
    )

    # Replace previous roadmap tasks for this match so regeneration stays clean
    db.execute(
        delete(LearningRecommendation).where(
            LearningRecommendation.match_result_id == payload.match_id
        )
    )

    gap_by_canon = {g.canonical_name: g.id for g in match_out.skill_gaps}
    saved_tasks: list[RoadmapTaskOut] = []

    for idx, task in enumerate(plan.tasks, start=1):
        canon_skill, _ = normalize_skill_entry(task.skill_to_develop)
        row = LearningRecommendation(
            match_result_id=payload.match_id,
            skill_gap_id=gap_by_canon.get(canon_skill),
            phase_label=task.phase_label,
            title=task.skill_to_develop,
            action_steps=f"{task.learning_objective} | Exercise: {task.practice_exercise}",
            project_idea=task.mini_project_recommendation[:255],
            estimated_hours=task.estimated_hours,
            source_type="ai_roadmap",
            is_completed=False,
            details={
                "plan_days": payload.plan_days,
                "skill_to_develop": task.skill_to_develop,
                "why_it_matters": task.why_it_matters,
                "learning_objective": task.learning_objective,
                "practice_exercise": task.practice_exercise,
                "mini_project_recommendation": task.mini_project_recommendation,
                "priority_rank": task.priority_rank or idx,
            },
        )
        db.add(row)
        db.flush()
        saved_tasks.append(_to_task_out(row))

    db.commit()
    return RoadmapResponse(
        match_id=payload.match_id,
        target_title=match_out.target_title,
        plan_days=payload.plan_days,
        tasks=saved_tasks,
    )


def get_saved_roadmap(
    db: Session,
    user_id: uuid.UUID,
    match_id: uuid.UUID,
) -> RoadmapResponse:
    """Fetch saved roadmap tasks for a user-owned match."""
    match_out = get_user_match(db, user_id, match_id)
    rows = list(
        db.scalars(
            select(LearningRecommendation)
            .where(LearningRecommendation.match_result_id == match_id)
            .order_by(LearningRecommendation.created_at.asc())
        ).all()
    )
    plan_days = 30
    if rows and isinstance(rows[0].details, dict):
        raw_days = rows[0].details.get("plan_days")
        if raw_days in (7, 30, 60, 90):
            plan_days = raw_days

    return RoadmapResponse(
        match_id=match_id,
        target_title=match_out.target_title,
        plan_days=plan_days,  # type: ignore[arg-type]
        tasks=[_to_task_out(r) for r in rows],
    )


def toggle_roadmap_task_completion(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
    is_completed: bool,
) -> RoadmapTaskOut:
    """Update completion state of a roadmap task strictly owned by user_id."""
    row = db.scalar(
        select(LearningRecommendation)
        .join(JobMatchResult, LearningRecommendation.match_result_id == JobMatchResult.id)
        .where(LearningRecommendation.id == task_id, JobMatchResult.user_id == user_id)
    )
    if row is None:
        raise AppException(
            code="ROADMAP_TASK_NOT_FOUND",
            message="Learning roadmap task not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    row.is_completed = is_completed
    db.commit()
    db.refresh(row)
    return _to_task_out(row)


def run_resume_assistant(
    db: Session,
    user_id: uuid.UUID,
    payload: ResumeAssistantRequest,
    *,
    settings: Settings,
    ai_client: GeminiClientWrapper | None = None,
) -> ResumeAssistantResponse:
    """Run grounded resume improvement assistant strictly on user's own analysis."""
    detail = get_user_analysis_detail(db, user_id, payload.analysis_id)
    match_out = get_user_match(db, user_id, payload.match_id) if payload.match_id else None

    plan = generate_resume_assistance(
        profile=detail.extracted_profile,
        match_result=match_out,
        prompt_type=payload.prompt_type,
        question=payload.question,
        settings=settings,
        ai_client=ai_client,
    )
    return ResumeAssistantResponse(
        analysis_id=payload.analysis_id,
        prompt_type=payload.prompt_type,
        answer=plan.answer,
        suggestions=plan.suggestions,
    )


def run_interview_prep(
    db: Session,
    user_id: uuid.UUID,
    payload: InterviewPrepRequest,
    *,
    settings: Settings,
    ai_client: GeminiClientWrapper | None = None,
) -> InterviewPrepResponse:
    """Generate tailored interview practice questions strictly for user's own profile."""
    detail = get_user_analysis_detail(db, user_id, payload.analysis_id)
    match_out = get_user_match(db, user_id, payload.match_id) if payload.match_id else None

    plan = generate_interview_questions(
        profile=detail.extracted_profile,
        match_result=match_out,
        difficulty=payload.difficulty,
        settings=settings,
        ai_client=ai_client,
    )
    return InterviewPrepResponse(
        analysis_id=payload.analysis_id,
        target_title=match_out.target_title if match_out else None,
        questions=plan.questions,
    )


def run_what_if_simulation(
    db: Session,
    user_id: uuid.UUID,
    payload: WhatIfSimulateRequest,
) -> WhatIfSimulateResponse:
    """Run non-mutating deterministic What-If simulation against a user-owned match."""
    detail = get_user_analysis_detail(db, user_id, payload.analysis_id)
    match_out = get_user_match(db, user_id, payload.match_id)

    if match_out.job_template_id is not None:
        tpl = get_role_template(db, match_out.job_template_id)
        target = JobTargetSpec(
            title=tpl.title,
            seniority_level=tpl.seniority_level,
            required_skills=list(tpl.required_skills or []),
            preferred_skills=list(tpl.preferred_skills or []),
            project_keywords=list(tpl.project_keywords or []),
            min_experience_months=tpl.min_experience_months,
            required_education_level=tpl.required_education_level,
        )
    else:
        assert match_out.user_jd_id is not None
        jd = get_user_job_description(db, user_id, match_out.user_jd_id)
        target = JobTargetSpec(
            title=jd.title,
            seniority_level="fresher",
            required_skills=list(jd.required_skills or []),
            preferred_skills=list(jd.preferred_skills or []),
            project_keywords=list(jd.project_keywords or []),
            min_experience_months=jd.min_experience_months,
            required_education_level=jd.required_education_level,
        )

    sim = simulate_hypothetical_skills(detail.extracted_profile, target, payload.hypothetical_skills)
    return WhatIfSimulateResponse(
        analysis_id=payload.analysis_id,
        match_id=payload.match_id,
        target_title=target.title,
        current_match_score=sim.current_match_score,
        simulated_match_score=sim.simulated_match_score,
        match_score_delta=sim.match_score_delta,
        added_skills=sim.added_skills,
        addressed_requirements=sim.addressed_requirements,
        remaining_gaps=sim.remaining_gaps,
    )


def confirm_simulated_skills_to_profile(
    db: Session,
    user_id: uuid.UUID,
    payload: ConfirmSimulatedSkillsRequest,
) -> SavedAnalysisDetailOut:
    """Persist simulated skills to the real resume analysis ONLY after explicit user confirmation."""
    record = get_user_analysis(db, user_id, payload.analysis_id)
    detail = get_user_analysis_detail(db, user_id, payload.analysis_id)
    profile = detail.extracted_profile

    existing_canon = {
        normalize_skill_entry(s.canonical_name or s.raw_name)[0] for s in profile.skills
    }

    for raw_skill in payload.confirmed_skills:
        cleaned = raw_skill.strip()
        if not cleaned:
            continue
        canon, category = normalize_skill_entry(cleaned)
        if canon in existing_canon:
            continue
        existing_canon.add(canon)

        dto = ExtractedSkillDTO(
            raw_name=cleaned,
            canonical_name=canon,
            category=category,
            has_evidence=False,
            evidence_source="skills_only",
            evidence_snippet="Confirmed by user via Career Simulator",
            source_section="user_confirmed",
            confidence="high",
        )
        profile.skills.append(dto)
        db.add(
            ExtractedSkill(
                analysis_id=record.id,
                raw_name=dto.raw_name,
                canonical_name=dto.canonical_name,
                category=dto.category,
                has_evidence=dto.has_evidence,
                evidence_source=dto.evidence_source,
                evidence_snippet=dto.evidence_snippet,
            )
        )

    updated_summary = dict(record.structured_summary or {})
    updated_summary["extracted_profile"] = profile.model_dump()
    record.structured_summary = updated_summary
    db.commit()
    db.refresh(record)
    return get_user_analysis_detail(db, user_id, record.id)


def _to_task_out(row: LearningRecommendation) -> RoadmapTaskOut:
    details = dict(row.details or {})
    return RoadmapTaskOut(
        id=row.id,
        phase_label=row.phase_label,
        skill_to_develop=details.get("skill_to_develop", row.title),
        why_it_matters=details.get("why_it_matters", "Improves target role alignment."),
        learning_objective=details.get("learning_objective", row.action_steps),
        practice_exercise=details.get("practice_exercise", "Complete hands-on exercise."),
        mini_project_recommendation=details.get(
            "mini_project_recommendation", row.project_idea or "Build a small portfolio demo."
        ),
        estimated_hours=row.estimated_hours or 4,
        priority_rank=details.get("priority_rank", 1),
        is_completed=row.is_completed,
    )
