"""Hybrid dense (`BAAI/bge-m3`) + sparse (`Qdrant/bm25`) batch embedder.

Follows `docs/parallel/README.md` §2.3:
- Dense vector `dense`: 1024-d, Cosine distance, model `BAAI/bge-m3`, L2-normalized.
- Sparse vector `bm25`: `fastembed` `Qdrant/bm25` (indices + values).
- Includes a local SQLite content-addressable cache (`indexer/output/embed_cache.sqlite`)
  so re-runs and resumable indexing do not re-compute identical `BAAI/bge-m3` embeddings on CPU.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from fastembed import SparseTextEmbedding
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

DEFAULT_DENSE_MODEL = "BAAI/bge-m3"
DEFAULT_SPARSE_MODEL = "Qdrant/bm25"
DENSE_DIM = 1024
INDEXER_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class SparseVectorData:
    """Sparse BM25 vector representation matching Qdrant SparseVector(indices, values)."""

    indices: list[int]
    values: list[float]


@dataclass
class HybridEmbeddings:
    """Paired dense (N, 1024) and sparse BM25 (N,) embeddings for a batch of texts."""

    dense: list[list[float]]
    sparse: list[SparseVectorData]


def _cache_key(model_name: str, text: str) -> str:
    h = hashlib.sha256()
    h.update(f"{model_name}|".encode("utf-8"))
    h.update(text.encode("utf-8"))
    return h.hexdigest()


class HybridEmbedder:
    """Loads `BAAI/bge-m3` (dense 1024-d normalized) and `Qdrant/bm25` (sparse) once and embeds in batches."""

    def __init__(
        self,
        dense_model_name: str = DEFAULT_DENSE_MODEL,
        sparse_model_name: str = DEFAULT_SPARSE_MODEL,
        max_seq_length: int = 256,
        device: str | None = None,
        cache_path: Path | str | None = None,
    ) -> None:
        self.dense_model_name = dense_model_name
        self.sparse_model_name = sparse_model_name
        self.max_seq_length = max_seq_length
        self.device = device
        self.cache_path = (
            Path(cache_path)
            if cache_path is not None
            else (INDEXER_ROOT / "output" / "embed_cache.sqlite")
        )
        self._dense_model: SentenceTransformer | None = None
        self._sparse_model: SparseTextEmbedding | None = None

    def _init_cache_db(self) -> sqlite3.Connection:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.cache_path))
        conn.execute(
            "CREATE TABLE IF NOT EXISTS dense_cache (key TEXT PRIMARY KEY, vec BLOB NOT NULL)"
        )
        return conn

    @property
    def dense_model(self) -> SentenceTransformer:
        if self._dense_model is None:
            if self.device is None and not torch.cuda.is_available():
                torch.set_num_threads(min(6, os.cpu_count() or 4))
            logger.info("Loading dense embedding model %s...", self.dense_model_name)
            model = SentenceTransformer(self.dense_model_name, device=self.device)
            model.max_seq_length = self.max_seq_length
            self._dense_model = model
        return self._dense_model

    @property
    def sparse_model(self) -> SparseTextEmbedding:
        if self._sparse_model is None:
            logger.info("Loading sparse BM25 model %s...", self.sparse_model_name)
            self._sparse_model = SparseTextEmbedding(model_name=self.sparse_model_name)
        return self._sparse_model

    def embed_dense(
        self,
        texts: list[str],
        batch_size: int = 16,
        show_progress: bool = False,
    ) -> list[list[float]]:
        """Compute L2-normalized 1024-d `BAAI/bge-m3` dense embeddings with disk caching."""
        if not texts:
            return []

        keys = [_cache_key(self.dense_model_name, t) for t in texts]
        results: list[list[float] | None] = [None] * len(texts)
        missing_indices: list[int] = []
        missing_texts: list[str] = []

        conn = self._init_cache_db()
        try:
            cur = conn.cursor()
            # Lookup cached embeddings
            for idx, k in enumerate(keys):
                row = cur.execute("SELECT vec FROM dense_cache WHERE key = ?", (k,)).fetchone()
                if row is not None:
                    arr = np.frombuffer(row[0], dtype=np.float32)
                    if arr.shape == (DENSE_DIM,):
                        results[idx] = arr.tolist()
                        continue
                missing_indices.append(idx)
                missing_texts.append(texts[idx])

            if missing_texts:
                logger.info(
                    "Computing BAAI/bge-m3 embeddings for %d/%d uncached texts...",
                    len(missing_texts),
                    len(texts),
                )
                vecs = self.dense_model.encode(
                    missing_texts,
                    batch_size=batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=show_progress,
                    convert_to_numpy=True,
                )
                vecs_np = np.asarray(vecs, dtype=np.float32)
                if vecs_np.ndim == 1:
                    vecs_np = vecs_np.reshape(1, -1)
                if vecs_np.shape[1] != DENSE_DIM:
                    raise ValueError(f"Expected {DENSE_DIM}-d dense vectors, got shape {vecs_np.shape}")
                norms = np.linalg.norm(vecs_np, axis=1, keepdims=True)
                norms = np.where(norms > 0, norms, 1.0)
                vecs_np = (vecs_np / norms).astype(np.float32)

                to_insert: list[tuple[str, bytes]] = []
                for m_idx, vec_row in zip(missing_indices, vecs_np):
                    results[m_idx] = vec_row.tolist()
                    to_insert.append((keys[m_idx], vec_row.tobytes()))

                conn.executemany(
                    "INSERT OR REPLACE INTO dense_cache (key, vec) VALUES (?, ?)",
                    to_insert,
                )
                conn.commit()
        finally:
            conn.close()

        return [r for r in results if r is not None]

    def embed_sparse(self, texts: list[str], batch_size: int = 64) -> list[SparseVectorData]:
        """Compute `Qdrant/bm25` sparse vectors via fastembed."""
        if not texts:
            return []
        results: list[SparseVectorData] = []
        for sp in self.sparse_model.embed(texts, batch_size=batch_size):
            indices = [int(i) for i in sp.indices.tolist()]
            values = [float(v) for v in sp.values.tolist()]
            results.append(SparseVectorData(indices=indices, values=values))
        return results

    def embed_hybrid(
        self,
        texts: list[str],
        dense_batch_size: int = 16,
        sparse_batch_size: int = 64,
        show_progress: bool = False,
    ) -> HybridEmbeddings:
        """Compute both dense `BAAI/bge-m3` and sparse `Qdrant/bm25` vectors for `texts`."""
        dense_vecs = self.embed_dense(texts, batch_size=dense_batch_size, show_progress=show_progress)
        sparse_vecs = self.embed_sparse(texts, batch_size=sparse_batch_size)
        return HybridEmbeddings(dense=dense_vecs, sparse=sparse_vecs)
