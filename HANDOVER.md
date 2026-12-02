# AgoraIQ — Project Handoff Document (`v0.5.3`)

- **Last Updated**: `2026-12-02T17:28:53-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` (synced with `origin/main` after A+C Hybrid Studio layout redesign & self-hosted 2-font typography)
- **Latest Release**: [`v0.5.3`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.3)
- **CI**: `ruff` 0 warnings, `node --check` 0 errors, full suite `486 passed, 20 skipped` with **93.17%** statement coverage (`>=90%` gate), Archify Code Analysis `0` errors & `0` warnings across `src/agoraiq/`.

## 1. Next

Picks **1**, **2**, **3** (live Exp 5 re-measure at `v0.5.3`: perfect `1.0000`
Macro/Micro F1, `1.0000` κ, `100.00%` span fidelity), Workbench wedge of **4**,
Studio **UI polish** (`#34`), bilingual **README sync** (`#36`), post-merge
**handoff** (`#37`), Oil Pro Studio tidy (`#39`), `v0.5.3` release, and Archify
complexity cleanup are **done**. Only Pick **4** (next product theme) remains.

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | ~~DONE~~ (open-gov: warn on, redact off) | — |
| **2** | Mixed PDF / OCR smoke | ~~DONE~~ | — |
| **3** | Live Exp 5 re-measure | ~~DONE~~ (`v0.5.3` Colab live `gemini-3.1-pro-preview`: Macro/Micro F1 `1.0000`, κ `1.0000`, Span `100.00%`, 28 calls, `$0.005210`) | — |
| **4** | New product theme | Narrow Workbench IRB-by-doc expand ~~DONE (`#32`)~~; Studio UI polish ~~DONE (`#34`)~~; Customizable Source Bundles, BYO local API keys & safe snapshot fetch ~~DONE~~ (`src/agoraiq/sources.py`, `src/agoraiq/web/sources_routes.py`, Studio bilingual UI) | Ready for next release (`v0.5.4` or `v0.6.0`) |

**Studio UI polish (completed & pushed, plus local Plan A hygiene pass):** switched shared design tokens to the
Waldenburg Monochrome Grotesk visual set (`#1C1917`, `#FCFCFC`, `#E0DED4`,
`#0B0F15`), refactored the workbench into a Metryo/Linear left-sidebar shell
(`244px` sticky rail + `1480px` wide main canvas) with Piqo-inspired 1px-divided
KPI strips, added `oil-motion-effect` spring motion tokens (`--spring-snap`,
`--spring-glide`, `--ease-out`), `0.97` press feedback, GPU-only panel &
disclosure reveals, and `prefers-reduced-motion` support (`0` audit errors on
desktop & mobile), fixed dropdown clipping, bumped mobile inputs to `16px` and
`.flag-chip` to `11.5px`, moved verbose helper text into tooltips, and added a
zero-`innerHTML` EN/ZH bilingual toggle. Local Plan A hygiene pass restored
`.export-menu-item:focus-visible` outline, converted `.agent-card` to native
`<button type="button">`, removed mobile fixed `.run-actions` overlay and dead
legacy CSS/JS hooks, and aligned `ms-btn`/`pill-btn` to spring motion tokens.

**Next:** proceed to Pick **3** (optional live LLM Exp 5 re-measure) or Pick **4** (new product theme).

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
