"""PDF to clean text extractor using PyMuPDF (fitz).

Strips Supreme Court Reports (eSCR) running headers, footers, page numbers,
digital signature banners, and SCR margin line letters (A-H).
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from pathlib import Path

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]

logger = logging.getLogger(__name__)

# Patterns matching common eSCR / Supreme Court judgment headers, footers, and page numbers
HEADER_FOOTER_PATTERNS = [
    re.compile(r"^\s*\d*\s*SUPREME\s+COURT\s+REPORTS\s*(\[\d{4}\]\s*\d+\s*S\.?C\.?R\.?)?\s*\d*\s*$", re.IGNORECASE),
    re.compile(r"^\s*\[\d{4}\]\s*\d+\s*S\.?C\.?R\.?\s*(SUPREME\s+COURT\s+REPORTS)?\s*\d*\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d+\s+\[\d{4}\]\s*\d+\s*S\.?C\.?R\.?\s*$", re.IGNORECASE),
    re.compile(r"^\s*\[\d{4}\]\s*\d+\s*S\.?C\.?R\.?\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*Page\s+\d+(\s+of\s+\d+)?\s*$", re.IGNORECASE),
    re.compile(r"^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$"),
    re.compile(r"^\s*Signature\s+Not\s+Verified\s*$", re.IGNORECASE),
    re.compile(r"^\s*Digitally\s+signed\s+by\b.*$", re.IGNORECASE),
    re.compile(r"^\s*Date:\s*\d{4}\.\d{2}\.\d{2}\b.*$", re.IGNORECASE),
    re.compile(r"^\s*Reason:\s*.*$", re.IGNORECASE),
    # Standalone SCR margin letters A-H
    re.compile(r"^\s*[A-H]\s*$"),
]


def is_header_or_footer_line(line: str) -> bool:
    """Return True if a line matches a known page number, SCR running header, or margin marker."""
    stripped = line.strip()
    if not stripped:
        return False
    for pat in HEADER_FOOTER_PATTERNS:
        if pat.match(stripped):
            return True
    return False


def clean_extracted_pages(raw_pages: list[str]) -> str:
    """Clean a list of raw page strings by dropping repeated headers/footers and normalizing whitespace."""
    if not raw_pages:
        return ""

    # Identify lines that repeat at the top or bottom of >= 3 pages (running case title headers)
    edge_line_counts: Counter[str] = Counter()
    page_lines_list: list[list[str]] = []

    for page_text in raw_pages:
        lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
        page_lines_list.append(lines)
        edge_candidates = set(lines[:3] + lines[-3:])
        for cand in edge_candidates:
            # Normalize digits out to catch running headers like "554 RAMNATH v. FCI [2020] 4 S.C.R."
            norm = re.sub(r"\b\d+\b", "", cand).strip().upper()
            if len(norm) >= 5:
                edge_line_counts[norm] += 1

    min_repeat = 3 if len(raw_pages) >= 4 else 2
    repeated_edges = {
        norm for norm, count in edge_line_counts.items() if count >= min_repeat and len(raw_pages) > 1
    }

    cleaned_pages: list[str] = []
    for lines in page_lines_list:
        kept_lines: list[str] = []
        for idx, ln in enumerate(lines):
            if is_header_or_footer_line(ln):
                continue
            is_edge = idx < 3 or idx >= len(lines) - 3
            if is_edge:
                norm = re.sub(r"\b\d+\b", "", ln).strip().upper()
                if norm in repeated_edges:
                    continue
                # Also catch running header lines containing "[YYYY] X S.C.R." at page edges
                if re.search(r"\[\d{4}\]\s*\d+\s*S\.?C\.?R\.?", ln, flags=re.IGNORECASE):
                    continue
                # Catch running judge attribution at top of SCR pages e.g. "604 SUPREME COURT REPORTS" or "[NAME, J.]"
                if idx < 2 and re.match(r"^\[[A-Z\.\s,]+\s+J\.?\]$", ln.strip()):
                    continue
            kept_lines.append(ln)
        if kept_lines:
            cleaned_pages.append("\n".join(kept_lines))

    full_text = "\n\n".join(cleaned_pages)
    # Rejoin hyphenated word breaks across lines (e.g., "anticip-\natory" -> "anticipatory")
    full_text = re.sub(r"([a-z])-\n([a-z])", r"\1\2", full_text)
    # Collapse 3+ newlines into double newline
    full_text = re.sub(r"\n{3,}", "\n\n", full_text)
    return full_text.strip()


def extract_pdf_text(pdf_path: Path | str) -> str:
    """Extract clean judgment text from a PDF file using PyMuPDF."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    raw_pages: list[str] = []
    with fitz.open(pdf_path) as doc:
        page_count = len(doc)
        for page in doc:
            rect = page.rect
            height = rect.height
            # Filter out blocks in the extreme top 5% and bottom 5% if multi-page
            blocks = page.get_text("blocks")
            # Sort blocks top-to-bottom, left-to-right
            blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
            page_chunks: list[str] = []
            for b in blocks:
                x0, y0, x1, y1, text, _block_no, block_type = b
                if block_type != 0:  # skip image blocks
                    continue
                txt = text.strip()
                if not txt:
                    continue
                if page_count > 1 and (y1 < height * 0.055 or y0 > height * 0.945):
                    # Check if it looks like a running header or page number
                    if is_header_or_footer_line(txt) or re.search(r"S\.?C\.?R\.?|SUPREME COURT REPORTS", txt, re.I):
                        continue
                # Strip left/right margin single-letter SCR markers (A-H)
                if len(txt) == 1 and txt in "ABCDEFGH" and (x1 < rect.width * 0.18 or x0 > rect.width * 0.82):
                    continue
                page_chunks.append(txt)
            raw_pages.append("\n".join(page_chunks))

    return clean_extracted_pages(raw_pages)
