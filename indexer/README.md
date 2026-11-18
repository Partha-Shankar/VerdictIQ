# VerdictIQ Offline Supreme Court Corpus Indexer (`v3/indexer`)

Offline ingestion, rhetorical-role segmentation, canonical statutory provision normalization, hybrid dense (`BAAI/bge-m3`) + sparse (`Qdrant/bm25`) embedding, and Qdrant collection builder for the Dattam Labs AWS Open Data `indian-supreme-court-judgments` corpus (CC-BY-4.0).

## 1. Environment Setup (Python 3.10 via `uv`)

From the repository root (`VerdictIQ-antigravity`):

```powershell
# 1. Install Python 3.10 and create the isolated indexer virtual environment
uv python install 3.10
uv venv indexer/.venv --python 3.10

# 2. Install indexer package and test dependencies
uv pip install --python indexer/.venv/Scripts/python.exe -e "indexer[dev]"
```

If `OpenNyAI` (which pins `spacy==3.2.4` and older `torch`) is installed in the Python 3.10 environment, `segment.py` and `entities.py` will automatically detect and use it; otherwise they use the deterministic heading/keyword rhetorical-role segmenter and canonical regex entity extractor fallback.

## 2. Qdrant Collection Contract (`sc_judgments_v1`)

Built strictly per `docs/parallel/README.md` §2.3:
- **Collection name**: `sc_judgments_v1`
- **Dense named vector (`dense`)**: 1024-d, Cosine distance, `BAAI/bge-m3` normalized embeddings, `int8` scalar quantization (`quantile=0.99`, `always_ram=True`), original vectors on disk.
- **Sparse named vector (`bm25`)**: `Qdrant/bm25` via `fastembed` with IDF modifier enabled.
- **Point ID**: `uuid5(NAMESPACE_URL, f"{case_id}|{chunk_type}|{chunk_index}")`
- **Payload schema**:
  - Case metadata: `case_id`, `title`, `court`, `decision_date` (ISO), `year` (`int`), `citation`, `judges` (`list[str]`), `bench_size` (`int`), `disposal` (`allowed | dismissed | partly_allowed | unknown`)
  - Chunk fields: `chunk_type` (`facts | issues | arguments | analysis | ratio | ruling | headnote | other`), `chunk_index` (`int`), `text` (`≤ 1500` chars)
  - Links: `provisions` (`list[str]` canonical IDs per §2.1, e.g. `ipc:498a`, `crpc:438`, `constitution:21`), `precedents_cited` (`list[str]`), `source_url`, `dataset_version`
- **Payload indexes**: `year` (`integer`), `chunk_type` (`keyword`), `provisions` (`keyword`), `case_id` (`keyword`).
- **Side outputs**:
  - `indexer/output/cases.parquet`
  - `indexer/output/citation_edges.parquet`

## 3. Running the 200-Judgment Sample Pipeline (Local Qdrant Mode)

```powershell
cd indexer
.\.venv\Scripts\python.exe -m verdictiq_indexer run --years 2020-2021 --limit 200 --qdrant local
```

## 4. Running the Hybrid Search Demo

```powershell
cd indexer
.\.venv\Scripts\python.exe -m verdictiq_indexer.search_demo
```

Runs hybrid dense + BM25 sparse search fused via Reciprocal Rank Fusion (RRF) using Qdrant `query_points` prefetch for three benchmark fact matrices, including the Section 498A IPC / Section 438 CrPC anticipatory-bail facts from `SAMPLE_INDIAN_LEGAL_CASE_FACTS.md`.

## 5. Running Unit Tests

```powershell
cd indexer
.\.venv\Scripts\python.exe -m pytest -v
```
