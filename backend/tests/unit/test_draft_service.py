"""
Unit tests for DraftService (v3): templates, LLM-backed generation with precedent vetting,
honest failure when AI is unavailable, and PyMuPDF export.
"""

import pytest

from app.schemas.draft import ChronologyEntry, DraftGenerateRequest, DraftModel
from app.services.ai import AIUnavailableError
from app.services.draft_service import DraftService


@pytest.fixture
def service() -> DraftService:
    return DraftService()


def _request() -> DraftGenerateRequest:
    return DraftGenerateRequest(
        draftType="anticipatory_bail",
        court="IN THE HIGH COURT OF DELHI AT NEW DELHI",
        petitioner="Ramesh Kumar, R/o Green Park, New Delhi",
        respondent="State (NCT of Delhi) & Anr.",
        caseFacts="Petitioner is named in FIR No. 120/2026 under Sections 420/406 IPC for delayed supply.",
        firDetails="FIR No. 120/2026, P.S. Hauz Khas",
        statutorySections=["Section 438 CrPC"],
        interimReliefNeeded=True,
    )


def test_get_templates(service: DraftService) -> None:
    ids = [t.id for t in service.get_templates()]
    for expected in ("anticipatory_bail", "regular_bail", "quashing_petition", "writ_petition", "ni_act_138_notice"):
        assert expected in ids


@pytest.mark.asyncio
async def test_generate_draft_uses_llm_and_flags_unknown_precedents(service: DraftService) -> None:
    draft = await service.generate_draft(_request())
    assert isinstance(draft, DraftModel)
    assert "HIGH COURT OF DELHI" in draft.courtHeader
    assert draft.petitioner.startswith("Ramesh Kumar")
    assert len(draft.grounds) >= 2 and all(g.startswith("BECAUSE") for g in draft.grounds)
    assert draft.interimPrayer is not None
    # No research session linked → any case the model cites must be flagged, never silently accepted.
    assert draft.precedentsCited and all("verify the citation" in p for p in draft.precedentsCited)
    # No invented chronology dates.
    assert all(c.date == "______" for c in draft.chronology)


@pytest.mark.asyncio
async def test_generate_draft_raises_when_ai_unavailable(service: DraftService, use_unavailable_llm: None) -> None:
    with pytest.raises(AIUnavailableError):
        await service.generate_draft(_request())


def test_export_pdf(service: DraftService) -> None:
    draft = DraftModel(
        id="draft_test_123",
        draftType="quashing_petition",
        courtHeader="IN THE HIGH COURT OF JUDICATURE AT BOMBAY",
        caseNumber="CRIMINAL WRIT PETITION NO. ______ OF 2026",
        matterTitle="Petition under Section 482 CrPC",
        petitioner="Vikram Malhotra",
        respondent="State of Maharashtra",
        synopsis="Commercial dispute given a criminal colour.",
        chronology=[ChronologyEntry(date="______", event="FIR registered")],
        facts=["1. The petitioner supplied goods.", "2. A dispute arose over payment."],
        statutoryProvisions=["Section 482 CrPC"],
        precedentsCited=[],
        grounds=["BECAUSE the dispute is civil.", "BECAUSE no offence is disclosed."],
        interimPrayer=None,
        mainPrayer="Quash the FIR.",
        verification="Verified at ______.",
        advocateName="______",
        advocateEnrollment="______",
        advocateAddress="______",
    )
    pdf_bytes = service.export_pdf(draft)
    assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 1500
