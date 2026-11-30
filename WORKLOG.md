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

