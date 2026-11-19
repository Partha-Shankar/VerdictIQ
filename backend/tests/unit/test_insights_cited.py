"""Authority labels in the citation network: strip the sentence the extractor kept around a case name."""

import pytest

from app.services.verification.insights import _clean_cited


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Apex Court in the case ofP. Chidambaram v. Directorate of Enforcement, (2019) 9 SCC 24",
         "P. Chidambaram v. Directorate of Enforcement, (2019) 9 SCC 24"),
        ("Article 21. In Hema Mishra v. State of U.P., (2014) 4 SCC 453", "Hema Mishra v. State of U.P., (2014) 4 SCC 453"),
        ("Case Law Cited Inder Mohan Goswami and Another v. State of Uttaranchal", "Inder Mohan Goswami and Another v. State of Uttaranchal"),
        ("Constitution Bench decision of this Court in Gurbaksh Singh Sibbia v. State of Punjab, (1980) 2 SCC 565",
         "Gurbaksh Singh Sibbia v. State of Punjab, (1980) 2 SCC 565"),
        ("Court in Balchand Jain v. State of Madhya Pradesh, (1976) 4 SCC 572", "Balchand Jain v. State of Madhya Pradesh, (1976) 4 SCC 572"),
        # Clean names are left alone.
        ("Jai Prakash Singh v. State of Bihar, (2012) 4 SCC 379", "Jai Prakash Singh v. State of Bihar, (2012) 4 SCC 379"),
        ("State of Bihar vs. Ram Kumar", "State of Bihar vs. Ram Kumar"),
        ("Directorate of Enforcement v. Ashok Kumar Jain, (1998) 2 SCC 105", "Directorate of Enforcement v. Ashok Kumar Jain, (1998) 2 SCC 105"),
        # No "v." at all: only whitespace and punctuation are tidied.
        ("  Kesavananda Bharati case.  ", "Kesavananda Bharati case"),
    ],
)
def test_clean_cited(raw: str, expected: str) -> None:
    assert _clean_cited(raw) == expected


def test_same_authority_from_two_sentences_gets_one_key() -> None:
    import re

    from app.services.legal_intel_service import _norm

    a = _clean_cited("Court in Balchand Jain v. State of Madhya Pradesh, (1976) 4 SCC 572")
    b = _clean_cited("Balchand Jain v. State of Madhya Pradesh, (1976) 4 SCC 572")
    key = lambda c: _norm(re.split(r"[\[(]", c)[0])[:80]  # noqa: E731 — mirrors citation_network
    assert key(a) == key(b)


def test_same_reporter_citation_is_one_authority_despite_spelling() -> None:
    from app.services.verification.insights import _authority_key

    a, _ = _authority_key(_clean_cited("Gur Baksh Singh v. State of Punjab, (1980) 2 SCC 565"))
    b, _ = _authority_key(_clean_cited("Constitution Bench decision of this Court in Gurbaksh Singh Sibbia v. State of Punjab, (1980) 2 SCC 565"))
    assert a == b == "scc 1980 2 565"
    c, _ = _authority_key("Kesavananda Bharati v. State of Kerala, AIR 1973 SC 1461")
    assert c == "air 1973 1461"
    d, name = _authority_key("Some Party v. Another Party")
    assert d == name == "some party v another party"
