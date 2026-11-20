"""
Build backend/app/data/sources/india_code_central_acts.json — every Central Act with its official India Code page.

Source: Open India Law's `in_central_legislation.parquet` (structured from India Code, CC BY 4.0; download from
https://oss-data-in.vaquill.ai/v2026.08.1/in_central_legislation.parquet). Each Act keeps its title, year, status
(in force / repealed / spent), section count and the India Code URL, so VerdictIQ can send a lawyer straight to the
official text of any Central Act.

Usage (dev only; needs pyarrow):  python scripts/build_india_code_index.py <path-to-in_central_legislation.parquet>
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "sources" / "india_code_central_acts.json"


def clean_title(t: str) -> str:
    t = re.sub(r"\s*\((?:Rep|Repealed)\.?[^)]*\)\s*$", "", t or "").strip()
    t = re.sub(r",\s*\d+\s+of\s+\d{4}\s*$", "", t)  # "The Indian Penal Code, 45 of 1860" → keep the name
    return re.sub(r"\s+", " ", t).strip(" ,")


def main() -> int:
    import pyarrow.parquet as pq

    src = Path(sys.argv[1])
    rows = pq.read_table(src, columns=["act_id", "title", "year", "section_number", "act_status", "source_url", "source_publisher"]).to_pylist()
    acts: dict[str, dict] = {}
    sections: dict[str, set] = defaultdict(set)
    for r in rows:
        aid = r["act_id"]
        if not aid:
            continue
        sections[aid].add(r["section_number"])
        if aid in acts:
            continue
        url = r["source_url"] or ""
        acts[aid] = {
            "id": aid,
            "title": clean_title(r["title"] or ""),
            "year": int(r["year"]) if r["year"] else None,
            "status": r["act_status"] or "",
            "url": url if "indiacode.nic.in" in url else "",
        }
    out = []
    for aid, a in acts.items():
        a["sections"] = len([s for s in sections[aid] if s])
        if a["title"]:
            out.append(a)
    out.sort(key=lambda a: (a["title"].lower(), a["year"] or 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": "India Code via Open India Law (CC BY 4.0)", "acts": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with_url = sum(1 for a in out if a["url"])
    print(f"{len(out)} acts ({with_url} with an India Code URL) -> {OUT} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
