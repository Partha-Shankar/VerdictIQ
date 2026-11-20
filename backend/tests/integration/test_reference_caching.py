"""Caching of Find cases and official sources: what is edge-cacheable, what stays private, what is reused."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from app.api.v1.endpoints import cases as cases_ep
from app.core.server_cache import server_cache
from app.services.sources import nyaykosh


@pytest.fixture(autouse=True)
def _fresh_cache() -> None:
    server_cache.clear()


def _public(res: Any) -> bool:
    cc = res.headers.get("cache-control", "")
    return res.status_code == 200 and "public" in cc and "s-maxage=" in cc


@pytest.mark.asyncio
async def test_open_reference_data_is_public_and_edge_cacheable(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Court list, India Code and NyayKosh: no sign-in, marked public so the Pages proxy caches them."""

    async def fake_laws() -> list[dict[str, Any]]:
        return [{"slug": "it-act", "title": "IT Act"}]

    monkeypatch.setattr(nyaykosh, "list_laws", fake_laws)
    for path in ["/api/cases/courts", "/api/sources/acts?q=motor+vehicles", "/api/sources/acts/official/bns", "/api/sources/nyaykosh/laws"]:
        res = await client.get(path)
        assert _public(res), (path, res.status_code, res.headers.get("cache-control"))


@pytest.mark.asyncio
async def test_catalogue_record_is_public(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_detail(key: str) -> dict[str, Any]:
        return {"key": key, "title": "RAM LAL versus STATE OF RAJASTHAN"}

    monkeypatch.setattr(cases_ep.case_search_service, "sc_detail", fake_detail)
    res = await client.get("/api/cases/sc/2023INSC1047")
    assert _public(res)
    assert res.json()["title"].startswith("RAM LAL")


@pytest.mark.asyncio
async def test_errors_are_never_cacheable(client: AsyncClient) -> None:
    res = await client.get("/api/sources/acts/official/not-an-act")
    assert res.status_code == 404
    assert "public" not in res.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_search_is_private_and_reused_server_side(client: AsyncClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    async def fake_search(q: str, **kw: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {"query": q, "results": [{"id": "sc:1"}], "sources": {"catalogue": "ok", "kanoon": "ok"}}

    monkeypatch.setattr(cases_ep.case_search_service, "search", fake_search)
    first = await client.get("/api/cases/search?q=Arnesh+Kumar", headers=auth_headers)
    again = await client.get("/api/cases/search?q=arnesh+kumar", headers=auth_headers)  # same query, other case
    assert first.status_code == again.status_code == 200
    assert calls["n"] == 1, "the second identical search is answered from the server cache"
    assert again.json() == first.json()
    cc = first.headers.get("cache-control", "")
    assert "private" in cc and "public" not in cc


@pytest.mark.asyncio
async def test_incomplete_search_is_not_cached(client: AsyncClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    async def fake_search(q: str, **kw: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {"query": q, "results": [], "sources": {"catalogue": "ok", "kanoon": "limit"}}

    monkeypatch.setattr(cases_ep.case_search_service, "search", fake_search)
    await client.get("/api/cases/search?q=cheque+bounce", headers=auth_headers)
    await client.get("/api/cases/search?q=cheque+bounce", headers=auth_headers)
    assert calls["n"] == 2, "a source out of budget is retried, not cached"


@pytest.mark.asyncio
async def test_paid_endpoints_still_require_sign_in(client: AsyncClient) -> None:
    for path in ["/api/cases/search?q=bail", "/api/cases/kanoon/123", "/api/cases/sc/2023INSC1047/text"]:
        assert (await client.get(path)).status_code == 401, path
