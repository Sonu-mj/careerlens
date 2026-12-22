"""Authentication, session rotation, and revocation business logic."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import CandidateProfile, RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _issue_session_tokens(
    db: Session,
    user: User,
    settings: Settings,
) -> tuple[str, int, str, str]:
    """Create access JWT, persisted hashed refresh token, and CSRF token."""
    access_token, expires_in = create_access_token(user.id, settings)
    raw_refresh = generate_refresh_token()
    csrf_token = generate_csrf_token()

    now = datetime.now(timezone.utc)
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(refresh_row)
    return access_token, expires_in, raw_refresh, csrf_token


def register_user(
    db: Session,
    payload: RegisterRequest,
    settings: Settings,
) -> tuple[User, str, int, str, str]:
    """Register a new user account with Argon2id hash and initial candidate profile."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppException(
            code="EMAIL_ALREADY_REGISTERED",
            message="An account with this email address already exists.",
            status_code=status.HTTP_409_CONFLICT,
            details=[{"field": "email", "issue": "Email is already registered."}],
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = CandidateProfile(
        user_id=user.id,
        experience_level="fresher",
        preferred_rubric="auto",
    )
    db.add(profile)

    access_token, expires_in, raw_refresh, csrf_token = _issue_session_tokens(db, user, settings)
    db.commit()
    db.refresh(user)
    return user, access_token, expires_in, raw_refresh, csrf_token


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    settings: Settings,
) -> tuple[User, str, int, str, str]:
    """Verify credentials without leaking account existence and start a new session."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None:
        # Constant-effort dummy verification to reduce user-enumeration timing signals.
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        raise AppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise AppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    access_token, expires_in, raw_refresh, csrf_token = _issue_session_tokens(db, user, settings)
    db.commit()
    db.refresh(user)
    return user, access_token, expires_in, raw_refresh, csrf_token


def rotate_refresh_session(
    db: Session,
    raw_refresh_token: str | None,
    settings: Settings,
) -> tuple[User, str, int, str, str]:
    """Validate and rotate refresh token; revoke all user sessions on token replay."""
    if not raw_refresh_token:
        raise AppException(
            code="SESSION_EXPIRED",
            message="No active refresh session found. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token_hash = hash_refresh_token(raw_refresh_token)
    token_row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if token_row is None:
        raise AppException(
            code="SESSION_EXPIRED",
            message="Session is invalid or has expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    now = datetime.now(timezone.utc)

    # Reuse detection: revoked token presented again -> revoke all active tokens for this user.
    if token_row.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == token_row.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise AppException(
            code="TOKEN_REUSE_DETECTED",
            message="Session security check failed. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if _ensure_utc(token_row.expires_at) <= now:
        token_row.revoked_at = now
        db.commit()
        raise AppException(
            code="SESSION_EXPIRED",
            message="Refresh session has expired. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = db.scalar(select(User).where(User.id == token_row.user_id))
    if user is None or not user.is_active:
        raise AppException(
            code="SESSION_EXPIRED",
            message="User account is unavailable.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token_row.revoked_at = now
    access_token, expires_in, new_raw_refresh, csrf_token = _issue_session_tokens(
        db, user, settings
    )
    db.commit()
    db.refresh(user)
    return user, access_token, expires_in, new_raw_refresh, csrf_token


def logout_session(db: Session, raw_refresh_token: str | None) -> None:
    """Revoke the presented refresh token if it exists and is active."""
    if not raw_refresh_token:
        return
    token_hash = hash_refresh_token(raw_refresh_token)
    token_row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(timezone.utc)
        db.commit()


def get_active_user_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    """Fetch an active user by UUID."""
    return db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))


def delete_user_account(db: Session, user: User, confirm_password: str) -> None:
    """Verify current password and permanently cascade-delete the user account and all data."""
    if not verify_password(confirm_password, user.password_hash):
        raise AppException(
            code="INVALID_CREDENTIALS",
            message="Password confirmation failed. Account was not deleted.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    db.delete(user)
    db.commit()
