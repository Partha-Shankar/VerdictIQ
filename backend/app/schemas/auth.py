"""
Auth schemas — request bodies and response shapes for auth endpoints.
All field names match the frontend TypeScript types exactly.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field

from app.models.user import PracticeArea, SubscriptionPlan

# ── Password rules (shared by registration and password change) ── #
PASSWORD_MIN_LENGTH = 8
# bcrypt only accepts up to 72 bytes; longer input raises instead of hashing.
PASSWORD_MAX_BYTES = 72


def _check_password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes long")
    return value


NewPassword = Annotated[
    str,
    Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_BYTES),
    AfterValidator(_check_password_bytes),
]

# ── User response ─────────────────────────────────────────── #

class UserSchema(BaseModel):
    """
    Matches TypeScript: User
    Returned by: login, register, GET /auth/me, GET /profile
    """
    id: str
    email: str
    firstName: str          # camelCase to match frontend exactly
    lastName: str
    fullName: str
    practiceArea: PracticeArea
    organization: str
    plan: SubscriptionPlan
    avatarUrl: str | None
    createdAt: str          # ISO 8601 string
    emailVerified: bool
    isDemo: bool = False    # the shared public demo account (read-only profile/password)

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    """
    Matches TypeScript: AuthResponse
    Returned by: POST /auth/login, POST /auth/register
    """
    accessToken: str
    user: UserSchema


class RefreshResponse(BaseModel):
    """
    Matches TypeScript: { accessToken: string }
    Returned by: POST /auth/refresh
    """
    accessToken: str


# ── Request bodies ────────────────────────────────────────── #

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)
    rememberMe: bool = False


class RegisterRequest(BaseModel):
    firstName: str = Field(min_length=1, max_length=100)
    lastName: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: NewPassword
    organization: str = Field(min_length=1, max_length=200)
    practiceArea: PracticeArea


class ChangePasswordRequest(BaseModel):
    """Body of POST /auth/change-password. The new password follows the registration rules."""
    currentPassword: str = Field(min_length=1)
    newPassword: NewPassword
