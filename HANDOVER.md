# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T10:16:30-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/fieldwork-source-locators-7e5d` (off `main` @ `8e3c488`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Post-OCR / name-policy track is **closed**. Operator leaning **2** (PDF / OCR
smoke). Locators for building the smoke folder are ready (this PR).

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | Turn on name *warnings*, review samples, then decide whether name *replacement* fits your IRB protocol | A small real fieldwork folder |
| **2** | Mixed PDF / OCR smoke | Run a folder with a few PDFs (+ one scan if you use OCR); confirm Workbench flags and quality cues | `[docs]` / optional `[docs-ocr]`; **locator playbook** below |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Start work outside the fieldwork/privacy plan (e.g. policy narratives, multilingual corpora, teaching packs) | A short theme brief |

Reply **`1` / `2` / `3` / `4`** (or a custom theme one-liner). Default next after
this PR merges: run pick **2** using the locator order.

**Input sources (for pick 2):** prefer the **locator playbook** in
[`docs/fieldwork-input-sources.md`](./docs/fieldwork-input-sources.md) §2
(Legistar Agenda Packet → GovInfo `pdfLink` → optional OpenAlex OA). Design
memo: [`docs/designs/2026-12-01-fieldwork-source-locators.md`](./docs/designs/2026-12-01-fieldwork-source-locators.md).

**Agent skill stack (for maintainers):** under `/poteto-mode`, phase order is
**gstack → Superpowers → Impeccable** (Impeccable only for UI). See
`AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#26`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Bilingual README + next picks **1–4** in handoff.
- Fieldwork input sources catalog (gov / OpenAlex / Firecrawl) — `#24`.
- Skill stack order under poteto in `AGENTS.md` §4 — `#26`.

In flight (this PR): gstack office-hours + landscape search → **locator
playbook** (how to find Agenda Packet / hearing PDFs fast) + design memo.

## 3. Key Paths (maintainers)

- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Locator design memo: `docs/designs/2026-12-01-fieldwork-source-locators.md`
- Skill stack order: `AGENTS.md` §4
- Span map: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
