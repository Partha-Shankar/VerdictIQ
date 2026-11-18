"""Table-driven tests for extract_provisions (at least 40 cases)."""

from __future__ import annotations

import pytest
from app.services.statutes.normalizer import extract_provisions

CASES: list[tuple[str, list[str]]] = [
    ("u/s 438 Cr.P.C.", ["crpc:438"]),
    ("Section 438 of the Code of Criminal Procedure", ["crpc:438"]),
    ("S. 420 IPC", ["ipc:420"]),
    ("Sec 498-A IPC", ["ipc:498a"]),
    ("Sections 323, 324 and 506 IPC", ["ipc:323", "ipc:324", "ipc:506"]),
    ("Art. 21", ["constitution:21"]),
    ("Article 226 of the Constitution", ["constitution:226"]),
    ("Section 482 BNSS", ["bnss:482"]),
    ("138 of the N.I. Act", ["ni_act:138"]),
    ("Order VII Rule 11 CPC", ["cpc:o7r11"]),
    ("Order 7 Rule 11 of the Code of Civil Procedure", ["cpc:o7r11"]),
    ("s. 302 IPC", ["ipc:302"]),
    ("Section 302 of the Indian Penal Code", ["ipc:302"]),
    ("u/s 154 CrPC", ["crpc:154"]),
    ("Section 173 BNSS", ["bnss:173"]),
    ("s. 65B Indian Evidence Act", ["iea:65b"]),
    ("Section 63 BSA", ["bsa:63"]),
    ("Article 32 of the Constitution of India", ["constitution:32"]),
    ("Art 14", ["constitution:14"]),
    ("ss. 34 and 149 IPC", ["ipc:34", "ipc:149"]),
    ("Sections 406, 420 IPC", ["ipc:406", "ipc:420"]),
    ("u/s 138 NI Act", ["ni_act:138"]),
    ("Section 138 of the Negotiable Instruments Act", ["ni_act:138"]),
    ("Order XXXIX Rule 1 CPC", ["cpc:o39r1"]),
    ("Section 9 CPC", ["cpc:9"]),
    ("s. 151 of the Code of Civil Procedure", ["cpc:151"]),
    ("Section 103 BNS", ["bns:103"]),
    ("s. 85 Bharatiya Nyaya Sanhita", ["bns:85"]),
    ("Section 480 of the Bharatiya Nagarik Suraksha Sanhita", ["bnss:480"]),
    ("u/s 41A Cr.P.C.", ["crpc:41a"]),
    ("Section 156(3) CrPC", ["crpc:156(3)"]),
    ("s. 175(3) BNSS", ["bnss:175(3)"]),
    ("Section 482 of the Cr.P.C.", ["crpc:482"]),
    ("I.P.C. section 307", []),  # act-first without our section-prefix pattern after
    ("under section 376 IPC", ["ipc:376"]),
    ("Sec. 304B IPC", ["ipc:304b"]),
    ("S.120B IPC", ["ipc:120b"]),
    ("Article 21 and Section 482 Cr.P.C.", ["constitution:21", "crpc:482"]),
    ("u/s 438 Cr.P.C. and Section 482 BNSS", ["crpc:438", "bnss:482"]),
    ("Order VII Rule 11 of the CPC", ["cpc:o7r11"]),
    ("section 420 of the Penal Code", ["ipc:420"]),
    ("ss. 323, 324 & 506 IPC", ["ipc:323", "ipc:324", "ipc:506"]),
    ("no statute here", []),
    ("", []),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_extract_provisions_table(text: str, expected: list[str]) -> None:
    assert extract_provisions(text) == expected


def test_extract_is_at_least_forty_cases() -> None:
    assert len(CASES) >= 40
