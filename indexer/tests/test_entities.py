"""Unit tests for canonical provision normalization and legal entity extraction (C-05 / C-09).

Covers >= 30 provision variants across all 12 canonical act slugs in `docs/parallel/README.md` §2.1.
"""

from __future__ import annotations

import pytest

from verdictiq_indexer.entities import (
    CANONICAL_ACT_SLUGS,
    extract_case_entities,
    extract_disposal_from_text,
    extract_judges_from_text,
    extract_precedents_cited,
    extract_provisions,
)

PROVISION_NORMALIZER_CASES: list[tuple[str, list[str]]] = [
    # 1-5: IPC variants (including hyphenated sub-section letters, u/s, read with, slashes)
    ("Murder punishable under Section 302 IPC.", ["ipc:302"]),
    ("FIR registered under Section 498A of the Indian Penal Code, 1860.", ["ipc:498a"]),
    ("Offences u/s. 498-A and 304-B I.P.C.", ["ipc:498a", "ipc:304b"]),
    ("Charge-sheet u/s. 420 r/w. 120-B IPC against the accused.", ["ipc:420", "ipc:120b"]),
    ("Convicted under Section 302 read with Section 34 of the Penal Code, 1860.", ["ipc:302", "ipc:34"]),
    # 6-8: BNS variants
    ("Punishable under Section 103 of the Bharatiya Nyaya Sanhita, 2023.", ["bns:103"]),
    ("Cruelty defined under Section 85 BNS.", ["bns:85"]),
    ("Offence under s. 318(4) B.N.S.", ["bns:318"]),
    # 9-13: CrPC variants
    ("Application for anticipatory bail u/s 438 Cr.P.C.", ["crpc:438"]),
    ("Petition for quashing under Section 482 of the Code of Criminal Procedure, 1973.", ["crpc:482"]),
    ("Notice of appearance under Section 41A CrPC and arrest under Section 41(1)(b) CrPC.", ["crpc:41a", "crpc:41"]),
    ("Remand authorized under s. 167 Criminal Procedure Code.", ["crpc:167"]),
    ("Code of Criminal Procedure, 1973: s. 438 – Grant of anticipatory bail.", ["crpc:438"]),
    # 14-15: BNSS variants
    ("Anticipatory bail application under Section 482 BNSS.", ["bnss:482"]),
    ("Notice issued under Section 35 of the Bharatiya Nagarik Suraksha Sanhita, 2023.", ["bnss:35"]),
    # 16-19: Constitution variants
    ("Fundamental right to life and personal liberty under Article 21 of the Constitution of India.", ["constitution:21"]),
    ("Writ petition under Art. 226 of the Constitution.", ["constitution:226"]),
    ("Golden triangle of Articles 14, 19(1)(a) and 21 of the Constitution.", ["constitution:14", "constitution:19", "constitution:21"]),
    ("Constitution of India – Arts. 32 and 142 – Complete justice.", ["constitution:32", "constitution:142"]),
    # 20-22: Indian Evidence Act (IEA) and BSA variants
    ("Dying declaration admissible under Section 32(1) of the Indian Evidence Act, 1872.", ["iea:32"]),
    ("Electronic record certificate under Section 65-B IEA and burden under Section 106 Evidence Act.", ["iea:65b", "iea:106"]),
    ("Admissibility of electronic evidence under Section 63 of the Bharatiya Sakshya Adhiniyam, 2023 (Section 63 BSA).", ["bsa:63"]),
    # 23-26: CPC Orders and Sections
    ("Rejection of plaint under Order VII Rule 11 CPC.", ["cpc:o7r11"]),
    ("Particulars of plaint under Order 7 Rule 1 of the Code of Civil Procedure, 1908.", ["cpc:o7r1"]),
    ("Temporary injunction under Order XXXIX Rules 1 and 2 C.P.C.", ["cpc:o39r1", "cpc:o39r2"]),
    ("Jurisdiction under Section 9 CPC and inherent powers under Section 151 of the Code of Civil Procedure.", ["cpc:s9", "cpc:s151"]),
    # 27-28: Negotiable Instruments Act (NI Act)
    ("Dishonour of cheque complaint under Section 138 NI Act.", ["ni_act:138"]),
    ("Vicarious liability of directors under Sections 138 and 141 of the Negotiable Instruments Act, 1881.", ["ni_act:138", "ni_act:141"]),
    # 29: Limitation Act
    ("Condonation of delay under Section 5 of the Limitation Act, 1963.", ["limitation_act:5"]),
    # 30-31: Arbitration and Conciliation Act
    ("Unilateral appointment challenged under Section 11(6) read with Section 12(5) of the Arbitration and Conciliation Act, 1996.", ["arbitration_act:11", "arbitration_act:12"]),
    ("Arbitration and Conciliation Act, 1996: ss. 8, 9 and 34.", ["arbitration_act:8", "arbitration_act:9", "arbitration_act:34"]),
    # 32: Commercial Courts Act
    ("Pre-institution mediation under Section 12A of the Commercial Courts Act, 2015.", ["commercial_courts_act:12a"]),
]


@pytest.mark.parametrize(("text", "expected"), PROVISION_NORMALIZER_CASES)
def test_extract_provisions_variants(text: str, expected: list[str]) -> None:
    result = extract_provisions(text)
    for item in expected:
        act_slug = item.split(":", 1)[0]
        assert act_slug in CANONICAL_ACT_SLUGS
        assert item in result, f"Expected {item!r} in {result!r} for text={text!r}"


def test_extract_precedents_cited() -> None:
    sample = (
        "The High Court relied on Arnesh Kumar v. State of Bihar, (2014) 8 SCC 273 "
        "and the Constitution Bench decision in Sushila Aggarwal v. State (NCT of Delhi), [2020] 2 S.C.R. 1 "
        "as well as Gurbaksh Singh Sibbia v. State of Punjab, AIR 1980 SC 1632."
    )
    cited = extract_precedents_cited(sample)
    assert len(cited) == 3
    assert any("Arnesh Kumar" in c and "(2014) 8 SCC 273" in c for c in cited)
    assert any("Sushila Aggarwal" in c and "[2020] 2 S.C.R. 1" in c for c in cited)
    assert any("AIR 1980 SC 1632" in c for c in cited)


def test_extract_judges_and_disposal() -> None:
    txt = (
        "ARUN SINGH & OTHERS v. STATE OF U.P.\n"
        "[NAVIN SINHA AND KRISHNA MURARI, JJ.]\n"
        "Indian Penal Code, 1860 – s. 498-A.\n"
        "In the result, the appeal is partly allowed."
    )
    judges = extract_judges_from_text(txt)
    assert judges == ["NAVIN SINHA", "KRISHNA MURARI"]
    disposal = extract_disposal_from_text(txt)
    assert disposal == "partly_allowed"

    entities = extract_case_entities(txt)
    assert "ipc:498a" in entities.provisions
    assert entities.bench_size == 2
    assert entities.disposal == "partly_allowed"
