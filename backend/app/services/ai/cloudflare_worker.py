"""
Client for the VerdictIQ AI Worker (workers/verdictiq-ai) — Cloudflare Workers AI.

  rerank(query, documents) → relevance scores from @cf/baai/bge-reranker-base
  embed(texts, model)      → bge-small-en-v1.5 (384-d, same model as the case index) or bge-m3 (multilingual)
  chat(messages)           → @cf/meta/llama-3.3-70b-instruct-fp8-fast (last fallback language model)

Fails soft: every call returns None when the Worker is not configured, unreachable, out of its free daily
allowance, or slow — callers keep working without the extra (e.g. results stay in their original order).
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# After a failure, skip the Worker briefly instead of paying its timeout on every request.
_COOLDOWN_SECONDS = 60.0
_state: dict[str, float] = {"down_until": 0.0}


def worker_key() -> str:
    """Explicit CF_AI_WORKER_KEY, else derived from the Qdrant API key (same derivation as the Worker's VQ_KEY)."""
    if settings.cf_ai_worker_key:
        return settings.cf_ai_worker_key
    if settings.qdrant_api_key:
        return hashlib.sha256(("verdictiq-ai-worker:" + settings.qdrant_api_key).encode()).hexdigest()[:40]
    return ""


def is_configured() -> bool:
    return bool(settings.cf_ai_worker_url and worker_key())


async def _post(path: str, body: dict[str, Any], timeout: float) -> dict[str, Any] | None:
    if not is_configured() or time.monotonic() < _state["down_until"]:
        return None
    url = settings.cf_ai_worker_url.rstrip("/") + path
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(url, json=body, headers={"x-vq-key": worker_key(), "user-agent": "verdictiq-backend/1.0"})
        if r.status_code == 200:
            return r.json()
        logger.warning("Cloudflare AI Worker call failed", path=path, status=r.status_code, body=r.text[:200])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cloudflare AI Worker unreachable", path=path, error=str(exc)[:200])
    _state["down_until"] = time.monotonic() + _COOLDOWN_SECONDS
    return None


async def rerank(query: str, documents: list[str], timeout: float = 6.0) -> list[float] | None:
    """Relevance score per document (same order as given), or None."""
    if not query.strip() or not documents:
        return None
    data = await _post("/rerank", {"query": query[:1000], "documents": [d[:4000] for d in documents[:50]]}, timeout)
    if not data:
        return None
    scores = [0.0] * min(len(documents), 50)
    for item in data.get("results", []):
        idx = int(item.get("index", -1))
        if 0 <= idx < len(scores):
            scores[idx] = float(item.get("score") or 0.0)
    return scores


async def embed(texts: list[str], model: str = "small", timeout: float = 8.0) -> list[list[float]] | None:
    data = await _post("/embed", {"texts": texts[:64], "model": model}, timeout)
    return data.get("vectors") if data else None


async def chat(messages: list[dict[str, str]], max_tokens: int = 900, temperature: float = 0.2, timeout: float = 40.0) -> str | None:
    data = await _post("/chat", {"messages": messages, "maxTokens": max_tokens, "temperature": temperature}, timeout)
    text = (data or {}).get("text")
    return text if isinstance(text, str) and text.strip() else None
