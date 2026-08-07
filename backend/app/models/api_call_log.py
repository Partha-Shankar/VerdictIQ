"""
ApiCallLog model — persists every Groq and Indian Kanoon API call to the database.
Enables historical analytics, billing audit trails, and per-user usage reporting.
"""

from __future__ import annotations

import enum

from sqlalchemy import Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class ApiProvider(str, enum.Enum):
    GROQ = "groq"
    INDIAN_KANOON = "indian_kanoon"


class ApiCallLog(UUIDMixin, TimestampMixin, Base):
    """Persisted record of every external API call made by the pipeline."""

    __tablename__ = "api_call_logs"
    __table_args__ = (
        Index("ix_api_call_logs_provider", "provider"),
        Index("ix_api_call_logs_session_id", "session_id"),
        Index("ix_api_call_logs_created_at", "created_at"),
    )

    # Which API was called
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    call_type: Mapped[str] = mapped_column(String(100), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)

    # Timing
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Groq-specific fields (null for Kanoon)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Context (optional — set when called from within a research pipeline)
    session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(200), nullable=True)
    query_or_doc_id: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<ApiCallLog id={self.id} provider={self.provider} status={self.status}>"
