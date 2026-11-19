# VerdictIQ — Case-Index Retrieval Evaluation (C-12)

Lane C (offline indexer), 2026-11-19. This report evaluates the Supreme Court case index that the backend
queries in production (Qdrant collection `sc_judgments_v1`). Every number below was produced by
`indexer/eval/hand_check.py` against the live collection; the raw per-query output is committed in
`indexer/eval/results/hand_check_results.json`.

**Read this first: the relevance labels are a proxy, not human judgements** (Section 3.2). The numbers say
how often the retrieved judgments deal with the statutory provision the query is about. They do not say
whether a judgment answers the legal question, and they are not comparable with published IR benchmarks.

## Summary

Measured on 2026-11-19 against the live collection (**40,691 points, 10,190 Supreme Court judgments, 1985–2025**), 31 hand-written fact-pattern queries, provision-ID relevance proxy (Section 3.2):

| Mode | Precision@5 | MRR@10 |
|---|---|---|
| BM25 only | 0.832 | 0.903 |
| Dense only | 0.826 | 0.930 |
| **Hybrid (RRF, used in production)** | **0.877** | **0.919** |

- No mode wins on every metric: hybrid has the best Precision@5 (0.877), dense-only the best MRR@10
  (0.930) and BM25-only the best Recall-proxy@10 (0.847 vs 0.828 hybrid; Section 4). With 31 queries and
  proxy labels the differences are small and **not statistically tested**; they are not a general result.
- Weakest domains for hybrid (single or few queries each): motor accident compensation (P@5 0.40),
  evidence / dying declarations (0.60), constitutional writs and fraud (0.70). Cheque dishonour, arbitration,
  homicide, dowry, quashing and sexual-offence queries scored 1.00 (Section 5).
- Landmark coverage is limited by the 250-per-year sample: e.g. *Rangappa v. Sri Mohan* (2010) and *Joseph
  Shine v. Union of India* (2018) exist in the source metadata but are **not** in the index (Section 6).


## 1. What was indexed

| Item | Value |
|---|---|
| Source | AWS Open Data `indian-supreme-court-judgments` (Dattam Labs), licence CC-BY-4.0; English PDFs + per-year `metadata.parquet` from `s3://indian-supreme-court-judgments` (ap-south-1) |
| Years | 1985–2025 (41 years) |
| Selection | 250 judgments per year (10,250 PDFs) out of 30,440 metadata rows for those years (~34%). Within a year, rows whose title / metadata text matches a keyword list (`SAMPLE_PRIORITY_KEYWORDS` in `download.py`: 498A, anticipatory bail, s.138 NI Act, s.482, murder, Article 21, arbitration, land acquisition, ...) are taken first, in metadata order. This is a keyword-prioritised sample, **not** the full Supreme Court corpus and not a random sample |
| De-duplication | The source metadata repeats some `case_id`s: 60 ids occur on 123 of the 10,250 rows (44 are the same judgment listed under two years; 16 ids are attached to different judgments (19 judgments end up shadowed), e.g. `2020_INSC_106` to both the 2018 referral order and the 2020 Constitution Bench judgment in *Sushila Aggarwal*). Point ids derive from `case_id`, so one row per id is indexed: the row whose decision year equals the id's year prefix, else the first. Result: **10,187 unique cases** |
| Text extraction | PyMuPDF, page headers/footers and SCR margin letters stripped (`extract.py`) |
| Rhetorical roles | Deterministic heading/discourse-marker segmenter (`segment.py`, `heuristic_fallback`; OpenNyAI could not be installed alongside the current stack). FACTS + RATIO found in 98.4% of judgments (full-build log) |
| Chunking | Role-aware chunks of ≤1,500 characters with 150-character overlap; **at most 4 chunks per judgment**, picked round-robin in role priority FACTS, RATIO, HEADNOTE, ISSUES, RULING, ANALYSIS, ARGUMENTS, OTHER. So each judgment is represented by roughly its first FACTS, RATIO, HEADNOTE and one more passage, not its full text |
| Dense vector `dense` | `BAAI/bge-small-en-v1.5`, 384-d, cosine, via fastembed (ONNX); int8 scalar quantization, originals on disk |
| Sparse vector `bm25` | fastembed `Qdrant/bm25`, Qdrant IDF modifier |
| Payload | `case_id, title, court, decision_date, year, citation, judges, bench_size, disposal, chunk_type, chunk_index, text, provisions, precedents_cited, source_url, dataset_version` |

### 1.1 Collection as measured

| Item | Value |
|---|---|
| Points | 40,691 |
| Distinct cases | 10,190 (10,187 from `cases.parquet` + 3 cases from the earlier sample upload) |
| Years | 1985–2025 |
| Points by chunk type | headnote 10,250, ratio 10,249, facts 10,167, analysis 7,159, ruling 2,115, issues 583, arguments 168 |


## 2. Retrieval modes compared

All three run against the live collection with the same query embeddings:

| Mode | Qdrant call |
|---|---|
| BM25-only | `query_points(query=SparseVector, using="bm25", limit=60)` |
| Dense-only | `query_points(query=dense_vector, using="dense", limit=60)` |
| Hybrid | `query_points(prefetch=[Prefetch(sparse, using="bm25", limit=80), Prefetch(dense, using="dense", limit=80)], query=FusionQuery(RRF), limit=60)`; identical to `backend/app/services/search/case_index_service.py` (`limit_cases * 6` points) |

Query embeddings are computed exactly as the backend does: sparse with `SparseTextEmbedding("Qdrant/bm25").query_embed(q)`,
dense with `TextEmbedding("BAAI/bge-small-en-v1.5").embed([q])` (no query instruction prefix). The returned
points are grouped by `case_id` in rank order (first occurrence wins, as in the backend) and the top 10 cases
are scored. No reranker was evaluated (the backend does not use one for this index).

## 3. Method

### 3.1 Queries
31 hand-written fact patterns in the way an advocate would describe a matter (2–4 sentences each), across 17
domains: bail (anticipatory bail in 498A/dowry matters, duration of anticipatory bail, regular bail for a long
undertrial, cancellation of bail), quashing under s.482 CrPC (civil dispute, matrimonial settlement), cheque
dishonour (s.139 presumption, director liability under s.141), homicide (circumstantial evidence, s.302 vs
s.304 Part II), dowry death s.304B and abetment of suicide s.306, rape (sole testimony, false promise of
marriage), cheating s.420 and criminal breach of trust s.409, Article 21/32 writs (custodial death, privacy,
preventive detention, validity of s.497 IPC), FIR registration s.154 CrPC, service law (Article 311
dismissal, reservation in promotion), land acquisition compensation, motor accident compensation,
specific performance, arbitration (s.34 setting aside, s.11 appointment), condonation of delay (s.5
Limitation Act), maintenance (s.125 CrPC) and dying declarations (s.32 Evidence Act). The full text of every
query and its label is in `indexer/eval/hand_check.py` (`QUERIES`).

### 3.2 Relevance proxy (the main limitation)
- **Provision proxy (28 queries).** Each query lists the canonical provision IDs it is about (e.g.
  `ipc:498a`, `crpc:438`). A retrieved case is *relevant* if the payload `provisions` of any of its points
  in the collection contain at least one of those IDs. `provisions` are produced by the regex normalizer in
  `entities.py` (case-level provisions from the full judgment plus provisions found in the chunk).
- **Text proxy (3 queries).** The normalizer has no act slug for the Land Acquisition Act, the Motor
  Vehicles Act or the Specific Relief Act, so for those domains a case is relevant if its full text in
  `cases.parquet` matches "land acquisition act", "motor vehicles act" or "specific performance" at least
  twice. This is a different (lexical) label and is reported separately; it tends to favour BM25.
- What the proxy gets wrong: a judgment that merely mentions s.438 in passing counts as relevant to an
  anticipatory-bail question; a judgment on exactly the right point counts as irrelevant if the normalizer
  missed its provision (unusual citation formats, provisions only named in words); "any of" labels with a
  broad provision (`constitution:21`, `ipc:302`) make some queries easy. No lawyer reviewed the rankings.

### 3.3 Metrics
- **Precision@5**: relevant cases among the top 5 cases / 5.
- **MRR@10**: 1 / rank of the first relevant case in the top 10 (0 if none).
- **Recall-proxy@10**: relevant cases in the top 10 / min(10, R), where R is the number of relevant cases in
  the index for that query's label. Many labels have R in the hundreds, so plain recall@10 is bounded by
  10/R; the capped version measures "how full is the top 10". Raw recall@10 is also reported.
- **Latency**: wall time of the `query_points` round trip from the development laptop to the Qdrant Cloud
  cluster (after one warm-up query per mode), plus local query-embedding time on CPU. One machine, one run,
  so indicative only; the Render backend's latency will differ.

## 4–6. Results (generated by `hand_check.py`, copied verbatim)

**Provision-proxy queries** (n=28)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.836 | 0.911 | 0.852 | 0.069 | 131.9 | 143.2 |
| dense | 0.821 | 0.946 | 0.795 | 0.065 | 127.4 | 134.9 |
| hybrid | 0.886 | 0.935 | 0.827 | 0.067 | 129.5 | 141.2 |

**Text-proxy queries (Land Acquisition / Motor Vehicles / Specific Relief)** (n=3)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.800 | 0.833 | 0.800 | 0.019 | 131.9 | 143.2 |
| dense | 0.867 | 0.778 | 0.800 | 0.019 | 127.4 | 134.9 |
| hybrid | 0.800 | 0.778 | 0.833 | 0.020 | 129.5 | 141.2 |

**All queries** (n=31)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.832 | 0.903 | 0.847 | 0.064 | 131.9 | 143.2 |
| dense | 0.826 | 0.930 | 0.796 | 0.061 | 127.4 | 134.9 |
| hybrid | 0.877 | 0.919 | 0.828 | 0.062 | 129.5 | 141.2 |

**Per domain (P@5 / MRR@10, all three modes)**

| Domain | n | BM25 | Dense | Hybrid |
|---|---|---|---|---|
| arbitration | 2 | 1.000 / 1.000 | 0.900 / 1.000 | 1.000 / 1.000 |
| bail | 4 | 0.750 / 0.875 | 0.800 / 0.750 | 0.800 / 0.833 |
| cheque | 2 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| constitutional_writs | 4 | 0.700 / 0.833 | 0.550 / 0.875 | 0.700 / 0.833 |
| contract | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| criminal_procedure | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| dowry | 2 | 0.900 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| evidence | 1 | 0.200 / 0.333 | 0.600 / 1.000 | 0.600 / 0.500 |
| fraud | 2 | 0.500 / 0.667 | 0.700 / 1.000 | 0.700 / 1.000 |
| homicide | 2 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| land_acquisition | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| limitation | 1 | 1.000 / 1.000 | 0.800 / 1.000 | 1.000 / 1.000 |
| maintenance | 1 | 1.000 / 1.000 | 0.600 / 1.000 | 1.000 / 1.000 |
| motor_accident | 1 | 0.400 / 0.500 | 0.600 / 0.333 | 0.400 / 0.333 |
| quashing | 2 | 0.800 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| service | 2 | 1.000 / 1.000 | 0.800 / 1.000 | 0.900 / 1.000 |
| sexual_offences | 2 | 1.000 / 1.000 | 0.900 / 1.000 | 1.000 / 1.000 |

**Per query (P@5 for bm25 / dense / hybrid; R = relevant cases in the index)**

| Query | Domain | Label | R | BM25 | Dense | Hybrid | Landmark rank (bm25/dense/hybrid) |
|---|---|---|---|---|---|---|---|
| ab_498a | bail | ipc:498a,crpc:438 | 398 | 1.000 | 1.000 | 1.000 | 7 / 9 / 9 |
| ab_duration | bail | crpc:438 | 90 | 1.000 | 1.000 | 1.000 | 2 / 10 / 3 |
| bail_undertrial | bail | crpc:439,crpc:437 | 101 | 0.600 | 0.800 | 0.600 | - / - / - |
| bail_cancel | bail | crpc:439,crpc:437 | 101 | 0.400 | 0.400 | 0.600 |  |
| quash_civil | quashing | crpc:482 | 585 | 1.000 | 1.000 | 1.000 | - / - / - |
| quash_settlement | quashing | crpc:482 | 585 | 0.600 | 1.000 | 1.000 |  |
| ni138_presumption | cheque | ni_act:138,ni_act:139 | 213 | 1.000 | 1.000 | 1.000 | - / - / - |
| ni138_director | cheque | ni_act:138,ni_act:141 | 216 | 1.000 | 1.000 | 1.000 |  |
| murder_circumstantial | homicide | ipc:302 | 1392 | 1.000 | 1.000 | 1.000 |  |
| murder_vs_304 | homicide | ipc:302,ipc:304 | 1461 | 1.000 | 1.000 | 1.000 |  |
| dowry_death | dowry | ipc:304b,iea:113b | 162 | 0.800 | 1.000 | 1.000 |  |
| abetment_suicide | dowry | ipc:306,iea:113a | 119 | 1.000 | 1.000 | 1.000 |  |
| rape_sole_testimony | sexual_offences | ipc:376 | 170 | 1.000 | 0.800 | 1.000 |  |
| rape_false_promise | sexual_offences | ipc:376 | 170 | 1.000 | 1.000 | 1.000 |  |
| cheating_inception | fraud | ipc:420,ipc:415 | 274 | 0.200 | 1.000 | 0.600 |  |
| cbt_bank | fraud | ipc:409,ipc:406 | 224 | 0.800 | 0.400 | 0.800 |  |
| custodial_death | constitutional_writs | constitution:21,constitution:32 | 1338 | 0.800 | 0.600 | 0.800 |  |
| privacy | constitutional_writs | constitution:21 | 539 | 1.000 | 0.800 | 1.000 | 1 / 1 / 1 |
| preventive_detention | constitutional_writs | constitution:22,constitution:21 | 615 | 0.600 | 0.600 | 0.600 |  |
| fir_registration | criminal_procedure | crpc:154 | 72 | 1.000 | 1.000 | 1.000 | 2 / 1 / 1 |
| adultery | constitutional_writs | ipc:497 | 3 | 0.400 | 0.200 | 0.400 | - / - / - |
| service_dismissal | service | constitution:311 | 199 | 1.000 | 0.600 | 0.800 |  |
| service_promotion | service | constitution:16 | 622 | 1.000 | 1.000 | 1.000 |  |
| land_acq | land_acquisition | text: land\s+acquisition\s+act | 742 | 1.000 | 1.000 | 1.000 |  |
| motor_accident | motor_accident | text: motor\s+vehicles\s+act | 391 | 0.400 | 0.600 | 0.400 |  |
| specific_performance | contract | text: specific\s+performance | 303 | 1.000 | 1.000 | 1.000 |  |
| arb_34 | arbitration | arbitration_act:34,arbitration_act:37 | 182 | 1.000 | 1.000 | 1.000 |  |
| arb_11 | arbitration | arbitration_act:11 | 145 | 1.000 | 0.800 | 1.000 |  |
| condonation | limitation | limitation_act:5 | 135 | 1.000 | 0.800 | 1.000 |  |
| maintenance_125 | maintenance | crpc:125 | 90 | 1.000 | 0.600 | 1.000 |  |
| dying_declaration | evidence | iea:32 | 71 | 0.200 | 0.600 | 0.600 |  |

Query embedding latency (local CPU): dense median 17.1 ms, sparse median 0.1 ms.

**Landmark coverage**

| Landmark | In index | Index hits (case_id, year, title) | In source metadata 1985-2025 |
|---|---|---|---|
| Arnesh Kumar v. State of Bihar | yes | 2014_INSC_463 (2014) ARNESH KUMAR versus STATE OF BIHAR & ANR. | ARNESH KUMAR versus STATE OF BIHAR & ANR. (02-07-2014) |
| Sushila Aggarwal v. State (NCT of Delhi) | yes | 2020_INSC_106 (2020) SUSHILA AGGARWAL AND OTHERS versus STATE (NCT OF DELHI) AND ANOTHER | SUSHILA AGGARWAL & ORS. versus STATE (NCT OF DELHI) & ANR. (15-05-2018); SUSHILA AGGARWAL AND OTHERS versus STATE (NCT OF DELHI) AND ANOTHER (29-01-2020) |
| Satender Kumar Antil v. CBI | yes | 2022_INSC_690 (2022) SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. | SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. (11-07-2022); SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION AND ANR. (13-02-2024); SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. (16-07-2025) |
| Lalita Kumari v. Govt. of U.P. | yes | 2012_INSC_108 (2012) LALITA KUMARI versus GOVERNMENT OF U.P. & OTHERS; 2013_INSC_748 (2013) LALITA KUMARI versus GOVT. OF U.P. AND ORS. | LALITA KUMARI versus GOVERNMENT OF U.P. & OTHERS (27-02-2012); LALITA KUMARI versus GOVT. OF U.P. AND ORS. (12-11-2013) |
| Rangappa v. Sri Mohan | no | - | RANGAPPA versus SRI MOHAN (07-05-2010) |
| Joseph Shine v. Union of India | no | - | JOSEPH SHINE versus UNION OF INDIA (27-09-2018); JOSEPH SHINE versus UNION OF INDIA (31-01-2023) |
| K.S. Puttaswamy v. Union of India (privacy) | yes | 2015_INSC_559 (2015) JUSTICE K.S. PUTTASWAMY (RETD.) &ANOTHER versus UNION OF INDIA & OTHERS; 2017_INSC_801 (2017) JUSTICE K S PUTTASWAMY (RETD.), AND ANR. versus UNION OF INDIA AND ORS.; 2018_INSC_880 (2018) JUSTICE K. S. PUTTASWAMY (RETD.) versus UNION OF INDIA & ORS. | JUSTICE K.S. PUTTASWAMY (RETD.) &ANOTHER versus UNION OF INDIA & OTHERS (11-08-2015); JUSTICE K S PUTTASWAMY (RETD.), AND ANR.  versus UNION OF INDIA AND ORS. (24-08-2017); JUSTICE K. S. PUTTASWAMY (RETD.) versus UNION OF INDIA & ORS. (26-09-2018); BEGHAR FOUNDATION THROUGH ITS SECRETARY AND ANR. versus JUSTICE K.S. PUTTASWAMY (RETD.) AND ORS. (11-01-2021) |
| State of Haryana v. Bhajan Lal | yes | 1990_INSC_363 (1990) STATE OF HARYANA AND ORS versus CH. BHAJAN LAL AND ORS.; 1992_INSC_357 (1992) STATE OF HARYANA AND ORS. ETC. ETC. versus CH. BHAJAN LAL AND ANOTHER ETC. ETC. | STATE OF HARYANA AND ORS versus CH. BHAJAN LAL AND ORS. (21-11-1990); STATE OF HARYANA AND ORS. ETC. ETC. versus CH. BHAJAN LAL AND ANOTHER ETC. ETC. (18-12-1992) |
| Maneka Gandhi v. Union of India (1978, control: before corpus range) | no | - | not found |


## 7. Limitations and threats to validity

1. **Proxy labels, no human judgements.** See Section 3.2. The proxy rewards any judgment that cites the
   expected provision, so it overstates precision for broad provisions and understates it where the
   normalizer misses citations. The text proxy for three domains is lexical and favours BM25.
2. **Partial corpus.** 10,187 of the ~30,400 Supreme Court judgments listed for 1985–2025 in the source
   metadata (about one third), chosen by keyword priority, then the first rows in metadata order. Several
   landmark judgments that lawyers cite most often are in the source dataset but were not selected
   (Section 5). Recall numbers are relative to what is indexed, not to Indian case law.
3. **Four chunks per judgment.** Long judgments are represented by their first FACTS / RATIO / HEADNOTE
   passage and one more chunk (≤1,500 characters each). Holdings deep inside a long judgment are not
   searchable. The heuristic segmenter also mislabels some passages (e.g. long eSCR headnotes, quoted
   precedents).
4. **Small English embedding model.** `bge-small-en-v1.5` (384-d) was chosen so the 512 MB Render backend can
   embed queries in-process; it truncates inputs at 512 tokens and has no Indian-legal fine-tuning.
5. **One query set, written by the evaluator.** 31 queries, one per fact pattern, no paraphrase variants, no
   statistical significance testing. Differences of a few points between modes are within noise.
6. **Latency** is from one laptop over the public internet, single run, warm connection.

## 8. IL-PCR was not run

The board asks for an IL-PCR evaluation (Indian Legal Prior Case Retrieval, Joshi et al., 2023: query
judgments with cited prior cases as gold labels). It was **not run** in this task:
- the IL-PCR corpus was not downloaded (it is a separate dataset of Indian Kanoon judgments released with
  the U-CREAT paper) and there was no time in this session to download, align and run it; and
- its candidate pool is a fixed set of Indian Kanoon documents, while this index holds 10,187 SCR/INSC
  judgments with only 4 chunks each, so most gold citations would not be in our index without first
  mapping IL-PCR documents to `case_id`s (by citation / title + year, e.g. with the citation resolver
  planned in C-14).

How it could be run: (1) download the IL-PCR test split; (2) resolve each candidate and each gold citation
to our `case_id`s via `cases.parquet` (exact SCR / INSC citation, else normalised title + year) and keep
only queries with at least one gold case in the index; (3) use the query judgment's facts section (or its
first ~2,000 characters) as the query text; (4) run the three modes of `hand_check.py` (BM25 / dense /
hybrid), excluding the query case itself from the ranking; (5) report MAP, MRR, Recall@10/@100 against the
gold citations. Because gold labels are real citations, this would replace the provision proxy as the
primary metric.

## 9. Reproduction

```powershell
# 0. Environment (Python 3.10, from the repository root)
uv venv indexer/.venv --python 3.10
uv pip install --python indexer/.venv/Scripts/python.exe -e "indexer[dev]"
# indexer/.env must define QDRANT_URL and QDRANT_API_KEY (never commit or print them)

# 1. Build cases.parquet for the 1985-2025 keyword-prioritised sample (download + extract + segment + entities).
#    This also embeds/upserts at the end; if it is interrupted, step 2 resumes the upload.
cd indexer
.\.venv\Scripts\python.exe -m verdictiq_indexer run --years 1985-2025 --limit 10250 --qdrant cloud --max-chunks-per-case 4

# 2. Resumable upload from cases.parquet (repeat until the summary says "complete": true)
.\.venv\Scripts\python.exe -m verdictiq_indexer upsert-parquet --qdrant cloud --max-cases 1200

# 3. Check the collection against the parquet build (add --delete-stale to remove leftover chunk ids)
.\.venv\Scripts\python.exe -m verdictiq_indexer audit-collection --qdrant cloud

# 4. Unit tests (offline)
cd ..
indexer\.venv\Scripts\python.exe -m pytest indexer/tests -q

# 5. This evaluation (writes indexer/eval/results/hand_check_results.json and hand_check_tables.md)
indexer\.venv\Scripts\python.exe indexer/eval/hand_check.py
```

The numbers depend on the live collection: re-running after the index changes will give different values.
