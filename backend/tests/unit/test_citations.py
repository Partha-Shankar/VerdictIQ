"""Case-reference parsing: the forms lawyers type, normalised to the keys the SC catalogue stores."""

import pytest

from app.services.search.citations import (
    case_number_keys,
    kanoon_cite_value,
    looks_like_party_names,
    parse_query,
    parse_scr,
)


@pytest.mark.parametrize(
    ("query", "key"),
    [
        ("2023 INSC 1043", "2023INSC1043"),
        ("2023INSC1043", "2023INSC1043"),
        ("judgment 2020 insc 548 on bail", "2020INSC548"),
    ],
)
def test_neutral_citation(query: str, key: str) -> None:
    p = parse_query(query)
    assert p.keys("neutral") == [key]


@pytest.mark.parametrize(
    ("query", "key", "display"),
    [
        ("[2023] 16 S.C.R. 872", "2023-16-872", "[2023] 16 S.C.R. 872"),
        ("2023 16 SCR 872", "2023-16-872", "[2023] 16 S.C.R. 872"),
        ("[2002] SUPP. 3 S.C.R. 220", "2002-S3-220", "[2002] Supp. 3 S.C.R. 220"),
        ("[2002] Supp 3 SCR 220", "2002-S3-220", "[2002] Supp. 3 S.C.R. 220"),
    ],
)
def test_scr_citation(query: str, key: str, display: str) -> None:
    p = parse_query(query)
    scr = [r for r in p.refs if r.kind == "scr"]
    assert [r.key for r in scr] == [key]
    assert scr[0].display == display


def test_parse_scr_for_catalogue_field() -> None:
    assert parse_scr("[2018] 13 S.C.R. 1") == ("2018-13-1", "[2018] 13 S.C.R. 1")
    assert parse_scr("") is None


def test_scc_is_not_mistaken_for_scr() -> None:
    p = parse_query("(2014) 8 SCC 273")
    assert [r.kind for r in p.refs] == ["scc"]
    assert p.refs[0].key == "2014-8-SCC-273"
    assert kanoon_cite_value(p.refs[0]) == "2014 8 SCC 273"


def test_air_citation() -> None:
    p = parse_query("Maneka Gandhi AIR 1978 SC 597")
    air = [r for r in p.refs if r.kind == "air"]
    assert air and air[0].key == "AIR-1978-SC-597"
    assert p.text == "Maneka Gandhi"


@pytest.mark.parametrize(
    ("query", "keys"),
    [
        ("Civil Appeal No. 7935/2023", ["CA-7935-2023"]),
        ("CIVIL APPEAL No. 7935/2023", ["CA-7935-2023"]),
        ("civil appeal 7935 of 2023", ["CA-7935-2023"]),
        ("C.A. No. 7935/2023", ["CA-7935-2023"]),
        ("Crl.A. 1277 of 2014", ["CRLA-1277-2014"]),
        ("Criminal Appeal Nos. 1277-1278 of 2014", ["CRLA-1277-2014"]),
        ("SLP (C) No. 123/2020", ["SLPC-123-2020", "SLP-123-2020"]),
        ("Special Leave Petition (Criminal) No. 55 of 2019", ["SLPCRL-55-2019", "SLP-55-2019"]),
        ("W.P.(C) 45/2021", ["WPC-45-2021", "WP-45-2021"]),
        ("WRIT PETITION (CIVIL) No. 45/2021", ["WPC-45-2021", "WP-45-2021"]),
        ("writ petition 45 of 2021", ["WP-45-2021"]),
        ("Transfer Petition (Civil) No. 9/2020", ["TPC-9-2020", "TP-9-2020"]),
    ],
)
def test_case_numbers(query: str, keys: list[str]) -> None:
    assert parse_query(query).keys("case_number") == keys


def test_case_number_needs_a_word_boundary() -> None:
    # "medica" ends in "ca" — must not become "Civil Appeal No. 123/2020"
    assert parse_query("medica 123 of 2020").keys("case_number") == []
    assert parse_query("pharmaceutical company 2020").refs == []


def test_case_number_keys_from_catalogue_text() -> None:
    text = "Case No : CIVIL APPEAL No. 7935/2023 | Disposal Nature : Appeal(s) allowed"
    assert case_number_keys(text) == [("CA-7935-2023", "CIVIL APPEAL No. 7935/2023")]


def test_cnr() -> None:
    p = parse_query("escr010008242023")
    assert p.keys("cnr") == ["ESCR010008242023"]


def test_keywords_left_after_refs_are_removed() -> None:
    p = parse_query("anticipatory bail 2023 INSC 1043")
    assert p.text == "anticipatory bail"
    plain = parse_query("anticipatory bail in-laws 498A")
    assert not plain.has_refs and plain.text == "anticipatory bail in-laws 498A"


def test_party_name_hint() -> None:
    assert looks_like_party_names("Arnesh Kumar v. State of Bihar")
    assert looks_like_party_names("Maneka Gandhi vs Union of India")
    assert not looks_like_party_names("anticipatory bail 498A")
