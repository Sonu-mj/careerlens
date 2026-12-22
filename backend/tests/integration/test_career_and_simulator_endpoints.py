"""Integration tests for Phase 07 Career Coach, Interview Prep, What-If Simulator & Isolation."""

from fastapi import status
from fastapi.testclient import TestClient

from app.ai.client import GeminiClientWrapper
from app.api.v1.resumes import get_gemini_client
from app.core.config import Settings
from app.schemas.career import (
    InterviewPrepPlanDTO,
    InterviewQuestionDTO,
    ResumeAssistantPlanDTO,
    RoadmapPlanDTO,
    RoadmapTaskDTO,
)


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": "Coach User"},
    )
    assert resp.status_code == status.HTTP_201_CREATED
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def _create_analysis_and_match(
    client: TestClient, headers: dict[str, str], project_marker: str
) -> tuple[str, str]:
    save_resp = client.post(
        "/api/v1/resumes/analyses",
        headers=headers,
        json={
            "source_filename": "resume.pdf",
            "file_type": "pdf",
            "file_size_bytes": 2048,
            "layout_signals": {
                "page_count": 1,
                "word_count": 300,
                "char_count": 1800,
                "bullet_count": 5,
                "has_tables": False,
                "multi_column_suspected": False,
                "image_only_suspected": False,
            },
            "extracted_profile": {
                "candidate_name": "Candidate",
                "skills": [
                    {
                        "raw_name": "Python",
                        "canonical_name": "python",
                        "category": "programming_language",
                        "has_evidence": True,
                        "evidence_source": "project",
                        "evidence_snippet": f"Built {project_marker} in Python",
                    }
                ],
                "education": [{"degree": "B.Tech", "institution": "NIT"}],
                "experience": [],
                "internships": [],
                "projects": [
                    {
                        "title": project_marker,
                        "problem_solved": "Solve domain problem",
                        "technologies_used": ["python"],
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

    templates = client.get("/api/v1/jobs/templates?category=Backend+Development", headers=headers).json()
    tpl_id = templates[0]["id"]

    match_resp = client.post(
        "/api/v1/matches/evaluate",
        headers=headers,
        json={"analysis_id": analysis_id, "job_template_id": tpl_id},
    )
    assert match_resp.status_code == status.HTTP_201_CREATED
    return analysis_id, match_resp.json()["id"]


def test_roadmap_assistant_interview_and_context_isolation(client: TestClient) -> None:
    headers_a = _register_and_headers(client, "coach.a@university.edu")
    analysis_a, match_a = _create_analysis_and_match(client, headers_a, "SECRET_PROJECT_ALPHA")

    client.cookies.clear()
    headers_b = _register_and_headers(client, "coach.b@university.edu")
    _analysis_b, _match_b = _create_analysis_and_match(client, headers_b, "SECRET_PROJECT_BETA")

    captured_prompts: list[str] = []

    class _CapturingAIClient(GeminiClientWrapper):
        def __init__(self) -> None:
            pass

        def generate_structured_json(self, *, system_prompt: str, user_prompt: str, response_schema):
            captured_prompts.append(user_prompt)
            if response_schema is RoadmapPlanDTO:
                return RoadmapPlanDTO(
                    tasks=[
                        RoadmapTaskDTO(
                            phase_label="Days 1-10",
                            skill_to_develop="FastAPI",
                            why_it_matters="Core API framework.",
                            learning_objective="Build versioned endpoints.",
                            practice_exercise="Create CRUD routes.",
                            mini_project_recommendation="Notes API",
                            estimated_hours=10,
                            priority_rank=1,
                        )
                    ]
                ).model_dump_json()
            if response_schema is ResumeAssistantPlanDTO:
                return ResumeAssistantPlanDTO(
                    answer="Grounded feedback for your project.",
                    suggestions=[],
                ).model_dump_json()
            return InterviewPrepPlanDTO(
                questions=[
                    InterviewQuestionDTO(
                        category="project_based",
                        question="Walk me through SECRET_PROJECT_ALPHA.",
                        focus_area="Python",
                    )
                ]
            ).model_dump_json()

    client.app.dependency_overrides[get_gemini_client] = lambda: _CapturingAIClient()
    try:
        # 1. Generate & persist 30-day roadmap for User A
        rm_resp = client.post(
            "/api/v1/career/roadmap",
            headers=headers_a,
            json={"match_id": match_a, "plan_days": 30, "weekly_hours": 10},
        )
        assert rm_resp.status_code == status.HTTP_200_OK
        task_id = rm_resp.json()["tasks"][0]["id"]

        # Toggle completion
        tog = client.patch(
            f"/api/v1/career/roadmap/tasks/{task_id}",
            headers=headers_a,
            json={"is_completed": True},
        )
        assert tog.status_code == status.HTTP_200_OK
        assert tog.json()["is_completed"] is True

        # 2. Resume assistant
        asst = client.post(
            "/api/v1/career/resume-assistant",
            headers=headers_a,
            json={"analysis_id": analysis_a, "match_id": match_a, "prompt_type": "improve_projects"},
        )
        assert asst.status_code == status.HTTP_200_OK
        assert "verify" in asst.json()["verification_notice"].lower()

        # 3. Interview prep
        iv = client.post(
            "/api/v1/career/interview-questions",
            headers=headers_a,
            json={"analysis_id": analysis_a, "match_id": match_a, "difficulty": "fresher"},
        )
        assert iv.status_code == status.HTTP_200_OK
        assert "do not represent guaranteed" in iv.json()["disclaimer"].lower()

        # Context isolation: User A prompts never contain User B's project
        assert all("SECRET_PROJECT_ALPHA" in p for p in captured_prompts)
        assert all("SECRET_PROJECT_BETA" not in p for p in captured_prompts)

        # Cross-user authorization: User B cannot access User A's roadmap, assistant, or simulator
        assert client.get(f"/api/v1/career/roadmap/{match_a}", headers=headers_b).status_code == 404
        assert (
            client.post(
                "/api/v1/career/resume-assistant",
                headers=headers_b,
                json={"analysis_id": analysis_a, "prompt_type": "improve_summary"},
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/api/v1/simulator/run",
                headers=headers_b,
                json={"analysis_id": analysis_a, "match_id": match_a, "hypothetical_skills": ["Docker"]},
            ).status_code
            == 404
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)


def test_what_if_simulation_vs_explicit_skill_confirmation(client: TestClient) -> None:
    headers = _register_and_headers(client, "sim.user@university.edu")
    analysis_id, match_id = _create_analysis_and_match(client, headers, "SimProject")

    # 1. Run simulation (must NOT modify real saved skills)
    sim_resp = client.post(
        "/api/v1/simulator/run",
        headers=headers,
        json={
            "analysis_id": analysis_id,
            "match_id": match_id,
            "hypothetical_skills": ["FastAPI", "PostgreSQL", "Docker"],
        },
    )
    assert sim_resp.status_code == status.HTTP_200_OK
    sim_data = sim_resp.json()
    assert sim_data["simulated_match_score"] > sim_data["current_match_score"]
    assert "not been modified" in sim_data["projection_notice"].lower()

    detail_before = client.get(f"/api/v1/resumes/analyses/{analysis_id}/detail", headers=headers).json()
    assert [s["canonical_name"] for s in detail_before["extracted_profile"]["skills"]] == ["python"]

    # 2. Confirm without explicit flag -> 422 rejected
    unconfirmed = client.post(
        "/api/v1/simulator/confirm-skills",
        headers=headers,
        json={
            "analysis_id": analysis_id,
            "confirmed_skills": ["FastAPI"],
            "confirm_update": False,
        },
    )
    assert unconfirmed.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # 3. Explicit confirmation updates real profile
    confirmed = client.post(
        "/api/v1/simulator/confirm-skills",
        headers=headers,
        json={
            "analysis_id": analysis_id,
            "confirmed_skills": ["FastAPI", "Postgres"],
            "confirm_update": True,
        },
    )
    assert confirmed.status_code == status.HTTP_200_OK
    updated_skills = [s["canonical_name"] for s in confirmed.json()["extracted_profile"]["skills"]]
    assert set(updated_skills) == {"python", "fastapi", "postgresql"}


def test_ai_career_endpoint_rate_limiting(
    client: TestClient, test_settings: Settings
) -> None:
    headers = _register_and_headers(client, "ratelimit.ai@university.edu")
    analysis_id, match_id = _create_analysis_and_match(client, headers, "RLProject")

    class _FastFakeAI(GeminiClientWrapper):
        def __init__(self) -> None:
            pass

        def generate_structured_json(self, **kwargs) -> str:
            return ResumeAssistantPlanDTO(answer="Ok", suggestions=[]).model_dump_json()

    client.app.dependency_overrides[get_gemini_client] = lambda: _FastFakeAI()
    try:
        for _ in range(test_settings.ai_rate_limit_per_hour):
            r = client.post(
                "/api/v1/career/resume-assistant",
                headers=headers,
                json={"analysis_id": analysis_id, "match_id": match_id, "prompt_type": "improve_summary"},
            )
            assert r.status_code == status.HTTP_200_OK

        blocked = client.post(
            "/api/v1/career/resume-assistant",
            headers=headers,
            json={"analysis_id": analysis_id, "match_id": match_id, "prompt_type": "improve_summary"},
        )
        assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)
