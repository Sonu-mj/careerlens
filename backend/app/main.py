"""FastAPI application entry point for CareerLens AI."""

import logging
import time
import uuid

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.health import build_health_payload
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, redact_text
from app.schemas.common import HealthResponse


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Application factory creating a configured FastAPI instance."""
    settings = custom_settings or get_settings()
    settings.validate_production_readiness()
    configure_logging(settings.log_level)
    request_logger = logging.getLogger("careerlens.http")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
    )

    # Explicit frontend origin allowlist (never '*' with credentials)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
        expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
        started = time.perf_counter()

        response: Response = await call_next(request)

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        safe_query = redact_text(request.url.query) if request.url.query else ""
        path_display = f"{request.url.path}?{safe_query}" if safe_query else request.url.path

        request_logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s",
            request_id,
            request.method,
            path_display,
            response.status_code,
            duration_ms,
        )

        rate_headers: dict[str, str] | None = getattr(request.state, "rate_limit_headers", None)
        if rate_headers:
            for hdr_name, hdr_val in rate_headers.items():
                response.headers[hdr_name] = hdr_val

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    register_exception_handlers(app)

    @app.get("/health", response_model=HealthResponse, tags=["Health & Meta"])
    async def root_health(cfg: Settings = Depends(lambda: settings)) -> HealthResponse:
        """Top-level health check endpoint."""
        return build_health_payload(cfg)

    @app.get("/", tags=["Health & Meta"])
    async def root_info() -> dict[str, str]:
        """Minimal service root descriptor."""
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "health": "/health",
            "api_v1": settings.api_v1_prefix,
        }

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    if custom_settings is not None:
        app.dependency_overrides[get_settings] = lambda: custom_settings

    return app


app = create_app()
