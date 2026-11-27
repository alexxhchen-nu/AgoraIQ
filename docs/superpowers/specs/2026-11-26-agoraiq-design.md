# AgoraIQ — Empirically Grounded Qualitative Coding & Agent-Based Social Simulation Platform

- **Date**: 2026-11-26
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Package Name**: `agoraiq` (CLI entrypoint: `agora = "agoraiq.cli:app"`)
- **Methodology**: Superpowers Spec-Driven & TDD Workflow, building upon the **MaestrIQ** risk-tiered orchestration kernel and surpassing **NeurIQ** in Computational Social Science (CSS).

---

## 1. Intent and the Why

### Problem Statement
Computational Social Science (CSS) researchers—spanning sociology, political science, communication, psychology, and digital humanities—Increasingly use Large Language Models (LLMs) for two foundational tasks:
1. **Automated Qualitative Coding**: Annotating interview transcripts, field notes, archival texts, and social media posts with theoretical codes and discourse frames.
2. **Agent-Based Social Simulation (ABSS)**: Simulating how networks of social actors interact, form consensus, or polarize under policy interventions or framing shocks.

However, existing AI tools (including standard LLM wrappers and early-generation cognitive platforms like NeurIQ) suffer from four methodological flaws that block rigorous academic adoption:
1. **Unanchored Persona Hallucination**: Simulation agents are typically initialized from ad-hoc one-line prompts rather than empirically calibrated belief distributions, quotes, and discourse frames extracted from primary qualitative data.
2. **Opaque Coding Without Span Citations or Reliability Metrics**: Automated coders emit bare labels without character-level evidence spans (`start_char`, `end_char`, verbatim quote) or dual-pass Inter-Coder Reliability (IRR) metrics such as **Cohen's $\kappa$** and **Percent Agreement**.
3. **Lack of Reproducibility and Air-Gapped / IRB Offline Execution**: Sensitive human-subject fieldwork data often cannot be transmitted to external cloud APIs. Without a deterministic zero-config offline engine and fixed pseudorandom seeds, simulations and qualitative coding cannot be replicated by peer reviewers.
4. **Unsafe File Mutations & Missing Data Provenance**: Batch operations over primary research corpora risk overwriting identically named files across collection waves or mutating raw data without dry-run previews, post-step disk verification, or an auditable provenance ledger.

### Why AgoraIQ?
**AgoraIQ** (*Agora* [the ancient Greek public square of civic discourse and social interaction] + *IQ*) unifies **MaestrIQ's** 3-tier safety guardrails, collision-safe file handling, post-step disk verification (`[✓] Verified`), and local SQLite provenance ledger with a next-generation **Empirical-to-Simulation CSS Engine**. Researchers can take a directory of raw qualitative texts, automatically redact PII, run dual-pass qualitative coding with Cohen's $\kappa$, extract a discourse & belief graph, compile empirically grounded social agents directly from the coded corpus, and run seeded baseline-vs-counterfactual network simulations.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
1. **5-Stage Unified CSS Pipeline (`Ingest & Redact` $\rightarrow$ `Qual Code & IRR` $\rightarrow$ `Discourse Graph & Grounded Agent Compilation` $\rightarrow$ `Baseline vs. Counterfactual Network Simulation` $\rightarrow$ `Replication Package Export & Disk Verification`)**:
   - Executable end-to-end via plain English (`agora run`), interactive sandbox (`agora demo`), guided menu (`agora wizard`), or individual modular subcommands (`agora code`, `agora simulate`, `agora history`).
2. **Automated Qualitative Coding with Exact Span Grounding & Cohen's $\kappa$**:
   - Support both **Deductive Coding** (against a researcher-defined `Codebook` of theoretical constructs) and **Inductive / Grounded-Theory Coding** (discovering emergent themes).
   - Every `CodingAnnotation` must record `doc_id`, `code_id`, `quote`, `start_char`, `end_char`, `stance` (`-1.0` to `+1.0`), `confidence`, and `rationale`.
   - Dual-pass independent coding (`Coder A` and `Coder B`—via live LLM temperature/prompt variation or deterministic lexicon-vs-heuristic dual coders offline) automatically computes per-code and macro **Cohen's $\kappa$** (`cohens_kappa`), **Percent Agreement**, and flags adjudication items.
3. **Discourse & Belief Graph Extraction**:
   - Construct a directed/weighted graph of `Actor/Document` $\rightarrow$ `Code/Frame` and `Frame` $\leftrightarrow$ `Frame` co-occurrence edges with stance polarity and node centrality metrics, exported as JSON and CSV edge lists (`discourse_edges.csv`).
4. **Empirically Grounded Agent Compiler (`Corpus-to-Agent Bridge`)**:
   - Compile coded documents into `SocialAgentProfile` instances whose initial opinion vector, salience weights, openness/bounded-confidence threshold ($\epsilon$), stubbornness/conviction, and verbatim memory bank are mathematically derived from the empirical annotations of the corpus.
5. **Seeded Multi-Agent Social Simulation & Counterfactual Lab**:
   - Support four canonical social network topologies: `complete`, `watts_strogatz` (small-world), `barabasi_albert` (scale-free), and `echo_chamber` (modular two-community polarized graph).
   - Run paired **Baseline** and **Counterfactual Intervention** (e.g., policy framing shock, bridge-tie injection, or institutional norm broadcast at tick $t_k$) simulations under the exact same deterministic seed (`seed: int = 42`).
   - Compute macro emergent social metrics at every tick: **Opinion Mean**, **Opinion Variance**, **Esteban-Ray / Bimodality Polarization Index**, **Consensus Cluster Count**, and **Intervention Treatment Effect ($\Delta$ Polarization)**.
6. **MaestrIQ-Grade Safety Guardrails, PII Redaction & Post-Step Disk Verification**:
   - Preserve `RiskLevel` (`READ_ONLY`, `WRITE_SAFE`, `DESTRUCTIVE`), dry-run previews (`preview_step_action`), `_1` collision-safe file writing, PII redaction (`[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[REDACTED_ID]`) on sanitized copies (never mutating raw primary files in place), and post-step `verify_step_execution` (`[✓] Verified`).
7. **Zero-Config Deterministic Offline Engine + Live LiteLLM Support**:
   - Work 100% offline out-of-the-box using a deterministic lexicon + syntactic stance qualitative coder and a hybrid DeGroot / Hegselmann-Krause bounded-confidence + framing-message social simulation engine, while seamlessly upgrading to live LLM calls via `litellm` when `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY` is present.

### Non-Goals
- Hosting a multi-tenant cloud web service or requiring external graph databases (e.g., Neo4j, PostgreSQL). All state lives in local files and SQLite (`~/.agoraiq/provenance.db`).
- Training or fine-tuning neural weights locally (AgoraIQ orchestrates inference and deterministic mathematical/agent models).

### Anti-Goals (What Would Make This a Failure Even If It Runs)
- **Mutating or overwriting raw primary fieldwork files in place**: Raw texts in the input corpus must never be overwritten; sanitized/redacted texts and outputs must be written to collision-safe output artifacts.
- **Hallucinated citations**: An annotation whose `quote` does not exist in the source document or whose character offsets do not match must fail validation.
- **Non-reproducible simulations**: Running `agora simulate` or `agora demo` twice with the same `--seed` in offline mode must produce bit-for-bit identical trajectories and Cohen's $\kappa$ scores.

---

## 3. Constraints & Technical Standards

- **Language & Runtime**: Python 3.12+
- **Core Dependencies**:
  - `pydantic>=2.7.0` (strict v2 data schemas and validators)
  - `typer>=0.12.0` (CLI commands)
  - `rich>=13.7.0` (terminal tables, risk badges, dry-run preview panels, simulation sparklines/summaries)
  - `questionary>=2.0.1` (interactive confirmation and `Retry` / `Skip` / `Cancel` error recovery)
  - `litellm>=1.40.0` (optional live LLM provider integration)
- **Code Style & Quality Gate**:
  - Google Python Style Guide compliance enforced via `ruff` with `line-length = 80`.
  - Test suite via `pytest` and `pytest-cov` targeting `>=90%` test coverage across all modules.

---

## 4. Approaches Considered & Selected Architecture

### Approach A (Selected): Unified Empirical-to-Simulation Pipeline
Build a cohesive Python package (`src/agoraiq/`) where the **MaestrIQ Risk-Tiered Orchestrator** drives a 5-stage pipeline connecting **PII-Safe Corpus Ingestion** $\rightarrow$ **Dual-Pass Qualitative Coding & Cohen's $\kappa$** $\rightarrow$ **Discourse Graph & Grounded Agent Compilation** $\rightarrow$ **Seeded Baseline vs. Counterfactual Network Simulation** $\rightarrow$ **Verified Replication Package Export**.
- *Why selected*: Directly solves the hardest methodological gap in CSS—bridging empirical qualitative evidence and agent-based social simulation under one auditable, reproducible SQLite provenance ledger.

### Approach B (Rejected): Disconnected CLI Utilities
Separate qualitative coding and social simulation into unrelated tools without an automated `Corpus-to-Agent` compiler.
- *Why rejected*: Forces manual glue scripting and loses empirical traceability from raw quotes to agent parameters.

### Approach C (Rejected): External Graph DB & Web Server Stack
Require Neo4j, FastAPI, and Docker containers.
- *Why rejected*: Violates the zero-config accessibility requirement for non-programmer social scientists.

---

## 5. Detailed System Architecture (Decided Specification)

### 5.1 Package Layout (`src/agoraiq/`)
```text
AgoraIQ/
├── pyproject.toml
├── README.md
├── README.zh-CN.md
├── docs/
│   └── superpowers/
│       ├── specs/
│       │   └── 2026-11-26-agoraiq-design.md
│       └── plans/
│           └── 2026-11-26-agoraiq-implementation-plan.md
├── src/
│   └── agoraiq/
│       ├── __init__.py
│       ├── models.py          # Pydantic v2 schemas for plans, coding, IRR, graphs, agents, simulation, provenance
│       ├── storage.py         # SQLite provenance DB (runs, steps, annotations, agents, simulations)
│       ├── pii.py             # Non-destructive PII redaction scanner (emails, phones, SSN/IDs, handles)
│       ├── codebook.py        # Default & custom CSS codebooks + deductive/inductive dual-pass coder + Cohen's kappa
│       ├── discourse.py       # Discourse & belief network builder (actor-frame & frame-frame edges, centrality)
│       ├── simulator.py       # Grounded agent compiler, 4 network topologies, seeded baseline vs counterfactual ABSS
│       ├── tools.py           # Risk-tiered pipeline tools, dry-run preview generator, and replication report writer
│       ├── verifier.py        # Independent post-step disk & invariant verifier ([✓] Verified)
│       ├── planner.py         # LiteLLM & deterministic zero-config CSS workflow planner
│       ├── ui.py              # Rich purple terminal UI, risk badges, IRR/simulation tables, plain-English error translator
│       ├── orchestrator.py    # Hybrid risk-tiered workflow orchestrator with Retry/Skip/Cancel recovery
│       └── cli.py             # Typer CLI: `agora run`, `agora demo`, `agora code`, `agora simulate`, `agora wizard`, `agora history`
└── tests/
    ├── test_models_and_storage.py
    ├── test_pii_and_codebook.py
    ├── test_discourse_and_simulator.py
    ├── test_tools_verifier_planner.py
    └── test_orchestrator_and_cli.py
```

### 5.2 Core Domain Schemas (`models.py`)
1. **Orchestration & Safety Enums**:
   - `RiskLevel`: `READ_ONLY`, `WRITE_SAFE`, `DESTRUCTIVE`
   - `ActionType`:
     - `INGEST_AND_REDACT` (`READ_ONLY` scan or `WRITE_SAFE` sanitized export)
     - `QUALITATIVE_CODING` (`WRITE_SAFE`)
     - `BUILD_DISCOURSE_GRAPH` (`WRITE_SAFE`)
     - `RUN_SOCIAL_SIMULATION` (`WRITE_SAFE`)
     - `EXPORT_REPLICATION_PACKAGE` (`WRITE_SAFE`)
   - `StepStatus`: `PENDING`, `RUNNING`, `COMPLETED`, `SKIPPED`, `FAILED`, `CANCELLED`
2. **Qualitative Coding & IRR Schemas**:
   - `CodeDefinition`: `code_id`, `label`, `description`, `keywords: list[str]`, `polarity_weight: float` (`-1.0` to `+1.0`).
   - `Codebook`: `name`, `domain`, `codes: list[CodeDefinition]` (with validator ensuring unique `code_id`s).
   - `CodingAnnotation`: `doc_id`, `coder_id` (`"coder_a"` or `"coder_b"`), `code_id`, `quote`, `start_char`, `end_char`, `stance` (`-1.0` to `+1.0`), `confidence` (`0.0` to `1.0`), `rationale`. Includes a validator checking `0 <= start_char < end_char`.
   - `IRRReport`: `total_documents`, `total_codes`, `percent_agreement` (`0.0` to `1.0`), `cohens_kappa` (`-1.0` to `1.0`), `per_code_kappa: dict[str, float]`, `adjudication_needed: list[str]`.
3. **Discourse Graph & Grounded Agent Schemas**:
   - `DiscourseNode`: `node_id`, `node_type` (`"actor"` or `"frame"`), `label`, `weight`, `mean_stance`, `degree_centrality`.
   - `DiscourseEdge`: `source`, `target`, `edge_type` (`"endorsement"` or `"co_occurrence"`), `weight`, `stance`.
   - `SocialAgentProfile`: `agent_id`, `source_doc_id`, `persona_label`, `initial_opinion` (`-1.0` to `+1.0`), `bounded_confidence` (`0.1` to `1.0`), `conviction` (`0.0` to `1.0`), `primary_frames: list[str]`, `empirical_quotes: list[str]`.
4. **Social Simulation & Counterfactual Schemas**:
   - `NetworkTopology`: `"complete"`, `"watts_strogatz"`, `"barabasi_albert"`, `"echo_chamber"`.
   - `InterventionSpec`: `name`, `target_tick`, `opinion_shift` (`-1.0` to `+1.0`), `confidence_boost` (`0.0` to `0.5`), `target_fraction` (`0.0` to `1.0`), `description`.
   - `SimulationTickMetrics`: `tick`, `mean_opinion`, `opinion_std`, `polarization_index` (`0.0` to `1.0`), `consensus_clusters`, `active_edges`.
   - `SimulationComparisonResult`: `seed`, `topology`, `agent_count`, `ticks`, `intervention: InterventionSpec`, `baseline_trajectory: list[SimulationTickMetrics]`, `counterfactual_trajectory: list[SimulationTickMetrics]`, `delta_polarization`, `delta_mean_opinion`, `summary`.

### 5.3 Mathematical & Algorithmic Rigor (What the Builder Implements)
1. **Cohen's $\kappa$ Calculation (`codebook.py`)**:
   - Given binary presence/absence decisions across $N$ documents and $M$ codes by `coder_a` and `coder_b`:
     $$p_o = \frac{\text{agreements}}{\text{total pairs}}, \quad p_e = p_{A,1}p_{B,1} + p_{A,0}p_{B,0}, \quad \kappa = \frac{p_o - p_e}{1 - p_e}$$
     (handling the degenerate $1 - p_e == 0$ case cleanly by returning `1.0`).
2. **Empirically Grounded Agent Compilation (`simulator.py`)**:
   - Each document (or speaker turn) with $k$ qualitative annotations produces a `SocialAgentProfile`:
     - `initial_opinion`: confidence-weighted average of annotation `stance` values in $[-1.0, +1.0]$.
     - `conviction`: normalized density/confidence of primary frame annotations in $[0.15, 0.85]$.
     - `bounded_confidence` ($\epsilon$): $0.65 - 0.35 \times |\text{initial\_opinion}|$ (more extreme actors have narrower openness thresholds, modeling motivated reasoning).
     - `empirical_quotes`: verbatim quotes extracted from the document.
   - If a corpus has fewer than `min_agents` (default `12`) documents, the compiler deterministically bootstraps a stratified population from the empirical distribution of extracted profiles using the fixed `seed` (recording both `source_doc_id` and clone index so provenance is 100% transparent).
3. **Seeded Network Topologies & Bounded-Confidence Dynamics (`simulator.py`)**:
   - Pure-Python, zero-external-C-dependency deterministic graph generators seeded via `random.Random(seed)` for `complete`, `watts_strogatz`, `barabasi_albert`, and `echo_chamber`.
   - At each tick $t \in [1, T]$:
     - Each agent $i$ interacts with neighbors $j \in \mathcal{N}(i)$ whose opinion difference satisfies $|x_i(t) - x_j(t)| \le \epsilon_i$.
     - Opinion update follows conviction-weighted Hegselmann-Krause / DeGroot dynamics:
       $$x_i(t+1) = c_i \cdot x_i(t) + (1 - c_i) \cdot \frac{1}{|\mathcal{N}_{\epsilon}(i)|}\sum_{j \in \mathcal{N}_{\epsilon}(i)} x_j(t)$$
     - At `t == intervention.target_tick` in the **Counterfactual** branch, a deterministic subset (`target_fraction`) of agents receives the framing intervention (`opinion_shift` and `confidence_boost` widening $\epsilon_i$ to foster cross-cutting deliberation).
   - **Polarization Index**: Computed via bimodal dispersion $\text{Pol}(x) = \min(1.0, 2.0 \times \text{std}(x) \times (1 + \text{bimodality\_gap}))$ so a split $[-1, +1]$ population yields near `1.0` and consensus yields `0.0`.
4. **Replication Package Artifacts (`tools.py` & `verifier.py`)**:
   - All outputs are written into `<target_dir>/agoraiq_output/` with collision protection:
     - `sanitized_corpus.jsonl` (PII-redacted text records with SHA-256 hashes of original files)
     - `qualitative_annotations.jsonl` (all span-grounded annotations)
     - `irr_report.json` (Cohen's $\kappa$ and agreement breakdown)
     - `discourse_graph.json` & `discourse_edges.csv` (nodes, edges, centrality)
     - `grounded_agents.json` (compiled empirical agent profiles)
     - `simulation_results.json` (baseline vs. counterfactual trajectories)
     - `replication_report.md` (human-readable Markdown publication appendix with tables and methodology summary)
   - `verify_step_execution` independently checks disk existence, non-zero file size, valid JSON/JSONL parsing, exact quote substring presence, and $\kappa \in [-1.0, 1.0]$.

### 5.4 What Is Left to the Builder
- Internal helper formatting inside `ui.py` and exact wording of sample fieldwork transcripts in `agora demo` (5 realistic computational social science interview/forum documents covering AI governance, climate transition, public health trust, labor automation, and civic deliberation).
- Internal SQLite index names in `storage.py`.
