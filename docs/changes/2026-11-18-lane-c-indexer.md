# 2026-11-18 — Lane C (Antigravity): Offline Supreme Court Corpus Indexer & Hybrid Case Index

## Prompts Received
1. > "You are working on VerdictIQ in this folder (git worktree, branch v3/indexer). Read AGENTS.md, docs/REVISED_MASTER_PLAN.md, docs/parallel/README.md and docs/parallel/ANTIGRAVITY_TASK.md. Execute ONLY the "Prompt A deliverables" section: the offline indexer pipeline on a 200-judgment Supreme Court sample, using Qdrant local mode. Create files only under indexer/, plus your change log at docs/changes/2026-11-18-lane-c-indexer.md. Never touch backend/ or app/. Follow the Qdrant collection contract in docs/parallel/README.md §2.3 exactly: collection name, named vectors, payload fields and provision ID format. Use a separate Python 3.10 environment created with uv for the OpenNyAI models. If OpenNyAI can't be installed, use the documented fallback and record which path you used. Get the tests passing, show the hybrid search demo results for the 498A anticipatory-bail facts, make small commits, and push branch v3/indexer to origin (never lawassist, never main). End with a summary."
2. > "read agents.md and do your task which is assigned to you"

## Context & Governance Alignment
- Working exclusively in git worktree `C:\Users\ParthaShankar\Projects\VerdictIQ-antigravity` on branch `v3/indexer`.
- Reading live coordination files and task board from `C:\Users\ParthaShankar\Projects\LawAssist-clone\docs\parallel\`.
- Creating/editing files strictly under `indexer/**` and `docs/changes/2026-11-18-lane-c-indexer.md` (plus `docs/EVALUATION.md` when reaching evaluation). Never touching `backend/` or `app/`.
- Following `docs/parallel/README.md` §2.1 (canonical act slugs & provision IDs) and §2.3 (Qdrant collection `sc_judgments_v1` contract) to the letter.

---

## Work Log & Task Submissions

### SUBMITTED C-01 — Scaffold: indexer README, Python 3.10 env via uv, deps file, .env.example, .gitignore
- What changed: `indexer/README.md`, `indexer/pyproject.toml`, `indexer/.env.example`, `indexer/.gitignore`, `indexer/verdictiq_indexer/__init__.py`
- How to verify: `python -m uv venv indexer/.venv --python 3.10` and `python -m uv pip install --python indexer/.venv/Scripts/python.exe -e "indexer[dev]"` → installs cleanly on Python 3.10.22; `indexer/.venv/Scripts/python.exe -c "import verdictiq_indexer; print(verdictiq_indexer.__version__)"` prints `0.3.0`.
- Known gaps / unverified data: OpenNyAI (`spacy==3.2.4`) has binary wheel conflicts with modern `qdrant-client`/`fastembed`/`sentence-transformers` on Windows, so the pipeline supports optional OpenNyAI runtime detection and defaults to the documented heading/keyword rhetorical-role segmenter + canonical regex entity extractor fallback.
- New dependencies needed (Captain adds them): none (isolated in `indexer/pyproject.toml` for the offline Python 3.10 environment).

### SUBMITTED C-02 — download.py: SC metadata (parquet) + selected years from AWS Open Data, resumable
- What changed: `indexer/verdictiq_indexer/download.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -c "from verdictiq_indexer.download import download_corpus; recs = download_corpus('2020-2021', limit=200, output_dir='indexer/output'); print(len(recs))"` → downloads/caches `metadata.parquet` for 2020 and 2021, streams `english.tar` to extract 200 English PDFs (100 from 2020, 100 from 2021) into `indexer/output/raw/pdfs/year=YYYY/`, writes `indexer/output/raw/manifest.json`, and prints `200`. Re-running is instant (0 network requests when cached).
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none

### SUBMITTED C-03 — extract.py: PDF → clean text with PyMuPDF
- What changed: `indexer/verdictiq_indexer/extract.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -c "from pathlib import Path; from verdictiq_indexer.extract import extract_pdf_text; pdfs = sorted(Path('indexer/output/raw/pdfs').rglob('*.pdf'))[:5]; print([any('SUPREME COURT REPORTS' in ln for ln in extract_pdf_text(p).splitlines()) for p in pdfs])"` → prints `[False, False, False, False, False]` (zero page headers/footers or SCR margin letters in sampled outputs).
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none

### SUBMITTED C-04 — segment.py: rhetorical roles → chunk_type (documented heuristic fallback)
- What changed: `indexer/verdictiq_indexer/segment.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -c "import json; from pathlib import Path; from verdictiq_indexer.extract import extract_pdf_text; from verdictiq_indexer.segment import segment_judgment, SEGMENTER_BACKEND; m = json.loads(Path('indexer/output/raw/manifest.json').read_text(encoding='utf-8'))[:50]; both = sum({'facts','ratio'}.issubset({s.chunk_type for s in segment_judgment(extract_pdf_text(x['pdf_path']), x.get('headnote_text',''))}) for x in m); print(SEGMENTER_BACKEND, f'{both}/50')"` → prints `heuristic_fallback 50/50` (100% FACTS + RATIO coverage, exceeding the ≥70% threshold). Recorded path: `heuristic_fallback` (heading + discourse marker + positional state machine) because OpenNyAI pins `spacy==3.2.4` which lacks compatible binary wheels alongside modern `qdrant-client`/`fastembed`.
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none

### SUBMITTED C-05 — entities.py: provisions (canonical IDs), precedents cited, judges, bench size, disposal; ≥25 normalizer tests
- What changed: `indexer/verdictiq_indexer/entities.py`, `indexer/tests/test_entities.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -m pytest indexer/tests/test_entities.py -v` → `34 passed` (32 provision normalizer variants across all 12 canonical act slugs in `docs/parallel/README.md` §2.1 including CPC Orders/Sections, hyphenated sub-section letters, `u/s`, `r/w`, and eSCR headnote styles, plus precedent citation, judge, bench size, and disposal extraction tests).
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none

### SUBMITTED C-06 — chunk.py + embed.py: role-aware chunks ≤1500 chars; bge-m3 dense + bm25 sparse
- What changed: `indexer/verdictiq_indexer/chunk.py`, `indexer/verdictiq_indexer/embed.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -c "import numpy as np; from verdictiq_indexer.embed import HybridEmbedder; e = HybridEmbedder(); r = e.embed_hybrid(['Anticipatory bail under Section 438 CrPC in Section 498A IPC FIR']); d = np.array(r.dense[0]); print(d.shape, round(float(np.linalg.norm(d)), 6), len(r.sparse[0].indices))"` → prints `(1024,) 1.0 9` (1024-d L2-normalized `BAAI/bge-m3` dense vector and non-empty `Qdrant/bm25` sparse vector).
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none

### SUBMITTED C-07 — upsert.py + export.py + cli.py: collection sc_judgments_v1 per contract and Parquet side outputs
- What changed: `indexer/verdictiq_indexer/upsert.py`, `indexer/verdictiq_indexer/export.py`, `indexer/verdictiq_indexer/cli.py`, `indexer/verdictiq_indexer/__main__.py`
- How to verify: `.\indexer\.venv\Scripts\python.exe -m pytest indexer/tests/test_segment_chunk_upsert.py -v` and `.\indexer\.venv\Scripts\python.exe -m verdictiq_indexer run --years 2020-2021 --limit 200 --qdrant local` → creates collection `sc_judgments_v1` with named vectors `dense` (1024-d, Cosine, `on_disk=True`) and `bm25` (IDF modifier), `int8` scalar quantization (`quantile=0.99`, `always_ram=True`), payload indexes (`year` integer, `chunk_type`/`provisions`/`case_id` keyword), idempotent `uuid5(NAMESPACE_URL, f"{case_id}|{chunk_type}|{chunk_index}")` point IDs, and exports `indexer/output/cases.parquet` and `indexer/output/citation_edges.parquet`.
- Known gaps / unverified data: none
- New dependencies needed (Captain adds them): none


