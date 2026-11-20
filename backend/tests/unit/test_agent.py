"""JurisConsult agent: tool loop + citation verification (scripted LLM, fake Kanoon, no network)."""

from __future__ import annotations

import json

import pytest

from app.services.agent import run_jurisconsult_agent
from app.services.ai.base import AIProvider, AIRequest, AIResponse, ToolCall
from tests.fakes import FakeKanoon


class ScriptedLLM(AIProvider):
    """Returns queued responses in order; records requests."""

    def __init__(self, script: list[AIResponse]) -> None:
        self.script = list(script)
        self.requests: list[AIRequest] = []

    @property
    def provider_name(self) -> str:
        return "scripted"

    async def generate(self, request: AIRequest) -> AIResponse:
        self.requests.append(request)
        return self.script.pop(0)

    async def health_check(self) -> bool:
        return True


def _tool(name: str, args: dict) -> AIResponse:
    return AIResponse(content="", model="m", provider="scripted", tool_calls=[ToolCall(id=f"c-{name}", name=name, arguments=json.dumps(args))])


def _text(text: str) -> AIResponse:
    return AIResponse(content=text, model="m", provider="scripted")


REAL = "**Arnesh Kumar vs State Of Bihar** (Supreme Court of India, 2014) restricts automatic arrests in 498A cases."
FAKE = " See also **Imaginary Person vs Union Of India** (2099)."


@pytest.fixture
def kanoon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.search.kanoon_service.IndianKanoonService", FakeKanoon)


def _use(monkeypatch: pytest.MonkeyPatch, llm: ScriptedLLM) -> None:
    monkeypatch.setattr("app.services.agent.jurisconsult_agent.create_ai_provider", lambda *a, **k: llm)


@pytest.mark.asyncio
async def test_agent_uses_tools_and_flags_invented_case(monkeypatch, kanoon, db_session) -> None:
    llm = ScriptedLLM([
        _tool("search_case_law", {"query": "anticipatory bail 498A"}),
        _text(REAL + FAKE),          # draft cites one retrieved + one invented case
        _text(REAL + FAKE),          # revision round: model keeps the invented case
    ])
    _use(monkeypatch, llm)
    out = await run_jurisconsult_agent("Can I get anticipatory bail in a 498A case?", [], db_session)

    tools_used = [t["tool"] for t in out["trace"]]
    assert tools_used[0] == "search_case_law" and "verify" in tools_used
    assert [c["title"][:12] for c in out["citations"]] == ["Arnesh Kumar"]
    assert out["unverifiedCitations"] == ["Imaginary Person vs Union Of India"]
    assert "Not verified by VerdictIQ" in out["answer"]
    # the tool result was fed back to the model as a tool message
    assert any(m.role == "tool" for m in llm.requests[1].messages)


@pytest.mark.asyncio
async def test_agent_revision_removes_invented_case(monkeypatch, kanoon, db_session) -> None:
    llm = ScriptedLLM([_tool("search_case_law", {"query": "498A bail"}), _text(REAL + FAKE), _text(REAL)])
    _use(monkeypatch, llm)
    out = await run_jurisconsult_agent("498A anticipatory bail?", [], db_session)
    assert out["unverifiedCitations"] == [] and "Not verified" not in out["answer"]
    assert out["citations"][0]["verified"] is True


@pytest.mark.asyncio
async def test_circuit_breaker_stops_calling_dead_service(monkeypatch, db_session) -> None:
    calls = {"n": 0}

    class DownKanoon(FakeKanoon):
        async def search(self, query: str, pagenum: int = 0, **filters):
            calls["n"] += 1
            raise TimeoutError("kanoon down")

    monkeypatch.setattr("app.services.search.kanoon_service.IndianKanoonService", DownKanoon)
    llm = ScriptedLLM([_tool("search_case_law", {"query": f"q{i}"}) for i in range(4)] + [_text("Case-law search is unavailable right now.")])
    _use(monkeypatch, llm)
    out = await run_jurisconsult_agent("498A bail precedents?", [], db_session)
    assert calls["n"] == 2  # third and later calls short-circuit
    assert out["citations"] == [] and "unavailable" in out["answer"]


@pytest.mark.asyncio
async def test_printed_tool_markup_is_not_returned_as_answer(monkeypatch, kanoon, db_session) -> None:
    markup = "<tool_call>\n<function=search_case_law>\n<parameter=query>498A</parameter>\n</function>\n</tool_call>"
    llm = ScriptedLLM([_text(markup), _text(REAL), _text(REAL)])  # 3rd = verification round (no tool retrieved it)
    _use(monkeypatch, llm)
    out = await run_jurisconsult_agent("498A bail?", [], db_session)
    assert "<tool_call>" not in out["answer"] and out["answer"].startswith("**Arnesh Kumar")


@pytest.mark.asyncio
async def test_greeting_needs_no_tools(monkeypatch, kanoon, db_session) -> None:
    llm = ScriptedLLM([_text("Hello! How can I help with your legal research?")])
    _use(monkeypatch, llm)
    out = await run_jurisconsult_agent("hi", [{"role": "user", "content": "hi"}], db_session)
    assert out["trace"] == [] and out["citations"] == [] and out["answer"].startswith("Hello")
    # duplicated current message in history is dropped
    assert sum(1 for m in llm.requests[0].messages if m.role == "user") == 1


@pytest.mark.asyncio
async def test_named_case_is_looked_up_by_title(monkeypatch, db_session) -> None:
    """A case named in the query must be searched by title on Kanoon, not only by full text
    (full-text search returns the judgments that cite it)."""
    from app.services.agent.tools import Evidence, ToolRunner

    queries: list[str] = []

    class RecordingKanoon(FakeKanoon):
        async def search(self, query: str, pagenum: int = 0, **filters):  # type: ignore[override]
            queries.append(query)
            return await super().search(query, pagenum)

    monkeypatch.setattr("app.services.search.kanoon_service.IndianKanoonService", RecordingKanoon)
    runner = ToolRunner(db_session, None, Evidence(), "q")
    out = json.loads(await runner.run("search_case_law", {"query": "Arnesh Kumar v. State of Bihar arrest guidelines"}))
    assert queries[0] == "title: Arnesh Kumar State of Bihar"
    ids = [r["id"] for r in out["results"]]
    assert ids.count("111") == 1  # de-duplicated across the title and full-text searches
