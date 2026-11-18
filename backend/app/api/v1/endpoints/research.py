"""
Research Session API Endpoints.
Matches the existing React frontend contract in backend/CONTRACT.md.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.v1.deps import get_current_user
from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import get_token_subject
from app.db.session import get_db
from app.models.session import ResearchSession, UploadedDocument
from app.models.user import User
from app.schemas.session import (
    PaginatedResearchResponse,
    ResearchCreateSchema,
    ResearchResponseSchema,
    ResearchSessionDetailSchema,
    ResearchSessionItemSchema,
)
from app.services.storage import get_pdf_parser_service, get_storage_service
from app.services.storage.pdf_parser import PdfParserService
from app.services.storage.r2_storage import StorageService
from app.workers.celery_app import is_broker_reachable
from app.workers.tasks import process_research_pipeline_task

logger = get_logger(__name__)
router = APIRouter(prefix="/research", tags=["Research"])


@router.post(
    "",
    response_model=ResearchResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Create research session from text facts",
)
async def create_text_research(
    payload: ResearchCreateSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Create a research session using raw case facts text input."""
    limit = settings.plan_credits(current_user.plan)
    if current_user.credits_used >= limit:
        msg = f"Credit limit of {limit} reached. Upgrade plan to continue."
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=msg,
        )

    session = ResearchSession(
        user_id=current_user.id,
        title=f"Research on {payload.caseFacts[:40]}...",
        status="idle",
        case_facts=payload.caseFacts,
    )
    db.add(session)

    current_user.credits_used += 1

    await db.commit()
    await db.refresh(session)

    if is_broker_reachable():
        try:
            process_research_pipeline_task.apply_async(args=[session.id], retry=False)
        except Exception as exc:
            logger.warning("Could not enqueue Celery task", error=str(exc))

    from app.workers.tasks import run_async_pipeline
    asyncio.create_task(run_async_pipeline(session.id))

    return {"sessionId": session.id}


@router.post(
    "/upload",
    response_model=ResearchResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Create research session from uploaded PDF document",
)
async def create_pdf_research(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    pdf_parser: PdfParserService = Depends(get_pdf_parser_service),
    storage_service: StorageService = Depends(get_storage_service),
) -> dict[str, str]:
    """Create a research session by uploading a PDF petition file."""
    limit = settings.plan_credits(current_user.plan)
    if current_user.credits_used >= limit:
        msg = f"Credit limit of {limit} reached. Upgrade plan to continue."
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=msg,
        )

    filename = file.filename or "uploaded_petition.pdf"
    file_bytes = await file.read()

    pdf_result = pdf_parser.extract_text_from_bytes(file_bytes, filename=filename)

    session = ResearchSession(
        user_id=current_user.id,
        title=f"PDF Research: {filename[:40]}",
        status="idle",
        case_facts=pdf_result.extracted_text,
    )
    db.add(session)
    await db.flush()

    storage_key = f"uploads/{current_user.id}/{session.id}/{filename}"
    try:
        storage_service.upload_file(file_bytes, key=storage_key, content_type="application/pdf")
    except Exception:
        storage_key = f"local/{session.id}/{filename}"

    uploaded_doc = UploadedDocument(
        session_id=session.id,
        file_name=filename,
        file_size=pdf_result.file_size_bytes,
        mime_type="application/pdf",
        storage_key=storage_key,
        extracted_text=pdf_result.extracted_text,
    )
    db.add(uploaded_doc)

    current_user.credits_used += 1

    await db.commit()
    await db.refresh(session)

    if is_broker_reachable():
        try:
            process_research_pipeline_task.apply_async(args=[session.id], retry=False)
        except Exception as exc:
            logger.warning("Could not enqueue Celery task", error=str(exc))

    from app.workers.tasks import run_async_pipeline
    asyncio.create_task(run_async_pipeline(session.id))

    return {"sessionId": session.id}


@router.get(
    "/{sessionId}",
    response_model=ResearchSessionDetailSchema,
    status_code=status.HTTP_200_OK,
    summary="Get research session details and retrieved judgments",
)
async def get_research_session(
    sessionId: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResearchSessionDetailSchema:
    """Fetch session details, AI analysis, and judgments for an advocate."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    return ResearchSessionDetailSchema.model_validate(session.to_dict())


@router.get(
    "/{sessionId}/document/download",
    summary="Get presigned Cloudflare R2 URL for uploaded PDF document",
)
async def download_research_document(
    sessionId: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage_service: StorageService = Depends(get_storage_service),
) -> RedirectResponse:
    """Redirect to temporary presigned Cloudflare R2 GET URL for uploaded PDF."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None or not session.uploaded_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded document not found for this research session",
        )

    doc = session.uploaded_document
    url = storage_service.generate_presigned_url(doc.storage_key, expiration_seconds=3600)
    return RedirectResponse(url=url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)


@router.get(
    "",
    response_model=PaginatedResearchResponse,
    status_code=status.HTTP_200_OK,
    summary="List research sessions for current user",
)
async def list_research_sessions(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List paginated research sessions owned by the current advocate."""
    sessions, total = await ResearchSession.get_user_sessions(
        db,
        user_id=current_user.id,
        page=page,
        limit=limit,
    )

    items = [ResearchSessionItemSchema.model_validate(s.to_dict()) for s in sessions]

    return {
        "data": items,
        "total": total,
        "page": page,
        "limit": limit,
        "hasMore": (page * limit) < total,
    }


@router.delete(
    "/{sessionId}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a research session",
)
async def delete_research_session(
    sessionId: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a research session and associated judgments."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    await db.delete(session)
    await db.commit()


@router.delete(
    "/all/clear",
    status_code=status.HTTP_200_OK,
    summary="Clear all research sessions for current user",
)
async def clear_all_research_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Delete all research sessions for current advocate."""
    from sqlalchemy import select

    stmt = select(ResearchSession).where(ResearchSession.user_id == current_user.id)
    res = await db.execute(stmt)
    sessions = res.scalars().all()
    count = len(sessions)
    for s in sessions:
        await db.delete(s)
    await db.commit()
    return {"message": f"Successfully deleted {count} research sessions", "count": count}


@router.get(
    "/{sessionId}/stream",
    summary="Server-Sent Events (SSE) live AI progress stream",
)
async def stream_research_progress(
    sessionId: str,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> EventSourceResponse:
    """Stream real-time AI research progress via Server-Sent Events."""
    try:
        user_id = get_token_subject(token, expected_type="access")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired stream access token",
        ) from exc

    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=user_id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    async def event_generator() -> AsyncGenerator[dict[str, str], None]:
        from redis.asyncio import Redis

        redis = Redis.from_url(settings.redis_url, decode_responses=True)
        pubsub = redis.pubsub()
        channel = f"lawassist:events:{sessionId}"

        await pubsub.subscribe(channel)

        try:
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
                if message and message.get("type") == "message":
                    payload = json.loads(message["data"])
                    event_type = payload.get("event", "progress")
                    event_data = payload.get("data", {})

                    yield {
                        "event": event_type,
                        "data": json.dumps(event_data),
                    }

                    if event_type in ["complete", "error"]:
                        break

                await asyncio.sleep(0.5)

        except asyncio.CancelledError:
            logger.info("Client disconnected from SSE stream", session_id=sessionId)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
            await redis.aclose()

    return EventSourceResponse(event_generator())


@router.post(
    "/{sessionId}/court-memo",
    summary="Generate court-ready written submissions & case memo",
)
async def generate_court_memo_endpoint(
    sessionId: str,
    payload: dict[str, Any] | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Generate formal court-ready written submissions citing retrieved precedents."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    court_type = (payload or {}).get("courtType", "High Court")
    party_side = (payload or {}).get("partySide", "Petitioner")

    from app.services.legal_intel_service import legal_intel_service

    return await legal_intel_service.generate_court_memo(
        session=session,
        court_type=court_type,
        party_side=party_side,
    )


@router.get(
    "/{sessionId}/similarity-matrix",
    summary="Get multidimensional case law similarity heatmap matrix",
)
async def get_similarity_matrix_endpoint(
    sessionId: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return 5-dimensional explainable similarity matrix for session judgments."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    from app.services.legal_intel_service import legal_intel_service

    return legal_intel_service.compute_similarity_matrix(session=session)


@router.post(
    "/{sessionId}/chat",
    summary="Grounded conversational RAG chat with retrieved precedents",
)
async def chat_with_session_precedents_endpoint(
    sessionId: str,
    payload: dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Execute grounded multi-turn legal Q&A against retrieved precedents."""
    session = await ResearchSession.get_by_id_and_user(
        db,
        session_id=sessionId,
        user_id=current_user.id,
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research session '{sessionId}' not found",
        )

    message = payload.get("message", "").strip()
    if not message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message field is required",
        )

    history = payload.get("history", [])

    from app.services.legal_intel_service import legal_intel_service

    return await legal_intel_service.chat_with_precedents(
        session=session,
        message=message,
        history=history,
    )

