# AgoraIQ — Project Handoff Document

> **Instructions / 使用说明:** Copy the entire block below (or attach this `HANDOVER.md` file) and paste it into your new **AgoraIQ** Project conversation!
> 复制下方完整代码块（或直接上传本 `HANDOVER.md` 文件）并粘贴到您新建的 **AgoraIQ** 项目会话中即可无缝继续！

---

```markdown
Please execute this handoff for **AgoraIQ** (`https://github.com/alexxhchen-nu/AgoraIQ`), our next-generation **Computational Social Science (CSS)** platform built with the **Superpowers** Spec-Driven & TDD methodology.

**Communication Rule**: Always explain to me in **Chinese (中文)**, and write all code, tests, docstrings, specifications, and technical documentation in **English**.

## 1. Repository & Context Already Live on GitHub
The public GitHub repository **`alexxhchen-nu/AgoraIQ`** (`https://github.com/alexxhchen-nu/AgoraIQ`) has already been created and pushed (`main` branch, commit `7ae1ea1`) containing our approved **Superpowers Brainstorming Design Spec** and **TDD Implementation Plan**:
- **Approved Design Spec**: `docs/superpowers/specs/2026-11-26-agoraiq-design.md`
- **Approved Implementation Plan**: `docs/superpowers/plans/2026-11-26-agoraiq-implementation-plan.md`

If `alexxhchen-nu/AgoraIQ` is not yet cloned into the current workspace directory, clone `https://github.com/alexxhchen-nu/AgoraIQ.git` (or pull `origin main`) right away.

## 2. Install the Superpowers Skills Plugin
Clone `https://github.com/obra/superpowers` to `~/.gemini/config/plugins/superpowers` and register its core skills (`brainstorming`, `writing-plans`, `test-driven-development`) via `save_skill`.

## 3. Core Mission: How AgoraIQ Solves the 5 CSS Problems NeurIQ Could Not
**AgoraIQ** (*Agora* + *IQ*) is designed to solve five fundamental methodological bottlenecks in **Computational Social Science (CSS)** that first-generation AI cognitive tools like **NeurIQ** fail to address:
1. **Eliminating Persona Hallucination & Stereotypes (`Empirically Grounded Agent Compiler`)**: Instead of inventing agent personas from one-line role-play prompts, AgoraIQ mathematically compiles every `SocialAgentProfile` (initial opinion $x_i(0) \in [-1, 1]$, conviction $c_i \in [0.15, 0.85]$, bounded-confidence openness threshold $\epsilon_i = 0.65 - 0.35|x_i(0)|$, and verbatim memory quotes) directly from coded qualitative fieldwork data.
2. **Audit-Grade Qualitative Coding with Character-Span Grounding & Inter-Coder Reliability (`Cohen's kappa`)**: Every qualitative annotation enforces exact character offsets (`0 <= start_char < end_char`) and verbatim substring verification against the source document. A dual-pass independent coding engine (`coder_a` vs. `coder_b`) automatically computes per-code and macro **Cohen's $\kappa$** and **Percent Agreement** (`irr_report.json`) and flags disagreements for researcher adjudication.
3. **Bridging the Micro-to-Macro Link (`Discourse Belief Networks + 4 Social Topologies`)**: Extracts bipartite `Actor/Document` $\leftrightarrow$ `Discourse Frame` networks with degree centrality (`discourse_graph.json`, `discourse_edges.csv`) and embeds compiled agents into four canonical social network topologies: `echo_chamber`, `watts_strogatz` (small-world), `barabasi_albert` (scale-free), and `complete`.
4. **Causal & Counterfactual Identification (`Seeded Twin-World Counterfactual Lab`)**: Runs paired **Baseline World** vs. **Counterfactual Treatment World** (injecting a framing/norm intervention at tick $t_k$) under the exact same pseudorandom seed (`seed=42`) using conviction-weighted Hegselmann-Krause / DeGroot bounded-confidence dynamics, measuring $\Delta\text{Polarization}$ and $\Delta\text{Mean Opinion}$ across ticks.
5. **IRB Privacy Compliance, Risk-Tiered Guardrails & Air-Gapped Reproducibility**:
   - **Non-Destructive PII Redaction (`pii.py`)**: Automatically redacts emails, phone numbers, and personal IDs into sanitized copies with SHA-256 source hashes—never modifying primary raw fieldwork files in place.
   - **Zero-Config Deterministic Offline Engine**: Works 100% offline with zero API keys (bit-for-bit reproducible for any `--seed`), while seamlessly supporting live LLMs via `litellm` when an API key is configured.
   - **3-Tier Safety Guardrails & Post-Step Disk Verification (`[✓] Verified`)**: Preserves `READ_ONLY` (auto-run), `WRITE_SAFE` (dry-run preview panel + `_1` collision protection), and `DESTRUCTIVE` (mandatory human approval) guardrails, verified on disk by `verify_step_execution` and logged to `~/.agoraiq/provenance.db` (SQLite).

## 4. Execute the Approved 5-Task TDD Plan (`Native` Execution Mode)
Read `docs/superpowers/specs/2026-11-26-agoraiq-design.md` and `docs/superpowers/plans/2026-11-26-agoraiq-implementation-plan.md`, then implement all 5 tasks in `Native` mode:
- **Task 1**: `pyproject.toml` (`agoraiq` v0.1.0, CLI entrypoint `agora = "agoraiq.cli:app"`, `ruff` `line-length = 80`), `.gitignore`, `src/agoraiq/__init__.py`, `src/agoraiq/models.py`, `src/agoraiq/storage.py`, and `tests/test_models_and_storage.py`.
- **Task 2**: `src/agoraiq/pii.py`, `src/agoraiq/codebook.py`, and `tests/test_pii_and_codebook.py`.
- **Task 3**: `src/agoraiq/discourse.py`, `src/agoraiq/simulator.py`, and `tests/test_discourse_and_simulator.py`.
- **Task 4**: `src/agoraiq/tools.py`, `src/agoraiq/verifier.py`, `src/agoraiq/planner.py`, and `tests/test_tools_verifier_planner.py`.
- **Task 5**: `src/agoraiq/ui.py`, `src/agoraiq/orchestrator.py`, `src/agoraiq/cli.py` (`agora run`, `agora demo`, `agora code`, `agora simulate`, `agora wizard`, `agora history`), bilingual `README.md` & `README.zh-CN.md`, and `tests/test_orchestrator_and_cli.py`.

## 5. Run, Verify & Push to `origin/main`
1. Install package: `pip install -e ".[dev]"`
2. Run test suite & linter: `CI=true pytest --cov=src/agoraiq` (target `>=90%` coverage) and `ruff check src tests` (zero warnings, 80-char line length).
3. Run a live end-to-end execution of `agora demo --yes` and present the resulting Cohen's $\kappa$ IRR report, discourse graph metrics, and Baseline vs. Counterfactual polarization trajectories (explained in Chinese).
4. Commit and push all files to `https://github.com/alexxhchen-nu/AgoraIQ` (`main`).
```
