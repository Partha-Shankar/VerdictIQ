"""Resumable downloader for AWS Open Data `indian-supreme-court-judgments` (CC-BY-4.0).

Fetches `metadata/parquet/year=YYYY/metadata.parquet` and streams English PDFs from
`data/tar/year=YYYY/english/english.tar` without requiring an AWS account or AWS CLI.
"""

from __future__ import annotations

import html
import io
import json
import logging
import re
import tarfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)

S3_BASE_URL = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
DATASET_VERSION = "dattam-sc-v1"

# Keywords used when sampling a subset (--limit) so that key statutory domains
# (498A/dowry, 438 anticipatory bail, 138 NI Act, IBC moratorium, RERA, arbitration, Art 21)
# are well-represented alongside sequential cases.
SAMPLE_PRIORITY_KEYWORDS = (
    "498a",
    "498-a",
    "anticipatory bail",
    "s. 438",
    "s.438",
    "section 438",
    "dowry",
    "304b",
    "304-b",
    "sushila aggarwal",
    "arnesh kumar",
    "imperia structures",
    "mohanraj",
    "shah brothers",
    "negotiable instruments",
    "s. 138",
    "s.138",
    "insolvency and bankruptcy",
    "moratorium",
    "real estate (regulation",
    "rera",
    "consumer protection",
    "arbitration and conciliation",
    # Added by the Captain: core litigation domains + landmark authorities lawyers cite most.
    "quash", "section 482", "s. 482", "inherent power", "bhajan lal", "neeharika",
    "regular bail", "section 439", "s. 439", "satender kumar antil", "gurbaksh singh sibbia", "siddharam",
    "article 21", "article 14", "article 226", "article 32", "habeas corpus", "personal liberty",
    "maneka gandhi", "puttaswamy", "kesavananda", "lalita kumari", "d.k. basu",
    "section 302", "murder", "section 307", "section 376", "section 420", "cheating", "section 406",
    "criminal breach of trust", "section 34", "common intention", "circumstantial evidence",
    "section 125", "maintenance", "domestic violence", "rangappa", "dashrath rupsingh",
    "specific performance", "injunction", "limitation act", "condonation of delay", "order vii rule 11",
    "service law", "reservation", "land acquisition", "motor vehicles act", "compensation",
)


@dataclass
class JudgmentMetadata:
    """Normalized metadata record for a Supreme Court judgment."""

    case_id: str
    title: str
    petitioner: str
    respondent: str
    court: str
    decision_date: str  # ISO YYYY-MM-DD
    year: int
    citation: str
    judges: list[str] = field(default_factory=list)
    bench_size: int = 1
    disposal_raw: str = ""
    disposal: str = "unknown"
    path: str = ""
    cnr: str = ""
    headnote_text: str = ""
    source_url: str = ""
    dataset_version: str = DATASET_VERSION
    pdf_path: str = ""


def parse_year_range(years_arg: str) -> list[int]:
    """Parse '--years 2020-2021' or '--years 2020,2021' or '--years 2020' into sorted ints."""
    years_arg = years_arg.strip()
    if "-" in years_arg and "," not in years_arg:
        start_s, end_s = years_arg.split("-", 1)
        start, end = int(start_s.strip()), int(end_s.strip())
        if end < start:
            raise ValueError(f"Invalid year range: {years_arg}")
        return list(range(start, end + 1))
    years: list[int] = []
    for part in years_arg.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            s, e = part.split("-", 1)
            years.extend(range(int(s), int(e) + 1))
        else:
            years.append(int(part))
    return sorted(set(years))


def normalize_iso_date(raw_date: str | None, fallback_year: int) -> str:
    """Convert DD-MM-YYYY or YYYY-MM-DD into ISO YYYY-MM-DD."""
    if not raw_date:
        return f"{fallback_year:04d}-01-01"
    raw_date = raw_date.strip()
    m_dmy = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", raw_date)
    if m_dmy:
        day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        return f"{year:04d}-{month:02d}-{day:02d}"
    m_ymd = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", raw_date)
    if m_ymd:
        year, month, day = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        return f"{year:04d}-{month:02d}-{day:02d}"
    return f"{fallback_year:04d}-01-01"


def normalize_disposal(raw: str | None) -> str:
    """Map disposal string to contract enum: allowed | dismissed | partly_allowed | unknown."""
    if not raw:
        return "unknown"
    low = raw.lower().strip()
    if "partly" in low or "partial" in low or "modified" in low:
        return "partly_allowed"
    if "dismiss" in low or "reject" in low:
        return "dismissed"
    if "allow" in low or "decreed" in low or "quash" in low or "set aside" in low:
        return "allowed"
    return "unknown"


def parse_raw_html_fields(raw_html: str | None, fallback_judge: str | None) -> tuple[list[str], int, str]:
    """Extract full Coram judges list, bench size, and eSCR editorial headnote from raw_html."""
    judges: list[str] = []
    bench_size = 0
    headnote = ""

    if raw_html:
        # 1. Extract Coram block: <strong>Coram : ...</strong>
        coram_match = re.search(r"<strong>\s*Coram\s*:\s*(.*?)</strong>", raw_html, flags=re.IGNORECASE | re.DOTALL)
        if coram_match:
            coram_inner = re.sub(r"<[^>]+>", "", coram_match.group(1))
            coram_inner = html.unescape(coram_inner).replace("*", "")
            for j in coram_inner.split(","):
                clean_j = " ".join(j.strip().split())
                if clean_j and clean_j not in judges:
                    judges.append(clean_j)

        # 2. Extract Bench size: Bench :</span><font ...> 2 Judges</font>
        bench_match = re.search(r"Bench\s*:.*?(\d+)\s*Judge", raw_html, flags=re.IGNORECASE | re.DOTALL)
        if bench_match:
            bench_size = int(bench_match.group(1))

        # 3. Extract eSCR headnote snippet between Coram</strong><br> and <br><strong class='caseDetailsTD'
        hn_match = re.search(
            r"<strong>\s*Coram\s*:.*?</strong>\s*<br>\s*(.*?)\s*<br>\s*<strong\s+class=['\"]caseDetailsTD['\"]",
            raw_html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if hn_match:
            hn_raw = re.sub(r"<[^>]+>", " ", hn_match.group(1))
            headnote = " ".join(html.unescape(hn_raw).split())

    if not judges and fallback_judge:
        for j in str(fallback_judge).split(","):
            clean_j = " ".join(j.replace("*", "").strip().split())
            if clean_j:
                judges.append(clean_j)

    if bench_size <= 0:
        bench_size = max(1, len(judges))

    return judges, bench_size, headnote


def row_to_metadata(row: dict[str, Any], year: int) -> JudgmentMetadata:
    """Convert a metadata.parquet row dictionary into a normalized JudgmentMetadata instance."""
    path_id = str(row.get("path") or "").strip()
    raw_case_id = str(row.get("case_id") or row.get("nc_display") or path_id).strip()
    # Canonical case_id: compact uppercase or path_id fallback (e.g. "2020_INSC_106" or "2020 INSC 106")
    case_id = re.sub(r"\s+", "_", raw_case_id) if raw_case_id else path_id

    title = " ".join(str(row.get("title") or "").split())
    petitioner = " ".join(str(row.get("petitioner") or "").split())
    respondent = " ".join(str(row.get("respondent") or "").split())
    if not title and (petitioner or respondent):
        title = f"{petitioner} v. {respondent}".strip()

    court = str(row.get("court") or "Supreme Court of India").strip() or "Supreme Court of India"
    decision_date = normalize_iso_date(row.get("decision_date"), year)
    citation = str(row.get("citation") or raw_case_id).strip()
    disposal_raw = str(row.get("disposal_nature") or "").strip()
    disposal = normalize_disposal(disposal_raw)
    judges, bench_size, headnote = parse_raw_html_fields(row.get("raw_html"), row.get("judge"))

    if not headnote and row.get("description"):
        headnote = " ".join(str(row.get("description")).split())

    source_url = f"{S3_BASE_URL}/data/tar/year={year}/english/english.tar#{path_id}_EN.pdf"

    return JudgmentMetadata(
        case_id=case_id,
        title=title,
        petitioner=petitioner,
        respondent=respondent,
        court=court,
        decision_date=decision_date,
        year=year,
        citation=citation,
        judges=judges,
        bench_size=bench_size,
        disposal_raw=disposal_raw,
        disposal=disposal,
        path=path_id,
        cnr=str(row.get("cnr") or "").strip(),
        headnote_text=headnote,
        source_url=source_url,
        dataset_version=DATASET_VERSION,
    )


def download_year_metadata(year: int, output_dir: Path, client: httpx.Client) -> list[dict[str, Any]]:
    """Download or read cached metadata.parquet for a given year."""
    meta_dir = output_dir / "raw" / "metadata" / f"year={year}"
    meta_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = meta_dir / "metadata.parquet"

    if not parquet_path.exists() or parquet_path.stat().st_size == 0:
        url = f"{S3_BASE_URL}/metadata/parquet/year={year}/metadata.parquet"
        logger.info("Downloading metadata for year %d from %s", year, url)
        resp = client.get(url, timeout=60.0)
        resp.raise_for_status()
        tmp_path = parquet_path.with_suffix(".parquet.tmp")
        tmp_path.write_bytes(resp.content)
        tmp_path.replace(parquet_path)

    table = pq.read_table(parquet_path)
    return table.to_pylist()


def _select_rows_for_year(
    rows: list[dict[str, Any]],
    available_files: set[str] | None,
    per_year_limit: int | None,
) -> list[dict[str, Any]]:
    """Filter rows with valid English PDFs and select up to per_year_limit."""
    valid_rows: list[dict[str, Any]] = []
    for r in rows:
        path_id = str(r.get("path") or "").strip()
        if not path_id:
            continue
        pdf_name = f"{path_id}_EN.pdf"
        if available_files is not None and pdf_name not in available_files:
            continue
        valid_rows.append(r)

    if per_year_limit is None or len(valid_rows) <= per_year_limit:
        return valid_rows

    # Prioritize rows matching key legal domains so sample runs include relevant criminal/civil/bail cases
    priority_rows: list[dict[str, Any]] = []
    other_rows: list[dict[str, Any]] = []
    for r in valid_rows:
        blob = f"{r.get('title', '')} {r.get('raw_html', '')}".lower()
        if any(kw in blob for kw in SAMPLE_PRIORITY_KEYWORDS):
            priority_rows.append(r)
        else:
            other_rows.append(r)

    selected = priority_rows[:per_year_limit]
    if len(selected) < per_year_limit:
        selected.extend(other_rows[: per_year_limit - len(selected)])
    return selected


def fetch_english_index(year: int, client: httpx.Client) -> dict[str, Any] | None:
    """Fetch `english.index.json` for a year if available."""
    url = f"{S3_BASE_URL}/data/tar/year={year}/english/english.index.json"
    try:
        resp = client.get(url, timeout=30.0)
        if resp.status_code == 200:
            return resp.json()
    except httpx.HTTPError as exc:
        logger.warning("Could not fetch english.index.json for %d: %s", year, exc)
    return None


def _stream_extract_needed_pdfs(
    tar_url: str,
    needed_files: dict[str, Path],
    client: httpx.Client,
) -> int:
    """Stream a remote uncompressed tar over HTTP and extract only `needed_files`."""
    pending = {name: dest for name, dest in needed_files.items() if not (dest.exists() and dest.stat().st_size > 0)}
    if not pending:
        return 0

    extracted_count = 0
    logger.info("Streaming %s for %d needed PDFs...", tar_url, len(pending))
    with client.stream("GET", tar_url, timeout=180.0) as resp:
        resp.raise_for_status()
        raw_stream = _IterByteStream(resp.iter_bytes(chunk_size=262144))
        with tarfile.open(fileobj=raw_stream, mode="r|*") as tf:
            for member in tf:
                if not member.isfile():
                    continue
                member_basename = Path(member.name).name
                dest_path = pending.get(member_basename)
                if dest_path is None:
                    continue
                fobj = tf.extractfile(member)
                if fobj is None:
                    continue
                data = fobj.read()
                if data:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp_path = dest_path.with_suffix(".pdf.tmp")
                    tmp_path.write_bytes(data)
                    tmp_path.replace(dest_path)
                    extracted_count += 1
                    del pending[member_basename]
                    if not pending:
                        logger.info("All needed PDFs extracted from %s; closing stream early.", tar_url)
                        break
    return extracted_count


class _IterByteStream(io.RawIOBase):
    """File-like read stream wrapping an iterator of byte chunks for streaming tarfile."""

    def __init__(self, chunk_iter):
        self._iter = iter(chunk_iter)
        self._buf = bytearray()

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:
        target = len(b)
        while len(self._buf) < target:
            try:
                chunk = next(self._iter)
            except StopIteration:
                break
            if chunk:
                self._buf.extend(chunk)
        n = min(target, len(self._buf))
        if n == 0:
            return 0
        b[:n] = self._buf[:n]
        del self._buf[:n]
        return n


def download_corpus(
    years_arg: str = "2020-2021",
    limit: int | None = 200,
    output_dir: Path | str = Path("output"),
) -> list[JudgmentMetadata]:
    """Download metadata and English PDFs for selected years (resumable).

    Returns a list of `JudgmentMetadata` with `pdf_path` populated.
    """
    output_dir = Path(output_dir)
    years = parse_year_range(years_arg)
    if not years:
        raise ValueError(f"No valid years parsed from {years_arg!r}")

    # Distribute limit across years
    per_year_limits: dict[int, int | None] = {}
    if limit is not None:
        base = limit // len(years)
        rem = limit % len(years)
        for idx, y in enumerate(years):
            per_year_limits[y] = base + (1 if idx < rem else 0)
    else:
        for y in years:
            per_year_limits[y] = None

    all_records: list[JudgmentMetadata] = []

    with httpx.Client(follow_redirects=True) as client:
        for year in years:
            year_limit = per_year_limits[year]
            if year_limit == 0:
                continue

            rows = download_year_metadata(year, output_dir, client)
            index_data = fetch_english_index(year, client)

            available_files: set[str] | None = None
            tar_parts: list[str] = ["english.tar"]
            if index_data and isinstance(index_data.get("parts"), list):
                available_files = set()
                tar_parts = []
                for part in index_data["parts"]:
                    part_name = part.get("name")
                    if part_name:
                        tar_parts.append(part_name)
                    for fname in part.get("files", []):
                        available_files.add(Path(fname).name)

            selected_rows = _select_rows_for_year(rows, available_files, year_limit)
            pdf_dir = output_dir / "raw" / "pdfs" / f"year={year}"
            pdf_dir.mkdir(parents=True, exist_ok=True)

            year_records: list[JudgmentMetadata] = []
            needed_files: dict[str, Path] = {}
            for r in selected_rows:
                meta = row_to_metadata(r, year)
                pdf_filename = f"{meta.path}_EN.pdf"
                pdf_path = pdf_dir / pdf_filename
                meta.pdf_path = str(pdf_path)
                year_records.append(meta)
                if not (pdf_path.exists() and pdf_path.stat().st_size > 0):
                    needed_files[pdf_filename] = pdf_path

            if needed_files:
                for part_name in tar_parts:
                    tar_url = f"{S3_BASE_URL}/data/tar/year={year}/english/{part_name}"
                    _stream_extract_needed_pdfs(tar_url, needed_files, client)
                    # Remove already downloaded
                    needed_files = {
                        k: v for k, v in needed_files.items() if not (v.exists() and v.stat().st_size > 0)
                    }
                    if not needed_files:
                        break

            # Keep only records whose PDF exists on disk
            for meta in year_records:
                p = Path(meta.pdf_path)
                if p.exists() and p.stat().st_size > 0:
                    all_records.append(meta)
                else:
                    logger.warning("Missing PDF for %s (%s)", meta.case_id, meta.pdf_path)

    manifest_path = output_dir / "raw" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps([asdict(r) for r in all_records], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Downloaded/verified %d judgments across years %s", len(all_records), years)
    return all_records
