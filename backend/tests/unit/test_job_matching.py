"""Unit tests for deterministic Job Matching, synonym matching, dynamic weights, and JD validation."""

from unittest.mock import MagicMock

import pytest

from app.ai.client import GeminiClientWrapper
from app.ai.jd_parser import parse_job_description_with_ai
from app.core.config import Settings
from app.core.exceptions import AppException
from app.matching.matcher import JobTargetSpec, compute_dynamic_weights, evaluate_job_match
from app.schemas.extraction import (
    EducationDTO,
    ExperienceDTO,
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    ProjectDTO,
)
from app.schemas.matching import ParsedJobDescriptionDTO


def _candidate_profile() -> ExtractedResumeProfileDTO:
    return ExtractedResumeProfileDTO(
        candidate_name="Aarav Sharma",
        skills=[
            ExtractedSkillDTO(
                raw_name="sklearn",
                canonical_name="sklearn",
                category="ai_ml",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Built classifier in sklearn",
            ),
            ExtractedSkillDTO(
                raw_name="Postgres",
                canonical_name="postgres",
                category="database",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Stored records in Postgres",
            ),
            ExtractedSkillDTO(
                raw_name="Docker",
                canonical_name="docker",
                category="devops",
                has_evidence=False,
                evidence_source="skills_only",
            ),
        ],
        education=[
            EducationDTO(degree="B.Tech", field_of_study="Computer Science", institution="NIT")
        ],
        internships=[
            ExperienceDTO(
                job_title="Backend Intern",
                organization="Lab",
                employment_type="internship",
                duration_months=3,
            )
        ],
        projects=[
            ProjectDTO(
                title="ML API Service",
                problem_solved="Predict churn via REST API",
                technologies_used=["python", "sklearn", "Postgres"],
                complexity_tier=2,
            )
        ],
    )


def test_dynamic_weights_recalculate_proportionally_for_omitted_criteria() -> None:
    target = JobTargetSpec(
        title="Open Backend Role",
        required_skills=["python", "fastapi", "postgresql", "docker"],
        preferred_skills=[],
        project_keywords=["rest api"],
        min_experience_months=None,
        required_education_level=None,
    )
    weights = compute_dynamic_weights(target)
    assert round(sum(weights.values()), 1) == 100.0
    assert "preferred_skills" not in weights
    assert "experience_alignment" not in weights
    assert "education_alignment" not in weights
    # 50 / (50 + 15) * 100 = 76.92
    assert weights["mandatory_skills"] == pytest.approx(76.92, abs=0.05)


def test_synonym_matching_and_partial_evidence_credit() -> None:
    profile = _candidate_profile()
    target = JobTargetSpec(
        title="Junior ML Backend Engineer",
        required_skills=["scikit-learn", "postgresql", "docker", "kubernetes"],
        preferred_skills=["python", "fastapi"],
        project_keywords=["rest api", "churn"],
        min_experience_months=6,
        required_education_level="bachelors",
    )

    result = evaluate_job_match(profile, target)

    # scikit-learn (from sklearn) & postgresql (from Postgres) evidenced; docker listed only
    assert "scikit-learn" in result.demonstrated_skills
    assert "postgresql" in result.demonstrated_skills
    assert "docker" in result.partially_demonstrated_skills
    assert result.missing_required_skills == ["kubernetes"]
    assert "fastapi" in result.missing_preferred_skills
    assert "ML API Service" in result.relevant_projects

    # Phrasing must never assert definite absence
    k8s_gap = next(g for g in result.skill_gaps if g.canonical_name == "kubernetes")
    assert "not demonstrated in your resume" in k8s_gap.rationale.lower()
    assert k8s_gap.priority_level == "high"
    assert k8s_gap.requirement_type == "required"


def test_empty_required_skills_and_invalid_jd_rejected() -> None:
    profile = _candidate_profile()
    with pytest.raises(ValueError, match="at least one required skill"):
        evaluate_job_match(profile, JobTargetSpec(title="Empty", required_skills=[]))

    settings = Settings(gemini_api_key="AIzaDummyKeyForUnitTestsOnly123456")
    with pytest.raises(AppException) as short_exc:
        parse_job_description_with_ai("Too short", settings=settings)
    assert short_exc.value.code == "INVALID_JOB_DESCRIPTION"

    mock_client = MagicMock(spec=GeminiClientWrapper)
    mock_client.generate_structured_json.return_value = ParsedJobDescriptionDTO(
        required_skills=[], preferred_skills=["docker"]
    ).model_dump_json()
    with pytest.raises(AppException) as no_req_exc:
        parse_job_description_with_ai(
            "A long enough job description without any extracted required technical skills.",
            settings=settings,
            ai_client=mock_client,
        )
    assert no_req_exc.value.code == "INVALID_JOB_DATA"
