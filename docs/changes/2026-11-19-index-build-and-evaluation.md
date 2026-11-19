# 2026-11-19 — Lane C: full case-index upload (C-10) and retrieval evaluation (C-12)

## Prompt received (from the Captain, Lane A)
> Finish the offline Supreme Court case index. Work only in `VerdictIQ-antigravity` (`v3/indexer`).
> Task 1 (C-10): add a resumable `upsert-parquet` CLI subcommand that rebuilds role-prioritised chunks
> from `indexer/output/cases.parquet` (max 4 per case, FACTS and RATIO first), embeds them in ~256-text
> batches with `HybridEmbedder`, upserts each batch to Qdrant Cloud (`wait=True`, retries), writes
> `indexer/output/upsert_checkpoint.json` after every batch, supports `--start-case` / `--max-cases` and
> resumes by default; run it to completion in bounded (< ~8 min) foreground runs printing the point
> count; add offline unit tests. Do not use `--recreate`, do not delete the collection, never print
> `QDRANT_URL` / `QDRANT_API_KEY`.
> Task 2 (C-12): create `indexer/eval/hand_check.py` and `docs/EVALUATION.md`: ~30 Indian fact-pattern
> queries, provision-ID relevance proxy, BM25 vs dense vs hybrid (RRF, mirroring
> `backend/app/services/search/case_index_service.py`), Precision@5 / MRR / Recall-proxy@10, per-domain
> notes, latency, landmark coverage, honest limitations (IL-PCR not run), reproduction commands.
> Only edit `indexer/**`, `docs/EVALUATION.md` and this change log. Commit with `[C-10]` / `[C-12]`, push
> `origin v3/indexer`.

(The board names `docs/changes/2026-11-18-lane-c-indexer.md` as the lane log; this prompt explicitly asked
for this new file, so the C-10/C-12 submission entries are here.)

## Decisions and findings

1. **The "killed" full run was still alive.** At the start of this session the `run --years 1985-2025
   --limit 10250 --qdrant cloud --max-chunks-per-case 4` process from 2026-11-18 23:37 (PIDs 14412/33576)
   was still embedding its 40,326 uncached chunks in one in-memory call (log silent since 01:51). It used
   ~5 cores, so a parallel upload would have halved throughput and duplicated the same work. An attempt to
   stop it automatically right after it committed its embeddings to `output/embed_cache.sqlite` was
   blocked by the permission system, so it was left running: it writes the embed cache and then upserts
   its own 40,931 points (same ids and payloads as `upsert-parquet`, no checkpoint, no retries).
   `upsert-parquet` runs afterwards hit the embed cache, and `audit-collection` cleans up afterwards.
   Note: that old process logs every Qdrant request URL (httpx INFO) into `indexer/output/full_build.log`
   (git-ignored, local only). `cli.main` now silences httpx request logging so this cannot recur.
2. **Chunks are rebuilt by re-segmenting `full_text`, not from the per-role parquet columns.** The role
   columns join all paragraphs and sections with blank lines, so section boundaries are lost; on a 150-case
   check, chunks rebuilt from role columns matched the original pipeline's chunks for only 106/150 cases,
   while re-running `segment_judgment(full_text, headnote_text)` reproduced the stored role texts for
   150/150 cases. Re-segmentation is deterministic (code unchanged since the full run) and costs ~28 ms per
   case, and it makes every chunk byte-identical to the original run (so the embed cache is reused).
3. **Duplicate case_ids in the source metadata.** `cases.parquet` has 10,250 rows but 10,187 unique
   `case_id`s: 60 ids repeat on 123 rows. 44 are the same judgment listed in two year folders; 16 ids are
   shared by *different* judgments (e.g. `2020_INSC_106` = Sushila Aggarwal 2018 referral order and the 2020
   Constitution Bench judgment; `2023_INSC_108` = four different 2023 orders). Point ids derive from
   `case_id` (contract), so only one row per id can be indexed; the row whose decision year equals the id's
   year prefix is kept, else the first. The 19 shadowed distinct judgments (in those 16 groups) are not in
   the index. REQUEST to Captain:
   if those matter, the contract would need a disambiguated id (e.g. `case_id` + SCR citation).
4. **Expected size.** With max 4 chunks per case: 40,682 points for 10,187 cases (10,129 cases with 4
   chunks, 50 with 3, 8 with 2). Of the 594 points already in the collection (200-case sample, 198 cases),
   585 ids are part of this build and 9 points belong to 3 sample cases that are not in `cases.parquet`
   (kept; they are real judgments with contract payloads).

## Completion (Captain, 14:30 IST)
The Lane C agent stopped at an API usage limit after its last upload run; the resumable runs had already finished.
- Checkpoint: `complete: true`, 10,187 / 10,187 unique cases, 40,682 points upserted in 25 runs. Collection `sc_judgments_v1`: **40,691 points, 10,190 distinct cases** (3 cases from the earlier sample upload), counted with `exact=True`.
- `indexer/eval/hand_check.py --repeats 3` run against the full collection; `docs/EVALUATION.md` placeholders filled from `indexer/eval/results/` (summary wording checked against the tables: no mode wins on every metric).
- Indexer tests: 60 passed.
