# VerdictIQ Offline Supreme Court Corpus Indexer (`v3/indexer`)

Offline ingestion, rhetorical-role segmentation, canonical statutory provision normalization, hybrid dense (`BAAI/bge-small-en-v1.5`, 384-d via fastembed/ONNX) + sparse (`Qdrant/bm25`) embedding, and Qdrant collection builder for the Dattam Labs AWS Open Data `indian-supreme-court-judgments` corpus (CC-BY-4.0).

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
- **Dense named vector (`dense`)**: 384-d, Cosine distance, `BAAI/bge-small-en-v1.5` normalized embeddings (fastembed/ONNX; the backend embeds queries with the same model), `int8` scalar quantization (`quantile=0.99`, `always_ram=True`), original vectors on disk.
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

## 6. Full Corpus Upload from `cases.parquet` (resumable, C-10)

The `run` command embeds everything in memory and upserts only at the end. For the full corpus, first
build `indexer/output/cases.parquet` with `run`, then upload it in checkpointed batches:

```powershell
cd indexer
# Each invocation processes up to 1200 cases and resumes from output/upsert_checkpoint.json
.\.venv\Scripts\python.exe -m verdictiq_indexer upsert-parquet --qdrant cloud --max-cases 1200
# Re-run until the printed summary says "complete": true; it prints the Qdrant point count each time.
```

- Rows are de-duplicated by `case_id` (the row whose decision year matches the id's year prefix wins).
- Chunks are rebuilt exactly as `run` builds them: `segment_judgment(full_text)` -> `chunk_sections(max 4 per case, FACTS/RATIO first)` -> `build_chunk_payload`.
- Each batch (~256 texts, whole cases only) is embedded with `HybridEmbedder` (SQLite embed cache), upserted with `wait=True` (retries on 429/5xx/timeouts), then the checkpoint is written atomically.
- Options: `--start-case N` (position in the de-duplicated case list), `--max-cases N`, `--batch-size`, `--no-resume`, `--qdrant local|memory|cloud`.
- Point ids are deterministic, so any range can be re-run safely.

Check the collection against the parquet build (missing / stale / extra points):

```powershell
.\.venv\Scripts\python.exe -m verdictiq_indexer audit-collection --qdrant cloud
# --delete-stale removes only points whose case_id is in the parquet but whose id the current build does not produce
```

## 7. Retrieval Evaluation (C-12)

```powershell
# from the repository root
indexer\.venv\Scripts\python.exe indexer/eval/hand_check.py
```

Runs 31 fact-pattern queries in BM25-only, dense-only and hybrid (RRF) modes against the live collection,
scores them with a provision-ID relevance proxy, checks landmark coverage, and writes
`indexer/eval/results/hand_check_results.json` + `hand_check_tables.md`. See `docs/EVALUATION.md`.
