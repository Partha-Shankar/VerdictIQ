"""
Bookmarks API Endpoints.
Matches the existing React frontend contract in backend/CONTRACT.md.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.bookmark import Bookmark
from app.models.session import Judgment
from app.models.user import User

router = APIRouter(prefix="/bookmarks", tags=["Bookmarks"])


class CreateBookmarkSchema(BaseModel):
    judgmentId: str = Field(min_length=1)
    note: str | None = None
    collection: str | None = None


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="List advocate saved bookmarks",
)
async def list_bookmarks(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List saved judgment bookmarks for the current advocate."""
    stmt = (
        select(Bookmark)
        .where(Bookmark.user_id == current_user.id)
        .options(selectinload(Bookmark.judgment))
        .order_by(Bookmark.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    result = await db.execute(stmt)
    bookmarks = result.scalars().all()

    total_stmt = select(Bookmark).where(Bookmark.user_id == current_user.id)
    total_res = await db.execute(total_stmt)
    total = len(total_res.scalars().all())

    items: list[dict[str, Any]] = []
    for b in bookmarks:
        j = b.judgment
        j_obj = (
            {
                "id": j.id,
                "title": j.title,
                "court": j.court,
                "citation": j.citation,
                "decisionDate": j.decision_date,
                "indianKanoonUrl": j.indian_kanoon_url,
                "similarityScore": j.similarity_score,
                "aiSummary": j.ai_summary,
                "whyItMatches": j.why_it_matches,
            }
            if j
            else {
                "id": b.judgment_id,
                "title": "Saved Judgment",
                "court": "Supreme Court of India",
                "citation": "",
                "decisionDate": "",
                "indianKanoonUrl": f"https://indiankanoon.org/doc/{b.judgment_id}/",
                "similarityScore": 80.0,
                "aiSummary": "",
                "whyItMatches": "",
            }
        )
        items.append({
            "id": b.id,
            "judgmentId": b.judgment_id,
            "sessionId": b.session_id,
            "title": j.title if j else "Saved Judgment",
            "court": j.court if j else "Supreme Court of India",
            "citation": j.citation if j else "",
            "note": b.note,
            "collection": b.collection,
            "createdAt": b.created_at.isoformat() if b.created_at else "",
            "judgment": j_obj,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
    }


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Save a judgment bookmark",
)
async def create_bookmark(
    payload: CreateBookmarkSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create a saved judgment bookmark for the advocate."""
    # Verify judgment exists
    stmt = select(Judgment).where(Judgment.id == payload.judgmentId)
    res = await db.execute(stmt)
    judgment = res.scalar_one_or_none()

    if judgment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Judgment '{payload.judgmentId}' not found",
        )

    # Check for existing bookmark (idempotent toggle)
    existing_stmt = select(Bookmark).where(
        Bookmark.user_id == current_user.id,
        Bookmark.judgment_id == payload.judgmentId,
    )
    existing_res = await db.execute(existing_stmt)
    if existing := existing_res.scalar_one_or_none():
        return {
            "id": existing.id,
            "judgmentId": existing.judgment_id,
            "note": existing.note,
            "createdAt": existing.created_at.isoformat() if existing.created_at else "",
            "message": "Already bookmarked",
        }

    bookmark = Bookmark(
        user_id=current_user.id,
        session_id=judgment.session_id,
        judgment_id=judgment.id,
        note=payload.note,
        collection=payload.collection,
    )
    db.add(bookmark)
    await db.commit()
    await db.refresh(bookmark)

    return {
        "id": bookmark.id,
        "judgmentId": bookmark.judgment_id,
        "note": bookmark.note,
        "createdAt": bookmark.created_at.isoformat() if bookmark.created_at else "",
    }


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a bookmark",
)
async def delete_bookmark(
    id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a saved bookmark by ID."""
    stmt = select(Bookmark).where(
        Bookmark.id == id,
        Bookmark.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    bookmark = res.scalar_one_or_none()

    if bookmark is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bookmark '{id}' not found",
        )

    await db.delete(bookmark)
    await db.commit()
