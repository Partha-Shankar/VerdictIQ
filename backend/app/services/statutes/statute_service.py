"""
In-process statute lookup used by the GET /api/statutes endpoints (and later by Lane A).

`get_provision`, `search`, and `map_section` match docs/parallel/README.md §2.2.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.statute import Act, Provision, SectionMapping
from app.schemas.statute import MappingItem, StatutoryProvisionItem

# Canonical slugs: constitution, ipc, bns, crpc, bnss, iea, bsa, cpc, ni_act, ...
ACT_ALIASES: dict[str, str] = {
    "constitution": "constitution",
    "constitution of india": "constitution",
    "constitution-of-india": "constitution",
    "constitution_of_india": "constitution",
    "the constitution of india": "constitution",
    "coi": "constitution",
    "india constitution": "constitution",
    "ipc": "ipc",
    "indian penal code": "ipc",
    "the indian penal code": "ipc",
    "i.p.c.": "ipc",
    "i.p.c": "ipc",
    "penal code": "ipc",
    "bns": "bns",
    "bharatiya nyaya sanhita": "bns",
    "the bharatiya nyaya sanhita": "bns",
    "nyaya sanhita": "bns",
    "crpc": "crpc",
    "cr.p.c.": "crpc",
    "cr.p.c": "crpc",
    "cr p c": "crpc",
    "c.r.p.c.": "crpc",
    "code of criminal procedure": "crpc",
    "the code of criminal procedure": "crpc",
    "criminal procedure code": "crpc",
    "bnss": "bnss",
    "bharatiya nagarik suraksha sanhita": "bnss",
    "nagarik suraksha sanhita": "bnss",
    "iea": "iea",
    "indian evidence act": "iea",
    "the indian evidence act": "iea",
    "evidence act": "iea",
    "bsa": "bsa",
    "bharatiya sakshya adhiniyam": "bsa",
    "sakshya adhiniyam": "bsa",
    "cpc": "cpc",
    "c.p.c.": "cpc",
    "code of civil procedure": "cpc",
    "civil procedure code": "cpc",
    "ni_act": "ni_act",
    "ni act": "ni_act",
    "n.i. act": "ni_act",
    "n.i.act": "ni_act",
    "negotiable instruments act": "ni_act",
    "the negotiable instruments act": "ni_act",
    "nia": "ni_act",
    "limitation_act": "limitation_act",
    "limitation act": "limitation_act",
    "arbitration_act": "arbitration_act",
    "arbitration act": "arbitration_act",
    "commercial_courts_act": "commercial_courts_act",
    "commercial courts act": "commercial_courts_act",
}


_NUM_CLEAN = re.compile(r"[\s.\-]+")


def normalize_act(value: str) -> str:
    """Resolve a user-facing act name/alias to a canonical slug. Unknown values are lowercased."""
    key = value.strip().lower()
    key = key.replace("_", " ")
    key = re.sub(r"\s+", " ", key)
    collapsed = key.replace(" ", "")
    # Try exact, then punctuation-stripped.
    if key in ACT_ALIASES:
        return ACT_ALIASES[key]
    if collapsed in ACT_ALIASES:
        return ACT_ALIASES[collapsed]
    dotted = key.replace(".", "")
    if dotted in ACT_ALIASES:
        return ACT_ALIASES[dotted]
    return collapsed.replace(" ", "_") if " " in key else collapsed


def normalize_number(value: str) -> str:
    """
    Canonical provision number: lowercase, no spaces, keep subsection letters/parentheses.
    '498-A' → '498a', '303 (2)' → '303(2)', 'Art. 21' → '21'.
    """
    raw = value.strip().lower()
    raw = re.sub(r"^(art(?:icle)?\.?\s*)", "", raw)
    raw = re.sub(r"^(s(?:ec(?:tion)?)?\.?\s*)", "", raw)
    raw = raw.replace("–", "-").replace("—", "-")
    raw = raw.replace(" ", "")
    raw = raw.replace("-", "")
    return raw


def parent_number(number: str) -> str | None:
    """'303(2)' → '303'; '498a' → None (lettered sections are the number)."""
    m = re.match(r"^(\d+[a-z]*)\(\d+[a-z]*\)$", number)
    if m and m.group(1) != number:
        return m.group(1)
    return None


_SEARCH_STOP = {"the", "and", "for", "with", "under", "section", "act", "code", "of"}
_SEARCH_SYNONYMS = {
    "anticipatory bail": "apprehending arrest",
    "cheque bounce": "dishonour cheque",
    "cheque dishonour": "dishonour cheque",
    "quash": "inherent powers",
    "dowry death": "dowry death",
    "right to life": "life personal liberty",
    "personal liberty": "life personal liberty",
    "domestic violence": "cruelty husband relative",
}


class StatuteService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_provision(self, act: str, number: str) -> StatutoryProvisionItem | None:
        slug = normalize_act(act)
        num = normalize_number(number)
        provision = await self._load_provision(slug, num)
        if provision is None:
            parent = parent_number(num)
            if parent:
                provision = await self._load_provision(slug, parent)
                if provision is not None:
                    # Keep the requested number in the response (e.g. 303(2)).
                    item = await self._to_item(provision, mapping_number=num)
                    item.number = num
                    return item
            return None
        return await self._to_item(provision, mapping_number=num)

    async def _exact_reference(self, query: str) -> Provision | None:
        """
        Resolve a typed citation such as "Article 21", "Art. 21A", "Section 420 IPC", "s. 438 CrPC",
        "BNS 103" or "498A IPC" to that exact provision, so it is listed first instead of
        whatever provision merely mentions the words.
        """
        q = re.sub(r"\s+", " ", query.strip().lower())
        m = re.fullmatch(r"(?:article|art\.?) ?(\d+[a-z]*)(?: of (?:the )?constitution(?: of india)?)?", q)
        if m:
            return await self._load_provision("constitution", normalize_number(m.group(1)))
        number_first = re.fullmatch(
            r"(?:section |sec\.? ?|s\. ?|u/s ?)?(\d+[a-z]*(?:\(\d+[a-z]*\))*) ?(?:of (?:the )?)?([a-z][a-z .]*)", q
        )
        act_first = re.fullmatch(r"([a-z][a-z .]*?) ?(?:section |sec\.? ?|s\. ?)?(\d+[a-z]*(?:\(\d+[a-z]*\))*)", q)
        for match, act_group, num_group in ((number_first, 2, 1), (act_first, 1, 2)):
            if not match:
                continue
            slug = normalize_act(match.group(act_group))
            if slug not in ACT_ALIASES.values():
                continue
            num = normalize_number(match.group(num_group))
            provision = await self._load_provision(slug, num)
            if provision is None and parent_number(num):
                provision = await self._load_provision(slug, parent_number(num) or num)
            if provision is not None:
                return provision
        return None

    async def search(self, q: str, limit: int = 20) -> list[StatutoryProvisionItem]:
        query = (q or "").strip()
        if not query:
            return []
        limit = max(1, min(limit, 100))
        exact = await self._exact_reference(query)
        like = f"%{query}%"
        heading_rank = case((Provision.heading.ilike(like), 0), else_=1)

        def all_words(phrase: str) -> Any:
            words = [w for w in re.findall(r"[a-z0-9]+", phrase.lower()) if len(w) > 2 and w not in _SEARCH_STOP]
            if not words:
                return or_(Provision.heading.ilike(f"%{phrase}%"), Provision.text.ilike(f"%{phrase}%"))
            return and_(*[or_(Provision.heading.ilike(f"%{w}%"), Provision.text.ilike(f"%{w}%")) for w in words])

        # Lawyers' terms vs statutory wording (e.g. "anticipatory bail" = "bail to person apprehending arrest").
        phrases = [query] + [syn for key, syn in _SEARCH_SYNONYMS.items() if key in query.lower()]
        stmt = (
            select(Provision)
            .options(selectinload(Provision.act))
            .where(or_(*[all_words(p) for p in phrases]))
            .order_by(heading_rank, func.length(Provision.heading), Provision.act_id, Provision.number)
            .limit(limit)
        )
        rows = list((await self.db.execute(stmt)).scalars().all())
        if exact is not None:
            rows = [exact] + [r for r in rows if not (r.act_id == exact.act_id and r.number == exact.number)]
            rows = rows[:limit]
        items: list[StatutoryProvisionItem] = []
        for row in rows:
            items.append(await self._to_item(row, mapping_number=row.number))
        return items

    async def map_section(self, act: str, number: str) -> dict[str, Any]:
        slug = normalize_act(act)
        num = normalize_number(number)
        mappings = await self._mappings_for(slug, num)
        if not mappings:
            parent = parent_number(num)
            if parent:
                mappings = await self._mappings_for(slug, parent)
                num = parent
        heading = ""
        provision = await self._load_provision(slug, num)
        if provision is not None:
            heading = provision.heading

        to_items: list[dict[str, str]] = []
        verified_all = True
        sources: list[str] = []
        seen: set[tuple[str, str]] = set()
        for m in mappings:
            if m.from_act == slug and m.from_number == num:
                key = (m.to_act, m.to_number)
                target_heading = await self._heading(m.to_act, m.to_number)
                entry = {
                    "act": m.to_act,
                    "number": m.to_number,
                    "heading": target_heading,
                    "note": m.note,
                }
            else:
                key = (m.from_act, m.from_number)
                target_heading = await self._heading(m.from_act, m.from_number)
                entry = {
                    "act": m.from_act,
                    "number": m.from_number,
                    "heading": target_heading,
                    "note": m.note,
                }
            if key in seen:
                continue
            seen.add(key)
            to_items.append(entry)
            verified_all = verified_all and m.verified
            if m.source:
                sources.append(m.source)

        if not mappings:
            verified_all = False

        return {
            "from": {"act": slug, "number": num, "heading": heading},
            "to": to_items,
            "verified": bool(to_items) and verified_all,
            "source": "; ".join(dict.fromkeys(sources)) if sources else "",
        }

    async def _load_provision(self, slug: str, number: str) -> Provision | None:
        stmt = (
            select(Provision)
            .options(selectinload(Provision.act))
            .where(Provision.act_id == slug, Provision.number == number)
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def _heading(self, slug: str, number: str) -> str:
        row = await self._load_provision(slug, number)
        if row is not None:
            return row.heading
        parent = parent_number(number)
        if parent:
            row = await self._load_provision(slug, parent)
            if row is not None:
                return row.heading
        return ""

    async def _mappings_for(self, slug: str, number: str) -> list[SectionMapping]:
        stmt = select(SectionMapping).where(
            or_(
                (SectionMapping.from_act == slug) & (SectionMapping.from_number == number),
                (SectionMapping.to_act == slug) & (SectionMapping.to_number == number),
            )
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def _to_item(self, provision: Provision, mapping_number: str) -> StatutoryProvisionItem:
        act = provision.act
        in_force = act.repealed_by is None
        mappings = await self._mappings_for(provision.act_id, mapping_number)
        if mapping_number != provision.number:
            mappings = mappings + await self._mappings_for(provision.act_id, provision.number)
        items: list[MappingItem] = []
        seen: set[tuple[str, str, str, str]] = set()
        for m in mappings:
            # Orient every row as "this provision → counterpart" (rows are stored old-code → new-code).
            if m.to_act == provision.act_id and m.to_number in (mapping_number, provision.number):
                fa, fn, ta, tn = m.to_act, m.to_number, m.from_act, m.from_number
            else:
                fa, fn, ta, tn = m.from_act, m.from_number, m.to_act, m.to_number
            if ta == provision.act_id:
                continue  # never list the provision itself as its own counterpart
            key = (fa, fn, ta, tn)
            if key in seen:
                continue
            seen.add(key)
            items.append(
                MappingItem(
                    from_act=fa,
                    from_number=fn,
                    to_act=ta,
                    to_number=tn,
                    note=m.note,
                    verified=m.verified,
                    source=m.source,
                )
            )
        return StatutoryProvisionItem(
            act_id=act.id,
            act_title=act.title,
            provision_type=provision.kind,
            number=provision.number,
            heading=provision.heading,
            text=provision.text,
            html="",
            url=provision.url,
            in_force=in_force,
            judgments=[],
            mappings=items,
        )
