"""Public portal endpoints: latest judgments from the case index (no auth, cacheable, honest 503)."""

from __future__ import annotations

from typing import Any

import pytest
from app.api.v1.endpoints import public as public_ep
from app.services.search import case_index_service as cis
from httpx import AsyncClient


class _FakeIndex:
    def __init__(self, cases: list[dict[str, Any]] | None = None, fail: bool = False) -> None:
        self.cases, self.fail = cases or [], fail

    async def latest_cases(self, limit: int = 8) -> list[dict[str, Any]]:
        if self.fail:
            raise cis.CaseIndexUnavailable("down")
        return self.cases[:limit]


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    public_ep._cache.clear()


@pytest.mark.asyncio
async def test_recent_judgments_is_public_and_cacheable(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    case = {"caseId": "2025_INSC_1", "title": "A v. B", "decisionDate": "2025-03-01", "snippet": "…"}
    monkeypatch.setattr(cis, "case_index_service", _FakeIndex([case]))
    res = await client.get("/api/public/judgments/recent?limit=3")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 1 and body["judgments"][0]["caseId"] == "2025_INSC_1"
    assert "public" in res.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_recent_judgments_reports_unavailable_index(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cis, "case_index_service", _FakeIndex(fail=True))
    res = await client.get("/api/public/judgments/recent")
    assert res.status_code == 503
    assert "not reachable" in res.json().get("detail", res.json().get("message", ""))
    assert "public" not in res.headers.get("cache-control", "")
