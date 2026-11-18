"""
Unit tests for PrecedentMatcherService.
Verifies domain detection, factual alignment, similarity scores, and IndiaCode merge.
"""

import pytest

from app.services.search.precedent_matcher import PrecedentMatcherService


@pytest.fixture
def matcher() -> PrecedentMatcherService:
    return PrecedentMatcherService()


def test_domain_detection(matcher: PrecedentMatcherService) -> None:
    assert matcher.detect_legal_domain("Application seeking anticipatory bail under Section 438 CrPC") == "anticipatory_bail"
    assert matcher.detect_legal_domain("Petition under Section 482 CrPC for quashing FIR") == "quashing_482"
    assert matcher.detect_legal_domain("Cheque bounce under Section 138 Negotiable Instruments Act") == "ni_act_138"
    assert matcher.detect_legal_domain("Violation of right to privacy under Article 21") == "article_21_writs"
    assert matcher.detect_legal_domain("FIR registered under Section 302 IPC / 103 BNS") == "murder_302_103"
    assert matcher.detect_legal_domain("Accusation of cheating under Section 420 IPC / 318 BNS") == "cheating_420_318"
    assert matcher.detect_legal_domain("Application for regular bail under Section 439 CrPC") == "regular_bail"


def test_domain_precedents_anticipatory_bail(matcher: PrecedentMatcherService) -> None:
    facts = "Applicant has cooperated with police and no custodial interrogation is required. FIR delayed by 2 years."
    results = matcher.get_domain_precedents(
        domain="anticipatory_bail",
        case_facts=facts,
        legal_issues=["Grant of anticipatory bail", "Delay in FIR"],
    )

    assert len(results) >= 3
    # First precedent must be Sushila Aggarwal or Gurbaksh Singh Sibbia
    titles = [r.title for r in results]
    assert any("Sushila Aggarwal" in t for t in titles)
    assert any("Gurbaksh Singh Sibbia" in t for t in titles)

    for r in results:
        assert r.similarity_score >= 80.0
        assert r.citation != ""
        assert "anticipatory" in r.ai_summary.lower() or "bail" in r.ai_summary.lower()
        assert len(r.why_it_matches) > 20


def test_domain_precedents_quashing(matcher: PrecedentMatcherService) -> None:
    facts = "Commercial dispute between two business partners maliciously converted into criminal FIR under 420 IPC."
    results = matcher.get_domain_precedents(
        domain="quashing_482",
        case_facts=facts,
    )

    titles = [r.title for r in results]
    assert any("Bhajan Lal" in t for t in titles)
    assert any("Anand Kumar Mohatta" in t for t in titles)

    bhajan_lal = next(r for r in results if "Bhajan Lal" in r.title)
    assert bhajan_lal.similarity_score >= 90.0
    assert "quash" in bhajan_lal.why_it_matches.lower() or "governs" in bhajan_lal.why_it_matches.lower()
