"""
Test doubles — deterministic fake LLM and fake Indian Kanoon client.
These exist ONLY in tests so the suite never calls paid/network services.
"""

from __future__ import annotations

import json
from typing import Any

from app.services.ai.base import AIProvider, AIRequest, AIResponse
from app.services.ai.exceptions import AIUnavailableError
from app.services.search.kanoon_service import KanoonDocument, KanoonParagraph, KanoonSearchResult

FAKE_RESPONSES: dict[str, Any] = {
    "issue_extraction": {
        "caseType": "Criminal - anticipatory bail",
        "legalIssues": ["Whether the applicant is entitled to anticipatory bail under Section 438 CrPC?"],
        "relevantActs": ["Code of Criminal Procedure, 1973", "Indian Penal Code, 1860"],
        "relevantSections": ["Section 438 CrPC", "Section 498A IPC"],
        "keywords": ["anticipatory bail", "498A", "matrimonial dispute"],
        "proceedingStage": "anticipatory_bail",
        "reliefSought": "anticipatory bail",
        "searchQueries": ["anticipatory bail 498A matrimonial"],
    },
    "judgment_summary": {
        "aiSummary": "The court granted anticipatory bail in a matrimonial cruelty case under Section 498A IPC.",
        "whyItMatches": "Same offence (Section 498A IPC) and same relief (anticipatory bail under Section 438 CrPC).",
        "legalIssues": ["Anticipatory bail in 498A cases"],
        "keyParagraphs": [2],
    },
    "court_memo": {
        "courtHeader": "IN THE HIGH COURT OF DELHI",
        "causeTitle": "PETITIONER VERSUS STATE",
        "documentTitle": "WRITTEN SUBMISSIONS ON BEHALF OF THE PETITIONER",
        "synopsis": "Synopsis based on the facts.",
        "listOfDates": [{"date": "Not stated", "event": "FIR registered"}],
        "questionsOfLaw": ["Whether anticipatory bail ought to be granted?"],
        "submissions": [{"groundHeading": "I. NO CUSTODIAL INTERROGATION NEEDED", "argument": "Argument.", "citedPrecedent": None}],
        "precedentsDistinguished": [],
        "prayer": "Grant anticipatory bail.",
    },
    "compare_judgments": {
        "commonGround": "Both concern arrest and bail in 498A cases.",
        "differences": [{"aspect": "stage", "notes": {}}],
        "strongest": {"id": "", "reason": "not clear"},
    },
    "adverse_precedent": {"againstRelief": True, "outcome": "Bail refused.", "howToDistinguish": ["Different facts"], "confidence": "low"},
    "legal_draft": {
        "courtHeader": "IN THE HIGH COURT OF DELHI AT NEW DELHI",
        "caseNumber": "BAIL APPLICATION NO. ______ OF 2026",
        "matterTitle": "Application under Section 438 CrPC",
        "synopsis": "The applicant seeks anticipatory bail.",
        "chronology": [{"date": "______", "event": "FIR registered"}],
        "facts": ["1. The applicant is named in the FIR."],
        "statutoryProvisions": ["Section 438 CrPC"],
        "precedentsCited": ["Imaginary v. Nobody (2099) 1 SCC 1"],
        "grounds": ["BECAUSE the applicant has cooperated.", "BECAUSE custody is not required.", "BECAUSE the dispute is matrimonial."],
        "interimPrayer": "Grant interim protection.",
        "mainPrayer": "Grant anticipatory bail to the applicant.",
        "verification": "Verified at ______.",
    },
}


class FakeLLM(AIProvider):
    """Returns canned output keyed by request.metadata['purpose']; records requests."""

    def __init__(self) -> None:
        self.requests: list[AIRequest] = []

    @property
    def provider_name(self) -> str:
        return "fake"

    async def generate(self, request: AIRequest) -> AIResponse:
        self.requests.append(request)
        purpose = request.metadata.get("purpose", "")
        if purpose in FAKE_RESPONSES:
            content = json.dumps(FAKE_RESPONSES[purpose])
        else:
            content = "Under **Section 438 CrPC** a court may grant anticipatory bail. (test answer)"
        return AIResponse(content=content, model="fake-model", provider="fake")

    async def health_check(self) -> bool:
        return True


class UnavailableLLM(AIProvider):
    @property
    def provider_name(self) -> str:
        return "unavailable"

    async def generate(self, request: AIRequest) -> AIResponse:
        raise AIUnavailableError(attempts=[{"provider": "groq", "error": "AIAuthenticationError"}])

    async def health_check(self) -> bool:
        return False


class FakeKanoon:
    """Fake IndianKanoonService: two judgments, one relevant (498A bail), one unrelated."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def search(self, query: str, pagenum: int = 0, **filters: Any) -> list[KanoonSearchResult]:
        return [
            KanoonSearchResult(kanoon_id="111", title="Arnesh Kumar vs State Of Bihar on 2 July, 2014", headline="anticipatory bail 498A arrest guidelines",
                               doc_url="https://indiankanoon.org/doc/111/", court="Supreme Court of India", decision_date="2014-07-02", num_cited_by=900),
            KanoonSearchResult(kanoon_id="222", title="Unrelated Tax Co vs Commissioner on 1 January, 2001", headline="income tax assessment reopening",
                               doc_url="https://indiankanoon.org/doc/222/", court="Bombay High Court", decision_date="2001-01-01"),
        ]

    async def fetch_document(self, doc_id: str, **kwargs: Any) -> KanoonDocument:
        if doc_id == "111":
            paras = [
                "This appeal arises from an application for anticipatory bail under Section 438 CrPC.",
                "The appellant apprehends arrest in a case under Section 498A IPC and Section 4 of the Dowry Prohibition Act.",
                "We hold that police officers should not arrest an accused unnecessarily in Section 498A IPC cases; the checklist under Section 41 CrPC must be followed.",
            ]
            court, title = "Supreme Court of India", "Arnesh Kumar vs State Of Bihar on 2 July, 2014"
        else:
            paras = ["The assessee challenged reopening of the income tax assessment for the year in question.", "The notice was quashed."]
            court, title = "Bombay High Court", "Unrelated Tax Co vs Commissioner on 1 January, 2001"
        return KanoonDocument(
            kanoon_id=doc_id, title=title, court=court, decision_date="2014-07-02",
            paragraphs=[KanoonParagraph(paragraph_number=i + 1, text=t) for i, t in enumerate(paras)],
            extracted_text="\n\n".join(paras), indian_kanoon_url=f"https://indiankanoon.org/doc/{doc_id}/",
        )
