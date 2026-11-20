# 2026-11-20 — Find cases, official sources, Cloudflare AI, speed fix

**Prompts (user):** "use cloudflare models aws open data, increase the quality of Indian kanoon api, give the search bar within the research to search some cases by keywords, number / aws open data / supreme court reports portal / Indian code / nyaykosh / do everything / a to z / end to end / at last i want a product" · earlier: "https://verdictiq-app.pages.dev it is not opening" · "cache it and make all pages blazing fast".

## Find cases (new page `/cases`, and a **Find cases** tab inside every matter)
- One search box takes keywords, party names (`X v. Y`), judges (`judge: Arijit Pasayat`), case numbers (`Civil Appeal No. 7935/2023`, `W.P.(C) 37/1950`, `SLP (Crl.) …`), neutral citations (`2023 INSC 1047`), SCR (`[1950] 1 S.C.R. 519`), SCC (`(2014) 8 SCC 273`), AIR and CNR. Court filter (Supreme Court, High Courts or a single High Court) and a year range.
- Sources, merged and de-duplicated:
  - the **Supreme Court Reports catalogue**: 38,293 judgments from 1950 to now, built from the AWS Open Data eSCR bucket into Qdrant `sc_catalogue_v1`, with exact lookups by citation, case number or CNR, plus hybrid search;
  - **Indian Kanoon**;
  - the VerdictIQ case index.

  Exact citation, case-number and party matches stay at the top. Everything else is re-ranked with **Cloudflare Workers AI** (`bge-reranker-base`).
- The reader shows:
  - official citations, with the long list of parallel reporters folded away;
  - case number, bench (with the author marked) and outcome;
  - the **official SCR PDF** and its Hindi and other translations from AWS Open Data;
  - links to the SCR portal and to Indian Kanoon;
  - the official headnote and the full text, with find-in-judgment;
  - *Cited by* and *Cases it cites*, which open in place with a back stack;
  - statutes cited and topics;
  - Copy citation and Ask JurisConsult.
- **Add to this matter**: inside a matter, any judgment found can be added. It is summarised, given an honest similarity score against the facts, labelled "added by you", and then feeds Similarity, Compare, the citation network and Ask the matter. Re-adding the same judgment is a no-op.
- API: `GET /cases/courts`, `/cases/search`, `/cases/sc/{key}`, `/cases/sc/{key}/text`, `/cases/kanoon/{tid}`, `/cases/kanoon/{tid}/fragments`, and `POST /cases/add-to-matter`.

## Indian Kanoon, higher quality
- Search now uses Kanoon's own operators: `doctypes` (court filter), `title:`, `cite:`, `author:` and `bench:`. Dates go inline (`fromdate: d-m-yyyy`), because Kanoon ignores them as separate form fields.
- The document endpoint now reads `cites` and `citedby` (the real keys), plus topics and related searches. Paragraph fragments are fetched for find-in-judgment.
- Research and the agent now search Supreme Court and High Court judgments only (`doctypes=supremecourt,highcourts`), with no tribunal or other noise.
- A daily spending guard (`INDIAN_KANOON_DAILY_BUDGET_INR`, default ₹250) prices each call (₹0.50 per search, ₹0.20 per document, ₹0.05 per fragment). When the budget is spent, Kanoon reports "limit" and the other sources keep working. Slim document copies are cached for 7 days.

## Official statute sources (Statutes page)
- **Any Central Act:** all 1,568 Central Acts, each linked to its official text on **India Code**, with in-force or repealed status. The index is built from Open India Law's legislation data by `backend/scripts/build_india_code_index.py`. Each selected provision also links its official text and "Judgments on this provision".
- **Digital laws: NyayKosh** (NeGD, Government of India) covers the IT Act 2000, DPDP Act 2023, Aadhaar Act 2016 and Online Gaming Act 2025, with:
  - a penalty table;
  - section summaries, with compliance duties folded away;
  - official PDF and Akoma Ntoso XML.

  NyayKosh's section texts are plain-language **summaries**, and the page says so. A bundled snapshot (`backend/app/data/sources/nyaykosh_laws.json`) is served when the live API has an outage, and the live API is retried after 10 minutes.

## Cloudflare Workers AI
- Worker `verdictiq-ai` (`workers/verdictiq-ai`) exposes `/rerank`, `/embed` and `/chat` (Llama 3.3 70B) and `/health`.
  - The key header is checked in constant time, and the Worker fails closed when it has no key.
  - Input sizes are capped.
  - The key is derived from the Qdrant key, so no new Render variable is needed.
- The backend uses it to re-rank case results, and as the **last fallback LLM** (`CloudflareWorkerProvider`). That provider declines tool calls, so the agent keeps using the tool-capable providers. A 60-second cool-down follows any failure.

## Speed fix (app was "not opening" while the free backend woke up)
- An optimistic session snapshot (kept only with *Remember me*) lets returning users see their pages at once while the session is confirmed in the background.
- API calls wait behind a session gate.
- The auth guard shows a loader for no more than 1.2 s.
- The backend gets an early wake-up ping from the app shell and the portal. A "waking up" notice appears under the masthead when the wake-up is slow.
- The Pages proxy keeps a stale copy of public responses for 7 days (stale-while-revalidate).
- The portal's latest-judgments feed renders instantly from its last copy.

## Verification
- Backend: **205 passed**, including new unit and integration tests for citations, case search, Kanoon filters, sources (including the NyayKosh fallback) and the Cloudflare provider. Ruff (F, B, E9) is clean on all new files. App: `tsc -b --noEmit` 0, oxlint 0, build ✓. Portal: build ✓.
- Live checks against the running API, 17 of 17 OK:
  - the neutral citation, SCR, both case-number forms and the SCC citation each find the right judgment;
  - party search puts *Arnesh Kumar* first;
  - keyword search works across SC and HC, and for Delhi High Court 2018–2020;
  - judge search works;
  - the SC detail returns the PDF, translations and bench;
  - the full text comes back as 39 paragraphs, with 11 cases cited;
  - the Kanoon detail returns cited-by (25,720) and the catalogue match;
  - fragments, India Code and NyayKosh all respond.
- Headless Edge at 1440 px and 390 px:
  - `/cases` with party, case-number and citation searches, with the reader open;
  - the matter's Find cases tab, where *Arnesh Kumar* was added and then shown in the matter with "added by you" and similarity 54.4;
  - the Statutes page with the India Code finder and the NyayKosh DPDP panel.
  - There is no horizontal overflow at 390 px.

## Post-deploy fix: Render out-of-memory on keyword and party searches
- **Symptom:** in production, keyword and party searches returned Render's 502 after about 70 s. Citation, case-number and judge searches were fine.
- **Cause:** Find cases runs the catalogue and the case index in parallel threads. Both lazily built the same fastembed model through `lru_cache`, which is not thread-safe on first use, and then ran ONNX at the same time. Measured locally: one model load plus an embedding pass adds about 157 MB; two in parallel add about 300 MB. That is more than the 512 MB instance can hold.
- **Fix** (`case_index_service.py`):
  - each model is built once, under a lock;
  - only one ONNX pass runs at a time;
  - `query_vectors()` embeds a query once and caches it, so the catalogue and the index share the same vectors.
- New test: `tests/unit/test_case_index_concurrency.py`. A local cold search peaks at 384 MB for the whole app.
