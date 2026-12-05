"""
Research session schemas — matches the frontend ResearchSession type exactly.
All field names are camelCase to match the TypeScript contract.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.session import ResearchStatus

# ── Sub-schemas ───────────────────────────────────────────── #

class ImportantParagraphSchema(BaseModel):
    id: str
    paragraphNumber: int
    text: str
    relevanceNote: str


class JudgmentSchema(BaseModel):
    """Matches TypeScript: Judgment"""
    id: str                         # Our internal DB UUID (used as bookmark key)
    title: str
    court: str
    judges: list[str]
    citation: str
    decisionDate: str
    similarityScore: float
    aiSummary: str
    importantParagraphs: list[ImportantParagraphSchema]
    legalIssues: list[str]
    whyItMatches: str
    indianKanoonUrl: str
    source: str = "kanoon"          # "case_index" (VerdictIQ SC index) | "kanoon" (live Indian Kanoon)
    bookmarked: bool = False        # Computed per-user at query time

    model_config = {"from_attributes": True}


class AIAnalysisSchema(BaseModel):
    """Matches TypeScript: AIAnalysis"""
    caseType: str = ""
    legalIssues: list[str] = Field(default_factory=list)
    relevantActs: list[str] = Field(default_factory=list)
    relevantSections: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    searchIntent: str = ""
    optimizedQuery: str = ""
    importantFacts: list[str] = Field(default_factory=list)


class UploadedDocumentSchema(BaseModel):
    """Matches TypeScript: UploadedDocument"""
    id: str
    fileName: str
    fileSize: int
    mimeType: str
    uploadedAt: str
    storageUrl: str
    stored: bool = True
    extractedText: str | None = None

    model_config = {"from_attributes": True}


class ResearchSessionSchema(BaseModel):
    """
    Matches TypeScript: ResearchSession
    Returned by: GET /api/research/:id, GET /api/research (list)
    """
    id: str
    title: str
    status: ResearchStatus
    createdAt: str
    updatedAt: str
    caseFacts: str | None
    uploadedDocument: UploadedDocumentSchema | None = None
    aiAnalysis: AIAnalysisSchema | None = None
    judgments: list[JudgmentSchema] = Field(default_factory=list)
    judgmentCount: int = 0
    errorMessage: str | None = None

    model_config = {"from_attributes": True}


# Aliases for route schema names
ResearchSessionDetailSchema = ResearchSessionSchema
ResearchSessionItemSchema = ResearchSessionSchema


# ── Request bodies ────────────────────────────────────────── #

class CreateResearchRequest(BaseModel):
    """POST /api/research — text mode"""
    caseFacts: str = Field(min_length=50, max_length=10000)


ResearchCreateSchema = CreateResearchRequest


class CreateResearchResponse(BaseModel):
    """Matches TypeScript: CreateResearchResponse"""
    sessionId: str


ResearchResponseSchema = CreateResearchResponse


# ── Paginated ─────────────────────────────────────────────── #

class PaginatedResearchResponse(BaseModel):
    """Matches TypeScript: PaginatedResponse<ResearchSession>"""
    data: list[ResearchSessionSchema]
    total: int
    page: int
    limit: int
    hasMore: bool


class PaginatedSessionResponse(BaseModel):
    items: list[ResearchSessionSchema]
    total: int
    page: int
    limit: int
    totalPages: int


# ── SSE event payloads ────────────────────────────────────── #

class SSEProgressPayload(BaseModel):
    """event: progress"""
    status: ResearchStatus
    message: str
    progress: int


class SSECompletePayload(BaseModel):
    """event: complete"""
    sessionId: str
    judgmentCount: int


class SSEErrorPayload(BaseModel):
    """event: error"""
    message: str
