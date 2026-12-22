"""Unit tests for What-If Simulator determinism and AI Career Advisor schemas."""

from unittest.mock import MagicMock

from app.ai.career_advisor import (
    generate_interview_questions,
    generate_learning_roadmap,
    generate_resume_assistance,
)
from app.ai.client import GeminiClientWrapper
from app.core.config import Settings
from app.matching.matcher import JobTargetSpec
from app.matching.simulator import simulate_hypothetical_skills
from app.schemas.career import (
    BulletSuggestionDTO,
    InterviewPrepPlanDTO,
    InterviewQuestionDTO,
    ResumeAssistantPlanDTO,
    RoadmapPlanDTO,
    RoadmapTaskDTO,
)
from app.schemas.extraction import ExtractedResumeProfileDTO, ExtractedSkillDTO, ProjectDTO
from app.schemas.matching import JobMatchResultOut


def _sample_profile() -> ExtractedResumeProfileDTO:
    return ExtractedResumeProfileDTO(
        candidate_name="Aarav Sharma",
        professional_summary="CS student building Python APIs.",
        skills=[
            ExtractedSkillDTO(
                raw_name="Python",
                canonical_name="python",
                category="programming_language",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Built REST service in Python",
            )
        ],
        projects=[
            ProjectDTO(
                title="Task Service",
                problem_solved="Manage async tasks",
                technologies_used=["python"],
                complexity_tier=2,
            )
        ],
    )


def test_simulator_projects_score_gain_without_mutating_profile() -> None:
    profile = _sample_profile()
    original_skill_count = len(profile.skills)

    target = JobTargetSpec(
        title="Backend Engineer",
        required_skills=["python", "sql", "docker"],
        preferred_skills=["tensorflow"],
        project_keywords=["rest api"],
    )

    sim = simulate_hypothetical_skills(profile, target, ["SQL", "Docker", "TensorFlow"])

    # Original profile must remain untouched
    assert len(profile.skills) == original_skill_count
    assert sim.simulated_match_score > sim.current_match_score
    assert sim.match_score_delta > 0
    assert set(sim.addressed_requirements) == {"sql", "docker", "tensorflow"}
    assert sim.remaining_gaps == []


def test_career_advisor_roadmap_assistant_and_interview_mocked() -> None:
    settings = Settings(gemini_api_key="AIzaDummyKeyForUnitTestsOnly123456")
    profile = _sample_profile()
    mock_client = MagicMock(spec=GeminiClientWrapper)

    roadmap_dto = RoadmapPlanDTO(
        tasks=[
            RoadmapTaskDTO(
                phase_label="Days 1-7",
                skill_to_develop="SQL",
                why_it_matters="Core backend persistence skill.",
                learning_objective="Write joins, indexes, and aggregations.",
                practice_exercise="Model a 3-table schema and query it.",
                mini_project_recommendation="Task Tracker SQL Backend",
                estimated_hours=8,
                priority_rank=1,
            )
        ]
    )
    assistant_dto = ResumeAssistantPlanDTO(
        answer="Focus on quantifying your Task Service architecture.",
        suggestions=[
            BulletSuggestionDTO(
                section="Projects",
                original_text="Manage async tasks",
                suggested_rewrite="Built Python task service handling background jobs.",
                rationale="Clarifies action without inventing metrics.",
                verification_prompt="Confirm whether you also added retry handling.",
            )
        ],
    )
    interview_dto = InterviewPrepPlanDTO(
        questions=[
            InterviewQuestionDTO(
                category=cat,  # type: ignore[arg-type]
                question=f"Sample {cat} question?",
                focus_area="Python",
                sample_answer="Structured explanation.",
                explanation="Tests fundamentals.",
            )
            for cat in ("technical", "conceptual", "project_based", "scenario_based", "hr")
        ]
    )

    mock_client.generate_structured_json.side_effect = [
        roadmap_dto.model_dump_json(),
        assistant_dto.model_dump_json(),
        interview_dto.model_dump_json(),
    ]

    from datetime import datetime, timezone
    import uuid

    fake_match = JobMatchResultOut(
        id=uuid.uuid4(),
        analysis_id=uuid.uuid4(),
        target_title="Backend Engineer",
        target_source="sample_template",
        matching_version="v1.0.0",
        match_score=45.0,
        applied_weights={"mandatory_skills": 100.0},
        component_scores={},
        missing_required_skills=["sql", "docker"],
        created_at=datetime.now(timezone.utc),
    )

    rm = generate_learning_roadmap(
        profile=profile,
        match_result=fake_match,
        plan_days=30,
        weekly_hours=10,
        settings=settings,
        ai_client=mock_client,
    )
    assert len(rm.tasks) == 1
    assert rm.tasks[0].skill_to_develop == "SQL"

    asst = generate_resume_assistance(
        profile=profile,
        match_result=fake_match,
        prompt_type="improve_projects",
        question=None,
        settings=settings,
        ai_client=mock_client,
    )
    assert len(asst.suggestions) == 1

    iv = generate_interview_questions(
        profile=profile,
        match_result=fake_match,
        difficulty="fresher",
        settings=settings,
        ai_client=mock_client,
    )
    assert {q.category for q in iv.questions} == {
        "technical",
        "conceptual",
        "project_based",
        "scenario_based",
        "hr",
    }
