"""JurisConsult and statute routes are grounded in the VerdictIQ statute DB (IndiaCode removed)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.statute import Act, Provision, SectionMapping
from tests.fakes import FakeLLM

CRPC_438 = "Where any person has reason to believe that he may be arrested on accusation of having committed a non-bailable offence, he may apply to the High Court or the Court of Session for a direction under this section."


@pytest.fixture
async def statutes(db_session: AsyncSession) -> None:
    db_session.add_all([
        Act(id="crpc", short_name="CrPC", title="Code of Criminal Procedure, 1973", year=1973),
        Act(id="bnss", short_name="BNSS", title="Bharatiya Nagarik Suraksha Sanhita, 2023", year=2023),
        Provision(act_id="crpc", kind="section", number="438", heading="Direction for grant of bail to person apprehending arrest", text=CRPC_438),
        Provision(act_id="bnss", kind="section", number="482", heading="Direction for grant of bail to person apprehending arrest", text="Where any person has reason to believe..."),
        SectionMapping(from_act="crpc", from_number="438", to_act="bnss", to_number="482", source="NCRB", verified=True),
    ])
    await db_session.commit()


@pytest.mark.asyncio
async def test_jurisconsult_grounds_cited_section(client: AsyncClient, auth_headers: dict, statutes: None, fake_llm: FakeLLM) -> None:
    res = await client.post("/api/chat", json={"message": "What does Section 438 CrPC provide?"}, headers=auth_headers)
    assert res.status_code == 200
    cards = res.json()["statutoryProvisions"]
    assert cards and cards[0]["number"] == "438" and "apprehending arrest" in cards[0]["heading"]
    req = fake_llm.requests[-1]
    system_prompt = (req.system_prompt or "") + " ".join(m.content or "" for m in req.messages if m.role == "system")
    assert "reason to believe that he may be arrested" in system_prompt  # official text given to the model
    assert "BNSS 482" in system_prompt  # verified correspondence given to the model


@pytest.mark.asyncio
async def test_statute_route_uses_db(client: AsyncClient, auth_headers: dict, statutes: None) -> None:
    res = await client.get("/api/chat/statute/crpc/section/438", headers=auth_headers)
    assert res.status_code == 200 and res.json()["heading"].startswith("Direction for grant of bail")
    assert (await client.get("/api/chat/statute/crpc/section/999", headers=auth_headers)).status_code == 404


@pytest.mark.asyncio
async def test_new_code_provision_lists_old_code_counterpart(client: AsyncClient, auth_headers: dict, statutes: None) -> None:
    res = await client.get("/api/statutes/bnss/482", headers=auth_headers)
    assert res.status_code == 200
    maps = res.json()["mappings"]
    assert maps and all(m["to_act"] != "bnss" for m in maps) and maps[0]["to_act"] == "crpc" and maps[0]["to_number"] == "438"


@pytest.mark.asyncio
async def test_transition_endpoint_converts_and_grounds(client: AsyncClient, auth_headers: dict, statutes: None) -> None:
    res = await client.post(
        "/api/statutes/transition",
        json={"offence_date": "2023-05-01", "fir_date": "2024-08-01", "proceeding_stage": "anticipatory_bail", "sections": ["438 CrPC"]},
        headers=auth_headers,
    )
    body = res.json()
    assert res.status_code == 200 and body["substantive_law"].startswith("IPC") and body["procedural_law"].startswith("BNSS")
    assert body["converted_sections"][0]["to"] == ["BNSS 482"]
    assert "Section 438 CrPC (now Section 482 BNSS)" in body["dual_citation_text"]
    assert body["warnings"]


@pytest.mark.asyncio
async def test_dual_citation_helper(db_session: AsyncSession, statutes: None) -> None:
    from app.services.statutes.dual_citation import dual_cite

    out = await dual_cite(["Section 438 CrPC", "Section 482 BNSS", "Section 438 CrPC / 482 BNSS", "Article 21"], db_session)
    assert out[0] == "Section 438 CrPC (now Section 482 BNSS)"
    assert out[1] == "Section 482 BNSS (formerly Section 438 CrPC)"
    assert out[2] == "Section 438 CrPC / 482 BNSS"  # already dual — untouched
    assert out[3] == "Article 21"
