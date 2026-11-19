"""Integration tests for GET /api/statutes/* (offline statute DB)."""

from __future__ import annotations

from datetime import date

import pytest
from app.models.statute import Act, Provision, SectionMapping
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


async def seed_statutes(db: AsyncSession) -> None:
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
                url="https://www.indiacode.nic.in/",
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
                number="302",
                heading="Punishment for murder",
                text="Whoever commits murder shall be punished with death, or imprisonment for life, and shall also be liable to fine.",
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
        ]
    )
    await db.commit()


@pytest.mark.asyncio
async def test_get_constitution_article_21(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/constitution/21")
    assert response.status_code == 200
    data = response.json()
    assert data["act_id"] == "constitution"
    assert data["number"] == "21"
    assert "life and personal liberty" in data["heading"].lower()
    assert "procedure established by law" in data["text"].lower()


@pytest.mark.asyncio
async def test_get_bns_103_via_alias(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/BNS/103")
    assert response.status_code == 200
    data = response.json()
    assert data["act_id"] == "bns"
    assert data["number"] == "103"
    assert any(m["from_act"] == "bns" and m["to_act"] == "ipc" and m["to_number"] == "302" for m in data["mappings"])


@pytest.mark.asyncio
async def test_map_ipc_302_to_bns_103(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/map", params={"act": "ipc", "number": "302"})
    assert response.status_code == 200
    data = response.json()
    assert data["from"]["act"] == "ipc"
    assert data["from"]["number"] == "302"
    assert any(t["act"] == "bns" and t["number"] == "103" for t in data["to"])
    assert data["verified"] is True


@pytest.mark.asyncio
async def test_unknown_provision_404(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/ipc/99999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_search_endpoint(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/search", params={"q": "personal liberty"})
    assert response.status_code == 200
    data = response.json()
    assert data["count"] >= 1
    assert any(r["number"] == "21" for r in data["results"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "act_id", "number"),
    [
        ("article 21", "constitution", "21"),
        ("Art. 21", "constitution", "21"),
        ("Section 302 IPC", "ipc", "302"),
        ("302 IPC", "ipc", "302"),
        ("s. 302 of the Indian Penal Code", "ipc", "302"),
        ("BNS 103", "bns", "103"),
        ("bns section 103(1)", "bns", "103"),
    ],
)
async def test_search_puts_exact_reference_first(
    client: AsyncClient, db_session: AsyncSession, query: str, act_id: str, number: str
) -> None:
    await seed_statutes(db_session)
    response = await client.get("/api/statutes/search", params={"q": query})
    assert response.status_code == 200
    first = response.json()["results"][0]
    assert (first["act_id"], first["number"]) == (act_id, number)


@pytest.mark.asyncio
async def test_statute_reads_are_publicly_cacheable_but_errors_are_not(client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_statutes(db_session)
    ok = await client.get("/api/statutes/constitution/21")
    assert "public" in ok.headers.get("cache-control", "")
    missing = await client.get("/api/statutes/constitution/9999")
    assert missing.status_code == 404
    assert "public" not in missing.headers.get("cache-control", "")
