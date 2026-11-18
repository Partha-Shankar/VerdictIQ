# Statute data provenance (Lane B)

Retrieved **2026-11-18**. Transformations are in `backend/scripts/seed_statutes.py --build-json`.

Official texts of Indian Acts are **not copyrighted** (government of India). Third-party JSON encodings carry the licences of their repositories. Mapping rows that were **not** checked against the Gazette English text are stored with `verified=false`. **Do not treat unverified rows as legal advice.**

## Files in this directory

| Path | Role |
|---|---|
| `acts.json` | Act metadata (slug, title, year, in-force date, repealed_by) |
| `provisions/*.json` | `{number, kind, heading, text, url}` per provision |
| `mappings.json` | IPC↔BNS, CrPC↔BNSS, IEA↔BSA (+ NI Act 138 identity). Fields: `from_act, from_number, to_act, to_number, note, source, verified` |
| `raw/` | Upstream downloads used for ingest (not required at runtime) |

## Constitution of India

- **Source:** [Yash-Handa/The_Constitution_Of_India](https://github.com/Yash-Handa/The_Constitution_Of_India) `COI.json` (master, MIT licence).
- **URL:** https://raw.githubusercontent.com/Yash-Handa/The_Constitution_Of_India/master/COI.json
- **Transformation:** Flatten `ArtNo` / `Name` / `ArtDesc` / `Clauses` / `Explanations`. Article `0` stored as `preamble`. Numbers lowercased (`21a`).
- **Coverage gap:** This upstream file only contains the Preamble and Articles **1–35** (43 records). It is enough for Article 21. Later articles (e.g. 226, 32 beyond this dump's 32, 368) are **not** in the seed. Do not invent them.

## IPC, CrPC, IEA, CPC, NI Act

- **Source:** [civictech-India/Indian-Law-Penal-Code-Json](https://github.com/civictech-India/Indian-Law-Penal-Code-Json) (`main`).
  - `ipc.json`, `crpc.json`, `iea.json`, `cpc.json`, `nia.json`
- **Licence:** check the repository README (civic-tech encoding of public-domain bare acts).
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
- **India Code bitstream** for BNSS was requested (`indiacode.nic.in/bitstream/123456789/20340/1/bnss,_2023.pdf`) and **failed** (CDN error) on 2026-11-18; Gazette PDF used instead.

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

- Constitution articles after 35.
- CPC Orders (Order VII Rule 1 etc.) — civictech CPC JSON is section-level only.
- Limitation Act, Arbitration Act, Commercial Courts Act — not seeded.
- Most IPC↔BNS / CrPC↔BNSS / IEA↔BSA rows from NCRB (`verified=false`) until a human checks the Gazette.
- Civictech IPC/CrPC/IEA/CPC/NI wording vs latest official reprint.
- Occasional Gazette parse glue (a section number with no following space can merge into the previous body).
