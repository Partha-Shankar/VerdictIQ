"""Official sources: India Code index and NyayKosh (plain-language summaries, labelled as such)."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.sources import india_code, nyaykosh


def test_india_code_finds_acts_with_official_links() -> None:
    hits = india_code.search_acts("negotiable instruments")
    assert hits and hits[0]["title"] == "The Negotiable Instruments Act, 1881"
    assert hits[0]["url"].startswith("https://indiacode.gov.in/act/")
    mv = india_code.search_acts("motor vehicles")
    assert mv[0]["year"] == 1988 and mv[0]["status"] == "in_force"  # in-force Act before the repealed 1939 one
    assert india_code.search_acts("of the") == []


def test_india_code_links_use_the_live_site() -> None:
    # India Code moved to indiacode.gov.in in 2026 and renumbered every Act: the old www.indiacode.nic.in
    # handle links fail at the CDN. Every link must be an Act page on the new site, or absent (no dead links).
    acts = india_code._acts()
    assert len(acts) > 1500
    assert all(a["url"] == "" or a["url"].startswith("https://indiacode.gov.in/act/") for a in acts)
    assert sum(1 for a in acts if a["url"]) > 800
    companies = india_code.search_acts("Companies Act, 2013")[0]
    assert companies["title"] == "The Companies Act, 2013"
    assert companies["url"] == "https://indiacode.gov.in/act/f5bbbf6b-4247-400f-80fa-38c605132a8f"  # the Central Act


def test_core_statutes_have_official_pages() -> None:
    assert india_code.official_link("bns")["url"].startswith("https://indiacode.gov.in/act/")
    assert "legislative.gov.in" in india_code.official_link("constitution")["url"]
    assert india_code.official_link("unknown") is None


@pytest.mark.asyncio
async def test_nyaykosh_summaries_are_labelled(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = [{
        "id": "the-information-technology-act-2000", "apiSlug": "the-information-technology-act-2000",
        "title": "The Information Technology Act 2000", "year": 2000, "status": "In force", "shortDesc": "Electronic records…",
        "sections": 125,
        "provisions": [{"num": "43", "title": "Penalty and compensation", "text": "Penalty and compensation for damage to a computer.", "rules": ["Do not damage systems"]}],
        "penalties": [{"breach": "Section 44", "max": 0.015, "unit": "crore", "text": "Up to Rs 1.5 lakh"}],
    }]

    async def fake_get(path: str) -> Any:
        return sample

    monkeypatch.setattr(nyaykosh, "_get", fake_get)
    laws = await nyaykosh.list_laws()
    assert laws[0]["slug"] == "the-information-technology-act-2000" and laws[0]["links"]["pdf"].endswith("/pdf")
    law = await nyaykosh.get_law("the-information-technology-act-2000")
    assert law["provisions"][0]["summary"].startswith("Penalty") and law["provisions"][0]["obligations"] == ["Do not damage systems"]
    assert law["penalties"][0]["maxAmount"] == 0.015
    assert "not the statutory wording" in law["note"]
    with pytest.raises(KeyError):
        await nyaykosh.get_law("missing")


async def test_nyaykosh_falls_back_to_bundled_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    """A NyayKosh outage serves the bundled copy instead of an error."""

    class DownClient:
        def __init__(self, *a, **k) -> None: ...
        async def __aenter__(self):
            return self
        async def __aexit__(self, *a) -> None: ...
        async def get(self, *a, **k):
            raise nyaykosh.httpx.ConnectTimeout("down")

    monkeypatch.setattr(nyaykosh.httpx, "AsyncClient", DownClient)
    monkeypatch.setattr(nyaykosh, "_cache", {})
    laws = await nyaykosh.list_laws()
    assert len(laws) >= 4
    assert any(law["slug"] == "the-digital-personal-data-protection-act-2023" for law in laws)
    dpdp = await nyaykosh.get_law("the-digital-personal-data-protection-act-2023")
    assert dpdp["provisions"] and dpdp["penalties"]
