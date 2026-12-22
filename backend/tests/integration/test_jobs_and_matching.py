"""Integration tests for Phase 06 role catalog, custom JDs, matching, and isolation."""

from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.api.v1.resumes import get_gemini_client
from app.db.seed import seed_job_role_templates
from app.models.job import JobRoleTemplate
from app.schemas.matching import ParsedJobDescriptionDTO


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": "Match User"},
    )
    assert resp.status_code == status.HTTP_201_CREATED
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def _create_scored_analysis(client: TestClient, headers: dict[str, str]) -> tuple[str, int]:
    save_resp = client.post(
        "/api/v1/resumes/analyses",
        headers=headers,
        json={
            "source_filename": "candidate.pdf",
            "file_type": "pdf",
            "file_size_bytes": 4096,
            "layout_signals": {
                "page_count": 1,
                "word_count": 350,
                "char_count": 2100,
                "bullet_count": 6,
                "has_tables": False,
                "multi_column_suspected": False,
                "image_only_suspected": False,
            },
            "extracted_profile": {
                "candidate_name": "Kiran Rao",
                "skills": [
                    {
                        "raw_name": "Python",
                        "canonical_name": "python",
                        "category": "programming_language",
                        "has_evidence": True,
                        "evidence_source": "project",
                        "evidence_snippet": "Built FastAPI service in Python",
                    },
                    {
                        "raw_name": "FastAPI",
                        "canonical_name": "fastapi",
                        "category": "framework",
                        "has_evidence": True,
                        "evidence_source": "project",
                        "evidence_snippet": "Built FastAPI service",
                    },
                    {
                        "raw_name": "Postgres",
                        "canonical_name": "postgres",
                        "category": "database",
                        "has_evidence": True,
                        "evidence_source": "project",
                        "evidence_snippet": "Used Postgres",
                    },
                ],
                "education": [
                    {"degree": "B.Tech", "field_of_study": "CSE", "institution": "IIT", "end_year": 2026}
                ],
                "experience": [],
                "internships": [],
                "projects": [
                    {
                        "title": "REST API Platform",
                        "problem_solved": "Authentication and database schema",
                        "technologies_used": ["python", "fastapi", "postgresql"],
                        "complexity_tier": 2,
                    }
                ],
                "certifications": [],
                "achievements": [],
            },
        },
    )
    assert save_resp.status_code == status.HTTP_201_CREATED
    analysis_id = save_resp.json()["id"]

    score_resp = client.post(
        f"/api/v1/resumes/analyses/{analysis_id}/score",
        headers=headers,
        json={"rubric_mode": "auto"},
    )
    assert score_resp.status_code == status.HTTP_200_OK
    return analysis_id, score_resp.json()["resume_score"]["total_score"]


def test_seed_script_idempotency_and_30_plus_templates(
    client: TestClient, db_session: Session
) -> None:
    inserted_1 = seed_job_role_templates(db_session)
    assert inserted_1 >= 30
    inserted_2 = seed_job_role_templates(db_session)
    assert inserted_2 == 0

    total = db_session.scalar(select(func.count()).select_from(JobRoleTemplate))
    assert total == inserted_1

    headers = _register_and_headers(client, "catalog@university.edu")
    tpl_resp = client.get("/api/v1/jobs/templates", headers=headers)
    assert tpl_resp.status_code == status.HTTP_200_OK
    templates = tpl_resp.json()
    assert len(templates) >= 30
    assert all(t["is_sample_template"] is True for t in templates)
    categories = {t["category"] for t in templates}
    assert {
        "Artificial Intelligence",
        "Machine Learning",
        "Data Science",
        "Data Analytics",
        "Python Development",
        "Java Development",
        "Full-Stack Development",
        "Frontend Development",
        "Backend Development",
        "Software Testing",
        "Cloud and DevOps",
        "Cybersecurity",
    }.issubset(categories)


def test_matching_recommendations_and_changing_role_preserves_resume_score(
    client: TestClient,
) -> None:
    headers = _register_and_headers(client, "matcher@university.edu")
    analysis_id, original_score = _create_scored_analysis(client, headers)

    # Get recommendations
    rec_resp = client.post(f"/api/v1/matches/recommendations?analysis_id={analysis_id}&limit=5", headers=headers)
    assert rec_resp.status_code == status.HTTP_200_OK
    recs = rec_resp.json()
    assert len(recs) == 5
    assert recs[0]["match_score"] >= recs[1]["match_score"]

    # Evaluate against role 1 then role 2 -> original resume score must remain unchanged
    tpl_1 = recs[0]["template"]["id"]
    tpl_2 = recs[1]["template"]["id"]

    m1 = client.post(
        "/api/v1/matches/evaluate",
        headers=headers,
        json={"analysis_id": analysis_id, "job_template_id": tpl_1},
    )
    assert m1.status_code == status.HTTP_201_CREATED

    m2 = client.post(
        "/api/v1/matches/evaluate",
        headers=headers,
        json={"analysis_id": analysis_id, "job_template_id": tpl_2},
    )
    assert m2.status_code == status.HTTP_201_CREATED

    summary_after = client.get(f"/api/v1/resumes/analyses/{analysis_id}", headers=headers)
    assert summary_after.status_code == status.HTTP_200_OK
    assert summary_after.json()["total_score"] == original_score


def test_custom_jd_creation_matching_and_user_isolation(client: TestClient) -> None:
    headers_a = _register_and_headers(client, "jd.owner@university.edu")
    analysis_id, _ = _create_scored_analysis(client, headers_a)

    class _FakeJDClient(GeminiClientWrapper):
        def generate_structured_json(self, **kwargs) -> str:
            return ParsedJobDescriptionDTO(
                required_skills=["Python", "FastAPI", "Postgres", "Docker"],
                preferred_skills=["Redis"],
                responsibilities=["Build REST APIs"],
                project_keywords=["rest api"],
                min_experience_months=0,
                required_education_level="bachelors",
            ).model_dump_json()

    client.app.dependency_overrides[get_gemini_client] = lambda: _FakeJDClient(None)  # type: ignore[arg-type]
    try:
        jd_resp = client.post(
            "/api/v1/jobs/descriptions",
            headers=headers_a,
            json={
                "title": "Backend Python Intern",
                "company_label": "Target Org",
                "raw_jd_text": "We are seeking a Backend Python Intern proficient in FastAPI, PostgreSQL, and Docker.",
            },
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)

    assert jd_resp.status_code == status.HTTP_201_CREATED
    jd_id = jd_resp.json()["id"]
    assert "postgresql" in jd_resp.json()["required_skills"]

    match_resp = client.post(
        "/api/v1/matches/evaluate",
        headers=headers_a,
        json={"analysis_id": analysis_id, "user_jd_id": jd_id},
    )
    assert match_resp.status_code == status.HTTP_201_CREATED
    match_id = match_resp.json()["id"]
    assert match_resp.json()["target_source"] == "custom_jd"
    assert "docker" in match_resp.json()["missing_required_skills"]

    # Cross-user isolation
    client.cookies.clear()
    headers_b = _register_and_headers(client, "jd.other@university.edu")
    assert client.get(f"/api/v1/jobs/descriptions/{jd_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/jobs/descriptions/{jd_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/matches/{match_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/matches/{match_id}", headers=headers_b).status_code == 404
