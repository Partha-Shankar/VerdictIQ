"""Kanoon lookups in the Citation Verifier must find the cited judgment itself, not the cases citing it."""

from app.services.verification.citation_verifier import _kanoon_title_query, _prefer_year, _Ref


def test_title_query_drops_versus_markers_only():
    assert _kanoon_title_query("Arnesh Kumar v. State of Bihar") == "title: Arnesh Kumar State of Bihar"
    assert _kanoon_title_query("Lalita Kumari vs Govt. of U.P.") == "title: Lalita Kumari Govt of U P"
    # "v" inside a word is untouched
    assert _kanoon_title_query("Ravi versus Vasantha") == "title: Ravi Vasantha"


def test_same_year_record_is_tried_first():
    refs = [
        _Ref("Arnesh Kumar @ Kr. Arnesh & Ors. vs State Of Bihar & Anr on 1 March, 2013"),
        _Ref("Arnesh Kumar vs State Of Bihar & Anr on 2 July, 2014"),
    ]
    ordered = _prefer_year(refs, "(2014) 8 SCC 273")
    assert ordered[0].title.endswith("2014")


def test_no_year_keeps_order():
    refs = [_Ref("A vs B on 1 May, 2001"), _Ref("A vs B on 1 May, 2019")]
    assert _prefer_year(refs, "") == refs
