"""Role-aware chunking and deterministic UUIDv5 point ID generation (`docs/parallel/README.md` §2.3).

Contract requirements:
- `chunk_type ∈ {facts, issues, arguments, analysis, ratio, ruling, headnote, other}`
- `text` length ≤ 1500 characters with small overlap
- FACTS and RATIO chunks are mandatory when available
- Point ID: `uuid5(NAMESPACE_URL, f"{case_id}|{chunk_type}|{chunk_index}")`
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from verdictiq_indexer.segment import VALID_CHUNK_TYPES, SegmentedSection

MAX_CHUNK_CHARS = 1500
DEFAULT_OVERLAP_CHARS = 150

# Priority order when capping chunks per case on CPU so FACTS, RATIO, and HEADNOTE are always preserved
ROLE_PRIORITY_ORDER = (
    "facts",
    "ratio",
    "headnote",
    "issues",
    "ruling",
    "analysis",
    "arguments",
    "other",
)


def make_point_id(case_id: str, chunk_type: str, chunk_index: int) -> str:
    """Compute the deterministic UUIDv5 point ID required by `docs/parallel/README.md` §2.3."""
    if chunk_type not in VALID_CHUNK_TYPES:
        raise ValueError(f"Invalid chunk_type: {chunk_type!r}")
    key = f"{case_id}|{chunk_type}|{chunk_index}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))


@dataclass
class JudgmentChunk:
    """A role-aware text chunk ready for embedding and Qdrant upsert."""

    case_id: str
    chunk_type: str
    chunk_index: int
    text: str
    point_id: str


def split_text_with_overlap(
    text: str,
    max_chars: int = MAX_CHUNK_CHARS,
    overlap: int = DEFAULT_OVERLAP_CHARS,
) -> list[str]:
    """Split text into chunks of at most `max_chars` characters with `overlap` characters."""
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return []
    if max_chars <= 0:
        raise ValueError("max_chars must be > 0")
    if overlap < 0 or overlap >= max_chars:
        overlap = max(0, min(overlap, max_chars // 4))

    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    n = len(cleaned)

    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            # Prefer breaking at a sentence boundary (. ) or space in the last 25% of the window
            window = cleaned[start:end]
            min_break = int(max_chars * 0.65)
            sent_break = -1
            for m in re.finditer(r"[\.\?;]\s+", window):
                if m.end() >= min_break:
                    sent_break = m.end()
            if sent_break != -1:
                end = start + sent_break
            else:
                space_break = window.rfind(" ", min_break)
                if space_break != -1:
                    end = start + space_break

        piece = cleaned[start:end].strip()
        if len(piece) > max_chars:
            piece = piece[:max_chars].strip()
        if piece and (not chunks or piece != chunks[-1]):
            chunks.append(piece)

        if end >= n:
            break

        next_start = max(start + 1, end - overlap)
        # Advance to next word boundary so we don't start mid-word
        if next_start < n and cleaned[next_start - 1] != " ":
            sp = cleaned.find(" ", next_start, min(n, next_start + 30))
            if sp != -1:
                next_start = sp + 1
        start = next_start

    return chunks


def chunk_sections(
    case_id: str,
    sections: list[SegmentedSection],
    max_chars: int = MAX_CHUNK_CHARS,
    overlap: int = DEFAULT_OVERLAP_CHARS,
    max_chunks_per_case: int | None = None,
) -> list[JudgmentChunk]:
    """Convert segmented rhetorical-role sections into role-aware chunks (≤ 1,500 chars).

    Guarantees FACTS and RATIO chunks are included when present in `sections`.
    """
    # Group raw text by chunk_type in order of appearance so contiguous or multiple sections
    # of the same role receive deterministic chunk_index 0, 1, 2...
    by_role: dict[str, list[str]] = {}
    role_order: list[str] = []
    for sec in sections:
        role = sec.chunk_type if sec.chunk_type in VALID_CHUNK_TYPES else "other"
        pieces = split_text_with_overlap(sec.text, max_chars=max_chars, overlap=overlap)
        if not pieces:
            continue
        if role not in by_role:
            by_role[role] = []
            role_order.append(role)
        by_role[role].extend(pieces)

    role_chunks: dict[str, list[JudgmentChunk]] = {}
    for role, pieces in by_role.items():
        role_chunks[role] = [
            JudgmentChunk(
                case_id=case_id,
                chunk_type=role,
                chunk_index=idx,
                text=txt[:max_chars],
                point_id=make_point_id(case_id, role, idx),
            )
            for idx, txt in enumerate(pieces)
        ]

    if max_chunks_per_case is None:
        all_chunks: list[JudgmentChunk] = []
        for role in role_order:
            all_chunks.extend(role_chunks[role])
        return all_chunks

    # When max_chunks_per_case is specified, pick in round-robin priority order
    # so mandatory FACTS and RATIO chunks (and HEADNOTE/ISSUES/RULING) are always retained.
    selected: list[JudgmentChunk] = []
    cursors: dict[str, int] = {r: 0 for r in role_chunks}
    ordered_roles = [r for r in ROLE_PRIORITY_ORDER if r in role_chunks]

    while len(selected) < max_chunks_per_case and ordered_roles:
        progressed = False
        for role in list(ordered_roles):
            idx = cursors[role]
            if idx < len(role_chunks[role]):
                selected.append(role_chunks[role][idx])
                cursors[role] = idx + 1
                progressed = True
                if len(selected) >= max_chunks_per_case:
                    break
            else:
                ordered_roles.remove(role)
        if not progressed:
            break

    return selected
