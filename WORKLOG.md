# AgoraIQ Engineering Worklog (`WORKLOG.md`)

> Chronological engineering, design, verification, and release log maintained across AgoraIQ iterations.

---

## 2026-11-27 — `v0.1.0` Core Platform Delivery (Completed)

- **Context & Handoff**: Initialized `alexxhchen-nu/AgoraIQ` workspace, cloned and registered `obra/superpowers` skills (`brainstorming`, `writing-plans`, `test-driven-development`).
- **Task 1 (`a0cdb26`)**: Implemented `pyproject.toml`, `.gitignore`, Pydantic v2 schemas in `src/agoraiq/models.py`, and SQLite provenance storage in `src/agoraiq/storage.py` (`tests/test_models_and_storage.py`).
- **Task 2 (`bbad23f`)**: Implemented non-destructive PII redaction (`src/agoraiq/pii.py`) and dual-pass qualitative coding + Cohen's $\kappa$ IRR (`src/agoraiq/codebook.py`, `tests/test_pii_and_codebook.py`).
- **Task 3 (`6c4b379`)**: Implemented bipartite discourse network builder (`src/agoraiq/discourse.py`) and empirically grounded multi-agent twin-world simulator (`src/agoraiq/simulator.py`, `tests/test_discourse_and_simulator.py`).
- **Task 4 (`40b69a9`)**: Implemented collision-safe pipeline tools (`src/agoraiq/tools.py`), independent post-step disk verifier (`src/agoraiq/verifier.py`), and hybrid planner (`src/agoraiq/planner.py`, `tests/test_tools_verifier_planner.py`).
- **Task 5 (`0a5b40a`)**: Implemented Rich purple terminal UI (`src/agoraiq/ui.py`), 3-tier `WorkflowOrchestrator` (`src/agoraiq/orchestrator.py`), Typer CLI (`src/agoraiq/cli.py`), and bilingual `README.md` / `README.zh-CN.md`.
- **Verification**: `23/23` tests passing (`97%` total coverage across `src/agoraiq`), `ruff check src tests` clean (0 warnings), `agora demo --yes` verified end-to-end (`Macro Cohen's κ = 0.7964`, `ΔPolarization = -0.1739`), pushed to `origin/main`.

---

## 2026-11-27 — `v0.2.0` Kickoff: Hybrid Symbolic-LLM Deliberation, Interactive Explorer UI (`oil-ui`), & GitHub README Visual Redesign (`beautify-github-readme`)

- **Status**: `COMPLETED`
- **Planned Scope**:
  1. **Hybrid Symbolic-LLM Deliberation & Re-Coding Engine** ("Beyond NeurIQ"): Agents generate stance-bounded, quote-anchored deliberation turns during Baseline vs. Counterfactual simulation ticks, followed by automated post-simulation qualitative re-coding (`ΔFrame Salience`).
  2. **Interactive Single-File Explorer UI (`agora report` / `oil-ui`)**: Editorial computational social science workbench (`explorer.html` exported into `agoraiq_output/`) comparing fieldwork quotes $\rightarrow$ grounded agent profiles $\rightarrow$ side-by-side twin-world deliberation transcripts & polarization trajectories.
  3. **GitHub Homepage Redesign (`beautify-github-readme`)**: Project-native visual system, custom SVG hero/diagrams + real dashboard proof screenshot across `README.md` and `README.zh-CN.md`.

### Task 1 Completed (Milestone Symbolic-LLM Deliberation & Re-Coding)
- Bumped package version to `0.2.0` (`pyproject.toml`, `src/agoraiq/__init__.py`).
- Added `DeliberationTurn` and `DeliberationSummary` to `src/agoraiq/models.py` (with backward-compatible `deliberation` field on `SimulationComparisonResult`).
- Implemented `src/agoraiq/deliberation.py` and wired into `src/agoraiq/simulator.py` (`tests/test_deliberation.py` passing, ruff clean).
- Committed in `1079f15`.

### Task 2 Completed (Interactive Twin-World Observatory UI via `oil-ui`)
- Implemented self-contained, air-gapped single-file `src/agoraiq/report_html.py` rendering the Editorial Twin-World Observatory (`explorer.html`).
- Features: interactive SVG polarization trajectory chart with milestone stepping ($t=0, 5, 15$), side-by-side agent deliberation cards, re-coded frame salience shift bars, and verbatim quote grounding inspector with active document highlighting and "Return to agent card" anchor.
- Integrated into pipeline tool `render_replication_report_and_observatory` (`src/agoraiq/tools.py`), disk verifier `verify_step_execution` (`src/agoraiq/verifier.py`), terminal UI (`src/agoraiq/ui.py`), and CLI `agora report` (`src/agoraiq/cli.py`).
- Audited with `oil-ui` `shoot.mjs`:
  - Visual review score: **8/10** on v1, feedback addressed (adaptive SVG Y-scale, direct $\Delta$ and shock annotations, paired agent cards, subtle left-accent border replacing 4-sided boxes).
  - Multi-viewport verification (`1440x900` desktop, `390x844` mobile, and interactive stepped capture): **0 console errors, 0 horizontal overflows, 0 broken images, 0 readability hints**.
  - Lightweight UX check verified: key interaction flows from metric overview $\rightarrow$ SVG timeline $\rightarrow$ paired agent cards $\rightarrow$ verbatim qualitative grounding.
- Tests in `tests/test_report_html.py` (`2/2` passing), `ruff check src tests` clean.
- Committed in `ff8ceee`.

### Task 3 Completed (Project-Native Visual Assets & Bilingual README Redesign via `beautify-github-readme`)
- Created `LICENSE` (MIT License).
- Handcrafted project-native pure SVG hero (`assets/readme/hero.svg`) and 5-stage pipeline diagram (`assets/readme/pipeline.svg`) with dark theme compatibility and KaTeX-aligned aesthetics.
- Captured high-resolution proof screenshot of the live interactive Twin-World Observatory (`assets/readme/observatory-proof.png`).
- Fully redesigned `README.md` and `README.zh-CN.md` applying the "Proof First" principle, detailed 5-bottleneck methodological comparison table, interactive observatory breakdown, pipeline walkthrough, and complete CLI reference.
- Audited with `audit_readme.py`: **0 broken links, 0 invalid SVGs, all 3 local assets verified, all alt text present**.
- Full test suite verified: `28/28` tests passing (`97%` total coverage across `src/agoraiq`), `ruff check src tests` clean (0 warnings).

---

## 2026-11-30 — `v0.3.0` Research Platform Delivery (Completed)

- **Status**: `COMPLETED`
- **Specification**: `docs/superpowers/specs/2026-11-30-agoraiq-v030-design.md`
- **Milestones Delivered**:
  1. **M1 (Structured Ingestion, Built-In Datasets & Inductive Coding)**: Added per-row `.csv`/`.jsonl` ingestion in `pii.py`, 3 CC0-1.0 empirical CSS corpora in `datasets.py` (`municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey`), custom `load_codebook(path)`, deterministic offline + optional LLM `discover_inductive_codebook(...)` in `codebook.py`, and additive SQLite `experiment_runs` / `get_run_artifacts(...)` in `storage.py`.
  2. **M2 (Pluggable Dynamics & Structural Interventions)**: Implemented `dynamics.py` registries for 4 opinion dynamics models (`hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, `backfire_polarization`) and 4 intervention strategies (`framing_shock`, `bridge_tie_injection`, `hub_inoculation`, `norm_broadcast`) with multi-tick `duration_ticks` and `rewire_bridges` support in `simulator.py`.
  3. **M3 (Unified LLM Client, Evaluation & Factorial Ablation)**: Implemented `llm.py` (`LLMClient` with retry, caching, telemetry, and PII safety), `evaluation.py` (Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, stance MAE, exact character-span fidelity), and `ablation.py` (multi-seed, multi-topology, grounded-vs-ungrounded sweeps with 95% CI).
  4. **M4 (Upgraded 4-Tab Air-Gapped Observatory)**: Upgraded `report_html.py` into a zero-CDN, XSS-safe 4-tab `explorer.html` adding interactive SVG Discourse Belief Network & Agent Inspector, IRR Adjudication Queue with JSON export, Ablation/Evaluation Matrix tab, and client-side CSV/SVG export.
  5. **M5 (Local FastAPI Web Workbench, CLI, Pipeline & Docs Integration)**: Built `src/agoraiq/web/` (`schemas.py`, `api.py`, zero-CDN editorial `static/{index.html,styles.css,app.js}`), wired `ParameterizedWorkflowPlanner` and v0.3.0 flags across `tools.py`, `verifier.py`, `ui.py`, and `cli.py` (`agora eval`, `agora ablate`, localhost-guarded `agora serve`), and updated bilingual READMEs and design spec.

---

## 2026-11-30 — `v0.4.0` Unified Design System, Live Sandbox & IRR Adjudication Workbench (Completed)

- **Status**: `COMPLETED`
- **Specification**: `docs/superpowers/specs/2026-11-30-agoraiq-v040-ui-workbench-design.md`
- **Milestones Delivered**:
  1. **M1 (Backend IRR Adjudication & Immutable Re-Simulation)**: Added `WorkflowRunRecord.parent_run_id` and `AdjudicationDecision` in `models.py`; idempotent SQLite `workflow_runs.parent_run_id` migration and `adjudications` table in `storage.py`; deterministic `apply_adjudications(...)` in `codebook.py`; `GET/POST /api/runs/{run_id}/adjudications` (synced with `<target_dir>/agoraiq_output/adjudications.json`), `POST /api/runs/{run_id}/resimulate` (creating linked immutable child runs with strict `_resolve_no_loop` containment), additive run context, and static `/static/tokens.css` & `/static/charts.js` routes with `Cache-Control: no-store` in `web/api.py` & `web/schemas.py`.
  2. **M2 (Zero-Build Shared Design Assets & Air-Gapped Observatory)**: Extracted Warm Editorial Lab Light + Dark `tokens.css` and pure vanilla JS SVG visualization suite `charts.js` (`window.AgoraCharts`: interactive trajectory with hover tooltips/play-pause/scrub/shock shading, zoom/pan discourse network, 95% CI error-bar & heatmap ablation visuals, and theme toggle) and inlined both verbatim into `report_html.py` (`explorer.html`) with 0 external CDN URLs and 0 `innerHTML` usage.
  3. **M3 (Upgraded 5-View Local Research Workbench)**: Upgraded `src/agoraiq/web/static/{index.html,styles.css,app.js}` to consume shared `tokens.css` & `charts.js` with persistent Light/Dark theme toggle, Live Counterfactual Parameter Sandbox wired to `/api/simulate/preview`, interactive Discourse Network & Agent Inspector, persisted IRR Adjudication Queue with one-click immutable "Re-compile & Re-simulate", and Ablation/Eval & Compare Lab.
  4. **M4 (Release, E2E Verification, Tier 5 Adversarial Hardening, Proof Screenshots & Bilingual Docs)**: Bumped package and UI version strings to `0.4.0` (`pyproject.toml`, `src/agoraiq/__init__.py`, `report_html.py`, `web/static/index.html`), captured refreshed proof screenshots (`assets/readme/observatory-proof.png`, `assets/readme/workbench-proof.png`) via headless Playwright Chromium, completed Phase 2 Tier 5 white-box adversarial hardening (4 backend/API fixes in `web/schemas.py` & `web/api.py`, 8 frontend/observatory/charts fixes in `report_html.py`, `tokens.css`, `app.js`, & `charts.js`, plus 20 new Tier 5 adversarial E2E tests in `tests/e2e/test_v040_tier5_adversarial.py`), and updated `README.md`, `README.zh-CN.md`, and `WORKLOG.md`.
- **Verification**:
  - `CI=true python3 -m pytest --cov=src/agoraiq --cov-report=term-missing --cov-fail-under=90 -v`: **449/449 passed**, **95.33%** total coverage across `src/agoraiq` (4,048 statements, 189 missed; `>=90%` gate), including E2E Tiers 1–5, CLI `agora --version` / `-V`, and `importlib.metadata` version consistency (`0.4.0`).
  - `ruff check src tests`: **0 warnings** (80-col).
  - `node --check src/agoraiq/web/static/charts.js && node --check src/agoraiq/web/static/app.js`: **0 syntax errors**.
  - Headless Playwright multi-viewport Light & Dark audit (`1440×900` desktop & `390×844` mobile) on both `explorer.html` and live `agora serve` (`test_scenario_5_playwright_multi_viewport_light_dark_audit`, `test_scenario_6_v040_release_readiness_consistency`, and Tier 5 adversarial browser tests): **0 console errors, 0 uncaught page errors, 0 horizontal overflow, 0 external network requests**.

---

## 2026-11-30 — `v0.4.1` OAuth / Custom Endpoint Support & Complete Empirical Benchmarks (Experiments 1–5)

- **Status**: `COMPLETED`
- **Delivered**:
  1. **Client-Facing OAuth & Custom API Endpoints (`src/agoraiq/llm.py`)**: Added zero-static-key support for OpenAI-compatible proxies / local OAuth bridges (`AGORAIQ_API_BASE` / `OPENAI_API_BASE`, optional `AGORAIQ_OAUTH_TOKEN`, `AGORAIQ_MODEL`) and Google Cloud OAuth ADC (`GOOGLE_APPLICATION_CREDENTIALS` → Vertex AI), documented in bilingual `README.md` & `README.zh-CN.md`.
  2. **Complete Verified Benchmark Suite (`docs/benchmark-results.md`)**: Recorded verified empirical results for Experiments 1–5, including Experiment 1 (80-run grounded vs. ungrounded ablation), Experiment 2 (6-cell policy deliberation & backfire stress test), Experiment 3 (3-dataset coding accuracy & inductive discovery), Experiment 4 (human-in-the-loop IRR adjudication sensitivity), and Experiment 5 (offline vs. live LLM parity test on `municipal_ai_hearings` via `openai/google/gemini-3.1-pro-preview`: Macro F1 `0.9815`, Micro F1 `0.9796`, Cohen's $\kappa$ `0.9712`, Krippendorff's $\alpha$ `0.9714`, `100.00%` verbatim span grounding across `51` live annotations and `28` zero-fallback calls).
  3. **Release Hygiene**: Bumped version to `0.4.1` across `pyproject.toml`, `src/agoraiq/__init__.py`, `report_html.py`, `web/static/index.html`, tests, and bilingual READMEs; verified full `pytest` coverage gate (`>=90%`) and `ruff` 80-col lint check.

---

## 2026-12-01 — Dirty-Data Ingestion Hardening (HTML sanitize + custom columns)

- **Status**: `COMPLETED` on branch `cursor/dirty-data-ingestion-7e5d` (PR by parent).
- **Delivered**:
  1. **`IngestOptions` + `sanitize_markup_noise` (`src/agoraiq/pii.py`)**: Frozen
     options dataclass; stdlib-only HTML/`<script>`/`<style>` strip + entity
     decode; markup sanitize → PII redact pipeline; `.html`/`.htm` flat ingest;
     primary files never mutated; Unicode LS/PS preserved for JSONL escaping.
  2. **Custom column overrides**: case-insensitive `text_column` / `speaker_column`
     / `group_column` / `id_column` for CSV/JSONL; CLI flags on `run`/`demo`/
     `code`/`eval`/`ablate`; threaded via `tools.py` and
     `POST /api/datasets/ingest` + `POST /api/runs`.
  3. **Tests**: extended `tests/test_pii_and_codebook.py` + web ingest coverage in
     `tests/test_web_api.py`.
- **Verification**: `ruff check src tests` clean; `CI=true pytest --cov=src/agoraiq
  --cov-fail-under=90` → **444 passed**, **13 skipped**, **95.29%** coverage.
- **Still open**: optional `.pdf`/`.docx` extraction and stricter IRB name-redaction
  guidance (explicitly deferred).




---

## 2026-11-30 — pstack setup + project verification skills

- **Status**: `COMPLETED` (merged via PR `#1`).
- **Delivered**:
  1. **User pstack model rule** (`~/.cursor/rules/pstack-models.mdc`): budget `medium (high)` with Opus / Fable / Gemini Neon role mapping for poteto-mode / arena / swarm / interrogate.
  2. **`verify-agoraiq` skill**: isolated `agora serve` control helper, feature map for CLI demo / Studio / twin-world sandbox / IRR resimulate / theme toggle; end-to-end proof retained under `.cursor/skills/verify-agoraiq/proofs/`.
  3. **`verify-twin-world-invariants` skill**: Hypothesis checks for twin-world t=0 identity, opinion/polarization bounds, and seed determinism on real `simulator.py` / `dynamics.py`; fault-injection of `_clamp_opinion` confirmed FAIL then restore PASS.
  4. **Hygiene**: ignore `.hypothesis/` in `.gitignore`.

---

## 2026-11-30 — README dirty-data docs + rich-doc/IRB plan

- **Status**: `COMPLETED` on `cursor/readme-dirty-data-and-pdf-plan-7e5d`.
- **Delivered**:
  1. Bilingual README notes for `.html`/`.htm` ingest and
     `--text-column` / `--speaker-column` / `--group-column` / `--id-column`.
  2. Multi-PR plan
     `docs/superpowers/plans/2026-11-30-agoraiq-rich-doc-irb-plan.md`
     (optional `[docs]` extras → ingest wire-up → opt-in IRB name warnings).
  3. Rebased verification-skills PR `#1` onto main after dirty-data `#2`.

---

## 2026-11-30 — Rich-doc ingest + IRB warn-names (PR-B/C/D)

- **Status**: `IN PROGRESS` (PRs `#4`/`#5` open + green; PR-D branch ready).
- **Delivered**:
  1. **PR-B**: optional `[docs]` extras (`pypdf`, `python-docx`) + `docs_extract.py`.
  2. **PR-C**: `.pdf`/`.docx` wired into `ingest_and_redact_corpus`.
  3. **PR-D**: opt-in `--warn-names` / `IngestOptions.warn_names` emits
     `irb_warnings.person_name_like` without rewriting sanitized text; CLI + API
     schemas; bilingual README; Workbench checkbox deferred.
- **Verification**: local `ruff` clean; `CI=true pytest --cov-fail-under=90` →
  **455 passed**, **13 skipped**, **~95%** coverage; live
  `agora code --warn-names --offline` shows warning counts.

---

## 2026-11-30 — v0.5.0 rich-doc ingest, IRB warn-names, Workbench checkbox

- **Status**: `IN PROGRESS` (release cut on `cursor/warn-names-workbench-7e5d`).
- **Delivered**:
  1. Merged PR stack `#4`/`#5`/`#7`: optional `[docs]`, PDF/DOCX ingest, CLI/API `--warn-names`.
  2. Spot-check: PDF+DOCX+TXT fixture; denylist OK; sanitized text unchanged under warn toggle.
  3. Workbench Studio checkbox `#run-warn-names` → `warn_names` on `/api/runs`; verify skill recipe update.
  4. Version bump to `0.5.0`; follow-up plan for OCR + stricter name policy.

---

## 2026-11-30 — Optional Indra OCR for scanned PDFs (PR-E)

- **Status**: `IN PROGRESS` on `cursor/ocr-docs-extra-7e5d`.
- **Delivered**:
  1. `pyproject.toml` extra `[docs-ocr]` (`indra-ocr` + docs deps).
  2. `docs_extract.extract_text_from_pdf` text-layer first, Indra OCR fallback.
  3. Scan fixture `tests/fixtures/minimal_scan.pdf`; bilingual README notes.

---

## 2026-11-30 — Richer IRB name warnings (PR-F direction 1)

- **Status**: `IN PROGRESS` on `cursor/stricter-name-warnings-7e5d`.
- **Delivered**: expanded honorifics/denylist + `J. Last` pattern; ingest
  `irb_warnings.samples` / `by_doc`; CLI/API/Workbench status surfacing;
  still warn-only (no text rewrite).

---

## 2026-11-30 — v0.5.1 cut + IRB name candidates export

- **Status**: `IN PROGRESS` on `cursor/v051-and-name-export-7e5d`.
- **Delivered**:
  1. Version bump to `0.5.1`.
  2. `--warn-names` writes `irb_name_candidates.jsonl` (doc_id + sample rows)
     via tools/CLI; sanitized text still untouched; `--redact-names` deferred.

---

## 2026-11-30 — Opt-in `--redact-names` (PR-F direction 3)

- **Status**: `COMPLETED` (merged `#12`).
- **Delivered**:
  1. `IngestOptions.redact_names` (default off) + `redact_person_names` /
     `_apply_name_policy` after PII; warn samples collected before rewrite.
  2. CLI `--redact-names`, API/schemas, Workbench `#run-redact-names`.
  3. Bilingual README FP warning; plan F-dir3 checked off.
- **Verification**: `ruff` clean; `node --check` on static JS; `CI=true pytest
  --cov-fail-under=90` → **462 passed**, **13 skipped**, **~94%** coverage.

---

## 2026-11-30 — v0.5.2 cut + Workbench OCR fallback badge

- **Status**: `COMPLETED` (merged `#13`; GitHub Release `v0.5.2` published).
- **Delivered**:
  1. Version bump to `0.5.2` (pyproject, package, README, Workbench, tests).
  2. `extract_pdf_with_meta` / `extract_method` / `ocr_fallback` on ingest;
     Workbench `#ocr-badge` when Indra OCR was used.
- **Verification**: `ruff` clean; `CI=true pytest --cov-fail-under=90` →
  **463 passed**, **13 skipped**, **~94%** coverage.

---

## 2026-11-30 — Spot-check redact-names + next-theme plan

- **Status**: `COMPLETED` (merged `#14`).
- **Spot-check** (`/tmp/agoraiq_spot_redact`):
  1. `--warn-names` alone: samples include `Jordan Lee` / `Dr. Ada Lovelace`;
     text unchanged.
  2. `--warn-names --redact-names`: samples preserved; text uses
     `[REDACTED_NAME]`; email/phone still redacted; candidates JSONL written.
  3. CLI `agora code --warn-names --redact-names --offline` verified corpus.
- **Next**: draft plan
  `docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md`
  (themes A–D; suggested default B).

---

## 2026-11-30 — Workbench IRB surface (theme B)

- **Status**: `COMPLETED` (merged `#15` → `main` @ `f438c98`).
- **Delivered**:
  1. Ingest writes `irb_ingest_meta.json`; API attaches `irb_warnings` /
     `irb_flags`; candidates download endpoint.
  2. Studio `#irb-panel-host` + ledger Flags chips; verify skill recipe update.
- **Verification**: `ruff` / `node --check` clean; `CI=true pytest
  --cov-fail-under=90` → **464 passed**, **13 skipped**, **~95%** coverage;
  GitHub CI Lint + Test 3.12/3.13 green.

---

## 2026-12-01 — Span grounding under `--redact-names` (theme A)

- **Status**: `COMPLETED` (merged `#17` → `main` @ `948da3b`).
- **Delivered**:
  1. `redact_person_names_with_map` + `project_span_through_name_map`.
  2. Ingest/`tools` write `irb_name_span_map.jsonl`; meta path recorded.
  3. `_llm_code_document` prompt: `[REDACTED_NAME]` verbatim grounding.
  4. Tests: map round-trip, ingest artifact, dual-pass fidelity under redact.
- **Verification**: `ruff` clean; `CI=true pytest --cov-fail-under=90` →
  **468 passed**, **13 skipped**, **~94%** coverage.

---

## 2026-12-01 — Dirty-corpus quality signals (theme C)

- **Status**: `COMPLETED` (merged `#18` → `main` @ `3cc7d6b`).
- **Delivered**:
  1. `quality.py`: empty/near-empty, mojibake, replacement chars,
     low-alpha, OCR/short text-layer signals (warn-only).
  2. Ingest attaches `quality_signals` + `corpus_quality`; tools/meta/
     API/Workbench `QUALITY` chip.
  3. `PdfExtractResult.text_layer_chars` for OCR telemetry.
- **Verification**: `ruff` / `node --check` clean; `CI=true pytest
  --cov-fail-under=90` → **473 passed**, **13 skipped**, **~94%** coverage.

---

## 2026-12-01 — Offline eval refresh / live parity note (theme D)

- **Status**: `COMPLETED` (merged `#19` → `main` @ `631d8d7`).
- **Delivered**:
  1. Re-ran Exp 5 offline + Exp 3 offline on three CC0 corpora at `v0.5.2`
     — metrics unchanged (all `1.0000` F1/κ/span).
  2. Confirmed `--warn-names --redact-names` offline Exp 5 still perfect.
  3. Documented §5.5 refresh; live re-run deferred (no credentials).
  4. Added `test_exp5_offline_parity_lock_municipal_ai_hearings`.
- **Verification**: local `agora eval --offline` scratch runs; `ruff` clean;
  `CI=true pytest --cov-fail-under=90` → **474 passed**, **13 skipped**,
  **~94%** coverage.
- **Themes A–D**: all merged; post-OCR plan closed.

---

## 2026-12-01 — Plain-language README / handoff for fieldwork track

- **Status**: `COMPLETED` (merged `#21` → `main` @ `826c7bd`).
- **Delivered**: bilingual README section explaining *why* the v0.5.x
  fieldwork/privacy work exists, what users gain, and suggested next steps;
  HANDOVER rewritten in operator-facing language.
- **Note**: no product code changes.

---

## 2026-12-01 — Handoff lists next picks 1–4

- **Status**: `COMPLETED` (merged `#22` → `main` @ `af6f2da`).
- **Delivered**: `HANDOVER.md` §1 is an operator pick table (**1** name
  review, **2** PDF/OCR smoke, **3** live eval, **4** new theme); README /
  plan cross-links use the same numbering.
- **Note**: docs-only; waiting on operator reply `1`/`2`/`3`/`4`.

---

## 2026-12-01 — Fieldwork input sources (gov / OpenAlex / Firecrawl)

- **Status**: `COMPLETED` (merged `#24` → `main` @ `78a5283`).
- **Delivered**: new `docs/fieldwork-input-sources.md`; bilingual README
  section; HANDOVER link under pick **2**.
- **Note**: docs-only — clarifies OpenAlex = scholarly graph, Firecrawl =
  fetch tool, open-gov portals = primary PDF mines. Still waiting on
  operator reply `1`/`2`/`3`/`4`.

---

## 2026-12-01 — Skill stack order under poteto (gstack / Superpowers / Impeccable)

- **Status**: `COMPLETED` (merged `#26` → `main` @ `8e3c488`).
- **Delivered**: `AGENTS.md` §4 encodes phase order under `/poteto-mode`:
  **gstack** (plan / review / ship) → **Superpowers** (implement) →
  **Impeccable** (UI craft only). HANDOVER points maintainers at §4.
- **Note**: docs-only. Chose AGENTS.md over a new skill because
  `writing-skills` routes project conventions to the instructions file.

---

## 2026-12-01 — Fieldwork source locators (gstack office-hours)

- **Status**: `COMPLETED` (merged `#27` → `main` @ `8d7e881`).
- **Delivered**: design memo
  `docs/designs/2026-12-01-fieldwork-source-locators.md`; locator playbook
  in `docs/fieldwork-input-sources.md` §2 (fixtures → Legistar Agenda Packet
  → GovInfo `pdfLink` → Regulations.gov API → OpenAlex OA → Firecrawl).
- **Note**: docs-only. Landscape via Firecrawl web search.

---

## 2026-12-01 — Pick 2 mixed PDF / OCR smoke (locator-built)

- **Status**: `COMPLETED` (merged `#28` → `main` @ `cdb78c4`; handoff
  pointer `#29` @ `cb67aef`).
- **Corpus**: fixtures + SF Legistar gateway board packets + Milwaukee
  Housing Authority / Zoning committee agendas (Legistar Web API
  `EventAgendaFile` URLs). Scratch dir only — not committed.
- **Run**: `agora code --dir /tmp/smoke_pdfs --offline --inductive` with
  `[docs]` + `[docs-ocr]`. 6 SHA-256 records; macro κ≈0.822.
- **Signals**: MKE agendas `pdf_text`; SF packets + fixtures `pdf_ocr` with
  `ocr_fallback`; tiny fixtures also `near_empty` warn. Originals unchanged.

---

## 2026-12-01 — Pick 1 name-warn review (open-gov)

- **Status**: `COMPLETED` (merged `#30` → `main` @ `005f47b`).
- **Run**: locator open-gov folder + `--warn-names` (no `--redact-names`);
  control `municipal_ai_hearings` → 0 hits.
- **Finding**: 200 name-like warnings; many FPs (`O. Box`, `Committee Item`,
  `Live Stream`) plus public-official names; dry redact would rewrite ~80
  spans on one agenda and drop useful `Chair` context.
- **Decision**: open-gov → warn-only; keep redact off unless IRB-private
  corpus after sample review. Memo
  `docs/designs/2026-12-01-pick1-name-warn-review.md`.

---

## 2026-12-01 — Pick 4 Workbench wedge: IRB by-doc expand

- **Status**: `COMPLETED` (merged `#32` → `main` @ `591d3ed`).
- **Delivered**: Studio IRB panel renders `irb_warnings.by_doc` as native
  `<details>`/`<summary>` rows with per-document sample lists (`app.js` +
  `styles.css`); regression test
  `test_workbench_irb_panel_expands_samples_by_document`.
- **Memo**: `docs/designs/2026-12-01-workbench-irb-by-doc-expand.md`.
- **Note**: narrow UI wedge only — no Workbench redesign. Next: **3** or
  another **4** theme one-liner.

---

## 2026-12-01 — Workbench UI polish (Impeccable Operate)

- **Status**: `COMPLETED` (merged `#34` → `main` @ `3dea2e0`).
- **Skill**: Impeccable `polish` on Studio ledger / IRB (preserve incumbent
  tokens; no redesign).
- **Delivered**:
  - FLAGS cell paints **active-only** chips (`WARN`/`REDACT`/`OCR`/`NAMES`/
    `QUALITY`); empty → em dash.
  - Ledger export formats collapse into `<details class="export-menu">`
    (inline expand under Inspect / Network / Adjudicate).
  - IRB panel skips flat corpus “Sample spans” when `by_doc` is present.
- **Verify**: `ruff` clean; `489` pytest / **94.47%** cov; `node --check
  app.js`; live preview checks + artifacts
  `workbench-ui-polish-*.webp`; CI `#34` green.
- **Memo**: `docs/designs/2026-12-01-workbench-ui-polish.md`.
- **Note**: pre-existing detector side-tab borders elsewhere left untouched;
  offer `/impeccable init` as optional follow-up. Next: **3** or another
  **4** theme one-liner.

---

## 2026-12-01 — Studio tidy (Oil UI Pro + Uizze)

- **Status**: `COMPLETED` (merged `#39` → `main` @ `b2711a4`).
- **Intent**: tidy Studio only. Warm Editorial Lab tokens stay.
- **Reference**: Uizze closest screens were yr.no’s forecast table and
  Appwrite’s member table (one identity row, one primary action, table
  first when data exists). No direct research-workbench match.
- **Delivered**: compact top bar (name, version, active run, theme);
  workspace / LLM / run count on the ledger; one title per card on all
  five views; pipeline button on its own row with name toggles below;
  setup open and first when there are no runs, ledger + IRB first and
  setup collapsed after the first run; narrow screens pin the run
  action. Method menus show readable names and keep method ids as
  values. Adjudication has one filled button; re-simulate is outline
  and says it writes a new child run. Showcase posters were not copied.
- **Verify**: `ruff` clean; `469 passed / 20 skipped`, coverage
  **93.81%**; `node --check app.js`; live `agora serve` screenshots at
  1440×900 and 390×844, empty and after one offline run. Independent
  visual review found no task blocker. Pre-existing 13.5px inputs and
  10px flag chips left as-is.
- **Memo**: `docs/designs/2026-12-01-studio-oil-pro-tidy.md`.
- **CI**: `#39` green. The mobile overflow test checks method ids on
  the controls and readable names on the preview cards.
- **Still open**: Observatory, Lab, and Adjudication menus clip the
  dataset id and method names. Then 13.5px inputs and 10px flag chips.
  Next edit branches from `main`.

---

## 2026-12-01 — Handoff pointer after Studio tidy

- **Status**: `IN PR` (`cursor/handoff-after-studio-8454`).
- **Delivered**: `HANDOVER.md` points at `main` @ `b2711a4`. Active
  track stays the Oil Pro Studio UI. Picks **3** and **4** wait.
- **Note**: docs-only.

---

## 2026-12-01 — README sync after Workbench UI polish

- **Status**: `COMPLETED` (merged `#36` → `main` @ `9bd50b1`; handoff
  `#37` → `main` @ `095591b`).
- **Delivered**: Bilingual `README.md` / `README.zh-CN.md` — Studio
  active-only FLAGS + Export menu + by-doc IRB cues; plain-language next
  steps mark picks **1**/**2** done and point **4** at shipped `#32`/`#34`.
- **Note**: docs-only. Handoff pointer refreshed to `main` @ `095591b`.
  Next: **3** or another **4** theme one-liner.

---

## 2026-12-01 — Waldenburg Grotesk Visual System, Bilingual EN/ZH Toggle & Clipping Fixes

- **Status**: `COMPLETED` (committed locally on `main`; ready to push).
- **Delivered**:
  - Updated `src/agoraiq/web/static/tokens.css` to the Waldenburg / Inter Tight
    Monochrome Grotesk palette (`#1C1917` obsidian, `#FCFCFC` surface/ink,
    `#EFECE6`/`#E0DED4` warm stone, `#0B0F15` dark anchor) with zero external
    CDN URLs.
  - Fixed dropdown clipping across Observatory, Lab, and Adjudication in
    `src/agoraiq/web/static/styles.css` & `index.html`, prevented `CC0-1.0`
    wrapping in the Datasets table, raised mobile inputs to `16px` and
    `.flag-chip` to `11.5px`, and removed redundant nested borders inside
    `.card-box`.
  - Added a localStorage-persisted, zero-`innerHTML` EN / Simplified Chinese
    toggle (`#lang-toggle`) in `src/agoraiq/web/static/index.html` & `app.js`
    with `oil-tone` copy polish across both languages and synchronized theme
    button labels.
- **Verify**: `ruff check src tests` clean (0 warnings), `node --check` on
  `charts.js` and `app.js` clean, `tests/test_v040_workbench.py` passing, and
  headless `shoot.mjs` audit across `1440×900` and `390×844` (Light & Dark,
  EN & ZH) reporting 0 console errors, 0 horizontal overflow, and 0 readability
  warnings.

---

## 2026-12-01 — Left-Sidebar Workbench Shell, Piqo 1px KPI Strip & Editorial Copy Polish

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Refactored `src/agoraiq/web/static/index.html` and `styles.css` into a
    Metryo/Linear-inspired sticky left-sidebar shell (`244px` rail + `1480px`
    wide canvas, collapsing cleanly on `<=900px` viewports).
  - Updated `src/agoraiq/web/static/tokens.css` with Piqo-inspired unified
    1px-divided `.eval-kpis` strips (`:empty` hidden) and underline tab styling
    for air-gapped `explorer.html`.
  - Tightened idle helper/status text across `index.html` and `app.js` (EN &
    ZH) into concise cues with full explanations preserved in native `title`
    tooltips.
- **Verify**: `node --check` on `charts.js` & `app.js` clean, `ruff check src
  tests` clean, `tests/test_v040_workbench.py` passing (`6 passed, 4 skipped`),
  and 4-viewport `shoot.mjs` audit reporting 0 console errors and 0 horizontal
  overflow.

---

## 2026-12-01 — Spring Motion Tokens, Press Feedback & Reduced-Motion Guard (`oil-motion-effect`)

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Added `spring.mjs`-generated motion tokens (`--spring-snap`,
    `--spring-glide`, `--ease-out`, `--ease-exit`) to
    `src/agoraiq/web/static/tokens.css` and replaced default `ease` curves.
  - Added `:active { transform: scale(0.97); }` spring press feedback across
    primary buttons, sidebar tabs, theme/language toggles, and small actions,
    plus GPU-only `transform`/`opacity` reveals for active panels and `<details>`
    disclosures in `src/agoraiq/web/static/styles.css`.
  - Added `@media (prefers-reduced-motion: reduce)` removing all transform
    animations while preserving a light fade.
- **Verify**: `motion_check.mjs --audit` passed with `0` errors on both
  `1440×900` desktop and `390×844` mobile, `ruff check src tests` clean, and
  `tests/test_v040_workbench.py` passing (`6 passed, 4 skipped`).


---

## 2026-12-01 — Workbench UI Hygiene Fix Pass (Plan A)

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Restored keyboard `:focus-visible` outline on `.export-menu-item` in
    `src/agoraiq/web/static/styles.css`.
  - Converted `.agent-card` roster items in `src/agoraiq/web/static/app.js`
    from `<div role="button" tabindex="0">` to native `<button type="button">`
    with matching card button styling and `0.97` active press feedback in
    `styles.css`.
  - Removed mobile `<=520px` fixed `.run-actions` overlay and dead legacy
    `.wrap` / `.tabs` / `button.tab-btn` rules in `styles.css`, aligned
    `button.ms-btn` and `button.pill-btn` in `tokens.css` to `--ease-out` and
    `--spring-snap`, and removed orphaned `#topbar-kappa-label` /
    `#topbar-delta-label` queries from `updateTopbarActiveRun` in `app.js`.
  - Added regression test `test_workbench_a11y_mobile_and_dead_hook_hygiene`
    in `tests/test_v040_workbench.py`.
- **Verify**: `node --check` on `charts.js` & `app.js` clean, `ruff check src
  tests` clean (`0` warnings), `tests/test_v040_workbench.py` (`7 passed, 4
  skipped`), and `tests/test_report_html.py` passing.


---

## 2026-12-01 — Full Dynamic EN/ZH Bilingual Workbench Support

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Added `currentLang()`, `t(key, vars)`, and `rerenderActiveViews()` in
    `src/agoraiq/web/static/app.js` with 1:1 EN/ZH dictionary parity across
    all 5 views (Datasets table & preview, Runs ledger & action buttons, IRB
    ingest summary, Twin-World KPIs & deliberation cards, Discourse Network &
    inspector metrics, IRR Adjudication cards & decision buttons, and Lab
    eval/ablation/compare tables).
  - Updated `methodLabel(id)` to resolve via `t("opt_" + id)` and preserved
    selected dataset + unsaved adjudication drafts across live language toggles.
  - Added regression test `test_workbench_dynamic_bilingual_i18n_coverage` in
    `tests/test_v040_workbench.py` enforcing 1:1 EN/ZH key parity.
- **Verify**: `node --check src/agoraiq/web/static/app.js` clean, `ruff check
  src tests` clean (`0` warnings), `tests/test_v040_workbench.py` (`8 passed,
  4 skipped`).


---

## 2026-12-01 — `v0.5.3` Release Preparation & Refreshed Proof Screenshots

- **Status**: `COMPLETED` (tagged `v0.5.3` and pushed to `origin/main`).
- **Delivered**:
  - Bumped version strings to `0.5.3` across `pyproject.toml`,
    `src/agoraiq/__init__.py`, `src/agoraiq/report_html.py`,
    `src/agoraiq/web/static/{index.html,tokens.css}`, `README.md`,
    `README.zh-CN.md`, and release-consistency tests.
  - Refreshed `assets/readme/workbench-proof.png` (new `244px` left-sidebar
    shell, Waldenburg Monochrome Grotesk tokens, neutral workspace path) and
    `assets/readme/observatory-proof.png` (`v0.5.3` air-gapped Observatory
    with Waldenburg tokens) via headless Chromium/Edge at `1440×900`.
  - Fixed Windows `WinError 206` command-line length failure in
    `tests/test_v040_observatory.py::test_report_html_explorer_boot_survives_nan_infinity_polarization`
    by executing `boot.js` from `tmp_path`.
- **Verify**: `ruff check src tests` clean (`0` warnings), `node --check` on
  `charts.js` & `app.js` clean, full `CI=true pytest --cov=src/agoraiq
  --cov-fail-under=90` passing (`471 passed, 20 skipped`, **93.81%** total
  coverage).


---

## 2026-12-02 — Archify Architecture Visualization & Full Complexity/Coupling Refactoring Swarm

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Generated Graphify codebase knowledge graph & call-flow views and Archify code-backed architecture diagram + Code Analysis workbench; added `graphify-out/` and `.archify/` to `.gitignore` (`2d75753`).
  - Decomposed top >50 complexity hotspots (`evaluate_coding` in `evaluation.py` `2630904`, `verify_step_execution` in `verifier.py` `fef558f`, `execute_step_action` in `tools.py` `965c6be`).
  - Executed parallel 5-author + verifier Swarm to clear all remaining Archify complexity and concentration findings across `src/agoraiq/`:
    - `c99bc0e`: decomposed 6 hotspots in `src/agoraiq/codebook.py` (all functions CC `< 15`, nesting `< 5`).
    - `65c6cd7`: decomposed 5 hotspots in `src/agoraiq/pii.py` and `src/agoraiq/quality.py` (preserving raw-file read-only IRB invariants).
    - `000f7e7`: decomposed 5 hotspots in `simulator.py`, `deliberation.py`, `dynamics.py`, and `ablation.py` (preserving exact RNG determinism).
    - `4e76125`: split `src/agoraiq/web/api.py` (`1579 -> 756` lines) into `web/artifacts.py` and `web/runs.py`.
    - `6da7716`: split static HTML/CSS templates out of `src/agoraiq/report_html.py` (`-> 1216` lines) into `report_html_template.py`, and cleared remaining hotspots in `llm.py`, `tools.py`, and `evaluation.py` (preserving zero-CDN & zero-`innerHTML` invariants).
- **Verify**: `ruff check src tests` clean (`0` warnings), `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` passing (`471 passed, 20 skipped`, **94.09%** statement coverage), Archify Code Analysis reduced from `28` findings (`16` warnings) to `0` errors and `0` warnings across `src/agoraiq/` (only 1 info note in `.cursor/skills/verify-twin-world-invariants/check_invariants.py`).


---

## 2026-12-02 — Pick 3: `v0.5.3` Live Exp 5 Parity Re-Measure (Colab Built-In Gemini)

- **Status**: `COMPLETED` (pushed to `origin/main`).
- **Delivered**:
  - Re-ran Experiment 5 (`municipal_ai_hearings`) live on `v0.5.3` via Google
    Colab Web UI built-in `google.colab.ai` bridge
    (`openai/google/gemini-3.1-pro-preview`, zero static API keys):
    - **Offline baseline**: Macro F1 `1.0000`, Cohen's $\kappa$ `1.0000`, Span Grounding `100.00%`.
    - **Live LLM**: Macro F1 **`1.0000`** (up from `0.9815`), Micro F1 **`1.0000`** (up from `0.9796`), Cohen's $\kappa$ **`1.0000`** (up from `0.9712`), Span Grounding **`100.00%`**, `28` calls, estimated cost `$0.005210`.
  - Recorded §5.6 in `docs/benchmark-results.md` and marked Pick 3 done in `HANDOVER.md`.

---

## 2026-12-02 — Native Bilingual 52s Workflow Walkthrough Videos in `README.md` & `README.zh-CN.md`

- **Status**: `COMPLETED`
- **Deliverables**:
  - Built and rendered silent 1080p 30fps H.264 bilingual workflow walkthrough videos (EN `9.4 MB`, ZH `9.1 MB`, 52.07s) in Remotion combining `video-shotcraft`, `remotion-best-practices`, `apple-launch-film` choreography, and `/oil-tone` copy converged 1:1 to the README Scholarly Violet (`#6D28D9`) / Warm Amber (`#B45309`) / Warm Ivory (`#FAF9F6`) palette.
  - Uploaded both MP4s to GitHub `user-attachments/assets` via `ego-browser` (keeping zero binary MP4s in git history) and embedded them natively into `README.md` and `README.zh-CN.md`.
  - Recorded Pick 4 planned next theme (one-click public URL / OpenAlex / GovInfo / Legistar fetch into a local read-only study folder from Workbench) in `HANDOVER.md`.

---

## 2026-12-02 — Pick 4 Completed: Customizable Source Bundles, BYO Local API Keys & Safe Snapshot Fetch

- **Status**: `COMPLETED`
- **Deliverables**:
  - Authored design doc `docs/designs/2026-12-02-pick4-source-bundles.md` (Snapshot-on-Activate reproducibility, zero-secret-leak boundary, DNS-level SSRF protection).
  - Implemented `src/agoraiq/sources.py` via TDD (`tests/test_sources.py`): 4 adapters (`direct_url`, `openalex`, `govinfo`, `custom_json`), 3 built-in starter bundles, user-defined custom bundle CRUD in `~/.agoraiq/source_bundles/`, isolated local secrets in `~/.agoraiq/secrets.local.json`, DNS + redirect SSRF guard, 25 MB streaming cap, read-only primary file output, and SHA-256 `source_manifest.json`.
  - Implemented `src/agoraiq/web/sources_routes.py` (`tests/test_sources_api.py`), wired into `src/agoraiq/web/api.py`, and added the collapsible bilingual Source Bundles panel in `src/agoraiq/web/static/index.html` & `app.js` (zero `innerHTML`, zero external URLs, 1:1 EN/ZH key parity).
  - Submitted AgoraIQ v0.5.3 walkthrough video to `Vincentwei1021/video-shotcraft` showcase (`issues/173`).
- **Verification**: `ruff check src tests` 0 warnings, `node --check` 0 errors, `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` = `486 passed, 20 skipped` (`93.21%` coverage).


---

## 2026-12-02 — Studio A+C Hybrid Layout Redesign & Self-Hosted 2-Font Typography

- **Status**: `COMPLETED` (first pass pushed; further Workbench UI/UX polish planned)
- **Deliverables**:
  - Bundled 5 SIL OFL 1.1 `.woff2` font files in `src/agoraiq/web/static/fonts/` (`Instrument Serif` 400 regular/italic + `Inter Tight` 400/600/700) served via allowlisted `/static/fonts/{filename}` route in `src/agoraiq/web/api.py`, wired via `@font-face` in `src/agoraiq/web/static/styles.css` while keeping `src/agoraiq/web/static/tokens.css` 100% `url()`-free for standalone `report_html.py` exports.
  - Applied the user-selected Mobbin-informed A+C Hybrid Studio layout in `src/agoraiq/web/static/{index.html,styles.css,app.js}`: always-visible 3-card Source Bundle Templates shelf at top (with custom bundle & local API key form collapsed beneath it) and 60/40 split Provenance Ledger (clickable 6-column single-line rows) + sticky Selected Run Inspector (KPI cards, Inspect/Network/Adjudicate/Export actions, and IRB warnings panel).
  - Updated `tests/test_v040_workbench.py` to enforce strict `/static/fonts/[a-z0-9-]+\.woff2` allowlist validation and 200/404 font route checks.
- **Verification**: `ruff check src tests` 0 warnings, `node --check` 0 errors, `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` = `486 passed, 20 skipped` (`93.17%` coverage), live `ego-browser` visual & click-to-inspect verification passed with 0 horizontal overflow.

---

## 2026-12-02 — Workbench Views 2–5 Editorial Alignment & Studio UX Polish Pass

- **Status**: `COMPLETED` (verified locally across all 5 views; awaiting operator preview before commit/release)
- **Deliverables**:
  - **Views 2–5 Editorial Alignment (`index.html`, `styles.css`, `app.js`)**:
    - Removed `.main-canvas .panel-title` specificity override and eliminated synthetic `font-weight: 700` faux-bolding on `Instrument Serif` (`400`-only `.woff2`); preserved lowercase Greek `κ` / `α` across KPI cards and numeric table headers.
    - Redesigned View 2 (`Twin-World & Sandbox`) with a compact 2-tier Parameter Deck, semantic teal/terracotta `ΔPolarization` highlights, `#preview-source-chip`, and a 60/40 `observatory-evidence-grid` (`Paired Deliberation Cards` + sticky `ΔFrame Salience`).
    - Upgraded View 3 (`Discourse Network`) with a sticky hairline-divided `#agent-inspector` (`23px` `Instrument Serif`, 2×2 metric grid, `Persona`/`Doc` chips, italic serif quotes) and `#roster-count-badge` + semantic `.stance-pill` roster cards.
    - Upgraded View 4 (`IRR Adjudication`) with `#adj-filter-bar` (`All`, `Disagreements`, `Pending`, `Saved`), `#adj-draft-badge`, inline `.resim-strip`, and manuscript-style `.adj-card` (`16.5px` `Instrument Serif` context + 1px-divided `CODER A | CODER B` grid).
    - Upgraded View 5 (`Ablation, Eval & Compare`) with `.lab-control-bar`, F1 mini-progress bars in `#eval-percode-host`, semantic delta tones, and non-overflowing 6-column ablation summary rows.
  - **Studio & Runner UX Polish (`index.html`, `styles.css`, `app.js`)**:
    - Refined `.bundle-shelf` to flush top/bottom hairlines with localized EN/ZH starter bundle titles/descriptions, active snapshot state, inline `#custom-bundle-status`, and `#fetched-dir-banner` quick-open action.
    - Added `#ledger-filter-bar` (`All`, `Lineage`, `Flagged`) + `#ledger-search`, stacked `.lineage-badge` beneath `button.ledger-id-btn` (fitting all 6 ledger columns with zero horizontal clipping), fixed vertical `WARN` wrapping on `.flag-chip`, converted `.run-inspector-kpis` to flush hairlines, and made `Study setup` full-width with live `#setup-corpus-pill` and `#run-fetched-notice`.
    - Added `test_workbench_five_view_editorial_hierarchy_and_studio_controls` in `tests/test_v040_workbench.py` while keeping 1:1 `I18N_EN`/`I18N_ZH` parity, zero `innerHTML`, and zero external URLs.
- **Verification**: `ruff check src tests` 0 warnings, `node --check` 0 errors, `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` = `487 passed, 20 skipped` (`93.17%` coverage), and `20/20` headless Chromium desktop (`1440×900`) & mobile (`390×844`) Light/Dark/EN/ZH visual audits passed with `0` console errors, `0` horizontal overflow, and `0` contrast/smallText/inputZoom issues.

---

## 2026-12-02 — Dedicated Dark-Mode-Only Workbench & `/ui-polish-pass`

- **Status**: `COMPLETED` (verified locally across all 5 views + full test suite; ready for commit & release prep)
- **Deliverables**:
  - Locked the Workbench (`index.html`, `styles.css`, `app.js`) exclusively to a calibrated Warm Obsidian dark palette (`--bg: #141210`, `--surface: #1B1816`, `--surface-elev: #23201D`, recessed `--well-bg: #171513`, `#F7F5F0` ink) and removed `#theme-toggle`, while preserving `tokens.css` & `charts.js` light/dark support for standalone `report_html.py` HTML exports.
  - Executed the 7-step `/ui-polish-pass`: concentric `12px` card radii with subtle inner top highlight, recessed dark wells for inputs/charts/manuscript quotes, flush top/bottom hairlines across `.eval-kpis` & `.inspector-metrics` (eliminating nested 4-sided boxes), `padding-right: 28px; text-overflow: ellipsis` on `<select>` dropdowns, distinct `Linked Edges` / `关联边` inspector sublabel, teal-accented active `.agent-card`, `text-wrap: balance/pretty`, and symmetric `Refresh | 中文` sidebar footer actions.
  - Updated Workbench dark-only assertions across `tests/test_v040_workbench.py`, `tests/test_v040_backend.py`, `tests/test_web_api.py`, `tests/e2e/test_v040_tier1_features.py`, `tests/e2e/test_v040_tier4_scenarios.py`, and `tests/e2e/test_v040_tier5_adversarial.py`.
- **Verification**: `ruff check src tests` 0 warnings, `node --check` 0 errors, `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` = `487 passed, 20 skipped` (`93.17%` coverage), `12/12` dark-only desktop/mobile EN/ZH `shoot.mjs` audits clean (`ISSUES=[]`), and live `ego-browser` preview refreshed on `http://127.0.0.1:8766/`.

---

## 2026-12-02 — `v0.6.0` Release Prep: Refreshed `workbench-proof.png` & Bilingual README Sync

- **Status**: `COMPLETED`
- **Deliverables**:
  - Bumped package, static Workbench badge, HTML report fallback, and version contract tests from `0.5.3` to `0.6.0` (`pyproject.toml`, `src/agoraiq/__init__.py`, `report_html.py`, `sources.py`, `index.html`, `tokens.css`, `tests/`).
  - Rendered fresh zero-PII `1440×900` Warm Obsidian Dark-Mode `assets/readme/workbench-proof.png` showcasing `AgoraIQ v0.6.0`, the 3-column Source Bundle Templates shelf, 6-column Provenance Ledger with parent/child lineage + active `WARN` flag, and Selected Run Inspector.
  - Synchronized `README.md` and `README.zh-CN.md` 1:1 for `v0.6.0` (Surface B Warm Obsidian Dark-Mode-Only editorial SPA, Source Bundle Templates & BYO local API keys, completed Picks 3 & 4, and updated `487 passed, 20 skipped` / `93.17%` verification metrics).
- **Verification**: `ruff check src tests` 0 warnings, `node --check` 0 errors, `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` = `487 passed, 20 skipped` (`93.17%` coverage).

## 2026-12-02 — Workbench icons: Kubai Line sprite on tabs and action buttons
- **Status**: `UNCOMMITTED` (working tree, awaiting review)
- **Deliverables**:
  - Inline `<symbol>` sprite (9 icons, `currentColor`, no `xmlns`/`http://`) at the top of `index.html`; icons added to the 5 view tabs, Refresh, 3 Run, 3 Export and 2 Save buttons. Labels moved into inner `<span data-i18n>` so EN/ZH swaps do not remove the icon.
  - `.ico` / `.icon-sprite` rules appended to `styles.css` (stroke 2, 2.5 on primary buttons and the active tab).
  - Icon source and mapping: `../agoraiq-icon-set/` (outside the repo; Kubai Icons License, source-available).
- **Verification**: `ruff` clean, `node --check` 0 errors, `487 passed, 20 skipped`, live screenshots of Studio and Adjudication views (14 icons, 0 broken refs, no horizontal overflow). Coverage gate not re-run.

## 2026-12-03 — Workbench icons: launch and Compare buttons
- **Status**: `COMPLETED`
- **Deliverables**: icons on `launch-run-btn` (`play`), `run-compare-btn` (`git-compare`), `run-compare-runs-btn` (`file-diff`); `app.js` launch handler now swaps the inner `<span>` label instead of the button `textContent`, so the icon survives the running state.
- **Verification**: live check of idle/running/restored label with a stubbed `fetch` (EN and ZH, icon kept), `ruff` clean, `node --check` 0 errors, `487 passed, 20 skipped`, `93.17%` coverage (`>=90%` gate).

## 2026-12-03 — Workbench icons: remaining action buttons
- **Status**: `COMPLETED`
- **Deliverables**: icons on Save Local API Key (`key-round`), Re-compile & Re-simulate (`git-branch`), and the JS-built Activate & Fetch (`download`), Inspect (`eye`), Network (`graph-hub`), Adjudicate (`scale`) and Export menu (`download`). New `withIcon()` helper in `app.js` builds the icon with `createElementNS` using `AgoraCharts.SVG_NS` (no `innerHTML`, no URL literal). Filter pills intentionally left text-only. Sprite now has 13 symbols.
- **Verification**: live EN -> ZH -> EN check (26 icon buttons, 0 broken refs, no overflow), `ruff` clean, `node --check` 0 errors, `487 passed, 20 skipped`, `93.17%` coverage.
- **Found, not fixed**: the pytest suite writes runs into the real workspace run ledger (`58bea6e77b0c`, `08e42ab90bde` match the two suite runs on 2026-12-03).

## 2026-12-03 — `v0.6.1` Release Prep: Workbench Icons
- **Status**: `COMPLETED` (tag and GitHub Release pending owner approval)
- **Deliverables**: bumped `0.6.0` -> `0.6.1` in `pyproject.toml`, `__init__.py`, `report_html.py`, `sources.py`, `index.html`, `tokens.css` and version contract tests; synced `README.md` / `README.zh-CN.md` (6 lines each, historical Pick 4 row unchanged); refreshed `1440x900` `assets/readme/workbench-proof.png` showing the icon set (browser-extension overlay hidden for the capture).
- **Verification**: `ruff` clean, `node --check` 0 errors, `487 passed, 20 skipped`, `93.17%` coverage. Re-run `uv pip install -e ".[dev,web]"` after a version bump, or `test_cli_version_option_and_package_metadata` fails on stale package metadata.

## 2026-12-03 — Test hygiene: isolate the provenance ledger suite-wide
- **Status**: `COMPLETED`
- **Root cause**: `tests/test_report_html.py::test_cli_demo_and_report_generate_verified_explorer_html` ran `agora demo` without `AGORAIQ_DB_PATH`, so each full suite run added one "Code AI governance..." run to the real `~/.agoraiq/provenance.db`. Only `tests/e2e/` had an isolation fixture.
- **Fix**: new root `tests/conftest.py` autouse fixture (same pattern as `tests/e2e/conftest.py`) sets `AGORAIQ_DB_PATH` and patches `agoraiq.storage._default_db_path` to a per-test `tmp_path` database. Guard tests in `tests/test_storage_isolation.py` (failed before the fix, pass after).
- **Verification**: real ledger `workflow_runs` count 22 before and after a full suite run; `489 passed, 20 skipped`, `93.15%` coverage, `ruff` clean.
- **Not done**: existing test-created runs in the real ledger were left in place (owner decides).

## 2026-12-03 — Office hours: next product cycle
- **Status**: `COMPLETED` (design approved)
- **Method**: gstack `/office-hours` in Builder mode, followed manually from the official `office-hours/SKILL.md` (gstack installer needs Linux `flock`; WSL unavailable here). Landscape scan with generalized terms.
- **Outcome**: approved `docs/designs/2026-12-03-zero-install-what-if-demo.md`: static zero-install demo on public CC0 data (who said what, then pre-computed what-if scenarios with quote-backed reasons), then a desktop launcher. "Ask your data" and methods-section generation treated as table stakes (OpenVerbatim, QualiLens), not headline features.
- **Success test**: 5 non-technical CSS researchers explain one what-if result cold; 2+ ask to run their own data.

## 2026-12-04 — `v0.6.1` released
- Pushed `main` (`683cbcf`), tagged `v0.6.1`, published https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.6.1.

## 2026-12-04 — Workbench CSS split into six allowlisted sheets
- **Status**: `COMPLETED`
- **Method**: `ask-matt` routing -> `/implement` with `/tdd` vertical slices at owner-agreed seams -> `/code-review` (Standards + Spec sub-agents).
- **Deliverables** (`3a9eee3`): `static/styles.css` (2,086 lines) split into six contiguous sheets under `static/css/`; `_WORKBENCH_STYLES` allowlist + `/static/css/{filename}` route (same pattern as fonts); `index.html` links them after `tokens.css`; `/static/styles.css` removed; existing tests read CSS through `tests/css_helpers.py`; new seams in `tests/test_workbench_css_sheets.py`.
- **Verification**: one-time byte-equivalence check; computed styles of 21,590 elements (incl. pseudo-elements) identical between old and new builds across 5 views x EN/ZH x 1440x900/390x844; wheel contains all six sheets; `ruff` clean, `node --check` 0 errors, `505 passed, 20 skipped`, `93.16%` coverage.
- **Review**: Standards 0 hard violations; Spec 0 missing / 0 scope creep. Left as judgement calls: repeated per-sheet header loop in three tests, legacy "styles" wording in a few test names.

## 2026-12-04 — Zero-install what-if demo v1 (local)
- **Status**: `COMPLETED` locally (not deployed)
- **Method**: `/implement` with `/tdd` at 7 owner-agreed seams, then `/code-review` (Standards + Spec) and fixes on top.
- **Deliverables** (`5d55108`, `1aae8b5`): `agoraiq.demo_site` (payload from the offline pipeline on CC0 `municipal_ai_hearings`, 3 strategies x 5 seeds; EN/ZH copy deck; single-file HTML), `agora demo-site --out <dir>`, `demo_assets/demo.{js,css}` (DOM via createElement/textContent only).
- **Guarantees tested**: no speaker names (roles only); quotes verbatim at their spans; baseline identical across scenarios per seed; coder method disclosed (offline rules, so 100% agreement is expected and said so); EN/ZH parity; no external URLs or innerHTML; why-quotes depend on the scenario and not on seed order.
- **Verification**: browser check EN/ZH x 1440x900/390x844 (0 errors, 0 network requests, no overflow); wheel ships demo assets; `ruff` clean, `node --check` 0 errors, `519 passed, 20 skipped`, `93.21%` coverage; real ledger untouched.
- **Found**: `agora demo` crashes on GBK consoles (emoji in Rich output); all strategies share one description string. Both ticketed locally.

## 2026-12-04 — GovInfo source bundle repaired; hearing text is usable
- **Status**: `COMPLETED`
- **Root cause**: the GovInfo adapter called `GET /collections/CHRG/...` without the now-required `offsetMark` (HTTP 400), and that endpoint ignores `query`, so even a working call returned off-topic hearings. It also saved only title + date.
- **Fix** (`f98b616`, `41ae2f6`): `_default_http_fetcher` takes an optional POST `body`, refuses redirects for POST, still validates public hosts; `HttpFetcher` is a Protocol; GovInfo uses `POST /search` (`collection:(CHRG) AND (<query>)`, relevance order, key only in `X-Api-Key`). Live: 3 relevant AI hearings.
- **Probe**: `CHRG-118hhrg53782` full text = 152,489 characters, 176 speaker turns, 12+ speakers.
- **Also**: demo home page describes the built-in corpus as a curated example (`9160930`).
- **Verification**: `ruff` clean, `525 passed, 20 skipped`, `93.63%` coverage, real ledger untouched.

## 2026-12-05 — Real congressional hearings as a demo corpus
- **Status**: `COMPLETED`
- **Method**: `/tdd` at 6 owner-agreed seams on a verbatim excerpt of CHRG-118hhrg53782 (`tests/fixtures/`), then `/code-review` (Standards + Spec) and fixes.
- **Deliverables**: `agoraiq.hearings` (split speaker turns until adjournment, drop procedural turns < 40 words, roles chair / committee member / witness from three real witness-list formats with one-letter typo tolerance), `sources.search_hearings` and `sources.default_fetcher`, `agora hearings`, `agora demo-site --corpus`, public-record copy; names inside quotes stay verbatim (owner option A; option B in ticket 09).
- **Live**: 3 AI hearings -> 233 substantive turns (135 witness, 84 member, 14 chair); coders agree 83.9% (kappa 0.52), so the agreement note no longer claims 100%.
- **Review fixes**: a recess note no longer ends the transcript; one failed download is skipped, not fatal; shared fetcher helper.
- **Verification**: browser EN/ZH x desktop/mobile (0 errors, 0 network requests, no overflow); `ruff` clean, `node --check` 0 errors, `541 passed, 20 skipped`, `93.64%` coverage; real ledger untouched.

## 2026-12-05 — Opt-in web readers (Firecrawl, Jina Reader) with bring-your-own keys
- **Status**: `COMPLETED` (backend + CLI; Workbench UI next)
- **Choice**: Firecrawl first because it self-hosts ("Firecrawl Local"), keeping data on the machine; Jina Reader as the simplest fallback (sends `DNT: 1`). TinyFish and Keenable deferred.
- **Deliverables**: `agoraiq.readers` (request builders and parsers only), `SourceItem.reader`, `FetchedFileRecord.reader/reader_host`, `agora fetch-url --reader`, design doc.
- **Security**: target URL validated before any provider call; provider endpoint fixed in code; keys header-only and optional (no `Authorization` without a key); self-hosted Firecrawl base URL from local config only. **Review found a real SSRF gap**: the loopback exception applied to every fetch and redirect hop in the bundle; fixed so only the reader call's first hop may use it, with a regression test.
- **Verification**: mutation check (3 broken behaviours, all caught); live Jina fetch of a GovInfo page via `agora fetch-url` on a GBK console; `ruff` clean, `560 passed, 20 skipped`, `93.69%` coverage; real ledger untouched.
## 2026-12-05 — All four web readers, Workbench toggle and JS rendering check
- **Status**: `COMPLETED` (local, not pushed)
- **Deliverables**: TinyFish and Keenable readers (`c913b36`); Workbench Page Reader select, privacy note and key-name datalist (`7deb3f0`); README EN/ZH section (`2b08a62`); review refactor of `sources.py` (`1c36b83`); design doc as-built plus JS check (`8c3a6c4`); review fixes (`8e54eca`).
- **Contracts**: TinyFish `POST api.fetch.tinyfish.ai` with `X-API-Key` (required); Keenable `/v1/fetch` with `X-API-Key` or keyless `/v1/fetch/public` with `X-Keenable-Title: AgoraIQ`. Per-URL errors returned with a 200 are surfaced; truncated Keenable pages are rejected.
- **Live check** (regulations.gov Angular page): local HTTP 403; Firecrawl cloud keyless 1.1M chars; Jina keyless 3.7K chars of rendered page; TinyFish `empty_content`; Keenable truncated at 50,000 chars. README corrected: Firecrawl cloud works without a key.
- **Verification**: browser EN/ZH check of the reader select and note; semantic review APPROVED with two low findings, both fixed test-first; `ruff` clean, `node --check` 0 errors, `577 passed, 20 skipped`, `93.74%` coverage.
## 2026-12-05 — CI repaired, ledger cleaned, GBK fix, demo on GitHub Pages
- **Status**: `COMPLETED`
- **CI**: had failed on every push since `7c5c344`. Root cause: `.sandbox-head-actions` had `flex-shrink: 0` and no wrap, and the icon sprite made it 520px wide, overflowing a 390px phone (`test_playwright_workbench_mobile_no_overflow_long_tokens`). The test is skipped without Playwright, so local runs missed it. Fix `6920498`; Playwright installed locally.
- **Ledger**: deleted 19 runs whose output was a pytest temp dir (95 steps) after a SQLite backup; 3 Workbench runs and 5 experiments remain.
- **GBK**: `cli._tolerate_narrow_console_encoding` sets `errors=replace` on non-UTF-8 stdout/stderr (`70e265a`); regression test runs the CLI with `PYTHONIOENCODING=gbk`.
- **Pages**: `demo/corpus/ai-hearings.jsonl` (3 GovInfo AI hearings, 233 role-only turns) plus `NOTICE.md` (17 U.S.C. 105; no copyright or permission notices found in included turns); `.github/workflows/pages.yml` builds `agora demo-site` on GitHub without secrets (`dc80b3e`). Page subtitle now says "official public record".
- **Verification**: `595 passed, 7 skipped`, `93.70%` coverage (Playwright tests included); `ruff` clean; browser check of the built page.
## 2026-12-05 — Heavy work moves to Colab
- **Status**: `COMPLETED` (notebook not yet run on Colab)
- **Decision (owner)**: heavy jobs run on Colab, the full suite on GitHub CI, and only lint plus targeted tests locally (`AGENTS.md` §5).
- **Deliverables**: `notebooks/agoraiq_heavy_jobs_colab.ipynb` (setup at any ref, keys from Colab Secrets, throwaway ledger, jobs A–C, zip download) with `tests/test_heavy_jobs_notebook.py`; README EN/ZH verification section corrected (v0.6.1 had not passed the 390x844 overflow check) and linked to the notebook.
## 2026-12-05 — First Colab heavy-jobs run
- **Status**: `COMPLETED`
- **Run 1** (`0d46126`): Job A stopped at collection: `tests` resolved to `/usr/local/lib/python3.13/dist-packages/tests/` on Colab, beating our namespace package. Fix `16b7b3e`: `tests/__init__.py` plus `tests/test_tests_package.py`; Setup now checks out `origin/<REF>`; Job C prints the error line.
- **Run 2** (`16b7b3e`): Job A `601 passed, 7 skipped` in 2m44s, exit 0 (coverage gate met); Job B skipped (no key); Job C: local 403, Firecrawl 1.1M chars, Jina 3.7K, TinyFish needs a key, Keenable byte-identical to Jina (likely Jina upstream; noted in the design doc).
- **Note**: `files.download` did not land in the agent-driven browser's Downloads; results stay under `/content/agoraiq_out` for the session.
## 2026-12-06 — Keenable removed, CI actions upgraded, standing approval
- **Status**: `COMPLETED`
- **Keenable**: removed from readers, `SourceItem.reader`, CLI, Workbench select and key list, README EN/ZH and the Colab notebook (owner decision after its reply matched Jina's byte for byte). A test now rejects `reader="keenable"`.
- **CI**: `actions/checkout@v7`, `actions/setup-python@v7` (Node 20 deprecation).
- **Process**: owner gave standing approval for pushes to `main`, Pages deploys, Colab runs and CI changes (`AGENTS.md` §3); force-pushes, history rewrites, data deletion, releases and paid actions still need a yes. `/studies/` is gitignored (local bundle snapshots).
## 2026-12-06 — Credential leak in a test diff, fixed; Colab Job B works
- **Status**: `COMPLETED`
- **Incident**: with `GOVINFO_API_KEY` in Colab Secrets, Job A exported it and two GovInfo tests read the real key, failed, and pytest printed its first 12 and last 13 characters in Colab output. Not pushed anywhere; the local copy of that output was deleted. Owner advised to rotate the key.
- **Fix** (`514f956`): `tests/conftest.py` autouse `isolate_credentials` removes `*_API_KEY`, `*_TOKEN` and `FIRECRAWL_BASE_URL` for every test; `tests/test_credential_isolation.py` runs the GovInfo tests under a shell key; notebook Job A strips Colab keys from the pytest environment.
- **Colab re-run** (`514f956`): A `599 passed, 7 skipped`, exit 0; B hearings fetched and demo built; C local 403, Firecrawl ok, Jina ok, TinyFish needs a key.
## 2026-12-06 — Release v0.6.2
- **Status**: `COMPLETED`
- **Scope**: 40 commits since `v0.6.1`: opt-in web readers, `agora hearings`, zero-install demo on GitHub Pages, GovInfo POST search, GBK fix, CI repair, credential isolation, Colab heavy-jobs notebook, CSS split. Notes: GitHub Release `v0.6.2`.
- **Verification**: CI green before tagging; 599 passed, 7 skipped; 92.36% coverage.
## 2026-12-06 — Optional React demo merged, previewed on Pages
- **Status**: `COMPLETED`
- **What**: `frontend/` React build committed as one JS + one CSS and inlined by `render_demo_html(ui="react")`, so users still need no Node and get one offline file. Glisse glass hero; beUI tabs, spring meters, rolling figure (only for same-direction, >=1% results). Bencho reviewed, not used.
- **Invariants restated**: no HTML-string APIs in our source (`frontend/src`); "no network requests" checked in a browser instead of a `://` text search; parity test compares accessible text of both UIs in EN and ZH.
- **Gotchas fixed**: `.gitignore` `lib/` hid vendored code; Tailwind auto-detection made the bundle depend on local state; tokens.css global reset beat Tailwind utilities (now in a low cascade layer on the React page).
- **Live**: `/` vanilla, `/react/` React preview (Pages run on `ccce213`). Bundle 634 KB JS (200 KB gzip).
## 2026-12-07 — Workbench redesign: grilling recorded, preview withdrawn
- **Status**: `IN PROGRESS` (round 3 of questions open)
- **Done**: `/react/` preview removed from Pages (404 confirmed); ten Matt Pocock skills plus `domain-modeling` installed; `GLOSSARY.md`, ADRs 0001-0003 and the decisions record written from the owner's answers to Q1-Q18.
- **Research**: non-technical launcher options compared (uv script, PyApp, Briefcase, Tauri sidecar); real cost is code signing. Not tried in this repo yet.
- **Next**: owner answers round 3, then three `/oil-ui-pro` directions, `/prototype`, `/to-spec`, `/to-tickets`.
## 2026-12-07 — Workbench redesign: design direction chosen
- **Status**: `IN PROGRESS` (design chosen; `DESIGN.md` and the React prototype are next)
- **Rounds**: three layouts compared (chose C Guided); palettes and fonts compared; a Material-style role system built from the owner's design note; shading round (S1 to S3); the owner chose S2, then asked for more contrast and readability and a copy review.
- **Findings worth keeping**: the `materialyoucolor` 2025 spec misbehaves (pin 2021); 7:1 on a mid-tone fill still reads badly, so the rule is light text on deep fills and dark text only on light fills; opacity on text lowered contrast below target; two dot-matrix repos carry no licence.
- **Sync**: local `main` equals `origin/main`; no open PRs; CI green on the last three docs commits.
## 2026-12-07 — Study-centred app: spec, tickets, shell (ticket 01)
- **Status**: `IN PROGRESS` (01 of 15 done on `feat/study-ui-shell`)
- **Done**: prototype with three layouts, Lab and Settings pages (branch `proto/study-page`); owner chose the side rail; spec and 15 tickets written; shell served at `/next` with top bar, language / theme / contrast, hash sections; guards for size, EN/ZH parity and external loads; CI now diffs the built `static/next/`.
- **Numbers**: Workbench bundle 141 KB JS + 6 KB CSS gzip (budget 400); Example study 202 KB gzip (budget 250).
- **Decisions**: dot-anime-react (MIT) for the job loader; Dot Matrix not used (proprietary licence); job indicator slot reserved, filled in ticket 05.
- **Next**: tickets 02 and 10 in parallel; then 03.
## 2026-12-07 — Study-centred app: Studies list and create (ticket 02)
- **Done**: `GET/POST /api/studies`, `GET/PATCH /api/studies/{id}`; one visible folder per Study (`~/AgoraIQ` or `AGORAIQ_STUDIES_DIR`) with a small `study.json`; read-only "early runs" Study built from the ledger; names checked, duplicates refused, folders cannot leave the Studies location. Studies page: create, list, rename, empty state, plain messages in EN and ZH. The appearance menu closes on Escape and outside click and fits phones.
- **Tests**: `tests/test_studies_api.py` (25 cases) through the HTTP seam.
- **Next**: 03 (Study page: rail and header block); 10 (model connection) in parallel.
## 2026-12-08 — Study-centred app: Study page (ticket 03) and Mobbin references
- **Done**: Mobbin MCP connected (user config); references recorded in `docs/designs/2026-12-08-mobbin-references.md`; Studies page is now a table under a dashed new-Study card (#44). Ticket 03: a Study reports `steps` (done / next / todo), `next_step` and `done_count`; `StudyStore.complete_step` records progress for later tickets. Study page at `#/studies/<id>`: sticky rail with one line per step, deep-violet header block with the next action and a progress ring, one panel per step, back link, read-only note for Early runs.
- **Tests**: `tests/test_study_steps.py` (12 cases, HTTP and store seams).
- **Gotcha**: the `.ring` class collides with Tailwind's `ring` utility (draws a box); the app uses `.ring-svg`. A server started before a backend change keeps serving the old shape: restart it.
- **Gotcha**: with many MCP node processes running, Playwright with the system Edge can hang; run browser checks under a time limit.
- **Next**: 04 (upload and built-in datasets) and 10 (model connection) can start; 05 (background jobs) after 03.
## 2026-12-08 — Study page uses the chosen libraries
- **Done**: beUI NumberTicker in the progress ring; dot-anime-react (MIT, pinned) as the loading state; Glisse `Glass` and `Button` for a floating "Up next" bar that appears once the header block scrolls away; vendored Bencho `SlideConfirm` (patched: label, done label, callback, colour roles) in the Report panel. Publishing is not built, so the slide states that nothing was published.
- **Mobbin**: publish flows (Plane, Notion, Adobe Express), loading and floating next-step patterns recorded in `docs/designs/2026-12-08-mobbin-references.md`.
- **Size**: Workbench bundle about 216 KB gzip (budget 400).
## 2026-12-08 — Study-centred app: Sources step (ticket 04)
- **Done**: `GET /api/studies/{id}/sources`, `POST .../sources/files` (multipart) and `POST .../sources/datasets`. Files are stored byte for byte under the Study folder, one sub-folder per source, with a `sources.json` manifest. Per-file results: added, duplicate (same content) or failed (type, empty, too large, unreadable, no text), each with a code the interface words in EN and ZH. No endpoint accepts a path. Adding a source marks the Sources step done. Panel: option cards, dashed upload box, built-in dataset list, per-file outcome rows, sources list with counts.
- **Tests**: `tests/test_study_sources_api.py` (17 cases).
- **Not yet**: GovInfo hearings, web pages and Source bundles (ticket 06, after background jobs); real upload progress.
- **Next**: 05 (background jobs), 10 (model connection).
## 2026-12-08 — Studies page redesign (hero, cards, progress)
- **Why**: after the Mobbin table pass the Studies page still looked like a plain list next to the Study page. Rebuilt with the same hero as the Study page ("Pick up where you left off", Continue button, Studies count), whole-card rows with a five-segment progress bar and next-step chip, and the new-Study card beside the list.
- **Gotcha**: 65 duplicate `mcp_proxy_bundle` node processes (user's Google Cloud MCP proxies) kept the CPU at 100% and made headless-browser checks hang on close; screenshots still complete.
## 2026-12-08 — Study-centred app: background jobs (ticket 05)
- **Done**: `agoraiq/jobs.py` (JobManager: worker threads, cooperative cancel, progress, a JSON state file per job in the Study's `jobs` folder, interrupted jobs shown as failed after a restart, finished jobs kept in memory so a Windows file replace never hides them). First real job: fetching hearings (`study_jobs.py`): search, download each hearing, then add one source at the very end, so a cancelled job leaves the Study as it was. Endpoints: start, list, get, cancel per Study and `GET /api/jobs/active` for the top bar. Failures carry a code (`no_results`, `no_text`, `duplicate`, `unknown`, `interrupted`); unexpected errors never show a trace.
- **UI**: top-bar pill with the dot loader and percent while a job runs; Sources panel gets a "Congress hearings" option (topic, how many), a job card with progress and Cancel, plain failure text in EN and ZH.
- **Tests**: `tests/test_jobs_api.py` (17 cases; GovInfo calls replaced).
- **Not checked in a browser**: the new job UI (the machine was saturated by about 250 node processes, mostly duplicate `mcp_proxy_bundle`; Playwright could not finish). The same flow was checked through the API on a live preview server.
- **Next**: 06 now only needs web pages and Source bundles; 07 coding can use the job engine; 10 Settings (model connection) is independent.

