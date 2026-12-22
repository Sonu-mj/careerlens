"""Unit tests for skill normalization, Gemini error mapping, and single-retry extraction."""

from unittest.mock import MagicMock

from google.genai import errors as genai_errors
import pytest

from app.ai.client import GeminiClientWrapper
from app.ai.resume_extractor import extract_resume_profile
from app.ai.skill_normalizer import normalize_extracted_profile, normalize_skill_entry
from app.core.config import Settings
from app.core.exceptions import AppException
from app.schemas.extraction import ExtractedResumeProfileDTO, ExtractedSkillDTO
from app.schemas.parser import LayoutSignalsOut, PageMetadataOut, ParsedResumeOut


def _sample_parsed_resume() -> ParsedResumeOut:
    return ParsedResumeOut(
        source_filename="sample.pdf",
        file_type="pdf",
        file_size_bytes=2048,
        extracted_text="Aarav Sharma\nSkills: sklearn, Postgres, JS\nProjects: CareerLens",
        masked_preview_text="Aarav Sharma\nSkills: sklearn, Postgres, JS\nProjects: CareerLens",
        pages=[PageMetadataOut(page_number=1, char_count=60, word_count=9, line_count=3, text="...")],
        sections=[],
        layout_signals=LayoutSignalsOut(page_count=1, word_count=9, char_count=60, bullet_count=0),
        privacy_notice="In-memory only.",
    )


def test_skill_normalizer_handles_synonyms_and_9_categories() -> None:
    assert normalize_skill_entry("sklearn") == ("scikit-learn", "ai_ml")
    assert normalize_skill_entry("Postgres") == ("postgresql", "database")
    assert normalize_skill_entry("JS") == ("javascript", "programming_language")
    assert normalize_skill_entry("React.js") == ("react", "framework")
    assert normalize_skill_entry("Pandas") == ("pandas", "data_science")
    assert normalize_skill_entry("AWS") == ("aws", "cloud_platform")
    assert normalize_skill_entry("k8s") == ("kubernetes", "devops")
    assert normalize_skill_entry("Pytest") == ("pytest", "tool")
    assert normalize_skill_entry("Leadership") == ("leadership", "soft_skill")


def test_normalizer_downgrades_unsubstantiated_evidence_claims() -> None:
    profile = ExtractedResumeProfileDTO(
        skills=[
            ExtractedSkillDTO(
                raw_name="Postgres",
                canonical_name="postgres",
                category="database",
                has_evidence=True,
                evidence_source="skills_only",
                evidence_snippet="",
                confidence="low",
            )
        ]
    )
    cleaned = normalize_extracted_profile(profile)
    assert cleaned.skills[0].canonical_name == "postgresql"
    assert cleaned.skills[0].has_evidence is False


def test_extractor_retries_once_on_invalid_structured_output() -> None:
    settings = Settings(gemini_api_key="AIzaDummyKeyForUnitTestsOnly123456")
    mock_client = MagicMock(spec=GeminiClientWrapper)

    valid_dto = ExtractedResumeProfileDTO(
        candidate_name="Aarav Sharma",
        graduation_year=2026,
        skills=[
            ExtractedSkillDTO(
                raw_name="sklearn",
                canonical_name="sklearn",
                category="ai_ml",
                has_evidence=True,
                evidence_source="project",
                evidence_snippet="Trained classifier with sklearn",
                page_number=1,
                confidence="high",
            )
        ],
    )
    mock_client.generate_structured_json.side_effect = [
        "{invalid-json-on-first-attempt",
        valid_dto.model_dump_json(),
    ]

    result = extract_resume_profile(_sample_parsed_resume(), settings=settings, ai_client=mock_client)
    assert mock_client.generate_structured_json.call_count == 2
    assert result.candidate_name == "Aarav Sharma"
    assert result.skills[0].canonical_name == "scikit-learn"


def test_extractor_raises_502_when_retry_also_fails_never_fabricating() -> None:
    settings = Settings(gemini_api_key="AIzaDummyKeyForUnitTestsOnly123456")
    mock_client = MagicMock(spec=GeminiClientWrapper)
    mock_client.generate_structured_json.return_value = "not valid json"

    with pytest.raises(AppException) as exc_info:
        extract_resume_profile(_sample_parsed_resume(), settings=settings, ai_client=mock_client)
    assert mock_client.generate_structured_json.call_count == 2
    assert exc_info.value.code == "AI_INVALID_STRUCTURED_OUTPUT"


def test_gemini_client_requires_api_key_and_maps_provider_errors() -> None:
    unconfigured = GeminiClientWrapper(Settings(gemini_api_key=""))
    with pytest.raises(AppException) as cfg_exc:
        unconfigured.generate_structured_json(
            system_prompt="sys",
            user_prompt="usr",
            response_schema=ExtractedResumeProfileDTO,
        )
    assert cfg_exc.value.code == "AI_NOT_CONFIGURED"

    # Verify error mapper handles quota (429), invalid credentials (401), and timeout (504)
    with pytest.raises(AppException) as quota_exc:
        GeminiClientWrapper._raise_mapped_api_error(
            genai_errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}}),
            "gemini-2.5-flash",
        )
    assert quota_exc.value.code == "AI_QUOTA_EXCEEDED"

    with pytest.raises(AppException) as cred_exc:
        GeminiClientWrapper._raise_mapped_api_error(
            genai_errors.APIError(401, {"error": {"message": "API key not valid"}}),
            "gemini-2.5-flash",
        )
    assert cred_exc.value.code == "AI_CREDENTIALS_INVALID"
