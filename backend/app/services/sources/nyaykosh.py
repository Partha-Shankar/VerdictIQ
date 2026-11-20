"""
NyayKosh (न्यायकोष) — NeGD's "Law as Code" open API (https://lawascode.negd.in, no key needed).

It publishes a few digital-era laws as structured data: the IT Act 2000, the DPDP Act 2023, the Aadhaar Act 2016
and the Online Gaming Act 2025 — each section with a plain-language summary, compliance obligations, a penalty
table, and official PDF / Akoma Ntoso XML.

Important: NyayKosh's per-section `text` is a plain-language SUMMARY, not the statutory wording. VerdictIQ always
labels it so and links the official text (PDF / India Code) beside it.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

BASE = "https://lawascode.negd.in/laac-api/v1"
PORTAL = "https://lawascode.negd.in"
_TTL = 6 * 3600
_cache: dict[str, tuple[float, Any]] = {}
# A bundled copy of /laws, served when the live API is down (it has short outages). Refresh with:
#   curl -s -H "Accept: application/json" https://lawascode.negd.in/laac-api/v1/laws -o app/data/sources/nyaykosh_laws.json
SNAPSHOT = Path(__file__).resolve().parents[2] / "data" / "sources" / "nyaykosh_laws.json"


class NyayKoshUnavailable(RuntimeError):
    """NyayKosh could not be reached or returned something unexpected."""


def _snapshot(path: str) -> Any | None:
    if path != "/laws":
        return None
    try:
        return json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


async def _get(path: str) -> Any:
    """Live NyayKosh first; on failure the last good copy, then the bundled snapshot."""
    hit = _cache.get(path)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:  # the stored copy is good; do not make people wait
            r = await client.get(BASE + path, headers={"Accept": "application/json", "User-Agent": "VerdictIQ/1.0 (legal research)"})
        if r.status_code != 200:
            raise NyayKoshUnavailable(f"NyayKosh returned {r.status_code}")
        data = r.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("NyayKosh unreachable; using a stored copy", path=path, error=str(exc)[:200])
        fallback = hit[1] if hit else _snapshot(path)
        if fallback is None:
            raise NyayKoshUnavailable("NyayKosh could not be reached") from exc
        # Retry the live API in 10 minutes rather than on every request.
        _cache[path] = (time.time() - _TTL + 600, fallback)
        return fallback
    _cache[path] = (time.time(), data)
    return data


def _links(slug: str) -> dict[str, str]:
    return {
        "pdf": f"{BASE}/laws/{slug}/pdf",
        "xml": f"{BASE}/laws/{slug}/xml",
        "api": f"{BASE}/laws/{slug}",
        "portal": f"{PORTAL}/laws",
    }


async def list_laws() -> list[dict[str, Any]]:
    data = await _get("/laws")
    if not isinstance(data, list):
        raise NyayKoshUnavailable("Unexpected NyayKosh response")
    out = []
    for law in data:
        slug = str(law.get("apiSlug") or law.get("id") or "")
        if not slug:
            continue
        out.append(
            {
                "slug": slug,
                "title": law.get("title") or slug,
                "year": law.get("year"),
                "category": law.get("category") or "",
                "status": law.get("status") or "",
                "summary": law.get("shortDesc") or "",
                "sections": law.get("sections") or len(law.get("provisions") or []),
                "lastUpdated": law.get("lastUpdated") or "",
                "links": _links(slug),
            }
        )
    return out


async def get_law(slug: str) -> dict[str, Any]:
    laws = await _get("/laws")
    law = next((x for x in laws if isinstance(x, dict) and (x.get("apiSlug") == slug or x.get("id") == slug)), None) if isinstance(laws, list) else None
    if law is None:
        raise KeyError(slug)
    provisions = [
        {
            "num": str(p.get("num") or ""),
            "title": p.get("title") or "",
            "summary": p.get("text") or "",
            "obligations": [str(r) for r in (p.get("rules") or [])],
        }
        for p in (law.get("provisions") or [])
        if isinstance(p, dict)
    ]
    penalties = [
        {
            "breach": p.get("breach") or "",
            "maxAmount": p.get("max"),
            "unit": p.get("unit") or "",
            "detail": p.get("text") or "",
        }
        for p in (law.get("penalties") or [])
        if isinstance(p, dict)
    ]
    return {
        "slug": slug,
        "title": law.get("title") or slug,
        "year": law.get("year"),
        "status": law.get("status") or "",
        "summary": law.get("shortDesc") or "",
        "provisions": provisions,
        "penalties": penalties,
        "links": _links(slug),
        "note": "Section texts here are NyayKosh's plain-language summaries, not the statutory wording. "
        "Read the official text before relying on a provision.",
    }
