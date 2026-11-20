"""
Find cases — one search box for keywords, party names, judges, case numbers and citations.

Sources (each labelled in every result):
  • Supreme Court catalogue  every reported SC judgment since 1950 (AWS Open Data / eSCR metadata, Qdrant
                             `sc_catalogue_v1`): exact lookup by neutral citation, SCR citation, CNR or case
                             number; party/judge name matching; official PDF in English and regional languages.
  • VerdictIQ case index     SC passages (facts / ratio) for searches by meaning.
  • Indian Kanoon            full text across the Supreme Court, High Courts and tribunals; `cite:` for SCC/AIR.
Keyword results are re-ordered with Cloudflare Workers AI's bge-reranker-base when it is available.
Nothing is invented: an unavailable source is reported in `sources`, never filled with placeholders.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote_plus

from app.core.config import settings
from app.core.logging import get_logger
from app.services.ai import cloudflare_worker
from app.services.search.citations import CaseRef, kanoon_cite_value, looks_like_party_names, parse_query
from app.services.search.kanoon_service import COURT_DOCTYPES, IndianKanoonService, KanoonDocument, KanoonSearchResult

logger = get_logger(__name__)

AWS_BUCKET = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
SCR_PORTAL = "https://scr.sci.gov.in/scrsearch/"
LANGUAGES = {
    "ENG": "English", "HIN": "Hindi", "PUN": "Punjabi", "TAM": "Tamil", "TEL": "Telugu", "KAN": "Kannada",
    "MAL": "Malayalam", "MAR": "Marathi", "GUJ": "Gujarati", "BEN": "Bengali", "ORI": "Odia", "ODI": "Odia",
    "ASS": "Assamese", "URD": "Urdu", "NEP": "Nepali", "KHA": "Khasi", "GAR": "Garo", "KON": "Konkani",
    "MNI": "Manipuri", "SAN": "Sanskrit", "SAT": "Santali", "DOG": "Dogri", "BOD": "Bodo", "MAI": "Maithili",
}
_TITLE_STOP = {"the", "of", "and", "state", "union", "india", "ors", "anr", "others", "another", "versus", "vs", "v",
               "through", "thr", "its", "secretary", "govt", "government", "nct", "delhi", "respondent", "appellant", "m/s"}


# ── Result model ─────────────────────────────────────────────────────────────── #
@dataclass
class CaseResult:
    id: str
    source: str  # "sc_catalogue" | "kanoon" | "case_index"
    title: str
    court: str = ""
    decision_date: str = ""
    year: int = 0
    neutral: str = ""
    scr: str = ""
    other_citations: str = ""
    case_numbers: list[str] = field(default_factory=list)
    judges: list[str] = field(default_factory=list)
    author: str = ""
    bench: int = 0
    disposal: str = ""
    snippet: str = ""
    matched_on: str = "keywords"  # citation | case_number | cnr | party | keywords
    languages: list[str] = field(default_factory=list)
    num_cited_by: int = 0
    kanoon_id: str = ""
    catalogue_key: str = ""
    score: float = 0.0
    links: dict[str, Any] = field(default_factory=dict)
    also_in: list[str] = field(default_factory=list)

    def to_api(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "title": self.title,
            "court": self.court,
            "decisionDate": self.decision_date,
            "year": self.year,
            "neutralCitation": self.neutral,
            "scrCitation": self.scr,
            "otherCitations": self.other_citations,
            "caseNumbers": self.case_numbers,
            "judges": self.judges,
            "author": self.author,
            "bench": self.bench,
            "disposal": self.disposal,
            "snippet": self.snippet,
            "matchedOn": self.matched_on,
            "languages": [{"code": c, "label": LANGUAGES.get(c, c)} for c in self.languages],
            "numCitedBy": self.num_cited_by,
            "kanoonId": self.kanoon_id,
            "catalogueKey": self.catalogue_key,
            "score": round(self.score, 4),
            "links": self.links,
            "alsoIn": self.also_in,
        }


# ── Helpers ──────────────────────────────────────────────────────────────────── #
def official_links(payload: dict[str, Any]) -> dict[str, Any]:
    """Official copies for a catalogue record: eSCR PDF on AWS Open Data (+ translations), SCR portal, Kanoon search."""
    year, path = payload.get("year"), payload.get("path")
    links: dict[str, Any] = {"scrPortal": SCR_PORTAL}
    if year and path:
        links["officialPdf"] = f"{AWS_BUCKET}/data/pdf/year={year}/english/{path}_EN.pdf"
        links["translations"] = [
            {"code": c, "label": LANGUAGES.get(c, c), "url": f"{AWS_BUCKET}/data/pdf/year={year}/regional/{path}_{c}.pdf"}
            for c in payload.get("languages") or []
            if c != "ENG"
        ]
    title = payload.get("title") or ""
    if title:
        links["kanoonSearch"] = "https://indiankanoon.org/search/?formInput=" + quote_plus(f'"{_party_phrase(title)}"')
    return links


def _party_phrase(title: str) -> str:
    t = re.sub(r"\s+(versus|vs\.?|v\.)\s+", " vs ", title, flags=re.IGNORECASE)
    return re.sub(r"\s+on\s+\d{1,2}\s+\w+,?\s+\d{4}\s*$", "", t).strip()


def _norm_title(title: str) -> str:
    t = _party_phrase(title).lower()
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    words = [w for w in t.split() if w not in _TITLE_STOP and len(w) > 1]
    return " ".join(words[:6])


def _strip_kanoon_date(title: str) -> str:
    return re.sub(r"\s+on\s+\d{1,2}\s+\w+,?\s+\d{4}\s*$", "", title or "").strip()


def _from_catalogue(payload: dict[str, Any], matched_on: str, score: float = 0.0) -> CaseResult:
    key = payload.get("neutral_key") or payload.get("scr_key") or payload.get("path") or ""
    return CaseResult(
        id=f"sc:{key}",
        source="sc_catalogue",
        title=payload.get("title") or "",
        court="Supreme Court of India",
        decision_date=payload.get("decision_date") or "",
        year=int(payload.get("year") or 0),
        neutral=payload.get("neutral") or "",
        scr=payload.get("scr") or "",
        case_numbers=list(payload.get("case_numbers") or []),
        judges=list(payload.get("judges") or []),
        author=payload.get("author") or "",
        bench=int(payload.get("bench") or 0),
        disposal=payload.get("disposal") or "",
        snippet=(payload.get("headnote") or "")[:420],
        matched_on=matched_on,
        languages=list(payload.get("languages") or []),
        catalogue_key=key,
        score=score,
        links=official_links(payload),
    )


def _from_kanoon(r: KanoonSearchResult, matched_on: str = "keywords") -> CaseResult:
    return CaseResult(
        id=f"ik:{r.kanoon_id}",
        source="kanoon",
        title=_strip_kanoon_date(r.title),
        court=r.court,
        decision_date=r.decision_date,
        year=int(r.decision_date[:4]) if r.decision_date[:4].isdigit() else 0,
        other_citations=r.citation,
        judges=[r.author] if r.author else [],
        author=r.author,
        snippet=r.headline[:420],
        matched_on=matched_on,
        num_cited_by=r.num_cited_by,
        kanoon_id=r.kanoon_id,
        links={"kanoon": r.doc_url},
    )


# ── Catalogue (Qdrant) ─────────────────────────────────────────────────────── #
def _qdrant() -> Any:
    from app.services.search.case_index_service import _client

    return _client()


def _catalogue_configured() -> bool:
    return bool(settings.qdrant_url and settings.qdrant_api_key and settings.case_catalogue_collection)


def _year_conditions(year_from: int | None, year_to: int | None) -> list[Any]:
    from qdrant_client import models

    if not (year_from or year_to):
        return []
    return [models.FieldCondition(key="year", range=models.Range(gte=year_from or None, lte=year_to or None))]


def catalogue_by_refs(refs: list[CaseRef], limit: int = 20) -> list[CaseResult]:
    from qdrant_client import models

    field_for = {"neutral": "neutral_key", "scr": "scr_key", "cnr": "cnr", "case_number": "case_keys"}
    should = []
    for kind, fname in field_for.items():
        keys = [r.key for r in refs if r.kind == kind]
        if keys:
            should.append(models.FieldCondition(key=fname, match=models.MatchAny(any=keys)))
    if not should:
        return []
    points, _ = _qdrant().scroll(
        settings.case_catalogue_collection, scroll_filter=models.Filter(should=should), limit=limit, with_payload=True
    )
    out = []
    ref_keys = {r.key: r.kind for r in refs}
    for p in points:
        pl = p.payload or {}
        kind = next(
            (ref_keys[k] for k in [pl.get("neutral_key"), pl.get("scr_key"), pl.get("cnr"), *(pl.get("case_keys") or [])] if k in ref_keys),
            "citation",
        )
        out.append(_from_catalogue(pl, {"neutral": "citation", "scr": "citation"}.get(kind, kind), 1.0))
    out.sort(key=lambda r: r.decision_date, reverse=True)
    return out


def catalogue_by_title(text: str, year_from: int | None, year_to: int | None, limit: int = 12) -> list[CaseResult]:
    from qdrant_client import models

    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1 and w not in {"v", "vs", "versus"}]
    if not words:
        return []
    flt = models.Filter(
        must=[models.FieldCondition(key="title", match=models.MatchText(text=" ".join(words[:8]))), *_year_conditions(year_from, year_to)]
    )
    points, _ = _qdrant().scroll(settings.case_catalogue_collection, scroll_filter=flt, limit=limit, with_payload=True)
    res = [_from_catalogue(p.payload or {}, "party", 0.9) for p in points]
    res.sort(key=lambda r: r.decision_date, reverse=True)
    return res


def catalogue_by_judge(name: str, year_from: int | None, year_to: int | None, limit: int = 12) -> list[CaseResult]:
    from qdrant_client import models

    flt = models.Filter(
        must=[models.FieldCondition(key="judges", match=models.MatchText(text=name.lower())), *_year_conditions(year_from, year_to)]
    )
    points, _ = _qdrant().scroll(settings.case_catalogue_collection, scroll_filter=flt, limit=limit, with_payload=True)
    return [_from_catalogue(p.payload or {}, "judge", 0.8) for p in points]


def catalogue_hybrid(text: str, year_from: int | None, year_to: int | None, limit: int = 12) -> list[CaseResult]:
    """Words and meaning over title · case numbers · headnote (dense bge-small + BM25, fused by RRF)."""
    from qdrant_client import models

    from app.services.search.case_index_service import _sparse_model, case_index_service

    flt = models.Filter(must=_year_conditions(year_from, year_to)) if (year_from or year_to) else None
    sparse = next(iter(_sparse_model().query_embed(text)))
    prefetch = [
        models.Prefetch(
            query=models.SparseVector(indices=list(map(int, sparse.indices)), values=list(map(float, sparse.values))),
            using="bm25",
            limit=40,
            filter=flt,
        )
    ]
    dense = case_index_service.embed_dense([text])
    if dense:
        prefetch.append(models.Prefetch(query=dense[0], using="dense", limit=40, filter=flt))
    res = _qdrant().query_points(
        settings.case_catalogue_collection,
        prefetch=prefetch,
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
    )
    return [_from_catalogue(p.payload or {}, "keywords", float(p.score or 0.0)) for p in res.points]


def catalogue_get(key: str) -> dict[str, Any] | None:
    """A catalogue record by neutral key (2023INSC1047), SCR key (2023-15-808) or CNR."""
    from qdrant_client import models

    key = key.strip()
    flt = models.Filter(
        should=[
            models.FieldCondition(key="neutral_key", match=models.MatchValue(value=key.replace(" ", "").upper())),
            models.FieldCondition(key="scr_key", match=models.MatchValue(value=key)),
            models.FieldCondition(key="cnr", match=models.MatchValue(value=key.upper())),
        ]
    )
    points, _ = _qdrant().scroll(settings.case_catalogue_collection, scroll_filter=flt, limit=1, with_payload=True)
    return (points[0].payload or {}) if points else None


def catalogue_match(title: str, date: str) -> dict[str, Any] | None:
    """The catalogue record for a Supreme Court judgment known by title and date (e.g. from Indian Kanoon)."""
    from qdrant_client import models

    if not (title and date and date[:4].isdigit()):
        return None
    words = [w for w in _norm_title(title).split() if len(w) > 2][:4]
    if not words:
        return None
    flt = models.Filter(
        must=[
            models.FieldCondition(key="title", match=models.MatchText(text=" ".join(words))),
            models.FieldCondition(key="year", range=models.Range(gte=int(date[:4]) - 1, lte=int(date[:4]) + 1)),
        ]
    )
    points, _ = _qdrant().scroll(settings.case_catalogue_collection, scroll_filter=flt, limit=10, with_payload=True)
    for p in points:
        if (p.payload or {}).get("decision_date") == date[:10]:
            return p.payload or {}
    return None


def _index_key(case_id: str) -> str:
    """Case-index ids look like 2025_INSC_633 → catalogue neutral key 2025INSC633."""
    return re.sub(r"[^0-9A-Za-z]", "", case_id or "").upper()


# ── Search ──────────────────────────────────────────────────────────────────── #
class CaseSearchService:
    def __init__(self) -> None:
        self.kanoon = IndianKanoonService()

    async def search(
        self,
        q: str,
        court: str = "sc_hc",
        year_from: int | None = None,
        year_to: int | None = None,
        judge: str | None = None,
        page: int = 0,
        limit: int = 20,
    ) -> dict[str, Any]:
        parsed = parse_query(q)
        court = court if court in COURT_DOCTYPES else "sc_hc"
        include_sc = court in ("sc", "sc_hc", "all")
        sources: dict[str, str] = {}
        notes: list[str] = []
        results: list[CaseResult] = []

        async def guarded(name: str, coro: Any) -> list[CaseResult]:
            try:
                out = await coro
                sources.setdefault(name, "ok")
                return out
            except Exception as exc:  # noqa: BLE001 — a source being down must not sink the search
                msg = str(exc)
                sources[name] = "limit" if "allowance" in msg or "used up" in msg else "unavailable"
                logger.warning("Case search source failed", source=name, error=msg[:200])
                return []

        tasks: list[Any] = []
        catalogue_ok = _catalogue_configured() and include_sc

        # 1. Exact references (citations, case numbers, CNR) → the official catalogue
        if parsed.has_refs and catalogue_ok and any(r.kind in ("neutral", "scr", "cnr", "case_number") for r in parsed.refs):
            tasks.append(guarded("catalogue", asyncio.to_thread(catalogue_by_refs, parsed.refs)))
        # SCC / AIR citations live outside the SC catalogue → Indian Kanoon's cite: filter
        for ref in parsed.refs:
            if ref.kind in ("scc", "air"):
                cite = kanoon_cite_value(ref)
                if cite:
                    tasks.append(guarded("kanoon", self._kanoon(court, "", page, year_from, year_to, cite=cite, matched="citation")))

        text = parsed.text
        if judge and catalogue_ok:
            tasks.append(guarded("catalogue", asyncio.to_thread(catalogue_by_judge, judge, year_from, year_to)))
        if text and page == 0:
            if catalogue_ok and (looks_like_party_names(text) or len(text.split()) <= 5):
                tasks.append(guarded("catalogue", asyncio.to_thread(catalogue_by_title, text, year_from, year_to)))
            if catalogue_ok:
                tasks.append(guarded("catalogue", asyncio.to_thread(catalogue_hybrid, text, year_from, year_to)))
            if include_sc:
                tasks.append(guarded("index", self._index(text, year_from)))
        if text:
            title_hint = text if looks_like_party_names(text) else None
            tasks.append(
                guarded(
                    "kanoon",
                    self._kanoon(court, "" if title_hint else text, page, year_from, year_to, title=_party_phrase(title_hint) if title_hint else None, judge=judge),
                )
            )
        elif judge and not parsed.has_refs:
            tasks.append(guarded("kanoon", self._kanoon(court, "", page, year_from, year_to, judge=judge)))

        for batch in await asyncio.gather(*tasks):
            results.extend(batch)

        merged = self._merge(results)
        if text and len(merged) > 2:
            # Pinned on top: exact references, and cause titles found in the official SC catalogue.
            exact = [
                r for r in merged
                if r.matched_on in ("citation", "case_number", "cnr") or (r.matched_on == "party" and r.source == "sc_catalogue")
            ]
            rest = [r for r in merged if r not in exact]
            scores = await cloudflare_worker.rerank(text, [f"{r.title}. {r.snippet}" for r in rest[:40]])
            if scores:
                for r, s in zip(rest, scores, strict=False):
                    # Supreme Court law binds every court (Art. 141): a modest lift over equally relevant HC rulings.
                    r.score = s + (0.15 if "supreme court" in (r.court or "").lower() else 0.0)
                rest = sorted(rest[: len(scores)], key=lambda r: r.score, reverse=True) + rest[len(scores):]
                sources["reranker"] = "ok"
            merged = exact + rest
        if not merged and sources and all(v != "ok" for v in sources.values()):
            notes.append("The case-law sources could not be reached just now. Please try again in a moment.")
        if sources.get("kanoon") == "limit":
            notes.append("Today's Indian Kanoon allowance is used up — Supreme Court results come from the official catalogue only.")

        return {
            "query": q,
            "recognised": [{"kind": r.kind, "display": r.display} for r in parsed.refs],
            "keywords": text,
            "court": court,
            "results": [r.to_api() for r in merged[:limit]],
            "sources": sources,
            "notes": notes,
            "page": page,
        }

    async def _kanoon(
        self,
        court: str,
        text: str,
        page: int,
        year_from: int | None,
        year_to: int | None,
        *,
        cite: str | None = None,
        title: str | None = None,
        judge: str | None = None,
        matched: str = "keywords",
    ) -> list[CaseResult]:
        pg = await self.kanoon.search_page(
            text,
            pagenum=page,
            doctypes=COURT_DOCTYPES.get(court, "supremecourt,highcourts"),
            fromdate=str(year_from) if year_from else None,
            todate=str(year_to) if year_to else None,
            cite=cite,
            title=title,
            author=judge,
        )
        return [_from_kanoon(r, "party" if title else matched) for r in pg.results]

    async def _index(self, text: str, year_from: int | None) -> list[CaseResult]:
        from app.services.search.case_index_service import case_index_service

        if not case_index_service.is_configured():
            return []
        hits = await case_index_service.search(text, limit_cases=8, year_from=year_from)
        out = []
        for h in hits:
            ratio = h.passage("ratio") or h.passage("facts")
            out.append(
                CaseResult(
                    id=f"idx:{h.case_id}",
                    source="case_index",
                    title=h.title,
                    court=h.court or "Supreme Court of India",
                    decision_date=h.decision_date,
                    year=int(h.decision_date[:4]) if (h.decision_date or "")[:4].isdigit() else 0,
                    other_citations=h.citation,
                    judges=h.judges,
                    disposal=h.disposal,
                    snippet=(ratio.text if ratio else "")[:420],
                    matched_on="keywords",
                    catalogue_key=_index_key(h.case_id),
                    score=h.rrf_score,
                    links={"kanoonSearch": h.kanoon_search_url},
                )
            )
        return out

    def _merge(self, results: list[CaseResult]) -> list[CaseResult]:
        """One row per judgment. Catalogue rows win (official links); others add what they know."""
        order = {"sc_catalogue": 0, "case_index": 1, "kanoon": 2}
        rank_match = {"citation": 0, "case_number": 0, "cnr": 0, "party": 1, "judge": 2, "keywords": 3}
        results.sort(key=lambda r: (rank_match.get(r.matched_on, 3), order.get(r.source, 3)))
        merged: dict[str, CaseResult] = {}
        for r in results:
            keys = [k for k in (r.catalogue_key and f"key:{r.catalogue_key}", f"t:{_norm_title(r.title)}|{r.decision_date[:10]}") if k]
            hit = next((merged[k] for k in keys if k in merged), None)
            if hit is None:
                for k in keys:
                    merged[k] = r
                continue
            if r.source not in hit.also_in and r.source != hit.source:
                hit.also_in.append(r.source)
            hit.kanoon_id = hit.kanoon_id or r.kanoon_id
            hit.num_cited_by = hit.num_cited_by or r.num_cited_by
            hit.other_citations = hit.other_citations or r.other_citations
            if not hit.snippet:
                hit.snippet = r.snippet
            hit.links = {**r.links, **hit.links}
            for k in keys:
                merged.setdefault(k, hit)
        seen: set[int] = set()
        out = []
        for r in merged.values():
            if id(r) not in seen:
                seen.add(id(r))
                out.append(r)
        return out

    # ── Detail ─────────────────────────────────────────────────────────── #
    async def sc_detail(self, key: str) -> dict[str, Any] | None:
        payload = await asyncio.to_thread(catalogue_get, key)
        if not payload:
            return None
        return _from_catalogue(payload, "citation").to_api() | {"headnote": payload.get("headnote") or ""}

    async def sc_full_text(self, key: str) -> dict[str, Any]:
        """Full text for a catalogue judgment, located on Indian Kanoon by party names and exact date."""
        payload = await asyncio.to_thread(catalogue_get, key)
        if not payload:
            return {"found": False, "reason": "not_in_catalogue"}
        date = payload.get("decision_date") or ""
        terms = self._title_terms(payload)
        if not (terms and date):
            return {"found": False, "reason": "not_enough_detail"}
        pg = await self.kanoon.search_page("", title=terms, doctypes="supremecourt", fromdate=date, todate=date)
        cand = next((r for r in pg.results if (r.decision_date or "")[:10] == date), None)
        if cand is None:
            return {"found": False, "reason": "not_found_on_kanoon"}
        doc = await self.kanoon.fetch_document(cand.kanoon_id, maxcites=25, maxcitedby=25)
        return {"found": True, **self._doc_api(doc)}

    async def kanoon_detail(self, tid: str) -> dict[str, Any]:
        doc = await self.kanoon.fetch_document(tid, maxcites=25, maxcitedby=25)
        data = self._doc_api(doc)
        if "supreme court" in (doc.court or "").lower() and _catalogue_configured():
            try:
                payload = await asyncio.to_thread(catalogue_match, doc.title, doc.decision_date)
            except Exception:  # noqa: BLE001
                payload = None
            if payload:
                data["catalogue"] = _from_catalogue(payload, "citation").to_api() | {"headnote": payload.get("headnote") or ""}
        return data

    @staticmethod
    def _title_terms(payload: dict[str, Any]) -> str:
        def informative(s: str) -> list[str]:
            return [w for w in re.findall(r"[a-z]+", (s or "").lower()) if len(w) > 2 and w not in _TITLE_STOP]

        words = informative(payload.get("petitioner") or "")
        if len(words) < 2:
            words = words + informative(payload.get("respondent") or "")
        return " ".join(words[:3])

    @staticmethod
    def _doc_api(doc: KanoonDocument) -> dict[str, Any]:
        return {
            "kanoonId": doc.kanoon_id,
            "title": _strip_kanoon_date(doc.title),
            "court": doc.court,
            "decisionDate": doc.decision_date,
            "citation": doc.citation,
            "judges": doc.judges,
            "paragraphs": [{"n": p.paragraph_number, "text": p.text} for p in doc.paragraphs],
            "cites": [{"kanoonId": r.kanoon_id, "title": r.title, "kind": r.kind} for r in doc.cites],
            "citedBy": [{"kanoonId": r.kanoon_id, "title": r.title} for r in doc.cited_by],
            "numCites": doc.num_cites,
            "numCitedBy": doc.num_cited_by,
            "topics": doc.topics,
            "relatedSearches": doc.related_searches,
            "links": {"kanoon": doc.indian_kanoon_url},
        }

    async def fragments(self, tid: str, q: str) -> list[str]:
        return await self.kanoon.fetch_fragments(tid, q)


case_search_service = CaseSearchService()


def judgment_json_for(
    doc: KanoonDocument | None, payload: dict[str, Any] | None, facts: str
) -> dict[str, Any]:
    """Fields for a Judgment row added by the user from case search (text, citations, links)."""
    from app.services.scoring.similarity import tokenize

    paras: list[dict[str, Any]] = []
    if doc and doc.paragraphs:
        terms = set(tokenize(facts))
        all_p = [{"paragraph_number": p.paragraph_number, "text": p.text[:1500]} for p in doc.paragraphs]
        top = sorted(all_p, key=lambda pp: len(terms & set(tokenize(pp["text"]))), reverse=True)[:4]
        head = all_p[:2]
        paras = head + [pp for pp in top if pp not in head]
    elif payload and payload.get("headnote"):
        paras = [{"paragraph_number": 1, "text": payload["headnote"][:1500], "relevance_note": "Official headnote (SCR)"}]
    citation_bits = []
    if payload:
        citation_bits += [payload.get("neutral") or "", payload.get("scr") or ""]
    if doc and doc.citation:
        citation_bits.append(doc.citation)
    links = official_links(payload) if payload else {}
    return {
        "title": (payload.get("title") if payload else None) or (_strip_kanoon_date(doc.title) if doc else ""),
        "court": (doc.court if doc else "") or ("Supreme Court of India" if payload else "Court not stated"),
        "judges": (payload.get("judges") if payload else None) or (doc.judges if doc else []),
        "citation": "; ".join(dict.fromkeys(b for b in citation_bits if b))[:500],
        "date": (payload.get("decision_date") if payload else None) or (doc.decision_date if doc else ""),
        "url": (doc.indian_kanoon_url if doc else "") or links.get("officialPdf", ""),
        "paragraphs": json.dumps(paras),
    }
