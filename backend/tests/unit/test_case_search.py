"""Find cases: merging sources into one row per judgment, official links, honest source reporting."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.search import case_search_service as css
from app.services.search.kanoon_service import KanoonDocument, KanoonParagraph, KanoonSearchPage, KanoonSearchResult

CAT = {
    "neutral": "2014 INSC 463", "neutral_key": "2014INSC463", "scr": "[2014] 8 S.C.R. 128", "scr_key": "2014-8-128",
    "title": "ARNESH KUMAR versus STATE OF BIHAR & ANR.", "decision_date": "2014-07-02", "year": 2014,
    "case_numbers": ["CRIMINAL APPEAL No. 1277/2014"], "case_keys": ["CRLA-1277-2014"], "judges": ["C.K. PRASAD", "PINAKI CHANDRA GHOSE"],
    "author": "C.K. PRASAD", "bench": 2, "disposal": "Disposed off", "languages": ["ENG", "HIN"], "path": "2014_8_128_140", "headnote": "",
}


def test_official_links_point_to_escr_pdfs() -> None:
    links = css.official_links(CAT)
    assert links["officialPdf"].endswith("/data/pdf/year=2014/english/2014_8_128_140_EN.pdf")
    assert [t["label"] for t in links["translations"]] == ["Hindi"]
    assert links["translations"][0]["url"].endswith("/regional/2014_8_128_140_HIN.pdf")
    assert links["scrPortal"].startswith("https://scr.sci.gov.in")


def test_merge_keeps_catalogue_row_and_adds_kanoon_details() -> None:
    cat = css._from_catalogue(CAT, "party", 0.9)
    ik = css._from_kanoon(
        KanoonSearchResult(kanoon_id="2982624", title="Arnesh Kumar vs State Of Bihar & Anr on 2 July, 2014", court="Supreme Court of India",
                           decision_date="2014-07-02", num_cited_by=25720, doc_url="https://indiankanoon.org/doc/2982624/")
    )
    hc = css._from_kanoon(KanoonSearchResult(kanoon_id="9", title="X vs Y on 1 May, 2019", court="Delhi High Court", decision_date="2019-05-01"))
    merged = css.CaseSearchService()._merge([ik, hc, cat])
    assert len(merged) == 2
    top = next(r for r in merged if r.source == "sc_catalogue")
    assert top.kanoon_id == "2982624" and top.num_cited_by == 25720 and "kanoon" in top.also_in
    assert top.links["officialPdf"] and top.links["kanoon"].endswith("/2982624/")


@pytest.mark.asyncio
async def test_exact_reference_uses_the_catalogue_only(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(css, "_catalogue_configured", lambda: True)
    monkeypatch.setattr(css, "catalogue_by_refs", lambda refs, limit=20: [css._from_catalogue(CAT, "case_number", 1.0)])

    async def no_kanoon(*a: Any, **k: Any) -> KanoonSearchPage:
        called.append("kanoon")
        return KanoonSearchPage()

    svc = css.CaseSearchService()
    monkeypatch.setattr(svc.kanoon, "search_page", no_kanoon)
    out = await svc.search("Crl.A. 1277 of 2014")
    assert called == []
    assert out["recognised"][0]["kind"] == "case_number"
    assert out["results"][0]["neutralCitation"] == "2014 INSC 463" and out["results"][0]["matchedOn"] == "case_number"


@pytest.mark.asyncio
async def test_a_down_source_is_reported_not_faked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(css, "_catalogue_configured", lambda: False)

    async def down(*a: Any, **k: Any) -> KanoonSearchPage:
        raise RuntimeError("timeout")

    async def no_index(self: Any, text: str, year_from: int | None) -> list[css.CaseResult]:
        return []

    svc = css.CaseSearchService()
    monkeypatch.setattr(svc.kanoon, "search_page", down)
    monkeypatch.setattr(css.CaseSearchService, "_index", no_index)
    out = await svc.search("cheque dishonour security cheque", court="hc")
    assert out["results"] == []
    assert out["sources"]["kanoon"] == "unavailable"


@pytest.mark.asyncio
async def test_reranker_reorders_keyword_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(css, "_catalogue_configured", lambda: False)
    page = KanoonSearchPage(results=[
        KanoonSearchResult(kanoon_id="1", title="Weak match vs State on 1 May, 2019", court="Delhi High Court", decision_date="2019-05-01"),
        KanoonSearchResult(kanoon_id="2", title="Strong match vs State on 2 May, 2019", court="Delhi High Court", decision_date="2019-05-02"),
        KanoonSearchResult(kanoon_id="3", title="Middle vs State on 3 May, 2019", court="Delhi High Court", decision_date="2019-05-03"),
    ])

    async def kan(*a: Any, **k: Any) -> KanoonSearchPage:
        return page

    async def rerank(query: str, docs: list[str], timeout: float = 6.0) -> list[float]:
        return [0.1, 0.9, 0.5]

    svc = css.CaseSearchService()
    monkeypatch.setattr(svc.kanoon, "search_page", kan)
    monkeypatch.setattr(css.cloudflare_worker, "rerank", rerank)
    out = await svc.search("bail", court="hc")
    assert [r["kanoonId"] for r in out["results"]] == ["2", "3", "1"]
    assert out["sources"]["reranker"] == "ok"


def test_added_judgment_prefers_its_own_text() -> None:
    doc = KanoonDocument(
        kanoon_id="2982624", title="Arnesh Kumar vs State Of Bihar & Anr on 2 July, 2014", court="Supreme Court of India",
        decision_date="2014-07-02", citation="AIR 2014 SC 2756", indian_kanoon_url="https://indiankanoon.org/doc/2982624/",
        paragraphs=[KanoonParagraph(paragraph_number=i, text=f"para {i} about arrest under section 41") for i in range(1, 8)],
    )
    f = css.judgment_json_for(doc, CAT, "in-laws fear arrest under 498A")
    assert f["citation"] == "2014 INSC 463; [2014] 8 S.C.R. 128; AIR 2014 SC 2756"
    assert f["url"] == "https://indiankanoon.org/doc/2982624/" and f["title"].startswith("ARNESH KUMAR")
    headnote_only = css.judgment_json_for(None, {**CAT, "headnote": "Issue for consideration: arrest"}, "facts")
    assert "Official headnote" in headnote_only["paragraphs"] and headnote_only["url"].endswith("_EN.pdf")
