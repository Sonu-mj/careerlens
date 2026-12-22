"""Integration tests for Phase 04 Gemini extraction review and user-approved persistence."""

import fitz
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import GeminiClientWrapper
from app.api.v1.resumes import get_gemini_client
from app.core.exceptions import AppException
from app.models.resume import (
    CertificationEntry,
    EducationEntry,
    ExtractedSkill,
    ProjectEntry,
    ResumeAnalysis,
    WorkExperienceEntry,
)
from app.schemas.extraction import (
    CertificationDTO,
    EducationDTO,
    ExperienceDTO,
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    ProjectDTO,
)


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123", "full_name": "Candidate User"},
    )
    assert resp.status_code == status.HTTP_201_CREATED
    return {"Authorization": f"Bearer {resp.json()['tokens']['access_token']}"}


def _make_fixture_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        (
            "Riya Verma\n"
            "PROFESSIONAL SUMMARY\n"
            "CS undergraduate building ML and backend web services.\n"
            "TECHNICAL SKILLS\n"
            "Python, sklearn, Postgres, JS\n"
            "EDUCATION\n"
            "B.Tech Computer Science, NIT (2022-2026)\n"
            "INTERNSHIPS\n"
            "Backend Intern at FinTech Co (3 months)\n"
            "PROJECTS\n"
            "Fraud Detector: Built ML pipeline with sklearn and Postgres reducing false positives by 18%.\n"
            "CERTIFICATIONS\n"
            "AWS Cloud Practitioner\n"
        ),
    )
    return doc.tobytes()


class _FakeGeminiClient(GeminiClientWrapper):
    def __init__(self, payload: str | Exception) -> None:
        self._payload = payload

    def generate_structured_json(self, **kwargs) -> str:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_extract_endpoint_uses_parser_and_mocked_gemini_without_saving_to_db(
    client: TestClient, db_session: Session
) -> None:
    headers = _register_and_headers(client, "extract.user@university.edu")

    dto = ExtractedResumeProfileDTO(
        candidate_name="Riya Verma",
        professional_summary="CS undergraduate building ML and backend web services.",
        graduation_year=2026,
        skills=[
            ExtractedSkillDTO(
                raw_name="sklearn",
                canonical_name="sklearn",
                category="ai_ml",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Built ML pipeline with sklearn and Postgres",
                source_section="projects",
                page_number=1,
                confidence="high",
            ),
            ExtractedSkillDTO(
                raw_name="Postgres",
                canonical_name="postgres",
                category="database",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Built ML pipeline with sklearn and Postgres",
                source_section="projects",
                page_number=1,
                confidence="high",
            ),
        ],
        education=[
            EducationDTO(
                degree="B.Tech",
                field_of_study="Computer Science",
                institution="NIT",
                start_year=2022,
                end_year=2026,
                confidence="high",
            )
        ],
        internships=[
            ExperienceDTO(
                job_title="Backend Intern",
                organization="FinTech Co",
                employment_type="internship",
                duration_months=3,
                confidence="high",
            )
        ],
        projects=[
            ProjectDTO(
                title="Fraud Detector",
                problem_solved="Detect fraudulent transactions accurately",
                technologies_used=["sklearn", "Postgres"],
                candidate_contribution="Built ML pipeline and database schema",
                outcomes="Reduced false positives by 18%",
                has_quantified_impact=True,
                complexity_tier=2,
                confidence="high",
            )
        ],
        certifications=[
            CertificationDTO(
                name="AWS Cloud Practitioner",
                issuer="AWS",
                entry_type="certification",
                confidence="high",
            )
        ],
    )

    client.app.dependency_overrides[get_gemini_client] = lambda: _FakeGeminiClient(
        dto.model_dump_json()
    )
    try:
        resp = client.post(
            "/api/v1/resumes/extract",
            headers=headers,
            files={"file": ("riya_resume.pdf", _make_fixture_pdf(), "application/pdf")},
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)

    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["source_filename"] == "riya_resume.pdf"
    profile = data["extracted_profile"]
    assert profile["candidate_name"] == "Riya Verma"
    assert [s["canonical_name"] for s in profile["skills"]] == ["scikit-learn", "postgresql"]
    assert profile["projects"][0]["technologies_used"] == ["scikit-learn", "postgresql"]

    # Nothing persisted until user reviews and approves
    assert db_session.scalar(select(ResumeAnalysis)) is None


def test_extract_endpoint_returns_error_on_ai_timeout_without_fabricating(
    client: TestClient,
) -> None:
    headers = _register_and_headers(client, "timeout.user@university.edu")

    timeout_err = AppException(
        code="AI_TIMEOUT",
        message="AI extraction timed out. Please retry.",
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
    )
    client.app.dependency_overrides[get_gemini_client] = lambda: _FakeGeminiClient(timeout_err)
    try:
        resp = client.post(
            "/api/v1/resumes/extract",
            headers=headers,
            files={"file": ("riya_resume.pdf", _make_fixture_pdf(), "application/pdf")},
        )
    finally:
        client.app.dependency_overrides.pop(get_gemini_client, None)

    assert resp.status_code == status.HTTP_504_GATEWAY_TIMEOUT
    assert resp.json()["error"]["code"] == "AI_TIMEOUT"


def test_save_reviewed_analysis_persists_structured_data_and_isolates_users(
    client: TestClient, db_session: Session
) -> None:
    headers_a = _register_and_headers(client, "owner.a@university.edu")

    save_payload = {
        "source_filename": "riya_resume.pdf",
        "file_type": "pdf",
        "file_size_bytes": 4096,
        "layout_signals": {
            "page_count": 1,
            "word_count": 42,
            "char_count": 280,
            "bullet_count": 2,
            "has_tables": False,
            "multi_column_suspected": False,
            "image_only_suspected": False,
        },
        "extracted_profile": {
            "candidate_name": "Riya Verma (Corrected)",
            "professional_summary": "Updated summary",
            "graduation_year": 2026,
            "skills": [
                {
                    "raw_name": "JS",
                    "canonical_name": "js",
                    "category": "programming_language",
                    "has_evidence": True,
                    "evidence_source": "project",
                    "evidence_snippet": "Built frontend dashboard in JS",
                    "confidence": "high",
                }
            ],
            "education": [
                {
                    "degree": "B.Tech",
                    "field_of_study": "Computer Science",
                    "institution": "NIT",
                    "end_year": 2026,
                }
            ],
            "experience": [],
            "internships": [
                {
                    "job_title": "Backend Intern",
                    "organization": "FinTech Co",
                    "employment_type": "internship",
                    "duration_months": 3,
                }
            ],
            "projects": [
                {
                    "title": "Fraud Detector",
                    "problem_solved": "Detect fraudulent transactions",
                    "technologies_used": ["sklearn", "Postgres"],
                    "candidate_contribution": "Built API",
                    "outcomes": "18% fewer false positives",
                    "has_quantified_impact": True,
                    "complexity_tier": 2,
                }
            ],
            "certifications": [
                {"name": "AWS Cloud Practitioner", "issuer": "AWS", "entry_type": "certification"}
            ],
            "achievements": [
                {"name": "Hackathon Winner", "entry_type": "hackathon"}
            ],
        },
    }

    saved_resp = client.post("/api/v1/resumes/analyses", headers=headers_a, json=save_payload)
    assert saved_resp.status_code == status.HTTP_201_CREATED
    saved = saved_resp.json()
    analysis_id = saved["id"]
    assert saved["analysis_status"] == "extracted"
    assert saved["extracted_profile"]["candidate_name"] == "Riya Verma (Corrected)"
    assert saved["extracted_profile"]["skills"][0]["canonical_name"] == "javascript"

    # Verify child tables persisted in DB
    assert db_session.scalar(select(ExtractedSkill)) is not None
    assert db_session.scalar(select(EducationEntry)) is not None
    assert db_session.scalar(select(ProjectEntry)) is not None
    assert db_session.scalar(select(WorkExperienceEntry)) is not None
    assert db_session.scalar(select(CertificationEntry)) is not None

    # Owner can fetch detail
    detail_a = client.get(f"/api/v1/resumes/analyses/{analysis_id}/detail", headers=headers_a)
    assert detail_a.status_code == status.HTTP_200_OK
    assert detail_a.json()["extracted_profile"]["projects"][0]["technologies_used"] == [
        "scikit-learn",
        "postgresql",
    ]

    # Other user cannot fetch detail
    client.cookies.clear()
    headers_b = _register_and_headers(client, "other.b@university.edu")
    detail_b = client.get(f"/api/v1/resumes/analyses/{analysis_id}/detail", headers=headers_b)
    assert detail_b.status_code == status.HTTP_404_NOT_FOUND
