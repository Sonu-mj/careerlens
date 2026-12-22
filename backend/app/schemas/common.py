"""Shared Pydantic v2 response and error envelope schemas."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Field-level validation or domain error detail."""

    field: str
    issue: str


class ErrorBody(BaseModel):
    """Structured error object returned across all error responses."""

    code: str
    message: str
    request_id: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Top-level error response envelope."""

    error: ErrorBody


class HealthResponse(BaseModel):
    """Service liveness payload."""

    status: str = "ok"
    service: str
    version: str
    environment: str


class ApiVersionResponse(BaseModel):
    """Versioned API root discovery payload."""

    name: str
    version: str
    api_prefix: str
    phase: str
    status: str
    endpoints: dict[str, str]
