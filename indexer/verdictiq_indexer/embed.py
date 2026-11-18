"""Hybrid dense (`BAAI/bge-m3`) + sparse (`Qdrant/bm25`) batch embedder.

Follows `docs/parallel/README.md` §2.3:
- Dense vector `dense`: 1024-d, Cosine distance, model `BAAI/bge-m3`, L2-normalized.
- Sparse vector `bm25`: `fastembed` `Qdrant/bm25` (indices + values).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import numpy as np
from fastembed import SparseTextEmbedding
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

DEFAULT_DENSE_MODEL = "BAAI/bge-m3"
DEFAULT_SPARSE_MODEL = "Qdrant/bm25"
DENSE_DIM = 1024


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


class HybridEmbedder:
    """Loads `BAAI/bge-m3` (dense 1024-d normalized) and `Qdrant/bm25` (sparse) once and embeds in batches."""

    def __init__(
        self,
        dense_model_name: str = DEFAULT_DENSE_MODEL,
        sparse_model_name: str = DEFAULT_SPARSE_MODEL,
        max_seq_length: int = 512,
        device: str | None = None,
    ) -> None:
        self.dense_model_name = dense_model_name
        self.sparse_model_name = sparse_model_name
        self.max_seq_length = max_seq_length
        self.device = device
        self._dense_model: SentenceTransformer | None = None
        self._sparse_model: SparseTextEmbedding | None = None

    @property
    def dense_model(self) -> SentenceTransformer:
        if self._dense_model is None:
            logger.info("Loading dense embedding model %s...", self.dense_model_name)
            model = SentenceTransformer(self.dense_model_name, device=self.device)
            # Chunks are capped at 1500 chars (~330 tokens); capping max_seq_length=512
            # avoids 8192-token quadratic attention overhead on CPU without truncating chunks.
            model.max_seq_length = self.max_seq_length
            self._dense_model = model
        return self._dense_model

    @property
    def sparse_model(self) -> SparseTextEmbedding:
        if self._sparse_model is None:
            logger.info("Loading sparse BM25 model %s...", self.sparse_model_name)
            self._sparse_model = SparseTextEmbedding(model_name=self.sparse_model_name)
        return self._sparse_model

    def embed_dense(self, texts: list[str], batch_size: int = 16, show_progress: bool = False) -> list[list[float]]:
        """Compute L2-normalized 1024-d `BAAI/bge-m3` dense embeddings."""
        if not texts:
            return []
        vecs = self.dense_model.encode(
            texts,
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
        # Ensure strict unit norm
        norms = np.linalg.norm(vecs_np, axis=1, keepdims=True)
        norms = np.where(norms > 0, norms, 1.0)
        vecs_np = vecs_np / norms
        return vecs_np.tolist()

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
