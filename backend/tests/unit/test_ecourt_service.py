"""
Unit tests for eCourts India and IndiaCode Statute API Service.
Tests machine-readable Constitution of India Article retrieval,
statutory section retrieval, mapping lookup, and intent extraction.
"""

from __future__ import annotations

import pytest
from app.services.search.ecourt_service import ECourtService, StatuteProvision, StatuteJudgment


@pytest.fixture
def ecourt_service_instance() -> ECourtService:
    return ECourtService()


@pytest.mark.asyncio
async def test_fetch_constitution_article_21(ecourt_service_instance: ECourtService) -> None:
    """Test fetching Article 21 of Constitution of India."""
    prov = await ecourt_service_instance.fetch_constitution_article("21")
    assert prov is not None
    assert prov.act_id == "constitution-of-india"
    assert prov.number == "21"
    assert "life and personal liberty" in prov.heading.lower()
    assert "procedure established by law" in prov.text.lower()
    assert len(prov.judgments) > 0
    # Check attached landmark judgment
    j = prov.judgments[0]
    assert j.title != ""
    assert j.court != ""


@pytest.mark.asyncio
async def test_resolve_legal_provisions_for_article_query(ecourt_service_instance: ECourtService) -> None:
    """Test that query mentioning Article 21 resolves to Constitution Article 21."""
    provs = await ecourt_service_instance.resolve_legal_provisions_for_query(
        "Can personal liberty be infringed under Article 21 without procedure established by law?"
    )
    assert len(provs) >= 1
    assert any(p.act_id == "constitution-of-india" and p.number == "21" for p in provs)


@pytest.mark.asyncio
async def test_statute_mapping_lookup(ecourt_service_instance: ECourtService) -> None:
    """Test IPC to BNS statute transition lookup."""
    mapping = await ecourt_service_instance.get_statute_mapping("ipc", "302")
    assert mapping is not None
    assert "mappings" in mapping or "from" in mapping
