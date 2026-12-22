"""FastAPI request dependencies for database sessions and authenticated users."""

import uuid

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.services.auth_service import get_active_user_by_id

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve and validate the currently authenticated user from Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(credentials.credentials, settings)
    sub = payload.get("sub")
    try:
        user_id = uuid.UUID(str(sub))
    except ValueError as exc:
        raise AppException(
            code="INVALID_TOKEN",
            message="Invalid authentication subject.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = get_active_user_by_id(db, user_id)
    if user is None:
        raise AppException(
            code="UNAUTHORIZED",
            message="Authenticated user account is inactive or missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    request.state.user_id = str(user.id)
    return user
