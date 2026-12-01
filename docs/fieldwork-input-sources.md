# Where to find fieldwork inputs for AgoraIQ

Plain-language guide for operators who need **real folders of text/PDF** to
run AgoraIQ (especially next-pick **2**: mixed PDF / OCR smoke), without
changing primary files.

AgoraIQ does **not** ship a large public PDF corpus. Built-in benchmarks are
**JSONL transcripts**. PDFs/DOCX are *your* (or openly published) documents
dropped into a study directory.

## 1. Fastest start (already in the repo)

| Source | What it is | How to use |
|--------|------------|------------|
| Built-in CC0 datasets | `municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey` | `--dataset …` or Workbench dataset picker |
| Tiny PDF fixtures | `tests/fixtures/minimal_text.pdf`, `tests/fixtures/minimal_scan.pdf` | Copy into a scratch folder to test `[docs]` / `[docs-ocr]` |

Built-in sets are curated **hearing / forum / housing-survey style** text
(CC0-1.0). They are the right shape of *content*, not PDF packaging.

## 2. How to locate the best sources (locator playbook)

Use this **order** for pick **2**. Catalogs below are feedstock; the win
condition is a **local folder of downloadable PDFs** you can re-fetch.

Design notes: [`docs/designs/2026-12-01-fieldwork-source-locators.md`](./designs/2026-12-01-fieldwork-source-locators.md)
(from gstack `/office-hours` + landscape search, 2026-12-01).

| Priority | Locator | What to grab | How |
|----------|---------|--------------|-----|
| **A** | Repo fixtures | Text + scan PDF | Copy `tests/fixtures/minimal_text.pdf` and `minimal_scan.pdf` |
| **B** | City **Legistar** | **Agenda Packet** PDFs | Open `https://<city>.legistar.com/` → meeting calendar → Agenda Packet. Examples: [SF](https://sfgov.legistar.com/), [Milwaukee](https://milwaukee.legistar.com/), [Cincinnati](https://cincinnatioh.legistar.com/). NYC also publishes a [Legistar Web API](https://council.nyc.gov/legislation/api/) |
| **C** | [GovInfo API](https://api.govinfo.gov/docs/) | Hearing / Record PDFs | Package summary → `download.pdfLink` ([API feature notes](https://www.govinfo.gov/features/api)). UI: [govinfo.gov](https://www.govinfo.gov) |
| **D** | [Regulations.gov API](https://open.gsa.gov/api/regulationsgov/) | Docket + comment attachments | Prefer API document file links over browsing alone |
| **E** | [OpenAlex](https://openalex.org) | OA scholarly PDFs (background only) | Filter `has_content.pdf:true` / OA status; see [fulltext](https://help.openalex.org/access/fulltext/) and [API recipes](https://help.openalex.org/how-to/api-recipes/). Not a substitute for council packets |
| **F** | Firecrawl | Buried PDF URLs on open-gov hosts | Discover with gov-oriented search, then fetch; billable; respect ToS |

**Suggested smoke folder (reproducible):**

1. Copy both repo fixtures into `./smoke_pdfs/`.
2. Add 2–3 Legistar **Agenda Packet** PDFs from one city council / planning
   body (AI, housing, or climate agenda if available).
3. Optionally add one GovInfo hearing PDF via `pdfLink`.
4. Run `agora code --dir ./smoke_pdfs` with `[docs]` / `[docs-ocr]` as needed.

## 3. Open government & open-data websites (catalog)

Best match for AgoraIQ’s themes (AI oversight, climate/grid, housing/zoning).
Prefer the **locator playbook** above when you only need a smoke corpus.

| Site | Typical files | Notes |
|------|---------------|-------|
| [Regulations.gov](https://www.regulations.gov) | Rulemaking dockets, comment PDFs, attachments | US federal public comments; API preferred |
| [GovInfo](https://www.govinfo.gov) | Hearing transcripts, official publications (PDF) | US federal / congressional; API `pdfLink` |
| [Congress.gov](https://www.congress.gov) | Hearing pages + linked PDFs | Policy deliberation text |
| [Data.gov](https://www.data.gov) | Dataset catalogs; often links out to docs | Discovery hub, not the PDF itself |
| City **Legistar** / City Clerk portals | Agendas, packets, minutes, attachments (PDF) | Search `“<city> Legistar”`; grab Agenda Packet |
| [NYC Open Data – Council Meetings](https://data.cityofnewyork.us/City-Government/City-Council-Meetings-1999-to-2024-/m48u-yjt8) | Meeting metadata → often links to packets | Urban governance |
| State open-meeting portals (e.g. [Open DC](https://www.open-dc.gov/public-bodies/meetings), [RI Open Meetings](https://opengov.sos.ri.gov/openmeetings)) | Notices, agendas | Local public bodies |
| Planning / zoning board sites | Housing & land-use hearing packets | Pairs with `civic_housing_survey` themes |
| Utility / energy commission dockets | Grid & transition filings | Pairs with `climate_grid_forum` themes |

## 4. OpenAlex (open scholarly graph)

**Site:** [https://openalex.org](https://openalex.org)  
**API:** [https://docs.openalex.org](https://docs.openalex.org)

OpenAlex is an **open catalog of scholarly works** (papers, authors, venues,
concepts)—not a municipal hearing archive.

| Good for AgoraIQ | Not a substitute for |
|------------------|----------------------|
| Finding **peer-reviewed** papers on AI governance, housing, energy justice | City council packets / regs.gov comment dumps |
| Exporting titles/abstracts or OA full-text **links** into a literature folder | Built-in CC0 hearing JSONL benchmarks |
| Building a small **background / codebook** reading set | IRB-covered interview PDFs you already hold |

**Practical pattern**

1. Search OpenAlex for a topic (e.g. “algorithmic accountability municipal”).
2. Prefer works with open license / open PDF links.
3. Download allowed PDFs (or save abstracts as `.txt` / `.md`) into
   `./my_fieldwork_corpus/`.
4. Ingest with AgoraIQ as usual (`agora code --dir …` or Workbench). Respect
   each paper’s license; OpenAlex metadata ≠ blanket republication rights.

## 5. Firecrawl (open web retrieval helper)

**Site:** [https://www.firecrawl.dev](https://www.firecrawl.dev)  
**Docs:** [https://docs.firecrawl.dev](https://docs.firecrawl.dev)

Firecrawl is a **crawl / scrape / search toolkit**, not a corpus host. Use it
to *find and fetch* pages or PDFs from the open web into files you then feed
to AgoraIQ.

| Capability (conceptual) | Why it helps here |
|-------------------------|-------------------|
| Web / gov / PDF-oriented search | Discover hearing pages and PDF URLs |
| Scrape / map a known portal | Pull agenda lists from a city clerk site |
| PDF parsing options | Turn linked PDFs into text when permitted |

**Practical pattern**

1. Start from a known open portal (Regulations.gov, Legistar, GovInfo).
2. Use Firecrawl (API, CLI, or agent tools) to list candidate URLs / PDFs.
3. Download or export **plain text / markdown / PDF** into a local study folder.
4. Run AgoraIQ ingest on that folder (`[docs]` / `[docs-ocr]` as needed).
5. Turn on `--warn-names` before any `--redact-names`.

**Cost & compliance:** Firecrawl usage is billed by the provider; always follow
site terms of use, robots/rate limits, and your IRB. Prefer government open
portals over scraping paywalled or personal sites.

## 6. How inputs land in AgoraIQ

Supported ingest shapes (primary files stay read-only):

- `.txt`, `.md`, `.html`/`.htm`
- `.csv`, `.jsonl`, `.json` (optional column overrides)
- `.pdf`, `.docx` with optional extras `[docs]` / `[docs-ocr]`

```bash
# Example after you assembled ./smoke_pdfs/
pip install -e ".[docs]"          # add [docs-ocr] for scans
agora code --dir ./smoke_pdfs --warn-names --offline
```

Workbench: point a run at the same directory; check OCR / QUALITY / name flags.

## 7. IRB & license checklist (short)

- Open government ≠ “do anything”: still review names and local rules.
- For Agenda Packet / hearing PDFs, prefer `--warn-names` and keep
  `--redact-names` off unless your protocol covers private identifiers —
  see the pick **1** review memo
  [`docs/designs/2026-12-01-pick1-name-warn-review.md`](./designs/2026-12-01-pick1-name-warn-review.md).
- Scholarly PDFs: check OA license before redistributing copies in a package.
- AgoraIQ never overwrites your originals; working copies are sanitized
  artifacts under `agoraiq_output/`.

## Related

- Operator next picks: [HANDOVER.md](../HANDOVER.md) §1  
- Plain-language v0.5.x story: [README.md](../README.md)  
- Benchmark protocols: [benchmarks-and-use-cases.md](./benchmarks-and-use-cases.md)
