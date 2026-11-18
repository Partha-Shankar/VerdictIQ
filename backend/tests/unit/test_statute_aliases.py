"""Additional alias-resolution coverage for StatuteService."""

from __future__ import annotations

from app.services.statutes.statute_service import normalize_act


def test_crpc_dotted_alias() -> None:
    assert normalize_act("Cr.P.C.") == "crpc"
    assert normalize_act("C.R.P.C.") == "crpc"
    assert normalize_act("code of criminal procedure") == "crpc"


def test_evidence_and_sakshya_aliases() -> None:
    assert normalize_act("Indian Evidence Act") == "iea"
    assert normalize_act("Bharatiya Sakshya Adhiniyam") == "bsa"
    assert normalize_act("BSA") == "bsa"
