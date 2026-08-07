"""
Auth schemas — request bodies and response shapes for auth endpoints.
All field names match the frontend TypeScript types exactly.
"""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from app.models.user import PracticeArea, SubscriptionPlan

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
    password: str = Field(min_length=8, max_length=128)
    organization: str = Field(min_length=1, max_length=200)
    practiceArea: PracticeArea
