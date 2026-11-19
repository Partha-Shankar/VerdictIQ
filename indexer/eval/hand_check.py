"""C-12 hand-check evaluation of the live Qdrant case index (`sc_judgments_v1`).

Runs ~30 realistic Indian fact-pattern queries against the collection in three retrieval modes:

- `bm25`   : sparse `Qdrant/bm25` only (server-side IDF modifier)
- `dense`  : dense `BAAI/bge-small-en-v1.5` only (cosine)
- `hybrid` : both as `prefetch` (limit 80 each) + Reciprocal Rank Fusion via `query_points`, exactly
             as `backend/app/services/search/case_index_service.py` does

Results are grouped by `case_id` (first occurrence wins, like the backend) and scored with a PROXY
relevance label, not human judgements:

- provision proxy (most queries): a retrieved case is relevant if the union of its points' payload
  `provisions` contains at least one of the query's expected canonical provision IDs
  (e.g. `ipc:498a`, `crpc:438`, `ni_act:138`). This says "the judgment deals with the same statutory
  provision", not "the judgment answers the legal question".
- text proxy (3 domains whose statute the provision normalizer does not cover: Land Acquisition Act,
  Motor Vehicles Act, Specific Relief Act): relevant if the case's full text in `cases.parquet`
  matches the domain phrase at least twice. Reported separately because it is a different label.

Metrics per mode: Precision@5, MRR@10, Recall-proxy@10 = relevant cases in the top 10 divided by
min(10, |relevant cases in the index|) (raw recall@10 is also stored in the JSON), and latency.
Also checks whether a list of landmark judgments is present in the index (payload titles).

Usage (from the repository root; needs indexer/.env with QDRANT_URL / QDRANT_API_KEY):
    indexer\\.venv\\Scripts\\python.exe indexer/eval/hand_check.py
    indexer\\.venv\\Scripts\\python.exe indexer/eval/hand_check.py --limit-queries 3   # smoke test
Writes indexer/eval/results/hand_check_results.json and hand_check_tables.md.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

INDEXER_ROOT = Path(__file__).resolve().parent.parent
if str(INDEXER_ROOT) not in sys.path:
    sys.path.insert(0, str(INDEXER_ROOT))

from dotenv import load_dotenv  # noqa: E402
from qdrant_client import QdrantClient, models  # noqa: E402

from verdictiq_indexer.embed import DEFAULT_DENSE_MODEL, DEFAULT_SPARSE_MODEL  # noqa: E402
from verdictiq_indexer.parquet_upsert import redact, unique_case_positions, with_retries  # noqa: E402
from verdictiq_indexer.upsert import COLLECTION_NAME, DENSE_VECTOR_NAME, SPARSE_VECTOR_NAME  # noqa: E402

logger = logging.getLogger("hand_check")

MODES = ("bm25", "dense", "hybrid")
PREFETCH_LIMIT = 80  # same as the backend
TOP_K_CASES = 10
CANDIDATE_POINTS = TOP_K_CASES * 6  # backend: limit_cases * 6 points, then grouped by case


@dataclass(frozen=True)
class EvalQuery:
    qid: str
    domain: str
    text: str
    provisions: tuple[str, ...] = ()
    text_proxy: str | None = None  # regex over cases.parquet full_text (>= 2 matches) when no provision ID exists
    landmark: str | None = None  # title regex of the landmark judgment this query targets (if any)


QUERIES: list[EvalQuery] = [
    EvalQuery(
        "ab_498a", "bail",
        "My client's wife has lodged an FIR alleging dowry harassment under Section 498A IPC and the Dowry "
        "Prohibition Act against him and his elderly parents. Police want to arrest all of them at once without any "
        "notice under Section 41A CrPC. Can they get anticipatory bail and is such mechanical arrest permissible?",
        ("ipc:498a", "crpc:438"), landmark=r"ARNESH\s+KUMAR",
    ),
    EvalQuery(
        "ab_duration", "bail",
        "The Sessions Court granted anticipatory bail to the accused only for 90 days, directing him to surrender and "
        "seek regular bail once the charge-sheet is filed. Can protection under Section 438 CrPC be limited in time, "
        "or should it ordinarily continue till the end of the trial?",
        ("crpc:438",), landmark=r"SUSHILA\s+AGGARWAL",
    ),
    EvalQuery(
        "bail_undertrial", "bail",
        "The accused has been in judicial custody for over four years as an undertrial in a cheating case. The "
        "charge-sheet was filed long ago but the trial has not started and there are 80 prosecution witnesses. He "
        "seeks regular bail under Section 439 CrPC relying on the right to a speedy trial.",
        ("crpc:439", "crpc:437"), landmark=r"SATENDER\s+KUMAR\s+ANTIL",
    ),
    EvalQuery(
        "bail_cancel", "bail",
        "The High Court granted bail to a person accused of murder by a one-line order without considering the "
        "gravity of the offence or his criminal antecedents. After release he threatened the eyewitnesses. The "
        "complainant seeks cancellation of bail.",
        ("crpc:439", "crpc:437"),
    ),
    EvalQuery(
        "quash_civil", "quashing",
        "A supplier lodged an FIR for cheating and criminal breach of trust because the buyer company did not pay "
        "invoices for goods delivered. The directors say it is purely a commercial dispute given a criminal colour "
        "and want the FIR quashed by the High Court under Section 482 CrPC.",
        ("crpc:482",), landmark=r"BHAJAN\s+LAL",
    ),
    EvalQuery(
        "quash_settlement", "quashing",
        "The wife had filed a criminal case under Sections 498A and 406 IPC against the husband. The parties have "
        "since settled all disputes and obtained a divorce by mutual consent. Can the High Court quash the "
        "proceedings on the basis of the compromise even though Section 498A is non-compoundable?",
        ("crpc:482",),
    ),
    EvalQuery(
        "ni138_presumption", "cheque",
        "A cheque given for repayment of a hand loan was dishonoured for insufficient funds. The drawer says the "
        "cheque was only given as security, that there was no legally enforceable debt and that the complainant had "
        "no financial capacity to lend the money. How is the presumption under Section 139 of the Negotiable "
        "Instruments Act rebutted?",
        ("ni_act:138", "ni_act:139"), landmark=r"RANGAPPA\s+(?:v|versus)",
    ),
    EvalQuery(
        "ni138_director", "cheque",
        "Cheques issued by a private limited company were dishonoured and a complaint under Section 138 NI Act was "
        "filed against the company and all its directors, including independent non-executive directors, without "
        "specific averments that they were in charge of and responsible for the conduct of business.",
        ("ni_act:138", "ni_act:141"),
    ),
    EvalQuery(
        "murder_circumstantial", "homicide",
        "The accused was convicted of murder although there is no eyewitness. The prosecution relies on the "
        "deceased being last seen with the accused, recovery of a blood-stained knife at his instance and a motive "
        "of a land dispute. Is the chain of circumstantial evidence complete?",
        ("ipc:302",),
    ),
    EvalQuery(
        "murder_vs_304", "homicide",
        "During a sudden quarrel over irrigation water the accused struck the deceased once on the head with a lathi "
        "in the heat of passion, without premeditation. Should the conviction under Section 302 IPC be altered to "
        "culpable homicide not amounting to murder under Section 304 Part II?",
        ("ipc:302", "ipc:304"),
    ),
    EvalQuery(
        "dowry_death", "dowry",
        "A young wife died of burn injuries in her matrimonial home within three years of marriage. Her parents say "
        "she was harassed for a motorcycle and cash as dowry shortly before her death. The husband and mother-in-law "
        "are charged with dowry death; how does the presumption under Section 113B Evidence Act apply?",
        ("ipc:304b", "iea:113b"),
    ),
    EvalQuery(
        "abetment_suicide", "dowry",
        "A married woman committed suicide five years after marriage. The husband is charged with abetment of "
        "suicide under Section 306 IPC on allegations of taunts and quarrels. Is there evidence of instigation, and "
        "can the presumption under Section 113A Evidence Act be raised?",
        ("ipc:306", "iea:113a"),
    ),
    EvalQuery(
        "rape_sole_testimony", "sexual_offences",
        "The accused was convicted of rape solely on the testimony of the prosecutrix. The medical examination found "
        "no injuries and the FIR was lodged two days late. Can a conviction rest on her uncorroborated evidence?",
        ("ipc:376",),
    ),
    EvalQuery(
        "rape_false_promise", "sexual_offences",
        "The complainant had a physical relationship with the accused for two years on his promise to marry her; he "
        "later married someone else. She lodged an FIR for rape. Was her consent vitiated by a misconception of fact "
        "or was it a consensual relationship?",
        ("ipc:376",),
    ),
    EvalQuery(
        "cheating_inception", "fraud",
        "The accused took an advance of Rs. 20 lakhs under an agreement to sell his land but never executed the sale "
        "deed and did not return the money. The buyer filed a complaint for cheating under Section 420 IPC. Was "
        "there a dishonest intention at the very inception, or is it only a breach of contract?",
        ("ipc:420", "ipc:415"),
    ),
    EvalQuery(
        "cbt_bank", "fraud",
        "A bank branch manager sanctioned loans to fictitious borrowers and siphoned off the money. He was convicted "
        "of criminal breach of trust by a public servant under Section 409 IPC along with corruption charges.",
        ("ipc:409", "ipc:406"),
    ),
    EvalQuery(
        "custodial_death", "constitutional_writs",
        "A young man was picked up by the police for interrogation and died in custody the next day with multiple "
        "injuries. His mother has filed a writ petition under Article 32 seeking compensation for violation of the "
        "right to life under Article 21.",
        ("constitution:21", "constitution:32"),
    ),
    EvalQuery(
        "privacy", "constitutional_writs",
        "The Government has made a biometric identity number mandatory for all welfare benefits and bank accounts. "
        "The petitioners argue that compulsory collection of biometric data violates the fundamental right to privacy "
        "under Article 21.",
        ("constitution:21",), landmark=r"PUTTASWAMY",
    ),
    EvalQuery(
        "preventive_detention", "constitutional_writs",
        "The detenu was detained under a preventive detention law. The grounds of detention were supplied in a "
        "language he does not understand and his representation was not considered for several weeks. He seeks a "
        "writ of habeas corpus.",
        ("constitution:22", "constitution:21"),
    ),
    EvalQuery(
        "fir_registration", "criminal_procedure",
        "The police refused to register an FIR on a complaint that a minor girl had been kidnapped and instead "
        "started a preliminary inquiry. Is registration of an FIR mandatory under Section 154 CrPC when the "
        "information discloses a cognizable offence?",
        ("crpc:154",), landmark=r"LALITA\s+KUMARI",
    ),
    EvalQuery(
        "adultery", "constitutional_writs",
        "A writ petition challenges the constitutional validity of the offence of adultery under Section 497 IPC, "
        "which punishes only the man and treats the wife as the property of her husband.",
        ("ipc:497",), landmark=r"JOSEPH\s+SHINE",
    ),
    EvalQuery(
        "service_dismissal", "service",
        "A government servant was dismissed from service without any departmental inquiry, the authority invoking the "
        "second proviso to Article 311(2) and recording that an inquiry was not reasonably practicable.",
        ("constitution:311",),
    ),
    EvalQuery(
        "service_promotion", "service",
        "The State provided reservation in promotion with consequential seniority for SC/ST employees without "
        "collecting quantifiable data on backwardness and inadequacy of representation. General category employees "
        "challenge it under Article 16.",
        ("constitution:16",),
    ),
    EvalQuery(
        "land_acq", "land_acquisition",
        "Agricultural land was acquired for an industrial estate. The reference court fixed compensation on the "
        "basis of sale deeds of small residential plots. What deduction for development should be applied in "
        "determining the market value of large tracts of acquired land?",
        text_proxy=r"land\s+acquisition\s+act",
    ),
    EvalQuery(
        "motor_accident", "motor_accident",
        "A 30-year-old self-employed man was killed when a speeding truck hit his motorcycle. The claims tribunal "
        "awarded compensation without adding future prospects. What multiplier and future prospects apply to "
        "compensation for death in a motor accident?",
        text_proxy=r"motor\s+vehicles\s+act",
    ),
    EvalQuery(
        "specific_performance", "contract",
        "The buyer paid part of the sale consideration under an agreement to sell a house and sued for specific "
        "performance when the seller backed out. The seller says the buyer was never ready and willing to pay the "
        "balance within the agreed time.",
        text_proxy=r"specific\s+performance",
    ),
    EvalQuery(
        "arb_34", "arbitration",
        "The High Court set aside an arbitral award in a construction contract under Section 34 of the Arbitration "
        "and Conciliation Act on the ground of patent illegality, after re-appreciating the evidence on delay and "
        "escalation claims. The contractor appeals.",
        ("arbitration_act:34", "arbitration_act:37"),
    ),
    EvalQuery(
        "arb_11", "arbitration",
        "A party applied under Section 11 of the Arbitration and Conciliation Act for appointment of an arbitrator. "
        "The other side objects that the claims are hopelessly time-barred and that the arbitration clause lets only "
        "one party appoint the sole arbitrator.",
        ("arbitration_act:11",),
    ),
    EvalQuery(
        "condonation", "limitation",
        "The State filed its appeal 600 days late, explaining the delay only as movement of the file between "
        "departments. Should the delay be condoned under Section 5 of the Limitation Act?",
        ("limitation_act:5",),
    ),
    EvalQuery(
        "maintenance_125", "maintenance",
        "The wife left the matrimonial home alleging cruelty and claims maintenance for herself and her child under "
        "Section 125 CrPC. The husband says she left without sufficient reason and is earning herself.",
        ("crpc:125",),
    ),
    EvalQuery(
        "dying_declaration", "evidence",
        "The conviction rests solely on a dying declaration recorded by an executive magistrate. There is no doctor's "
        "certificate that the victim was fit to make a statement, and there are two inconsistent dying declarations.",
        ("iea:32",),
    ),
]

LANDMARKS: list[dict[str, Any]] = [
    {"name": "Arnesh Kumar v. State of Bihar", "years": [2014], "title": r"ARNESH\s+KUMAR"},
    {"name": "Sushila Aggarwal v. State (NCT of Delhi)", "years": [2018, 2020], "title": r"SUSHILA\s+AGGARWAL"},
    {"name": "Satender Kumar Antil v. CBI", "years": [2021, 2022], "title": r"SATENDER\s+KUMAR\s+ANTIL|SATINDER\s+KUMAR\s+ANTIL"},
    {"name": "Lalita Kumari v. Govt. of U.P.", "years": [2012, 2013, 2014], "title": r"LALITA\s+KUMARI"},
    {"name": "Rangappa v. Sri Mohan", "years": [2010], "title": r"RANGAPPA\s+(?:v|versus)\.?\s+SRI\s+MOHAN"},
    {"name": "Joseph Shine v. Union of India", "years": [2018, 2023], "title": r"JOSEPH\s+SHINE"},
    {"name": "K.S. Puttaswamy v. Union of India (privacy)", "years": [2015, 2017, 2018], "title": r"K\.?\s*S\.?\s+PUTTASWAMY"},
    {"name": "State of Haryana v. Bhajan Lal", "years": [1990, 1992], "title": r"STATE\s+OF\s+HARYANA.*BHAJAN\s+LAL"},
    {"name": "Maneka Gandhi v. Union of India (1978, control: before corpus range)", "years": [1978], "title": r"^MANEKA\s+GANDHI\s+(?:v|vs|versus)\b"},
]


# ---------------------------------------------------------------------------------------------
# Retrieval (mirrors backend/app/services/search/case_index_service.py)
# ---------------------------------------------------------------------------------------------


class Retriever:
    def __init__(self, client: QdrantClient, collection: str) -> None:
        from fastembed import SparseTextEmbedding, TextEmbedding

        self.client = client
        self.collection = collection
        self.dense_model = TextEmbedding(model_name=DEFAULT_DENSE_MODEL, threads=2)
        self.sparse_model = SparseTextEmbedding(model_name=DEFAULT_SPARSE_MODEL)

    def embed(self, query: str) -> tuple[list[float], models.SparseVector, float, float]:
        t0 = time.perf_counter()
        sp = next(iter(self.sparse_model.query_embed(query)))
        t1 = time.perf_counter()
        dense = [float(x) for x in next(iter(self.dense_model.embed([query])))]
        t2 = time.perf_counter()
        sparse = models.SparseVector(indices=[int(i) for i in sp.indices], values=[float(v) for v in sp.values])
        return dense, sparse, (t2 - t1) * 1000, (t1 - t0) * 1000

    def _query(self, mode: str, dense: list[float], sparse: models.SparseVector) -> list[Any]:
        if mode == "bm25":
            kwargs: dict[str, Any] = {"query": sparse, "using": SPARSE_VECTOR_NAME}
        elif mode == "dense":
            kwargs = {"query": dense, "using": DENSE_VECTOR_NAME}
        elif mode == "hybrid":
            kwargs = {
                "prefetch": [
                    models.Prefetch(query=sparse, using=SPARSE_VECTOR_NAME, limit=PREFETCH_LIMIT),
                    models.Prefetch(query=dense, using=DENSE_VECTOR_NAME, limit=PREFETCH_LIMIT),
                ],
                "query": models.FusionQuery(fusion=models.Fusion.RRF),
            }
        else:
            raise ValueError(mode)
        res = with_retries(
            lambda: self.client.query_points(
                collection_name=self.collection,
                limit=CANDIDATE_POINTS,
                with_payload=True,
                with_vectors=False,
                **kwargs,
            ),
            what=f"query_points[{mode}]",
        )
        return list(res.points)

    def search(self, mode: str, dense: list[float], sparse: models.SparseVector) -> tuple[list[dict[str, Any]], float]:
        t0 = time.perf_counter()
        points = self._query(mode, dense, sparse)
        latency_ms = (time.perf_counter() - t0) * 1000
        cases: dict[str, dict[str, Any]] = {}
        for pt in points:
            p = pt.payload or {}
            cid = str(p.get("case_id", ""))
            if not cid:
                continue
            if cid not in cases:
                if len(cases) >= TOP_K_CASES:
                    continue
                cases[cid] = {
                    "case_id": cid,
                    "title": str(p.get("title", "")),
                    "year": p.get("year"),
                    "score": float(pt.score or 0.0),
                    "best_chunk_type": str(p.get("chunk_type", "")),
                    "snippet": str(p.get("text", ""))[:220],
                }
        return list(cases.values()), latency_ms


# ---------------------------------------------------------------------------------------------
# Relevance sets
# ---------------------------------------------------------------------------------------------


def scroll_cases(client: QdrantClient, collection: str, flt: models.Filter | None = None, fields: list[str] | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    offset = None
    while True:
        points, offset = with_retries(
            lambda: client.scroll(
                collection_name=collection,
                scroll_filter=flt,
                limit=1000,
                offset=offset,
                with_payload=fields or ["case_id"],
                with_vectors=False,
            ),
            what="scroll",
        )
        out.extend(p.payload or {} for p in points)
        if offset is None:
            break
    return out


def provision_relevant_cases(client: QdrantClient, collection: str, provisions: tuple[str, ...]) -> set[str]:
    flt = models.Filter(must=[models.FieldCondition(key="provisions", match=models.MatchAny(any=list(provisions)))])
    return {str(p.get("case_id")) for p in scroll_cases(client, collection, flt)}


def text_relevant_cases(parquet_path: Path, patterns: dict[str, str], indexed_case_ids: set[str]) -> dict[str, set[str]]:
    """case_ids (present in the index) whose full text matches each pattern at least twice."""
    import pyarrow.parquet as pq

    table = pq.read_table(parquet_path, columns=["case_id", "decision_date", "full_text"])
    ids = table.column("case_id").to_pylist()
    positions = unique_case_positions(ids, table.column("decision_date").to_pylist())
    texts = table.column("full_text")
    compiled = {k: re.compile(v, re.IGNORECASE) for k, v in patterns.items()}
    out: dict[str, set[str]] = {k: set() for k in patterns}
    for pos in positions:
        cid = ids[pos]
        if cid not in indexed_case_ids:
            continue
        text = texts[pos].as_py() or ""
        for k, rx in compiled.items():
            n = 0
            for _ in rx.finditer(text):
                n += 1
                if n >= 2:
                    out[k].add(cid)
                    break
    return out


# ---------------------------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------------------------


def score_ranking(ranked_ids: list[str], relevant: set[str]) -> dict[str, float]:
    rels = [cid in relevant for cid in ranked_ids[:TOP_K_CASES]]
    p5 = sum(rels[:5]) / 5.0
    rr = next((1.0 / (i + 1) for i, r in enumerate(rels) if r), 0.0)
    hits10 = sum(rels)
    denom = min(TOP_K_CASES, len(relevant))
    return {
        "p@5": p5,
        "mrr@10": rr,
        "recall_proxy@10": (hits10 / denom) if denom else 0.0,
        "raw_recall@10": (hits10 / len(relevant)) if relevant else 0.0,
        "hits@10": float(hits10),
    }


def mean(xs: list[float]) -> float:
    return statistics.fmean(xs) if xs else 0.0


def pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    k = min(len(s) - 1, max(0, round(q * (len(s) - 1))))
    return s[k]


# ---------------------------------------------------------------------------------------------
# Landmarks
# ---------------------------------------------------------------------------------------------


def check_landmarks(client: QdrantClient, collection: str, metadata_dir: Path | None) -> list[dict[str, Any]]:
    by_year: dict[int, list[dict[str, Any]]] = {}
    source_titles: list[tuple[str, str]] = []
    if metadata_dir is not None and metadata_dir.exists():
        import pyarrow.parquet as pq

        for f in sorted(metadata_dir.glob("year=*/metadata.parquet")):
            t = pq.read_table(f, columns=["title", "decision_date"])
            source_titles.extend((str(r["title"] or ""), str(r["decision_date"] or "")) for r in t.to_pylist())
    results = []
    for lm in LANDMARKS:
        rx = re.compile(lm["title"], re.IGNORECASE)
        hits: dict[str, dict[str, Any]] = {}
        for y in lm["years"]:
            if y not in by_year:
                flt = models.Filter(must=[models.FieldCondition(key="year", match=models.MatchValue(value=y))])
                by_year[y] = scroll_cases(client, collection, flt, ["case_id", "title", "year", "decision_date", "citation", "chunk_type"])
            for p in by_year[y]:
                if rx.search(str(p.get("title", ""))):
                    h = hits.setdefault(
                        str(p["case_id"]),
                        {
                            "case_id": p["case_id"],
                            "title": p.get("title"),
                            "year": p.get("year"),
                            "decision_date": p.get("decision_date"),
                            "citation": p.get("citation"),
                            "chunk_types": [],
                        },
                    )
                    h["chunk_types"].append(p.get("chunk_type"))
        in_source = [f"{t} ({d})" for t, d in source_titles if rx.search(t)] if source_titles else None
        results.append(
            {
                "name": lm["name"],
                "years_searched": lm["years"],
                "in_index": bool(hits),
                "index_hits": list(hits.values()),
                "in_source_metadata_1985_2025": (None if in_source is None else in_source[:5]),
            }
        )
    return results


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------


def fmt(x: float) -> str:
    return f"{x:.3f}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--collection", default=COLLECTION_NAME)
    ap.add_argument("--parquet", default=str(INDEXER_ROOT / "output" / "cases.parquet"))
    ap.add_argument("--metadata-dir", default=str(INDEXER_ROOT / "output" / "raw" / "metadata"))
    ap.add_argument("--out-dir", default=str(INDEXER_ROOT / "eval" / "results"))
    ap.add_argument("--limit-queries", type=int, default=0, help="Run only the first N queries (smoke test)")
    ap.add_argument("--repeats", type=int, default=1, help="Repeat each search N times for latency statistics")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    load_dotenv(INDEXER_ROOT / ".env")
    url, key = os.environ.get("QDRANT_URL", "").strip(), os.environ.get("QDRANT_API_KEY", "").strip()
    if not url:
        print("QDRANT_URL is not set (indexer/.env)", file=sys.stderr)
        return 2

    client = QdrantClient(url=url, api_key=key or None, timeout=60)
    try:
        return _run(client, args)
    except Exception as exc:  # never print credentials in a traceback message
        print(f"hand_check failed: {type(exc).__name__}: {redact(exc)[:500]}", file=sys.stderr)
        return 1
    finally:
        client.close()


def _run(client: QdrantClient, args: argparse.Namespace) -> int:
    collection = args.collection
    queries = QUERIES[: args.limit_queries] if args.limit_queries else QUERIES

    # Corpus snapshot
    point_count = with_retries(lambda: client.count(collection, exact=True), what="count").count
    all_payloads = scroll_cases(client, collection, None, ["case_id", "year", "chunk_type"])
    indexed_cases = {str(p.get("case_id")) for p in all_payloads}
    years = [int(p["year"]) for p in all_payloads if p.get("year") is not None]
    corpus = {
        "collection": collection,
        "points": point_count,
        "distinct_cases": len(indexed_cases),
        "year_min": min(years) if years else None,
        "year_max": max(years) if years else None,
        "chunk_types": dict(Counter(str(p.get("chunk_type")) for p in all_payloads).most_common()),
    }
    logger.info("Corpus: %s", corpus)

    # Relevance sets
    relevant: dict[str, set[str]] = {}
    for q in queries:
        if q.provisions:
            relevant[q.qid] = provision_relevant_cases(client, collection, q.provisions)
    text_patterns = {q.qid: q.text_proxy for q in queries if q.text_proxy}
    if text_patterns:
        relevant.update(text_relevant_cases(Path(args.parquet), text_patterns, indexed_cases))

    retriever = Retriever(client, collection)
    d0, s0, _, _ = retriever.embed("warm up query for anticipatory bail")
    for m in MODES:  # warm the HTTP connection; not timed
        retriever.search(m, d0, s0)

    per_query: list[dict[str, Any]] = []
    latencies: dict[str, list[float]] = defaultdict(list)
    embed_dense_ms: list[float] = []
    embed_sparse_ms: list[float] = []
    for q in queries:
        dense, sparse, ed, es = retriever.embed(q.text)
        embed_dense_ms.append(ed)
        embed_sparse_ms.append(es)
        rel = relevant.get(q.qid, set())
        entry: dict[str, Any] = {
            "qid": q.qid,
            "domain": q.domain,
            "query": q.text,
            "label": "provision" if q.provisions else "text",
            "expected_provisions": list(q.provisions),
            "text_proxy": q.text_proxy,
            "relevant_cases_in_index": len(rel),
            "modes": {},
        }
        lm_rx = re.compile(q.landmark, re.IGNORECASE) if q.landmark else None
        for m in MODES:
            ranked, lat = retriever.search(m, dense, sparse)
            for _ in range(max(0, args.repeats - 1)):
                _, extra = retriever.search(m, dense, sparse)
                latencies[m].append(extra)
            latencies[m].append(lat)
            ids = [c["case_id"] for c in ranked]
            for c in ranked:
                c["relevant"] = c["case_id"] in rel
            mode_entry = {"metrics": score_ranking(ids, rel), "latency_ms": round(lat, 1), "top10": ranked}
            if lm_rx is not None:
                mode_entry["landmark_rank"] = next((i + 1 for i, c in enumerate(ranked) if lm_rx.search(c["title"])), None)
            entry["modes"][m] = mode_entry
        per_query.append(entry)
        logger.info(
            "%-22s R=%-5d %s",
            q.qid,
            len(rel),
            "  ".join(f"{m}: P@5={entry['modes'][m]['metrics']['p@5']:.2f} RR={entry['modes'][m]['metrics']['mrr@10']:.2f}" for m in MODES),
        )

    def aggregate(entries: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for m in MODES:
            ms = [e["modes"][m]["metrics"] for e in entries if e["relevant_cases_in_index"] > 0]
            out[m] = {k: round(mean([x[k] for x in ms]), 3) for k in ("p@5", "mrr@10", "recall_proxy@10", "raw_recall@10")}
            out[m]["n_queries"] = len(ms)
        return out

    prov_entries = [e for e in per_query if e["label"] == "provision"]
    text_entries = [e for e in per_query if e["label"] == "text"]
    by_domain: dict[str, Any] = {}
    for dom in sorted({e["domain"] for e in per_query}):
        by_domain[dom] = aggregate([e for e in per_query if e["domain"] == dom])

    latency_summary = {
        m: {"median_ms": round(statistics.median(v), 1), "p95_ms": round(pct(v, 0.95), 1), "n": len(v)}
        for m, v in latencies.items()
    }
    latency_summary["embed_dense_query"] = {"median_ms": round(statistics.median(embed_dense_ms), 1), "p95_ms": round(pct(embed_dense_ms, 0.95), 1)}
    latency_summary["embed_sparse_query"] = {"median_ms": round(statistics.median(embed_sparse_ms), 1), "p95_ms": round(pct(embed_sparse_ms, 0.95), 1)}

    landmarks = check_landmarks(client, collection, Path(args.metadata_dir))

    results = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "corpus": corpus,
        "settings": {
            "dense_model": DEFAULT_DENSE_MODEL,
            "sparse_model": DEFAULT_SPARSE_MODEL,
            "prefetch_limit": PREFETCH_LIMIT,
            "candidate_points": CANDIDATE_POINTS,
            "top_k_cases": TOP_K_CASES,
            "fusion": "RRF (Qdrant FusionQuery)",
        },
        "aggregate_provision_proxy": aggregate(prov_entries),
        "aggregate_text_proxy": aggregate(text_entries),
        "aggregate_all": aggregate(per_query),
        "by_domain": by_domain,
        "latency": latency_summary,
        "landmarks": landmarks,
        "queries": per_query,
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "hand_check_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tables = render_tables(results)
    (out_dir / "hand_check_tables.md").write_text(tables, encoding="utf-8")
    print(tables)
    return 0


def render_tables(r: dict[str, Any]) -> str:
    lines: list[str] = []
    c = r["corpus"]
    lines.append(f"Collection `{c['collection']}`: {c['points']} points, {c['distinct_cases']} cases, years {c['year_min']}-{c['year_max']}.\n")
    for title, key in (
        ("Provision-proxy queries", "aggregate_provision_proxy"),
        ("Text-proxy queries (Land Acquisition / Motor Vehicles / Specific Relief)", "aggregate_text_proxy"),
        ("All queries", "aggregate_all"),
    ):
        agg = r[key]
        n = agg[MODES[0]]["n_queries"]
        lines.append(f"**{title}** (n={n})\n")
        lines.append("| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |")
        lines.append("|---|---|---|---|---|---|---|")
        for m in MODES:
            a, lat = agg[m], r["latency"][m]
            lines.append(
                f"| {m} | {fmt(a['p@5'])} | {fmt(a['mrr@10'])} | {fmt(a['recall_proxy@10'])} | {fmt(a['raw_recall@10'])} | {lat['median_ms']} | {lat['p95_ms']} |"
            )
        lines.append("")
    lines.append("**Per domain (P@5 / MRR@10, all three modes)**\n")
    lines.append("| Domain | n | BM25 | Dense | Hybrid |")
    lines.append("|---|---|---|---|---|")
    for dom, agg in r["by_domain"].items():
        cells = [f"{fmt(agg[m]['p@5'])} / {fmt(agg[m]['mrr@10'])}" for m in MODES]
        lines.append(f"| {dom} | {agg[MODES[0]]['n_queries']} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("**Per query (P@5 for bm25 / dense / hybrid; R = relevant cases in the index)**\n")
    lines.append("| Query | Domain | Label | R | BM25 | Dense | Hybrid | Landmark rank (bm25/dense/hybrid) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for q in r["queries"]:
        lm = ""
        if "landmark_rank" in q["modes"]["hybrid"]:
            lm = " / ".join(str(q["modes"][m].get("landmark_rank") or "-") for m in MODES)
        label = ",".join(q["expected_provisions"]) if q["label"] == "provision" else f"text: {q['text_proxy']}"
        lines.append(
            f"| {q['qid']} | {q['domain']} | {label} | {q['relevant_cases_in_index']} | "
            + " | ".join(fmt(q["modes"][m]["metrics"]["p@5"]) for m in MODES)
            + f" | {lm} |"
        )
    lines.append("")
    lines.append(
        f"Query embedding latency (local CPU): dense median {r['latency']['embed_dense_query']['median_ms']} ms, "
        f"sparse median {r['latency']['embed_sparse_query']['median_ms']} ms.\n"
    )
    lines.append("**Landmark coverage**\n")
    lines.append("| Landmark | In index | Index hits (case_id, year, title) | In source metadata 1985-2025 |")
    lines.append("|---|---|---|---|")
    for lm in r["landmarks"]:
        hits = "; ".join(f"{h['case_id']} ({h['year']}) {h['title']}" for h in lm["index_hits"]) or "-"
        src = lm["in_source_metadata_1985_2025"]
        src_s = "n/a" if src is None else ("; ".join(src) if src else "not found")
        lines.append(f"| {lm['name']} | {'yes' if lm['in_index'] else 'no'} | {hits} | {src_s} |")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
