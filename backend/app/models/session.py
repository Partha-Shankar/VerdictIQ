"""
Research Session model — the core entity of LawAssist.ai.
"""

from __future__ import annotations

import enum
import json
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, joinedload, mapped_column, relationship, selectinload

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.bookmark import Bookmark
    from app.models.user import User


class ResearchStatus(str, enum.Enum):
    # Matches frontend exactly — do NOT rename
    IDLE = "idle"
    UNDERSTANDING = "understanding"
    EXTRACTING = "extracting"
    QUERYING = "querying"
    SEARCHING = "searching"
    RETRIEVING = "retrieving"
    RANKING = "ranking"
    SUMMARIZING = "summarizing"
    COMPLETE = "complete"
    ERROR = "error"


class ResearchSession(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "research_sessions"
    __table_args__ = (
        Index("ix_research_sessions_user_id", "user_id"),
        Index("ix_research_sessions_status", "status"),
        Index("ix_research_sessions_created_at", "created_at"),
    )

    # ── Ownership ─────────────────────────────────────────── #
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Session metadata ──────────────────────────────────── #
    title: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    status: Mapped[ResearchStatus] = mapped_column(
        Enum(ResearchStatus, name="research_status_enum"),
        default=ResearchStatus.IDLE,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Input ─────────────────────────────────────────────── #
    case_facts: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── AI Analysis (JSON stored as Text) ────────────────── #
    # Stored as serialized JSON; deserialized by the schema layer
    ai_analysis_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Stats ─────────────────────────────────────────────── #
    judgment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ── Relationships ─────────────────────────────────────── #
    user: Mapped[User] = relationship(back_populates="sessions")
    uploaded_document: Mapped[UploadedDocument | None] = relationship(  # noqa: F821
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    judgments: Mapped[list[Judgment]] = relationship(  # noqa: F821
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Judgment.similarity_score.desc()",
    )

    @classmethod
    async def get_by_id(cls, session: AsyncSession, session_id: str) -> ResearchSession | None:
        """Fetch research session by primary key ID."""
        stmt = (
            select(cls)
            .where(cls.id == session_id)
            .options(
                joinedload(cls.uploaded_document),
                selectinload(cls.judgments),
            )
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @classmethod
    async def get_by_id_and_user(
        cls,
        session: AsyncSession,
        session_id: str,
        user_id: str,
    ) -> ResearchSession | None:
        """Fetch research session by ID and owner user_id."""
        stmt = (
            select(cls)
            .where(cls.id == session_id, cls.user_id == user_id)
            .options(
                joinedload(cls.uploaded_document),
                selectinload(cls.judgments),
            )
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @classmethod
    async def get_user_sessions(
        cls,
        session: AsyncSession,
        user_id: str,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[ResearchSession], int]:
        """Fetch paginated research sessions owned by user."""
        stmt = (
            select(cls)
            .where(cls.user_id == user_id)
            .options(
                selectinload(cls.uploaded_document),
                selectinload(cls.judgments),
            )
            .order_by(cls.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        res = await session.execute(stmt)
        sessions = list(res.scalars().all())

        count_stmt = select(func.count(cls.id)).where(cls.user_id == user_id)
        count_res = await session.execute(count_stmt)
        total = count_res.scalar_one() or 0

        return sessions, total

    def to_dict(self) -> dict[str, Any]:
        """Convert ORM instance to dictionary matching ResearchSessionSchema."""
        ai_analysis: dict[str, Any] | None = None
        if self.ai_analysis_json:
            try:
                raw_ai = json.loads(self.ai_analysis_json)
                if isinstance(raw_ai, dict):
                    case_type = raw_ai.get("caseType") or raw_ai.get("legalField") or "General"
                    issues = raw_ai.get("legalIssues") or raw_ai.get("extractedIssues") or []
                    facts = (
                        raw_ai.get("importantFacts")
                        or raw_ai.get("keyFactualElements")
                        or []
                    )
                    ai_analysis = {
                        "caseType": case_type,
                        "legalIssues": issues,
                        "relevantActs": raw_ai.get("relevantActs") or [],
                        "relevantSections": raw_ai.get("relevantSections") or [],
                        "keywords": raw_ai.get("keywords") or [],
                        "searchIntent": raw_ai.get("searchIntent") or "",
                        "optimizedQuery": raw_ai.get("optimizedQuery") or "",
                        "importantFacts": facts,
                    }
            except Exception:
                ai_analysis = None

        judgments_list: list[dict[str, Any]] = []
        if self.judgments:
            for j in self.judgments:
                paras_json = j.important_paragraphs_json
                raw_paras = json.loads(paras_json) if paras_json else []
                # Normalize: stored as {paragraph_number, text}
                paras = []
                for i, p in enumerate(raw_paras):
                    p_num = p.get("paragraph_number", p.get("paragraphNumber", i + 1))
                    rel_note = p.get("relevanceNote", p.get("relevance_note", "Ratio paragraph."))
                    paras.append({
                        "id": f"{j.id}-p{p_num}",
                        "paragraphNumber": p_num,
                        "text": p.get("text", ""),
                        "relevanceNote": rel_note,
                    })
                issues = json.loads(j.legal_issues_json) if j.legal_issues_json else []
                judgments_list.append({
                    "id": j.id,
                    "title": j.title,
                    "court": j.court,
                    "judges": json.loads(j.judges_json) if j.judges_json else [],
                    "citation": j.citation or "",
                    "decisionDate": j.decision_date or "",
                    "similarityScore": j.similarity_score,
                    "aiSummary": j.ai_summary,
                    "importantParagraphs": paras,
                    "legalIssues": issues,
                    "whyItMatches": j.why_it_matches,
                    "indianKanoonUrl": j.indian_kanoon_url,
                    "source": getattr(j, "source", None) or "kanoon",
                    "bookmarked": False,
                })

        doc_dict: dict[str, Any] | None = None
        if self.uploaded_document:
            doc = self.uploaded_document
            doc_dict = {
                "id": doc.id,
                "fileName": doc.file_name,
                "fileSize": doc.file_size,
                "mimeType": doc.mime_type,
                "uploadedAt": doc.created_at.isoformat() if doc.created_at else "",
                "storageUrl": f"/api/research/{self.id}/document",
                # "local/…" keys mean the file store was not configured: only the extracted text was kept.
                "stored": not (doc.storage_key or "local/").startswith("local/"),
                "extractedText": doc.extracted_text,
            }

        return {
            "id": self.id,
            "title": self.title,
            "status": self.status,
            "createdAt": self.created_at.isoformat() if self.created_at else "",
            "updatedAt": self.updated_at.isoformat() if self.updated_at else "",
            "caseFacts": self.case_facts,
            "uploadedDocument": doc_dict,
            "aiAnalysis": ai_analysis,
            "judgments": judgments_list,
            "judgmentCount": self.judgment_count,
            "errorMessage": self.error_message,
        }

    def __repr__(self) -> str:
        return f"<ResearchSession id={self.id} status={self.status}>"


class UploadedDocument(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "uploaded_documents"

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    file_name: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)  # R2 object key
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Relationships ─────────────────────────────────────── #
    session: Mapped[ResearchSession] = relationship(back_populates="uploaded_document")

    def __repr__(self) -> str:
        return f"<UploadedDocument id={self.id} file={self.file_name}>"


class Judgment(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "judgments"
    __table_args__ = (
        Index("ix_judgments_session_id", "session_id"),
        Index("ix_judgments_kanoon_id", "kanoon_id"),
        Index("ix_judgments_similarity_score", "similarity_score"),
    )

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Indian Kanoon data ────────────────────────────────── #
    kanoon_id: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(1000), nullable=False)
    court: Mapped[str] = mapped_column(String(300), nullable=False)
    judges_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    citation: Mapped[str] = mapped_column(String(500), nullable=False)
    decision_date: Mapped[str] = mapped_column(String(30), nullable=False)
    indian_kanoon_url: Mapped[str] = mapped_column(String(500), nullable=False)

    # ── AI-generated fields ───────────────────────────────── #
    similarity_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    ai_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    important_paragraphs_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    legal_issues_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    why_it_matches: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # v3: where the precedent came from ("case_index" = VerdictIQ SC index, "kanoon" = live Indian Kanoon)
    source: Mapped[str] = mapped_column(String(20), default="kanoon", server_default="kanoon", nullable=False)
    # v3: measured 5-D similarity {scores: {...}, composite, evidence, method} computed by the pipeline
    similarity_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Relationships ─────────────────────────────────────── #
    session: Mapped[ResearchSession] = relationship(back_populates="judgments")
    bookmarks: Mapped[list[Bookmark]] = relationship(
        back_populates="judgment",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Judgment id={self.id} kanoon_id={self.kanoon_id}>"
