"""
Dashboard Overview API Endpoints.
Matches the existing React frontend contract in backend/CONTRACT.md.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.deps import get_current_user
from app.services.demo_account import research_allowance
from app.db.session import get_db
from app.models.bookmark import Bookmark
from app.models.session import Judgment, ResearchSession
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    summary="Get advocate dashboard statistics and recent activity",
)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Fetch dashboard metrics, monthly credit limits, and recent activity timeline."""
    # Count total research sessions
    stmt_total = select(func.count(ResearchSession.id)).where(
        ResearchSession.user_id == current_user.id,
    )
    res_total = await db.execute(stmt_total)
    total_researches = res_total.scalar_one() or 0

    # Count saved precedents/bookmarks
    stmt_bookmarks = select(func.count(Bookmark.id)).where(Bookmark.user_id == current_user.id)
    res_bookmarks = await db.execute(stmt_bookmarks)
    saved_precedents = res_bookmarks.scalar_one() or 0

    # Count active research sessions (non-complete/non-error)
    stmt_active = select(func.count(ResearchSession.id)).where(
        ResearchSession.user_id == current_user.id,
        ResearchSession.status.notin_(["complete", "error"]),
    )
    res_active = await db.execute(stmt_active)
    active_searches = res_active.scalar_one() or 0

    # Every judgment retrieved across all of the user's matters (not only the five shown below)
    stmt_judgments = (
        select(func.count(Judgment.id))
        .join(ResearchSession, Judgment.session_id == ResearchSession.id)
        .where(ResearchSession.user_id == current_user.id)
    )
    total_judgments = (await db.execute(stmt_judgments)).scalar_one() or 0

    # Fetch 5 recent research sessions
    stmt_recent = (
        select(ResearchSession)
        .where(ResearchSession.user_id == current_user.id)
        .options(
            selectinload(ResearchSession.uploaded_document),
            selectinload(ResearchSession.judgments),
        )
        .order_by(ResearchSession.created_at.desc())
        .limit(5)
    )
    res_recent = await db.execute(stmt_recent)
    recent_sessions = res_recent.scalars().all()

    # The allowance research creation actually enforces (not reset monthly).
    monthly_limit = research_allowance(current_user)

    recent_sessions_data = [s.to_dict() for s in recent_sessions]

    return {
        "stats": {
            "totalSessions": total_researches,
            "totalJudgmentsRetrieved": total_judgments,
            "totalBookmarks": saved_precedents,
            "creditsUsed": current_user.credits_used,
            "creditsTotal": monthly_limit,
        },
        "recentSessions": recent_sessions_data,
        "pinnedJudgments": [],
        "recentActivity": [
            {
                "id": s.id,
                "type": "research_created",
                "description": f"Researched '{s.title}'",
                "createdAt": s.created_at.isoformat() if s.created_at else "",
                "sessionId": s.id,
            }
            for s in recent_sessions
        ],
        # Backward compatibility fields
        "totalResearches": total_researches,
        "savedPrecedents": saved_precedents,
        "activeSearches": active_searches,
        "monthlyUsage": current_user.credits_used,
        "monthlyLimit": monthly_limit,
    }
