"""
Bookmark model.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.session import Judgment
    from app.models.user import User


class Bookmark(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "bookmarks"
    __table_args__ = (
        # A user can only bookmark the same judgment once per session
        UniqueConstraint(
            "user_id", "judgment_id",
            name="uq_bookmarks_user_judgment",
        ),
        Index("ix_bookmarks_user_id", "user_id"),
        Index("ix_bookmarks_judgment_id", "judgment_id"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    judgment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("judgments.id", ondelete="CASCADE"),
        nullable=False,
    )

    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    collection: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # ── Relationships ─────────────────────────────────────── #
    user: Mapped[User] = relationship(back_populates="bookmarks")
    judgment: Mapped[Judgment] = relationship(back_populates="bookmarks")

    def __repr__(self) -> str:
        return f"<Bookmark id={self.id} user={self.user_id}>"
