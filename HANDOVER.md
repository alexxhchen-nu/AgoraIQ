# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T10:22:38-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/pick2-pdf-ocr-smoke-7e5d` (off `main` @ `8d7e881`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Pick **2** (mixed PDF / OCR smoke) is **done** (locator-built folder +
offline `agora code`). Choose the next track:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | Turn on name *warnings*, review samples, then decide whether name *replacement* fits your IRB protocol | A small real fieldwork folder |
| **2** | Mixed PDF / OCR smoke | ~~Run a folder with a few PDFs (+ one scan if you use OCR); confirm Workbench flags and quality cues~~ **DONE** | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Start work outside the fieldwork/privacy plan (e.g. policy narratives, multilingual corpora, teaching packs) | A short theme brief |

Reply **`1` / `3` / `4`** (or a custom theme one-liner).

**Pick 2 smoke (2026-12-01, America/Chicago):** built `/tmp/smoke_pdfs` via
locator order A+B (fixtures + SF Legistar board packets + Milwaukee Housing /
Zoning agendas). `agora code --dir … --offline --inductive` → 6 records,
κ≈0.822. Methods: `pdf_text` on MKE agendas; `pdf_ocr` + `ocr_fallback` on
fixtures and SF scan-like packets; `near_empty` warns on tiny fixtures.
Primary PDFs untouched. Locators: `#27` / `docs/fieldwork-input-sources.md` §2.

**Agent skill stack (for maintainers):** under `/poteto-mode`, phase order is
**gstack → Superpowers → Impeccable** (Impeccable only for UI). See
`AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#27`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Bilingual README + next picks **1–4** in handoff.
- Fieldwork input sources catalog (gov / OpenAlex / Firecrawl) — `#24`.
- Skill stack order under poteto in `AGENTS.md` §4 — `#26`.
- Fieldwork **locator playbook** (how to find Agenda Packet PDFs) — `#27`.
- Pick **2** offline PDF/OCR smoke verified with locator-built corpus (this PR).

## 3. Key Paths (maintainers)

- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Locator design memo: `docs/designs/2026-12-01-fieldwork-source-locators.md`
- Skill stack order: `AGENTS.md` §4
- Span map: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
