"""Shape and coverage of the committed Constitution of India seed data.

Source: Legislative Department PDF "The Constitution of India [As on 1st May, 2024]"
(see backend/data/statutes/SOURCES.md). No database or network needed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

DATA = (
    Path(__file__).resolve().parents[2] / "data" / "statutes" / "provisions" / "constitution.json"
)


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    return json.loads(DATA.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def by_number(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {r["number"]: r for r in rows}


def test_covers_the_whole_constitution(
    rows: list[dict[str, str]], by_number: dict[str, dict[str, str]]
) -> None:
    articles = [r for r in rows if r["number"] != "preamble"]
    assert len(articles) >= 390
    for number in ("preamble", "1", "14", "19", "21", "21a", "32", "226", "300a", "368", "395"):
        assert number in by_number, number
    # Lettered articles inserted by later amendments.
    for number in ("31a", "39a", "51a", "239aa", "243zt", "338a", "342a", "371a", "371j", "394a"):
        assert number in by_number, number


def test_rows_use_the_provision_shape_and_canonical_numbers(rows: list[dict[str, str]]) -> None:
    numbers = [r["number"] for r in rows]
    assert len(numbers) == len(set(numbers)), "duplicate article numbers"
    for r in rows:
        assert set(r) == {"number", "kind", "heading", "text", "url"}
        assert r["kind"] == "article"
        assert re.fullmatch(r"preamble|\d{1,3}[a-z]{0,2}", r["number"]), r["number"]
        assert r["heading"].strip(), r["number"]
        assert r["text"].strip(), r["number"]


def test_spot_check_official_wording(by_number: dict[str, dict[str, str]]) -> None:
    assert by_number["14"]["heading"] == "Equality before law"
    assert by_number["14"]["text"].startswith(
        "The State shall not deny to any person equality before the law or the equal "
        "protection of the laws"
    )
    assert by_number["21"]["text"] == (
        "No person shall be deprived of his life or personal liberty except according to procedure "
        "established by law."
    )
    assert (
        "free and compulsory education to all children of the age of six to fourteen years"
        in by_number["21a"]["text"]
    )
    assert (
        by_number["300a"]["text"]
        == "No person shall be deprived of his property save by authority of law."
    )
    assert (
        "habeas corpus, mandamus, prohibition, quo warranto and certiorari"
        in by_number["32"]["text"]
    )
    assert by_number["226"]["heading"] == "Power of High Courts to issue certain writs"
    assert by_number["368"]["text"].startswith(
        "(1) Notwithstanding anything in this Constitution, Parliament may"
    )
    assert "(a) to freedom of speech and expression;" in by_number["19"]["text"]


def test_omitted_articles_are_marked_not_invented(by_number: dict[str, dict[str, str]]) -> None:
    for number in ("2a", "31", "32a", "238", "379"):
        assert by_number[number]["text"].startswith("Omitted"), number


def test_no_footnote_or_page_furniture_left_in_text(rows: list[dict[str, str]]) -> None:
    for r in rows:
        assert "THE CONSTITUTION OF" not in r["text"], r["number"]
        assert "[" not in r["text"] and "]" not in r["text"], r["number"]
        assert not re.search(r"[a-z]\d{1,2}[a-z]", r["text"]), r["number"]
