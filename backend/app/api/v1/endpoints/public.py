"""
Public, unauthenticated endpoints used by the marketing portal. Prefix `/public` (mounted at `/api`).

GET /api/public/judgments/recent  — the most recent Supreme Court judgments in VerdictIQ's own index.

Everything here is identical for every caller and contains no user data, so responses are marked
`public` (browser + Cloudflare edge cache). If the case index is unreachable the endpoint says so
with HTTP 503 — it never substitutes a placeholder list.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.http_cache import public_cache
from app.services.search import case_index_service as cis

router = APIRouter(prefix="/public", tags=["Public"])

_CACHE_TTL_S = 3600
_cache: dict[int, tuple[float, list[dict[str, Any]]]] = {}


@router.get(
    "/judgments/recent",
    dependencies=[Depends(public_cache(max_age=1800, s_maxage=21600))],
    summary="Most recent Supreme Court judgments in the VerdictIQ case index",
)
async def recent_judgments(limit: int = Query(8, ge=1, le=20)) -> dict[str, Any]:
    hit = _cache.get(limit)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
        return {"judgments": hit[1], "source": "VerdictIQ Supreme Court index", "count": len(hit[1])}
    try:
        cases = await cis.case_index_service.latest_cases(limit=limit)
    except cis.CaseIndexUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The VerdictIQ case index is not reachable right now.",
        ) from exc
    _cache[limit] = (time.monotonic(), cases)
    return {"judgments": cases, "source": "VerdictIQ Supreme Court index", "count": len(cases)}
