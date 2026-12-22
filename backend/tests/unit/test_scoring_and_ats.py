"""Unit tests for deterministic resume scoring (standard_v1 & fresher_v1) and ATS checks."""

from app.schemas.extraction import (
    CertificationDTO,
    EducationDTO,
    ExperienceDTO,
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    ProjectDTO,
)
from app.schemas.parser import LayoutSignalsOut
from app.scoring.ats_analyzer import ATS_LIMITATION_NOTICE, analyze_ats_compatibility
from app.scoring.resume_scorer import SCORING_VERSION, score_resume_profile


def _strong_fresher_profile() -> ExtractedResumeProfileDTO:
    skills = [
        ExtractedSkillDTO(
            raw_name=name,
            canonical_name=name.lower(),
            category=cat,  # type: ignore[arg-type]
            has_evidence=True,
            evidence_source="project",
            evidence_snippet=f"Built production-style app using {name}",
        )
        for name, cat in [
            ("Python", "programming_language"),
            ("TypeScript", "programming_language"),
            ("FastAPI", "framework"),
            ("React", "framework"),
            ("PostgreSQL", "database"),
            ("Docker", "devops"),
            ("AWS", "cloud_platform"),
            ("Pytest", "tool"),
        ]
    ]
    return ExtractedResumeProfileDTO(
        candidate_name="Aarav Sharma",
        professional_summary="Final-year CS student building backend APIs and React apps.",
        graduation_year=2026,
        skills=skills,
        education=[
            EducationDTO(
                degree="B.Tech",
                field_of_study="Computer Science",
                institution="NIT",
                start_year=2022,
                end_year=2026,
                grade_or_gpa="8.9 CGPA",
                relevant_coursework=["Data Structures", "DBMS", "Operating Systems"],
            )
        ],
        projects=[
            ProjectDTO(
                title="CareerLens AI",
                problem_solved="Objective resume evaluation",
                technologies_used=["python", "fastapi", "postgresql", "react"],
                candidate_contribution="Architected REST API and deterministic scorer",
                outcomes="Reduced manual review time by 40%",
                has_quantified_impact=True,
                has_deployment_or_repo=True,
                complexity_tier=3,
            ),
            ProjectDTO(
                title="Distributed Queue",
                problem_solved="Async job processing",
                technologies_used=["python", "redis", "docker"],
                candidate_contribution="Implemented worker retries",
                outcomes="Handled 500 jobs/min",
                has_quantified_impact=True,
                has_deployment_or_repo=True,
                complexity_tier=3,
            ),
            ProjectDTO(
                title="Campus Portal",
                problem_solved="Event registration",
                technologies_used=["typescript", "react"],
                candidate_contribution="Built responsive frontend",
                has_quantified_impact=False,
                has_deployment_or_repo=True,
                complexity_tier=2,
            ),
        ],
        certifications=[
            CertificationDTO(name="AWS Cloud Practitioner", issuer="AWS", issue_year=2025, entry_type="certification"),
            CertificationDTO(name="Smart India Hackathon Finalist", issuer="MoE", issue_year=2025, entry_type="hackathon"),
            CertificationDTO(name="Dean's List", issuer="NIT", issue_year=2024, entry_type="award"),
        ],
    )


def test_fresher_profile_without_formal_employment_is_not_penalized() -> None:
    profile = _strong_fresher_profile()
    layout = LayoutSignalsOut(page_count=1, word_count=420, char_count=2800, bullet_count=8)

    report = score_resume_profile(profile, layout_signals=layout, rubric_mode="auto")

    assert report.rubric_used == "fresher_v1"
    assert report.scoring_version == SCORING_VERSION
    assert isinstance(report.total_score, int)
    assert sum(cat.max_points for cat in report.categories) == 100.0
    assert report.total_score >= 90
    exp_cat = next(c for c in report.categories if c.key == "experience")
    assert exp_cat.rule_id == "FRS_EXP_REALLOCATED_V1"
    assert exp_cat.max_points == 0.0


def test_experienced_profile_uses_standard_v1_and_exact_weights() -> None:
    profile = _strong_fresher_profile()
    profile.experience = [
        ExperienceDTO(
            job_title="Software Engineer",
            organization="Acme Corp",
            employment_type="full_time",
            duration_months=14,
            responsibilities=["Built microservices in FastAPI", "Managed PostgreSQL migrations"],
            has_quantified_impact=True,
        )
    ]
    layout = LayoutSignalsOut(page_count=2, word_count=580, char_count=3600, bullet_count=12)

    report = score_resume_profile(profile, layout_signals=layout, rubric_mode="auto")

    assert report.rubric_used == "standard_v1"
    assert sum(cat.max_points for cat in report.categories) == 100.0
    expected_sum = int(round(sum(cat.awarded_points for cat in report.categories)))
    assert report.total_score == expected_sum

    exp_cat = next(c for c in report.categories if c.key == "experience")
    assert exp_cat.rule_id == "STD_EXP_V1"
    assert exp_cat.max_points == 15.0
    assert exp_cat.awarded_points == 15.0


def test_scoring_repeatability_and_incomplete_profile_handling() -> None:
    minimal = ExtractedResumeProfileDTO(
        skills=[
            ExtractedSkillDTO(
                raw_name="Python",
                canonical_name="python",
                category="programming_language",
                has_evidence=False,
            )
        ],
        projects=[ProjectDTO(title="Mini Script", problem_solved="", technologies_used=[])],
    )

    r1 = score_resume_profile(minimal, layout_signals=None, rubric_mode="fresher_v1")
    r2 = score_resume_profile(minimal, layout_signals=None, rubric_mode="fresher_v1")
    assert r1.model_dump() == r2.model_dump()
    assert 0 <= r1.total_score <= 100
    assert len(r1.weaknesses) > 0
    assert len(r1.improvement_checklist) > 0


def test_ats_analyzer_checks_formatting_weak_projects_and_jd_terminology() -> None:
    profile = ExtractedResumeProfileDTO(
        candidate_name=None,
        skills=[
            ExtractedSkillDTO(
                raw_name="Python",
                canonical_name="python",
                category="programming_language",
                has_evidence=False,
            )
        ],
        projects=[ProjectDTO(title="Todo App", problem_solved="", technologies_used=["python"])],
    )
    risky_layout = LayoutSignalsOut(
        page_count=1,
        word_count=90,
        char_count=600,
        bullet_count=1,
        has_tables=True,
        multi_column_suspected=True,
    )

    ats = analyze_ats_compatibility(
        profile,
        layout_signals=risky_layout,
        optional_jd_text="Looking for Python, FastAPI, PostgreSQL, and Docker experience.",
    )

    assert ats.limitation_notice == ATS_LIMITATION_NOTICE
    assert ats.ats_score < 60
    assert ats.overall_status == "needs_work"

    issues_by_key = {issue.key: issue for issue in ats.issues}
    assert issues_by_key["missing_sections"].passed is False
    assert issues_by_key["contact_completeness"].passed is False
    assert issues_by_key["content_density"].passed is False
    assert issues_by_key["weak_project_descriptions"].passed is False
    assert issues_by_key["formatting_risks"].passed is False
    assert issues_by_key["jd_terminology"].passed is False
    assert "fastapi" in issues_by_key["jd_terminology"].supporting_evidence
