# AgoraIQ — Project Handoff Document (`v0.6.2`)

- **Last Updated**: `2026-12-08T16:18:03-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` at `f48242f` (equal to `origin/main`). Open work: PR #49 on `feat/background-jobs` (ticket 05, not merged: waiting for the owner to look at the preview). `v0.6.2` tagged. `proto/study-page` is the throwaway prototype (never merge); `feat/react-ui` is the old merged React spike.
- **Latest Release**: [`v0.6.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.6.2) (readers, hearings, Pages demo, Colab)
- **CI**: GitHub Actions was **red from `7c5c344` (2026-12-02) to `95676c5`**: a Playwright mobile-overflow test (Observatory header buttons, since the icon sprite `0523d7c`) that is skipped when Playwright is not installed. Fixed in `6920498`; Playwright is now installed in the local venv, so local runs match CI. Local full suite `595 passed, 7 skipped`, **93.70%** coverage; `ruff` 0 warnings. Check `gh run list` after each push.

## 0. Active Workstream — Next-Session Pickup

**`v0.6.1` Shipped — Workbench icon set on top of the `v0.6.0` Dark-Mode-Only 5-View Workbench**

- **Completed in this session (`src/agoraiq/web/static/{index.html,css/*.css,app.js}`, `web/api.py`, `tests/`)**:
  - **Workbench CSS split (`3a9eee3`)**: `styles.css` replaced by six ordered sheets under `static/css/` (`shell`, `studio`, `views-observatory-network`, `views-adjudication-lab`, `surfaces`, `icons`), served by the `_WORKBENCH_STYLES` allowlist route `/static/css/{filename}`; `/static/styles.css` removed. Byte-identical at split time; computed styles unchanged across 5 views x EN/ZH x desktop/mobile; wheel verified to ship `static/css/`. Tests read CSS via `tests/css_helpers.py`; seams in `tests/test_workbench_css_sheets.py`. Plan: `docs/designs/2026-12-03-styles-css-split.md`.
  - **Workbench icons (`v0.6.1`)**: Kubai Line inline sprite (13 icons, `currentColor`) on the 5 view tabs, Refresh, Run/Export/Save/Compare, launch, API key, re-sim buttons, plus JS-built Activate & Fetch, Inspect, Network, Adjudicate and Export menu via `withIcon()` (`index.html`, `styles.css`, `app.js`). Filter pills stay text-only. Labels live in inner `<span data-i18n>`; the launch handler now swaps only that span while running. Source set: `../agoraiq-icon-set/` (Kubai Icons License, source-available; do not redistribute the set on its own).
  - **Dedicated Warm Obsidian Dark-Mode-Only Workbench + `/ui-polish-pass`**:
    - Switched Workbench exclusively to Warm Obsidian dark mode (`<html lang="en" data-theme="dark">`, `color-scheme: dark`, `--bg: #141210`, `--surface: #1B1816`, `--surface-elev: #23201D`, recessed `--well-bg: #171513`, `#F7F5F0` alabaster ink, `lockDarkTheme()` on boot) and removed `#theme-toggle` from the Workbench sidebar (while preserving `tokens.css` / `charts.js` light+dark support for standalone `report_html.py` HTML exports).
    - Applied the 7-pass `/ui-polish-pass`: generous `32px 40px 64px` canvas breathing room (`24px` section gaps, concentric `12px` card radii with subtle inner top highlight), flush top/bottom hairlines across `.eval-kpis`, `.inspector-metrics`, `.bundle-shelf`, and `.run-inspector-kpis` (zero nested 4-sided boxes), `padding-right: 28px; text-overflow: ellipsis` on `<select>` controls, distinct `Linked Edges` / `关联边` sublabel in `#agent-inspector`, teal accent active `.agent-card`, `text-wrap: balance/pretty`, and symmetric `Refresh | 中文` sidebar footer controls.
  - **Views 2–5 Editorial Alignment (Priority 2)** & **Studio UX Polish (Priority 1)**:
    - Non-faux-bold `Instrument Serif` (`font-weight: 400`), preserved lowercase Greek `κ` / `α`, View 2 compact 2-tier Parameter Deck + 60/40 `observatory-evidence-grid`, View 3 sticky hairline `#agent-inspector` + semantic `.stance-pill` roster, View 4 `#adj-filter-bar` + `#adj-draft-badge` + manuscript `.adj-card`, View 5 `.lab-control-bar` + F1 mini-bars + 6-column non-overflowing ablation table, and Studio `#ledger-filter-bar` + `#ledger-search` + stacked `.lineage-badge` + localized EN/ZH starter bundles + full-width `Study setup` with `#setup-corpus-pill`.
    - Verified across `12/12` dark-only `shoot.mjs` desktop (`1440×900`) & mobile (`390×844`) EN/ZH screenshots (`0` console errors, `0` horizontal overflow, `0` contrast/smallText/inputZoom issues) and live `ego-browser` walkthrough on `http://127.0.0.1:8766/`.
- **What comes next**:
  1. ~~Tag & publish `v0.6.1`~~ (done).
  2. **Test hygiene**: ~~fixed~~ (root `tests/conftest.py` isolates the ledger). Earlier test-created runs (e.g. `58bea6e77b0c`, `08e42ab90bde`, `53123e3c787c`) remain in `~/.agoraiq/provenance.db`; owner decides whether to remove them.
  3. ~~`styles.css` split~~ (done, `3a9eee3`).
  4. **Zero-install demo (in progress)**: v1 page works on the curated example and on real congressional hearings. `agora hearings --query "artificial intelligence" --count 3 --out <dir>` writes a role-only `hearings.jsonl` (GovInfo; key in `~/.agoraiq/secrets.local.json`, outside the repo); `agora demo-site --corpus <dir>/hearings.jsonl --out <site>` builds the page with public-record wording. Live: 3 AI hearings -> 233 turns. Next: licence check per hearing, then GitHub Pages deploy (owner approval). Open tickets in `.scratch/zero-install-demo/` (05, 07, 09, 10).
  5. **Matt Pocock skills** installed and configured: local `.scratch/` tracker (gitignored), see `AGENTS.md` ## Agent skills. Open tickets: `.scratch/windows-console-utf8/` (`agora demo` crashes on GBK consoles unless `PYTHONUTF8=1`), `zero-install-demo/07` (all strategies share one description).
  6. **Opt-in web readers (done, pushed `95676c5`)**: `SourceItem.reader` = local (default) | firecrawl | jina | tinyfish (Keenable removed 2026-12-05: same output as Jina); `agora fetch-url <url> --reader <name>`; Workbench Page Reader select with third-party notice and key-name suggestions; README EN/ZH section. TinyFish needs `TINYFISH_API_KEY`; Keenable falls back to its public endpoint; a truncated Keenable page is rejected. Live JS check on a regulations.gov page: local 403, Firecrawl and Jina recover the page, TinyFish `empty_content`, Keenable truncated. Design and findings: `docs/designs/2026-12-05-reader-providers.md`. Reader tickets 01-04 done.
  7. **Done 2026-12-05 (late)**: 19 test runs deleted from the real ledger (backup `~/.agoraiq/provenance.backup-20261205-230223.db`; 3 Workbench runs and 5 experiments kept); GBK console crash fixed (`70e265a`); demo published via `.github/workflows/pages.yml` from the committed corpus `demo/corpus/ai-hearings.jsonl` (see its `NOTICE.md`) at https://alexxhchen-nu.github.io/AgoraIQ/.
  8. **Where work runs (owner decision)**: heavy work goes to Colab (`notebooks/agoraiq_heavy_jobs_colab.ipynb`: A full suite, B GovInfo corpus + demo, C reader comparison; live LLM stays in the quickstart notebook). Locally: lint and targeted tests only; full suite = GitHub CI, checked with `gh run watch` after each push; agent CLI runs set `AGORAIQ_DB_PATH` to a temp file. Rules in `AGENTS.md` §5. Ran on Colab 2026-12-06 UTC at `16b7b3e`: Job A `601 passed, 7 skipped`, exit 0; Job C ok. With `GOVINFO_API_KEY` in Colab Secrets (2026-12-06, `514f956`): A `599 passed, 7 skipped`, B fetched hearings and built the demo, C ok. `TINYFISH_API_KEY` is not in Colab Secrets. First run failed to collect 4 modules because Colab ships a stray top-level `tests` package; fixed with `tests/__init__.py`.
  9. **Optional React UI (merged, PR #41)**: `frontend/` (Vite, React 19, TS, Node 26) builds one JS + one CSS into `src/agoraiq/demo_assets/react/` (committed; CI job `frontend` fails if stale). `agora demo-site --ui react`; preview at https://alexxhchen-nu.github.io/AgoraIQ/react/. Glisse glass hero over a data-drawn canvas; vendored beUI tabs and number ticker. Vanilla stays the default. Design: `docs/designs/2026-12-06-react-ui-optional.md`. Next: Workbench views behind `agora serve --ui react`; ticket `zero-install-demo/11` (range copy).
  10. **Workbench redesign (design chosen, not built)**: grilling done (`docs/designs/2026-12-06-workbench-redesign-decisions.md`, `GLOSSARY.md`, ADRs 0001-0003). Chosen: layout C (Guided), direction S2 (ice pink #FFE5EC, deep violet #4B2E83, blue), bold sans (Inter Tight), Material-style colour roles from a source colour (`materialyoucolor` pinned to `spec_version="2021"`; the default 2025 spec gives wrong dark values), Kubai icons, own 5x5 dot-grid loader (Doticon and dot-matrix-animations have no licence: do not copy). Rules: light text on deep fills, dark text only on light fills, no text on mid-tone fills; text 7:1, edges 3:1; every colour read from roles; user-selectable colour schemes later (S3 Graphite Shade kept as a preset). Candidate files live in `.scratch/workbench-redesign/` (gitignored): `make_s2.py` builds the current S2 page. Next: write `DESIGN.md`, then the React prototype (Glisse, beUI, Bencho where they fit), then `/to-spec`, `/to-tickets`.
  11. **Study-centred React app (in progress)**: spec and 15 tickets (called "work items" in English) in `.scratch/study-ui/` (gitignored; `spec.md`, `issues/NN-*.md`). Served at `/next` beside the old Workbench; sources in `frontend/src/app/`, built into `src/agoraiq/web/static/next/` (committed; `cd frontend && npm run build`; CI diffs it).
     - **Merged**: 01 shell; 02 Studies list, create, rename, early-runs Study; 03 Study page (sticky rail, violet header block, progress ring, per-step status, floating "Up next" bar); 04 Sources (upload, built-in dataset); Studies page redesign (hero, cards with progress, side new-Study card).
     - **Open, not merged: PR #49 (05 background jobs)**: `agoraiq/jobs.py` (JobManager, worker threads, cooperative cancel, JSON state per job in the Study's `jobs` folder, interrupted jobs shown as failed after a restart), `study_jobs.py` (first job: fetch hearings, adds one source only at the very end), `web/jobs_routes.py`, UI (top-bar pill, Congress hearings option, job card with Cancel). 17 API tests pass, ruff clean, size guards pass. **The new job UI has not been looked at in a browser**: `.scratch/study-ui/check_jobs_ui.py` timed out waiting for the job card (cause unknown: could be the overloaded machine or a real UI bug). First thing to do: run `uv run --extra web python .scratch/study-ui/preview_server.py` (fake slow GovInfo calls, port 8780), open `http://127.0.0.1:8780/next`, make a Study, choose Sources > Congress hearings, type a topic and press Fetch hearings; expect a progress card with Cancel and a pill in the top bar. The same flow works through the API (job went queued, running, done in about 4 s with 8 documents).
     - **Next after 05**: 06 (web pages and Source bundles as jobs), 07 coding, 08 adjudication, 09 Twin World, 12 report; 10 and 11 (Settings) and 13 (Lab) can run in parallel. Spec: `.scratch/study-ui/spec.md`.
     - **Libraries in use**: beUI Tabs and NumberTicker; Glisse (`Glass`, `Button`); Bencho `SlideConfirm` (patched, vendored; the Report panel slide publishes nothing yet); dot-anime-react (MIT, pinned) for loading and the job pill; Kubai icons. Dot Matrix by zzzzshawn is proprietary: not used.
     - **Design record**: `DESIGN.md`, `docs/designs/2026-12-08-mobbin-references.md` (patterns taken from Mobbin, with links). Mobbin MCP is in the user MCP config (`~/.kiro/settings/mcp.json`, backup `.bak-before-mobbin`).
     - **Guards** (`scripts/check_ui_budgets.py`, tests in `tests/test_ui_guards.py`): bundle size (Workbench 400 KB gzip, about 220 now; Example study 250), EN/ZH key parity, nothing loaded from another origin.
     - **Preview with real data folders**: `AGORAIQ_DB_PATH=<tmp>.db AGORAIQ_STUDIES_DIR=<tmp>/studies uv run --extra web agora serve --port 8780 --dir <tmp>/ws`. Restart after backend changes; static files are never cached.
     - **Gotchas**: `.ring` collides with Tailwind's `ring` class (use `.ring-svg`); PowerShell `.Replace` with `\n` in single quotes writes a literal backslash-n (use a Python patch script or `str_replace`); on Windows a file being replaced cannot be read for a moment (the job manager keeps finished jobs in memory and retries); GovInfo hearing transcripts need turn lines indented by four spaces (fake data in tests too); headless Edge via Playwright hangs when the machine is overloaded (about 250 node processes, 65 of them duplicate `mcp_proxy_bundle`: the owner should restart the MCP servers); CI runners are sometimes slow (3 to 22 minutes); the `oil-ui-pro` skill and `shoot.mjs` are gone, use `.scratch/study-ui/*.py`.
- **Key Guardrails & Local Workflow**:
  - Live local server command: `.venv\Scripts\agora.exe serve --host 127.0.0.1 --port 8766` (serves `/static/*` with `Cache-Control: no-store`).
  - Live browser screenshots on Windows: pipe a `.mjs` script using `taskSpace(...)` into `ego-browser nodejs` (do not use Chrome DevTools remote debugging).
  - Hard test invariants (`tests/test_v040_workbench.py`): zero `http://` or `https://` in `index.html`; zero `url(` in `tokens.css`; only `/static/fonts/[a-z0-9-]+\.woff2` `url(...)` in the layout sheets (`static/css/*.css`); zero `innerHTML` in `app.js`/`charts.js`; exact 1:1 key parity between `I18N_EN` and `I18N_ZH`.
- **Suggested Skills**: `redesign-screen`, `impeccable`, `oil-motion-effect`, `ui-polish-pass`, `verification-before-completion`.

## 1. Completed Milestones (Picks 1–4)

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
- Workbench IRB UI: `src/agoraiq/web/static/app.js`, `static/css/studio.css`
- Studio tidy memo: `docs/designs/2026-12-01-studio-oil-pro-tidy.md`
- UI polish memo: `docs/designs/2026-12-01-workbench-ui-polish.md`
- Pick 4 wedge memo: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`
- Pick 1 name-warn memo: `docs/designs/2026-12-01-pick1-name-warn-review.md`
- Locator playbook: `docs/fieldwork-input-sources.md` §2
- Span map / name heuristics: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- Benchmarks: `docs/benchmark-results.md` §5.5
