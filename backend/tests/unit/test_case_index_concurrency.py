"""Parallel searches must share one model and one embedding pass (Render's 512 MB instance)."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from app.services.search import case_index_service as cis


def test_parallel_queries_build_models_once_and_embed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    builds = {"dense": 0, "sparse": 0}
    passes = {"dense": 0, "active": 0, "max_active": 0}

    class Dense:
        def embed(self, texts, batch_size=4):  # noqa: ANN001
            passes["dense"] += 1
            passes["active"] += 1
            passes["max_active"] = max(passes["max_active"], passes["active"])
            time.sleep(0.05)
            passes["active"] -= 1
            return [[0.1, 0.2, 0.3] for _ in texts]

    class Sparse:
        def query_embed(self, text):  # noqa: ANN001
            yield SimpleNamespace(indices=[1, 2], values=[0.5, 0.25])

    def build_dense():
        builds["dense"] += 1
        time.sleep(0.05)
        return Dense()

    def build_sparse():
        builds["sparse"] += 1
        return Sparse()

    cache: dict = {}

    def once(name, fn):
        def get():
            if name not in cache:
                cache[name] = fn()
            return cache[name]
        return get

    monkeypatch.setattr(cis, "_build_dense_model", once("dense", build_dense))
    monkeypatch.setattr(cis, "_build_sparse_model", once("sparse", build_sparse))
    monkeypatch.setattr(cis, "_QUERY_CACHE", type(cis._QUERY_CACHE)())

    results = []
    threads = [threading.Thread(target=lambda: results.append(cis.case_index_service.query_vectors("anticipatory bail 498A"))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert builds == {"dense": 1, "sparse": 1}
    assert passes["dense"] == 1, "the same query is embedded once"
    assert passes["max_active"] == 1
    assert all(r == ([1, 2], [0.5, 0.25], [0.1, 0.2, 0.3]) for r in results)

    cis.case_index_service.query_vectors("a different query")
    assert passes["dense"] == 2
