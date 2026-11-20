"""Indian Kanoon client: query language, date limits inline, spending guard, citation graph parsing."""

from __future__ import annotations

from typing import Any

import pytest

from app.core.config import settings
from app.services.search import kanoon_service as ks
from app.services.search.exceptions import KanoonRateLimitError


def test_form_input_carries_inline_filters() -> None:
    fi = ks.build_form_input("anticipatory bail", doctypes="supremecourt", cite="2014 8 SCC 273", title="arnesh", author="pasayat")
    assert fi == "anticipatory bail title: arnesh cite: 2014 8 SCC 273 author: pasayat doctypes: supremecourt"
    assert ks.build_form_input("") == ""


@pytest.mark.asyncio
async def test_dates_go_inside_the_query(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    async def fake_post(self: Any, path: str, *, kind: str, data: dict[str, str] | None = None, units: int = 1, label: str = "") -> dict:
        seen.update(data or {})
        return {"docs": [{"tid": 7, "title": "A <b>vs</b> B", "docsource": "Delhi High Court", "publishdate": "2018-02-01"}], "found": "1 - 10 of 2,345"}

    async def no_cache(*_: Any, **__: Any) -> None:
        return None

    from app.core import server_cache as sc

    monkeypatch.setattr(sc.server_cache, "get_async", no_cache)
    monkeypatch.setattr(sc.server_cache, "set_async", no_cache)
    monkeypatch.setattr(ks.IndianKanoonService, "_post", fake_post)
    page = await ks.IndianKanoonService().search_page("bail", doctypes="highcourts", fromdate="2015", todate="2020-06-30")
    assert seen["formInput"] == "bail doctypes: highcourts fromdate: 1-1-2015 todate: 30-6-2020"
    assert "fromdate" not in seen and "todate" not in seen
    assert page.found == 2345
    assert page.results[0].title == "A vs B" and page.results[0].court == "Delhi High Court"


def test_daily_budget_stops_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "indian_kanoon_daily_budget_inr", 0.6)
    ks._spend.update({"day": ks.datetime.now(ks.UTC).date(), "inr": 0.0})
    ks._charge("search")  # ₹0.50 fits
    with pytest.raises(KanoonRateLimitError):
        ks._charge("search")  # another ₹0.50 would exceed ₹0.60
    ks._spend.update({"inr": 0.0})


@pytest.mark.asyncio
async def test_document_citation_graph_and_topics(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self: Any, path: str, *, kind: str, data: dict[str, str] | None = None, units: int = 1, label: str = "") -> dict:
        assert data == {"maxcites": "5", "maxcitedby": "5"} and "maxcites=5" in path
        return {
            "title": "Arnesh Kumar vs State Of Bihar & Anr on 2 July, 2014",
            "doc": "<p>The petitioner apprehends his arrest in a case under Section 498-A IPC.</p>",
            "docsource": "Supreme Court of India",
            "publishdate": "2014-07-02",
            "numcitedby": 25720,
            "cites": [{"tid": 538436, "title": "Section 498A in The Indian Penal Code, 1860"}, {"tid": 1, "title": "Joginder Kumar vs State Of U.P on 25 April, 1994"}],
            "citedby": [{"tid": 89625037, "title": "L.Muruganantham vs The State Of Tamil Nadu on 27 August, 2021"}],
            "cats": [{"value": "dowry"}, {"value": "arrest-without-warrant"}],
            "relatedqs": [{"value": "anticipatory bail"}],
            "courtcopy": True,
        }

    async def no_cache(*_: Any, **__: Any) -> None:
        return None

    from app.core import server_cache as sc

    monkeypatch.setattr(sc.server_cache, "get_async", no_cache)
    monkeypatch.setattr(sc.server_cache, "set_async", no_cache)
    monkeypatch.setattr(ks.IndianKanoonService, "_post", fake_post)
    doc = await ks.IndianKanoonService().fetch_document("2982624", maxcites=5, maxcitedby=5)
    assert [r.kind for r in doc.cites] == ["statute", "case"]
    assert doc.cited_by[0].title.startswith("L.Muruganantham")
    assert doc.num_cited_by == 25720 and doc.topics == ["dowry", "arrest-without-warrant"]
    assert doc.related_searches == ["anticipatory bail"] and doc.has_court_copy
