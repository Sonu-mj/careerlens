"""Pydantic v2 schemas for authentication and candidate profile endpoints."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """User registration request payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        has_letter = any(ch.isalpha() for ch in value)
        has_digit = any(ch.isdigit() for ch in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must include at least one letter and one number.")
        return value


class LoginRequest(BaseModel):
    """User login request payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class DeleteAccountRequest(BaseModel):
    """Account deletion confirmation payload."""

    confirm_password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Public user representation (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime


class TokenSessionOut(BaseModel):
    """Short-lived access token + CSRF token returned to in-memory SPA client."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    csrf_token: str


class AuthResponse(BaseModel):
    """Response returned on register, login, and session refresh."""

    user: UserOut
    tokens: TokenSessionOut


class CsrfResponse(BaseModel):
    """CSRF token payload for cross-origin double-submit protection."""

    csrf_token: str


class ProfileOut(BaseModel):
    """Candidate profile response."""

    model_config = ConfigDict(from_attributes=True)

    target_role: str | None = None
    experience_level: Literal["fresher", "junior", "mid", "senior"] = "fresher"
    preferred_rubric: Literal["auto", "fresher_v1", "standard_v1"] = "auto"
    graduation_year: int | None = None
    current_status: str | None = None
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    """Candidate profile update payload."""

    target_role: str | None = Field(default=None, max_length=120)
    experience_level: Literal["fresher", "junior", "mid", "senior"] = "fresher"
    preferred_rubric: Literal["auto", "fresher_v1", "standard_v1"] = "auto"
    graduation_year: int | None = Field(default=None, ge=1970, le=2035)
    current_status: str | None = Field(default=None, max_length=64)

    @field_validator("target_role", "current_status", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None
