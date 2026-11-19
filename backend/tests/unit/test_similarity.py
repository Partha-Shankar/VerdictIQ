"""Unit tests for the explainable (measured) precedent similarity scoring."""

from app.services.scoring import PrecedentText, extract_provisions, score_precedents

FACTS = (
    "The applicant apprehends arrest in an FIR under Section 498A IPC and Section 4 of the Dowry Prohibition Act "
    "lodged by his wife after matrimonial discord. He seeks anticipatory bail under Section 438 CrPC."
)


def test_extract_provisions_variants() -> None:
    got = extract_provisions("u/s 498A IPC, Sections 323 and 506 of the Indian Penal Code, Section 438 Cr.P.C., Article 21")
    assert {"ipc:498a", "ipc:323", "ipc:506", "crpc:438", "constitution:21"} <= got
    assert "bnss:482" in extract_provisions("Section 482 BNSS")


def test_relevant_precedent_outscores_unrelated() -> None:
    relevant = PrecedentText(
        id="a", title="Arnesh Kumar vs State of Bihar",
        body="Anticipatory bail sought; arrest in Section 498A IPC matrimonial cruelty case; dowry.",
        holding="Police must not arrest automatically in Section 498A IPC cases; anticipatory bail considerations.",
    )
    unrelated = PrecedentText(id="b", title="Tax Co vs Commissioner", body="Reopening of income tax assessment.", holding="Notice quashed.")
    r1, r2 = score_precedents(FACTS, "anticipatory bail 498A", ["Section 438 CrPC"], [relevant, unrelated])
    assert r1.composite > r2.composite
    assert r1.scores["statutory"] and r1.scores["statutory"] > 0
    assert r1.scores["procedural"] == 1.0
    assert "ipc:498a" in r1.evidence["sharedProvisions"]


def test_unmeasurable_dimensions_are_none_not_invented() -> None:
    (r,) = score_precedents(FACTS, "", [], [PrecedentText(id="x", title="Some case", body="general discussion", holding="")])
    assert r.scores["statutory"] is None  # precedent text cites no provisions → cannot measure
    assert 0.0 <= r.composite <= 100.0


def test_scored_text_never_includes_the_models_why_it_matches() -> None:
    """'why_it_matches' paraphrases the user's facts; scoring against it would inflate similarity."""
    from types import SimpleNamespace

    from app.services.legal_intel_service import precedent_text

    j = SimpleNamespace(
        id="j1", title="A v. B", court="Supreme Court of India",
        ai_summary="The Court considered a commercial lease.", why_it_matches="ECHO OF THE USER FACTS",
        important_paragraphs_json='[{"text": "The lease was terminated."}]', legal_issues_json='["termination"]',
    )
    pt = precedent_text(j)  # type: ignore[arg-type]
    assert "ECHO OF THE USER FACTS" not in pt.body
    assert "ECHO OF THE USER FACTS" not in pt.holding
