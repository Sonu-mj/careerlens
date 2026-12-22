"""Unit tests for configuration parsing and sensitive-data log redaction."""

import logging

import pytest

from app.core.config import Settings
from app.core.logging import SensitiveDataFilter, redact_text, sanitize_mapping


def test_settings_parses_comma_separated_cors_origins() -> None:
    cfg = Settings(cors_origins="https://app.example.com, http://localhost:5173")
    assert cfg.cors_origins == ["https://app.example.com", "http://localhost:5173"]


def test_settings_rejects_wildcard_cors_origin() -> None:
    with pytest.raises(ValueError, match="Wildcard"):
        Settings(cors_origins=["*"])


def test_redact_text_masks_tokens_emails_and_api_keys() -> None:
    sample = (
        "Authorization=Bearer eyJhbGciOiJIUzI1NiJ9.abc.def "
        "email=student@university.edu key=AIzaSyDummyKey1234567890abcdef"
    )
    redacted = redact_text(sample)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "student@university.edu" not in redacted
    assert "AIzaSyDummyKey1234567890abcdef" not in redacted
    assert "[REDACTED]" in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_API_KEY]" in redacted


def test_sanitize_mapping_masks_sensitive_keys() -> None:
    payload = {
        "request_id": "req_123",
        "password": "my-secret-password",
        "gemini_api_key": "AIzaSySecretKey12345678901234",
        "resume_text": "Private resume content",
        "nested": {"authorization": "Bearer secret-jwt"},
    }
    cleaned = sanitize_mapping(payload)
    assert cleaned["request_id"] == "req_123"
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["gemini_api_key"] == "[REDACTED]"
    assert cleaned["resume_text"] == "[REDACTED]"
    assert cleaned["nested"]["authorization"] == "[REDACTED]"


def test_logging_filter_redacts_record_messages() -> None:
    log_filter = SensitiveDataFilter()
    record = logging.LogRecord(
        name="careerlens",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="User email user@example.com with Bearer secretToken123",
        args=(),
        exc_info=None,
    )
    assert log_filter.filter(record) is True
    assert "user@example.com" not in record.msg
    assert "secretToken123" not in record.msg
