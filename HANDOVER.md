# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T10:12:40-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/skill-stack-order-7e5d` (off `main` @ `35bd97a`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Post-OCR / name-policy track is **closed**. Choose one:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | Turn on name *warnings*, review samples, then decide whether name *replacement* fits your IRB protocol | A small real fieldwork folder |
| **2** | Mixed PDF / OCR smoke | Run a folder with a few PDFs (+ one scan if you use OCR); confirm Workbench flags and quality cues | `[docs]` / optional `[docs-ocr]`; see sources guide below |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Start work outside the fieldwork/privacy plan (e.g. policy narratives, multilingual corpora, teaching packs) | A short theme brief |

Reply **`1` / `2` / `3` / `4`** (or a custom theme one-liner).

**Input sources (for pick 2):** open government portals, **OpenAlex** (scholarly),
and **Firecrawl** (fetch helper) are documented in
[`docs/fieldwork-input-sources.md`](./docs/fieldwork-input-sources.md)
(also linked from README).

**Agent skill stack (for maintainers):** under `/poteto-mode`, phase order is
**gstack → Superpowers → Impeccable** (Impeccable only for UI). See
`AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#25`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Bilingual README + next picks **1–4** in handoff.
- Fieldwork input sources guide (gov sites + OpenAlex + Firecrawl) — `#24`.
- Handoff pointer refresh after sources merge — `#25`.

In flight (`#26`): encode gstack / Superpowers / Impeccable order in
`AGENTS.md` §4 (this branch).

## 3. Key Paths (maintainers)

- Skill stack order: `AGENTS.md` §4
- Fieldwork sources guide: `docs/fieldwork-input-sources.md`
- Span map: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
