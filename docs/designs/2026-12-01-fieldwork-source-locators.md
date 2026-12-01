# Fieldwork source locators (pick 2)

- **Date**: 2026-12-01
- **Mode**: gstack `/office-hours` Builder (open source / research)
- **Goal**: Ways to locate the *best* public PDFs for AgoraIQ mixed
  PDF / OCR smoke — not to re-list every portal already in
  `docs/fieldwork-input-sources.md`.

## Premise

AgoraIQ already documents *where* files can come from. The missing piece
is *how to find the right files fast* for AI / climate / housing hearing
themes, with API-first paths preferred over manual browsing.

## Landscape (Layer 1–3)

**Layer 1 (conventional):** Use city clerk / Legistar calendars, GovInfo,
Regulations.gov, OpenAlex, and a scraper (Firecrawl) when the portal is
HTML-only.

**Layer 2 (current discourse / APIs):**

| Locator | Why it wins for AgoraIQ | Entry |
|---------|-------------------------|--------|
| **Legistar** (city) | Agenda Packet PDFs match municipal_ai / housing themes | UI: `*.legistar.com` → Agenda Packet. API: city Legistar Web API (e.g. [NYC Council](https://council.nyc.gov/legislation/api/)); structured meeting/attachment tools also exist via Firecrawl Alexandria `legistar-com` |
| **GovInfo API** | Machine PDF links for hearings / Congressional Record | [API](https://api.govinfo.gov/docs/) → package `download.pdfLink` ([feature notes](https://www.govinfo.gov/features/api)) |
| **Regulations.gov API** | Rulemaking dockets + comment attachments | [GSA Open API](https://open.gsa.gov/api/regulationsgov/) |
| **OpenAlex** | OA scholarly PDFs for codebook / background only | Filter `has_content.pdf:true` / `open_access.is_oa:true`; CLI `openalex download` ([fulltext help](https://help.openalex.org/access/fulltext/), [recipes](https://help.openalex.org/how-to/api-recipes/)) |
| **Firecrawl gov index** | Discover official URLs before scrape | Prefer indexed gov search, then fetch PDF bytes only from allowlisted hosts |
| **Repo fixtures** | Zero-network smoke | `tests/fixtures/minimal_text.pdf`, `minimal_scan.pdf` |

**Layer 3 (for this project):** Conventional “browse and download” is
slow and non-reproducible. For pick **2**, prefer **API → PDF URL → local
folder** so the smoke corpus is reproducible. OpenAlex is *not* a
substitute for Legistar/GovInfo packets; use it only for literature
context.

**EUREKA:** Best sources are not the biggest catalogs. They are the
smallest path that yields **downloadable Agenda Packet / hearing PDFs**
with a stable URL (Legistar / GovInfo). Discovery hubs (Data.gov,
OpenAlex search UI) are upstream; the PDF link is the unit of success.

## Recommended locator order (operator)

1. **Zero network:** copy both repo fixtures into `./smoke_pdfs/`.
2. **Municipal (theme match):** pick one Legistar city → open a recent
   Council / Planning meeting → download **Agenda Packet** (2–3 PDFs).
3. **Federal hearing:** GovInfo search or API → save 1 hearing PDF via
   `pdfLink`.
4. **Optional OCR stress:** keep `minimal_scan.pdf` in the folder.
5. **Optional background:** OpenAlex OA PDF (CC license checked) — do
   not count it as the hearing smoke alone.
6. **Firecrawl:** only when the portal has no API or the packet link is
   buried; stay on open-gov hosts; watch cost.

## Out of scope

- Automating downloads inside AgoraIQ product code (this memo is operator
  playbook only).
- Scraping personal or paywalled sites.

## Next

Encode the locator order into `docs/fieldwork-input-sources.md`, then
run pick **2** smoke with a folder built that way.
