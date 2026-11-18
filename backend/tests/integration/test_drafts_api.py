"""
Integration tests for Legal Draft Generator Endpoints:
1. GET /api/drafts/templates
2. POST /api/drafts/generate
3. POST /api/drafts/pdf
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_draft_templates(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/drafts/templates", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 5
    ids = [item["id"] for item in data]
    assert "anticipatory_bail" in ids
    assert "quashing_petition" in ids


@pytest.mark.asyncio
async def test_generate_and_export_pdf_endpoint(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {
        "draftType": "anticipatory_bail",
        "court": "IN THE HIGH COURT OF DELHI AT NEW DELHI",
        "petitioner": "Sunil Varma, S/o Late Shri R.K. Varma, R/o Hauz Khas, New Delhi",
        "respondent": "State (NCT of Delhi) & Anr.",
        "caseFacts": "Applicant apprehends arrest in relation to FIR No. 201/2026 registered for alleged breach of contractual performance. No custodial interrogation required.",
        "firDetails": "FIR No. 201/2026, P.S. Hauz Khas",
        "statutorySections": ["Section 438 CrPC", "Section 482 BNSS 2023", "Article 21 Constitution of India"],
        "interimReliefNeeded": True,
    }

    # 1. Generate Draft
    gen_res = await client.post("/api/drafts/generate", json=payload, headers=auth_headers)
    assert gen_res.status_code == 200
    draft = gen_res.json()
    assert "id" in draft
    assert draft["draftType"] == "anticipatory_bail"
    assert len(draft["grounds"]) >= 3
    assert draft["mainPrayer"] != ""

    # 2. Export PDF
    pdf_res = await client.post(
        "/api/drafts/pdf",
        json={"draft": draft},
        headers=auth_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert "attachment" in pdf_res.headers["content-disposition"]
    pdf_bytes = pdf_res.content
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 2000
