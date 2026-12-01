# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T11:54:49-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/workbench-oil-pro-studio-8454` off `main` @ `b1e93a1`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)
- **CI**: `#36` / `#37` green on `main`. This branch: mobile preview
  assertion now expects readable method names, ids stay on the controls.

## 1. Next — operator pick (reply with a number)

Picks **1**, **2**, Workbench wedge of **4**, Studio **UI polish** (`#34`),
bilingual **README sync** (`#36`), and post-merge **handoff** (`#37`) are
**done**. Choose the next track:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (`#32`)~~; Studio UI polish ~~DONE (`#34`)~~; further themes need a one-liner | Theme brief |

Reply **`3`** or another **`4 <theme>`** one-liner.

**Studio tidy (this branch):** compact top bar, one title per card,
human method names, one primary button on adjudication. Memo:
[`docs/designs/2026-12-01-studio-oil-pro-tidy.md`](./docs/designs/2026-12-01-studio-oil-pro-tidy.md).

**Workbench UI polish:** active-only FLAGS chips; Export `<details>` menu;
skip flat corpus samples when `by_doc` exists. Memo:
[`docs/designs/2026-12-01-workbench-ui-polish.md`](./docs/designs/2026-12-01-workbench-ui-polish.md).

**Pick 4 wedge (Workbench):** Studio IRB panel expands **per-document**
name samples. Memo:
[`docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`](./docs/designs/2026-12-01-workbench-irb-by-doc-expand.md).

**Pick 1 review:** open-gov `--warn-names` → high FP rate; keep
`--redact-names` off for Agenda Packets. Memo:
[`docs/designs/2026-12-01-pick1-name-warn-review.md`](./docs/designs/2026-12-01-pick1-name-warn-review.md).

**Agent skill stack:** under `/poteto-mode`, **gstack → Superpowers →
Impeccable** (UI only). See `AGENTS.md` §4.

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#37`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Fieldwork locator playbook + pick **1**/**2** ops reviews.
- Workbench IRB panel: expandable **by-document** name samples (`#32`).
- Studio ledger: quieter FLAGS + collapsed Export menu (`#34`).
- Operator READMEs synced with those Studio cues (`#36`).

## 3. Key Paths (maintainers)

- Operator README: `README.md` / `README.zh-CN.md`
- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `styles.css`
- UI polish memo: `docs/designs/2026-12-01-workbench-ui-polish.md`
- Pick 4 wedge memo: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`
- Pick 1 name-warn memo: `docs/designs/2026-12-01-pick1-name-warn-review.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
