"""Tests for the resumable parquet -> Qdrant upload (C-10). No network: Qdrant runs in `:memory:` mode
and a deterministic fake embedder replaces the ONNX models."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from verdictiq_indexer.chunk import make_point_id
from verdictiq_indexer.embed import DENSE_DIM, HybridEmbeddings, SparseVectorData
from verdictiq_indexer.parquet_upsert import (
    CheckpointMismatchError,
    ParquetCaseSource,
    UpsertCheckpoint,
    case_from_row,
    is_transient_error,
    load_checkpoint,
    plan_batches,
    prepare_case_records,
    redact,
    resolve_start,
    save_checkpoint,
    sections_from_row,
    unique_case_positions,
    upsert_from_parquet,
    with_retries,
)
from verdictiq_indexer.segment import segment_judgment
from verdictiq_indexer.upsert import (
    COLLECTION_NAME,
    REQUIRED_PAYLOAD_KEYS,
    ensure_collection,
    get_qdrant_client,
)

# ---------------------------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------------------------


def _judgment(n: int, topic: str) -> str:
    facts = (
        f"1. The brief facts of the case giving rise to appeal number {n} are that an FIR was registered "
        f"against the appellant concerning {topic}. The appellant approached the High Court under Section 438 CrPC. "
    ) * 12
    args = (
        "2. Learned counsel appearing for the appellant submitted that the ingredients of Section 498A IPC "
        "are not made out on the face of the complaint. "
    ) * 6
    analysis = "3. A bare perusal of Section 41 CrPC and the decided cases shows the safeguards against arrest. " * 8
    ratio = (
        f"4. We are of the considered view that in case {n} the High Court erred in refusing protection, "
        "and we hold that arrest is not a matter of routine. "
    ) * 10
    ruling = "5. In the result, the appeal is allowed. Pending application(s), if any, shall stand disposed of."
    return (
        "The Judgment of the Court was delivered by\nA.B. JUSTICE, J.\n\n"
        + "\n\n".join([facts, args, analysis, ratio, ruling])
    )


def _row(case_id: str, year: int, full_text: str, **roles: str) -> dict:
    row = {
        "case_id": case_id,
        "title": f"PETITIONER {case_id} versus STATE",
        "petitioner": f"PETITIONER {case_id}",
        "respondent": "STATE",
        "court": "Supreme Court of India",
        "decision_date": f"{year}-01-15",
        "year": year,
        "citation": f"[{year}] 1 S.C.R. 1",
        "judges": ["A.B. JUSTICE", "C.D. JUSTICE"],
        "bench_size": 2,
        "disposal": "allowed",
        "provisions": ["ipc:498a", "crpc:438"],
        "precedents_cited": ["(2014) 8 SCC 273"],
        "source_url": f"https://example.invalid/{case_id}.pdf",
        "dataset_version": "dattam-sc-v1",
        "headnote_text": f"Criminal law - anticipatory bail - case {case_id}.",
        "facts_text": "",
        "issues_text": "",
        "arguments_text": "",
        "analysis_text": "",
        "ratio_text": "",
        "ruling_text": "",
        "other_text": "",
        "full_text": full_text,
    }
    row.update({f"{k}_text": v for k, v in roles.items()})
    return row


@pytest.fixture()
def cases_parquet(tmp_path: Path) -> Path:
    rows = [
        _row("2020_INSC_1", 2020, _judgment(1, "dowry harassment")),
        _row("2020_INSC_2", 2020, _judgment(2, "cheque dishonour")),
        _row("2020_INSC_1", 2021, _judgment(99, "duplicate row of case 1")),  # duplicate case_id (dated 2021-01-15)
        _row("2021_INSC_3", 2021, _judgment(3, "land acquisition")),
        # No full_text: sections must come from the per-role columns.
        _row(
            "2021_INSC_4",
            2021,
            "",
            facts="The appellant was dismissed from service without an inquiry. " * 10,
            ratio="We hold that the dismissal without inquiry violates Article 311. " * 10,
        ),
        _row("2021_INSC_5", 2021, _judgment(5, "motor accident compensation")),
    ]
    path = tmp_path / "cases.parquet"
    pq.write_table(pa.Table.from_pylist(rows), path)
    return path


class FakeEmbedder:
    """Deterministic stand-in for HybridEmbedder (no model download)."""

    def __init__(self) -> None:
        self.calls: list[int] = []

    def embed_hybrid(self, texts, dense_batch_size=16, sparse_batch_size=64, show_progress=False):
        self.calls.append(len(texts))
        dense, sparse = [], []
        for t in texts:
            seed = int(hashlib.sha256(t.encode("utf-8")).hexdigest()[:8], 16)
            v = np.random.default_rng(seed).normal(size=DENSE_DIM).astype(np.float32)
            dense.append((v / np.linalg.norm(v)).tolist())
            counts: dict[int, float] = {}
            for tok in t.lower().split()[:200]:
                idx = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:6], 16)
                counts[idx] = counts.get(idx, 0.0) + 1.0
            idxs = sorted(counts)
            sparse.append(SparseVectorData(indices=idxs, values=[counts[i] for i in idxs]))
        return HybridEmbeddings(dense=dense, sparse=sparse)


@pytest.fixture()
def memory_client():
    client = get_qdrant_client(mode="memory")
    ensure_collection(client, collection_name=COLLECTION_NAME)
    yield client
    client.close()


def _all_points(client) -> dict[str, dict]:
    points, _ = client.scroll(COLLECTION_NAME, limit=10_000, with_payload=True)
    return {str(p.id): p.payload for p in points}


# ---------------------------------------------------------------------------------------------
# Checkpoint
# ---------------------------------------------------------------------------------------------


def _ckpt(**kw) -> UpsertCheckpoint:
    base = dict(parquet_rows=10, unique_cases=10, collection=COLLECTION_NAME, max_chunks_per_case=4)
    base.update(kw)
    return UpsertCheckpoint(**base)


def test_checkpoint_ranges_merge_and_first_incomplete() -> None:
    ck = _ckpt()
    assert ck.first_incomplete() == 0 and ck.cases_completed == 0 and not ck.complete
    ck.mark_completed(0, 3)
    ck.mark_completed(5, 7)
    assert ck.completed_ranges == [[0, 3], [5, 7]]
    assert ck.first_incomplete() == 3
    assert ck.cases_completed == 5
    ck.mark_completed(3, 5)  # fills the gap -> ranges merge
    assert ck.completed_ranges == [[0, 7]]
    ck.mark_completed(6, 10)  # overlapping re-run counts once
    assert ck.completed_ranges == [[0, 10]]
    assert ck.cases_completed == 10 and ck.complete


def test_checkpoint_roundtrip_is_atomic_json(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "upsert_checkpoint.json"
    ck = _ckpt(points_upserted=12, batches=2, last_case_id="2020_INSC_2")
    ck.mark_completed(0, 4)
    save_checkpoint(path, ck)
    assert not path.with_name(path.name + ".tmp").exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["cases_completed"] == 4 and data["next_case"] == 4 and data["complete"] is False
    loaded = load_checkpoint(path)
    assert loaded is not None
    assert loaded.completed_ranges == [[0, 4]]
    assert loaded.points_upserted == 12 and loaded.last_case_id == "2020_INSC_2"
    assert loaded.updated_at
    assert load_checkpoint(tmp_path / "missing.json") is None


def test_resolve_start_precedence() -> None:
    ck = _ckpt()
    ck.mark_completed(0, 6)
    assert resolve_start(ck, None, resume=True) == 6
    assert resolve_start(ck, 2, resume=True) == 2  # explicit --start-case wins
    assert resolve_start(ck, None, resume=False) == 0
    assert resolve_start(None, None, resume=True) == 0
    with pytest.raises(ValueError):
        resolve_start(ck, -1, resume=True)


def test_checkpoint_compatibility() -> None:
    ck = _ckpt()
    assert ck.is_compatible(10, 10, COLLECTION_NAME, 4)
    assert not ck.is_compatible(11, 10, COLLECTION_NAME, 4)
    assert not ck.is_compatible(10, 10, COLLECTION_NAME, 3)
    assert not ck.is_compatible(10, 10, "other_collection", 4)


# ---------------------------------------------------------------------------------------------
# Batching and case reconstruction
# ---------------------------------------------------------------------------------------------


def test_unique_case_positions_keeps_first_occurrence() -> None:
    assert unique_case_positions(["a", "b", "a", "", "c", "b"]) == [0, 1, 4]


def test_unique_case_positions_prefers_row_matching_case_id_year() -> None:
    ids = ["2020_INSC_106", "1986_INSC_88", "2020_INSC_106", "1986_INSC_88", "2023_INSC_108", "2023_INSC_108"]
    dates = ["2018-05-15", "1986-04-17", "2020-01-29", "1986-04-17", "2023-02-09", "2023-02-09"]
    # 2020_INSC_106 -> the 2020 row (index 2); 1986_INSC_88 both match -> first; 2023 both match -> first.
    assert unique_case_positions(ids, dates) == [2, 1, 4]


def test_plan_batches_never_splits_a_case_and_respects_size() -> None:
    sizes = [4, 4, 3, 4, 0, 4, 2, 4]
    cases = [(i, f"c{i}", [object()] * n) for i, n in enumerate(sizes)]
    batches = list(plan_batches(cases, batch_size=10))
    # Every case appears exactly once, in order, and whole.
    flat = [c for b in batches for c in b]
    assert [c[0] for c in flat] == list(range(len(sizes)))
    for b in batches:
        assert sum(len(c[2]) for c in b) <= 10
        positions = [c[0] for c in b]
        assert positions == list(range(positions[0], positions[-1] + 1))  # contiguous
    assert [sum(len(c[2]) for c in b) for b in batches] == [8, 7, 10]
    assert [[c[0] for c in b] for b in batches] == [[0, 1], [2, 3, 4], [5, 6, 7]]


def test_plan_batches_oversized_case_gets_its_own_batch() -> None:
    cases = [(0, "a", [1] * 2), (1, "b", [1] * 30), (2, "c", [1] * 2)]
    batches = list(plan_batches(cases, batch_size=8))
    assert [[c[0] for c in b] for b in batches] == [[0], [1], [2]]
    with pytest.raises(ValueError):
        list(plan_batches(cases, batch_size=0))


def test_sections_from_row_reproduces_segmenter_and_falls_back_to_role_columns() -> None:
    text = _judgment(7, "dowry harassment")
    row = _row("2020_INSC_7", 2020, text)
    assert sections_from_row(row) == segment_judgment(text, headnote_text=row["headnote_text"])

    fallback = _row("2020_INSC_8", 2020, "", facts="Facts here. " * 5, ratio="We hold so. " * 5)
    secs = sections_from_row(fallback)
    assert [s.chunk_type for s in secs] == ["headnote", "facts", "ratio"]


def test_prepare_case_records_payload_contract_and_cap() -> None:
    row = _row("2020_INSC_9", 2020, _judgment(9, "dowry harassment"))
    meta, entities = case_from_row(row)
    records = prepare_case_records(meta, entities, sections_from_row(row), max_chunks_per_case=4)
    assert 1 <= len(records) <= 4
    types = [r.payload["chunk_type"] for r in records]
    assert types[:2] == ["facts", "ratio"]  # role priority: FACTS and RATIO first
    for r in records:
        assert set(r.payload) == REQUIRED_PAYLOAD_KEYS
        assert r.point_id == make_point_id("2020_INSC_9", r.payload["chunk_type"], r.payload["chunk_index"])
        assert len(r.payload["text"]) <= 1500
        assert r.payload["provisions"][:2] == ["ipc:498a", "crpc:438"]


def test_parquet_source_dedupes(cases_parquet: Path) -> None:
    src = ParquetCaseSource(cases_parquet)
    assert src.parquet_rows == 6
    assert src.unique_cases == 5 and src.duplicate_rows == 1
    assert src.row(0)["year"] == 2020  # first occurrence of the duplicated case_id is kept
    assert src.row(3)["facts_text"].startswith("The appellant was dismissed")  # role-column fallback loaded


# ---------------------------------------------------------------------------------------------
# End-to-end against Qdrant :memory:
# ---------------------------------------------------------------------------------------------


def _expected_ids(cases_parquet: Path) -> set[str]:
    src = ParquetCaseSource(cases_parquet)
    return {rec.point_id for _, _, recs in src.iter_case_records(0, src.unique_cases) for rec in recs}


def test_upsert_resumes_from_checkpoint_and_is_idempotent(cases_parquet: Path, memory_client, tmp_path: Path) -> None:
    ckpt_path = tmp_path / "upsert_checkpoint.json"
    embedder = FakeEmbedder()
    expected = _expected_ids(cases_parquet)

    s1 = upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=embedder, max_cases=2, batch_size=5)
    assert (s1["start_case"], s1["end_case"], s1["cases_processed"]) == (0, 2, 2)
    assert all(n <= 5 for n in embedder.calls)
    ck = load_checkpoint(ckpt_path)
    assert ck is not None and ck.completed_ranges == [[0, 2]] and ck.last_case_id == "2020_INSC_2"
    assert memory_client.count(COLLECTION_NAME, exact=True).count == s1["points_upserted_this_run"]

    s2 = upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=embedder, batch_size=5)
    assert (s2["start_case"], s2["end_case"]) == (2, 5)
    assert s2["complete"] is True and s2["cases_completed_total"] == 5
    points = _all_points(memory_client)
    assert set(points) == expected
    assert len({p["case_id"] for p in points.values()}) == 5
    for payload in points.values():
        assert set(payload) == REQUIRED_PAYLOAD_KEYS

    # Resuming a complete checkpoint does nothing.
    calls_before = len(embedder.calls)
    s3 = upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=embedder)
    assert s3["cases_processed"] == 0 and len(embedder.calls) == calls_before

    # A full re-upload from scratch overwrites the same ids (no duplicates).
    upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=embedder, resume=False, batch_size=7)
    assert set(_all_points(memory_client)) == expected
    assert memory_client.count(COLLECTION_NAME, exact=True).count == len(expected)


def test_failed_batch_leaves_checkpoint_at_last_good_batch(cases_parquet: Path, memory_client, tmp_path: Path) -> None:
    ckpt_path = tmp_path / "upsert_checkpoint.json"

    class FailingClient:
        """Delegates to the real client but fails the 2nd upsert with a non-transient error."""

        def __init__(self, inner) -> None:
            self.inner = inner
            self.upserts = 0

        def upsert(self, **kwargs):
            self.upserts += 1
            if self.upserts == 2:
                raise ValueError("boom")
            return self.inner.upsert(**kwargs)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    failing = FailingClient(memory_client)
    with pytest.raises(ValueError, match="boom"):
        # batch_size=4 with <=4 chunks per case -> one case per batch
        upsert_from_parquet(cases_parquet, failing, ckpt_path, embedder=FakeEmbedder(), batch_size=4, upsert_batch_size=64)
    ck = load_checkpoint(ckpt_path)
    assert ck is not None and ck.completed_ranges == [[0, 1]] and ck.first_incomplete() == 1

    summary = upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=FakeEmbedder(), batch_size=4)
    assert summary["start_case"] == 1 and summary["complete"] is True
    assert set(_all_points(memory_client)) == _expected_ids(cases_parquet)


def test_incompatible_checkpoint_is_refused(cases_parquet: Path, memory_client, tmp_path: Path) -> None:
    ckpt_path = tmp_path / "upsert_checkpoint.json"
    save_checkpoint(ckpt_path, UpsertCheckpoint(parquet_rows=999, unique_cases=999, collection=COLLECTION_NAME, max_chunks_per_case=4))
    with pytest.raises(CheckpointMismatchError):
        upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=FakeEmbedder())
    # --no-resume starts a fresh checkpoint instead.
    summary = upsert_from_parquet(cases_parquet, memory_client, ckpt_path, embedder=FakeEmbedder(), resume=False, max_cases=1)
    assert summary["cases_processed"] == 1
    assert load_checkpoint(ckpt_path).unique_cases == 5


def test_refuses_collection_with_wrong_vector_contract(cases_parquet: Path, tmp_path: Path) -> None:
    from qdrant_client import models

    client = get_qdrant_client(mode="memory")
    client.create_collection(
        COLLECTION_NAME,
        vectors_config={"dense": models.VectorParams(size=1024, distance=models.Distance.COSINE)},
    )
    with pytest.raises(RuntimeError, match="refusing to upsert"):
        upsert_from_parquet(cases_parquet, client, tmp_path / "c.json", embedder=FakeEmbedder(), max_cases=1)
    client.close()


# ---------------------------------------------------------------------------------------------
# Retries and redaction
# ---------------------------------------------------------------------------------------------


def _http_error(status: int) -> UnexpectedResponse:
    return UnexpectedResponse(status_code=status, reason_phrase="x", content=b"", headers=httpx.Headers())


def test_is_transient_error_classification() -> None:
    assert is_transient_error(_http_error(503))
    assert is_transient_error(_http_error(429))
    assert not is_transient_error(_http_error(400))
    assert not is_transient_error(_http_error(404))
    assert is_transient_error(ResponseHandlingException(httpx.ReadTimeout("timed out")))
    assert is_transient_error(httpx.ConnectError("refused"))
    assert not is_transient_error(ValueError("bad payload"))


def test_with_retries_retries_transient_then_succeeds() -> None:
    sleeps: list[float] = []
    outcomes = [_http_error(502), ResponseHandlingException(httpx.ReadTimeout("t")), "ok"]

    def fn():
        item = outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    assert with_retries(fn, sleep=sleeps.append, base_delay=2.0) == "ok"
    assert sleeps == [2.0, 4.0]


def test_with_retries_does_not_retry_permanent_errors_and_gives_up() -> None:
    sleeps: list[float] = []
    calls = {"n": 0}

    def bad_request():
        calls["n"] += 1
        raise _http_error(400)

    with pytest.raises(UnexpectedResponse):
        with_retries(bad_request, sleep=sleeps.append)
    assert calls["n"] == 1 and sleeps == []

    def always_503():
        calls["n"] += 1
        raise _http_error(503)

    calls["n"] = 0
    with pytest.raises(UnexpectedResponse):
        with_retries(always_503, attempts=3, sleep=sleeps.append, base_delay=1.0)
    assert calls["n"] == 3 and sleeps == [1.0, 2.0]


def test_redact_hides_secrets() -> None:
    msg = "Connection to https://abc.cloud.example:6333 failed with key sk-123456"
    out = redact(msg, secrets=["https://abc.cloud.example:6333", "sk-123456", None, ""])
    assert "abc.cloud" not in out and "sk-123456" not in out and out.count("***") == 2


# ---------------------------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------------------------


def test_audit_reports_missing_stale_extra_and_deletes_only_stale(cases_parquet: Path, memory_client, tmp_path: Path) -> None:
    from qdrant_client import models

    from verdictiq_indexer.parquet_upsert import audit_collection

    src = ParquetCaseSource(cases_parquet)
    upsert_from_parquet(cases_parquet, memory_client, tmp_path / "c.json", embedder=FakeEmbedder(), max_cases=4, source=src)
    vec = {"dense": [1.0] + [0.0] * (DENSE_DIM - 1), "bm25": models.SparseVector(indices=[1], values=[1.0])}
    stale_id = make_point_id("2020_INSC_1", "other", 7)  # case in parquet, id not produced by the build
    extra_id = make_point_id("1999_INSC_1", "facts", 0)  # case not in parquet
    memory_client.upsert(
        COLLECTION_NAME,
        points=[
            models.PointStruct(id=stale_id, vector=vec, payload={"case_id": "2020_INSC_1"}),
            models.PointStruct(id=extra_id, vector=vec, payload={"case_id": "1999_INSC_1"}),
        ],
    )
    report = audit_collection(memory_client, src)
    assert report["expected_cases"] == 5 and report["cases_present"] == 4
    assert report["missing_points"] > 0  # the 5th case was not uploaded
    assert report["stale_points"] == 1 and report["stale_case_ids"] == ["2020_INSC_1"]
    assert report["extra_case_points"] == 1 and report["deleted_stale_points"] == 0

    report = audit_collection(memory_client, src, delete_stale=True)
    assert report["deleted_stale_points"] == 1 and report["deleted_point_ids"] == [stale_id]
    remaining = set(_all_points(memory_client))
    assert stale_id not in remaining and extra_id in remaining
