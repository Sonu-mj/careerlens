"""Health and versioned API root endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.db.session import check_database_connection, get_db
from app.schemas.common import ApiVersionResponse, HealthResponse

router = APIRouter(tags=["Health & Meta"])


def build_health_payload(settings: Settings) -> HealthResponse:
    """Construct consistent health check response."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/health", response_model=HealthResponse, summary="V1 service health check")
async def v1_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Confirm v1 API service liveness."""
    return build_health_payload(settings)


@router.get("/health/db", summary="Database connectivity check")
async def v1_health_db(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify PostgreSQL connectivity via lightweight query."""
    try:
        check_database_connection(db)
    except Exception as exc:
        raise AppException(
            code="DATABASE_UNAVAILABLE",
            message="Database connectivity check failed.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return {"status": "ok", "database": "connected"}


@router.get("/", response_model=ApiVersionResponse, summary="API v1 root and version metadata")
async def v1_root(settings: Settings = Depends(get_settings)) -> ApiVersionResponse:
    """Return versioned API discovery information."""
    return ApiVersionResponse(
        name=settings.app_name,
        version=settings.app_version,
        api_prefix=settings.api_v1_prefix,
        phase="phase-02-database-and-auth",
        status="operational",
        endpoints={
            "health": "/health",
            "v1_health": f"{settings.api_v1_prefix}/health",
            "v1_health_db": f"{settings.api_v1_prefix}/health/db",
            "auth": f"{settings.api_v1_prefix}/auth",
            "profile": f"{settings.api_v1_prefix}/profile",
            "resumes": f"{settings.api_v1_prefix}/resumes/analyses",
        },
    )
