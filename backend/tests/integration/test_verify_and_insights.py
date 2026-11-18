"""Citation verifier + research insights (fake index, fake Kanoon, fake LLM; no network)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import Judgment, ResearchSession
from app.models.statute import Act, Provision
from app.services.search import case_index_service as cis
from tests.fakes import FakeKanoon

DRAFT = (
    "The applicant relies on Arnesh Kumar v. State of Bihar (2014) 8 SCC 273, where the Court held that "
    "\"police officers shall not automatically arrest the accused when a case under Section 498A IPC is registered\".\n\n"
    "Reliance is also placed on Imaginary Person v. Union of India (2099) 1 SCC 1.\n\n"
    "The application is filed under Section 438 CrPC. Section 999 IPC is also invoked."
)


class FakeIndex:
    def is_configured(self) -> bool:
        return True

    async def search(self, query: str, limit_cases: int = 8, year_from=None):
        if "arnesh" not in query.lower() and "bail" not in query.lower():
            return []
        return [cis.CaseHit(
            case_id="SC-2014-1", title="ARNESH KUMAR versus STATE OF BIHAR", court="Supreme Court of India",
            decision_date="2014-07-02", citation="(2014) 8 SCC 273", judges=[], disposal="allowed",
            provisions=["ipc:498a"], precedents_cited=[], rrf_score=1.0,
            passages=[cis.CasePassage("ratio", "Our endeavour is to ensure that police officers shall not automatically arrest the accused when a case under Section 498A IPC is registered.")],
        )]

    async def fetch_case_passages(self, case_id: str):
        return (await self.search("arnesh"))[0].passages

    def embed_dense(self, texts):
        return None


@pytest.fixture
def fake_sources(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession):
    monkeypatch.setattr(cis, "case_index_service", FakeIndex())
    monkeypatch.setattr("app.services.search.kanoon_service.IndianKanoonService", FakeKanoon)


@pytest.fixture
async def crpc(db_session: AsyncSession) -> None:
    db_session.add_all([
        Act(id="crpc", short_name="CrPC", title="Code of Criminal Procedure, 1973", year=1973),
        Act(id="ipc", short_name="IPC", title="Indian Penal Code, 1860", year=1860),
        Provision(act_id="crpc", kind="section", number="438", heading="Direction for grant of bail to person apprehending arrest", text="..."),
        Provision(act_id="ipc", kind="section", number="498a", heading="Husband or relative of husband subjecting her to cruelty", text="..."),
    ])
    await db_session.commit()


@pytest.mark.asyncio
async def test_verifier_flags_invented_case_bad_section_and_checks_quote(client: AsyncClient, auth_headers: dict, fake_sources, crpc) -> None:
    res = await client.post("/api/verify/citations", json={"text": DRAFT}, headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    by_name = {c["name"]: c for c in body["cases"]}
    arnesh = next(c for n, c in by_name.items() if n.startswith("Arnesh Kumar"))
    assert arnesh["status"] == "verified" and arnesh["reporter_citation"] == "(2014) 8 SCC 273"
    assert arnesh["quotes"] and arnesh["quotes"][0]["status"] == "found"
    imaginary = next(c for n, c in by_name.items() if n.startswith("Imaginary"))
    assert imaginary["status"] == "not_found"
    statutes = {s["reference"]: s["status"] for s in body["statutes"]}
    assert statutes["crpc:438"] == "valid" and statutes["ipc:999"] == "not_found"
    assert body["summary"]["casesNotFound"] == 1 and body["summary"]["statutesNotFound"] == 1


@pytest.mark.asyncio
async def test_compare_and_network(client: AsyncClient, auth_headers: dict, db_session: AsyncSession, test_user, fake_sources, monkeypatch) -> None:
    async def meta(case_id: str):
        return {"precedents_cited": ["Joginder Kumar v. State of UP (1994) 4 SCC 260", "Lalita Kumari v. Govt of UP"]}

    monkeypatch.setattr(cis, "fetch_case_meta", meta)
    s = ResearchSession(user_id=test_user.id, title="t", status="complete", case_facts="498A anticipatory bail facts " * 3)
    db_session.add(s)
    await db_session.flush()
    for i in range(2):
        db_session.add(Judgment(session_id=s.id, kanoon_id=f"sc:X{i}", title=f"Case {i} versus State", court="Supreme Court of India",
                                citation="", decision_date="2020-01-01", indian_kanoon_url="", similarity_score=50.0 + i))
    await db_session.commit()
    detail = (await client.get(f"/api/research/{s.id}", headers=auth_headers)).json()
    ids = [j["id"] for j in detail["judgments"]]

    net = (await client.get(f"/api/research/{s.id}/citation-network", headers=auth_headers)).json()
    assert {"authority": "Joginder Kumar v. State of UP (1994) 4 SCC 260", "citedBy": 2} in net["commonAuthorities"]

    cmp_res = await client.post(f"/api/research/{s.id}/compare", json={"judgmentIds": ids}, headers=auth_headers)
    assert cmp_res.status_code == 200 and len(cmp_res.json()["columns"]) == 2
    bad = await client.post(f"/api/research/{s.id}/compare", json={"judgmentIds": ids[:1]}, headers=auth_headers)
    assert bad.status_code == 422
