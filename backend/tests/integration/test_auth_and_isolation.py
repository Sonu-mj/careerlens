"""Integration tests for Phase 02 authentication, session security, and user data isolation."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_refresh_token
from app.models.resume import ResumeAnalysis
from app.models.user import RefreshToken, User


def _register_user(
    client: TestClient,
    *,
    email: str,
    password: str = "ValidPass123",
    full_name: str = "Test Candidate",
):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )


def test_successful_registration_hashes_password_and_tokens(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    resp = _register_user(client, email="Student@University.EDU", full_name="Aarav Sharma")
    assert resp.status_code == status.HTTP_201_CREATED
    body = resp.json()

    assert body["user"]["email"] == "student@university.edu"
    assert body["user"]["full_name"] == "Aarav Sharma"
    assert "password_hash" not in body["user"]
    assert body["tokens"]["token_type"] == "bearer"
    assert body["tokens"]["access_token"]
    assert body["tokens"]["csrf_token"]

    # Refresh cookie must be HttpOnly and present; CSRF cookie present
    set_cookie_headers = resp.headers.get_list("set-cookie")
    refresh_cookie_header = next(
        h for h in set_cookie_headers if test_settings.refresh_cookie_name in h
    )
    assert "HttpOnly" in refresh_cookie_header

    # Verify DB stores Argon2id password hash and SHA-256 refresh token hash (never plaintext)
    db_user = db_session.scalar(select(User).where(User.email == "student@university.edu"))
    assert db_user is not None
    assert db_user.password_hash.startswith("$argon2id$")
    assert db_user.password_hash != "ValidPass123"

    raw_cookie_val = client.cookies.get(test_settings.refresh_cookie_name)
    assert raw_cookie_val is not None
    stored_token = db_session.scalar(
        select(RefreshToken).where(RefreshToken.user_id == db_user.id)
    )
    assert stored_token is not None
    assert stored_token.token_hash == hash_refresh_token(raw_cookie_val)
    assert stored_token.token_hash != raw_cookie_val


def test_duplicate_email_registration_rejected(client: TestClient) -> None:
    first = _register_user(client, email="dup@example.com")
    assert first.status_code == status.HTTP_201_CREATED

    second = _register_user(client, email="DUP@example.com")
    assert second.status_code == status.HTTP_409_CONFLICT
    assert second.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_login_success_and_incorrect_password_enumeration_protection(client: TestClient) -> None:
    _register_user(client, email="login.user@example.com", password="CorrectPass123")
    client.cookies.clear()

    bad_password = client.post(
        "/api/v1/auth/login",
        json={"email": "login.user@example.com", "password": "WrongPassword999"},
    )
    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "missing.user@example.com", "password": "WrongPassword999"},
    )
    assert bad_password.status_code == status.HTTP_401_UNAUTHORIZED
    assert unknown_email.status_code == status.HTTP_401_UNAUTHORIZED
    # Identical code and message to avoid user enumeration
    assert bad_password.json()["error"]["code"] == unknown_email.json()["error"]["code"]
    assert bad_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]

    good = client.post(
        "/api/v1/auth/login",
        json={"email": "login.user@example.com", "password": "CorrectPass123"},
    )
    assert good.status_code == status.HTTP_200_OK
    access_token = good.json()["tokens"]["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == status.HTTP_200_OK
    assert me.json()["email"] == "login.user@example.com"


def test_logout_revokes_refresh_token_and_blocks_subsequent_refresh(
    client: TestClient, test_settings: Settings
) -> None:
    reg = _register_user(client, email="logout.user@example.com")
    csrf = reg.json()["tokens"]["csrf_token"]

    # Missing CSRF token is rejected
    no_csrf = client.post("/api/v1/auth/logout")
    assert no_csrf.status_code == status.HTTP_403_FORBIDDEN

    # Valid logout revokes token and clears cookies
    logged_out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logged_out.status_code == status.HTTP_204_NO_CONTENT

    # Fetch fresh CSRF token and attempt refresh -> must fail with 401
    csrf_resp = client.get("/api/v1/auth/csrf")
    new_csrf = csrf_resp.json()["csrf_token"]
    refreshed = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": new_csrf})
    assert refreshed.status_code == status.HTTP_401_UNAUTHORIZED


def test_refresh_token_rotation_and_replay_revocation(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    reg = _register_user(client, email="rotate.user@example.com")
    csrf1 = reg.json()["tokens"]["csrf_token"]
    old_refresh = client.cookies.get(test_settings.refresh_cookie_name)
    assert old_refresh is not None

    # Valid rotation issues a new refresh token
    rot = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf1})
    assert rot.status_code == status.HTTP_200_OK
    csrf2 = rot.json()["tokens"]["csrf_token"]
    new_refresh = client.cookies.get(test_settings.refresh_cookie_name)
    assert new_refresh is not None
    assert new_refresh != old_refresh

    # Simulate stolen old refresh token replay -> must fail and revoke active tokens too
    client.cookies.set(test_settings.refresh_cookie_name, old_refresh)
    replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})
    assert replay.status_code == status.HTTP_401_UNAUTHORIZED
    assert replay.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # Even the previously valid rotated token should now be revoked
    client.cookies.set(test_settings.refresh_cookie_name, new_refresh)
    csrf_after = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    after_replay = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf_after})
    assert after_replay.status_code == status.HTTP_401_UNAUTHORIZED


def test_expired_access_and_refresh_tokens_rejected(
    client: TestClient, db_session: Session, test_settings: Settings
) -> None:
    import jwt

    reg = _register_user(client, email="expired.user@example.com")
    user_id = reg.json()["user"]["id"]
    csrf = reg.json()["tokens"]["csrf_token"]

    # Expired access token -> 401 TOKEN_EXPIRED
    expired_jwt = jwt.encode(
        {
            "sub": user_id,
            "type": "access",
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
        },
        test_settings.jwt_secret_key,
        algorithm="HS256",
    )
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"})
    assert me_resp.status_code == status.HTTP_401_UNAUTHORIZED
    assert me_resp.json()["error"]["code"] == "TOKEN_EXPIRED"

    # Expired refresh token in DB -> 401 SESSION_EXPIRED
    raw_refresh = client.cookies.get(test_settings.refresh_cookie_name)
    assert raw_refresh is not None
    token_row = db_session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh))
    )
    assert token_row is not None
    token_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    ref_resp = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert ref_resp.status_code == status.HTTP_401_UNAUTHORIZED
    assert ref_resp.json()["error"]["code"] == "SESSION_EXPIRED"


def test_unauthorized_requests_rejected(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/v1/profile").status_code == status.HTTP_401_UNAUTHORIZED
    assert (
        client.get(
            "/api/v1/resumes/analyses",
            headers={"Authorization": "Bearer not-a-real-jwt"},
        ).status_code
        == status.HTTP_401_UNAUTHORIZED
    )


def test_user_data_isolation_across_profiles_and_resume_analyses(
    client: TestClient, db_session: Session
) -> None:
    # Register User A
    reg_a = _register_user(client, email="user.a@example.com", full_name="User A")
    token_a = reg_a.json()["tokens"]["access_token"]
    user_a_id = uuid.UUID(reg_a.json()["user"]["id"])

    # Update User A's profile
    put_a = client.put(
        "/api/v1/profile",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "target_role": "Backend Engineer",
            "experience_level": "fresher",
            "preferred_rubric": "fresher_v1",
            "graduation_year": 2026,
            "current_status": "student",
        },
    )
    assert put_a.status_code == status.HTTP_200_OK
    assert put_a.json()["target_role"] == "Backend Engineer"

    # Seed a resume analysis owned by User A directly in DB
    analysis_a = ResumeAnalysis(
        user_id=user_a_id,
        source_filename="user_a_resume.pdf",
        file_type="pdf",
        file_size_bytes=12000,
        analysis_status="completed",
        rubric_used="fresher_v1",
        scoring_version="v1.0.0",
        total_score=80.0,
        ats_score=85.0,
    )
    db_session.add(analysis_a)
    db_session.commit()
    db_session.refresh(analysis_a)

    # Register User B in clean cookie jar
    client.cookies.clear()
    reg_b = _register_user(client, email="user.b@example.com", full_name="User B")
    token_b = reg_b.json()["tokens"]["access_token"]

    # User B profile is completely isolated from User A
    prof_b = client.get("/api/v1/profile", headers={"Authorization": f"Bearer {token_b}"})
    assert prof_b.status_code == status.HTTP_200_OK
    assert prof_b.json()["target_role"] is None

    # User B cannot list, view, or delete User A's resume analysis
    list_b = client.get("/api/v1/resumes/analyses", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == status.HTTP_200_OK
    assert list_b.json()["total"] == 0

    get_b = client.get(
        f"/api/v1/resumes/analyses/{analysis_a.id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert get_b.status_code == status.HTTP_404_NOT_FOUND

    del_b = client.delete(
        f"/api/v1/resumes/analyses/{analysis_a.id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert del_b.status_code == status.HTTP_404_NOT_FOUND

    # User A can still access their own record
    get_a = client.get(
        f"/api/v1/resumes/analyses/{analysis_a.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert get_a.status_code == status.HTTP_200_OK
    assert get_a.json()["source_filename"] == "user_a_resume.pdf"


def test_auth_rate_limiting_returns_429(client: TestClient, test_settings: Settings) -> None:
    limit = test_settings.auth_rate_limit_per_minute
    for _ in range(limit):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Password123"},
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert "Retry-After" in blocked.headers


def test_db_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1/health/db")
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json() == {"status": "ok", "database": "connected"}
