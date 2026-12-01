# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T13:23:31-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `b2711a4` (`#39`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)
- **CI**: `#39` green (ruff, Python 3.12, Python 3.13) before merge.

## 1. Next

Picks **1**, **2**, Workbench wedge of **4**, Studio **UI polish** (`#34`),
bilingual **README sync** (`#36`), post-merge **handoff** (`#37`), and the
Oil Pro Studio tidy (`#39`) are **done**. The open track is still that
Studio UI. Picks **3** and **4** wait until this pass stops.

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (`#32`)~~; Studio UI polish ~~DONE (`#34`)~~; further themes need a one-liner | Theme brief |

**Next on the Studio UI:** parameter menus on Observatory, Lab, and
Adjudication still clip the dataset id and the readable method names
(`municipal_ai_hear`, `Hegselmann-Krau`). Studio’s dataset field already
shows the full id. Do that next. After it, the 13.5px inputs (iOS zoom
on focus) and the 10px flag chips. One Studio UI branch; `#39` is merged,
so the next edit starts from `main`.

**Studio tidy (`#39`, merged):** compact top bar, one title per card,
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

Shipped on `main` (`#15`–`#39`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Fieldwork locator playbook + pick **1**/**2** ops reviews.
- Workbench IRB panel: expandable **by-document** name samples (`#32`).
- Studio ledger: quieter FLAGS + collapsed Export menu (`#34`).
- Operator READMEs synced with those Studio cues (`#36`).
- Oil Pro Studio tidy (`#39`): one title per card, readable method
  names with ids kept as values, one filled button on adjudication.

## 3. Key Paths (maintainers)

- Operator README: `README.md` / `README.zh-CN.md`
- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `styles.css`
- Studio tidy memo: `docs/designs/2026-12-01-studio-oil-pro-tidy.md`
- UI polish memo: `docs/designs/2026-12-01-workbench-ui-polish.md`
- Pick 4 wedge memo: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`
- Pick 1 name-warn memo: `docs/designs/2026-12-01-pick1-name-warn-review.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
