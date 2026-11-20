"""
Build the Supreme Court catalogue (Qdrant collection `sc_catalogue_v1`) from AWS Open Data.

Source: the public bucket `indian-supreme-court-judgments` (eSCR / Supreme Court Reports metadata, CC-BY-4.0,
read without credentials). For every reported judgment since 1950 it stores the cause title, parties, bench and
author, neutral citation (INSC), official SCR citation, eSCR CNR, case number(s), decision date, disposal, bench
size, available translations, the official headnote preview and the PDF path — so lawyers can find a judgment by
party, judge, case number, citation or keywords, and open the official PDF in English or a regional language.

Dense (bge-small-en-v1.5, 384-d) + sparse (BM25) vectors over "title · case numbers · headnote" make it searchable
by meaning as well as by words. Re-running is safe: point IDs are derived from the neutral citation (or PDF path).

Usage (from backend/, dev only — needs `pip install pyarrow` in the venv; not a runtime dependency):
    python scripts/build_sc_catalogue.py --dry-run            # parse + stats, no upload
    python scripts/build_sc_catalogue.py                      # build / refresh the collection
    python scripts/build_sc_catalogue.py --years 2020-2025    # a subset
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BUCKET = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
COLLECTION = "sc_catalogue_v1"
UA = "Mozilla/5.0 (compatible; verdictiq-catalogue/1.0)"
_LIGATURE = re.compile(r"(?<=[A-Za-z])(ffi|ffl|fi|ff|fl) (?=[a-z])")


def fetch_year(year: int, cache: Path) -> Path | None:
    dest = cache / f"{year}.parquet"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    url = f"{BUCKET}/metadata/parquet/year={year}/metadata.parquet"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120) as r:
            dest.write_bytes(r.read())
        return dest
    except Exception as exc:  # noqa: BLE001
        print(f"  {year}: no metadata ({exc.__class__.__name__})")
        return None


def _text(fragment: str) -> str:
    t = re.sub(r"<[^>]+>", " ", fragment or "")
    t = html.unescape(t).replace("\xa0", " ")
    t = _LIGATURE.sub(r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def parse_row(row: dict) -> dict | None:
    from app.services.search.citations import case_number_keys, neutral_key, parse_scr

    raw = row.get("raw_html") or ""
    neutral = (row.get("case_id") or "").strip()  # "2023 INSC 1043"
    m = re.match(r"(\d{4})\s*INSC\s*(\d+)", neutral)
    nkey = neutral_key(m.group(1), m.group(2)) if m else ""
    scr = parse_scr(row.get("citation") or "")
    path = (row.get("path") or "").strip()
    if not (nkey or scr or path):
        return None

    coram = re.search(r"Coram\s*:\s*(.*?)</strong>", raw, re.S)
    judges_html = coram.group(1) if coram else ""
    author = ""
    judges: list[str] = []
    for part in re.split(r",(?![^<]*>)", judges_html):
        is_author = "Author" in part
        name = _text(re.sub(r"<sup.*?</sup>", "", part, flags=re.S)).strip(" *")
        if name:
            judges.append(name)
            if is_author:
                author = name
    if not judges and row.get("judge"):
        judges = [str(row["judge"]).strip()]
    author = author or (row.get("author_judge") or "")

    hn = re.search(r"HEADNOTES(.*?)(?:<strong class='caseDetailsTD'|Decision Date\s*:)", raw, re.S)
    headnote = _text(hn.group(1)) if hn else ""

    details = re.search(r"Case No\s*:.*?<font[^>]*>(.*?)</font>", raw, re.S)
    case_text = _text(details.group(1)) if details else ""
    keys = case_number_keys(case_text)
    case_numbers = [d for _, d in keys]
    bench = re.search(r"Bench\s*:.*?<font[^>]*>\s*(\d+)\s*Judge", raw, re.S)

    try:
        date_iso = datetime.strptime(str(row.get("decision_date") or ""), "%d-%m-%Y").date().isoformat()
    except ValueError:
        date_iso = ""
    year = int(row.get("year") or (date_iso[:4] if date_iso else 0) or 0)
    langs = [s.strip().upper() for s in str(row.get("available_languages") or "ENG").split(",") if s.strip()]

    return {
        "neutral": f"{m.group(1)} INSC {int(m.group(2))}" if m else "",
        "neutral_key": nkey,
        "scr": scr[1] if scr else (row.get("citation") or ""),
        "scr_key": scr[0] if scr else "",
        "cnr": (row.get("cnr") or "").strip().upper(),
        "title": _text(row.get("title") or ""),
        "petitioner": _text(row.get("petitioner") or ""),
        "respondent": _text(row.get("respondent") or ""),
        "judges": judges,
        "author": author,
        "decision_date": date_iso,
        "year": year,
        "case_numbers": sorted(set(case_numbers)) if case_numbers else ([case_text] if case_text else []),
        "case_keys": [k for k, _ in keys],
        "disposal": _text(row.get("disposal_nature") or ""),
        "bench": int(bench.group(1)) if bench else 0,
        "languages": langs,
        "path": path,
        "headnote": headnote[:1500],
        "source": "aws-open-data",
    }


def point_id(rec: dict) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "sc-catalogue:" + (rec["neutral_key"] or rec["scr_key"] or rec["path"])))


def search_text(rec: dict) -> str:
    return " · ".join(x for x in [rec["title"], "; ".join(rec["case_numbers"]), rec["headnote"][:900]] if x)


def ensure_collection(client, recreate: bool) -> None:  # noqa: ANN001
    from qdrant_client import models

    exists = any(c.name == COLLECTION for c in client.get_collections().collections)
    if exists and recreate:
        client.delete_collection(COLLECTION)
        exists = False
    if not exists:
        client.create_collection(
            COLLECTION,
            vectors_config={"dense": models.VectorParams(size=384, distance=models.Distance.COSINE, on_disk=True)},
            sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
            on_disk_payload=True,
        )
    for field, schema in [
        ("neutral_key", models.PayloadSchemaType.KEYWORD),
        ("scr_key", models.PayloadSchemaType.KEYWORD),
        ("cnr", models.PayloadSchemaType.KEYWORD),
        ("case_keys", models.PayloadSchemaType.KEYWORD),
        ("year", models.PayloadSchemaType.INTEGER),
    ]:
        client.create_payload_index(COLLECTION, field, field_schema=schema)
    client.create_payload_index(
        COLLECTION,
        "title",
        field_schema=models.TextIndexParams(
            type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.WORD, min_token_len=2, lowercase=True
        ),
    )
    client.create_payload_index(
        COLLECTION,
        "judges",
        field_schema=models.TextIndexParams(
            type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.WORD, min_token_len=2, lowercase=True
        ),
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--years", default="1950-2026", help="range, e.g. 1950-2026 or 2023")
    ap.add_argument("--cache-dir", default=str(ROOT / ".cache" / "sc-metadata"))
    ap.add_argument("--dry-run", action="store_true", help="parse and report; no embeddings, no upload")
    ap.add_argument("--recreate", action="store_true", help="drop and rebuild the collection")
    ap.add_argument("--batch", type=int, default=128)
    args = ap.parse_args()

    import pyarrow.parquet as pq

    a, _, b = args.years.partition("-")
    years = range(int(a), int(b or a) + 1)
    cache = Path(args.cache_dir)
    cache.mkdir(parents=True, exist_ok=True)

    records: dict[str, dict] = {}
    for y in years:
        p = fetch_year(y, cache)
        if not p:
            continue
        rows = pq.read_table(p).to_pylist()
        kept = 0
        for row in rows:
            rec = parse_row(row)
            if rec:
                records[point_id(rec)] = rec
                kept += 1
        print(f"  {y}: {len(rows)} rows, {kept} kept")

    recs = list(records.values())
    with_case_no = sum(1 for r in recs if r["case_keys"])
    with_headnote = sum(1 for r in recs if r["headnote"])
    print(f"judgments: {len(recs)} · with case number key: {with_case_no} · with headnote: {with_headnote}")
    (cache / "catalogue-sample.json").write_text(json.dumps(recs[:5], ensure_ascii=False, indent=1), encoding="utf-8")
    if args.dry_run:
        return 0

    from fastembed import SparseTextEmbedding, TextEmbedding
    from qdrant_client import models

    from app.core.config import settings
    from app.services.search.case_index_service import _client

    dense = TextEmbedding(model_name="BAAI/bge-small-en-v1.5", cache_dir=settings.fastembed_cache_dir)
    sparse = SparseTextEmbedding(model_name="Qdrant/bm25", cache_dir=settings.fastembed_cache_dir)
    client = _client()
    ensure_collection(client, args.recreate)

    t0 = time.time()
    for i in range(0, len(recs), args.batch):
        chunk = recs[i : i + args.batch]
        texts = [search_text(r) for r in chunk]
        dvecs = list(dense.embed(texts, batch_size=32))
        svecs = list(sparse.embed(texts))
        points = [
            models.PointStruct(
                id=point_id(r),
                vector={
                    "dense": list(map(float, d)),
                    "bm25": models.SparseVector(indices=list(map(int, s.indices)), values=list(map(float, s.values))),
                },
                payload=r,
            )
            for r, d, s in zip(chunk, dvecs, svecs, strict=True)
        ]
        for attempt in range(4):
            try:
                client.upsert(COLLECTION, points=points, wait=True)
                break
            except Exception as exc:  # noqa: BLE001
                if attempt == 3:
                    raise
                print(f"  upsert retry {attempt + 1}: {str(exc)[:120]}")
                time.sleep(3 * (attempt + 1))
        done = min(i + args.batch, len(recs))
        if done % (args.batch * 20) == 0 or done == len(recs):
            print(f"  uploaded {done}/{len(recs)} ({time.time() - t0:.0f}s)")
    info = client.get_collection(COLLECTION)
    print(f"done: {COLLECTION} points={info.points_count} status={info.status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
