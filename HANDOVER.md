# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T11:18:30-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/readme-workbench-ui-7e5d` (PR pending) off `main` @ `395d25e`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Picks **1**, **2**, Workbench wedge of **4**, and Studio **UI polish**
(`#34`) are **done**. README bilingual sync for those cues is in flight on
this branch. Choose the next track:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (`#32`)~~; Studio UI polish ~~DONE (`#34`)~~; further themes need a one-liner | Theme brief |

Reply **`3`** or another **`4 <theme>`** one-liner.

**README sync (this branch):** Studio FLAGS / Export / by-doc IRB cues +
mark picks **1**/**2** done in plain-language next-steps (`README.md` /
`README.zh-CN.md`).

**Workbench UI polish:** [`docs/designs/2026-12-01-workbench-ui-polish.md`](./docs/designs/2026-12-01-workbench-ui-polish.md).

**Agent skill stack:** under `/poteto-mode`, **gstack → Superpowers →
Impeccable** (UI only). See `AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#35`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Fieldwork locator playbook + pick **1**/**2** ops reviews.
- Workbench IRB panel: expandable **by-document** name samples.
- Studio ledger: quieter FLAGS + collapsed Export menu (`#34`).

## 3. Key Paths (maintainers)

- Operator README: `README.md` / `README.zh-CN.md`
- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `styles.css`
- UI polish memo: `docs/designs/2026-12-01-workbench-ui-polish.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
