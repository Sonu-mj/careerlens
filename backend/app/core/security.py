"""Security primitives: Argon2id password hashing, JWT tokens, and CSRF validation."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any
import uuid

from fastapi import status
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings
from app.core.exceptions import AppException

# Explicit Argon2id parameters aligned with SECURITY_SPEC.md
_password_hasher = PasswordHash(
    (
        Argon2Hasher(
            time_cost=3,
            memory_cost=65536,
            parallelism=1,
        ),
    )
)

# Used to equalize timing when login fails due to an unknown email address.
DUMMY_PASSWORD_HASH = _password_hasher.hash("CareerLensDummyPassword!2026")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except Exception:
        return False


def _require_jwt_secret(settings: Settings) -> str:
    secret = settings.jwt_secret_key.strip()
    if len(secret) < 32:
        raise AppException(
            code="AUTH_MISCONFIGURED",
            message="JWT signing secret is not properly configured on the server.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return secret


def create_access_token(user_id: uuid.UUID, settings: Settings) -> tuple[str, int]:
    """Create a short-lived signed JWT access token and return (token, expires_in_seconds)."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    exp = now + expires_delta

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Validate and decode a JWT access token."""
    secret = _require_jwt_secret(settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "type", "exp", "iat"]},
        )
    except ExpiredSignatureError as exc:
        raise AppException(
            code="TOKEN_EXPIRED",
            message="Access token has expired. Please refresh your session.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except InvalidTokenError as exc:
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication credentials.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if payload.get("type") != "access":
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication token type.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return payload


def generate_refresh_token() -> str:
    """Generate a 256-bit cryptographically random opaque refresh token."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(raw_token: str) -> str:
    """Hash an opaque refresh token with SHA-256 for server-side persistence."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a random double-submit CSRF token."""
    return secrets.token_urlsafe(24)


def verify_csrf_tokens(cookie_token: str | None, header_token: str | None) -> bool:
    """Constant-time verification of double-submit CSRF cookie and header tokens."""
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token, header_token)
