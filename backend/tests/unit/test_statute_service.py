"""Unit tests for statute alias resolution, bidirectional mapping, and search ranking."""

from __future__ import annotations

from datetime import date

import pytest
from app.models.statute import Act, Provision, SectionMapping
from app.services.statutes.statute_service import StatuteService, normalize_act, normalize_number
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.parametrize(
    ("alias", "slug"),
    [
        ("Constitution", "constitution"),
        ("constitution-of-india", "constitution"),
        ("IPC", "ipc"),
        ("Cr.P.C.", "crpc"),
        ("BNSS", "bnss"),
        ("Indian Penal Code", "ipc"),
        ("N.I. Act", "ni_act"),
        ("Bharatiya Nyaya Sanhita", "bns"),
    ],
)
def test_act_aliases(alias: str, slug: str) -> None:
    assert normalize_act(alias) == slug


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("302", "302"),
        ("498-A", "498a"),
        ("498A", "498a"),
        ("303 (2)", "303(2)"),
        ("Art. 21", "21"),
        ("Section 438", "438"),
    ],
)
def test_number_normalization(raw: str, expected: str) -> None:
    assert normalize_number(raw) == expected


async def _seed_fixture(db: AsyncSession) -> None:
    db.add_all(
        [
            Act(
                id="constitution",
                short_name="Constitution",
                title="The Constitution of India",
                year=1950,
                in_force_from=date(1950, 1, 26),
            ),
            Act(
                id="bns",
                short_name="BNS",
                title="The Bharatiya Nyaya Sanhita, 2023",
                year=2023,
                in_force_from=date(2024, 7, 1),
            ),
            Act(
                id="ipc",
                short_name="IPC",
                title="The Indian Penal Code, 1860",
                year=1860,
                repealed_by="bns",
            ),
        ]
    )
    await db.flush()
    db.add_all(
        [
            Provision(
                act_id="constitution",
                kind="article",
                number="21",
                heading="Protection of life and personal liberty.",
                text="No person shall be deprived of his life or personal liberty except according to procedure established by law.",
            ),
            Provision(
                act_id="ipc",
                kind="section",
                number="302",
                heading="Punishment for murder",
                text="Whoever commits murder shall be punished with death, or imprisonment for life, and shall also be liable to fine.",
            ),
            Provision(
                act_id="bns",
                kind="section",
                number="103",
                heading="Punishment for murder.",
                text="(1) Whoever commits murder shall be punished with death or imprisonment for life, and shall also be liable to fine.",
            ),
            Provision(
                act_id="ipc",
                kind="section",
                number="379",
                heading="Punishment for theft",
                text="Whoever commits theft shall be punished with imprisonment...",
            ),
            Provision(
                act_id="bns",
                kind="section",
                number="303",
                heading="Theft.",
                text="(1) Whoever... (2) Whoever commits theft shall be punished...",
            ),
            SectionMapping(
                from_act="ipc",
                from_number="302",
                to_act="bns",
                to_number="103",
                note="Punishment for murder.",
                source="NCRB Sankalan",
                verified=True,
            ),
            SectionMapping(
                from_act="bns",
                from_number="103",
                to_act="ipc",
                to_number="302",
                note="Punishment for murder.",
                source="NCRB Sankalan",
                verified=True,
            ),
            SectionMapping(
                from_act="ipc",
                from_number="379",
                to_act="bns",
                to_number="303(2)",
                note="Punishment for theft is BNS 303(2).",
                source="NCRB Sankalan",
                verified=True,
            ),
        ]
    )
    await db.commit()


@pytest.mark.asyncio
async def test_get_provision_alias_and_mappings(db_session: AsyncSession) -> None:
    await _seed_fixture(db_session)
    service = StatuteService(db_session)
    item = await service.get_provision("Constitution", "21")
    assert item is not None
    assert item.act_id == "constitution"
    assert item.number == "21"
    assert "procedure established by law" in item.text.lower()

    murder = await service.get_provision("IPC", "302")
    assert murder is not None
    assert any(m.to_act == "bns" and m.to_number == "103" and m.verified for m in murder.mappings)

    reverse = await service.get_provision("BNS", "103")
    assert reverse is not None
    assert any(m.to_act == "ipc" and m.to_number == "302" for m in reverse.mappings)


@pytest.mark.asyncio
async def test_map_section_both_directions(db_session: AsyncSession) -> None:
    await _seed_fixture(db_session)
    service = StatuteService(db_session)
    forward = await service.map_section("ipc", "302")
    assert forward["from"]["act"] == "ipc"
    assert any(t["act"] == "bns" and t["number"] == "103" for t in forward["to"])
    assert forward["verified"] is True

    backward = await service.map_section("bns", "103")
    assert any(t["act"] == "ipc" and t["number"] == "302" for t in backward["to"])

    theft = await service.map_section("ipc", "379")
    assert any(t["number"] == "303(2)" for t in theft["to"])


@pytest.mark.asyncio
async def test_search_ranks_heading_matches_first(db_session: AsyncSession) -> None:
    await _seed_fixture(db_session)
    service = StatuteService(db_session)
    results = await service.search("murder", limit=10)
    assert results
    assert results[0].heading.lower().startswith("punishment for murder")
    # Heading hits precede a body-only hit (theft body does not contain murder).
    headings = [r.heading.lower() for r in results]
    assert all("murder" in h or "murder" in r.text.lower() for r, h in zip(results, headings, strict=True))
