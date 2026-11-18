"""Command-line entrypoint for the VerdictIQ offline Supreme Court corpus indexer.

Usage:
    python -m verdictiq_indexer run --years 2020-2021 --limit 200 --qdrant local
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from verdictiq_indexer.chunk import chunk_sections
from verdictiq_indexer.download import download_corpus
from verdictiq_indexer.embed import HybridEmbedder
from verdictiq_indexer.entities import extract_case_entities, extract_provisions
from verdictiq_indexer.export import (
    ProcessedCaseRecord,
    export_parquet_side_outputs,
    export_sample_fixture_jsonl,
)
from verdictiq_indexer.extract import extract_pdf_text
from verdictiq_indexer.segment import SEGMENTER_BACKEND, segment_judgment
from verdictiq_indexer.upsert import (
    COLLECTION_NAME,
    PreparedChunkRecord,
    build_chunk_payload,
    ensure_collection,
    get_qdrant_client,
    upsert_prepared_chunks,
)

logger = logging.getLogger("verdictiq_indexer")

INDEXER_ROOT = Path(__file__).resolve().parent.parent


def run_pipeline(
    years: str = "2020-2021",
    limit: int | None = 200,
    qdrant_mode: str = "local",
    output_dir: Path | str | None = None,
    max_chunks_per_case: int | None = 3,
    batch_size: int = 16,
    recreate_collection: bool = False,
    export_sample: bool = True,
) -> dict[str, int | str]:
    """Execute the end-to-end offline indexing pipeline."""
    load_dotenv(INDEXER_ROOT / ".env")

    out_path = Path(output_dir) if output_dir is not None else (INDEXER_ROOT / "output")
    out_path.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    logger.info(
        "Starting VerdictIQ indexer pipeline (years=%s, limit=%s, qdrant=%s, segmenter=%s, output=%s)",
        years,
        limit,
        qdrant_mode,
        SEGMENTER_BACKEND,
        out_path,
    )

    # 1. Download metadata & English PDFs
    metadata_list = download_corpus(years_arg=years, limit=limit, output_dir=out_path)
    if not metadata_list:
        raise RuntimeError(f"No judgments downloaded for years={years}")

    # 2. Extract clean text, segment rhetorical roles, extract legal entities, and build chunks
    processed_cases: list[ProcessedCaseRecord] = []
    prepared_chunks: list[PreparedChunkRecord] = []
    facts_ratio_both_count = 0

    for idx, meta in enumerate(metadata_list, 1):
        try:
            full_text = extract_pdf_text(meta.pdf_path)
        except Exception as exc:
            logger.warning("Failed to extract PDF %s (%s): %s", meta.case_id, meta.pdf_path, exc)
            continue

        if not full_text.strip():
            logger.warning("Empty text extracted for %s", meta.case_id)
            continue

        sections = segment_judgment(full_text, headnote_text=meta.headnote_text)
        roles_found = {s.chunk_type for s in sections}
        if "facts" in roles_found and "ratio" in roles_found:
            facts_ratio_both_count += 1

        entities = extract_case_entities(
            full_text=full_text,
            headnote_text=meta.headnote_text,
            meta_judges=meta.judges,
            meta_bench_size=meta.bench_size,
            meta_disposal=meta.disposal,
            self_citation=meta.citation,
            self_case_id=meta.case_id,
        )

        chunks = chunk_sections(
            case_id=meta.case_id,
            sections=sections,
            max_chunks_per_case=max_chunks_per_case,
        )

        for ch in chunks:
            chunk_provs = extract_provisions(ch.text)
            payload = build_chunk_payload(
                meta=meta,
                entities=entities,
                chunk=ch,
                chunk_provisions=chunk_provs,
            )
            prepared_chunks.append(
                PreparedChunkRecord(
                    point_id=ch.point_id,
                    chunk=ch,
                    payload=payload,
                )
            )

        processed_cases.append(
            ProcessedCaseRecord(
                meta=meta,
                entities=entities,
                sections=sections,
                full_text=full_text,
            )
        )
        if idx % 25 == 0 or idx == len(metadata_list):
            logger.info(
                "Processed %d/%d PDFs (%d chunks prepared, FACTS+RATIO coverage=%.1f%%)",
                idx,
                len(metadata_list),
                len(prepared_chunks),
                100.0 * facts_ratio_both_count / max(1, len(processed_cases)),
            )

    # 3. Export Parquet side outputs (cases.parquet, citation_edges.parquet) and sample JSONL fixture
    cases_parquet, edges_parquet = export_parquet_side_outputs(processed_cases, output_dir=out_path)
    if export_sample:
        sample_path = INDEXER_ROOT / "sample" / "sample_cases.jsonl"
        export_sample_fixture_jsonl(processed_cases, fixture_path=sample_path, max_cases=20)

    # 4. Compute hybrid dense (bge-small, 384-d) + sparse (Qdrant/bm25) vectors
    chunk_texts = [rec.chunk.text for rec in prepared_chunks]
    logger.info("Embedding %d chunks with bge-small (dense) + Qdrant/bm25 (sparse)...", len(chunk_texts))
    embedder = HybridEmbedder()
    embeddings = embedder.embed_hybrid(
        chunk_texts,
        dense_batch_size=batch_size,
        sparse_batch_size=64,
        show_progress=True,
    )

    # 5. Create/ensure Qdrant collection `sc_judgments_v1` and upsert points
    qdrant_path = out_path / "qdrant"
    client = get_qdrant_client(mode=qdrant_mode, local_path=qdrant_path)
    try:
        ensure_collection(client, collection_name=COLLECTION_NAME, recreate=recreate_collection)
        total_upserted = upsert_prepared_chunks(
            client=client,
            records=prepared_chunks,
            dense_vectors=embeddings.dense,
            sparse_vectors=embeddings.sparse,
            collection_name=COLLECTION_NAME,
        )
        collection_count = client.count(collection_name=COLLECTION_NAME, exact=True).count
    finally:
        client.close()

    elapsed = time.perf_counter() - t0
    summary = {
        "cases_processed": len(processed_cases),
        "facts_ratio_coverage_pct": round(100.0 * facts_ratio_both_count / max(1, len(processed_cases)), 2),
        "chunks_upserted": total_upserted,
        "qdrant_collection_count": collection_count,
        "cases_parquet": str(cases_parquet),
        "citation_edges_parquet": str(edges_parquet),
        "elapsed_seconds": round(elapsed, 2),
    }
    logger.info("Pipeline complete: %s", summary)
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verdictiq_indexer",
        description="VerdictIQ offline Supreme Court corpus indexer and Qdrant hybrid index builder.",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_p = subparsers.add_parser("run", help="Run the offline indexing pipeline.")
    run_p.add_argument("--years", type=str, default="2020-2021", help="Year or year range, e.g. 2020-2021")
    run_p.add_argument("--limit", type=int, default=200, help="Max judgments to index (0 for all)")
    run_p.add_argument(
        "--qdrant",
        type=str,
        choices=["local", "cloud", "memory"],
        default="local",
        help="Qdrant target mode (local stores in indexer/output/qdrant)",
    )
    run_p.add_argument("--output-dir", type=str, default=None, help="Override output directory")
    run_p.add_argument(
        "--max-chunks-per-case",
        type=int,
        default=3,
        help="Max role-prioritized chunks per case (0 for unlimited)",
    )
    run_p.add_argument("--batch-size", type=int, default=16, help="Dense embedding batch size")
    run_p.add_argument("--recreate", action="store_true", help="Recreate Qdrant collection from scratch")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args_list = list(argv) if argv is not None else sys.argv[1:]
    if not args_list or args_list[0].startswith("-"):
        args_list = ["run", *args_list]

    parser = build_parser()
    args = parser.parse_args(args_list)

    limit_val = None if (args.limit is not None and args.limit <= 0) else args.limit
    max_chunks_val = (
        None
        if (args.max_chunks_per_case is not None and args.max_chunks_per_case <= 0)
        else args.max_chunks_per_case
    )

    run_pipeline(
        years=args.years,
        limit=limit_val,
        qdrant_mode=args.qdrant,
        output_dir=args.output_dir,
        max_chunks_per_case=max_chunks_val,
        batch_size=args.batch_size,
        recreate_collection=args.recreate,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
