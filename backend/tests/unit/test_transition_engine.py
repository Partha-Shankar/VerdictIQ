"""Scenario tests for which_code_applies (BNS/BNSS/BSA savings)."""

from __future__ import annotations

from datetime import date

from app.services.statutes.transition_engine import COMMENCEMENT, which_code_applies


def test_commencement_date() -> None:
    assert COMMENCEMENT == date(2024, 7, 1)


def test_offence_and_fir_in_2023_uses_old_codes() -> None:
    out = which_code_applies(
        offence_date="2023-04-01",
        fir_date="2023-04-10",
        proceeding_stage="investigation",
        proceeding_started_on="2023-04-10",
        sections=["ipc:302", "crpc:438"],
        mappings={
            "ipc:302": [{"id": "bns:103", "verified": True}],
            "crpc:438": [{"id": "bnss:482", "verified": True}],
        },
    )
    assert out["substantive_law"] == "ipc"
    assert out["procedural_law"] == "crpc"
    assert out["evidence_law"] == "iea"
    assert out["warnings"] == []
    assert any(r["provision"].startswith("bns:358") for r in out["reasoning"])
    assert any("bnss:531" in r["provision"] for r in out["reasoning"])
    assert "Section 302 IPC (now Section 103 BNS, 2023)" in out["dual_citation_text"]
    assert out["converted_sections"][0]["verified"] is True


def test_offence_2023_fir_aug_2024_ipc_bnss_warning() -> None:
    out = which_code_applies(
        offence_date="2023-11-01",
        fir_date="2024-08-15",
        proceeding_stage="investigation",
        proceeding_started_on="2024-08-15",
        sections=["ipc:498a"],
        mappings={"ipc:498a": [{"id": "bns:85", "verified": True}]},
    )
    assert out["substantive_law"] == "ipc"
    assert out["procedural_law"] == "bnss"
    assert out["evidence_law"] == "bsa"
    assert out["warnings"]
    assert "High Courts differ" in out["warnings"][0]


def test_offence_sep_2024_new_codes() -> None:
    out = which_code_applies(
        offence_date="2024-09-02",
        fir_date="2024-09-03",
        proceeding_stage="trial",
        proceeding_started_on="2024-09-10",
        sections=["bns:103"],
        mappings={"bns:103": [{"id": "ipc:302", "verified": True}]},
    )
    assert out["substantive_law"] == "bns"
    assert out["procedural_law"] == "bnss"
    assert out["evidence_law"] == "bsa"
    assert out["warnings"] == []


def test_pending_trial_started_before_commencement_stays_crpc() -> None:
    out = which_code_applies(
        offence_date="2022-01-01",
        fir_date="2022-02-01",
        proceeding_stage="trial",
        proceeding_started_on="2023-06-01",
        sections=[],
    )
    assert out["procedural_law"] == "crpc"
    assert out["evidence_law"] == "iea"


def test_missing_offence_date_unknown_substantive() -> None:
    out = which_code_applies(
        offence_date=None,
        fir_date="2024-08-01",
        proceeding_stage="investigation",
        proceeding_started_on="2024-08-01",
        sections=[],
    )
    assert out["substantive_law"] == "unknown"
    assert out["warnings"]


def test_missing_fir_and_start_unknown_procedure() -> None:
    out = which_code_applies(
        offence_date="2023-01-01",
        fir_date=None,
        proceeding_stage="unknown",
        proceeding_started_on=None,
        sections=[],
    )
    assert out["procedural_law"] == "unknown"
    assert any("FIR date" in w for w in out["warnings"])


def test_unknown_section_unverified() -> None:
    out = which_code_applies(
        offence_date="2024-09-01",
        fir_date="2024-09-02",
        proceeding_stage="fir",
        proceeding_started_on="2024-09-02",
        sections=["ipc:99999"],
        mappings={"ipc:99999": []},
    )
    row = out["converted_sections"][0]
    assert row["from"] == "ipc:99999"
    assert row["to"] == []
    assert row["verified"] is False


def test_unverified_mapping_flagged() -> None:
    out = which_code_applies(
        offence_date="2023-01-01",
        fir_date="2023-01-02",
        proceeding_stage="investigation",
        proceeding_started_on="2023-01-02",
        sections=["ipc:411"],
        mappings={"ipc:411": [{"id": "bns:305", "verified": False}]},
    )
    assert out["converted_sections"][0]["verified"] is False


def test_every_reasoning_row_has_provision() -> None:
    out = which_code_applies(
        offence_date="2024-07-01",
        fir_date="2024-07-02",
        proceeding_stage="fir",
        proceeding_started_on="2024-07-02",
        sections=[],
    )
    assert out["reasoning"]
    for row in out["reasoning"]:
        assert row["provision"]
        assert row["explanation"]


def test_ni_act_identity_when_no_map() -> None:
    out = which_code_applies(
        offence_date="2024-08-01",
        fir_date="2024-08-02",
        proceeding_stage="trial",
        proceeding_started_on="2024-08-02",
        sections=["ni_act:138"],
        mappings=None,
    )
    assert out["converted_sections"][0]["to"][0]["id"] == "ni_act:138"
    assert out["converted_sections"][0]["verified"] is True


def test_bsa_170_cited_for_pending_matter() -> None:
    out = which_code_applies(
        offence_date="2023-05-01",
        fir_date="2023-05-02",
        proceeding_stage="trial",
        proceeding_started_on="2023-12-01",
        sections=[],
    )
    assert any(r["rule"] == "bsa_170_pending" for r in out["reasoning"])


def test_bsa_12_cited_for_new_proceeding() -> None:
    out = which_code_applies(
        offence_date="2024-08-01",
        fir_date="2024-08-02",
        proceeding_stage="investigation",
        proceeding_started_on="2024-08-02",
        sections=[],
    )
    assert any(r["rule"] == "bsa_applies_to_proceedings" for r in out["reasoning"])


def test_offence_on_commencement_day_is_bns() -> None:
    out = which_code_applies(
        offence_date="2024-07-01",
        fir_date="2024-07-01",
        proceeding_stage="fir",
        proceeding_started_on="2024-07-01",
        sections=["bns:103"],
        mappings={"bns:103": [{"id": "ipc:302", "verified": True}]},
    )
    assert out["substantive_law"] == "bns"
    assert out["procedural_law"] == "bnss"


def test_closed_pre_commencement_fir_not_treated_as_pending() -> None:
    out = which_code_applies(
        offence_date="2023-01-01",
        fir_date="2023-01-02",
        proceeding_stage="closed",
        proceeding_started_on=None,
        sections=[],
    )
    assert out["procedural_law"] == "unknown" or out["procedural_law"] == "bnss"


def test_crpc_438_dual_citation_text() -> None:
    out = which_code_applies(
        offence_date="2023-01-01",
        fir_date="2024-08-01",
        proceeding_stage="bail",
        proceeding_started_on="2024-08-01",
        sections=["crpc:438"],
        mappings={"crpc:438": [{"id": "bnss:482", "verified": True}]},
    )
    assert "Section 438 Cr.P.C. (now Section 482 BNSS, 2023)" in out["dual_citation_text"]


def test_at_least_fifteen_scenario_functions() -> None:
    names = [n for n in globals() if n.startswith("test_")]
    assert len(names) >= 15
