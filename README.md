<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="AgoraIQ - Spec-Driven Computational Social Science Platform with Empirical Agent Compilation and Causal Twin-World Counterfactuals">
</p>

<p align="center">
  <a href="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml"><img src="https://github.com/alexxhchen-nu/AgoraIQ/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg" alt="Python 3.12+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9d4edd.svg" alt="License MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg" alt="Ruff 80-col Style"></a>
  <img src="https://img.shields.io/badge/version-v0.3.0-7b2cbf.svg" alt="AgoraIQ v0.3.0">
  <img src="https://img.shields.io/badge/IRB%20Privacy-zero%20PII%20leak-0ea5e9.svg" alt="IRB Zero PII Leak">
</p>

<p align="center">
  <b>English</b> · <a href="./README.zh-CN.md">简体中文</a>
</p>

---

## 🔭 Dual Research Surfaces: 4-Tab Air-Gapped Observatory (`explorer.html`) & Local Web Workbench (`agora serve`)

AgoraIQ `v0.3.0` delivers two complementary, zero-CDN interactive research interfaces:

1. **Surface A — Air-Gapped Single-File Observatory (`agoraiq_output/explorer.html`)**: Self-contained HTML artifact ready for peer-review replication packages with 4 interactive tabs:
   - **Twin-World Observatory**: SVG opinion polarization trajectories with dynamics-model & intervention-strategy badges, milestone stepping, paired deliberation cards, and $\Delta\text{Frame Salience}$ bars.
   - **Discourse Belief Network & Agent Inspector**: Interactive SVG Actor $\leftrightarrow$ Frame network graph with node inspection and grounded agent parameters.
   - **IRR Adjudication Queue**: Inspect dual-pass coder disagreements with verbatim character-span highlighting and client-side JSON adjudication export.
   - **Ablation & Evaluation Matrix**: Multi-seed grounded-vs-ungrounded ablation summary table, coding F1/$\kappa$/$\alpha$ KPIs, and client-side CSV/SVG export.
2. **Surface B — Local Interactive FastAPI Web Workbench (`agora serve`)**: Optional `[web]` extra launching a localhost-only (`127.0.0.1:8765`) editorial SPA backed by REST APIs for dataset ingestion, live twin-world simulation previews, branch/run comparisons, ablation & evaluation sweeps, and multi-format export (`html`, `markdown`, `json`, `csv`).

<p align="center">
  <img src="./assets/readme/observatory-proof.png" width="100%" alt="AgoraIQ Twin-World Observatory - Interactive Bounded Confidence Trajectories, Deliberation Transcripts, and Verbatim Qualitative Evidence Grounding">
</p>

---

## Why AgoraIQ? (Solving Core CSS Bottlenecks Beyond First-Gen AI Tools)

First-generation LLM wrappers and role-play frameworks invent agent personas from one-line prompts, assign unverifiable qualitative labels, and produce non-reproducible runs. **AgoraIQ `v0.3.0`** bridges empirical fieldwork and formal multi-agent simulation with mathematical grounding:

| Bottleneck in First-Gen AI | AgoraIQ Methodological Solution | Scientific Artifact |
| :--- | :--- | :--- |
| **Persona Hallucination & Stereotyping** | **Empirically Grounded Agent Compiler**: Compiles initial opinion $x_i(0) \in [-1, 1]$, conviction $c_i \in [0.15, 0.85]$, and openness threshold $\epsilon_i = 0.65 - 0.35\vert x_i(0)\vert$ directly from coded interview quotes (with grounded-vs-ungrounded ablation baselines). | `grounded_agents.json`, `ablation_results.json` |
| **Unchecked Coding & Label Drift** | **Dual-Pass Deductive/Inductive Coding & Eval Harness**: Supports default, custom JSON (`--codebook`), or grounded-theory inductive discovery (`--inductive`), exact character-span verification, Cohen's $\kappa$, Krippendorff's $\alpha$, and Macro/Micro F1. | `irr_report.json`, `evaluation_report.json` |
| **Single-Model Theoretical Lock-In** | **4 Pluggable Opinion Dynamics & 4 Intervention Strategies**: Compare `hegselmann_krause`, `deffuant_weisbuch`, `friedkin_johnsen`, and `backfire_polarization` against `framing_shock`, `bridge_tie_injection`, `hub_inoculation`, and `norm_broadcast` across 4 topologies. | `simulation_results.json` |
| **Micro-Macro Link Blindspots** | **Structured CSV/JSONL Corpora & Bipartite Belief Networks**: Ingests flat or structured row-level corpora + 3 built-in CC0 CSS datasets (`municipal_ai_hearings`, `climate_grid_forum`, `civic_housing_survey`) into Actor $\leftrightarrow$ Frame graphs. | `discourse_graph.json`, `discourse_edges.csv` |
| **IRB Violations & Accidental Overwrites** | **Air-Gapped IRB Privacy & 3-Tier Guardrails**: Non-destructive SHA-256 PII redaction, dry-run previews, collision-safe filenames (`_1`), localhost-only web workbench, and SQLite provenance & experiment audit ledger. | `sanitized_corpus.jsonl`, `~/.agoraiq/provenance.db` |

---

## Architecture & 5-Stage Scientific Pipeline

<p align="center">
  <img src="./assets/readme/pipeline.svg" width="100%" alt="AgoraIQ 5-Stage Scientific Pipeline - Ingestion, Dual-Pass Coding, Discourse Compilation, Twin-World Lab, and Replication Artifacts">
</p>

1. **Structured Ingest & PII Redaction (`pii.py`, `datasets.py`)**: Parses `.txt`, `.md`, `.json`, and structured `.csv`/`.jsonl` corpora (or built-in CC0 benchmarks) with non-destructive PII redaction and SHA-256 provenance.
2. **Deductive or Inductive Qualitative Coding (`codebook.py`, `evaluation.py`)**: Runs dual-pass span-grounded coding with default, custom, or inductively discovered codebooks; evaluates Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, and span fidelity.
3. **Discourse Belief Networks & Agent Compiler (`discourse.py`, `models.py`)**: Builds bipartite actor-frame graphs, computes centrality, and compiles grounded `SocialAgentProfile` populations.
4. **Seeded Twin-World Simulation & Ablation (`dynamics.py`, `simulator.py`, `ablation.py`, `deliberation.py`)**: Executes pluggable dynamics and multi-tick structural interventions across 4 topologies, milestone symbolic-LLM deliberation, and multi-seed factorial ablation sweeps.
5. **Dual Web Surfaces & Provenance (`report_html.py`, `web/`, `tools.py`, `verifier.py`)**: Exports verified Markdown reports, the 4-tab air-gapped `explorer.html`, and serves the local FastAPI Web Workbench backed by SQLite provenance.

---

## Installation

AgoraIQ requires **Python 3.12+**:

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ

# Core + developer test tools
pip install -e ".[dev]"

# Core + developer tools + optional Local FastAPI Web Workbench
pip install -e ".[dev,web]"
```

---

## Quickstart CLI (`agora`)

```bash
# 1. Run the end-to-end 5-stage CSS sandbox demo (deterministic offline)
agora demo --yes

# 2. Run a full study on a built-in CC0 dataset with custom dynamics & intervention
agora run "Compare backfire dynamics under bridge-tie injection" \
  --dir ./housing_study \
  --dataset civic_housing_survey \
  --dynamics backfire_polarization \
  --intervention bridge_tie_injection \
  --duration-ticks 2 \
  --rewire-bridges 4 \
  --ticks 15 --seed 42 --yes --offline

# 3. Run qualitative coding with inductive discovery or a custom JSON codebook
agora code --dir ./my_fieldwork_corpus --inductive --offline
agora code --dir ./my_fieldwork_corpus --codebook ./my_codebook.json --offline

# 4. Run standalone twin-world simulation
agora simulate --dir ./my_fieldwork_corpus \
  --topology watts_strogatz \
  --dynamics deffuant_weisbuch \
  --intervention hub_inoculation \
  --ticks 20 --seed 42

# 5. Evaluate coding quality (F1, Cohen's kappa, Krippendorff's alpha, span fidelity)
agora eval --dataset municipal_ai_hearings --dir ./eval_out --offline

# 6. Run multi-seed & grounded-vs-ungrounded factorial ablation study
agora ablate --dataset climate_grid_forum --dir ./ablation_out \
  --seeds 42,43,44 \
  --topologies echo_chamber,watts_strogatz \
  --dynamics hegselmann_krause,deffuant_weisbuch \
  --interventions framing_shock,bridge_tie_injection \
  --ticks 15

# 7. Export or regenerate the 4-tab air-gapped HTML Observatory
agora report --dir ./housing_study

# 8. Launch the local interactive Web Workbench (strictly localhost by default; pass --allow-remote to override)
agora serve --host 127.0.0.1 --port 8765 --dir .

# 9. Guided wizard & SQLite provenance ledger
agora wizard
agora history --limit 10
```

---

## Replication Package Outputs (`<target_dir>/agoraiq_output/`)

Every run writes self-contained, collision-safe scientific artifacts ready for peer review:

- **`explorer.html`**: 4-tab air-gapped Twin-World Observatory UI (trajectories, discourse network, IRR adjudication queue, ablation/evaluation matrix).
- **`sanitized_corpus.jsonl`**: Non-destructive PII-redacted flat or structured records with source file SHA-256 hashes.
- **`qualitative_annotations.jsonl`**: Span-grounded annotations from dual independent coding passes (`coder_a`, `coder_b`).
- **`irr_report.json`**: Macro and per-construct Cohen's $\kappa$, percentage agreement, and adjudication queue.
- **`discourse_graph.json` & `discourse_edges.csv`**: Bipartite belief network edges, frame co-occurrences, and degree centralities.
- **`grounded_agents.json`**: Empirically compiled agent profiles ($x_i(0)$, $c_i$, $\epsilon_i$, verbatim memory quotes).
- **`simulation_results.json`**: Tick-by-tick baseline and counterfactual trajectories, dynamics/intervention metadata, and milestone deliberation turns.
- **`evaluation_report.json`**: Macro/Micro F1, Cohen's $\kappa$, Krippendorff's $\alpha$, stance MAE, span fidelity, and LLM telemetry.
- **`ablation_results.json`**: Factorial multi-seed grounded-vs-ungrounded ablation cells with mean, std, and 95% confidence intervals.
- **`replication_report.md`**: Publication-ready Markdown methods section and empirical appendix.

---

## Verification & Quality Gate

```bash
# Run complete unit & integration test suite with coverage
CI=true pytest --ignore=tests/e2e --cov=src/agoraiq --cov-report=term-missing

# Run strict code linter (80-character line limit)
ruff check src tests
```

---

## License

This project is licensed under the [MIT License](LICENSE).
