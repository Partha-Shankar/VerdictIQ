"""
Unit tests for DraftService.
Verifies template listings, draft generation, and PyMuPDF PDF export.
"""

import pytest

from app.schemas.draft import DraftGenerateRequest, DraftModel
from app.services.draft_service import DraftService


@pytest.fixture
def service() -> DraftService:
    return DraftService()


def test_get_templates(service: DraftService) -> None:
    templates = service.get_templates()
    assert len(templates) >= 6
    ids = [t.id for t in templates]
    assert "anticipatory_bail" in ids
    assert "regular_bail" in ids
    assert "quashing_petition" in ids
    assert "writ_petition" in ids
    assert "ni_act_138_notice" in ids


@pytest.mark.asyncio
async def test_generate_draft_anticipatory_bail(service: DraftService) -> None:
    req = DraftGenerateRequest(
        draftType="anticipatory_bail",
        court="IN THE HIGH COURT OF DELHI AT NEW DELHI",
        petitioner="Ramesh Kumar, S/o Late Shri O.P. Kumar, R/o C-12, Green Park, New Delhi",
        respondent="State (NCT of Delhi) & Anr.",
        caseFacts="Petitioner is falsely named in FIR No. 120/2026 under Sections 420/406 IPC for delayed supply.",
        firDetails="FIR No. 120/2026, P.S. Hauz Khas",
        statutorySections=["Section 438 CrPC", "Section 482 BNSS 2023", "Article 21 Constitution of India"],
        interimReliefNeeded=True,
    )
    draft = await service.generate_draft(req)

    assert isinstance(draft, DraftModel)
    assert "HIGH COURT OF DELHI" in draft.courtHeader
    assert draft.petitioner == req.petitioner
    assert len(draft.grounds) >= 3
    assert draft.interimPrayer is not None
    assert "anticipatory bail" in draft.mainPrayer.lower()
    assert len(draft.precedentsCited) >= 2
    assert "Sushila Aggarwal" in draft.precedentsCited[0] or "Sibbia" in draft.precedentsCited[0] or "Antil" in draft.precedentsCited[0]


def test_export_pdf(service: DraftService) -> None:
    req = DraftGenerateRequest(
        draftType="quashing_petition",
        court="IN THE HIGH COURT OF JUDICATURE AT BOMBAY",
        petitioner="Vikram Malhotra, S/o S.K. Malhotra, R/o Bandra West, Mumbai",
        respondent="State of Maharashtra & Another",
        caseFacts="Commercial breach of contract wrongly cloaked as criminal breach of trust under Section 406 IPC.",
    )
    # Generate draft synchronously via fallback
    draft = service._generate_authoritative_fallback(req, session_precedents=[], draft_id="draft_test_123")

    pdf_bytes = service.export_pdf(draft)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 2000
    # PDF starts with %PDF-
    assert pdf_bytes.startswith(b"%PDF-")
