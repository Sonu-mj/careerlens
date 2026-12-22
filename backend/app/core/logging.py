"""Structured logging with sensitive-data redaction."""

import logging
import re
from typing import Any

SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "password",
        "confirm_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "jwt_secret_key",
        "api_key",
        "gemini_api_key",
        "resume_text",
        "raw_text",
        "raw_jd_text",
        "email",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_API_KEY_RE = re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b")


def redact_text(value: str) -> str:
    """Mask bearer tokens, emails, and Google API keys in log strings."""
    masked = _BEARER_RE.sub(r"\1[REDACTED]", value)
    masked = _API_KEY_RE.sub("[REDACTED_API_KEY]", masked)
    masked = _EMAIL_RE.sub("[REDACTED_EMAIL]", masked)
    return masked


def sanitize_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow-sanitized copy of a mapping with sensitive keys redacted."""
    sanitized: dict[str, Any] = {}
    for key, val in data.items():
        if key.lower() in SENSITIVE_KEYS:
            sanitized[key] = "[REDACTED]"
        elif isinstance(val, dict):
            sanitized[key] = sanitize_mapping(val)
        elif isinstance(val, str):
            sanitized[key] = redact_text(val)
        else:
            sanitized[key] = val
    return sanitized


class SensitiveDataFilter(logging.Filter):
    """Logging filter that redacts sensitive patterns from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_text(arg) if isinstance(arg, str) else arg for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = sanitize_mapping(record.args)
        return True


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure application logger with redaction filter."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger = logging.getLogger("careerlens")
    logger.setLevel(numeric_level)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SensitiveDataFilter())
        logger.addHandler(handler)
    else:
        for handler in logger.handlers:
            if not any(isinstance(f, SensitiveDataFilter) for f in handler.filters):
                handler.addFilter(SensitiveDataFilter())

    logger.propagate = False
    return logger
