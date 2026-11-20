"""
Case index search — VerdictIQ's own Supreme Court corpus in Qdrant (collection sc_judgments_v1).

Hybrid retrieval: dense `BAAI/bge-small-en-v1.5` (384-d, fastembed/ONNX, same model as the
offline indexer) + sparse BM25 (`Qdrant/bm25`), fused with Reciprocal Rank Fusion inside
Qdrant, then grouped by case. Returns each case's best FACTS / RATIO passages and the
dense cosine of those passages to the query (used for measured similarity).

Degrades honestly: if the dense model can't load, it runs BM25-only; if Qdrant is not
configured or unreachable, `search()` raises CaseIndexUnavailable and callers fall back.
"""

from __future__ import annotations

import asyncio
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any
from urllib.parse import quote_plus

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"
DENSE_NAME, SPARSE_NAME = "dense", "bm25"


class CaseIndexUnavailable(RuntimeError):
    """Index not configured / unreachable."""


@dataclass
class CasePassage:
    chunk_type: str
    text: str
    dense_cosine: float | None = None


@dataclass
class CaseHit:
    case_id: str
    title: str
    court: str
    decision_date: str
    citation: str
    judges: list[str]
    disposal: str
    provisions: list[str]
    precedents_cited: list[str]
    rrf_score: float
    passages: list[CasePassage] = field(default_factory=list)

    def passage(self, kind: str) -> CasePassage | None:
        return next((p for p in self.passages if p.chunk_type == kind), None)

    @property
    def kanoon_search_url(self) -> str:
        """Public link a lawyer can open (Kanoon search by exact title)."""
        return "https://indiankanoon.org/search/?formInput=" + quote_plus(f'"{self.title}"')


# Render's free instance has 512 MB. Two searches starting together (e.g. Find cases runs the catalogue and the
# case index in parallel threads) must not build two copies of a model or run two ONNX passes at once.
_MODEL_LOCK = threading.Lock()
_EMBED_LOCK = threading.RLock()
_QUERY_LOCK = threading.Lock()
_QUERY_CACHE: OrderedDict[str, tuple[list[int], list[float], list[float] | None]] = OrderedDict()
_QUERY_CACHE_SIZE = 256


def _dense_model() -> Any | None:
    with _MODEL_LOCK:
        return _build_dense_model()


def _sparse_model() -> Any:
    with _MODEL_LOCK:
        return _build_sparse_model()


@lru_cache(maxsize=1)
def _build_dense_model() -> Any | None:
    if not settings.case_index_dense:
        logger.info("Dense case-index embeddings disabled (CASE_INDEX_DENSE=false); using BM25 only")
        return None
    try:
        from fastembed import TextEmbedding

        return TextEmbedding(model_name=DENSE_MODEL, threads=2, cache_dir=settings.fastembed_cache_dir)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Dense model unavailable; case index will use BM25 only", error=str(exc)[:200])
        return None


@lru_cache(maxsize=1)
def _build_sparse_model() -> Any:
    from fastembed import SparseTextEmbedding

    return SparseTextEmbedding(model_name=SPARSE_MODEL, cache_dir=settings.fastembed_cache_dir)


@lru_cache(maxsize=1)
def _client() -> Any:
    from qdrant_client import QdrantClient

    return QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=20)


def _query_cached(text: str) -> tuple[list[int], list[float], list[float] | None] | None:
    with _QUERY_LOCK:
        hit = _QUERY_CACHE.get(text)
        if hit is not None:
            _QUERY_CACHE.move_to_end(text)
        return hit


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class CaseIndexService:
    def is_configured(self) -> bool:
        return bool(settings.qdrant_url and settings.qdrant_api_key)

    def embed_dense(self, texts: list[str]) -> list[list[float]] | None:
        model = _dense_model()
        if model is None:
            return None
        # Small batches keep ONNX scratch memory low (~+60 MB vs ~+115 MB at the default batch size),
        # which matters on Render's 512 MB free instance; one pass at a time for the same reason.
        with _EMBED_LOCK:
            return [list(map(float, v)) for v in model.embed(texts, batch_size=4)]

    def query_vectors(self, text: str) -> tuple[list[int], list[float], list[float] | None]:
        """BM25 (indices, values) and dense vector for a search query, computed once and cached."""
        hit = _query_cached(text)
        if hit is not None:
            return hit
        with _EMBED_LOCK:
            hit = _query_cached(text)  # a parallel search may have just embedded the same query
            if hit is not None:
                return hit
            sparse = next(iter(_sparse_model().query_embed(text)))
            dense = self.embed_dense([text])
            out = (list(map(int, sparse.indices)), list(map(float, sparse.values)), dense[0] if dense else None)
        with _QUERY_LOCK:
            _QUERY_CACHE[text] = out
            while len(_QUERY_CACHE) > _QUERY_CACHE_SIZE:
                _QUERY_CACHE.popitem(last=False)
        return out

    async def search(self, query: str, limit_cases: int = 12, year_from: int | None = None) -> list[CaseHit]:
        if not self.is_configured():
            raise CaseIndexUnavailable("Case index (Qdrant) is not configured")
        try:
            return await asyncio.to_thread(self._search_sync, query, limit_cases, year_from)
        except CaseIndexUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Case index search failed", error=str(exc)[:300])
            raise CaseIndexUnavailable(str(exc)[:200]) from exc

    def _search_sync(self, query: str, limit_cases: int, year_from: int | None) -> list[CaseHit]:
        from qdrant_client import models

        client = _client()
        indices, values, dense_vec = self.query_vectors(query)
        sparse_vec = models.SparseVector(indices=indices, values=values)
        dense = [dense_vec] if dense_vec is not None else None
        flt = (
            models.Filter(must=[models.FieldCondition(key="year", range=models.Range(gte=year_from))])
            if year_from else None
        )
        prefetch = [models.Prefetch(query=sparse_vec, using=SPARSE_NAME, limit=80, filter=flt)]
        if dense:
            prefetch.append(models.Prefetch(query=dense[0], using=DENSE_NAME, limit=80, filter=flt))
        result = client.query_points(
            collection_name=settings.case_index_collection,
            prefetch=prefetch,
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit_cases * 6,
            with_payload=True,
            with_vectors=[DENSE_NAME] if dense else False,
        )
        cases: dict[str, CaseHit] = {}
        for point in result.points:
            p = point.payload or {}
            cid = str(p.get("case_id", ""))
            if not cid:
                continue
            hit = cases.get(cid)
            if hit is None:
                if len(cases) >= limit_cases:
                    continue
                hit = cases[cid] = CaseHit(
                    case_id=cid,
                    title=str(p.get("title", "")),
                    court=str(p.get("court", "Supreme Court of India")),
                    decision_date=str(p.get("decision_date", "")),
                    citation=str(p.get("citation", "")),
                    judges=list(p.get("judges") or []),
                    disposal=str(p.get("disposal", "unknown")),
                    provisions=list(p.get("provisions") or []),
                    precedents_cited=list(p.get("precedents_cited") or []),
                    rrf_score=float(point.score or 0.0),
                )
            kind = str(p.get("chunk_type", "other"))
            if hit.passage(kind) is None:
                vec = None
                if dense and isinstance(point.vector, dict) and DENSE_NAME in point.vector:
                    vec = _cosine(dense[0], point.vector[DENSE_NAME])
                hit.passages.append(CasePassage(chunk_type=kind, text=str(p.get("text", "")), dense_cosine=vec))
        return list(cases.values())

    async def latest_cases(self, limit: int = 8) -> list[dict[str, Any]]:
        """The most recent judgments in the index (by decision date), one entry per case."""
        if not self.is_configured():
            raise CaseIndexUnavailable("Case index (Qdrant) is not configured")
        try:
            return await asyncio.to_thread(self._latest_sync, limit)
        except CaseIndexUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("Latest-cases scroll failed", error=str(exc)[:300])
            raise CaseIndexUnavailable(str(exc)[:200]) from exc

    def _latest_sync(self, limit: int) -> list[dict[str, Any]]:
        from qdrant_client import models

        client = _client()
        roles = models.FieldCondition(key="chunk_type", match=models.MatchAny(any=["headnote", "ratio", "facts"]))
        try:  # newest years first (needs the integer payload index on `year`)
            points, _ = client.scroll(
                collection_name=settings.case_index_collection,
                scroll_filter=models.Filter(must=[roles]),
                order_by=models.OrderBy(key="year", direction=models.Direction.DESC),
                limit=limit * 16,
                with_payload=True,
                with_vectors=False,
            )
        except Exception:  # noqa: BLE001 — older servers: filter on the latest years instead
            from datetime import date

            recent = models.FieldCondition(key="year", range=models.Range(gte=date.today().year - 2))
            points, _ = client.scroll(
                collection_name=settings.case_index_collection,
                scroll_filter=models.Filter(must=[roles, recent]),
                limit=limit * 40,
                with_payload=True,
                with_vectors=False,
            )
        prefer = {"headnote": 0, "ratio": 1, "facts": 2}
        cases: dict[str, dict[str, Any]] = {}
        for point in points:
            p = point.payload or {}
            cid = str(p.get("case_id", ""))
            if not cid:
                continue
            kind = str(p.get("chunk_type", ""))
            text = " ".join(str(p.get("text", "")).split())
            entry = cases.get(cid)
            if entry is None:
                title = str(p.get("title", ""))
                cases[cid] = entry = {
                    "caseId": cid,
                    "title": title,
                    "court": str(p.get("court", "") or "Supreme Court of India"),
                    "decisionDate": str(p.get("decision_date", "")),
                    "year": p.get("year"),
                    "citation": str(p.get("citation", "")),
                    "disposal": str(p.get("disposal", "unknown")),
                    "provisions": list(p.get("provisions") or [])[:6],
                    "snippet": text[:260],
                    "snippetRole": kind,
                    "url": "https://indiankanoon.org/search/?formInput=" + quote_plus(f'"{title}"'),
                }
            elif prefer.get(kind, 9) < prefer.get(entry["snippetRole"], 9):
                entry["snippet"], entry["snippetRole"] = text[:260], kind
        ordered = sorted(cases.values(), key=lambda c: c["decisionDate"], reverse=True)
        return ordered[:limit]

    async def fetch_case_passages(self, case_id: str) -> list[CasePassage]:
        """All stored passages of one case (for reading / grounding)."""
        if not self.is_configured():
            raise CaseIndexUnavailable("Case index (Qdrant) is not configured")

        def _scroll() -> list[CasePassage]:
            from qdrant_client import models

            points, _ = _client().scroll(
                collection_name=settings.case_index_collection,
                scroll_filter=models.Filter(must=[models.FieldCondition(key="case_id", match=models.MatchValue(value=case_id))]),
                limit=32,
                with_payload=True,
            )
            ordered = sorted(points, key=lambda pt: (str(pt.payload.get("chunk_type")), int(pt.payload.get("chunk_index", 0))))
            return [CasePassage(chunk_type=str(pt.payload.get("chunk_type")), text=str(pt.payload.get("text", ""))) for pt in ordered]

        return await asyncio.to_thread(_scroll)


async def fetch_case_meta(case_id: str) -> dict[str, Any] | None:
    """Case-level payload (title, citation, disposal, provisions, precedents_cited) for one case."""
    if not CaseIndexService().is_configured():
        raise CaseIndexUnavailable("Case index (Qdrant) is not configured")

    def _one() -> dict[str, Any] | None:
        from qdrant_client import models

        points, _ = _client().scroll(
            collection_name=settings.case_index_collection,
            scroll_filter=models.Filter(must=[models.FieldCondition(key="case_id", match=models.MatchValue(value=case_id))]),
            limit=1,
            with_payload=True,
        )
        return dict(points[0].payload) if points else None

    return await asyncio.to_thread(_one)


case_index_service = CaseIndexService()
