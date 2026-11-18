# Statute data provenance

Retrieved **2026-11-18** (Constitution: **2026-11-19**). Transformations are in `backend/scripts/seed_statutes.py` (`--build-json`, `--build-constitution`).

Official texts of Indian Acts are **not copyrighted** (Government of India). Third-party JSON encodings carry the licences of their repositories. Mapping rows that were **not** checked against the Gazette English text are stored with `verified=false`. **Do not treat unverified rows as legal advice.**

## Files in this directory

| Path | Role |
|---|---|
| `acts.json` | Act metadata (slug, title, year, in-force date, repealed_by) |
| `provisions/*.json` | `{number, kind, heading, text, url}` per provision |
| `mappings.json` | IPC↔BNS, CrPC↔BNSS, IEA↔BSA (+ NI Act 138 identity). Fields: `from_act, from_number, to_act, to_number, note, source, verified` |
| `raw/` | Upstream downloads used for ingest (not required at runtime) |

## Constitution of India (full text, rebuilt 2026-11-19)

- **Source:** *The Constitution of India [As on 1st May, 2024]*, Government of India, Ministry of Law and Justice, Legislative Department (Official Languages Wing). English text with all amendments up to the **Constitution (One Hundred and Sixth Amendment) Act, 2023**.
  - Listing page: https://www.legislative.gov.in/constitution-of-india
  - PDF (retrieved **2026-11-19**): https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/20240716890312078.pdf
  - 402 pages, 2,413,611 bytes, SHA-256 `819ba7adc5e5ae4063f26c82472283ba682ddb662e5a7f864cf26984d99b26ed`.
- **Licence:** official Government of India publication (same basis as the other official texts in this file; see the note at the top). The PDF is **not** committed (size); save it as `raw/COI_legislative_2024-05-01.pdf` to rebuild.
- **Transformation** (`seed_statutes.py --build-constitution <pdf> --skip-seed`, PyMuPDF span-level parse):
  - The table of contents gives the ordered list of article numbers; an article starts at a **bold** line `N.` / `NA.` that the contents list next (so stray numbers are never taken as articles).
  - Removed: running heads and page numbers, the footnote block under each page's rule (amendment history), superscript footnote numerals (set at 5–6.5 pt), the square brackets that mark amended text, and the centred Part / Chapter / sub-heading lines. `* * *` (omitted words) is kept.
  - The marginal heading (text before `.—`) becomes `heading` (trailing full stop dropped); the rest becomes `text`, one line per clause, sub-clause, proviso or Explanation.
  - Numbers are lowercased with hyphens removed (`21A` → `21a`, `243-I` → `243i`, `371-I` → `371i`). The Preamble is stored as `preamble`.
  - Articles the source prints as omitted keep their old heading and the source's wording, e.g. `31` → "Omitted by the Constitution (Forty-fourth Amendment) Act, 1978, s. 6 (w.e.f. 20-6-1979)." **34** rows are omitted/repealed articles. Article `238` is not printed in the body (all of Part VII was omitted); its row quotes the source footnote.
  - Article `370`: the source prints the original clauses with a footnote recording C.O. 273 (6 August 2019). Because footnotes are otherwise dropped, that footnote is appended to the row as a "Note (footnote in the official text)".
- **Result:** `provisions/constitution.json` = **507 rows** (Preamble + 506 numbered articles, 395 base numbers plus lettered articles such as 21A, 31A–31D, 239AA, 243A–243ZT, 300A, 338A/338B, 342A, 371A–371J, 394A).
- **Checks:** every article in the contents was located. Spot-checked against the PDF: Articles 14, 19, 21, 21A, 22, 32, 226, 300A, 368. Cross-checked against the community JSON [civictech-India/constitution-of-india](https://github.com/civictech-India/constitution-of-india) (2021 snapshot, no licence file, so used only for comparison): text overlap >= 0.6 for all shared articles except four that later amendments changed (32A, 45, 268A, 286). `backend/tests/unit/test_statute_constitution_data.py` asserts coverage and wording.
- **Not stored:** the Schedules, the Appendices, and footnotes other than the Article 370 note. Clauses whose substitution is "yet to be notified" (e.g. Article 22(4) under the 44th Amendment) appear as currently printed; the pending text lives only in the footnotes.
- **Previous seed** (replaced): Yash-Handa/The_Constitution_Of_India `COI.json` (MIT), which had only the Preamble and Articles 1–35 (43 rows). `raw/COI.json` is kept as the fallback when neither the PDF nor `constitution.json` is present.

## IPC, CrPC, IEA, CPC, NI Act

- **Source:** [civictech-India/Indian-Law-Penal-Code-Json](https://github.com/civictech-India/Indian-Law-Penal-Code-Json) (`main`).
  - `ipc.json`, `crpc.json`, `iea.json`, `cpc.json`, `nia.json`
- **Licence:** civic-tech encoding of public-domain bare acts (see the repository README).
- **Transformation:** Map `Section`/`section`/`title` + description fields to `{number, heading, text}`. Numbers normalised (`498A` → `498a`).
- **Caveat:** Civictech text can lag amendments. Treat as a working corpus, not an authenticated bare act.

## BNS, BNSS, BSA (2023)

- **Official Gazette PDFs** (English), parsed with PyMuPDF (already a backend dependency):
  - BNS (Act 45 of 2023): https://egazette.gov.in/WriteReadData/2023/250883.pdf
  - BNSS (Act 46 of 2023): https://egazette.gov.in/WriteReadData/2023/250884.pdf
  - BSA (Act 47 of 2023): https://egazette.gov.in/WriteReadData/2023/250882.pdf
- **Headings** taken from NCRB Sankalan corresponding-section HTML tables (Ministry of Home Affairs / NCRB), retrieved 2026-11-18:
  - https://www.ncrb.mha.gov.in/uploads/SankalanPortal/SectionTableBNS.html
  - https://www.ncrb.gov.in/uploads/SankalanPortal/SectionTableBNSS.html
  - https://www.ncrb.mha.gov.in/uploads/SankalanPortal/SectionTableBSA.html
- **Transformation:** Split Gazette body on `^(section no).`; attach NCRB heading when present. Gazette bilingual artefacts and page furniture may remain in some bodies.
- **India Code bitstream** for BNSS was requested (`indiacode.nic.in/bitstream/.../bnss,_2023.pdf`) and **failed** (CDN error) on 2026-11-18; Gazette PDF used instead.

## Mapping tables

- **Primary:** NCRB Sankalan corresponding-section tables (URLs above). Parsed HTML `td` pairs; skipped `New Sub-Section`, `Deleted`, and chapter headings.
- **IEEE DataPort** "Indian Criminal Law Transition Mapping Dataset" was **not** used (licence not confirmed; paywall).
- **Nyaykosh** was not ingested (coverage not verified for this pass).
- Bidirectional rows are stored (old→new and new→old).
- **NI Act 138** is an identity mapping (`ni_act:138` → `ni_act:138`); the 2023 codes do not replace it.

### Prompt-A list: re-checked against NCRB table + Gazette English headings/text

The task's suggested list was **not** copied blindly. Corrections:

| From | Suggested to | Actual (verified) |
|---|---|---|
| IPC 302 | BNS 103 | **BNS 103** (Punishment for murder) |
| IPC 304B | BNS 80 | **BNS 80** (Dowry death) |
| IPC 306 | BNS 108 | **BNS 108** (Abetment of suicide) |
| IPC 307 | BNS 109 | **BNS 109** (Attempt to murder) |
| IPC 376 | BNS 64 | **BNS 64** (Punishment for rape) |
| IPC 379 | BNS 303(2) | **BNS 303(2)** (punishment; 303(1) is the definition = IPC 378) |
| IPC 406 | BNS 316 | **BNS 316(2)** (punishment; 316(1) = IPC 405 definition) |
| IPC 420 | BNS 318(4) | **BNS 318(4)** |
| IPC 498A | BNS 85/86 | **BNS 85** (offence) and **BNS 86** (cruelty defined, from the 498A Explanation) |
| IPC 120B | BNS 61 | **BNS 61(2)** (punishment; 61(1) = IPC 120A definition) |
| CrPC 41A | BNSS 35 | **BNSS 35(3)** (NCRB: 41A ↔ 35(3)–(6); BNSS 35(1) is CrPC 41 arrest without warrant) |
| CrPC 154 | BNSS 173 | **BNSS 173** |
| CrPC 156(3) | BNSS 175(3) | **BNSS 175(3)** |
| CrPC 437 | BNSS 480 | **BNSS 480** |
| CrPC 438 | BNSS 482 | **BNSS 482** |
| CrPC 439 | BNSS 483 | **BNSS 483** |
| CrPC 482 | BNSS 528 | **BNSS 528** |
| NI Act 138 | unchanged | identity mapping, verified |

`verified=true` only for the pairs listed above (and a small extra set whose NCRB heading pair also matched: e.g. IEA 65B↔BSA 63, IEA 32↔BSA 26, IPC 375↔BNS 63, IPC 354↔BNS 74, CrPC 161↔BNSS 180, CrPC 173↔BNSS 193). Every other parsed NCRB row is **`verified=false`**.

## What is unverified / incomplete

- Constitution Schedules and Appendices (articles are complete; see above).
- CPC Orders (Order VII Rule 1 etc.) — civictech CPC JSON is section-level only.
- Limitation Act, Arbitration Act, Commercial Courts Act — not seeded.
- Most IPC↔BNS / CrPC↔BNSS / IEA↔BSA rows from NCRB (`verified=false`) until a human checks the Gazette.
- Civictech IPC/CrPC/IEA/CPC/NI wording vs latest official reprint.
- Occasional Gazette parse glue (a section number with no following space can merge into the previous body).
