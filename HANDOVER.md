# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T11:06:30-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/workbench-ui-polish-7e5d` (PR pending) off `main` @ `e6c1ed4`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)
- **CI**: local `ruff` + `pytest` 489 / cov **94.47%** green before push

## 1. Next — operator pick (reply with a number)

Picks **1**, **2**, and Workbench wedge of **4** are **done** (`#32`).
Studio ledger / IRB **UI polish** is in flight on this branch (Impeccable
`polish`, Operate mode).

Choose the next track after merge:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (`#32`)~~; further themes need a one-liner | Theme brief |

Reply **`3`** or another **`4 <theme>`** one-liner. Optional follow-up:
`/impeccable init` to capture PRODUCT.md / DESIGN.md for Studio.

**Workbench UI polish (this branch):** active-only FLAGS chips; Export
`<details>` menu; skip flat corpus samples when `by_doc` exists. Memo:
[`docs/designs/2026-12-01-workbench-ui-polish.md`](./docs/designs/2026-12-01-workbench-ui-polish.md).

**Pick 4 wedge (Workbench):** Studio IRB panel expands **per-document**
name samples via `<details>`/`<summary>` (no full Workbench redesign). Memo:
[`docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`](./docs/designs/2026-12-01-workbench-irb-by-doc-expand.md).

**Pick 1 review:** open-gov `--warn-names` → high FP rate; keep
`--redact-names` off for Agenda Packets. Memo:
[`docs/designs/2026-12-01-pick1-name-warn-review.md`](./docs/designs/2026-12-01-pick1-name-warn-review.md).

**Agent skill stack:** under `/poteto-mode`, **gstack → Superpowers →
Impeccable** (UI only). See `AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#33`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Fieldwork locator playbook + pick **1**/**2** ops reviews.
- Workbench IRB panel: expandable **by-document** name samples (narrow UI wedge).

In progress on `cursor/workbench-ui-polish-7e5d`: quieter FLAGS + Export menu.

## 3. Key Paths (maintainers)

- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `styles.css`
- UI polish memo: `docs/designs/2026-12-01-workbench-ui-polish.md`
- Pick 4 wedge memo: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`
- Pick 1 name-warn memo: `docs/designs/2026-12-01-pick1-name-warn-review.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
