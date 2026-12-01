# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T10:44:12-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/workbench-irb-by-doc-expand-7e5d` (off `main` @ `005f47b`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Picks **1**, **2**, and Workbench wedge of **4** are **done** (this PR).
Choose the next track:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (this PR)~~; further themes need a one-liner | Theme brief |

Reply **`3`** or another **`4 <theme>`** one-liner.

**Pick 4 wedge (Workbench):** Studio IRB panel now expands **per-document**
name samples via `<details>`/`<summary>` (no full Workbench redesign). Memo:
[`docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`](./docs/designs/2026-12-01-workbench-irb-by-doc-expand.md).

**Pick 1 review:** open-gov `--warn-names` → high FP rate; keep
`--redact-names` off for Agenda Packets. Memo:
[`docs/designs/2026-12-01-pick1-name-warn-review.md`](./docs/designs/2026-12-01-pick1-name-warn-review.md).

**Agent skill stack:** under `/poteto-mode`, **gstack → Superpowers →
Impeccable** (UI only). See `AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#30`) + this PR:

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Fieldwork locator playbook + pick **1**/**2** ops reviews.
- Workbench IRB panel: expandable **by-document** name samples (narrow UI wedge).

## 3. Key Paths (maintainers)

- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `styles.css`
- Pick 4 wedge memo: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`
- Pick 1 name-warn memo: `docs/designs/2026-12-01-pick1-name-warn-review.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
