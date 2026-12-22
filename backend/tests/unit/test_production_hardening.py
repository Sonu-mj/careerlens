"""Unit tests for Phase 09 production hardening, Render DATABASE_URL normalization, and CORS."""

import pytest

from app.core.config import Settings
from app.main import create_app


def test_render_database_url_normalization() -> None:
    s1 = Settings(database_url="postgres://user:pass@dpg-123-a:5432/careerlens")
    assert s1.database_url == "postgresql+psycopg://user:pass@dpg-123-a:5432/careerlens"

    s2 = Settings(database_url="postgresql://user:pass@dpg-123-a:5432/careerlens")
    assert s2.database_url == "postgresql+psycopg://user:pass@dpg-123-a:5432/careerlens"


def test_production_validation_rejects_unsafe_configs_and_accepts_valid_config() -> None:
    # SQLite rejected in production
    with pytest.raises(ValueError, match="SQLite"):
        create_app(
            Settings(
                environment="production",
                debug=False,
                database_url="sqlite:///./prod.db",
                jwt_secret_key="a-very-strong-production-secret-at-least-32-chars",
                frontend_origin="https://careerlens.onrender.com",
            )
        )

    # Debug=True rejected in production
    with pytest.raises(ValueError, match="DEBUG"):
        create_app(
            Settings(
                environment="production",
                debug=True,
                database_url="postgresql://user:pass@host:5432/db",
                jwt_secret_key="a-very-strong-production-secret-at-least-32-chars",
                frontend_origin="https://careerlens.onrender.com",
            )
        )

    # Weak JWT secret rejected in production
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app(
            Settings(
                environment="production",
                debug=False,
                database_url="postgresql://user:pass@host:5432/db",
                jwt_secret_key="short",
                frontend_origin="https://careerlens.onrender.com",
            )
        )

    # Valid production configuration succeeds and strips localhost CORS
    prod_settings = Settings(
        environment="production",
        debug=False,
        database_url="postgres://user:pass@host:5432/db",
        jwt_secret_key="a-very-strong-production-secret-at-least-32-chars",
        frontend_origin="https://careerlens-frontend.onrender.com",
        max_upload_mb=8,
    )
    app = create_app(prod_settings)
    assert prod_settings.cors_origins == ["https://careerlens-frontend.onrender.com"]
    assert prod_settings.effective_cookie_secure is True
    assert prod_settings.effective_cookie_samesite == "none"
    assert prod_settings.max_upload_bytes == 8 * 1024 * 1024
    assert app.docs_url is None
    assert app.redoc_url is None
