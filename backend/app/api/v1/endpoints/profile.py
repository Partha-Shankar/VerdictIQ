"""
Profile & Settings API Endpoints.
Matches the existing React frontend contract in backend/CONTRACT.md.
"""

from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import UserSchema

router = APIRouter(prefix="/profile", tags=["Profile"])


class UpdateProfileSchema(BaseModel):
    firstName: str | None = Field(default=None, min_length=1, max_length=100)
    lastName: str | None = Field(default=None, min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=200)
    practiceArea: str | None = Field(default=None, max_length=100)
    avatarUrl: str | None = Field(default=None, max_length=500)


@router.get(
    "",
    response_model=UserSchema,
    status_code=status.HTTP_200_OK,
    summary="Get advocate profile",
)
async def get_profile(
    current_user: User = Depends(get_current_user),
) -> UserSchema:
    """Fetch current advocate profile details."""
    return UserSchema.model_validate(current_user.to_dict())


@router.put(
    "",
    response_model=UserSchema,
    status_code=status.HTTP_200_OK,
    summary="Update advocate profile",
)
async def update_profile(
    payload: UpdateProfileSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserSchema:
    """Update profile information for current advocate."""
    if payload.firstName is not None:
        current_user.first_name = payload.firstName
    if payload.lastName is not None:
        current_user.last_name = payload.lastName
    if payload.organization is not None:
        current_user.organization = payload.organization
    if payload.practiceArea is not None:
        current_user.practice_area = cast(Any, payload.practiceArea)
    if payload.avatarUrl is not None:
        current_user.avatar_url = payload.avatarUrl

    await db.commit()
    await db.refresh(current_user)

    return UserSchema.model_validate(current_user.to_dict())


@router.get(
    "/credits",
    status_code=status.HTTP_200_OK,
    summary="Get advocate credit usage breakdown",
)
async def get_credits_usage(
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Fetch credit usage and monthly reset metrics."""
    monthly_limit = 10 if current_user.plan == "free" else 1000
    remaining = max(0, monthly_limit - current_user.credits_used)

    return {
        "plan": current_user.plan,
        "creditsUsed": current_user.credits_used,
        "monthlyLimit": monthly_limit,
        "creditsRemaining": remaining,
        "creditsResetAt": current_user.credits_reset_at or "2026-09-01T00:00:00Z",
    }
