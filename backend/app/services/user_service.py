"""
UserService — database operations for User model.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.security import hash_password, verify_password
from app.models.user import PracticeArea, SubscriptionPlan, User

logger = get_logger(__name__)


class UserService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: str) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(
            select(User).where(User.email == email.lower())
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        organization: str,
        practice_area: PracticeArea,
    ) -> User:
        user = User(
            email=email.lower(),
            password_hash=hash_password(password),
            first_name=first_name,
            last_name=last_name,
            organization=organization,
            practice_area=practice_area,
            plan=SubscriptionPlan.FREE,
        )
        self.db.add(user)
        await self.db.flush()   # get ID without committing
        logger.info("User created", user_id=user.id, email=user.email)
        return user

    async def authenticate(self, email: str, password: str) -> User | None:
        """Return user if credentials are valid, else None."""
        user = await self.get_by_email(email)
        if not user:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    async def update_profile(
        self,
        user: User,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
        organization: str | None = None,
        practice_area: PracticeArea | None = None,
    ) -> User:
        if first_name is not None:
            user.first_name = first_name
        if last_name is not None:
            user.last_name = last_name
        if organization is not None:
            user.organization = organization
        if practice_area is not None:
            user.practice_area = practice_area
        await self.db.flush()
        return user

    async def increment_credits_used(self, user: User) -> None:
        user.credits_used += 1
        await self.db.flush()
