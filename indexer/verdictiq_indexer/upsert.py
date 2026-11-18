"""Qdrant collection creator and idempotent point upserter (`docs/parallel/README.md` §2.3).

Contract specification for `sc_judgments_v1`:
- Named dense vector `dense`: 384-d, Cosine distance, `BAAI/bge-small-en-v1.5`, on-disk originals, int8 scalar quantization
- Named sparse vector `bm25`: `Qdrant/bm25`, IDF modifier enabled
- Point ID: `uuid5(NAMESPACE_URL, f"{case_id}|{chunk_type}|{chunk_index}")`
- Payload fields:
    Case metadata: `case_id, title, court, decision_date, year, citation, judges, bench_size, disposal`
    Chunk fields: `chunk_type, chunk_index, text` (≤ 1500 chars)
    Links: `provisions, precedents_cited, source_url, dataset_version`
- Payload indexes:
    `year` (integer), `chunk_type` (keyword), `provisions` (keyword), `case_id` (keyword)
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models

from verdictiq_indexer.chunk import MAX_CHUNK_CHARS, JudgmentChunk, make_point_id
from verdictiq_indexer.download import JudgmentMetadata
from verdictiq_indexer.embed import DENSE_DIM, SparseVectorData
from verdictiq_indexer.entities import VALID_DISPOSALS, ExtractedEntities
from verdictiq_indexer.segment import VALID_CHUNK_TYPES

logger = logging.getLogger(__name__)

COLLECTION_NAME = "sc_judgments_v1"
DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"

REQUIRED_PAYLOAD_KEYS = frozenset(
    {
        "case_id",
        "title",
        "court",
        "decision_date",
        "year",
        "citation",
        "judges",
        "bench_size",
        "disposal",
        "chunk_type",
        "chunk_index",
        "text",
        "provisions",
        "precedents_cited",
        "source_url",
        "dataset_version",
    }
)


def get_qdrant_client(
    mode: str = "local",
    local_path: Path | str = Path("output/qdrant"),
    url: str | None = None,
    api_key: str | None = None,
) -> QdrantClient:
    """Create a QdrantClient in `local` on-disk mode or `cloud` mode."""
    mode = mode.lower().strip()
    if mode == "local":
        path_obj = Path(local_path)
        path_obj.mkdir(parents=True, exist_ok=True)
        return QdrantClient(path=str(path_obj))
    if mode == "memory":
        return QdrantClient(location=":memory:")
    if mode == "cloud":
        q_url = url or os.environ.get("QDRANT_URL", "").strip()
        q_key = api_key or os.environ.get("QDRANT_API_KEY", "").strip()
        if not q_url:
            raise ValueError("QDRANT_URL is required when --qdrant cloud is selected.")
        return QdrantClient(url=q_url, api_key=q_key or None, timeout=60)
    raise ValueError(f"Unsupported Qdrant mode: {mode!r} (expected 'local', 'cloud', or 'memory')")


def ensure_collection(
    client: QdrantClient,
    collection_name: str = COLLECTION_NAME,
    recreate: bool = False,
) -> None:
    """Create `sc_judgments_v1` with exact named vectors, int8 scalar quantization, and payload indexes."""
    if recreate and client.collection_exists(collection_name):
        client.delete_collection(collection_name)

    if not client.collection_exists(collection_name):
        logger.info("Creating Qdrant collection %s per contract...", collection_name)
        scalar_quant = models.ScalarQuantization(
            scalar=models.ScalarQuantizationConfig(
                type=models.ScalarType.INT8,
                quantile=0.99,
                always_ram=True,
            )
        )
        client.create_collection(
            collection_name=collection_name,
            vectors_config={
                DENSE_VECTOR_NAME: models.VectorParams(
                    size=DENSE_DIM,
                    distance=models.Distance.COSINE,
                    on_disk=True,
                    quantization_config=scalar_quant,
                )
            },
            sparse_vectors_config={
                SPARSE_VECTOR_NAME: models.SparseVectorParams(
                    modifier=models.Modifier.IDF,
                )
            },
            quantization_config=scalar_quant,
        )

    # Create payload indexes idempotently: year (integer), chunk_type, provisions, case_id (keyword)
    index_specs: list[tuple[str, models.PayloadSchemaType]] = [
        ("year", models.PayloadSchemaType.INTEGER),
        ("chunk_type", models.PayloadSchemaType.KEYWORD),
        ("provisions", models.PayloadSchemaType.KEYWORD),
        ("case_id", models.PayloadSchemaType.KEYWORD),
    ]
    for field_name, schema_type in index_specs:
        try:
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=schema_type,
            )
        except Exception as exc:  # pragma: no cover - local mode may log or no-op
            logger.debug("Payload index %s (%s): %s", field_name, schema_type, exc)


def build_chunk_payload(
    meta: JudgmentMetadata,
    entities: ExtractedEntities,
    chunk: JudgmentChunk,
    chunk_provisions: list[str] | None = None,
) -> dict[str, Any]:
    """Construct and validate a point payload dictionary conforming to `docs/parallel/README.md` §2.3."""
    if chunk.chunk_type not in VALID_CHUNK_TYPES:
        raise ValueError(f"Invalid chunk_type {chunk.chunk_type!r}")
    disposal = entities.disposal if entities.disposal in VALID_DISPOSALS else "unknown"
    text_capped = chunk.text[:MAX_CHUNK_CHARS]

    # Merge case-level provisions with any chunk-level provisions while preserving order
    provisions = list(entities.provisions)
    if chunk_provisions:
        for p in chunk_provisions:
            if p not in provisions:
                provisions.append(p)

    payload: dict[str, Any] = {
        "case_id": meta.case_id,
        "title": meta.title,
        "court": meta.court,
        "decision_date": meta.decision_date,
        "year": int(meta.year),
        "citation": meta.citation,
        "judges": list(entities.judges),
        "bench_size": int(entities.bench_size),
        "disposal": disposal,
        "chunk_type": chunk.chunk_type,
        "chunk_index": int(chunk.chunk_index),
        "text": text_capped,
        "provisions": provisions,
        "precedents_cited": list(entities.precedents_cited),
        "source_url": meta.source_url,
        "dataset_version": meta.dataset_version,
    }
    return payload


@dataclass
class PreparedChunkRecord:
    """A chunk paired with its validated contract payload prior to embedding/upsert."""

    point_id: str
    chunk: JudgmentChunk
    payload: dict[str, Any]


def upsert_prepared_chunks(
    client: QdrantClient,
    records: list[PreparedChunkRecord],
    dense_vectors: list[list[float]],
    sparse_vectors: list[SparseVectorData],
    collection_name: str = COLLECTION_NAME,
    batch_size: int = 64,
) -> int:
    """Upsert prepared chunks and their hybrid vectors into `sc_judgments_v1` in batches."""
    if not (len(records) == len(dense_vectors) == len(sparse_vectors)):
        raise ValueError(
            f"Length mismatch: records={len(records)}, dense={len(dense_vectors)}, sparse={len(sparse_vectors)}"
        )

    points: list[models.PointStruct] = []
    for rec, d_vec, s_vec in zip(records, dense_vectors, sparse_vectors):
        expected_id = make_point_id(
            rec.payload["case_id"],
            rec.payload["chunk_type"],
            rec.payload["chunk_index"],
        )
        point_id = rec.point_id or expected_id
        points.append(
            models.PointStruct(
                id=point_id,
                vector={
                    DENSE_VECTOR_NAME: d_vec,
                    SPARSE_VECTOR_NAME: models.SparseVector(
                        indices=s_vec.indices,
                        values=s_vec.values,
                    ),
                },
                payload=rec.payload,
            )
        )

    total_upserted = 0
    for start in range(0, len(points), batch_size):
        batch = points[start : start + batch_size]
        client.upsert(collection_name=collection_name, points=batch, wait=True)
        total_upserted += len(batch)

    logger.info("Upserted %d points into Qdrant collection %s", total_upserted, collection_name)
    return total_upserted
