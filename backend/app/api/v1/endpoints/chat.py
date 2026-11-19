"""
JurisConsult AI — Global Legal Chatbot Endpoint.
Provides conversational AI legal intelligence across all domains of Indian Law,
statute cross-referencing, drafting strategies, and optional research session binding.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.session import ResearchSession
from app.models.user import User
from app.services.legal_intel_service import legal_intel_service
from app.services.statutes.statute_service import StatuteService
from app.core.http_cache import public_cache

router = APIRouter(prefix="/chat", tags=["JurisConsult AI"])


@router.post(
    "",
    summary="Interact with JurisConsult AI conversational engine",
)
async def chat_with_jurisconsult(
    payload: dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Execute conversational legal reasoning query with JurisConsult AI.
    Optionally binds to an active research session when sessionId is provided,
    and supports a focused similar precedent for deep comparative analysis.
    """
    message = payload.get("message", "").strip()
    if not message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message field cannot be empty",
        )

    history = payload.get("history", [])
    session_id = payload.get("sessionId")
    focus_precedent = payload.get("focusPrecedent") or payload.get("focus_precedent")

    session: ResearchSession | None = None
    if session_id:
        session = await ResearchSession.get_by_id_and_user(
            db,
            session_id=session_id,
            user_id=current_user.id,
        )

    return await legal_intel_service.execute_jurisconsult(
        message=message,
        history=history,
        session=session,
        focus_precedent=focus_precedent,
        db=db,
    )


@router.get(
    "/statute/search",
    summary="Search Indian statutes (VerdictIQ statute database)",
)
async def search_statutes(q: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Full-text search over provisions in the offline statute DB (headings ranked first)."""
    hits = await StatuteService(db).search(q, limit=20)
    return {"query": q, "results": [h.model_dump() for h in hits], "count": len(hits)}


@router.get(
    "/statute/mapping",
    summary="Code transition mapping (IPC to BNS, CrPC to BNSS, IEA to BSA)",
)
async def get_statute_mapping(from_code: str, section: str, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Return the verified/unverified correspondence rows for a section."""
    mapping = await StatuteService(db).map_section(from_code, section)
    if not mapping or not mapping.get("to"):
        raise HTTPException(status_code=404, detail="Mapping not found")
    return mapping


@router.get(
    "/statute/{act}/{provision_type}/{number}",
    summary="Fetch a statutory provision (Constitution Article, BNS Section, …) from the statute DB",
)
async def get_statute_provision(
    act: str,
    provision_type: str,
    number: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Example: /api/chat/statute/constitution-of-india/article/21 (kept for UI compatibility)."""
    prov = await StatuteService(db).get_provision(act, number)
    if prov is None:
        raise HTTPException(status_code=404, detail=f"Statutory provision {act} {provision_type} {number} not found")
    return prov.model_dump()


@router.get(
    "/starters",
    dependencies=[Depends(public_cache(max_age=86400))],
    summary="Get curated legal prompt starters for JurisConsult AI",
)
async def get_chat_prompt_starters() -> dict[str, Any]:
    """Return categorized Indian legal prompt starters for instant advocate interaction."""
    return {
        "categories": [
            {
                "id": "bail_criminal",
                "label": "Criminal & Bail Jurisprudence",
                "icon": "ShieldAlert",
                "prompts": [
                    "Draft grounds for Anticipatory Bail under Section 438 CrPC / 482 BNSS for economic offenses.",
                    "Analyze guidelines in Arnesh Kumar v. State of Bihar regarding arrest notice under Section 41A.",
                    "How does Satender Kumar Antil categorize offenses for regular bail eligibility?",
                ],
            },
            {
                "id": "statutory_reform",
                "label": "BNS, BNSS & BSA Transition",
                "icon": "BookOpenCheck",
                "prompts": [
                    "Compare Section 420 IPC (Cheating) with Section 318 of Bharatiya Nyaya Sanhita (BNS).",
                    "What are the retrospective applicability rules under Section 531 of BNSS?",
                    "How has electronic evidence certification changed from Section 65B IEA to Section 63 BSA?",
                ],
            },
            {
                "id": "constitutional_writs",
                "label": "Constitutional Law & Writs",
                "icon": "Scale",
                "prompts": [
                    "Explain the doctrine of Basic Structure as established in Kesavananda Bharati.",
                    "What are the prerequisites for issuing a Writ of Mandamus under Article 226 / 32?",
                    "Distinguish between judicial review of administrative action vs appellate review.",
                ],
            },
            {
                "id": "commercial_civil",
                "label": "Commercial & Civil Litigation",
                "icon": "Briefcase",
                "prompts": [
                    "What constitutes a 'Commercial Dispute' under Section 2(1)(c) of the Commercial Courts Act?",
                    "Calculate statutory limitation periods for filing an SLP before the Supreme Court under Article 136.",
                    "Draft preliminary objections regarding lack of territorial and pecuniary jurisdiction.",
                ],
            },
        ]
    }
