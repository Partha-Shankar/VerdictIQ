"""Parquet side-output exporter (`docs/parallel/README.md` §2.3).

Writes:
- `cases.parquet`: one row per case, metadata + full text per rhetorical role.
- `citation_edges.parquet`: `citing_case_id, cited_raw, cited_case_id (nullable)`.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from verdictiq_indexer.download import JudgmentMetadata
from verdictiq_indexer.entities import ExtractedEntities
from verdictiq_indexer.segment import SegmentedSection

logger = logging.getLogger(__name__)


@dataclass
class ProcessedCaseRecord:
    """Complete processed case representation for `cases.parquet`, `citation_edges.parquet`, and JSONL fixtures."""

    meta: JudgmentMetadata
    entities: ExtractedEntities
    sections: list[SegmentedSection] = field(default_factory=list)
    full_text: str = ""

    def role_text_map(self) -> dict[str, str]:
        """Aggregate text by rhetorical role (`facts`, `issues`, `arguments`, `analysis`, `ratio`, `ruling`, `headnote`, `other`)."""
        grouped: dict[str, list[str]] = {
            "facts": [],
            "issues": [],
            "arguments": [],
            "analysis": [],
            "ratio": [],
            "ruling": [],
            "headnote": [],
            "other": [],
        }
        for sec in self.sections:
            if sec.chunk_type in grouped:
                grouped[sec.chunk_type].append(sec.text)
            else:
                grouped["other"].append(sec.text)
        return {k: "\n\n".join(v) for k, v in grouped.items()}

    def to_case_row(self) -> dict[str, Any]:
        """Convert to a flat row dictionary for `cases.parquet`."""
        role_texts = self.role_text_map()
        return {
            "case_id": self.meta.case_id,
            "title": self.meta.title,
            "petitioner": self.meta.petitioner,
            "respondent": self.meta.respondent,
            "court": self.meta.court,
            "decision_date": self.meta.decision_date,
            "year": int(self.meta.year),
            "citation": self.meta.citation,
            "judges": list(self.entities.judges),
            "bench_size": int(self.entities.bench_size),
            "disposal": self.entities.disposal,
            "provisions": list(self.entities.provisions),
            "precedents_cited": list(self.entities.precedents_cited),
            "source_url": self.meta.source_url,
            "dataset_version": self.meta.dataset_version,
            "headnote_text": role_texts["headnote"],
            "facts_text": role_texts["facts"],
            "issues_text": role_texts["issues"],
            "arguments_text": role_texts["arguments"],
            "analysis_text": role_texts["analysis"],
            "ratio_text": role_texts["ratio"],
            "ruling_text": role_texts["ruling"],
            "other_text": role_texts["other"],
            "full_text": self.full_text,
        }


def _normalize_citation_token(cit: str) -> str:
    """Normalize a citation string for lookup (lowercase, stripped periods/brackets/spaces)."""
    s = cit.lower()
    s = re.sub(r"[\[\]\(\)\.,;]", " ", s)
    return " ".join(s.split())


def resolve_cited_case_id(
    cited_raw: str,
    citation_lookup: dict[str, str],
    title_lookup: list[tuple[str, int, str]],
) -> str | None:
    """Resolve a raw cited precedent string against the known corpus lookup tables."""
    norm_raw = _normalize_citation_token(cited_raw)
    if not norm_raw:
        return None

    # 1. Exact/substring match on normalized reporter citation (e.g. "[2020] 2 S.C.R. 1" or "2020 INSC 106")
    for cit_key, cid in citation_lookup.items():
        if cit_key and cit_key in norm_raw:
            return cid

    # 2. Party title + year match
    for title_norm, year, cid in title_lookup:
        if str(year) in norm_raw and title_norm and title_norm in norm_raw:
            return cid

    return None


def export_parquet_side_outputs(
    cases: list[ProcessedCaseRecord],
    output_dir: Path | str = Path("output"),
) -> tuple[Path, Path]:
    """Write `cases.parquet` and `citation_edges.parquet` per `docs/parallel/README.md` §2.3."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cases_path = output_dir / "cases.parquet"
    edges_path = output_dir / "citation_edges.parquet"

    case_rows = [c.to_case_row() for c in cases]
    cases_table = pa.Table.from_pylist(case_rows)
    pq.write_table(cases_table, cases_path)

    # Build lookup index from corpus cases to resolve internal citation edges where possible
    citation_lookup: dict[str, str] = {}
    title_lookup: list[tuple[str, int, str]] = []
    for c in cases:
        if c.meta.citation:
            citation_lookup[_normalize_citation_token(c.meta.citation)] = c.meta.case_id
        if c.meta.case_id:
            citation_lookup[_normalize_citation_token(c.meta.case_id.replace("_", " "))] = c.meta.case_id
        if c.meta.petitioner:
            pet_first = _normalize_citation_token(c.meta.petitioner.split("&")[0])
            if len(pet_first) >= 4:
                title_lookup.append((pet_first, int(c.meta.year), c.meta.case_id))

    edge_rows: list[dict[str, Any]] = []
    for c in cases:
        for raw_cite in c.entities.precedents_cited:
            resolved_id = resolve_cited_case_id(raw_cite, citation_lookup, title_lookup)
            if resolved_id == c.meta.case_id:
                continue
            edge_rows.append(
                {
                    "citing_case_id": c.meta.case_id,
                    "cited_raw": raw_cite,
                    "cited_case_id": resolved_id,
                }
            )

    edge_schema = pa.schema(
        [
            ("citing_case_id", pa.string()),
            ("cited_raw", pa.string()),
            ("cited_case_id", pa.string()),
        ]
    )
    edges_table = pa.Table.from_pylist(edge_rows, schema=edge_schema)
    pq.write_table(edges_table, edges_path)

    logger.info(
        "Exported %d cases to %s and %d citation edges to %s",
        len(case_rows),
        cases_path,
        len(edge_rows),
        edges_path,
    )
    return cases_path, edges_path


def export_sample_fixture_jsonl(
    cases: list[ProcessedCaseRecord],
    fixture_path: Path | str = Path("sample/sample_cases.jsonl"),
    max_cases: int = 20,
) -> Path:
    """Export a compact JSONL fixture (≤ 5 MB, ~20 processed cases) for backend tests."""
    fixture_path = Path(fixture_path)
    fixture_path.parent.mkdir(parents=True, exist_ok=True)

    selected = cases[:max_cases]
    lines: list[str] = []
    for c in selected:
        role_texts = c.role_text_map()
        record = {
            "case_id": c.meta.case_id,
            "title": c.meta.title,
            "court": c.meta.court,
            "decision_date": c.meta.decision_date,
            "year": int(c.meta.year),
            "citation": c.meta.citation,
            "judges": list(c.entities.judges),
            "bench_size": int(c.entities.bench_size),
            "disposal": c.entities.disposal,
            "provisions": list(c.entities.provisions),
            "precedents_cited": list(c.entities.precedents_cited[:25]),
            "source_url": c.meta.source_url,
            "dataset_version": c.meta.dataset_version,
            "roles": {
                k: v[:4000] for k, v in role_texts.items() if v
            },
        }
        lines.append(json.dumps(record, ensure_ascii=False))

    fixture_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("Wrote %d sample processed cases to %s (%d bytes)", len(selected), fixture_path, fixture_path.stat().st_size)
    return fixture_path
