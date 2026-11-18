"""Rule-table tests for the BNS/BNSS/BSA transition engine (commencement 1 July 2024)."""

from datetime import date

import pytest

from app.services.statutes.transition_engine import decide

CASES = [
    # offence, fir, stage, started, substantive, procedural, evidence, expect_warning
    (date(2023, 5, 1), date(2023, 5, 3), "trial", None, "IPC", "CrPC", "Indian Evidence Act", False),
    (date(2023, 5, 1), date(2023, 5, 3), "bail", None, "IPC", "CrPC", "Indian Evidence Act", True),
    (date(2023, 5, 1), date(2024, 8, 1), "investigation", None, "IPC", "BNSS", "BSA", True),
    (date(2024, 9, 1), date(2024, 9, 2), "trial", None, "BNS", "BNSS", "BSA", False),
    (date(2024, 7, 1), None, "anticipatory_bail", None, "BNS", "BNSS", "BSA", False),
    (date(2024, 6, 30), None, "anticipatory_bail", None, "IPC", "BNSS", "BSA", True),
    (date(2022, 1, 1), date(2022, 1, 5), "appeal", date(2024, 2, 1), "IPC", "CrPC", "Indian Evidence Act", False),
    (date(2022, 1, 1), date(2022, 1, 5), "appeal", date(2024, 10, 1), "IPC", "BNSS", "BSA", True),
]


@pytest.mark.parametrize("offence,fir,stage,started,subst,proc,evid,warn", CASES)
def test_rule_table(offence, fir, stage, started, subst, proc, evid, warn) -> None:
    r = decide(offence, fir, stage, started)
    assert r.substantive_law.startswith(subst)
    assert r.procedural_law.startswith(proc)
    assert r.evidence_law.startswith(evid)
    assert bool(r.warnings) is warn
    assert all(step["provision"] for step in r.reasoning)  # every conclusion cites its basis


def test_bad_dates_are_flagged() -> None:
    r = decide(date(2024, 9, 1), date(2024, 8, 1), "trial", None)
    assert any("earlier than the offence date" in w for w in r.warnings)
