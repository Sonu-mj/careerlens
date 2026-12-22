"""End-to-end Phase 08 integration tests: registration -> extraction -> scoring -> matching -> roadmap -> dashboard -> PDF -> deletion."""

import fitz
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.api.v1.resumes import get_gemini_client
from app.models.job import JobMatchResult, LearningRecommendation
from app.models.resume import ResumeAnalysis
from app.models.user import User
from app.schemas.career import RoadmapPlanDTO, RoadmapTaskDTO
from app.schemas.extraction import (
    EducationDTO,
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    ProjectDTO,
)


def _make_resume_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        (
            "Meera Kulkarni\n"
            "TECHNICAL SKILLS\n"
            "Python, FastAPI, PostgreSQL\n"
            "EDUCATION\n"
            "B.Tech Computer Science, Pune University (2022-2026)\n"
            "PROJECTS\n"
            "CareerLens Demo: Built REST APIs with FastAPI and PostgreSQL.\n"
        ),
    )
    return doc.tobytes()


class _JourneyFakeAI(GeminiClientWrapper):
    def __init__(self) -> None:
        pass

    def generate_structured_json(self, *, system_prompt: str, user_prompt: str, response_schema):
        if response_schema is ExtractedResumeProfileDTO:
            return ExtractedResumeProfileDTO(
                candidate_name="Meera Kulkarni",
                professional_summary="CS student specializing in Python APIs.",
                graduation_year=2026,
                skills=[
                    ExtractedSkillDTO(
                        raw_name="Python",
                        canonical_name="python",
                        category="programming_language",
                        has_evidence=True,
                        evidence_source="project",
                        evidence_snippet="Built REST APIs with FastAPI and PostgreSQL",
                    ),
                    ExtractedSkillDTO(
                        raw_name="FastAPI",
                        canonical_name="fastapi",
                        category="framework",
                        has_evidence=True,
                        evidence_source="project",
                        evidence_snippet="Built REST APIs with FastAPI and PostgreSQL",
                    ),
                ],
                education=[
                    EducationDTO(
                        degree="B.Tech",
                        field_of_study="Computer Science",
                        institution="Pune University",
                        end_year=2026,
                    )
                ],
                projects=[
                    ProjectDTO(
                        title="CareerLens Demo",
                        problem_solved="Resume analysis API",
                        technologies_used=["python", "fastapi", "postgresql"],
                        candidate_contribution="Built backend",
                        complexity_tier=2,
                    )
                ],
            ).model_dump_json()

        return RoadmapPlanDTO(
            tasks=[
                RoadmapTaskDTO(
                    phase_label="Week 1",
                    skill_to_develop="Docker",
                    why_it_matters="Standardizes deployment.",
                    learning_objective="Containerize FastAPI service.",
                    practice_exercise="Write a multi-stage Dockerfile.",
                    mini_project_recommendation="Dockerized FastAPI App",
                    estimated_hours=6,
                    priority_rank=1,
                )
            ]
        ).model_dump_json()


def test_full_user_journey_to_pdf_report_and_account_deletion(
    client: TestClient, db_session: Session
) -> None:
    # 1. Register User A
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "email": "meera@university.edu",
            "password": "StrongPassword123",
            "full_name": "Meera Kulkarni",
        },
    )
    assert reg_a.status_code == status.HTTP_201_CREATED
    headers_a = {"Authorization": f"Bearer {reg_a.json()['tokens']['access_token']}"}

    # Empty dashboard before any upload
    empty_dash = client.get("/api/v1/dashboard/summary", headers=headers_a)
    assert empty_dash.status_code == status.HTTP_200_OK
    assert empty_dash.json()["total_analyses"] == 0
    assert empty_dash.json()["latest_resume_score"] is None

    # Set career goal
    client.put(
        "/api/v1/profile",
        headers=headers_a,
        json={
            "target_role": "Junior Backend Developer",
            "experience_level": "fresher",
            "preferred_rubric": "auto",
        },
    )

    client.app.dependency_overrides[get_gemini_client] = lambda: _JourneyFakeAI()
    try:
        # 2. Extract
        ext = client.post(
            "/api/v1/resumes/extract",
            headers=headers_a,
            files={"file": ("meera_cv.pdf", _make_resume_pdf(), "application/pdf")},
        )
        assert ext.status_code == status.HTTP_200_OK
        ext_data = ext.json()

        # 3. Save reviewed analysis
        saved = client.post(
            "/api/v1/resumes/analyses",
            headers=headers_a,
            json={
                "source_filename": ext_data["source_filename"],
                "file_type": ext_data["file_type"],
                "file_size_bytes": ext_data["file_size_bytes"],
                "layout_signals": ext_data["layout_signals"],
                "extracted_profile": ext_data["extracted_profile"],
            },
        )
        assert saved.status_code == status.HTTP_201_CREATED
        analysis_id = saved.json()["id"]

        # 4. Score & ATS
        scored = client.post(
            f"/api/v1/resumes/analyses/{analysis_id}/score",
            headers=headers_a,
            json={"rubric_mode": "auto"},
        )
        assert scored.status_code == status.HTTP_200_OK
        resume_score = scored.json()["resume_score"]["total_score"]

        # 5. Match against sample role template
        templates = client.get(
            "/api/v1/jobs/templates?category=Backend+Development", headers=headers_a
        ).json()
        match_resp = client.post(
            "/api/v1/matches/evaluate",
            headers=headers_a,
            json={"analysis_id": analysis_id, "job_template_id": templates[0]["id"]},
        )
        assert match_resp.status_code == status.HTTP_201_CREATED
        match_id = match_resp.json()["id"]

        # 6. Roadmap + mark task complete
        rm = client.post(
            "/api/v1/career/roadmap",
            headers=headers_a,
            json={"match_id": match_id, "plan_days": 30, "weekly_hours": 10},
        )
        assert rm.status_code == status.HTTP_200_OK
        task_id = rm.json()["tasks"][0]["id"]
        client.patch(
            f"/api/v1/career/roadmap/tasks/{task_id}",
            headers=headers_a,
            json={"is_completed": True},
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)

    # 7. Dashboard summary & History reflect real saved data
    dash = client.get("/api/v1/dashboard/summary", headers=headers_a)
    assert dash.status_code == status.HTTP_200_OK
    dash_json = dash.json()
    assert dash_json["total_analyses"] == 1
    assert dash_json["latest_resume_score"] == resume_score
    assert dash_json["current_career_goal"] == "Junior Backend Developer"
    assert dash_json["roadmap_progress"]["percent"] == 100
    assert len(dash_json["score_trends"]) == 1

    hist = client.get("/api/v1/history", headers=headers_a)
    assert hist.status_code == status.HTTP_200_OK
    assert len(hist.json()) == 1

    # 8. Stream downloadable PDF report & verify contents via PyMuPDF
    pdf_resp = client.get(
        f"/api/v1/resumes/analyses/{analysis_id}/report", headers=headers_a
    )
    assert pdf_resp.status_code == status.HTTP_200_OK
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    pdf_doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
    pdf_text = "\n".join(page.get_text("text") for page in pdf_doc)
    pdf_doc.close()
    assert "Meera Kulkarni" in pdf_text
    assert f"{resume_score} / 100" in pdf_text
    assert "Docker" in pdf_text

    # 9. User B cannot access User A's PDF report or history
    client.cookies.clear()
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@university.edu",
            "password": "StrongPassword123",
            "full_name": "Other User",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['tokens']['access_token']}"}
    assert (
        client.get(
            f"/api/v1/resumes/analyses/{analysis_id}/report", headers=headers_b
        ).status_code
        == status.HTTP_404_NOT_FOUND
    )
    assert client.get("/api/v1/history", headers=headers_b).json() == []

    # 10. Account deletion requires correct password and cascades all User A data
    bad_del = client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=headers_a,
        json={"confirm_password": "WrongPassword!"},
    )
    assert bad_del.status_code == status.HTTP_401_UNAUTHORIZED

    good_del = client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=headers_a,
        json={"confirm_password": "StrongPassword123"},
    )
    assert good_del.status_code == status.HTTP_204_NO_CONTENT

    assert db_session.scalar(select(User).where(User.email == "meera@university.edu")) is None
    assert db_session.scalar(select(ResumeAnalysis)) is None
    assert db_session.scalar(select(JobMatchResult)) is None
    assert db_session.scalar(select(LearningRecommendation)) is None
