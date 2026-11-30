# AgoraIQ v0.3.0 — Empirical Datasets, Pluggable Dynamics, Evaluation/Ablation Harness & Local Web Workbench

- **Date**: `2026-11-30`
- **Repository**: `alexxhchen-nu/AgoraIQ`
- **Package Version**: `0.3.0`
- **Status**: `Implemented & Verified`

---

## 1. Intent and the Why

AgoraIQ `v0.2.0` established an empirically grounded 5-stage Computational Social Science (CSS) pipeline with dual-pass qualitative coding, Hegselmann-Krause twin-world simulation, symbolic-LLM deliberation, and an air-gapped HTML observatory (`explorer.html`). However, practicing social scientists and peer reviewers require four additional capabilities to conduct publication-grade empirical studies:

1. **Structured Fieldwork & Reproducible Benchmarks**: Native per-row CSV/JSONL ingestion with speaker/group/timestamp metadata, built-in license-safe CSS corpora with gold labels, custom JSON codebooks, and grounded-theory inductive theme discovery.
2. **Theoretical Pluralism in Opinion Dynamics & Structural Interventions**: Moving beyond a single opinion-update rule and framing shock to pluggable models (`hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, `backfire_polarization`) and targeted/structural interventions (`framing_shock`, `bridge_tie_injection`, `hub_inoculation`, `norm_broadcast`) with multi-tick duration support.
3. **Quantitative Evaluation & Factorial Ablation**: Standardized LLM telemetry, coding accuracy benchmarks (Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, stance MAE, character-span grounding fidelity), and multi-seed grounded-vs-ungrounded ablation sweeps with 95% confidence intervals.
4. **Dual Research Surfaces**: An upgraded 4-tab air-gapped `explorer.html` for archival sharing alongside an optional local FastAPI Web Workbench (`agora serve`, localhost-only by default) for interactive exploration, scenario comparison, and multi-format export.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **F1–F3 (Corpus & Coding)**: Per-row CSV/JSONL ingestion with non-destructive PII redaction (`pii.py`), 3 built-in CC0 CSS datasets (`datasets.py`: `municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey`), custom `load_codebook(path)`, and deterministic offline + optional LLM `discover_inductive_codebook(...)` (`codebook.py`).
- **F4–F5 (Dynamics & Interventions)**: Seeded pure-Python `DYNAMICS_REGISTRY` and `INTERVENTION_REGISTRY` (`dynamics.py`) integrated into `simulator.py`, preserving `v0.2.0` Hegselmann-Krause bit-identity by default.
- **F6–F8 (LLM Telemetry, Eval & Ablation)**: Unified `LLMClient` (`llm.py`) with retry, caching, and telemetry; `evaluate_coding(...)` (`evaluation.py`); `run_ablation_study(...)` (`ablation.py`); additive SQLite `experiment_runs` provenance table (`storage.py`).
- **F9–F11 (Observatory, Web Workbench & CLI)**: 4-tab zero-CDN `explorer.html` (`report_html.py`); local FastAPI REST API + zero-CDN editorial SPA (`src/agoraiq/web/`); CLI wiring (`--dataset`, `--codebook`, `--inductive`, `--dynamics`, `--intervention`, `--duration-ticks`, `--rewire-bridges`, `agora eval`, `agora ablate`, `agora serve`).

### Non-Goals & Anti-Goals
- **No Cloud SaaS or Mandatory Network Calls**: Every pipeline stage, evaluation, ablation, and web surface MUST run 100% deterministically offline with zero external CDN dependencies.
- **No Raw PII Leakage**: Original corpus files are never modified; LLM adapters only accept `sanitized_text`; Web API enforces strict `workspace_root` path-traversal containment.
- **No Accidental Remote Exposure**: `agora serve` strictly refuses non-localhost hosts (`host not in {"127.0.0.1", "localhost", "::1"}`) unless `--allow-remote` is explicitly passed.

---

## 3. Selected Architecture & Interfaces

### 3.1 Structured Ingestion, Datasets & Codebooks (`pii.py`, `datasets.py`, `codebook.py`)
- `ingest_and_redact_corpus(target_dir, structured=True)` emits per-row records for `.csv`/`.jsonl` files with recognized text columns while preserving flat `.txt`/`.md`/`.json` support and SHA-256 provenance.
- `datasets.py` provides `list_builtin_datasets()`, `get_builtin_dataset(dataset_id)`, and collision-safe `materialize_dataset(dataset_id, target_dir)`.
- `codebook.py` provides `load_codebook(path)` and `discover_inductive_codebook(corpus_records, max_codes=6, force_offline=False)`.

### 3.2 Pluggable Dynamics & Interventions (`dynamics.py`, `simulator.py`)
- `DynamicsModel(StrEnum)`: `hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, `backfire_polarization`.
- `InterventionStrategy(StrEnum)`: `framing_shock`, `bridge_tie_injection`, `hub_inoculation`, `norm_broadcast`.
- `InterventionSpec` adds `strategy`, `duration_ticks >= 1`, and `rewire_bridges >= 0`.
- `run_social_simulation(..., dynamics_model=...)` always emits `ticks + 1` trajectory points using an isolated `random.Random(seed)`.

### 3.3 Unified LLM Client, Evaluation & Ablation (`llm.py`, `evaluation.py`, `ablation.py`, `storage.py`)
- `LLMClient.complete_json(...)` returns `(parsed_dict | None, LLMCallTelemetry)`.
- `evaluate_coding(...)` computes `EvaluationReport` and persists collision-safe `evaluation_report.json` + SQLite `experiment_runs` (`kind="evaluation"`).
- `run_ablation_study(...)` computes `AblationResult` across factorial cells with mean, std, and 95% CI, persisting `ablation_results.json` + SQLite `experiment_runs` (`kind="ablation"`).

### 3.4 Local FastAPI Web Workbench (`src/agoraiq/web/`)
- Factory: `create_app(storage: ProvenanceStorage, workspace_root: Path) -> FastAPI`.
- Routes:
  - `GET /`, `GET /static/styles.css`, `GET /static/app.js` (zero-CDN editorial SPA)
  - `GET /api/health` (`{version, offline_default, has_llm_key, workspace}`)
  - `GET /api/datasets`, `POST /api/datasets/ingest` (path-traversal protected)
  - `GET /api/runs`, `GET /api/runs/{run_id}`, `POST /api/runs`
  - `POST /api/simulate/preview`
  - `POST /api/compare` (supports both side-by-side `left`/`right` branch mode and stored `run_ids` mode)
  - `POST /api/ablation`, `POST /api/eval` (persisting to `experiment_runs`)
  - `GET /api/runs/{run_id}/export/{fmt}` (`json`, `csv`, `html`, `markdown`; formula-safe CSV and air-gapped HTML)

### 3.5 Pipeline, Verifier, UI & CLI (`tools.py`, `verifier.py`, `ui.py`, `cli.py`)
- `ParameterizedWorkflowPlanner(WorkflowPlanner)` propagates v0.3.0 step parameters cleanly without modifying `orchestrator.py` or `planner.py`.
- `verifier.py` adds air-gapped zero-CDN HTML verification plus standalone `verify_evaluation_report(path)` and `verify_ablation_result(path)`.
- `cli.py` adds v0.3.0 flags across `run`, `demo`, `code`, `simulate`, plus `agora eval`, `agora ablate`, and localhost-guarded `agora serve`.

---

## 4. Verification & Quality Gate

- **Lint**: `ruff check src tests/test_*.py` exits `0` with `0` warnings (strict 80-character line limit).
- **Test & Coverage**: `CI=true pytest --ignore=tests/e2e --cov=src/agoraiq --cov-report=term-missing` achieves `100%` pass rate and `>=90%` line coverage across all modules.
- **Security & Air-Gap Invariants**: Zero external URLs in `explorer.html` and Web SPA; strict path-traversal rejection (`403`) on workspace-escaping paths; `agora serve` localhost-only guard enforced before uvicorn launch.
