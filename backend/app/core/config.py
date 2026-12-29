"""Application configuration loaded from environment variables with production validation."""

from functools import lru_cache
import json
from typing import Any, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings backed by environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "CareerLens AI API"
    app_version: str = "1.0.0"
    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
    )
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # Explicit frontend origins allowed by CORS. Wildcards are disallowed when credentials are enabled.
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    frontend_origin: str = ""

    # PostgreSQL connection string (psycopg 3)
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/careerlens"

    # JWT & Auth configuration
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    auth_rate_limit_per_minute: int = 10
    ai_rate_limit_per_hour: int = 30
    rate_limit_enabled: bool = True

    # Cookie settings for cross-origin Render deployment vs local HTTP dev
    cookie_secure: bool | None = None
    cookie_samesite: Literal["lax", "strict", "none"] | None = None
    refresh_cookie_name: str = "careerlens_refresh_token"
    csrf_cookie_name: str = "careerlens_csrf_token"

    # Document ingestion limits
    max_upload_mb: float | None = None
    max_upload_bytes: int = 8 * 1024 * 1024  # 8 MB
    max_pdf_pages: int = 20

    # Google Gemini API (backend-only)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 30.0

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: Any) -> str:
        """Normalize Render postgres:// or postgresql:// URLs to SQLAlchemy psycopg 3 dialect."""
        url = str(value or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept either a JSON array or comma-separated list of origins."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("CORS_ORIGINS must be a list or comma-separated string.")

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_origin(cls, origins: list[str]) -> list[str]:
        """Enforce explicit frontend origins instead of wildcard '*'."""
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS; specify explicit origins.")
        return origins

    @model_validator(mode="after")
    def sync_derived_fields(self) -> "Settings":
        """Apply FRONTEND_ORIGIN and MAX_UPLOAD_MB overrides cleanly."""
        if self.frontend_origin.strip():
            origin = self.frontend_origin.strip().rstrip("/")
            if origin == "*":
                raise ValueError("Wildcard '*' is not allowed in FRONTEND_ORIGIN.")
            if origin not in self.cors_origins:
                self.cors_origins = [origin, *self.cors_origins]
            if self.environment.lower() == "production":
                # In production, restrict CORS to explicitly configured non-localhost origins unless overridden
                self.cors_origins = [
                    o for o in self.cors_origins if not o.startswith("http://localhost") and not o.startswith("http://127.0.0.1")
                ]

        if self.max_upload_mb is not None and self.max_upload_mb > 0:
            self.max_upload_bytes = int(self.max_upload_mb * 1024 * 1024)

        return self

    def validate_production_readiness(self) -> None:
        """Fail fast at startup if critical production security settings are missing or unsafe."""
        if self.environment.lower() != "production":
            return

        if self.debug:
            raise ValueError("DEBUG must be false in production.")
        if self.database_url.startswith("sqlite"):
            raise ValueError("SQLite is not permitted in production; configure PostgreSQL DATABASE_URL.")
        if len(self.jwt_secret_key.strip()) < 32 or self.jwt_secret_key.startswith("replace-with-"):
            raise ValueError("JWT_SECRET_KEY must be a strong secret of at least 32 characters in production.")
        if not self.cors_origins:
            raise ValueError("At least one explicit frontend origin must be configured in production.")
        if not self.gemini_api_key.strip() or self.gemini_api_key.strip().startswith("replace-with-"):
            raise ValueError("GEMINI_API_KEY must be configured in production.")

    @property
    def effective_cookie_secure(self) -> bool:
        """Use Secure cookies in production (or when explicitly configured)."""
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.environment.lower() == "production"

    @property
    def effective_cookie_samesite(self) -> Literal["lax", "strict", "none"]:
        """Use SameSite=None for cross-origin Render HTTPS deployments, Lax for local HTTP dev."""
        if self.cookie_samesite is not None:
            return self.cookie_samesite
        return "none" if self.effective_cookie_secure else "lax"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
