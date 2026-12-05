"""
India Code — the Government of India's official repository of Central Acts (indiacode.gov.in; it moved there
from www.indiacode.nic.in in 2026, and the old links no longer resolve).

India Code has no public API, so VerdictIQ ships an index of every Central Act (title, year, status, section count
and its official India Code page), built by backend/scripts/build_india_code_index.py. Lawyers can find any Act
and open its official text in one click.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parents[2] / "data" / "sources" / "india_code_central_acts.json"
INDIA_CODE_HOME = "https://indiacode.gov.in/"

# Codes VerdictIQ holds in full, by its statute act ids → the official page (India Code, or the Legislative
# Department for the Constitution). India Code no longer lists the repealed IPC, CrPC and Evidence Act, so
# those fall back to India Code's home page.
CORE_ACTS: dict[str, dict[str, str]] = {
    "constitution": {"title": "The Constitution of India", "url": "https://legislative.gov.in/constitution-of-india/"},
    "ipc": {"title": "The Indian Penal Code, 1860", "match": "The Indian Penal Code"},
    "bns": {"title": "The Bharatiya Nyaya Sanhita, 2023", "match": "The Bharatiya Nyaya Sanhita, 2023"},
    "crpc": {"title": "The Code of Criminal Procedure, 1973", "url": INDIA_CODE_HOME},
    "bnss": {"title": "The Bharatiya Nagarik Suraksha Sanhita, 2023", "match": "The Bharatiya Nagarik Suraksha Sanhita, 2023"},
    "iea": {"title": "The Indian Evidence Act, 1872", "match": "The Indian Evidence Act, 1872"},
    "bsa": {"title": "The Bharatiya Sakshya Adhiniyam, 2023", "match": "The Bharatiya Sakshya Adhiniyam, 2023"},
    "cpc": {"title": "The Code of Civil Procedure, 1908", "match": "The Code of Civil Procedure, 1908"},
    "ni_act": {"title": "The Negotiable Instruments Act, 1881", "match": "The Negotiable Instruments Act, 1881"},
}


@lru_cache(maxsize=1)
def _acts() -> list[dict[str, Any]]:
    try:
        return list(json.loads(DATA.read_text(encoding="utf-8")).get("acts", []))
    except (OSError, ValueError):
        return []


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def search_acts(q: str, limit: int = 20) -> list[dict[str, Any]]:
    """Central Acts whose title contains every word of `q` (in-force first, then closest title)."""
    words = [w for w in _words(q) if w not in {"the", "of", "act"}]
    if not words:
        return []
    hits = []
    for a in _acts():
        title_words = set(_words(a["title"]))
        if all(any(tw.startswith(w) for tw in title_words) for w in words):
            hits.append(a)
    hits.sort(key=lambda a: (a.get("status") != "in_force", len(a["title"]), a["title"]))
    return hits[:limit]


def official_link(act_id: str) -> dict[str, str] | None:
    """Official page for one of VerdictIQ's core statutes (by statute act id)."""
    meta = CORE_ACTS.get((act_id or "").lower())
    if not meta:
        return None
    if meta.get("url"):
        return {"title": meta["title"], "url": meta["url"], "source": "India Code" if "indiacode" in meta["url"] else "Legislative Department"}
    match = meta.get("match", "")
    act = next((a for a in _acts() if a["title"].lower() == match.lower()), None)
    url = (act or {}).get("url") or INDIA_CODE_HOME
    return {"title": meta["title"], "url": url, "source": "India Code"}


def stats() -> dict[str, int]:
    acts = _acts()
    return {"totalActs": len(acts), "inForce": sum(1 for a in acts if a.get("status") == "in_force")}
