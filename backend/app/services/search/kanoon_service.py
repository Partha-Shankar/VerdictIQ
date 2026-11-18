"""
Indian Kanoon REST API Search & Document Retrieval Service.
Integrates with https://api.indiankanoon.org using httpx.AsyncClient.
"""

from __future__ import annotations

import re
import time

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


def _to_int(value: object) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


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

    async def search(self, query: str, pagenum: int = 0) -> list[KanoonSearchResult]:
        """
        Execute search query against Indian Kanoon API.

        POST /search/ with formInput=<query>&pagenum=<pagenum>
        """
        from app.core.server_cache import server_cache

        cache_key = f"{query}:{pagenum}"
        cached_data = await server_cache.get_async("kanoon:search", cache_key)
        if cached_data:
            logger.info("Serving Indian Kanoon search from cache", query=query)
            return [KanoonSearchResult.model_validate(item) for item in cached_data]

        url = f"{self.base_url}/search/"
        payload = {
            "formInput": query,
            "pagenum": str(pagenum),
        }

        try:
            start_time = time.perf_counter()
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    data=payload,
                    headers=self._headers,
                )
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            from app.services.analytics.api_tracker import api_tracker

            api_tracker.record_kanoon_call(
                call_type="search",
                query_or_doc_id=query,
                latency_ms=elapsed_ms,
                success=(response.status_code == 200),
            )

            if response.status_code == 429:
                logger.warning("Indian Kanoon rate limit exceeded (429)", query=query)
                msg = "Indian Kanoon API rate limit exceeded (30 req/min)"
                raise KanoonRateLimitError(msg, status_code=429)

            if response.status_code != 200:
                logger.error("Indian Kanoon search failed", status=response.status_code)
                msg = f"Indian Kanoon API search error ({response.status_code})"
                raise KanoonAPIError(msg, status_code=response.status_code)

            data = response.json()
            docs = data.get("docs", [])

            results: list[KanoonSearchResult] = []
            for doc in docs:
                doc_id = str(doc.get("tid", ""))
                title_clean = self._clean_html_snippet(doc.get("title", "Untitled Judgment"))
                headline_clean = self._clean_html_snippet(doc.get("headline", ""))
                kanoon_url = f"https://indiankanoon.org/doc/{doc_id}/"

                results.append(
                    KanoonSearchResult(
                        kanoon_id=doc_id,
                        title=title_clean,
                        headline=headline_clean,
                        doc_url=kanoon_url,
                        court=str(doc.get("docsource") or ""),
                        decision_date=str(doc.get("publishdate") or ""),
                        author=str(doc.get("author") or ""),
                        bench=str(doc.get("bench") or ""),
                        num_cites=_to_int(doc.get("numcites")),
                        num_cited_by=_to_int(doc.get("numcitedby")),
                    )
                )

            logger.info("Indian Kanoon search complete", query=query, results_count=len(results))
            await server_cache.set_async(
                "kanoon:search",
                cache_key,
                [r.model_dump() for r in results],
                ttl_seconds=86400,
            )
            return results

        except httpx.TimeoutException as exc:
            logger.error("Indian Kanoon search request timed out", query=query)
            msg = "Indian Kanoon search request timed out"
            raise KanoonTimeoutError(msg, raw_error=exc) from exc

        except (KanoonRateLimitError, KanoonAPIError):
            raise

        except Exception as exc:
            logger.error("Unexpected failure querying Indian Kanoon", error=str(exc))
            msg = f"Unexpected Indian Kanoon failure: {exc!s}"
            raise KanoonAPIError(msg, raw_error=exc) from exc

    async def fetch_document(self, doc_id: str) -> KanoonDocument:
        """
        Fetch full text judgment from Indian Kanoon API.

        POST /doc/<doc_id>/
        """
        url = f"{self.base_url}/doc/{doc_id}/"

        logger.info("Fetching Indian Kanoon document", doc_id=doc_id)

        try:
            start_time = time.perf_counter()
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    headers=self._headers,
                )
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            from app.services.analytics.api_tracker import api_tracker

            api_tracker.record_kanoon_call(
                call_type="document",
                query_or_doc_id=doc_id,
                latency_ms=elapsed_ms,
                success=(response.status_code == 200),
            )

            if response.status_code == 404:
                msg = f"Judgment document ID '{doc_id}' not found"
                raise KanoonNotFoundError(msg, status_code=404)

            if response.status_code == 429:
                msg = "Indian Kanoon API rate limit exceeded"
                raise KanoonRateLimitError(msg, status_code=429)

            if response.status_code != 200:
                msg = f"Indian Kanoon fetch error ({response.status_code})"
                raise KanoonAPIError(msg, status_code=response.status_code)

            data = response.json()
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
            return doc

        except httpx.TimeoutException as exc:
            msg = f"Indian Kanoon document fetch timed out for ID {doc_id}"
            raise KanoonTimeoutError(msg, raw_error=exc) from exc

        except (KanoonNotFoundError, KanoonRateLimitError, KanoonAPIError):
            raise

        except Exception as exc:
            msg = f"Unexpected failure fetching Kanoon doc {doc_id}: {exc!s}"
            raise KanoonAPIError(msg, raw_error=exc) from exc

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
