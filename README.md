<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="AgoraIQ - Spec-Driven Computational Social Science Platform with Empirical Agent Compilation and Causal Twin-World Counterfactuals">
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg" alt="Python 3.12+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-9d4edd.svg" alt="License MIT"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg" alt="Ruff 80-col Style"></a>
  <img src="https://img.shields.io/badge/coverage-97%25-10b981.svg" alt="Test Coverage 97%">
  <img src="https://img.shields.io/badge/IRB%20Privacy-zero%20PII%20leak-0ea5e9.svg" alt="IRB Zero PII Leak">
</p>

<p align="center">
  <b>English</b> · <a href="./README.zh-CN.md">简体中文</a>
</p>

---

## 🔭 The Twin-World Observatory (`explorer.html`)

AgoraIQ generates a zero-dependency, self-contained single-file HTML observatory for every study. Open `agoraiq_output/explorer.html` in any browser to inspect multi-agent polarization trajectories, milestone causal shocks, paired symbolic-LLM deliberation transcripts, and verbatim character-span qualitative evidence.

<p align="center">
  <img src="./assets/readme/observatory-proof.png" width="100%" alt="AgoraIQ Twin-World Observatory - Interactive Bounded Confidence Trajectories, Deliberation Transcripts, and Verbatim Qualitative Evidence Grounding">
</p>

> **Key Capabilities in the Observatory:**
> - **SVG Trajectory Timeline**: Track conviction-weighted Hegselmann-Krause opinion clustering across ticks, with interactive milestone jumps ($t=0$ baseline cleavage, $t=5$ counterfactual shock, $t=15$ final equilibrium).
> - **Frame Salience Shifts**: Live bar charts displaying net shifts in qualitative construct salience ($\Delta\text{Frame Salience}$) between Baseline and Counterfactual worlds.
> - **Paired Deliberation Cards**: Side-by-side comparison of Baseline vs. Counterfactual agent arguments at identical simulation ticks.
> - **Character-Span Grounding Inspector**: Click any deliberation card to trace its verbatim source quote in the qualitative transcript with character offset validation.

---

## Why AgoraIQ? (Solving 5 CSS Bottlenecks Beyond First-Gen AI Tools)

First-generation LLM wrappers and role-play frameworks invent agent personas from one-line prompts, assign unverifiable qualitative labels, and produce non-reproducible runs. **AgoraIQ** bridges empirical fieldwork and formal multi-agent simulation with mathematical grounding:

| Bottleneck in First-Gen AI | AgoraIQ Methodological Solution | Scientific Artifact |
| :--- | :--- | :--- |
| **Persona Hallucination & Stereotyping** | **Empirically Grounded Agent Compiler**: Compiles initial opinion $x_i(0) \in [-1, 1]$, conviction $c_i \in [0.15, 0.85]$, and openness threshold $\epsilon_i = 0.65 - 0.35\vert x_i(0)\vert$ directly from coded interview quotes. | `grounded_agents.json` |
| **Unchecked Coding & Label Drift** | **Dual-Pass Grounded Qualitative Coding**: Enforces exact character offsets (`0 <= start_char < end_char`) and verbatim substring verification; computes macro and construct-level **Cohen's $\kappa$** and Percent Agreement. | `irr_report.json`, `qualitative_annotations.jsonl` |
| **Micro-Macro Link Blindspots** | **Bipartite Belief Networks & 4 Social Topologies**: Extracts Actor $\leftrightarrow$ Frame endorsement and Frame $\leftrightarrow$ Frame co-occurrence graphs with degree centrality; embeds agents into `echo_chamber`, `watts_strogatz`, `barabasi_albert`, or `complete` topologies. | `discourse_graph.json`, `discourse_edges.csv` |
| **Lack of Causal Identification** | **Seeded Twin-World Counterfactual Lab**: Runs paired **Baseline World** vs. **Counterfactual Treatment World** (injecting framing interventions at tick $t_k$) under identical random seeds (`--seed 42`), measuring $\Delta\text{Polarization}$ and $\Delta\text{Mean Opinion}$. | `simulation_results.json` |
| **Unanchored Simulation Dialogues** | **Milestone Symbolic-LLM Deliberation & Re-Coding**: Agents synthesize bounded arguments citing verbatim fieldwork memories; automated qualitative re-coders measure causal $\Delta\text{Frame Salience}$. | `explorer.html`, `replication_report.md` |
| **IRB Violations & Accidental Overwrites** | **Air-Gapped IRB Privacy & 3-Tier Guardrails**: SHA-256 non-destructive PII redaction (never overwrites raw transcripts), dry-run previews, collision-safe filenames (`_1`), and SQLite provenance audit log. | `sanitized_corpus.jsonl`, `~/.agoraiq/provenance.db` |

---

## Architecture & 5-Stage Scientific Pipeline

<p align="center">
  <img src="./assets/readme/pipeline.svg" width="100%" alt="AgoraIQ 5-Stage Scientific Pipeline - Ingestion, Dual-Pass Coding, Discourse Compilation, Twin-World Lab, and Replication Artifacts">
</p>

1. **Ingest & PII Redaction (`pii.py`)**: Sanitizes names, emails, phone numbers, and IDs into clean transcripts while preserving verbatim text offsets and SHA-256 hashes of original raw files.
2. **Dual-Pass Qualitative Coding (`codebook.py`)**: Independent passes by `coder_a` and `coder_b` classify spans with character-level accuracy, calculating inter-coder reliability (**Cohen's $\kappa$**) and flagging disagreements for adjudication.
3. **Discourse Belief Networks & Agent Compiler (`discourse.py`, `models.py`)**: Assembles bipartite actor-frame graphs, computes degree centrality, and mathematically compiles grounded agent parameters ($x_i, c_i, \epsilon_i$).
4. **Seeded Twin-World Simulation (`simulator.py`, `deliberation.py`)**: Simulates opinion evolution under bounded-confidence dynamics across 4 network topologies, generating milestone deliberation arguments and re-coding frame salience shifts.
5. **Replication Package & Observatory (`tools.py`, `verifier.py`, `report_html.py`)**: Exports publication-ready Markdown reports and the interactive HTML observatory, verified on disk by post-step safety checks and logged to SQLite.

---

## Installation

AgoraIQ requires **Python 3.12+**:

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ
pip install -e ".[dev]"
```

---

## Quickstart CLI (`agora`)

AgoraIQ provides a unified command-line interface with interactive progress bars and rich terminal formatting:

```bash
# 1. Run the end-to-end 5-stage CSS sandbox demo (generates 5 realistic fieldwork cases)
agora demo --yes

# 2. Run a full plain-English study on your own fieldwork transcripts
agora run "Investigate institutional trust and labor precarity frames" \
  --dir ./my_fieldwork_corpus \
  --topology echo_chamber \
  --seed 42 \
  --yes

# 3. Export or regenerate the Twin-World Observatory HTML dashboard
agora report --dir ./agoraiq_output

# 4. Run standalone qualitative coding and Cohen's kappa IRR analysis
agora code --dir ./my_fieldwork_corpus --offline

# 5. Run standalone twin-world simulation across network topologies
agora simulate --dir ./my_fieldwork_corpus --topology watts_strogatz --ticks 20 --seed 42

# 6. Interactive guided researcher wizard
agora wizard

# 7. Audit SQLite provenance ledger
agora history --limit 10
```

---

## Replication Package Outputs (`<target_dir>/agoraiq_output/`)

Every run writes self-contained, collision-safe scientific artifacts ready for peer review:

- **`explorer.html`**: Interactive, single-file Twin-World Observatory UI (SVG trajectories, deliberation feed, verbatim span grounding inspector).
- **`sanitized_corpus.jsonl`**: Non-destructive PII-redacted text records with source file SHA-256 hashes.
- **`qualitative_annotations.jsonl`**: Span-grounded annotations from dual independent coding passes (`coder_a`, `coder_b`).
- **`irr_report.json`**: Macro and per-construct Cohen's $\kappa$, percentage agreement, and researcher adjudication queue.
- **`discourse_graph.json` & `discourse_edges.csv`**: Bipartite belief network edges, frame co-occurrences, and node degree centralities.
- **`grounded_agents.json`**: Empirically compiled agent profiles ($x_i(0)$, $c_i$, $\epsilon_i$, verbatim memory quotes).
- **`simulation_results.json`**: Tick-by-tick baseline and counterfactual opinion arrays, polarization indices, and milestone deliberation turns.
- **`replication_report.md`**: Publication-ready Markdown methods section and empirical appendix.

---

## Verification & Quality Gate

```bash
# Run complete test suite with coverage
CI=true pytest --cov=src/agoraiq --cov-report=term-missing

# Run strict code linter (80-character line limit)
ruff check src tests
```

---

## License

This project is licensed under the [MIT License](LICENSE).
