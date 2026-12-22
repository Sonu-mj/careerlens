"""Unit tests for Argon2id security primitives, JWT lifecycle, and Alembic migrations."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
import jwt
import pytest
from sqlalchemy import create_engine, inspect

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    verify_csrf_tokens,
    verify_password,
)


def test_argon2id_password_hashing_and_verification() -> None:
    raw = "StrongPass123!"
    hashed = hash_password(raw)
    assert hashed.startswith("$argon2id$")
    assert raw not in hashed
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_access_token_creation_and_expiration_detection() -> None:
    settings = Settings(
        jwt_secret_key="unit-test-jwt-secret-key-over-thirty-two-chars",
        access_token_expire_minutes=15,
    )
    uid = uuid.uuid4()
    token, expires_in = create_access_token(uid, settings)
    assert expires_in == 900

    decoded = decode_access_token(token, settings)
    assert decoded["sub"] == str(uid)
    assert decoded["type"] == "access"

    expired_payload = {
        "sub": str(uid),
        "type": "access",
        "iat": int((datetime.now(timezone.utc) - timedelta(minutes=30)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
    }
    expired_token = jwt.encode(expired_payload, settings.jwt_secret_key, algorithm="HS256")
    with pytest.raises(AppException) as exc_info:
        decode_access_token(expired_token, settings)
    assert exc_info.value.code == "TOKEN_EXPIRED"


def test_refresh_token_hashing_and_csrf_comparison() -> None:
    digest = hash_refresh_token("opaque-refresh-token")
    assert len(digest) == 64
    assert digest != "opaque-refresh-token"
    assert verify_csrf_tokens("abc123", "abc123") is True
    assert verify_csrf_tokens("abc123", "xyz789") is False
    assert verify_csrf_tokens(None, "abc123") is False


def test_alembic_upgrade_head_creates_all_phase_02_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        alembic_ini = Path(__file__).resolve().parents[2] / "alembic.ini"
        alembic_cfg = Config(str(alembic_ini))
        alembic_cfg.set_main_option("script_location", str(alembic_ini.parent / "alembic"))
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "users",
            "candidate_profiles",
            "refresh_tokens",
            "resume_analyses",
            "extracted_skills",
            "education_entries",
            "project_entries",
            "work_experience_entries",
            "certification_entries",
            "job_role_templates",
            "user_job_descriptions",
            "job_match_results",
            "skill_gaps",
            "learning_recommendations",
            "alembic_version",
        }.issubset(tables)
        engine.dispose()
    finally:
        get_settings.cache_clear()
