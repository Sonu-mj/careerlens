"""Integration tests for health endpoints, versioning, CORS, and error envelopes."""

from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import AppException
from app.main import create_app


def test_root_health_returns_200(client: TestClient, test_settings: Settings) -> None:
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "CareerLens AI API"
    assert data["version"] == test_settings.app_version
    assert "X-Request-ID" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_v1_health_and_root_endpoints(client: TestClient) -> None:
    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == status.HTTP_200_OK
    assert health_resp.json()["status"] == "ok"

    root_resp = client.get("/api/v1/")
    assert root_resp.status_code == status.HTTP_200_OK
    payload = root_resp.json()
    assert payload["api_prefix"] == "/api/v1"
    assert payload["phase"].startswith("phase-")
    assert payload["endpoints"]["v1_health"] == "/api/v1/health"


def test_cors_allows_configured_origin_and_blocks_unknown_origin(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == status.HTTP_200_OK
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.get(
        "/health",
        headers={"Origin": "https://untrusted-origin.example.com"},
    )
    assert blocked.status_code == status.HTTP_200_OK
    assert "access-control-allow-origin" not in blocked.headers


def test_404_returns_standard_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/nonexistent-route")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["request_id"].startswith("req_")
    assert isinstance(body["error"]["details"], list)


def test_centralized_app_and_unhandled_exception_envelopes() -> None:
    app = create_app(Settings(environment="test"))

    @app.get("/_test/domain-error")
    async def domain_error_route() -> None:
        raise AppException(
            code="SAMPLE_DOMAIN_ERROR",
            message="Controlled error for verification.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=[{"field": "sample", "issue": "invalid"}],
        )

    @app.get("/_test/unhandled-error")
    async def unhandled_error_route() -> None:
        raise RuntimeError("sensitive internal trace should not leak")

    with TestClient(app, raise_server_exceptions=False) as tc:
        domain_resp = tc.get("/_test/domain-error")
        assert domain_resp.status_code == 400
        assert domain_resp.json()["error"]["code"] == "SAMPLE_DOMAIN_ERROR"
        assert domain_resp.json()["error"]["details"] == [{"field": "sample", "issue": "invalid"}]

        internal_resp = tc.get("/_test/unhandled-error")
        assert internal_resp.status_code == 500
        err_json = internal_resp.json()["error"]
        assert err_json["code"] == "INTERNAL_SERVER_ERROR"
        assert "sensitive internal trace" not in err_json["message"]
