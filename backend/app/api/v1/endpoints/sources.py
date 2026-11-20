"""
Official and open legal sources.

  GET /sources/acts?q=               find any Central Act → its official India Code page
  GET /sources/acts/official/{actId} official page for a core statute (constitution, ipc, bns, crpc, …)
  GET /sources/nyaykosh/laws         NyayKosh (NeGD Law as Code) laws
  GET /sources/nyaykosh/laws/{slug}  one law: plain-language section summaries, obligations, penalties, official PDF/XML
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.v1.deps import get_current_user
from app.models.user import User
from app.services.sources import india_code, nyaykosh

router = APIRouter(prefix="/sources", tags=["Official sources"])


@router.get("/acts", summary="Find a Central Act and its official India Code page")
async def acts(q: str = Query(..., min_length=2, max_length=120), current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {"query": q, "acts": india_code.search_acts(q), "source": "India Code (indiacode.nic.in)", **india_code.stats()}


@router.get("/acts/official/{act_id}", summary="Official page for one of VerdictIQ's core statutes")
async def official(act_id: str, current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    link = india_code.official_link(act_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No official link is recorded for that act.")
    return link


@router.get("/nyaykosh/laws", summary="NyayKosh (NeGD Law as Code) laws")
async def nyaykosh_laws(current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    try:
        return {"laws": await nyaykosh.list_laws(), "source": "NyayKosh — NeGD, Government of India", "portal": nyaykosh.PORTAL}
    except nyaykosh.NyayKoshUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="NyayKosh could not be reached just now.") from exc


@router.get("/nyaykosh/laws/{slug}", summary="One NyayKosh law: summaries, obligations, penalties, official files")
async def nyaykosh_law(slug: str, current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    try:
        return await nyaykosh.get_law(slug)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That law is not on NyayKosh.") from exc
    except nyaykosh.NyayKoshUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="NyayKosh could not be reached just now.") from exc
