"""
API Endpoints for AI-Powered Legal Draft Generator.
Provides template listing, AI draft generation, and court PDF compilation.
"""

from __future__ import annotations

import io
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.session import ResearchSession
from app.models.user import User
from app.schemas.draft import (
    DraftExportPdfRequest,
    DraftGenerateRequest,
    DraftModel,
    DraftTemplateInfo,
)
from app.services.draft_service import draft_service

logger = get_logger(__name__)
router = APIRouter(prefix="/drafts", tags=["Legal Drafts"])


@router.get(
    "/templates",
    response_model=list[DraftTemplateInfo],
    summary="List available Indian court draft templates",
)
async def list_draft_templates(
    current_user: User = Depends(get_current_user),
) -> list[DraftTemplateInfo]:
    """Retrieve all pre-configured Indian legal pleading templates."""
    return draft_service.get_templates()


@router.post(
    "/generate",
    response_model=DraftModel,
    summary="Generate customized court draft from case details",
)
async def generate_draft_endpoint(
    payload: DraftGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DraftModel:
    """Generate a full, structured Indian court draft tailored to case facts and precedents."""
    session: ResearchSession | None = None
    if payload.sessionId:
        session = await ResearchSession.get_by_id_and_user(
            db,
            session_id=payload.sessionId,
            user_id=current_user.id,
        )

    return await draft_service.generate_draft(payload=payload, session=session, db=db)


@router.post(
    "/pdf",
    summary="Download reviewed and edited draft as a court-formatted PDF",
)
async def export_draft_pdf_endpoint(
    payload: DraftExportPdfRequest,
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Compile structured draft into high-quality A4 court PDF document."""
    try:
        pdf_bytes = draft_service.export_pdf(payload.draft)
    except Exception as exc:
        logger.error("Failed to render draft PDF", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate court PDF: {exc!s}",
        )

    # Sanitize title for filename
    clean_title = re.sub(r"[^\w\s-]", "", payload.draft.matterTitle[:40]).strip().replace(" ", "_")
    filename = f"{payload.draft.draftType}_{clean_title or 'Court_Draft'}.pdf"

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )
