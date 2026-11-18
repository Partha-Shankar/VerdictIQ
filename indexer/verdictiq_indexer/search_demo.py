"""Hybrid search demonstration (dense `BAAI/bge-m3` + sparse `Qdrant/bm25` with RRF fusion).

Uses Qdrant `query_points` with `Prefetch` on both `dense` and `bm25` named vectors and
`FusionQuery(fusion=Fusion.RRF)`. Evaluates the top 10 retrieved Supreme Court cases across
three real-world factual matrices from `SAMPLE_INDIAN_LEGAL_CASE_FACTS.md`, including the
Section 498A IPC / Section 438 CrPC anticipatory-bail facts.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models

from verdictiq_indexer.embed import HybridEmbedder
from verdictiq_indexer.entities import extract_provisions
from verdictiq_indexer.upsert import (
    COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    get_qdrant_client,
)

INDEXER_ROOT = Path(__file__).resolve().parent.parent

DEMO_FACT_PATTERNS: list[dict[str, str]] = [
    {
        "id": "498a_anticipatory_bail",
        "title": "1. Section 498A IPC Dowry Cruelty & Section 438 CrPC Anticipatory Bail (SAMPLE_INDIAN_LEGAL_CASE_FACTS.md §7)",
        "facts": (
            "A woman lodged an FIR at a police station in Patna alleging that her husband and in-laws demanded "
            "a Maruti car and Rs. 8 Lakhs cash as dowry. She alleged that upon non-fulfillment of the demand, "
            "she was subjected to verbal harassment and driven out of her matrimonial home. The FIR was registered "
            "under Section 498A IPC and Sections 3 and 4 of the Dowry Prohibition Act. Immediately following "
            "registration of the FIR, the investigating officer sought to arrest the husband and his elderly mother "
            "without serving a Section 41A CrPC notice or recording specific reasons in writing justifying arrest "
            "under Section 41(1)(b) CrPC. The husband filed an anticipatory bail application under Section 438 CrPC "
            "before the Sessions Court, which was dismissed. The High Court also refused anticipatory bail. The "
            "husband appealed to the Supreme Court, contending that Section 498A IPC is routinely weaponized for "
            "harassment and that mechanical arrests by police officers violate personal liberty protected under Article 21."
        ),
    },
    {
        "id": "rera_vs_consumer_protection",
        "title": "2. RERA Section 18 vs. Consumer Protection Act NCDRC Concurrent Jurisdiction (SAMPLE_INDIAN_LEGAL_CASE_FACTS.md §2)",
        "facts": (
            "In August 2011, a homebuyer booked a 3-BHK residential apartment in a housing project named 'Marvella' "
            "in Gurugram, Haryana. A Builder-Buyer Agreement was executed promising delivery of possession within "
            "42 months (by February 2015), with a 6-month grace period. Over the course of 4 years, the homebuyer "
            "paid Rs. 1.12 Crores, representing more than 95% of the total purchase consideration. By late 2017, "
            "construction was far from complete, no Occupancy Certificate (OC) was obtained, and the developer "
            "failed to offer possession. The homebuyer filed a consumer complaint before the National Consumer "
            "Disputes Redressal Commission (NCDRC) seeking full refund of Rs. 1.12 Crores along with 18% p.a. "
            "interest for deficiency of service. The developer resisted the complaint contending that following "
            "the enforcement of the Real Estate (Regulation and Development) Act, 2016 (RERA), consumer forums "
            "lose jurisdiction over real estate disputes and all remedies must strictly be pursued before the "
            "RERA Authority under Section 18 of RERA."
        ),
    },
    {
        "id": "ibc_moratorium_vs_138_ni_act",
        "title": "3. IBC Section 14 Moratorium vs. Section 138/141 NI Act Cheque Dishonour (SAMPLE_INDIAN_LEGAL_CASE_FACTS.md §3)",
        "facts": (
            "Shah Brothers Ispat supplied steel raw materials worth Rs. 13.85 Crores to a corporate debtor company "
            "manufacturing automotive components. To clear outstanding dues, the corporate debtor issued 51 cheques "
            "signed by its Managing Director and Executive Directors. Upon presentation, all 51 cheques were returned "
            "dishonoured with the remark 'Exceeds Arrangement'. Statutory demand notices under Section 138 NI Act "
            "were served. Upon failure to pay, the supplier filed criminal complaints under Section 138 read with "
            "Section 141 NI Act before the Magistrate in Mumbai against the company as well as its signatory directors. "
            "Subsequently, an operational creditor initiated insolvency proceedings under Section 9 IBC against the "
            "corporate debtor. The National Company Law Tribunal (NCLT) admitted the petition and declared a "
            "moratorium under Section 14 IBC. The directors filed a petition before the High Court seeking stay of "
            "Section 138 proceedings, arguing that Section 14 IBC prohibits continuation of all suits and proceedings "
            "against the company and its management."
        ),
    },
]


@dataclass
class HybridSearchHit:
    """A deduplicated case hit from hybrid RRF search."""

    rank: int
    case_id: str
    title: str
    citation: str
    decision_date: str
    year: int
    disposal: str
    rrf_score: float
    matched_chunk_type: str
    provisions: list[str]
    snippet: str


def hybrid_search_cases(
    client: QdrantClient,
    embedder: HybridEmbedder,
    query_text: str,
    top_k: int = 10,
    prefetch_limit: int = 50,
    collection_name: str = COLLECTION_NAME,
    query_filter: models.Filter | None = None,
) -> list[HybridSearchHit]:
    """Execute a hybrid dense + BM25 sparse search fused via RRF and return top_k distinct cases."""
    hybrid_emb = embedder.embed_hybrid([query_text], show_progress=False)
    dense_vec = hybrid_emb.dense[0]
    sparse_vec = hybrid_emb.sparse[0]

    response = client.query_points(
        collection_name=collection_name,
        prefetch=[
            models.Prefetch(
                query=dense_vec,
                using=DENSE_VECTOR_NAME,
                limit=prefetch_limit,
                filter=query_filter,
            ),
            models.Prefetch(
                query=models.SparseVector(
                    indices=sparse_vec.indices,
                    values=sparse_vec.values,
                ),
                using=SPARSE_VECTOR_NAME,
                limit=prefetch_limit,
                filter=query_filter,
            ),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=prefetch_limit,
        with_payload=True,
    )

    seen_cases: set[str] = set()
    hits: list[HybridSearchHit] = []

    for pt in response.points:
        payload: dict[str, Any] = pt.payload or {}
        cid = str(payload.get("case_id") or "")
        if not cid or cid in seen_cases:
            continue
        seen_cases.add(cid)
        text = str(payload.get("text") or "")
        snippet = text[:220].replace("\n", " ") + ("..." if len(text) > 220 else "")
        hits.append(
            HybridSearchHit(
                rank=len(hits) + 1,
                case_id=cid,
                title=str(payload.get("title") or ""),
                citation=str(payload.get("citation") or ""),
                decision_date=str(payload.get("decision_date") or ""),
                year=int(payload.get("year") or 0),
                disposal=str(payload.get("disposal") or "unknown"),
                rrf_score=round(float(pt.score or 0.0), 4),
                matched_chunk_type=str(payload.get("chunk_type") or ""),
                provisions=list(payload.get("provisions") or []),
                snippet=snippet,
            )
        )
        if len(hits) >= top_k:
            break

    return hits


def run_demo(
    qdrant_mode: str = "local",
    qdrant_path: Path | str | None = None,
    top_k: int = 10,
) -> dict[str, list[HybridSearchHit]]:
    """Run the 3 benchmark queries and print a formatted report."""
    resolved_path = Path(qdrant_path) if qdrant_path is not None else (INDEXER_ROOT / "output" / "qdrant")
    client = get_qdrant_client(mode=qdrant_mode, local_path=resolved_path)
    embedder = HybridEmbedder()
    all_results: dict[str, list[HybridSearchHit]] = {}

    try:
        count = client.count(collection_name=COLLECTION_NAME, exact=True).count
        print(f"=== VerdictIQ Hybrid Case Search Demo (collection={COLLECTION_NAME}, points={count}) ===\n")

        for pattern in DEMO_FACT_PATTERNS:
            extracted_provs = extract_provisions(pattern["facts"])
            print("=" * 100)
            print(pattern["title"])
            print(f"Extracted Query Provisions: {extracted_provs}")
            print("-" * 100)

            hits = hybrid_search_cases(
                client=client,
                embedder=embedder,
                query_text=pattern["facts"],
                top_k=top_k,
            )
            all_results[pattern["id"]] = hits

            for h in hits:
                provs_str = ", ".join(h.provisions[:8]) if h.provisions else "none"
                print(
                    f"#{h.rank:02d} [RRF={h.rrf_score:.4f}] {h.case_id} | {h.title}\n"
                    f"    Citation: {h.citation} | Date: {h.decision_date} | Disposal: {h.disposal} | Role: {h.matched_chunk_type}\n"
                    f"    Provisions: [{provs_str}]\n"
                    f"    Snippet: {h.snippet}"
                )
            print()
    finally:
        client.close()

    return all_results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run VerdictIQ hybrid dense + BM25 RRF search demo.")
    parser.add_argument("--qdrant", choices=["local", "cloud"], default="local")
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args()
    run_demo(qdrant_mode=args.qdrant, top_k=args.top_k)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
