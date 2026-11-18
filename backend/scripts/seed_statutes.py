"""
Idempotent statute seeder.

  python -m scripts.seed_statutes --build-json   # transform raw sources → data/statutes/*.json
  python -m scripts.seed_statutes                # upsert JSON into SQLite or Postgres
  python -m scripts.seed_statutes --build-constitution path/to/COI.pdf --skip-seed
                                                 # rebuild provisions/constitution.json only

The target database is `--database-url`, else the `DATABASE_URL` setting (backend/.env or the
environment). Postgres URLs are normalised the same way as `app/db/session.py` (query string
dropped, TLS for Neon hosts), so the same command seeds local SQLite and Neon.

Works from the `backend/` working directory. No new runtime dependencies.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

DATA_DIR = BACKEND_ROOT / "data" / "statutes"
RAW_DIR = DATA_DIR / "raw"

ACTS: list[dict[str, Any]] = [
    {
        "id": "constitution",
        "short_name": "Constitution",
        "title": "The Constitution of India",
        "year": 1950,
        "in_force_from": "1950-01-26",
        "repealed_by": None,
    },
    {
        "id": "ipc",
        "short_name": "IPC",
        "title": "The Indian Penal Code, 1860",
        "year": 1860,
        "in_force_from": "1860-10-06",
        "repealed_by": "bns",
    },
    {
        "id": "bns",
        "short_name": "BNS",
        "title": "The Bharatiya Nyaya Sanhita, 2023",
        "year": 2023,
        "in_force_from": "2024-07-01",
        "repealed_by": None,
    },
    {
        "id": "crpc",
        "short_name": "CrPC",
        "title": "The Code of Criminal Procedure, 1973",
        "year": 1973,
        "in_force_from": "1974-04-01",
        "repealed_by": "bnss",
    },
    {
        "id": "bnss",
        "short_name": "BNSS",
        "title": "The Bharatiya Nagarik Suraksha Sanhita, 2023",
        "year": 2023,
        "in_force_from": "2024-07-01",
        "repealed_by": None,
    },
    {
        "id": "iea",
        "short_name": "IEA",
        "title": "The Indian Evidence Act, 1872",
        "year": 1872,
        "in_force_from": "1872-09-01",
        "repealed_by": "bsa",
    },
    {
        "id": "bsa",
        "short_name": "BSA",
        "title": "The Bharatiya Sakshya Adhiniyam, 2023",
        "year": 2023,
        "in_force_from": "2024-07-01",
        "repealed_by": None,
    },
    {
        "id": "cpc",
        "short_name": "CPC",
        "title": "The Code of Civil Procedure, 1908",
        "year": 1908,
        "in_force_from": "1909-01-01",
        "repealed_by": None,
    },
    {
        "id": "ni_act",
        "short_name": "NI Act",
        "title": "The Negotiable Instruments Act, 1881",
        "year": 1881,
        "in_force_from": "1881-03-01",
        "repealed_by": None,
    },
]

NCRB_SOURCE = (
    "NCRB Sankalan corresponding-section table "
    "(https://www.ncrb.mha.gov.in/uploads/SankalanPortal/Index.html), retrieved 2026-11-18"
)

# Rows we personally checked against the Gazette English text / NCRB heading pair.
# Do not mark a row verified unless both numbers and the offence/procedure title match.
VERIFIED_PAIRS: dict[tuple[str, str, str, str], str] = {
    ("ipc", "302", "bns", "103"): "Punishment for murder. Gazette BNS s.103(1) matches IPC 302.",
    ("ipc", "304b", "bns", "80"): "Dowry death. Gazette/NCRB: BNS 80 ↔ IPC 304B.",
    ("ipc", "306", "bns", "108"): "Abetment of suicide. BNS 108 ↔ IPC 306.",
    ("ipc", "307", "bns", "109"): "Attempt to murder. BNS 109 ↔ IPC 307.",
    ("ipc", "376", "bns", "64"): "Punishment for rape. BNS 64 ↔ IPC 376.",
    ("ipc", "379", "bns", "303(2)"): "Punishment for theft is BNS 303(2), not 303 as a whole (303(1)=IPC 378 definition).",
    ("ipc", "406", "bns", "316(2)"): "Punishment for criminal breach of trust is BNS 316(2) (316(1)=IPC 405 definition).",
    ("ipc", "420", "bns", "318(4)"): "Cheating and dishonestly inducing delivery of property is BNS 318(4).",
    ("ipc", "498a", "bns", "85"): "Husband or relative subjecting a woman to cruelty. BNS 85 ↔ IPC 498A (offence).",
    ("ipc", "498a", "bns", "86"): "BNS 86 restates the IPC 498A Explanation (definition of cruelty).",
    ("ipc", "120b", "bns", "61(2)"): "Punishment of criminal conspiracy is BNS 61(2) (61(1)=IPC 120A definition).",
    ("ipc", "120a", "bns", "61(1)"): "Definition of criminal conspiracy. BNS 61(1) ↔ IPC 120A.",
    ("ipc", "299", "bns", "100"): "Culpable homicide. BNS 100 ↔ IPC 299.",
    ("ipc", "300", "bns", "101"): "Murder (definition). BNS 101 ↔ IPC 300.",
    ("ipc", "304a", "bns", "106"): "Causing death by negligence. BNS 106 ↔ IPC 304A (BNS 106(2) is new).",
    ("crpc", "41a", "bnss", "35(3)"): "Notice of appearance before police officer. CrPC 41A ↔ BNSS 35(3)–(6).",
    ("crpc", "154", "bnss", "173"): "Information in cognizable cases (FIR). CrPC 154 ↔ BNSS 173.",
    ("crpc", "156(3)", "bnss", "175(3)"): "Magistrate's power to order investigation. CrPC 156(3) ↔ BNSS 175(3).",
    ("crpc", "437", "bnss", "480"): "Bail in non-bailable offence. CrPC 437 ↔ BNSS 480.",
    ("crpc", "438", "bnss", "482"): "Anticipatory bail. CrPC 438 ↔ BNSS 482.",
    ("crpc", "439", "bnss", "483"): "Special powers of High Court/Sessions regarding bail. CrPC 439 ↔ BNSS 483.",
    ("crpc", "482", "bnss", "528"): "Inherent powers of High Court. CrPC 482 ↔ BNSS 528.",
    ("iea", "65b", "bsa", "63"): "Admissibility of electronic records. IEA 65B ↔ BSA 63.",
    ("iea", "32", "bsa", "26"): "Dying declaration / statement of person who is dead etc. IEA 32 ↔ BSA 26.",
    ("ni_act", "138", "ni_act", "138"): "NI Act s.138 is unchanged by the 2023 criminal codes.",
}

# If a parsed NCRB row matches one of these, mark verified. Never insert these if absent.
VERIFY_IF_PRESENT: dict[tuple[str, str, str, str], str] = {
    ("ipc", "375", "bns", "63"): "Rape (definition). BNS 63 ↔ IPC 375.",
    ("ipc", "34", "bns", "3(5)"): "Common intention. IPC 34 ↔ BNS 3(5).",
    ("ipc", "354", "bns", "74"): "Assault/criminal force to woman intending to outrage modesty.",
    ("ipc", "509", "bns", "79"): "Word, gesture or act intended to insult the modesty of a woman.",
    ("crpc", "161", "bnss", "180"): "Examination of witnesses by police.",
    ("crpc", "164", "bnss", "183"): "Recording of confessions and statements.",
    ("crpc", "167", "bnss", "187"): "Procedure when investigation cannot be completed in twenty-four hours.",
    ("crpc", "173", "bnss", "193"): "Police report on completion of investigation.",
    ("crpc", "190", "bnss", "210"): "Cognizance of offences by Magistrates.",
    ("iea", "65b", "bsa", "63"): "Admissibility of electronic records.",
    ("iea", "32", "bsa", "26"): "Statement of person who is dead or cannot be found, etc.",
    ("iea", "45", "bsa", "39"): "Opinions of experts.",
    ("iea", "114", "bsa", "119"): "Court may presume existence of certain facts.",
    ("iea", "165", "bsa", "168"): "Judge's power to put questions.",
}

# Some of the "extra" rows above still need a live NCRB parse match; ingest will only
# mark verified=true when the parsed mapping actually contains that pair.
# IPC 141/147/148/149 and hurt subsections are easy to get wrong — if the parsed
# pair differs, they stay unverified.

SKIP_CELL = re.compile(
    r"(?i)^\s*(new sub-section|deleted|new section|—|-|chapter\b|part\b|schedule\b)",
)
SECTION_TOKEN = re.compile(
    r"(?i)\b(\d+[a-z]*)(?:\s*\(\s*([^)]+?)\s*\))?",
)


def _norm_num(act_number: str, subsection: str | None = None) -> str:
    n = str(act_number).strip().lower().replace(" ", "").replace("-", "").replace(".", "")
    if subsection:
        sub = subsection.strip().lower().replace(" ", "")
        if sub and not n.endswith(f"({sub})"):
            # If the token was already 35(3), subsection may duplicate.
            if "(" not in n:
                n = f"{n}({sub})"
    return n


def parse_cell_ref(text: str) -> tuple[str, str] | None:
    """Return (number, heading) from a correspondence-table cell, or None if not a mapping."""
    raw = re.sub(r"\s+", " ", text or "").strip()
    raw = raw.replace("(Change)", "").replace("(change)", "").strip(" .")
    if not raw or SKIP_CELL.search(raw):
        return None
    m = SECTION_TOKEN.search(raw)
    if not m:
        return None
    number = _norm_num(m.group(1), m.group(2))
    heading = raw[m.end() :].strip(" .;—-")
    heading = re.sub(r"^\.\s*", "", heading).strip()
    return number, heading


def flatten_constitution(data: Any) -> list[dict[str, str]]:
    articles: list[dict[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "ArtNo" in node:
                art_no = str(node["ArtNo"]).strip()
                if art_no == "0":
                    number = "preamble"
                    kind = "article"
                else:
                    number = art_no.lower().replace(" ", "")
                    kind = "article"
                heading = str(node.get("Name") or "").strip()
                chunks: list[str] = []
                if node.get("ArtDesc"):
                    chunks.append(str(node["ArtDesc"]).strip())
                for clause in node.get("Clauses") or []:
                    line = f"({clause.get('ClauseNo')}) {clause.get('ClauseDesc', '')}".strip()
                    for sub in clause.get("SubClauses") or []:
                        line += f"\n({sub.get('SubClauseNo')}) {sub.get('SubClauseDesc', '')}"
                    chunks.append(line)
                for exp in node.get("Explanations") or []:
                    chunks.append(
                        f"Explanation {exp.get('ExplanationNo', '')}: {exp.get('Explanation', '')}".strip()
                    )
                articles.append(
                    {
                        "number": number,
                        "kind": kind,
                        "heading": heading,
                        "text": "\n".join(chunks).strip(),
                        "url": f"https://www.indiacode.nic.in/handle/123456789/15240?view_type=browse",
                    }
                )
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    # Deduplicate by number, keep first.
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for a in articles:
        if a["number"] in seen:
            continue
        seen.add(a["number"])
        out.append(a)
    return out


# ── Constitution of India: official Legislative Department PDF ─────────────── #
# "The Constitution of India [As on 1st May, 2024]", Ministry of Law and Justice,
# Legislative Department (all amendments up to the 106th Amendment Act, 2023).
CONSTITUTION_PDF_URL = (
    "https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/20240716890312078.pdf"
)
CONSTITUTION_PDF_NAME = "COI_legislative_2024-05-01.pdf"
CONSTITUTION_PAGE_URL = "https://www.legislative.gov.in/constitution-of-india"

# Footnote reference numerals are set at 5–6.5 pt; body text at 7–10 pt.
_COI_SUPERSCRIPT_MAX_PT = 6.8
_COI_RUNNING_HEAD = re.compile(
    r"^(\d{0,3}\s*THE CONSTITUTION OF\s+INDIA\s*\d{0,3}|\(Part [^)]*\)?|\d{1,3}|\([ivxlc]+\))$"
)
_COI_STRUCTURE = re.compile(r"^\d*\[?\s*(PART|CHAPTER)\s+[IVXLC]+[A-Z]?\b")
# Article numbers: 21, 21A, 239AA, 243ZT. The PDF also prints "243-I", "243Z-O", "371-I"
# and "371B .".
_COI_NUMBER = r"\d{1,3}(?:[A-Z]{0,2}|-[A-Z]|Z-[A-Z])"
_COI_ARTICLE_START = re.compile(rf"^\*?\[?\s*({_COI_NUMBER})\s*\.\s*")
_COI_BOLD_NUMBER = re.compile(rf"^\[?\s*{_COI_NUMBER}")
# Article 238 is not printed in the body: the whole of Part VII ("The States in Part B of the First
# Schedule") was omitted, and the source records that only in a footnote (PDF p. 111).
_COI_OMITTED_WITH_PART = {
    "238": (
        "Part VII: The States in Part B of the First Schedule",
        "Omitted by the Constitution (Seventh Amendment) Act, 1956, s. 29 and Sch. "
        "(w.e.f. 1-11-1956).",
    ),
}
# Footnotes are not stored, except where the footnote changes what the printed text means.
_COI_SOURCE_NOTES = {
    "370": (
        "Note (footnote in the official text): In exercise of the powers conferred by clause (3) of "
        "article 370 read with clause (1) of article 370 of the Constitution of India, the President, on "
        "the recommendation of Parliament, is pleased to declare that, as from the 6th August, 2019 all "
        "clauses of said article 370 shall cease to be operative except the following which shall read as "
        "under, namely:— “370. All provisions of this Constitution, as amended from time to time, without "
        "any modifications or exceptions, shall apply to the State of Jammu and Kashmir notwithstanding "
        "anything contrary contained in article 152 or article 308 or any other article of this Constitution "
        "or any other provision of the Constitution of Jammu and Kashmir or any law, document, judgment, "
        "ordinance, order, by-law, rule, regulation, notification, custom or usage having the force of law "
        "in the territory of India, or any other instrument, treaty or agreement as envisaged under article "
        "363 or otherwise.”. (See Appendix III) (C.O. 273)."
    ),
}
_COI_TOC_NUMBER = re.compile(rf"^\s*\[?\s*({_COI_NUMBER})\s*\.\s*(.*)$")
_COI_CLAUSE_START = re.compile(r"^\[?\s*\((?:\d{1,2}[A-Z]{0,2}|[a-z]{1,2}|[ivxl]{1,5})\)")


def _coi_visual_lines(doc: Any, first: int, last: int) -> list[dict[str, Any]]:
    """Body lines of pages [first, last): running heads, footnotes and superscript markers removed.

    PDF "lines" that share a baseline are merged into one visual line (left to right).
    """
    out: list[dict[str, Any]] = []
    for pno in range(first, last):
        page = doc[pno]
        pdf_lines: list[tuple[float, float, float, list[dict[str, Any]]]] = []
        separator_y: float | None = None
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = [s for s in line["spans"] if s["text"]]
                raw = "".join(s["text"] for s in spans).strip()
                if raw.startswith("_____"):
                    y = line["bbox"][1]
                    separator_y = y if separator_y is None else min(separator_y, y)
                    continue
                kept: list[dict[str, Any]] = []
                for s in spans:
                    if s["size"] >= _COI_SUPERSCRIPT_MAX_PT:
                        kept.append(s)
                    elif kept and re.search(r"\s", s["text"]):
                        kept.append({**kept[-1], "text": " ", "flags": 0})  # keep the word gap
                if not "".join(s["text"] for s in kept).strip():
                    continue
                baseline = kept[0]["origin"][1]
                pdf_lines.append((baseline, line["bbox"][0], line["bbox"][2], kept))
        pdf_lines.sort(key=lambda t: (round(t[0]), t[1]))
        merged: list[dict[str, Any]] = []
        for baseline, x0, x1, spans in pdf_lines:
            if separator_y is not None and baseline >= separator_y:
                continue  # footnotes (amendment history) are not stored
            if merged and abs(merged[-1]["baseline"] - baseline) <= 2.0:
                merged[-1]["spans"].append({**spans[0], "text": " ", "flags": 0})
                merged[-1]["spans"].extend(spans)
                merged[-1]["x1"] = max(merged[-1]["x1"], x1)
                continue
            merged.append({"baseline": baseline, "x0": x0, "x1": x1, "spans": list(spans)})
        for vl in merged:
            text = re.sub(r"\s+", " ", "".join(s["text"] for s in vl["spans"])).strip()
            if vl["baseline"] < 215 and _COI_RUNNING_HEAD.match(text):
                continue
            if vl["baseline"] > 600 and re.fullmatch(r"\d{1,3}", text):
                continue  # folio at the foot of a Part's first page
            bold = ""
            for s in vl["spans"]:
                leading_mark = not bold.strip() and not s["text"].strip().strip("[*")
                if not s["text"].strip() or leading_mark:
                    continue  # spaces, or unbolded "[" / "*[" amendment marks before the number
                if s["flags"] & 16:
                    bold += s["text"]
                else:
                    break
            centre = (vl["x0"] + vl["x1"]) / 2
            centred = abs(centre - page.rect.width / 2) < 30
            # Part / Chapter titles and italic sub-headings are centred: not article text.
            structural = bool(
                _COI_STRUCTURE.match(text)
                or (centred and vl["x0"] >= 222)
                or (centred and re.search(r"[A-Z]", text) and not re.search(r"[a-z]", text))
            )
            out.append(
                {
                    "text": text,
                    "bold": bold.strip(),
                    "x0": vl["x0"],
                    "centred": structural,
                    "page": pno,
                }
            )
    return out


def _coi_toc_numbers(doc: Any, body_start: int) -> list[str]:
    """Article numbers in the order listed by the official table of contents."""
    numbers: list[str] = []
    for pno in range(0, body_start):
        for raw in doc[pno].get_text().splitlines():
            line = raw.strip()
            if line.startswith("SCHEDULES"):
                return numbers
            m = _COI_TOC_NUMBER.match(line)
            if m and (m.group(2) == "" or m.group(2)[0].isupper()):
                numbers.append(m.group(1).replace("-", "").lower())
    return numbers


def _coi_clean(text: str) -> str:
    # Amendment brackets (their footnote numerals were already dropped as superscripts).
    text = text.replace("[", "").replace("]", "")
    text = re.sub(r"\*(?:\s*\*)+", "* * *", text)
    # "*Puducherry": a footnote mark, not an omission.
    text = re.sub(r"(?<!\* )\*(?=[A-Za-z])", "", text)
    text = re.sub(r"([a-z])- ([a-z])", r"\1-\2", text)  # "sub- clause" split across PDF lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" +([,.;:)])", r"\1", text)
    text = re.sub(r"\( +", "(", text)
    return "\n".join(part.strip() for part in text.split("\n") if part.strip())


def parse_constitution_pdf(path: Path) -> list[dict[str, str]]:
    """Parse the Legislative Department's English Constitution PDF into provision rows.

    Returns the Preamble plus every numbered article in document order. Articles that the source
    shows as omitted/repealed keep their heading and the source's "Omitted by …" text.
    """
    import pymupdf

    doc = pymupdf.open(path)
    try:
        body_start = next(
            i
            for i in range(doc.page_count)
            if "WE, THE PEOPLE OF INDIA" in doc[i].get_text() and "PREAMBLE" in doc[i].get_text()
        )
        body_end = next(
            i
            for i in range(body_start + 1, doc.page_count)
            if re.search(r"(?m)^\s*\d*\[?FIRST SCHEDULE", doc[i].get_text())
        )
        expected = _coi_toc_numbers(doc, body_start)
        lines = _coi_visual_lines(doc, body_start, body_end)
    finally:
        doc.close()

    # Preamble: text between the PREAMBLE heading and the first PART heading.
    preamble: list[str] = []
    i = 0
    while i < len(lines) and "WE, THE PEOPLE" not in lines[i]["text"]:
        i += 1
    while i < len(lines) and not lines[i]["centred"]:
        preamble.append(lines[i]["text"])
        i += 1

    # Locate article starts, accepting only numbers that the table of contents lists next.
    starts: list[tuple[int, str]] = []
    pointer = 0
    for idx in range(i, len(lines)):
        line = lines[idx]
        if line["centred"] or not line["bold"]:
            continue
        m = _COI_ARTICLE_START.match(line["text"])
        if not m or not _COI_BOLD_NUMBER.match(line["bold"]):
            continue
        number = m.group(1).replace("-", "").lower()
        window = expected[pointer : pointer + 8]
        if number not in window:
            continue
        pointer += window.index(number) + 1
        starts.append((idx, number))

    rows: list[dict[str, str]] = [
        {
            "number": "preamble",
            "kind": "article",
            "heading": "Preamble",
            "text": _coi_clean(" ".join(preamble)),
            "url": CONSTITUTION_PAGE_URL,
        }
    ]
    for pos, (idx, number) in enumerate(starts):
        end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        body_lines = [ln for ln in lines[idx:end] if not ln["centred"]]
        first = _COI_ARTICLE_START.sub("", body_lines[0]["text"], count=1)
        parts = [first]
        prev = first
        for ln in body_lines[1:]:
            t = ln["text"]
            indented = ln["x0"] >= 175
            new_para = indented and (
                _COI_CLAUSE_START.match(t)
                or t.lstrip("[").startswith(("Provided", "Explanation"))
                or prev.rstrip().endswith((".", ":", ";", "—", ".]", ";]", ":]"))
            )
            if new_para:
                parts.append("\n" + t)
            elif prev.endswith("-"):
                parts.append(t)
            else:
                parts.append(" " + t)
            prev = t
        joined = "".join(parts)
        # Marginal heading ends at ".—" (a few amendments print ".––" or ".-").
        split = re.match(r"^(.{1,400}?)(?:\.?\s*(?:—|–+)|\.-)\s*", joined, re.S)
        if split:
            heading, body = split.group(1), joined[split.end() :]
        else:
            heading, body = "", joined
        heading = re.sub(r"\s+", " ", heading.replace("[", "").replace("]", "")).strip(" .")
        text = _coi_clean(body)
        if number in _COI_SOURCE_NOTES:
            text = f"{text}\n{_COI_SOURCE_NOTES[number]}"
        rows.append(
            {
                "number": number,
                "kind": "article",
                "heading": heading,
                "text": text,
                "url": CONSTITUTION_PAGE_URL,
            }
        )

    found = {r["number"] for r in rows}
    for number, (heading, text) in _COI_OMITTED_WITH_PART.items():
        if number in expected and number not in found:
            after = expected[expected.index(number) - 1]
            at = next(k for k, r in enumerate(rows) if r["number"] == after) + 1
            rows.insert(
                at,
                {
                    "number": number,
                    "kind": "article",
                    "heading": heading,
                    "text": text,
                    "url": CONSTITUTION_PAGE_URL,
                },
            )
            found.add(number)
    missing = [n for n in expected if n not in found]
    if missing:
        print(f"WARNING: {len(missing)} articles in the contents were not located: {missing}")
    return rows


def build_constitution_json(pdf_path: Path) -> list[dict[str, str]]:
    rows = parse_constitution_pdf(pdf_path)
    dest = DATA_DIR / "provisions" / "constitution.json"
    dest.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    omitted = sum(1 for r in rows if r["text"].startswith(("Omitted", "Rep.")))
    print(f"wrote {dest.name}: {len(rows)} provisions ({omitted} omitted/repealed in the source)")
    return rows


def civictech_provisions(path: Path, number_key: str, title_key: str, desc_key: str) -> list[dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in data:
        number = _norm_num(str(row.get(number_key, "")).replace("Section", "").strip())
        if not number or number in seen:
            continue
        seen.add(number)
        heading = str(row.get(title_key) or "").strip()
        text = str(row.get(desc_key) or "").strip()
        out.append({"number": number, "kind": "section", "heading": heading, "text": text, "url": ""})
    return out


def parse_gazette_pdf(path: Path) -> dict[str, str]:
    """Split an English Gazette PDF into {section_number: body_text}."""
    import pymupdf

    doc = pymupdf.open(path)
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    marker = "BE it enacted"
    idx = text.find(marker)
    if idx >= 0:
        text = text[idx:]
    m = re.search(r"(?m)^1\.\s+", text)
    if m:
        text = text[m.start() :]
    splitter = re.compile(r"(?m)^(\d+[A-Z]*)\.\s+")
    parts = splitter.split(text)
    bodies: dict[str, str] = {}
    # parts[0] preamble residue; then num, body, num, body...
    for i in range(1, len(parts) - 1, 2):
        num = parts[i].lower()
        body = re.sub(r"[ \t]+", " ", parts[i + 1])
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
        if num not in bodies:
            bodies[num] = body
        else:
            bodies[num] = bodies[num] + "\n" + body
    return bodies


def headings_from_ncrb_html(path: Path, left_is_new: bool = True) -> dict[str, str]:
    """Best-effort section headings from the left (or right) column of the first HTML table."""
    from bs4 import BeautifulSoup

    html = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    headings: dict[str, str] = {}
    if not tables:
        return headings
    table = tables[0]
    for tr in table.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        cell = tds[0] if left_is_new else tds[1]
        parsed = parse_cell_ref(cell.get_text(" ", strip=True))
        if not parsed:
            continue
        number, heading = parsed
        if heading and "(" not in number:
            headings.setdefault(number, heading)
    return headings


def parse_ncrb_mappings(path: Path, new_act: str, old_act: str) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup

    html = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    rows: list[dict[str, Any]] = []
    if not tables:
        return rows
    # First table is NEW → OLD.
    table = tables[0]
    for tr in table.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        left = parse_cell_ref(tds[0].get_text(" ", strip=True))
        right = parse_cell_ref(tds[1].get_text(" ", strip=True))
        if not left or not right:
            continue
        new_no, new_h = left
        old_no, old_h = right
        note_parts = [p for p in (old_h, new_h) if p]
        note = " ↔ ".join(note_parts[:2])
        rows.append(
            {
                "from_act": old_act,
                "from_number": old_no,
                "to_act": new_act,
                "to_number": new_no,
                "note": note,
                "source": NCRB_SOURCE,
                "verified": False,
            }
        )
    return rows


def apply_verification(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    indexed: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (row["from_act"], row["from_number"], row["to_act"], row["to_number"])
        indexed[key] = row

    # Must-include pairs (Prompt A). Insert only these if the HTML parser missed a subsection.
    for key, note in VERIFIED_PAIRS.items():
        from_act, from_no, to_act, to_no = key
        if key in indexed:
            indexed[key]["verified"] = True
            indexed[key]["note"] = note
            indexed[key]["source"] = NCRB_SOURCE + "; checked against Gazette English text 2026-11-18"
        else:
            indexed[key] = {
                "from_act": from_act,
                "from_number": from_no,
                "to_act": to_act,
                "to_number": to_no,
                "note": note,
                "source": NCRB_SOURCE + "; checked against Gazette English text 2026-11-18",
                "verified": True,
            }

    for key, note in VERIFY_IF_PRESENT.items():
        if key in indexed and not indexed[key]["verified"]:
            indexed[key]["verified"] = True
            indexed[key]["note"] = note
            indexed[key]["source"] = NCRB_SOURCE + "; heading pair checked 2026-11-18"

    extras: list[dict[str, Any]] = []
    for row in indexed.values():
        rev = {
            "from_act": row["to_act"],
            "from_number": row["to_number"],
            "to_act": row["from_act"],
            "to_number": row["from_number"],
            "note": row["note"],
            "source": row["source"],
            "verified": row["verified"],
        }
        rkey = (rev["from_act"], rev["from_number"], rev["to_act"], rev["to_number"])
        if rkey not in indexed:
            extras.append(rev)
    return list(indexed.values()) + extras


def combine_new_code(
    gazette_pdf: Path,
    headings: dict[str, str],
    url_base: str,
) -> list[dict[str, str]]:
    bodies = parse_gazette_pdf(gazette_pdf) if gazette_pdf.exists() else {}
    numbers = sorted(set(bodies) | set(headings), key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)])
    out: list[dict[str, str]] = []
    for number in numbers:
        heading = headings.get(number, "")
        text = bodies.get(number, "")
        if not heading and not text:
            continue
        out.append(
            {
                "number": number,
                "kind": "section",
                "heading": heading,
                "text": text,
                "url": url_base,
            }
        )
    return out


def build_json() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "provisions").mkdir(parents=True, exist_ok=True)

    # Constitution: the official PDF is not committed (2.4 MB). If it is absent, keep the
    # committed constitution.json rather than regressing to the 43-record COI.json.
    coi_pdf = RAW_DIR / CONSTITUTION_PDF_NAME
    constitution: list[dict[str, str]] | None = None
    if coi_pdf.exists():
        constitution = parse_constitution_pdf(coi_pdf)
    elif not (DATA_DIR / "provisions" / "constitution.json").exists():
        constitution = flatten_constitution(json.loads((RAW_DIR / "COI.json").read_text(encoding="utf-8")))
    else:
        print(f"{coi_pdf.name} not found (download {CONSTITUTION_PDF_URL}); keeping constitution.json")
    ipc =civictech_provisions(RAW_DIR / "ipc.json", "Section", "section_title", "section_desc")
    crpc = civictech_provisions(RAW_DIR / "crpc.json", "section", "section_title", "section_desc")
    iea = civictech_provisions(RAW_DIR / "iea.json", "section", "section_title", "section_desc")
    nia = civictech_provisions(RAW_DIR / "nia.json", "section", "section_title", "section_desc")
    cpc = civictech_provisions(RAW_DIR / "cpc.json", "section", "title", "description")

    bns_head = headings_from_ncrb_html(RAW_DIR / "SectionTableBNS.html")
    bnss_head = headings_from_ncrb_html(RAW_DIR / "SectionTableBNSS.html")
    bsa_head = headings_from_ncrb_html(RAW_DIR / "SectionTableBSA.html")

    bns = combine_new_code(
        RAW_DIR / "BNS_egazette.pdf",
        bns_head,
        "https://egazette.gov.in/WriteReadData/2023/250883.pdf",
    )
    bnss = combine_new_code(
        RAW_DIR / "BNSS_egazette.pdf",
        bnss_head,
        "https://egazette.gov.in/WriteReadData/2023/250884.pdf",
    )
    bsa = combine_new_code(
        RAW_DIR / "BSA_egazette.pdf",
        bsa_head,
        "https://egazette.gov.in/WriteReadData/2023/250882.pdf",
    )

    mappings = []
    mappings.extend(parse_ncrb_mappings(RAW_DIR / "SectionTableBNS.html", "bns", "ipc"))
    mappings.extend(parse_ncrb_mappings(RAW_DIR / "SectionTableBNSS.html", "bnss", "crpc"))
    mappings.extend(parse_ncrb_mappings(RAW_DIR / "SectionTableBSA.html", "bsa", "iea"))
    mappings = apply_verification(mappings)

    dump = {
        "constitution": constitution,
        "ipc": ipc,
        "crpc": crpc,
        "iea": iea,
        "ni_act": nia,
        "cpc": cpc,
        "bns": bns,
        "bnss": bnss,
        "bsa": bsa,
    }
    (DATA_DIR / "acts.json").write_text(json.dumps(ACTS, indent=2), encoding="utf-8")
    (DATA_DIR / "mappings.json").write_text(json.dumps(mappings, indent=2), encoding="utf-8")
    for slug, rows in dump.items():
        if rows is None:
            continue
        dest = DATA_DIR / "provisions" / f"{slug}.json"
        dest.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {dest.name}: {len(rows)} provisions")
    verified = sum(1 for m in mappings if m.get("verified"))
    print(f"wrote mappings.json: {len(mappings)} rows ({verified} verified)")


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    y, m, d = value.split("-")
    return date(int(y), int(m), int(d))


def engine_url_and_kwargs(database_url: str) -> tuple[str, dict[str, Any]]:
    """Normalise a DB URL the same way as ``app/db/session.py``.

    asyncpg rejects libpq query parameters such as ``sslmode=require``, so the query string is
    dropped and TLS is requested through ``connect_args`` for Neon hosts. A plain
    ``postgres://`` / ``postgresql://`` URL is upgraded to the asyncpg driver.
    """
    url = database_url.split("?", 1)[0]
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    kwargs: dict[str, Any] = {"future": True}
    if "sqlite" not in url:
        kwargs["pool_pre_ping"] = True
    if "neon.tech" in url:
        kwargs["connect_args"] = {"ssl": True}
    return url, kwargs


def _describe_target(url: str) -> str:
    """Driver + masked host (or file) for log output; never credentials or the endpoint id."""
    from sqlalchemy.engine import make_url

    u = make_url(url)
    if not u.host:
        return f"{u.drivername}:///{u.database}"
    host = u.host.split(".", 1)[1] if "." in u.host else u.host
    return f"{u.drivername}://…{host}/{u.database}"


async def seed_database(database_url: str | None = None) -> dict[str, int]:
    from app.db.base import Base
    from app.models.statute import Act, Provision, SectionMapping
    from sqlalchemy import func, select
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    if database_url is None:
        from app.core.config import settings

        database_url = settings.database_url

    url, engine_kwargs = engine_url_and_kwargs(database_url)
    print(f"Seeding {_describe_target(url)}")
    engine = create_async_engine(url, **engine_kwargs)
    statute_tables = [Act.__table__, Provision.__table__, SectionMapping.__table__]
    async with engine.begin() as conn:
        # Only the statute tables (a no-op where Alembic 0002 already created them).
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(sync_conn, tables=statute_tables)
        )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    acts = json.loads((DATA_DIR / "acts.json").read_text(encoding="utf-8"))
    mappings = json.loads((DATA_DIR / "mappings.json").read_text(encoding="utf-8"))

    async with session_factory() as session:
        # Acts first (repealed_by FK). Insert those without repealed_by, then the rest.
        plain = [a for a in acts if not a.get("repealed_by")]
        linked = [a for a in acts if a.get("repealed_by")]
        for group in (plain, linked):
            for row in group:
                existing = await session.get(Act, row["id"])
                if existing is None:
                    session.add(
                        Act(
                            id=row["id"],
                            short_name=row["short_name"],
                            title=row["title"],
                            year=row.get("year"),
                            in_force_from=_parse_date(row.get("in_force_from")),
                            repealed_by=row.get("repealed_by"),
                        )
                    )
                else:
                    existing.short_name = row["short_name"]
                    existing.title = row["title"]
                    existing.year = row.get("year")
                    existing.in_force_from = _parse_date(row.get("in_force_from"))
                    existing.repealed_by = row.get("repealed_by")
            await session.flush()

        # Provisions: one SELECT per act (not per row) so a remote database seeds quickly.
        for slug in ("constitution", "ipc", "bns", "crpc", "bnss", "iea", "bsa", "cpc", "ni_act"):
            path = DATA_DIR / "provisions" / f"{slug}.json"
            if not path.exists():
                continue
            provisions = json.loads(path.read_text(encoding="utf-8"))
            existing_rows = await session.execute(select(Provision).where(Provision.act_id == slug))
            current = {(p.kind, p.number): p for p in existing_rows.scalars()}
            for p in provisions:
                kind = p.get("kind", "section")
                existing_p = current.get((kind, p["number"]))
                if existing_p is None:
                    row_p = Provision(
                        act_id=slug,
                        kind=kind,
                        number=p["number"],
                        heading=p.get("heading") or "",
                        text=p.get("text") or "",
                        url=p.get("url") or "",
                    )
                    session.add(row_p)
                    current[(kind, p["number"])] = row_p
                else:
                    existing_p.heading = p.get("heading") or existing_p.heading
                    existing_p.text = p.get("text") or existing_p.text
                    existing_p.url = p.get("url") or existing_p.url
            await session.flush()

        current_maps = {
            (m.from_act, m.from_number, m.to_act, m.to_number): m
            for m in (await session.execute(select(SectionMapping))).scalars()
        }
        for m in mappings:
            key = (m["from_act"], m["from_number"], m["to_act"], m["to_number"])
            existing_m = current_maps.get(key)
            if existing_m is None:
                row_m = SectionMapping(
                    from_act=m["from_act"],
                    from_number=m["from_number"],
                    to_act=m["to_act"],
                    to_number=m["to_number"],
                    note=m.get("note") or "",
                    source=m.get("source") or "",
                    verified=bool(m.get("verified")),
                )
                session.add(row_m)
                current_maps[key] = row_m
            else:
                existing_m.note = m.get("note") or existing_m.note
                existing_m.source = m.get("source") or existing_m.source
                existing_m.verified = bool(m.get("verified"))
        await session.commit()

        # Report what is actually in the database now (not just what was read from JSON).
        per_act = await session.execute(
            select(Provision.act_id, func.count())
            .group_by(Provision.act_id)
            .order_by(Provision.act_id)
        )
        counts: dict[str, int] = {act_id: n for act_id, n in per_act.all()}  # noqa: C416
        map_total = await session.execute(select(func.count()).select_from(SectionMapping))
        counts["mappings"] = map_total.scalar_one()

    await engine.dispose()
    print("Seed complete. Rows now in the database:")
    for slug, n in counts.items():
        print(f"  {slug}: {n}")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and seed the VerdictIQ statute database.")
    parser.add_argument("--build-json", action="store_true", help="Parse raw sources into JSON")
    parser.add_argument("--database-url", default=None, help="Override async SQLAlchemy URL")
    parser.add_argument("--skip-seed", action="store_true", help="Only build JSON")
    parser.add_argument(
        "--build-constitution",
        metavar="PDF",
        type=Path,
        default=None,
        help=f"Rebuild provisions/constitution.json from the official PDF ({CONSTITUTION_PDF_URL})",
    )
    args = parser.parse_args()
    if args.build_json:
        build_json()
    if args.build_constitution is not None:
        build_constitution_json(args.build_constitution)
    if not args.skip_seed:
        asyncio.run(seed_database(args.database_url))


if __name__ == "__main__":
    main()
