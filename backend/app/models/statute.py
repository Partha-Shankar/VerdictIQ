"""
Statute database models: acts, provisions, and IPC/BNS (etc.) section mappings.

Tables are created via Base.metadata (Lane A owns Alembic). Lane B only defines models.
"""

from __future__ import annotations

import enum
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDMixin

if TYPE_CHECKING:
    pass


class ProvisionKind(str, enum.Enum):
    ARTICLE = "article"
    SECTION = "section"
    ORDER_RULE = "order_rule"
    SCHEDULE = "schedule"


class Act(Base):
    """A statute / code identified by a canonical slug (see docs/parallel/README.md §2.1)."""

    __tablename__ = "statute_acts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    short_name: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    year: Mapped[int | None] = mapped_column(nullable=True)
    in_force_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    repealed_by: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("statute_acts.id"),
        nullable=True,
    )

    provisions: Mapped[list[Provision]] = relationship(
        back_populates="act",
        cascade="all, delete-orphan",
    )


class Provision(UUIDMixin, Base):
    """A numbered article, section, order-rule, or schedule entry of an Act."""

    __tablename__ = "statute_provisions"
    __table_args__ = (
        UniqueConstraint("act_id", "kind", "number", name="uq_statute_provision_act_kind_number"),
    )

    act_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("statute_acts.id"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default=ProvisionKind.SECTION.value)
    number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    heading: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    url: Mapped[str] = mapped_column(String(1024), nullable=False, default="")

    act: Mapped[Act] = relationship(back_populates="provisions")


class SectionMapping(UUIDMixin, Base):
    """Correspondence between a provision in one Act and a provision in another."""

    __tablename__ = "statute_section_mappings"
    __table_args__ = (
        UniqueConstraint(
            "from_act",
            "from_number",
            "to_act",
            "to_number",
            name="uq_statute_mapping_from_to",
        ),
    )

    from_act: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    from_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    to_act: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    to_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
