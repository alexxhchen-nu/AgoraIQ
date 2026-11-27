# 🏛️ AgoraIQ

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-7b2cbf.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-9d4edd.svg)](LICENSE)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff%20(80%20cols)-c77dff.svg)](https://github.com/astral-sh/ruff)

**English** | [简体中文](README.zh-CN.md)

**AgoraIQ** (*Agora* + *IQ*) is a next-generation **Computational Social Science (CSS)** platform that unifies **non-destructive IRB PII redaction**, **audit-grade dual-pass qualitative coding (with exact character-span grounding and Cohen's $\kappa$)**, **bipartite discourse belief networks**, **empirically grounded agent compilation**, and **seeded twin-world counterfactual social simulations** under a 3-tier safety guardrail kernel.

---

## Why AgoraIQ? (Solving 5 CSS Bottlenecks Beyond First-Gen AI Tools)

First-generation LLM wrappers and cognitive role-play tools suffer from unanchored persona stereotypes, unverifiable coding labels, and non-reproducible runs. **AgoraIQ** bridges qualitative fieldwork and formal multi-agent social simulation:

1. **Empirically Grounded Agent Compiler (`Corpus -> Agent`)**: Instead of inventing personas from one-line prompts, AgoraIQ mathematically compiles every `SocialAgentProfile`—initial opinion $x_i(0) \in [-1, 1]$, conviction $c_i \in [0.15, 0.85]$, bounded-confidence openness threshold $\epsilon_i = 0.65 - 0.35|x_i(0)|$, and verbatim memory quotes—directly from coded qualitative fieldwork data.
2. **Audit-Grade Qualitative Coding & Cohen's $\kappa$ IRR**: Every `CodingAnnotation` enforces strict character-offset invariants (`0 <= start_char < end_char`) and exact substring verification against the source document. Independent `coder_a` and `coder_b` passes automatically compute macro and per-construct **Cohen's $\kappa$** and **Percent Agreement**, flagging disagreements for researcher adjudication.
3. **Micro-to-Macro Discourse Networks & 4 Canonical Topologies**: Extracts `Actor <-> Frame` endorsement and `Frame <-> Frame` co-occurrence graphs with node degree centrality, then embeds compiled agents into `echo_chamber`, `watts_strogatz` (small-world), `barabasi_albert` (scale-free), or `complete` social networks.
4. **Seeded Twin-World Counterfactual Lab**: Runs paired **Baseline World** vs. **Counterfactual Treatment World** (injecting deliberative/framing shocks at tick $t_k$) under the exact same pseudorandom seed (`--seed 42`) via conviction-weighted Hegselmann-Krause / DeGroot bounded-confidence dynamics, measuring $\Delta\text{Polarization}$ and $\Delta\text{Mean Opinion}$.
5. **IRB Privacy Compliance, 3-Tier Safety Guardrails & Offline Reproducibility**:
   - **Non-Destructive PII Redaction**: Masks emails, phone numbers, SSN/IDs, and handles into sanitized JSONL copies with SHA-256 hashes—**never** modifying primary raw fieldwork files in place.
   - **Zero-Config Deterministic Offline Engine + Optional Live LiteLLM**: Runs 100% air-gapped with zero API keys (bit-for-bit reproducible), while seamlessly upgrading to `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY` via `litellm` when present.
   - **Risk-Tiered Orchestration & Post-Step Disk Verification (`[✓] Verified`)**: Enforces `READ_ONLY`, `WRITE_SAFE` (dry-run preview + `_1` collision protection), and `DESTRUCTIVE` (mandatory confirmation even under `--yes`) guardrails, logged to `~/.agoraiq/provenance.db` (SQLite).

---

## Architecture & 5-Stage Pipeline

```mermaid
flowchart LR
    A["1. Ingest & PII Redact\n(SHA-256 + Non-Destructive)"] --> B["2. Dual-Pass Qual Coding\n(Span Offsets + Cohen's κ)"]
    B --> C["3. Discourse Graph & Compiler\n(Centrality + Grounded Agents)"]
    C --> D["4. Twin-World Simulation\n(Baseline vs Counterfactual)"]
    D --> E["5. Replication Package\n([✓] Verified + SQLite Ledger)"]
```

---

## Installation

Requires **Python 3.12+**:

```bash
git clone https://github.com/alexxhchen-nu/AgoraIQ.git
cd AgoraIQ
pip install -e ".[dev]"
```

---

## Quickstart CLI (`agora`)

### 1. Zero-Config End-to-End CSS Sandbox Demo
Generates 5 realistic fieldwork transcripts (AI governance, warehouse automation, climate transition, public health skepticism, civic assemblies) and executes all 5 verified pipeline stages:

```bash
agora demo --yes
```

### 2. Run Custom Plain-English CSS Study
```bash
agora run "Analyze institutional trust and labor precarity frames" \
  --dir ./my_fieldwork_corpus \
  --topology echo_chamber \
  --seed 42 \
  --yes
```

### 3. Modular Subcommands
```bash
# Dual-pass qualitative coding + Cohen's kappa IRR report only
agora code --dir ./my_fieldwork_corpus --offline

# Seeded twin-world social simulation across topologies
agora simulate --dir ./my_fieldwork_corpus --topology watts_strogatz --ticks 20 --seed 42

# Interactive guided researcher wizard
agora wizard

# Inspect auditable SQLite provenance ledger
agora history --limit 10
```

---

## Replication Package Outputs (`<target_dir>/agoraiq_output/`)

Every run writes collision-safe, independently verified research artifacts:
- `sanitized_corpus.jsonl` — PII-redacted texts with SHA-256 hashes of untouched source files
- `qualitative_annotations.jsonl` — Exact character-span grounded annotations from `coder_a` and `coder_b`
- `irr_report.json` — Macro and per-code Cohen's $\kappa$, percent agreement, and adjudication list
- `discourse_graph.json` & `discourse_edges.csv` — Actor-frame & frame-frame network with degree centrality
- `grounded_agents.json` — Mathematically compiled `SocialAgentProfile` population
- `simulation_results.json` — Tick-by-tick Baseline vs. Counterfactual opinion & polarization trajectories
- `replication_report.md` — Publication-ready Markdown methods & results appendix

---

## Development & Quality Gate

```bash
CI=true pytest --cov=src/agoraiq
ruff check src tests
```

## License

MIT License.
