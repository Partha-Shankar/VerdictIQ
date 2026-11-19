"""
User model — authentication, profile, subscription.
"""

import enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, Enum, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.bookmark import Bookmark
    from app.models.session import ResearchSession


class PracticeArea(str, enum.Enum):
    LITIGATION = "litigation"
    CORPORATE = "corporate"
    CRIMINAL = "criminal"
    FAMILY = "family"
    IP = "ip"
    TAX = "tax"
    REAL_ESTATE = "real_estate"
    OTHER = "other"


class SubscriptionPlan(str, enum.Enum):
    FREE = "free"
    PRO = "pro"
    MAX = "max"
    ENTERPRISE = "enterprise"


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("ix_users_email", "email"),
    )

    # ── Identity ─────────────────────────────────────────── #
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # ── Profile ───────────────────────────────────────────── #
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    organization: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    practice_area: Mapped[PracticeArea] = mapped_column(
        Enum(PracticeArea, name="practice_area_enum"),
        default=PracticeArea.LITIGATION,
        nullable=False,
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # ── Subscription ──────────────────────────────────────── #
    plan: Mapped[SubscriptionPlan] = mapped_column(
        Enum(SubscriptionPlan, name="subscription_plan_enum"),
        default=SubscriptionPlan.FREE,
        nullable=False,
    )
    credits_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    credits_reset_at: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # ── Relationships ─────────────────────────────────────── #
    sessions: Mapped[list["ResearchSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )
    bookmarks: Mapped[list["Bookmark"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="select",
    )

    # ── Computed properties ───────────────────────────────── #
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def to_dict(self) -> dict[str, Any]:
        """Convert ORM instance to dict matching UserSchema contract."""
        return {
            "id": self.id,
            "email": self.email,
            "firstName": self.first_name,
            "lastName": self.last_name,
            "fullName": f"{self.first_name} {self.last_name}".strip(),
            "organization": self.organization,
            "practiceArea": self.practice_area,
            "avatarUrl": self.avatar_url,
            "plan": self.plan,
            "creditsUsed": self.credits_used,
            "creditsResetAt": self.credits_reset_at,
            "createdAt": self.created_at.isoformat() if self.created_at else "",
            "emailVerified": self.email_verified,
            "isDemo": _is_demo_email(self.email),
        }

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email}>"


def _is_demo_email(email: str | None) -> bool:
    from app.services.demo_account import is_demo_email

    return is_demo_email(email)
