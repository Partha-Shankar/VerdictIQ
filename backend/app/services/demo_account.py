"""
Shared public demo account.

The sign-in page offers "Use demo account", which fills in these public credentials so anyone can
try VerdictIQ without registering. Because every visitor shares it:
  - its password and profile cannot be changed (nobody can lock others out or deface it);
  - it gets a small *daily* allowance of research sessions (protects the free-tier LLM quota and
    keeps the demo usable every day instead of running out for good);
  - the sign-in page tells visitors not to enter real client information.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def is_demo_email(email: str | None) -> bool:
    return bool(
        settings.demo_account_enabled
        and email
        and email.strip().lower() == settings.demo_account_email.strip().lower()
    )


def is_demo_user(user: Any) -> bool:
    return is_demo_email(getattr(user, "email", None))


def _next_midnight_utc(now: datetime) -> datetime:
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def refresh_demo_quota(user: Any, now: datetime | None = None) -> None:
    """Start a new day's allowance once the stored reset time has passed."""
    now = now or datetime.now(UTC)
    reset_at = _parse(user.credits_reset_at)
    if reset_at is None or now >= reset_at:
        user.credits_used = 0
        user.credits_reset_at = _next_midnight_utc(now).isoformat()


def research_allowance(user: Any) -> int:
    """The research-session limit that POST /research enforces for this user."""
    if is_demo_user(user):
        refresh_demo_quota(user)
        return settings.demo_daily_research_limit
    return settings.plan_credits(user.plan)


async def ensure_demo_account() -> None:
    """Create the demo account if it is missing, and restore its public password if it drifted."""
    if not settings.demo_account_enabled:
        return
    from app.core.security import hash_password, verify_password
    from app.db.session import AsyncSessionLocal
    from app.models.user import PracticeArea
    from app.services.user_service import UserService

    async with AsyncSessionLocal() as db:
        service = UserService(db)
        user = await service.get_by_email(settings.demo_account_email)
        if user is None:
            await service.create(
                email=settings.demo_account_email,
                password=settings.demo_account_password,
                first_name="Demo",
                last_name="Advocate",
                organization="VerdictIQ demo (shared account)",
                practice_area=PracticeArea.CRIMINAL,
            )
            await db.commit()
            logger.info("Demo account created")
        elif not verify_password(settings.demo_account_password, user.password_hash):
            user.password_hash = hash_password(settings.demo_account_password)
            await db.commit()
            logger.info("Demo account password restored")
