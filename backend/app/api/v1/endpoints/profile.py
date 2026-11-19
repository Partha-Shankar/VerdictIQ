"""
Profile & Settings API Endpoints.
Matches the existing React frontend contract in backend/CONTRACT.md.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import PracticeArea, User
from app.services.demo_account import is_demo_user, research_allowance
from app.schemas.auth import UserSchema

router = APIRouter(prefix="/profile", tags=["Profile"])


class UpdateProfileSchema(BaseModel):
    firstName: str | None = Field(default=None, min_length=1, max_length=100)
    lastName: str | None = Field(default=None, min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=200)
    practiceArea: PracticeArea | None = None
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
    if is_demo_user(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The shared demo account's profile can't be changed. Create your own free account to personalise it.",
        )
    if payload.firstName is not None:
        current_user.first_name = payload.firstName
    if payload.lastName is not None:
        current_user.last_name = payload.lastName
    if payload.organization is not None:
        current_user.organization = payload.organization
    if payload.practiceArea is not None:
        current_user.practice_area = payload.practiceArea
    if payload.avatarUrl is not None:
        current_user.avatar_url = payload.avatarUrl

    await db.commit()
    await db.refresh(current_user)

    return UserSchema.model_validate(current_user.to_dict())


@router.get(
    "/credits",
    status_code=status.HTTP_200_OK,
    summary="Get the research-session allowance and how much of it is used",
)
async def get_credits_usage(
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Report the same allowance that research creation enforces
    (POST /research and /research/upload check `settings.plan_credits`).
    One research session uses one credit. Nothing resets `credits_used`
    automatically, so `creditsResetAt` is null unless a reset date is stored.
    """
    limit = research_allowance(current_user)
    remaining = max(0, limit - current_user.credits_used)

    return {
        # Frontend contract (CreditsInfo in app/src/types/api.types.ts)
        "used": current_user.credits_used,
        "total": limit,
        "plan": current_user.plan,
        "resetsAt": current_user.credits_reset_at,
        # Descriptive / legacy keys
        "creditsUsed": current_user.credits_used,
        "creditsRemaining": remaining,
        "monthlyLimit": limit,
        "creditsResetAt": current_user.credits_reset_at,
    }
