# AgoraIQ Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete `AgoraIQ` package (`agoraiq` / `agora` CLI) unifying MaestrIQ's risk-tiered safety guardrails with dual-pass automated qualitative coding (Cohen's $\kappa$), discourse graph extraction, empirically grounded agent compilation, and seeded baseline-vs-counterfactual social simulation.

**Architecture:** A 5-stage deterministic & LLM-hybrid pipeline orchestrated by `WorkflowOrchestrator`, backed by Pydantic v2 schemas (`models.py`), SQLite provenance (`storage.py`), non-destructive PII redaction (`pii.py`), dual-coder qualitative analysis (`codebook.py`), discourse network analysis (`discourse.py`), bounded-confidence multi-agent simulation (`simulator.py`), post-step disk verification (`verifier.py`), and Rich/Typer CLI (`ui.py`, `cli.py`).

**Tech Stack:** Python 3.12+, Pydantic v2, Typer, Rich, Questionary, LiteLLM, SQLite3, Pytest (`pytest-cov`), Ruff (`line-length = 80`).

**Spec:** `docs/superpowers/specs/2026-11-26-agoraiq-design.md`

## Global Constraints

- Python `>=3.12`, package name `agoraiq` v0.1.0, console script `agora = "agoraiq.cli:app"`.
- Ruff linter `line-length = 80`, target `py312`, lint rules `["E", "F", "I", "W"]`, zero warnings allowed.
- Pytest coverage `>=90%` across `src/agoraiq`.
- Raw primary files in the input corpus directory must never be modified or overwritten in place; all outputs write to `<target_dir>/agoraiq_output/` with `_1` collision protection.
- Offline mode (`--offline` or no API keys set) must be 100% deterministic for any given `--seed`.

## Review Focus

1. **Degenerate Cohen's $\kappa$ ($1 - p_e == 0$)**: When both coders assign the exact same label to 100% of items, $p_o = 1.0$ and $p_e = 1.0$; `compute_cohens_kappa` must return `1.0` instead of raising `ZeroDivisionError`.
2. **Invalid or hallucinated quote offsets**: `CodingAnnotation` must reject `start_char < 0`, `end_char <= start_char`, or empty `quote`.
3. **Small corpus agent bootstrapping (< 12 documents)**: When a corpus has e.g. 5 fieldwork documents, `compile_grounded_agents` must deterministically bootstrap up to `min_agents` (default `12`) stratified clones using `random.Random(seed)` while preserving `source_doc_id` provenance.
4. **Empty or non-existent target directory**: `ingest_and_redact_corpus` must raise `FileNotFoundError` on missing paths and `NotADirectoryError` on file paths, which `translate_error_to_plain_english` translates cleanly for `Retry` / `Skip` / `Cancel` recovery.
5. **High-risk (`DESTRUCTIVE`) steps under `--yes`**: `WorkflowOrchestrator._should_confirm_step` must still require explicit confirmation for `RiskLevel.DESTRUCTIVE` even when `auto_approve=True`.

---

### Task 1: Project Scaffolding, Domain Schemas (`models.py`) & SQLite Provenance (`storage.py`)

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `src/agoraiq/__init__.py`
- Create: `src/agoraiq/models.py`
- Create: `src/agoraiq/storage.py`
- Test: `tests/test_models_and_storage.py`

**Interfaces:**
- Produces:
  - Enums: `RiskLevel`, `ActionType`, `StepStatus`, `NetworkTopology`
  - Models: `WorkflowStep`, `WorkflowPlan`, `CodeDefinition`, `Codebook`, `CodingAnnotation`, `IRRReport`, `DiscourseNode`, `DiscourseEdge`, `DiscourseGraph`, `SocialAgentProfile`, `InterventionSpec`, `SimulationTickMetrics`, `SimulationComparisonResult`, `VerificationResult`, `WorkflowRunRecord`, `StepExecutionRecord`
  - Storage: `ProvenanceStorage(db_path: Path | str | None = None)` with `.create_run()`, `.update_run_status()`, `.record_step()`, `.save_irr_report()`, `.save_simulation_result()`, `.get_run()`, `.list_runs()`, `.get_steps_for_run()`

- [ ] **Step 1: Write the failing test in `tests/test_models_and_storage.py`**
  Test sequential step validation in `WorkflowPlan`, `start_char < end_char` validation in `CodingAnnotation`, unique `code_id` validation in `Codebook`, and SQLite CRUD round-trips in `ProvenanceStorage`.
- [ ] **Step 2: Run test to verify it fails**
  Run: `pytest tests/test_models_and_storage.py -v`
- [ ] **Step 3: Implement `pyproject.toml`, `src/agoraiq/models.py`, and `src/agoraiq/storage.py`**
- [ ] **Step 4: Run test to verify it passes**
  Run: `pytest tests/test_models_and_storage.py -v`
- [ ] **Step 5: Commit**
  `git commit -m "feat(core): add Pydantic v2 CSS schemas and SQLite provenance storage"`

---

### Task 2: Non-Destructive PII Redaction (`pii.py`) & Dual-Pass Qualitative Coding + Cohen's $\kappa$ (`codebook.py`)

**Files:**
- Create: `src/agoraiq/pii.py`
- Create: `src/agoraiq/codebook.py`
- Test: `tests/test_pii_and_codebook.py`

**Interfaces:**
- Consumes: `CodeDefinition`, `Codebook`, `CodingAnnotation`, `IRRReport` from `agoraiq.models`
- Produces:
  - `redact_pii_text(text: str) -> tuple[str, dict[str, int]]`
  - `ingest_and_redact_corpus(target_dir: Path | str) -> dict[str, Any]`
  - `default_css_codebook() -> Codebook`
  - `compute_cohens_kappa(labels_a: list[int], labels_b: list[int]) -> float`
  - `run_dual_pass_coding(corpus_records: list[dict[str, Any]], codebook: Codebook | None = None, force_offline: bool = False) -> tuple[list[CodingAnnotation], IRRReport]`

- [ ] **Step 1: Write the failing test in `tests/test_pii_and_codebook.py`**
  Test email/phone/ID redaction counts, degenerate and non-degenerate `compute_cohens_kappa`, exact quote offset verification in `run_dual_pass_coding`, and live LiteLLM mock fallback.
- [ ] **Step 2: Run test to verify it fails**
  Run: `pytest tests/test_pii_and_codebook.py -v`
- [ ] **Step 3: Implement `src/agoraiq/pii.py` and `src/agoraiq/codebook.py`**
- [ ] **Step 4: Run test to verify it passes**
  Run: `pytest tests/test_pii_and_codebook.py -v`
- [ ] **Step 5: Commit**
  `git commit -m "feat(qual): implement PII redaction and dual-pass qualitative coding with Cohen's kappa"`

---

### Task 3: Discourse Graph Extraction (`discourse.py`) & Empirically Grounded Social Simulator (`simulator.py`)

**Files:**
- Create: `src/agoraiq/discourse.py`
- Create: `src/agoraiq/simulator.py`
- Test: `tests/test_discourse_and_simulator.py`

**Interfaces:**
- Consumes: `CodingAnnotation`, `DiscourseGraph`, `SocialAgentProfile`, `NetworkTopology`, `InterventionSpec`, `SimulationComparisonResult` from `agoraiq.models`
- Produces:
  - `build_discourse_graph(annotations: list[CodingAnnotation]) -> DiscourseGraph`
  - `compile_grounded_agents(corpus_records: list[dict[str, Any]], annotations: list[CodingAnnotation], min_agents: int = 12, seed: int = 42) -> list[SocialAgentProfile]`
  - `build_network_adjacency(n: int, topology: NetworkTopology, seed: int = 42) -> dict[int, list[int]]`
  - `compute_polarization_index(opinions: list[float]) -> float`
  - `run_social_simulation(agents: list[SocialAgentProfile], topology: NetworkTopology = NetworkTopology.ECHO_CHAMBER, ticks: int = 15, seed: int = 42, intervention: InterventionSpec | None = None) -> SimulationComparisonResult`

- [ ] **Step 1: Write the failing test in `tests/test_discourse_and_simulator.py`**
  Test node/edge construction and degree centrality in `build_discourse_graph`, empirical bootstrapping in `compile_grounded_agents`, all 4 topologies in `build_network_adjacency`, polarization extremes (`0.0` for uniform, high for bimodal `[-1, 1]`), and bit-for-bit reproducibility of `run_social_simulation` with identical seeds.
- [ ] **Step 2: Run test to verify it fails**
  Run: `pytest tests/test_discourse_and_simulator.py -v`
- [ ] **Step 3: Implement `src/agoraiq/discourse.py` and `src/agoraiq/simulator.py`**
- [ ] **Step 4: Run test to verify it passes**
  Run: `pytest tests/test_discourse_and_simulator.py -v`
- [ ] **Step 5: Commit**
  `git commit -m "feat(sim): add discourse graph builder and grounded multi-agent counterfactual simulator"`

---

### Task 4: Pipeline Tools (`tools.py`), Post-Step Disk Verifier (`verifier.py`) & Planner (`planner.py`)

**Files:**
- Create: `src/agoraiq/tools.py`
- Create: `src/agoraiq/verifier.py`
- Create: `src/agoraiq/planner.py`
- Test: `tests/test_tools_verifier_planner.py`

**Interfaces:**
- Consumes: `ActionType`, `RiskLevel`, `WorkflowStep`, `WorkflowPlan`, `VerificationResult` from `agoraiq.models`
- Produces:
  - `preview_step_action(step: WorkflowStep) -> list[str]`
  - `execute_step_action(step: WorkflowStep) -> dict[str, Any]`
  - `verify_step_execution(step: WorkflowStep, execution_output: dict[str, Any]) -> VerificationResult`
  - `build_fallback_plan(goal: str, target_directory: Path | str, topology: str = "echo_chamber", seed: int = 42) -> WorkflowPlan`
  - `WorkflowPlanner(model: str = "gemini/gemini-2.5-flash", force_offline: bool = False)`

- [ ] **Step 1: Write the failing test in `tests/test_tools_verifier_planner.py`**
  Test dry-run previews, full 5-step tool execution writing `agoraiq_output/` artifacts, post-step verification pass/fail branches, and offline/online `WorkflowPlanner`.
- [ ] **Step 2: Run test to verify it fails**
  Run: `pytest tests/test_tools_verifier_planner.py -v`
- [ ] **Step 3: Implement `src/agoraiq/tools.py`, `src/agoraiq/verifier.py`, and `src/agoraiq/planner.py`**
- [ ] **Step 4: Run test to verify it passes**
  Run: `pytest tests/test_tools_verifier_planner.py -v`
- [ ] **Step 5: Commit**
  `git commit -m "feat(pipeline): add CSS pipeline tools, independent disk verifier, and workflow planner"`

---

### Task 5: Rich Terminal UI (`ui.py`), Risk-Tiered Orchestrator (`orchestrator.py`), CLI (`cli.py`) & Bilingual Docs

**Files:**
- Create: `src/agoraiq/ui.py`
- Create: `src/agoraiq/orchestrator.py`
- Create: `src/agoraiq/cli.py`
- Create: `README.md`
- Create: `README.zh-CN.md`
- Test: `tests/test_orchestrator_and_cli.py`

**Interfaces:**
- Consumes: All modules from Tasks 1–4.
- Produces:
  - `TerminalUI`, `translate_error_to_plain_english(error: Exception) -> str`, `format_risk_badge(risk_level: RiskLevel) -> str`
  - `WorkflowOrchestrator.execute_goal(goal: str, target_directory: Path | str, auto_approve: bool = False, topology: str = "echo_chamber", seed: int = 42) -> StepStatus`
  - Typer `app` (`agora run`, `agora demo`, `agora code`, `agora simulate`, `agora wizard`, `agora history`)

- [ ] **Step 1: Write the failing test in `tests/test_orchestrator_and_cli.py`**
  Test UI helpers, orchestrator risk-tier confirmations, `Retry`/`Skip`/`Cancel` error recovery, and CLI commands (`agora`, `agora demo --yes`, `agora run --yes`, `agora code`, `agora simulate`, `agora wizard`, `agora history`).
- [ ] **Step 2: Run test to verify it fails**
  Run: `pytest tests/test_orchestrator_and_cli.py -v`
- [ ] **Step 3: Implement `src/agoraiq/ui.py`, `src/agoraiq/orchestrator.py`, `src/agoraiq/cli.py`, `README.md`, and `README.zh-CN.md`**
- [ ] **Step 4: Run full pytest coverage and ruff check**
  Run: `CI=true pytest --cov=src/agoraiq && ruff check src tests`
- [ ] **Step 5: Commit and push to `origin/main`**
  `git push -u origin main`
