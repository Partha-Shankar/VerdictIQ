"""Resumable Qdrant upload of the full corpus from `cases.parquet` (task C-10).

The full `run` pipeline keeps every chunk in memory and embeds/upserts only at the very end, so a
crash or kill during embedding loses everything. This module rebuilds the chunks from the
already-written `cases.parquet` and uploads them in small, checkpointed batches:

1. Read `cases.parquet` (one row per judgment) and de-duplicate rows by `case_id` (the source
   metadata repeats some case_ids: the same judgment listed under two years, and a few distinct
   judgments sharing one id). Per case_id the row whose `decision_date` year equals the case_id's
   year prefix (the INSC neutral-citation year) is kept, else the first row. The resulting ordered
   list of unique cases is what `--start-case` and the checkpoint positions index into.
2. Re-create each case's rhetorical-role sections exactly as the `run` pipeline did by re-running
   the deterministic `segment_judgment()` on the stored `full_text` (falls back to the stored
   per-role text columns when `full_text` is empty), then `chunk_sections()` with the same
   role-priority cap (default 4 chunks per case: FACTS, RATIO, HEADNOTE, ... first).
3. Group whole cases into batches of about `batch_size` texts, embed each batch with
   `HybridEmbedder` (dense `BAAI/bge-small-en-v1.5` + sparse `Qdrant/bm25`; the SQLite embed cache
   is used), upsert the batch immediately (`wait=True`, retried on transient HTTP errors), then
   write the checkpoint (`indexer/output/upsert_checkpoint.json`).

Point IDs are `make_point_id(case_id, chunk_type, chunk_index)` and payloads come from
`build_chunk_payload()`, so re-running any range is idempotent: the same points are overwritten.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, TypeVar

import pyarrow as pa
import pyarrow.parquet as pq
from qdrant_client import QdrantClient, models

from verdictiq_indexer.chunk import chunk_sections
from verdictiq_indexer.download import DATASET_VERSION, JudgmentMetadata
from verdictiq_indexer.embed import DENSE_DIM, HybridEmbeddings
from verdictiq_indexer.entities import ExtractedEntities, extract_provisions
from verdictiq_indexer.segment import SegmentedSection, segment_judgment
from verdictiq_indexer.upsert import (
    COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    PreparedChunkRecord,
    build_chunk_payload,
    ensure_collection,
    upsert_prepared_chunks,
)

logger = logging.getLogger(__name__)

CHECKPOINT_VERSION = 1
DEFAULT_BATCH_SIZE = 256
DEFAULT_MAX_CHUNKS_PER_CASE = 4
DEFAULT_UPSERT_BATCH_SIZE = 64

# Columns of cases.parquet that are always read (metadata, entities, segmentation input).
BASE_COLUMNS = (
    "case_id",
    "title",
    "petitioner",
    "respondent",
    "court",
    "decision_date",
    "year",
    "citation",
    "judges",
    "bench_size",
    "disposal",
    "provisions",
    "precedents_cited",
    "source_url",
    "dataset_version",
    "headnote_text",
    "full_text",
)

# Per-role text columns, in the order sections are rebuilt when `full_text` is missing.
ROLE_COLUMNS = (
    ("headnote", "headnote_text"),
    ("facts", "facts_text"),
    ("issues", "issues_text"),
    ("arguments", "arguments_text"),
    ("analysis", "analysis_text"),
    ("ratio", "ratio_text"),
    ("ruling", "ruling_text"),
    ("other", "other_text"),
)

# HTTP statuses worth retrying (rate limiting, timeouts, upstream/gateway failures).
TRANSIENT_HTTP_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

T = TypeVar("T")


class CheckpointMismatchError(RuntimeError):
    """The checkpoint on disk was written for a different parquet/collection/chunking setup."""


class EmbedderLike(Protocol):
    def embed_hybrid(
        self,
        texts: list[str],
        dense_batch_size: int = ...,
        sparse_batch_size: int = ...,
        show_progress: bool = ...,
    ) -> HybridEmbeddings: ...


# --------------------------------------------------------------------------------------
# Secret redaction (never log QDRANT_URL / QDRANT_API_KEY)
# --------------------------------------------------------------------------------------


def redact(text: object, secrets: Iterable[str | None] | None = None) -> str:
    """Replace any secret value (default: QDRANT_URL / QDRANT_API_KEY from env) with `***`."""
    out = str(text)
    if secrets is None:
        secrets = (os.environ.get("QDRANT_URL"), os.environ.get("QDRANT_API_KEY"))
    for s in secrets:
        if s and len(s.strip()) >= 4:
            out = out.replace(s.strip(), "***")
    return out


# --------------------------------------------------------------------------------------
# Checkpoint
# --------------------------------------------------------------------------------------


def _merge_ranges(ranges: Iterable[Sequence[int]]) -> list[list[int]]:
    """Merge half-open [start, end) integer ranges into a sorted, non-overlapping list."""
    cleaned = sorted((int(a), int(b)) for a, b in ranges if int(b) > int(a))
    merged: list[list[int]] = []
    for a, b in cleaned:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


@dataclass
class UpsertCheckpoint:
    """Progress of a parquet -> Qdrant upload, keyed by position in the de-duplicated case list.

    `completed_ranges` holds half-open `[start, end)` ranges of case positions whose chunks were
    embedded and upserted with `wait=True`. `points_upserted` is cumulative across runs (re-runs of
    a range count again; the Qdrant point count is the source of truth for the collection size).
    """

    parquet_rows: int
    unique_cases: int
    collection: str
    max_chunks_per_case: int | None
    completed_ranges: list[list[int]] = field(default_factory=list)
    points_upserted: int = 0
    batches: int = 0
    runs: int = 0
    last_case_id: str = ""
    updated_at: str = ""
    version: int = CHECKPOINT_VERSION

    @property
    def cases_completed(self) -> int:
        return sum(b - a for a, b in self.completed_ranges)

    @property
    def complete(self) -> bool:
        return self.first_incomplete() >= self.unique_cases

    def first_incomplete(self) -> int:
        """Lowest case position not covered by `completed_ranges`."""
        pos = 0
        for a, b in self.completed_ranges:
            if a > pos:
                return pos
            pos = max(pos, b)
        return pos

    def mark_completed(self, start: int, end: int) -> None:
        self.completed_ranges = _merge_ranges([*self.completed_ranges, [start, end]])

    def is_compatible(self, parquet_rows: int, unique_cases: int, collection: str, max_chunks_per_case: int | None) -> bool:
        return (
            self.version == CHECKPOINT_VERSION
            and self.parquet_rows == parquet_rows
            and self.unique_cases == unique_cases
            and self.collection == collection
            and self.max_chunks_per_case == max_chunks_per_case
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["cases_completed"] = self.cases_completed
        d["next_case"] = self.first_incomplete()
        d["complete"] = self.complete
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UpsertCheckpoint:
        return cls(
            parquet_rows=int(data["parquet_rows"]),
            unique_cases=int(data["unique_cases"]),
            collection=str(data["collection"]),
            max_chunks_per_case=(None if data.get("max_chunks_per_case") is None else int(data["max_chunks_per_case"])),
            completed_ranges=_merge_ranges(data.get("completed_ranges") or []),
            points_upserted=int(data.get("points_upserted", 0)),
            batches=int(data.get("batches", 0)),
            runs=int(data.get("runs", 0)),
            last_case_id=str(data.get("last_case_id", "")),
            updated_at=str(data.get("updated_at", "")),
            version=int(data.get("version", CHECKPOINT_VERSION)),
        )


def load_checkpoint(path: Path | str) -> UpsertCheckpoint | None:
    """Load the checkpoint JSON, or return None if it does not exist."""
    p = Path(path)
    if not p.exists():
        return None
    return UpsertCheckpoint.from_dict(json.loads(p.read_text(encoding="utf-8")))


def save_checkpoint(path: Path | str, checkpoint: UpsertCheckpoint) -> None:
    """Atomically write the checkpoint (temp file + os.replace) so a kill never leaves it half-written."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    checkpoint.updated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(checkpoint.to_dict(), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)


# --------------------------------------------------------------------------------------
# Retries
# --------------------------------------------------------------------------------------


def is_transient_error(exc: BaseException) -> bool:
    """True for network-level failures and retryable HTTP statuses (429 / 5xx / timeouts)."""
    import httpx
    from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

    if isinstance(exc, UnexpectedResponse):
        return exc.status_code in TRANSIENT_HTTP_STATUS
    if isinstance(exc, ResponseHandlingException):
        # qdrant-client wraps httpx transport errors (connect/read timeouts, resets) in this.
        return True
    return isinstance(exc, (httpx.TransportError, ConnectionError, TimeoutError))


def with_retries(
    fn: Callable[[], T],
    *,
    what: str = "Qdrant request",
    attempts: int = 6,
    base_delay: float = 2.0,
    max_delay: float = 60.0,
    sleep: Callable[[float], None] = time.sleep,
    is_transient: Callable[[BaseException], bool] = is_transient_error,
) -> T:
    """Call `fn`, retrying transient failures with exponential backoff (2s, 4s, 8s, ... capped)."""
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - classified below
            if attempt >= attempts or not is_transient(exc):
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            logger.warning(
                "%s failed (attempt %d/%d, %s: %s); retrying in %.0fs",
                what,
                attempt,
                attempts,
                type(exc).__name__,
                redact(exc)[:200],
                delay,
            )
            sleep(delay)
    raise RuntimeError("unreachable")  # pragma: no cover


# --------------------------------------------------------------------------------------
# Parquet -> cases -> chunk records
# --------------------------------------------------------------------------------------


def unique_case_positions(case_ids: Sequence[str], decision_dates: Sequence[str] | None = None) -> list[int]:
    """One row index per non-empty case_id, ordered by the case_id's first appearance.

    Point ids are derived from `case_id`, so only one row per id can be indexed. When an id repeats,
    the row whose decision year matches the id's year prefix (`2020_INSC_106` -> 2020) is preferred,
    otherwise the first row. E.g. `2020_INSC_106` is attached in the source metadata to both the 2018
    referral order and the 2020 Constitution Bench judgment in Sushila Aggarwal; the 2020 row is kept.
    """
    chosen: dict[str, int] = {}
    order: list[str] = []
    for row_idx, cid in enumerate(case_ids):
        if not cid:
            continue
        if cid not in chosen:
            chosen[cid] = row_idx
            order.append(cid)
            continue
        if decision_dates is None:
            continue
        prefix = cid.split("_", 1)[0]
        current_matches = str(decision_dates[chosen[cid]] or "")[:4] == prefix
        if not current_matches and str(decision_dates[row_idx] or "")[:4] == prefix:
            chosen[cid] = row_idx
    return [chosen[cid] for cid in order]


def _s(value: Any) -> str:
    return "" if value is None else str(value)


def case_from_row(row: dict[str, Any]) -> tuple[JudgmentMetadata, ExtractedEntities]:
    """Rebuild the metadata and entity objects that `build_chunk_payload()` expects."""
    judges = [str(j) for j in (row.get("judges") or [])]
    bench_size = int(row.get("bench_size") or 0) or max(1, len(judges))
    disposal = _s(row.get("disposal")) or "unknown"
    meta = JudgmentMetadata(
        case_id=_s(row.get("case_id")),
        title=_s(row.get("title")),
        petitioner=_s(row.get("petitioner")),
        respondent=_s(row.get("respondent")),
        court=_s(row.get("court")) or "Supreme Court of India",
        decision_date=_s(row.get("decision_date")),
        year=int(row.get("year") or 0),
        citation=_s(row.get("citation")),
        judges=judges,
        bench_size=bench_size,
        disposal=disposal,
        headnote_text=_s(row.get("headnote_text")),
        source_url=_s(row.get("source_url")),
        dataset_version=_s(row.get("dataset_version")) or DATASET_VERSION,
    )
    entities = ExtractedEntities(
        provisions=[str(p) for p in (row.get("provisions") or [])],
        precedents_cited=[str(p) for p in (row.get("precedents_cited") or [])],
        judges=judges,
        bench_size=bench_size,
        disposal=disposal,
    )
    return meta, entities


def sections_from_row(row: dict[str, Any]) -> list[SegmentedSection]:
    """Rhetorical-role sections for one parquet row.

    Re-running the deterministic segmenter on `full_text` (with the stored headnote) reproduces the
    exact sections of the original `run`, hence byte-identical chunks and embed-cache hits. The
    per-role columns lose section boundaries (they are joined with blank lines), so they are only a
    fallback for rows without `full_text`.
    """
    full_text = _s(row.get("full_text"))
    if full_text.strip():
        return segment_judgment(full_text, headnote_text=_s(row.get("headnote_text")))
    sections: list[SegmentedSection] = []
    for role, col in ROLE_COLUMNS:
        text = _s(row.get(col))
        if text.strip():
            sections.append(SegmentedSection(chunk_type=role, text=text))
    return sections


def prepare_case_records(
    meta: JudgmentMetadata,
    entities: ExtractedEntities,
    sections: list[SegmentedSection],
    max_chunks_per_case: int | None = DEFAULT_MAX_CHUNKS_PER_CASE,
) -> list[PreparedChunkRecord]:
    """Role-prioritised chunks + contract payloads for one case (same logic as `cli.run_pipeline`)."""
    records: list[PreparedChunkRecord] = []
    for ch in chunk_sections(case_id=meta.case_id, sections=sections, max_chunks_per_case=max_chunks_per_case):
        payload = build_chunk_payload(
            meta=meta,
            entities=entities,
            chunk=ch,
            chunk_provisions=extract_provisions(ch.text),
        )
        records.append(PreparedChunkRecord(point_id=ch.point_id, chunk=ch, payload=payload))
    return records


class ParquetCaseSource:
    """Random access to the de-duplicated cases of `cases.parquet`."""

    def __init__(self, parquet_path: Path | str) -> None:
        self.path = Path(parquet_path)
        pf = pq.ParquetFile(self.path)
        available = set(pf.schema_arrow.names)
        missing = [c for c in ("case_id", "title", "year", "full_text") if c not in available]
        if missing:
            raise ValueError(f"{self.path} is missing required columns: {missing}")
        self._pf = pf
        self._available = available
        self.table: pa.Table = pf.read(columns=[c for c in BASE_COLUMNS if c in available])
        self.parquet_rows = self.table.num_rows
        dates = self.table.column("decision_date").to_pylist() if "decision_date" in available else None
        self.positions = unique_case_positions(self.table.column("case_id").to_pylist(), dates)
        self._role_table: pa.Table | None = None

    @property
    def unique_cases(self) -> int:
        return len(self.positions)

    @property
    def duplicate_rows(self) -> int:
        return self.parquet_rows - self.unique_cases

    def _role_row(self, row_idx: int) -> dict[str, Any]:
        if self._role_table is None:
            cols = [c for _, c in ROLE_COLUMNS if c in self._available]
            self._role_table = self._pf.read(columns=cols)
        return self._role_table.slice(row_idx, 1).to_pylist()[0]

    def row(self, case_pos: int) -> dict[str, Any]:
        row_idx = self.positions[case_pos]
        row = self.table.slice(row_idx, 1).to_pylist()[0]
        if not _s(row.get("full_text")).strip():
            row.update(self._role_row(row_idx))
        return row

    def iter_case_records(
        self,
        start: int,
        end: int,
        max_chunks_per_case: int | None = DEFAULT_MAX_CHUNKS_PER_CASE,
    ) -> Iterator[tuple[int, str, list[PreparedChunkRecord]]]:
        """Yield `(case_position, case_id, records)` for positions in `[start, end)`."""
        for pos in range(start, end):
            row = self.row(pos)
            meta, entities = case_from_row(row)
            records = prepare_case_records(meta, entities, sections_from_row(row), max_chunks_per_case)
            yield pos, meta.case_id, records


def plan_batches(
    cases: Iterable[tuple[int, str, list[PreparedChunkRecord]]],
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> Iterator[list[tuple[int, str, list[PreparedChunkRecord]]]]:
    """Group whole cases into batches of at most `batch_size` chunks.

    A case is never split across batches, so "cases completed" in the checkpoint is exact. A single
    case with more than `batch_size` chunks (only possible with an unlimited chunk cap) forms its
    own batch.
    """
    if batch_size <= 0:
        raise ValueError("batch_size must be > 0")
    batch: list[tuple[int, str, list[PreparedChunkRecord]]] = []
    n_texts = 0
    for item in cases:
        n_item = len(item[2])
        if batch and n_texts + n_item > batch_size:
            yield batch
            batch, n_texts = [], 0
        batch.append(item)
        n_texts += n_item
    if batch:
        yield batch


# --------------------------------------------------------------------------------------
# Collection checks and the upload loop
# --------------------------------------------------------------------------------------


def verify_collection_contract(client: QdrantClient, collection_name: str = COLLECTION_NAME) -> None:
    """Refuse to write into a collection whose vectors do not match the `sc_judgments_v1` contract."""
    info = with_retries(lambda: client.get_collection(collection_name), what="get_collection")
    vectors = info.config.params.vectors
    dense = vectors.get(DENSE_VECTOR_NAME) if isinstance(vectors, dict) else None
    if dense is None or int(dense.size) != DENSE_DIM or dense.distance != models.Distance.COSINE:
        raise RuntimeError(
            f"Collection {collection_name!r} has no {DENSE_DIM}-d cosine '{DENSE_VECTOR_NAME}' vector; refusing to upsert."
        )
    sparse = info.config.params.sparse_vectors or {}
    if SPARSE_VECTOR_NAME not in sparse:
        raise RuntimeError(f"Collection {collection_name!r} has no sparse '{SPARSE_VECTOR_NAME}' vector; refusing to upsert.")


def collection_point_count(client: QdrantClient, collection_name: str = COLLECTION_NAME) -> int:
    return int(with_retries(lambda: client.count(collection_name=collection_name, exact=True), what="count").count)


def resolve_start(
    checkpoint: UpsertCheckpoint | None,
    start_case: int | None,
    resume: bool,
) -> int:
    """Explicit `--start-case` wins; otherwise resume from the first incomplete case; else 0."""
    if start_case is not None:
        if start_case < 0:
            raise ValueError("start_case must be >= 0")
        return start_case
    if resume and checkpoint is not None:
        return checkpoint.first_incomplete()
    return 0


def upsert_from_parquet(
    parquet_path: Path | str,
    client: QdrantClient,
    checkpoint_path: Path | str,
    *,
    embedder: EmbedderLike | None = None,
    collection_name: str = COLLECTION_NAME,
    start_case: int | None = None,
    max_cases: int | None = None,
    resume: bool = True,
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_chunks_per_case: int | None = DEFAULT_MAX_CHUNKS_PER_CASE,
    dense_batch_size: int = 16,
    upsert_batch_size: int = DEFAULT_UPSERT_BATCH_SIZE,
    retry_sleep: Callable[[float], None] = time.sleep,
    source: ParquetCaseSource | None = None,
) -> dict[str, Any]:
    """Embed and upsert cases `[start, start + max_cases)` from `cases.parquet`, checkpointing each batch."""
    t0 = time.perf_counter()
    src = source if source is not None else ParquetCaseSource(parquet_path)
    logger.info(
        "Parquet %s: %d rows, %d unique case_ids (%d duplicate rows skipped)",
        src.path.name,
        src.parquet_rows,
        src.unique_cases,
        src.duplicate_rows,
    )

    checkpoint = load_checkpoint(checkpoint_path) if resume else None
    if checkpoint is not None and not checkpoint.is_compatible(
        src.parquet_rows, src.unique_cases, collection_name, max_chunks_per_case
    ):
        raise CheckpointMismatchError(
            f"Checkpoint {checkpoint_path} was written for a different parquet/collection/chunk cap "
            f"(rows={checkpoint.parquet_rows}, unique={checkpoint.unique_cases}, collection={checkpoint.collection}, "
            f"max_chunks={checkpoint.max_chunks_per_case}). Use --no-resume to start a new checkpoint."
        )
    if checkpoint is None:
        checkpoint = UpsertCheckpoint(
            parquet_rows=src.parquet_rows,
            unique_cases=src.unique_cases,
            collection=collection_name,
            max_chunks_per_case=max_chunks_per_case,
        )

    start = resolve_start(checkpoint, start_case, resume)
    end = src.unique_cases if max_cases is None else min(src.unique_cases, start + max(0, max_cases))
    summary: dict[str, Any] = {
        "parquet_rows": src.parquet_rows,
        "unique_cases": src.unique_cases,
        "start_case": start,
        "end_case": max(start, end),
        "cases_processed": 0,
        "points_upserted_this_run": 0,
        "batches_this_run": 0,
        "embed_seconds": 0.0,
        "upsert_seconds": 0.0,
    }
    if start >= end:
        logger.info("Nothing to do: start=%d end=%d (cases completed: %d/%d)", start, end, checkpoint.cases_completed, src.unique_cases)
        summary.update(_final_fields(checkpoint, t0))
        return summary

    if not with_retries(lambda: client.collection_exists(collection_name), what="collection_exists"):
        ensure_collection(client, collection_name=collection_name, recreate=False)
    verify_collection_contract(client, collection_name)

    if embedder is None:
        from verdictiq_indexer.embed import HybridEmbedder

        embedder = HybridEmbedder()

    checkpoint.runs += 1
    logger.info("Upserting cases [%d, %d) of %d into %s (batch=%d texts)", start, end, src.unique_cases, collection_name, batch_size)

    for batch in plan_batches(src.iter_case_records(start, end, max_chunks_per_case), batch_size=batch_size):
        records = [rec for _, _, recs in batch for rec in recs]
        if records:
            te = time.perf_counter()
            emb = embedder.embed_hybrid(
                [r.chunk.text for r in records],
                dense_batch_size=dense_batch_size,
                sparse_batch_size=64,
            )
            summary["embed_seconds"] += time.perf_counter() - te
            if not (len(emb.dense) == len(emb.sparse) == len(records)):
                raise RuntimeError(
                    f"Embedder returned {len(emb.dense)} dense / {len(emb.sparse)} sparse vectors for {len(records)} texts"
                )
            tu = time.perf_counter()
            with_retries(
                lambda: upsert_prepared_chunks(
                    client=client,
                    records=records,
                    dense_vectors=emb.dense,
                    sparse_vectors=emb.sparse,
                    collection_name=collection_name,
                    batch_size=upsert_batch_size,
                ),
                what=f"upsert of {len(records)} points",
                sleep=retry_sleep,
            )
            summary["upsert_seconds"] += time.perf_counter() - tu

        first_pos, last_pos, last_id = batch[0][0], batch[-1][0], batch[-1][1]
        checkpoint.mark_completed(first_pos, last_pos + 1)
        checkpoint.points_upserted += len(records)
        checkpoint.batches += 1
        checkpoint.last_case_id = last_id
        save_checkpoint(checkpoint_path, checkpoint)

        summary["cases_processed"] += len(batch)
        summary["points_upserted_this_run"] += len(records)
        summary["batches_this_run"] += 1
        elapsed = time.perf_counter() - t0
        logger.info(
            "Batch %d: cases %d-%d (%d points) done | run: %d cases, %d points, %.0fs | total cases completed %d/%d",
            summary["batches_this_run"],
            first_pos,
            last_pos,
            len(records),
            summary["cases_processed"],
            summary["points_upserted_this_run"],
            elapsed,
            checkpoint.cases_completed,
            src.unique_cases,
        )

    summary["embed_seconds"] = round(summary["embed_seconds"], 1)
    summary["upsert_seconds"] = round(summary["upsert_seconds"], 1)
    summary.update(_final_fields(checkpoint, t0))
    return summary


def _final_fields(checkpoint: UpsertCheckpoint, t0: float) -> dict[str, Any]:
    return {
        "points_upserted_cumulative": checkpoint.points_upserted,
        "cases_completed_total": checkpoint.cases_completed,
        "next_case": checkpoint.first_incomplete(),
        "complete": checkpoint.complete,
        "elapsed_seconds": round(time.perf_counter() - t0, 1),
    }


# --------------------------------------------------------------------------------------
# Audit: does the collection hold exactly the points the parquet build expects?
# --------------------------------------------------------------------------------------


def expected_point_ids(
    source: ParquetCaseSource,
    max_chunks_per_case: int | None = DEFAULT_MAX_CHUNKS_PER_CASE,
) -> dict[str, set[str]]:
    """case_id -> set of point ids the parquet build produces (re-segments every case)."""
    expected: dict[str, set[str]] = {}
    for _, case_id, records in source.iter_case_records(0, source.unique_cases, max_chunks_per_case):
        expected[case_id] = {r.point_id for r in records}
    return expected


def scroll_point_case_ids(client: QdrantClient, collection_name: str = COLLECTION_NAME, page: int = 1000) -> dict[str, str]:
    """point id -> payload case_id for every point in the collection."""
    out: dict[str, str] = {}
    offset = None
    while True:
        points, offset = with_retries(
            lambda: client.scroll(
                collection_name=collection_name,
                limit=page,
                offset=offset,
                with_payload=["case_id"],
                with_vectors=False,
            ),
            what="scroll",
        )
        for p in points:
            out[str(p.id)] = str((p.payload or {}).get("case_id", ""))
        if offset is None:
            break
    return out


def audit_collection(
    client: QdrantClient,
    source: ParquetCaseSource,
    *,
    collection_name: str = COLLECTION_NAME,
    max_chunks_per_case: int | None = DEFAULT_MAX_CHUNKS_PER_CASE,
    delete_stale: bool = False,
) -> dict[str, Any]:
    """Compare the collection with the parquet build.

    - `missing`: expected point ids not in the collection (cases not uploaded yet).
    - `stale`: points whose case_id IS in the parquet but whose id the current build does not
      produce (left over from an older chunking run, or from a different judgment that shares the
      same case_id in the source metadata). Only these are deleted, and only with `delete_stale`.
    - `extra_cases`: points of case_ids that are not in the parquet at all (e.g. the earlier
      200-judgment sample); they are reported, never deleted.
    """
    expected = expected_point_ids(source, max_chunks_per_case)
    expected_ids = {pid for ids in expected.values() for pid in ids}
    present = scroll_point_case_ids(client, collection_name)
    missing = expected_ids - set(present)
    stale = sorted(pid for pid, cid in present.items() if cid in expected and pid not in expected[cid])
    extra = {pid: cid for pid, cid in present.items() if cid not in expected}
    report: dict[str, Any] = {
        "collection_points": len(present),
        "expected_points": len(expected_ids),
        "expected_cases": len(expected),
        "cases_present": len({cid for cid in present.values() if cid in expected}),
        "missing_points": len(missing),
        "stale_points": len(stale),
        "stale_case_ids": sorted({present[pid] for pid in stale}),
        "extra_case_points": len(extra),
        "extra_case_ids": len(set(extra.values())),
        "deleted_stale_points": 0,
    }
    if delete_stale and stale:
        for i in range(0, len(stale), 256):
            ids = stale[i : i + 256]
            with_retries(
                lambda: client.delete(
                    collection_name=collection_name,
                    points_selector=models.PointIdsList(points=ids),
                    wait=True,
                ),
                what=f"delete of {len(ids)} stale points",
            )
        report["deleted_stale_points"] = len(stale)
        report["deleted_point_ids"] = stale
    return report
