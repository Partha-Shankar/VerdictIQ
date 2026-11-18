"""
Citation Verifier API — check a draft/petition/AI answer for unfindable cases,
unsupported quotations and non-existent statutory provisions.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services.storage import get_pdf_parser_service
from app.services.storage.pdf_parser import PdfParserService
from app.services.verification.citation_verifier import verify_text

router = APIRouter(prefix="/verify", tags=["Citation Verifier"])


class VerifyTextRequest(BaseModel):
    text: str = Field(min_length=20, max_length=60000)


@router.post("/citations", summary="Verify case citations, quotations and statutory references in text")
async def verify_citations(
    payload: VerifyTextRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await verify_text(payload.text, db)


@router.post("/upload", summary="Verify citations in an uploaded PDF (petition, draft, written submissions)")
async def verify_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    pdf_parser: PdfParserService = Depends(get_pdf_parser_service),
) -> dict[str, Any]:
    if (file.content_type or "") != "application/pdf" and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Upload a PDF file")
    data = await file.read()
    result = pdf_parser.extract_text_from_bytes(data, filename=file.filename or "document.pdf")
    text = (result.extracted_text or "")[:60000]
    if len(text) < 20:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No readable text found in the PDF (scanned image?)")
    out = await verify_text(text, db)
    out["fileName"] = file.filename
    return out
