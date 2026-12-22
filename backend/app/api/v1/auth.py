"""Authentication routes: register, login, CSRF, refresh rotation, logout, and /me."""

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.rate_limit import rate_limit_auth
from app.core.security import generate_csrf_token, verify_csrf_tokens
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    CsrfResponse,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    TokenSessionOut,
    UserOut,
)
from app.services.auth_service import (
    authenticate_user,
    delete_user_account,
    logout_session,
    register_user,
    rotate_refresh_session,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _cookie_path(settings: Settings) -> str:
    return f"{settings.api_v1_prefix}/auth"


def _set_auth_cookies(
    response: Response,
    settings: Settings,
    raw_refresh_token: str,
    csrf_token: str,
) -> None:
    max_age = settings.refresh_token_expire_days * 86400
    cookie_path = _cookie_path(settings)
    secure = settings.effective_cookie_secure
    samesite = settings.effective_cookie_samesite

    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=max_age,
        path=cookie_path,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=max_age,
        path=cookie_path,
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    cookie_path = _cookie_path(settings)
    secure = settings.effective_cookie_secure
    samesite = settings.effective_cookie_samesite

    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=cookie_path,
        secure=secure,
        samesite=samesite,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path=cookie_path,
        secure=secure,
        samesite=samesite,
    )


def _enforce_csrf_and_origin(
    request: Request,
    settings: Settings,
    x_csrf_token: str | None,
) -> None:
    origin = request.headers.get("Origin")
    if origin and origin not in settings.cors_origins:
        raise AppException(
            code="CSRF_ORIGIN_REJECTED",
            message="Request origin is not permitted for cookie-based authentication.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    cookie_csrf = request.cookies.get(settings.csrf_cookie_name)
    if not verify_csrf_tokens(cookie_csrf, x_csrf_token):
        raise AppException(
            code="CSRF_VALIDATION_FAILED",
            message="Missing or invalid CSRF protection token.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@router.get("/csrf", response_model=CsrfResponse, summary="Issue or fetch CSRF double-submit token")
async def get_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfResponse:
    """Ensure a CSRF cookie is set and return its value for cross-origin SPA requests."""
    token = request.cookies.get(settings.csrf_cookie_name) or generate_csrf_token()
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path=_cookie_path(settings),
    )
    return CsrfResponse(csrf_token=token)


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
    summary="Register a new user account",
)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Create a user with Argon2id password hash, set HttpOnly refresh cookie, return access JWT."""
    user, access_token, expires_in, raw_refresh, csrf_token = register_user(db, payload, settings)
    _set_auth_cookies(response, settings, raw_refresh, csrf_token)
    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenSessionOut(
            access_token=access_token,
            expires_in=expires_in,
            csrf_token=csrf_token,
        ),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
    summary="Authenticate user and start session",
)
async def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Authenticate credentials and issue short-lived access JWT + HttpOnly refresh cookie."""
    user, access_token, expires_in, raw_refresh, csrf_token = authenticate_user(
        db, payload, settings
    )
    _set_auth_cookies(response, settings, raw_refresh, csrf_token)
    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenSessionOut(
            access_token=access_token,
            expires_in=expires_in,
            csrf_token=csrf_token,
        ),
    )


@router.post(
    "/refresh",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
    summary="Rotate HttpOnly refresh token and issue fresh access token",
)
async def refresh_session(
    request: Request,
    response: Response,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Rotate refresh cookie using CSRF double-submit protection and issue new access JWT."""
    _enforce_csrf_and_origin(request, settings, x_csrf_token)
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)

    try:
        user, access_token, expires_in, new_raw_refresh, csrf_token = rotate_refresh_session(
            db, raw_refresh, settings
        )
    except AppException:
        _clear_auth_cookies(response, settings)
        raise

    _set_auth_cookies(response, settings, new_raw_refresh, csrf_token)
    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenSessionOut(
            access_token=access_token,
            expires_in=expires_in,
            csrf_token=csrf_token,
        ),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke refresh session and clear authentication cookies",
)
async def logout(
    request: Request,
    response: Response,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Revoke server-side refresh token and clear HttpOnly cookies."""
    _enforce_csrf_and_origin(request, settings, x_csrf_token)
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    logout_session(db, raw_refresh)
    _clear_auth_cookies(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut, summary="Fetch current authenticated user")
async def read_current_user(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user profile summary."""
    return UserOut.model_validate(current_user)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Permanently delete user account and all cascaded data",
)
async def delete_current_user(
    payload: DeleteAccountRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Verify password, cascade-delete all user data, and clear cookies."""
    delete_user_account(db, current_user, payload.confirm_password)
    _clear_auth_cookies(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
