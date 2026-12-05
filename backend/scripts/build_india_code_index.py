"""
Build backend/app/data/sources/india_code_central_acts.json — every Central Act with its official India Code page.

Two sources:
  * The Act list (title, year, status: in force / repealed / spent, section count) comes from Open India Law's
    `in_central_legislation.parquet` (structured from India Code, CC BY 4.0; download from
    https://oss-data-in.vaquill.ai/v2026.08.1/in_central_legislation.parquet).
  * The links come live from India Code itself. In 2026 India Code moved from www.indiacode.nic.in to
    indiacode.gov.in (DSpace 9) and every Act got a new identifier, so the old `handle/123456789/<n>` links all
    fail. This script asks India Code's public REST API for every Central Act and links each one to the page
    India Code's own site uses for it: https://indiacode.gov.in/act/<uuid>.

An Act India Code does not list (most repealed Acts) gets no link rather than a link that fails. Central Acts that
India Code lists but the Act list lacks (for example Acts passed after the snapshot) are added as in force.

Usage (dev only):
  python scripts/build_india_code_index.py                       # refresh the links in the existing file
  python scripts/build_india_code_index.py <in_central_legislation.parquet>   # rebuild the Act list too (needs pyarrow)
  add --dry-run to print the match report without writing
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import httpx

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "sources" / "india_code_central_acts.json"

INDIA_CODE = "https://indiacode.gov.in"
SEARCH_API = f"{INDIA_CODE}/server/api/discover/search/objects"
CENTRAL_ACTS_QUERY = "dc.identifier.collection:ACT AND dc.identifier.state_name:CENTRAL"
PAGE_SIZE = 100
FUZZY_MIN_RATIO = 0.83
FUZZY_LOG: list[str] = []
HEADERS = {"Accept": "application/json", "User-Agent": "Mozilla/5.0 (compatible; VerdictIQ-index-builder/1.0)"}


def act_url(uuid: str) -> str:
    return f"{INDIA_CODE}/act/{uuid}"


def clean_title(t: str) -> str:
    t = re.sub(r"\s*\((?:Rep|Repealed)\.?[^)]*\)\s*$", "", html.unescape(t or "")).strip()
    t = re.sub(r",\s*\d+\s+of\s+\d{4}\s*$", "", t)  # "The Indian Penal Code, 45 of 1860" → keep the name
    return re.sub(r"\s+", " ", t).strip(" ,")


def title_key(t: str) -> str:
    """Comparable form of an Act title: lower case, words only, no leading 'The', no trailing year."""
    t = html.unescape(t or "").lower().replace("'", "").replace("’", "")
    t = re.sub(r"\([^)]*\d{4}[^)]*\)", " ", t)  # "(3 of 1968)"
    words = re.findall(r"[a-z0-9]+", t)
    if words and words[0] == "the":
        words = words[1:]
    if words and re.fullmatch(r"1[6-9]\d\d|20\d\d", words[-1]):
        words = words[:-1]
    return " ".join(words)


def years_agree(a: str, b: str) -> bool:
    """False only when both titles name a year and the years differ."""
    ya = set(re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", a or ""))
    yb = set(re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", b or ""))
    return not (ya and yb and ya != yb)


# ── India Code (live) ──────────────────────────────────────────────────────────────────────────── #

def _first(md: dict[str, Any], field: str) -> str:
    values = md.get(field) or []
    return str(values[0].get("value", "")).strip() if values else ""


def fetch_india_code_acts() -> list[dict[str, Any]]:
    """Every Central Act India Code lists: uuid, title, year, section count."""
    acts: list[dict[str, Any]] = []
    with httpx.Client(timeout=90, headers=HEADERS, follow_redirects=True) as client:
        page, total_pages = 0, 1
        while page < total_pages:
            for attempt in range(4):
                try:
                    r = client.get(SEARCH_API, params={"query": CENTRAL_ACTS_QUERY, "dsoType": "ITEM", "size": PAGE_SIZE, "page": page})
                    r.raise_for_status()
                    break
                except httpx.HTTPError:
                    if attempt == 3:
                        raise
                    time.sleep(3 * (attempt + 1))
            result = r.json()["_embedded"]["searchResult"]
            total_pages = result["page"]["totalPages"]
            for obj in result.get("_embedded", {}).get("objects", []):
                item = obj["_embedded"]["indexableObject"]
                md = item.get("metadata", {})
                year = _first(md, "dc.date.act_year")
                sections = _first(md, "dc.identifier.no_of_section")
                acts.append({
                    "uuid": item["uuid"],
                    "title": clean_title(_first(md, "dc.title") or item.get("name", "")),
                    "year": int(year) if year.isdigit() else None,
                    "sections": int(sections) if sections.isdigit() else 0,
                })
            print(f"  India Code page {page + 1}/{total_pages}: {len(acts)} acts", file=sys.stderr)
            page += 1
    return acts


# ── Act list ───────────────────────────────────────────────────────────────────────────────────── #

def acts_from_parquet(src: Path) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq

    rows = pq.read_table(src, columns=["act_id", "title", "year", "section_number", "act_status"]).to_pylist()
    acts: dict[str, dict] = {}
    sections: dict[str, set] = defaultdict(set)
    for r in rows:
        aid = r["act_id"]
        if not aid:
            continue
        sections[aid].add(r["section_number"])
        if aid not in acts:
            acts[aid] = {
                "id": aid,
                "title": clean_title(r["title"] or ""),
                "year": int(r["year"]) if r["year"] else None,
                "status": r["act_status"] or "",
            }
    out = []
    for aid, a in acts.items():
        a["sections"] = len([s for s in sections[aid] if s])
        if a["title"]:
            out.append(a)
    return out


def acts_from_existing() -> list[dict[str, Any]]:
    return list(json.loads(OUT.read_text(encoding="utf-8")).get("acts", []))


# ── Merge ──────────────────────────────────────────────────────────────────────────────────────── #

def link_acts(acts: list[dict[str, Any]], live: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    by_title_year: dict[tuple[str, int | None], list[dict]] = defaultdict(list)
    by_title: dict[str, list[dict]] = defaultdict(list)
    for la in live:
        by_title_year[(title_key(la["title"]), la["year"])].append(la)
        by_title[title_key(la["title"])].append(la)

    used: set[str] = set()
    counts = {"linked": 0, "linked_in_force": 0, "unlinked_in_force": 0, "unlinked_other": 0, "added": 0}
    # In-force Acts claim their India Code page first, so a repealed namesake cannot take it.
    acts.sort(key=lambda a: a.get("status") != "in_force")
    for a in acts:
        key = title_key(a["title"])
        candidates = [c for c in by_title_year.get((key, a.get("year")), []) if c["uuid"] not in used]
        if not candidates:
            # Same title, unambiguous on both sides. India Code's act_year is sometimes wrong, so trust the year
            # written in the titles instead: "Official Trustees Act 1864" is never the 1913 Act.
            same = [c for c in by_title.get(key, []) if c["uuid"] not in used and years_agree(a["title"], c["title"])]
            if same and sum(1 for b in acts if title_key(b["title"]) == key) == 1:
                # India Code sometimes lists one Act twice under different act_years: take the nearer year.
                candidates = sorted(same, key=lambda c: abs((c["year"] or 0) - (a.get("year") or 0)))
        if candidates:
            used.add(candidates[0]["uuid"])
            a["url"] = act_url(candidates[0]["uuid"])
            counts["linked"] += 1
            counts["linked_in_force"] += a.get("status") == "in_force"
        else:
            a["url"] = ""

    # Second pass for spelling differences ("Employmnet", "Trusteers"): same year, near-identical title.
    for a in acts:
        if a["url"] or a.get("year") is None:
            continue
        key = title_key(a["title"])
        best, best_ratio = None, 0.0
        for la in live:
            if la["uuid"] in used or la["year"] != a["year"] or not years_agree(a["title"], la["title"]):
                continue  # "… Act, 2017" is never "… Act, 2019", however alike the words
            ratio = SequenceMatcher(None, key, title_key(la["title"])).ratio()
            if ratio > best_ratio:
                best, best_ratio = la, ratio
        if best is not None and best_ratio >= FUZZY_MIN_RATIO:
            used.add(best["uuid"])
            a["url"] = act_url(best["uuid"])
            counts["linked"] += 1
            counts["linked_in_force"] += a.get("status") == "in_force"
            counts["fuzzy"] = counts.get("fuzzy", 0) + 1
            FUZZY_LOG.append(f"{a['title']}  ~  {best['title']}  ({best_ratio:.2f})")

    for a in acts:
        if not a["url"]:
            counts["unlinked_in_force" if a.get("status") == "in_force" else "unlinked_other"] += 1

    # India Code also files amendment Acts, Finance Acts and notifications as ACT items, often under the parent
    # Act's year. Add an unmatched item only when it is plainly a principal Act the list lacks (a new Act):
    # its title ends in its own year, it is not an amendment or notification, and no Act has that title yet.
    known_ids = {a["id"] for a in acts}
    known_titles = {title_key(a["title"]) for a in acts}
    for la in live:
        if la["uuid"] in used or not la["title"]:
            continue
        title_year = re.search(r"(\d{4})\s*\.?\s*$", la["title"])
        if (
            not title_year
            or int(title_year.group(1)) != la["year"]
            or re.search(r"amendment|notification|finance", la["title"], re.IGNORECASE)
            or title_key(la["title"]) in known_titles
        ):
            continue
        known_titles.add(title_key(la["title"]))
        aid = f"IND_gov_{la['uuid']}"
        if aid in known_ids:
            continue
        acts.append({"id": aid, "title": la["title"], "year": la["year"], "status": "in_force",
                     "sections": la["sections"], "url": act_url(la["uuid"])})
        counts["added"] += 1
    return acts, counts


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Act titles are not all cp1252 (Windows consoles)
    dry_run = "--dry-run" in argv
    paths = [a for a in argv if not a.startswith("--")]
    acts = acts_from_parquet(Path(paths[0])) if paths else acts_from_existing()
    for a in acts:
        a.pop("url", None)
        a["title"] = clean_title(a["title"])

    live = fetch_india_code_acts()
    acts, counts = link_acts(acts, live)
    acts.sort(key=lambda a: (a["title"].lower(), a.get("year") or 0))
    print(f"India Code lists {len(live)} Central Acts. {json.dumps(counts)}")

    for line in FUZZY_LOG:
        print(f"  fuzzy match: {line}")
    unlinked = [a for a in acts if a.get("status") == "in_force" and not a["url"]]
    for a in unlinked:
        print(f"  no India Code page found (in force): {a['title']} ({a.get('year')})")
    if dry_run:
        for a in [a for a in acts if a["id"].startswith("IND_gov_")][:40]:
            print(f"  added from India Code: {a['title']} ({a.get('year')})")
        return 0

    payload = {"source": "Act list: Open India Law (CC BY 4.0). Links: India Code, indiacode.gov.in", "acts": acts}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(acts)} acts ({sum(1 for a in acts if a['url'])} with an India Code link) -> {OUT} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
