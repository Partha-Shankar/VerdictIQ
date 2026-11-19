"""Citation matching between LLM answers and retrieved judgments (Kanoon titles carry aliases)."""

from app.models.session import Judgment
from app.services.legal_intel_service import _quote_supported, _title_match, cited_judgments


def _j(title: str) -> Judgment:
    return Judgment(id=title[:8], session_id="s", kanoon_id="k", title=title, court="c", citation="", decision_date="", indian_kanoon_url="")


JUDGMENTS = [
    _j("Amarjeet Kumar @ Amarjeet @ Amarjeet ... vs The State Of Bihar on 31 August, 2026"),
    _j("Sudhir Sharma vs State Of Chhattisgarh on 3 March, 2017"),
]


def test_alias_title_is_matched_from_bold_answer() -> None:
    answer = "**Best Supporting Precedent**\n**Amarjeet Kumar vs The State Of Bihar (31 August 2026)** granted bail."
    assert [j.title[:14] for j in cited_judgments(answer, JUDGMENTS)] == ["Amarjeet Kumar"]


def test_unrelated_names_do_not_match() -> None:
    assert _title_match("State of Bihar", JUDGMENTS) is None  # too generic: first party token missing
    assert _title_match("Arnesh Kumar v. State of Bihar", JUDGMENTS) is None


def test_quote_support_check() -> None:
    source = "The police officers shall not arrest the accused unnecessarily and the magistrate shall not authorise detention casually."
    assert _quote_supported("police officers shall not arrest the accused unnecessarily", source)
    assert not _quote_supported("bail is the rule and jail is the exception in all economic offences", source)


def test_reporter_filler_words_do_not_block_match() -> None:
    js = [_j("SUSHILA AGGARWAL AND OTHERS versus STATE (NCT OF DELHI) AND ANR.")]
    assert _title_match("Sushila Aggarwal & Ors. v. State (NCT of Delhi) & Anr.", js) is not None
    assert _title_match("Ors. v. State", js) is None


def test_fragment_starting_with_filler_is_not_a_case_name() -> None:
    from app.services.legal_intel_service import extract_case_names

    names = extract_case_names("In **Sushila Aggarwal & Ors. v. State** the Court held...")
    assert all(not n.lower().startswith("ors") for n in names)


def test_case_name_stops_at_sentence_but_not_at_abbreviations() -> None:
    from app.services.legal_intel_service import extract_case_names

    names = extract_case_names("We rely on Nathu Singh v. State of Uttar Pradesh. Reliance is also placed on Sushila Aggarwal & Ors. v. State of Delhi.")
    assert "Nathu Singh v. State of Uttar Pradesh" in names
    assert any(n.startswith("Sushila Aggarwal") and "State of Delhi" in n for n in names)


def test_bold_heading_around_a_case_name_yields_only_the_case_name() -> None:
    """A bold heading that wraps an italic case name must not be treated as the case name itself."""
    from app.services.agent.jurisconsult_agent import _named_cases

    answer = "**Supreme Court’s holding in *Arnesh Kumar v. State of Bihar* (Supreme Court of India, 2 July 2014)**\n\n- Section 41 applies."
    names = _named_cases(answer)
    assert "Arnesh Kumar v. State of Bihar" in names
    assert not any(n.lower().startswith("supreme court") for n in names)
