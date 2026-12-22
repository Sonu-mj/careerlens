"""Integration tests for Phase 05 deterministic scoring and ATS endpoints."""

from fastapi import status
from fastapi.testclient import TestClient


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": "Scoring User"},
    )
    assert resp.status_code == status.HTTP_201_CREATED
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def _create_saved_analysis(client: TestClient, headers: dict[str, str]) -> str:
    payload = {
        "source_filename": "fresher_cv.pdf",
        "file_type": "pdf",
        "file_size_bytes": 4096,
        "layout_signals": {
            "page_count": 1,
            "word_count": 340,
            "char_count": 2200,
            "bullet_count": 6,
            "has_tables": False,
            "multi_column_suspected": False,
            "image_only_suspected": False,
        },
        "extracted_profile": {
            "candidate_name": "Ananya Das",
            "professional_summary": "CS graduate focused on Python and React.",
            "graduation_year": 2026,
            "skills": [
                {
                    "raw_name": "Python",
                    "canonical_name": "python",
                    "category": "programming_language",
                    "has_evidence": True,
                    "evidence_source": "project",
                    "evidence_snippet": "Built FastAPI backend in Python",
                },
                {
                    "raw_name": "FastAPI",
                    "canonical_name": "fastapi",
                    "category": "framework",
                    "has_evidence": True,
                    "evidence_source": "project",
                    "evidence_snippet": "Built FastAPI backend in Python",
                },
            ],
            "education": [
                {
                    "degree": "B.Tech",
                    "field_of_study": "Computer Science",
                    "institution": "State University",
                    "end_year": 2026,
                    "grade_or_gpa": "8.5 CGPA",
                    "relevant_coursework": ["DBMS", "Algorithms"],
                }
            ],
            "experience": [],
            "internships": [],
            "projects": [
                {
                    "title": "API Gateway",
                    "problem_solved": "Rate-limited service proxy",
                    "technologies_used": ["python", "fastapi"],
                    "candidate_contribution": "Built routing and middleware",
                    "outcomes": "Sub-10ms overhead",
                    "has_quantified_impact": True,
                    "has_deployment_or_repo": True,
                    "complexity_tier": 2,
                }
            ],
            "certifications": [
                {"name": "Python Bootcamp", "issuer": "Coursera", "entry_type": "certification"}
            ],
            "achievements": [],
        },
    }
    resp = client.post("/api/v1/resumes/analyses", headers=headers, json=payload)
    assert resp.status_code == status.HTTP_201_CREATED
    return resp.json()["id"]


def test_score_and_retrieve_endpoints_deterministic_and_isolated(client: TestClient) -> None:
    headers_a = _register_and_headers(client, "scorer.a@university.edu")
    analysis_id = _create_saved_analysis(client, headers_a)

    # Before scoring, GET /score returns 404
    pre_get = client.get(f"/api/v1/resumes/analyses/{analysis_id}/score", headers=headers_a)
    assert pre_get.status_code == status.HTTP_404_NOT_FOUND

    # Run deterministic scoring
    score_resp = client.post(
        f"/api/v1/resumes/analyses/{analysis_id}/score",
        headers=headers_a,
        json={
            "rubric_mode": "auto",
            "optional_jd_text": "Requires Python, FastAPI, PostgreSQL, Docker",
        },
    )
    assert score_resp.status_code == status.HTTP_200_OK
    scored = score_resp.json()
    assert scored["resume_score"]["rubric_used"] == "fresher_v1"
    assert scored["resume_score"]["scoring_version"] == "v1.0.0"
    assert isinstance(scored["resume_score"]["total_score"], int)
    assert len(scored["resume_score"]["categories"]) == 6
    assert "does not reproduce any proprietary" in scored["ats_report"]["limitation_notice"]

    # Repeatability check
    score_resp_2 = client.post(
        f"/api/v1/resumes/analyses/{analysis_id}/score",
        headers=headers_a,
        json={
            "rubric_mode": "auto",
            "optional_jd_text": "Requires Python, FastAPI, PostgreSQL, Docker",
        },
    )
    assert score_resp_2.json() == scored

    # GET /score returns persisted report
    get_resp = client.get(f"/api/v1/resumes/analyses/{analysis_id}/score", headers=headers_a)
    assert get_resp.status_code == status.HTTP_200_OK
    assert get_resp.json()["resume_score"]["total_score"] == scored["resume_score"]["total_score"]

    # Cross-user isolation
    client.cookies.clear()
    headers_b = _register_and_headers(client, "scorer.b@university.edu")
    other_get = client.get(f"/api/v1/resumes/analyses/{analysis_id}/score", headers=headers_b)
    assert other_get.status_code == status.HTTP_404_NOT_FOUND
