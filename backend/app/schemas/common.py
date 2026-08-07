"""
Bookmark, Dashboard, and Profile schemas.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.user import PracticeArea, SubscriptionPlan
from app.schemas.session import JudgmentSchema

# ── Bookmark ──────────────────────────────────────────────── #

class BookmarkSchema(BaseModel):
    """Matches TypeScript: Bookmark"""
    id: str
    sessionId: str
    judgment: JudgmentSchema
    note: str | None
    collection: str | None
    createdAt: str

    model_config = {"from_attributes": True}


class AddBookmarkRequest(BaseModel):
    sessionId: str
    judgmentId: str
    note: str | None = None
    collection: str | None = None


class UpdateBookmarkRequest(BaseModel):
    note: str


class PaginatedBookmarkResponse(BaseModel):
    """Matches TypeScript: PaginatedResponse<Bookmark>"""
    data: list[BookmarkSchema]
    total: int
    page: int
    limit: int
    hasMore: bool


# ── Dashboard ─────────────────────────────────────────────── #

class DashboardStats(BaseModel):
    totalSessions: int
    totalJudgmentsRetrieved: int
    totalBookmarks: int
    creditsUsed: int
    creditsTotal: int


class ActivityItem(BaseModel):
    id: str
    type: str   # 'research_created' | 'judgment_bookmarked' | 'session_shared'
    description: str
    createdAt: str
    sessionId: str | None = None


class DashboardResponse(BaseModel):
    """Matches TypeScript: DashboardData"""
    from app.schemas.session import ResearchSessionSchema
    recentSessions: list[ResearchSessionSchema]
    pinnedJudgments: list[JudgmentSchema]
    stats: DashboardStats
    recentActivity: list[ActivityItem]


# ── Profile ───────────────────────────────────────────────── #

class UpdateProfileRequest(BaseModel):
    firstName: str | None = Field(None, min_length=1, max_length=100)
    lastName: str | None = Field(None, min_length=1, max_length=100)
    organization: str | None = Field(None, max_length=200)
    practiceArea: PracticeArea | None = None


class CreditsResponse(BaseModel):
    """Matches TypeScript: CreditsInfo"""
    used: int
    total: int
    plan: SubscriptionPlan
    resetsAt: str


# ── Generic error ─────────────────────────────────────────── #

class ErrorResponse(BaseModel):
    message: str
    code: str | None = None
    statusCode: int | None = None
    details: dict[str, list[str]] | None = None
