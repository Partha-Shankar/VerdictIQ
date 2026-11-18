"""
eCourts India & IndiaCode Statute API Service.
Integrates:
1. IndiaCode Statute API (https://indiacode.ecourtsindia.com/api/v1):
   - Machine-readable Constitution of India (individual Articles, e.g. Article 21)
   - Central & State Statutes, Sections, CPC Orders, BNSS Schedule
   - Reported Landmark Judgments attached to provisions with Ratio Decidendi
   - IPC <-> BNS, CrPC <-> BNSS, IEA <-> BSA Code mappings
2. eCourts India Court Data API (https://webapi.ecourtsindia.com):
   - Authenticated with Bearer Token (eci_live_...)
   - Case Search, CNR Lookup, Order Markdown, Cause Lists
"""

from __future__ import annotations

import re
from typing import Any
import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StatuteJudgment(BaseModel):
    """Reported landmark judgment attached to a statutory provision."""

    cnr: str | None = None
    title: str
    court: str = "Supreme Court of India"
    date: str | None = None
    citation: str | None = None
    precedential_value: str | None = None
    ratio_decidendi: str = ""
    applied_to_this_section: str = ""
    url: str | None = None


class StatuteProvision(BaseModel):
    """Machine-readable provision returned by IndiaCode API."""

    act_id: str
    act_title: str
    provision_type: str = "article"  # "article" | "section" | "rule"
    number: str
    heading: str
    text: str
    html: str = ""
    url: str = ""
    in_force: bool = True
    judgments: list[StatuteJudgment] = Field(default_factory=list)
    mappings: list[dict[str, Any]] = Field(default_factory=list)


class ECourtService:
    """Production service for eCourts India and IndiaCode APIs."""

    def __init__(
        self,
        api_key: str | None = None,
        ecourt_base_url: str | None = None,
        indiacode_base_url: str | None = None,
        timeout: float = 12.0,
    ) -> None:
        self.api_key = api_key or settings.ecourt_api_key
        self.ecourt_base_url = (ecourt_base_url or settings.ecourt_base_url).rstrip("/")
        self.indiacode_base_url = (indiacode_base_url or settings.indiacode_base_url).rstrip("/")
        self.timeout = timeout
        self._cache: dict[str, Any] = {}

    def _get_auth_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "VerdictIQ-Academic/1.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    # ──────────────────────────────────────────────────────────── #
    # 1. IndiaCode Statute & Constitutional API
    # ──────────────────────────────────────────────────────────── #
    async def fetch_constitution_article(self, article_number: str) -> StatuteProvision | None:
        """
        Fetch machine-readable Article of the Constitution of India.
        Example: Article 21 (Protection of life and personal liberty).
        Endpoint: /api/v1/constitution-of-india/article/{number}
        """
        num_clean = str(article_number).strip().lower().replace("article", "").replace("art.", "").strip()
        cache_key = f"const_art_{num_clean}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        url = f"{self.indiacode_base_url}/constitution-of-india/article/{num_clean}"
        logger.info("Fetching Constitution Article from IndiaCode API", article=num_clean, url=url)

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers={"Accept": "application/json"})
                if resp.status_code == 404:
                    # Try section endpoint as fallback if article alias differed
                    alt_url = f"{self.indiacode_base_url}/constitution-of-india/section/{num_clean}"
                    resp = await client.get(alt_url, headers={"Accept": "application/json"})

                if resp.status_code != 200:
                    logger.warning("IndiaCode API returned non-200 for Constitution article", status=resp.status_code, article=num_clean)
                    return None

                data = resp.json()
                act_data = data.get("act", {})
                art_data = data.get("article") or data.get("section", {})
                raw_judgments = data.get("judgments", [])

                judgments: list[StatuteJudgment] = []
                for j in raw_judgments:
                    judgments.append(
                        StatuteJudgment(
                            cnr=j.get("cnr"),
                            title=j.get("title") or "Precedent",
                            court=j.get("court_name") or j.get("court") or "Supreme Court of India",
                            date=j.get("date"),
                            citation=j.get("citation"),
                            precedential_value=j.get("precedential_value"),
                            ratio_decidendi=j.get("ratio_decidendi") or "",
                            applied_to_this_section=j.get("applied_to_this_section") or "",
                            url=j.get("url"),
                        )
                    )

                provision = StatuteProvision(
                    act_id="constitution-of-india",
                    act_title=act_data.get("short_title", "The Constitution of India"),
                    provision_type="article",
                    number=art_data.get("number", num_clean),
                    heading=art_data.get("heading", ""),
                    text=art_data.get("text", ""),
                    html=art_data.get("html", ""),
                    url=data.get("url") or f"https://indiacode.ecourtsindia.com/constitution-of-india/article/{num_clean}/",
                    in_force=act_data.get("in_force", True),
                    judgments=judgments,
                )
                self._cache[cache_key] = provision
                return provision
        except Exception as exc:
            logger.error("Failed to fetch Constitution article from IndiaCode API", article=num_clean, error=str(exc))
            return None

    async def fetch_statute_provision(
        self,
        act_slug: str,
        number: str,
        is_article: bool = False,
    ) -> StatuteProvision | None:
        """
        Fetch any statutory provision from IndiaCode (BNS, BNSS, BSA, IPC, CrPC, CPC, etc.).
        Endpoint: /api/v1/{act}/section/{number} or /api/v1/{act}/article/{number}
        """
        unit = "article" if is_article or act_slug == "constitution-of-india" else "section"
        clean_num = str(number).strip()
        cache_key = f"statute_{act_slug}_{unit}_{clean_num}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        url = f"{self.indiacode_base_url}/{act_slug}/{unit}/{clean_num}"
        logger.info("Fetching statute provision from IndiaCode API", act=act_slug, unit=unit, number=clean_num, url=url)

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers={"Accept": "application/json"})
                if resp.status_code != 200:
                    return None

                data = resp.json()
                act_data = data.get("act", {})
                prov_data = data.get(unit) or data.get("section") or data.get("article") or {}
                raw_judgments = data.get("judgments", [])

                judgments: list[StatuteJudgment] = []
                for j in raw_judgments:
                    judgments.append(
                        StatuteJudgment(
                            cnr=j.get("cnr"),
                            title=j.get("title") or "Precedent",
                            court=j.get("court_name") or j.get("court") or "Supreme Court of India",
                            date=j.get("date"),
                            citation=j.get("citation"),
                            precedential_value=j.get("precedential_value"),
                            ratio_decidendi=j.get("ratio_decidendi") or "",
                            applied_to_this_section=j.get("applied_to_this_section") or "",
                            url=j.get("url"),
                        )
                    )

                provision = StatuteProvision(
                    act_id=act_slug,
                    act_title=act_data.get("short_title", act_slug.upper()),
                    provision_type=unit,
                    number=prov_data.get("number", clean_num),
                    heading=prov_data.get("heading", ""),
                    text=prov_data.get("text", ""),
                    html=prov_data.get("html", ""),
                    url=data.get("url") or f"https://indiacode.ecourtsindia.com/{act_slug}/{unit}/{clean_num}/",
                    in_force=act_data.get("in_force", True),
                    judgments=judgments,
                )
                self._cache[cache_key] = provision
                return provision
        except Exception as exc:
            logger.error("Failed to fetch statute provision", act=act_slug, number=clean_num, error=str(exc))
            return None

    async def search_statutes(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """
        Search IndiaCode statute index.
        Endpoint: /api/v1/search?q={query}
        """
        url = f"{self.indiacode_base_url}/search"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params={"q": query}, headers={"Accept": "application/json"})
                if resp.status_code == 200:
                    data = resp.json()
                    results = data.get("results", [])
                    return results[:limit]
        except Exception as exc:
            logger.warning("Statute search failed", query=query, error=str(exc))
        return []

    async def get_statute_mapping(self, from_code: str, section: str) -> dict[str, Any] | None:
        """
        Query transition mappings between old and new criminal/statutory codes.
        E.g. IPC Section 302 -> BNS Section 103.
        Endpoint: /api/v1/mappings?from={from_code}&section={section}
        """
        url = f"{self.indiacode_base_url}/mappings"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params={"from": from_code, "section": section}, headers={"Accept": "application/json"})
                if resp.status_code == 200:
                    return resp.json()
        except Exception as exc:
            logger.warning("Statute mapping lookup failed", from_code=from_code, section=section, error=str(exc))
        return None

    # ──────────────────────────────────────────────────────────── #
    # 2. eCourts India Court Data API (Authenticated)
    # ──────────────────────────────────────────────────────────── #
    async def get_case_by_cnr(self, cnr: str) -> dict[str, Any] | None:
        """
        Fetch full case record by 16-character CNR number.
        Endpoint: /api/partner/case/{cnr}
        """
        clean_cnr = cnr.strip().upper()
        url = f"{self.ecourt_base_url}/api/partner/case/{clean_cnr}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._get_auth_headers())
                if resp.status_code == 200:
                    return resp.json().get("data")
        except Exception as exc:
            logger.warning("eCourts CNR lookup failed", cnr=clean_cnr, error=str(exc))
        return None

    async def search_court_cases(self, params: dict[str, Any]) -> dict[str, Any] | None:
        """
        Search eCourts partner index by party name, advocate, court, or case type.
        Endpoint: /api/partner/search
        """
        url = f"{self.ecourt_base_url}/api/partner/search"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=params, headers=self._get_auth_headers())
                if resp.status_code == 200:
                    return resp.json().get("data")
        except Exception as exc:
            logger.warning("eCourts partner case search failed", error=str(exc))
        return None

    # ──────────────────────────────────────────────────────────── #
    # 3. Intent Detection & Auto-Resolution for Legal Queries
    # ──────────────────────────────────────────────────────────── #
    async def resolve_legal_provisions_for_query(self, query: str) -> list[StatuteProvision]:
        """
        Analyze a user's legal inquiry and automatically fetch relevant machine-readable
        statutory provisions (Constitution Articles, BNS/IPC sections, BNSS/CrPC sections, etc.)
        from IndiaCode API.
        """
        provisions: list[StatuteProvision] = []
        q_lower = query.lower()

        # 1. Constitution Article Detection: "Article 21", "Art 21", "Article 14", "Article 32", "Article 226", etc.
        art_match = re.search(r"\b(?:article|art\.?)\s*([0-9]{1,3}[A-Za-z]?)\b", query, re.IGNORECASE)
        if art_match:
            art_num = art_match.group(1)
            prov = await self.fetch_constitution_article(art_num)
            if prov:
                provisions.append(prov)
        elif "constitution" in q_lower or "right to life" in q_lower or "personal liberty" in q_lower or "fundamental right" in q_lower:
            # Common constitutional questions default to Article 21 if no specific article mentioned
            prov = await self.fetch_constitution_article("21")
            if prov:
                provisions.append(prov)

        # 2. Section Detection: e.g. "Section 482 CrPC", "Section 438", "Section 302 IPC", "Section 103 BNS"
        sec_match = re.search(r"\b(?:section|sec\.?)\s*([0-9]{1,4}[A-Za-z]?)\s*(?:of\s+the\s+)?(ipc|crpc|bns|bnss|bsa|iea|cpc|ni\s*act)?\b", query, re.IGNORECASE)
        if sec_match:
            sec_num = sec_match.group(1)
            act_hint = (sec_match.group(2) or "").lower().replace(" ", "")
            act_slug = "bns"
            if "ipc" in act_hint:
                act_slug = "ipc"
            elif "crpc" in act_hint:
                act_slug = "crpc"
            elif "bnss" in act_hint:
                act_slug = "bnss"
            elif "bsa" in act_hint:
                act_slug = "bsa"
            elif "iea" in act_hint:
                act_slug = "iea"
            elif "cpc" in act_hint:
                act_slug = "cpc"
            elif "ni" in act_hint:
                act_slug = "ni-act"

            prov = await self.fetch_statute_provision(act_slug, sec_num)
            if prov and prov not in provisions:
                # If IPC or CrPC was requested, also try to fetch the modern BNS / BNSS mapping
                mapping = await self.get_statute_mapping(act_slug, sec_num)
                if mapping:
                    prov.mappings = mapping.get("mappings", [])
                provisions.append(prov)

        # 3. If no regex hit but query is specific legal keywords, search IndiaCode
        if not provisions and len(query.strip()) > 3:
            # Test if a concise search returns top statutory hits
            search_hits = await self.search_statutes(query[:80], limit=2)
            for hit in search_hits:
                act_id = hit.get("act_id") or hit.get("act")
                sec_num = hit.get("section") or hit.get("number")
                if act_id and sec_num:
                    p = await self.fetch_statute_provision(str(act_id), str(sec_num))
                    if p and p not in provisions:
                        provisions.append(p)

        return provisions


ecourt_service = ECourtService()
