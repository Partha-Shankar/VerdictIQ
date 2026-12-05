"""
Official and open legal sources.

  GET /sources/acts?q=               find any Central Act → its official India Code page
  GET /sources/acts/official/{actId} official page for a core statute (constitution, ipc, bns, crpc, …)
  GET /sources/nyaykosh/laws         NyayKosh (NeGD Law as Code) laws
  GET /sources/nyaykosh/laws/{slug}  one law: plain-language section summaries, obligations, penalties, official PDF/XML

All of it is public government data, identical for every caller — so, like the statute endpoints,
it needs no sign-in and is marked `public`: the Pages proxy serves repeat requests from Cloudflare's
edge (with a week-long stale copy), so these never wait for the backend to wake.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.http_cache import public_cache
from app.services.sources import india_code, nyaykosh

router = APIRouter(prefix="/sources", tags=["Official sources"])

_DAY = Depends(public_cache(max_age=86400, s_maxage=604800))
_SIX_HOURS = Depends(public_cache(max_age=3600, s_maxage=21600))


@router.get("/acts", summary="Find a Central Act and its official India Code page", dependencies=[_DAY])
async def acts(q: str = Query(..., min_length=2, max_length=120)) -> dict[str, Any]:
    return {"query": q, "acts": india_code.search_acts(q), "source": "India Code (indiacode.gov.in)", **india_code.stats()}


@router.get("/acts/official/{act_id}", summary="Official page for one of VerdictIQ's core statutes", dependencies=[_DAY])
async def official(act_id: str) -> dict[str, Any]:
    link = india_code.official_link(act_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No official link is recorded for that act.")
    return link


@router.get("/nyaykosh/laws", summary="NyayKosh (NeGD Law as Code) laws", dependencies=[_SIX_HOURS])
async def nyaykosh_laws() -> dict[str, Any]:
    try:
        return {"laws": await nyaykosh.list_laws(), "source": "NyayKosh — NeGD, Government of India", "portal": nyaykosh.PORTAL}
    except nyaykosh.NyayKoshUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="NyayKosh could not be reached just now.") from exc


@router.get("/nyaykosh/laws/{slug}", summary="One NyayKosh law: summaries, obligations, penalties, official files", dependencies=[_SIX_HOURS])
async def nyaykosh_law(slug: str) -> dict[str, Any]:
    try:
        return await nyaykosh.get_law(slug)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That law is not on NyayKosh.") from exc
    except nyaykosh.NyayKoshUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="NyayKosh could not be reached just now.") from exc
