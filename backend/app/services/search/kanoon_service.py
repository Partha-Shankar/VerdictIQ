"""
Indian Kanoon REST API Search & Document Retrieval Service.
Integrates with https://api.indiankanoon.org using httpx.AsyncClient.

Uses the API's own query language (documented at api.indiankanoon.org/documentation):
  • court filters      doctypes: supremecourt | highcourts | delhi,bombay,… | judgments (SC + HC + district)
  • exact references   cite: 2014 8 SCC 273 · title: arnesh kumar · author: <judge> · bench: <judge>
  • dates              fromdate / todate (DD-MM-YYYY)
  • citation graph     /doc/<id>/?maxcites=&maxcitedby= → citeList / citedbyList (up to 50 each)
  • matched passages   /docfragment/<id>/?formInput=<query>
Every response is cached in memory, and a daily ₹ budget (settings.indian_kanoon_daily_budget_inr) stops calls
honestly once reached, so a busy day can never run up the account.
"""

from __future__ import annotations

import re
import time
from datetime import UTC, date, datetime

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.logging import get_logger
from app.services.search.exceptions import (
    KanoonAPIError,
    KanoonNotFoundError,
    KanoonRateLimitError,
    KanoonTimeoutError,
)

logger = get_logger(__name__)

# Published per-request prices (₹), api.indiankanoon.org/pricing — used only for the spending guard.
PRICE_INR = {"search": 0.50, "doc": 0.20, "fragment": 0.05, "meta": 0.02}

# Court filters a lawyer can pick → Kanoon `doctypes` values.
COURT_DOCTYPES: dict[str, str] = {
    "sc": "supremecourt",
    "hc": "highcourts",
    "sc_hc": "supremecourt,highcourts",
    "all": "judgments",
    "delhi": "delhi",
    "bombay": "bombay",
    "kolkata": "kolkata",
    "chennai": "chennai",
    "allahabad": "allahabad",
    "andhra": "andhra",
    "telangana": "telangana",
    "chattisgarh": "chattisgarh",
    "gauhati": "gauhati",
    "jammu": "jammu",
    "srinagar": "srinagar",
    "kerala": "kerala",
    "lucknow": "lucknow",
    "orissa": "orissa",
    "uttaranchal": "uttaranchal",
    "gujarat": "gujarat",
    "himachal_pradesh": "himachal_pradesh",
    "jharkhand": "jharkhand",
    "karnataka": "karnataka",
    "madhyapradesh": "madhyapradesh",
    "patna": "patna",
    "punjab": "punjab",
    "rajasthan": "rajasthan",
    "sikkim": "sikkim",
    "meghalaya": "meghalaya",
    "manipur": "manipur",
    "tripura": "tripura",
}


def _to_int(value: object) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


# ── Spending guard (per process, per UTC day) ─────────────────────────────── #
_spend: dict[str, float | date] = {"day": date.min, "inr": 0.0}


def kanoon_spend_today() -> float:
    today = datetime.now(UTC).date()
    if _spend["day"] != today:
        _spend["day"], _spend["inr"] = today, 0.0
    return float(_spend["inr"])


def _charge(kind: str, units: int = 1) -> None:
    """Reserve the cost of a call, or refuse it when today's budget is used up."""
    cost = PRICE_INR[kind] * max(units, 1)
    if kanoon_spend_today() + cost > settings.indian_kanoon_daily_budget_inr:
        raise KanoonRateLimitError(
            "Today's Indian Kanoon allowance for this service is used up; it resets at midnight UTC.",
            status_code=429,
        )
    _spend["inr"] = float(_spend["inr"]) + cost


def _kanoon_date(value: str | date | None) -> str:
    """ISO date / year → Kanoon's DD-MM-YYYY."""
    if not value:
        return ""
    if isinstance(value, date):
        return f"{value.day}-{value.month}-{value.year}"
    v = str(value).strip()
    if re.fullmatch(r"\d{4}", v):
        return v  # caller decides 1-1-YYYY / 31-12-YYYY
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", v)
    return f"{int(m.group(3))}-{int(m.group(2))}-{m.group(1)}" if m else v


def build_form_input(
    query: str,
    *,
    doctypes: str | None = None,
    title: str | None = None,
    cite: str | None = None,
    author: str | None = None,
    bench: str | None = None,
) -> str:
    """Compose Kanoon's formInput: free text plus its inline filters."""
    parts = [query.strip()] if query and query.strip() else []
    if title:
        parts.append(f"title: {title.strip()}")
    if cite:
        parts.append(f"cite: {cite.strip()}")
    if author:
        parts.append(f"author: {author.strip()}")
    if bench:
        parts.append(f"bench: {bench.strip()}")
    if doctypes:
        parts.append(f"doctypes: {doctypes.strip()}")
    return " ".join(parts)


class KanoonSearchResult(BaseModel):
    """Candidate judgment search result summary item."""

    kanoon_id: str
    title: str
    headline: str = ""
    doc_url: str = ""
    score: float = 0.0
    court: str = ""          # Kanoon `docsource`, e.g. "Supreme Court of India"
    decision_date: str = ""  # Kanoon `publishdate` (YYYY-MM-DD)
    author: str = ""
    bench: str = ""
    num_cites: int = 0
    num_cited_by: int = 0
    citation: str = ""       # Kanoon `citation` when it lists one


class KanoonSearchPage(BaseModel):
    results: list[KanoonSearchResult] = Field(default_factory=list)
    found: int = 0           # total matches Kanoon reports for the query (approximate)
    form_input: str = ""


_STATUTE_TITLE = re.compile(
    r"^(Section|Article|Rule|Order|Schedule|Clause|Regulation)\s|^The Constitution|\bAct,?\s*\d{4}\s*$|\bCode,?\s*\d{4}\s*$|\bSanhita,?\s*\d{4}\s*$",
    re.IGNORECASE,
)


class KanoonRef(BaseModel):
    """A judgment (or statute provision) that a document cites, or a judgment that cites it."""

    kanoon_id: str
    title: str
    kind: str = "case"  # "case" | "statute"


class KanoonParagraph(BaseModel):
    """Individual paragraph inside a judgment document."""

    paragraph_number: int
    text: str


class KanoonDocument(BaseModel):
    """Full judgment document entity fetched from Indian Kanoon."""

    kanoon_id: str
    title: str
    court: str = ""
    num_cites: int = 0
    num_cited_by: int = 0
    judges: list[str] = Field(default_factory=list)
    citation: str = ""
    decision_date: str = ""
    indian_kanoon_url: str = ""
    raw_html: str = ""
    extracted_text: str = ""
    paragraphs: list[KanoonParagraph] = Field(default_factory=list)
    cites: list[KanoonRef] = Field(default_factory=list)
    cited_by: list[KanoonRef] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)            # Kanoon's subject tags (`cats`)
    related_searches: list[str] = Field(default_factory=list)  # Kanoon's `relatedqs`
    has_court_copy: bool = False


class IndianKanoonService:
    """Production client for Indian Kanoon REST API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.api_key = api_key or settings.indian_kanoon_api_key
        self.base_url = (base_url or settings.indian_kanoon_base_url).rstrip("/")
        self.timeout = timeout

        self._headers = {
            "Authorization": f"Token {self.api_key}",
            "Accept": "application/json",
        }

    # ── HTTP ─────────────────────────────────────────────────────────── #
    async def _post(self, path: str, *, kind: str, data: dict[str, str] | None = None, units: int = 1, label: str = "") -> dict:
        _charge(kind, units)
        url = f"{self.base_url}{path}"
        try:
            start_time = time.perf_counter()
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, data=data or {}, headers=self._headers)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        except httpx.TimeoutException as exc:
            msg = f"Indian Kanoon {kind} request timed out"
            raise KanoonTimeoutError(msg, raw_error=exc) from exc
        except Exception as exc:  # noqa: BLE001
            msg = f"Unexpected Indian Kanoon failure: {exc!s}"
            raise KanoonAPIError(msg, raw_error=exc) from exc

        from app.services.analytics.api_tracker import api_tracker

        api_tracker.record_kanoon_call(
            call_type={"search": "search", "doc": "document"}.get(kind, kind),
            query_or_doc_id=label,
            latency_ms=elapsed_ms,
            success=(response.status_code == 200),
        )
        if response.status_code == 404:
            raise KanoonNotFoundError(f"Indian Kanoon document not found ({label})", status_code=404)
        if response.status_code == 429:
            logger.warning("Indian Kanoon rate limit exceeded (429)", kind=kind)
            raise KanoonRateLimitError("Indian Kanoon API rate limit exceeded", status_code=429)
        if response.status_code != 200:
            logger.error("Indian Kanoon call failed", kind=kind, status=response.status_code)
            raise KanoonAPIError(f"Indian Kanoon API {kind} error ({response.status_code})", status_code=response.status_code)
        try:
            return response.json()
        except ValueError as exc:
            raise KanoonAPIError("Indian Kanoon returned a non-JSON response", raw_error=exc) from exc

    # ── Search ───────────────────────────────────────────────────────── #
    async def search(self, query: str, pagenum: int = 0, **filters: object) -> list[KanoonSearchResult]:
        """Search judgments. Accepts the same keyword filters as `search_page`; returns just the results."""
        page = await self.search_page(query, pagenum=pagenum, **filters)  # type: ignore[arg-type]
        return page.results

    async def search_page(
        self,
        query: str,
        pagenum: int = 0,
        *,
        doctypes: str | None = None,
        fromdate: str | date | None = None,
        todate: str | date | None = None,
        title: str | None = None,
        cite: str | None = None,
        author: str | None = None,
        bench: str | None = None,
    ) -> KanoonSearchPage:
        """
        POST /search/ with formInput (free text + inline filters), pagenum and optional fromdate/todate.
        """
        from app.core.server_cache import server_cache

        form_input = build_form_input(query, doctypes=doctypes, title=title, cite=cite, author=author, bench=bench)
        if not form_input:
            return KanoonSearchPage()
        fd, td = _kanoon_date(fromdate), _kanoon_date(todate)
        if re.fullmatch(r"\d{4}", fd):
            fd = f"1-1-{fd}"
        if re.fullmatch(r"\d{4}", td):
            td = f"31-12-{td}"
        # Date limits are part of Kanoon's query language (separate form fields are ignored by the API).
        if fd:
            form_input += f" fromdate: {fd}"
        if td:
            form_input += f" todate: {td}"
        payload = {"formInput": form_input, "pagenum": str(pagenum)}

        cache_key = "|".join(f"{k}={v}" for k, v in sorted(payload.items()))
        cached = await server_cache.get_async("kanoon:search2", cache_key)
        if cached:
            return KanoonSearchPage.model_validate(cached)

        data = await self._post("/search/", kind="search", data=payload, label=form_input)
        results: list[KanoonSearchResult] = []
        for doc in data.get("docs", []) or []:
            doc_id = str(doc.get("tid", ""))
            if not doc_id:
                continue
            results.append(
                KanoonSearchResult(
                    kanoon_id=doc_id,
                    title=self._clean_html_snippet(doc.get("title", "Untitled Judgment")),
                    headline=self._clean_html_snippet(doc.get("headline", "")),
                    doc_url=f"https://indiankanoon.org/doc/{doc_id}/",
                    court=str(doc.get("docsource") or ""),
                    decision_date=str(doc.get("publishdate") or ""),
                    author=str(doc.get("author") or ""),
                    bench=str(doc.get("bench") or ""),
                    num_cites=_to_int(doc.get("numcites")),
                    num_cited_by=_to_int(doc.get("numcitedby")),
                    citation=self._clean_html_snippet(str(doc.get("citation") or "")),
                )
            )
        found_raw = str(data.get("found") or "")
        m = re.search(r"of\s+([\d,]+)", found_raw) or re.search(r"([\d,]+)", found_raw)
        page = KanoonSearchPage(results=results, found=_to_int((m.group(1) if m else "0").replace(",", "")), form_input=form_input)
        logger.info("Indian Kanoon search complete", form_input=form_input[:160], results_count=len(results))
        await server_cache.set_async("kanoon:search2", cache_key, page.model_dump(), ttl_seconds=86400)
        return page

    # ── Documents ────────────────────────────────────────────────────── #
    async def fetch_document(self, doc_id: str, *, maxcites: int = 0, maxcitedby: int = 0) -> KanoonDocument:
        """
        Fetch a judgment's full text (and optionally the judgments it cites / that cite it).

        POST /doc/<doc_id>/?maxcites=&maxcitedby=
        """
        from app.core.server_cache import server_cache

        doc_id = str(doc_id).strip()
        cache_key = f"{doc_id}|{maxcites}|{maxcitedby}"
        cached = await server_cache.get_async("kanoon:doc", cache_key)
        if cached:
            return KanoonDocument.model_validate(cached)

        form: dict[str, str] = {}
        if maxcites:
            form["maxcites"] = str(min(int(maxcites), 50))
        if maxcitedby:
            form["maxcitedby"] = str(min(int(maxcitedby), 50))
        query = "&".join(f"{k}={v}" for k, v in form.items())
        path = f"/doc/{doc_id}/" + (f"?{query}" if query else "")
        logger.info("Fetching Indian Kanoon document", doc_id=doc_id)
        # Sent both in the URL (as documented) and in the form body (as the API reads other parameters).
        data = await self._post(path, kind="doc", data=form, label=doc_id)

        raw_html = data.get("doc", "")
        title = data.get("title") or f"Judgment ID {doc_id}"
        doc = self.parse_judgment_html(doc_id=doc_id, title=title, raw_html=raw_html)
        # Structured metadata from the API is authoritative over anything parsed from HTML.
        if data.get("docsource"):
            doc.court = str(data["docsource"])
        if data.get("publishdate"):
            doc.decision_date = str(data["publishdate"])
        doc.num_cites = _to_int(data.get("numcites"))
        doc.num_cited_by = _to_int(data.get("numcitedby"))
        # The API returns `cites` / `citedby` (its documentation calls them citeList / citedbyList).
        doc.cites = self._refs(data.get("cites") or data.get("citeList"))
        doc.cited_by = self._refs(data.get("citedby") or data.get("citedbyList"))
        doc.topics = [str(c.get("value")) for c in (data.get("cats") or []) if isinstance(c, dict) and c.get("value")][:12]
        doc.related_searches = [
            str(c.get("value")).strip('" ') for c in (data.get("relatedqs") or []) if isinstance(c, dict) and c.get("value")
        ][:8]
        doc.has_court_copy = bool(data.get("courtcopy"))
        # Cache a slim copy (no raw HTML / duplicate text): the paragraphs carry the judgment.
        slim = doc.model_copy(update={"raw_html": "", "extracted_text": ""})
        await server_cache.set_async("kanoon:doc", cache_key, slim.model_dump(), ttl_seconds=7 * 86400)
        return doc

    async def fetch_fragments(self, doc_id: str, query: str) -> list[str]:
        """Passages of a judgment that match `query` (POST /docfragment/<id>/?formInput=)."""
        from app.core.server_cache import server_cache

        doc_id, query = str(doc_id).strip(), (query or "").strip()
        if not query:
            return []
        cache_key = f"{doc_id}|{query}"
        cached = await server_cache.get_async("kanoon:frag", cache_key)
        if cached is not None:
            return list(cached)
        data = await self._post(f"/docfragment/{doc_id}/", kind="fragment", data={"formInput": query}, label=doc_id)
        raw = data.get("headline") or data.get("fragments") or []
        items = raw if isinstance(raw, list) else [raw]
        frags = [t for t in (self._clean_html_snippet(str(x)) for x in items) if len(t) > 20][:8]
        await server_cache.set_async("kanoon:frag", cache_key, frags, ttl_seconds=7 * 86400)
        return frags

    def _refs(self, raw: object) -> list[KanoonRef]:
        out: list[KanoonRef] = []
        for item in raw if isinstance(raw, list) else []:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("tid") or item.get("id") or "").strip()
            title = self._clean_html_snippet(str(item.get("title") or ""))
            if tid and title:
                out.append(KanoonRef(kanoon_id=tid, title=title, kind="statute" if _STATUTE_TITLE.search(title) else "case"))
        return out

    def parse_judgment_html(self, doc_id: str, title: str, raw_html: str) -> KanoonDocument:
        """Parse raw HTML DOM string into structured KanoonDocument."""
        soup = BeautifulSoup(raw_html, "html.parser")

        # Header blocks Kanoon renders above the judgment body
        def _block(cls: str) -> str:
            el = soup.find(class_=cls)
            return " ".join(el.get_text(" ", strip=True).split()) if el else ""

        bench_text = re.sub(r"^\s*Bench:\s*", "", _block("doc_bench"), flags=re.IGNORECASE)
        author_text = re.sub(r"^\s*Author:\s*", "", _block("doc_author"), flags=re.IGNORECASE)
        citations_text = re.sub(r"^\s*Equivalent citations:\s*", "", _block("doc_citations"), flags=re.IGNORECASE)
        for cls in ("doc_title", "doc_author", "doc_bench", "doc_citations", "docsource_main"):
            for el in soup.find_all(class_=cls):
                el.decompose()

        paragraphs: list[KanoonParagraph] = []
        p_elements = soup.find_all("p")

        para_num = 1
        text_blocks: list[str] = []

        for p in p_elements:
            p_text = p.get_text(strip=True)
            if not p_text or len(p_text) < 15:
                continue

            paragraphs.append(
                KanoonParagraph(
                    paragraph_number=para_num,
                    text=p_text,
                )
            )
            text_blocks.append(p_text)
            para_num += 1

        extracted_text = "\n\n".join(text_blocks)

        # Court comes from the API's `docsource` (set by fetch_document); never guessed from body text.
        court_name = ""
        judges = [j.strip() for j in re.split(r",|\band\b", bench_text or author_text) if len(j.strip()) > 3][:7]

        clean_title = self._clean_html_snippet(title)
        decision_date = ""
        date_match = re.search(
            r"\bon\s+(\d{1,2}\s+[A-Za-z]+\s*,\s*\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})\b",
            clean_title,
            re.IGNORECASE,
        )
        if date_match:
            decision_date = date_match.group(1).strip()

        kanoon_url = f"https://indiankanoon.org/doc/{doc_id}/"

        return KanoonDocument(
            kanoon_id=str(doc_id),
            title=clean_title,
            court=court_name,
            judges=judges,
            citation=citations_text[:480],  # reporter citations when Kanoon lists them; else empty
            decision_date=decision_date,
            indian_kanoon_url=kanoon_url,
            raw_html=raw_html,
            extracted_text=extracted_text,
            paragraphs=paragraphs,
        )

    def _clean_html_snippet(self, html_text: str) -> str:
        """Strip tags and normalize whitespace."""
        if not html_text:
            return ""
        soup = BeautifulSoup(html_text, "html.parser")
        return " ".join(soup.get_text().split())

    async def health_check(self) -> bool:
        """Perform Indian Kanoon API health check."""
        try:
            results = await self.search(query="Bail", pagenum=0)
            return len(results) >= 0
        except Exception as exc:
            logger.warning("Indian Kanoon health check failed", error=str(exc))
            return False
