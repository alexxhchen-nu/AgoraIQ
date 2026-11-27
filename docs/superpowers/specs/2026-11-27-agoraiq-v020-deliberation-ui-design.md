# AgoraIQ v0.2.0 — Hybrid Symbolic-LLM Deliberation, Interactive Twin-World Observatory (`oil-ui`), & Project-Native README Redesign

- **Date**: 2026-11-27
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Status**: Approved by User (`执行`)
- **Skills Applied**: `brainstorming`, `writing-plans`, `test-driven-development`, `oil-ui` (Light Path), `beautify-github-readme` (README Mode + Pure SVG + Real Interface Proof)

---

## 1. Intent and the Why

First-generation AI cognitive simulation platforms such as **NeurIQ** rely on unanchored role-play prompts where LLM agents converse freely without empirical calibration, mathematical bounded-confidence constraints, or counterfactual causal baselines—leading to stereotype drift and artificial LLM politeness consensus.

**AgoraIQ v0.2.0** closes this final gap by combining **AgoraIQ v0.1.0's** mathematical Hegselmann-Krause / DeGroot twin-world engine with:
1. **Milestone-Anchored Symbolic-LLM Deliberation & Post-Simulation Re-Coding**: At three causal milestones (`t = 0` Initial Cleavage, `t = target_tick` Counterfactual Intervention, and `t = ticks` Final Equilibrium), agents generate deliberation utterances strictly bounded by their numerical opinion $x_i(t)$, openness $\epsilon_i(t)$, and verbatim fieldwork memory quotes (`empirical_quotes`), followed by automated re-coding via `codebook.py` to measure frame salience shifts (`delta_frame_salience`).
2. **Interactive Single-File Twin-World Observatory (`explorer.html` + `agora report`)**: Designed with `oil-ui`, enabling researchers to scrub across milestones, compare Baseline Echo Chamber vs. Counterfactual Deliberation dialogues side-by-side, inspect polarization curves, and trace every agent statement back to its exact fieldwork character span `[start_char:end_char]`.
3. **Project-Native GitHub Homepage Visual Upgrade (`beautify-github-readme`)**: Full redesign of `README.md` and `README.zh-CN.md` with custom `1200`-unit pure SVG diagrams (`assets/readme/hero.svg`, `assets/readme/pipeline.svg`) paired immediately with a real browser screenshot (`assets/readme/observatory-proof.png`) of the interactive observatory.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Deterministic Offline + Live LiteLLM Deliberation (`simulator.py` / `deliberation.py`)**:
  - Produce `DeliberationTurn` records (`tick`, `world`, `agent_id`, `source_doc_id`, `persona_label`, `opinion`, `bounded_confidence`, `primary_frame`, `anchored_quote`, `utterance`) for both `"baseline"` and `"counterfactual"` worlds at milestone ticks `[0, target_tick, ticks]`.
  - Re-code generated utterances with `default_css_codebook()` to compute `DeliberationRecodingSummary` (`baseline_frame_counts`, `counterfactual_frame_counts`, `delta_frame_salience`, `bridging_gain`).
- **Self-Contained Interactive Observatory (`exporter.py` + `agora report` + Step 5 auto-export)**:
  - Export `<target_dir>/agoraiq_output/explorer.html` with zero external CDN dependencies (works 100% air-gapped offline).
  - Follow `oil-ui` Editorial Twin-World Observatory aesthetic: `#FAF9F6` warm archival paper ground, `#16151A` deep ink, `#6D28D9` royal academic purple (counterfactual deliberation), `#B45309` warm ochre-amber (baseline echo-chamber cleavage), single-row research header, interactive milestone scrubber (`Tick 0` / `Intervention` / `Final`), synchronized SVG polarization divergence chart, side-by-side dialogue stream, and clickable verbatim fieldwork span drawer/inspector.
- **GitHub README Redesign (`README.md`, `README.zh-CN.md`, `assets/readme/*`)**:
  - `assets/readme/hero.svg` (Pure SVG, `1200x360`, semantic `<title>`/`<desc>`, `>=18` unit labels).
  - `assets/readme/observatory-proof.png` (Real headless-browser desktop capture of `explorer.html`).
  - `assets/readme/pipeline.svg` (Pure SVG 5-stage CSS empirical-to-counterfactual architecture diagram).
  - Validated with `audit_readme.py` and `shoot.mjs`.

### Non-Goals
- Requiring external web servers or React build toolchains for researchers to open `explorer.html`.
- Running unconstrained multi-turn LLM chat at every intermediate sub-tick.

### Anti-Goals
- Decorative stock illustrations, glowing AI brain clichés, or fabricated metrics.
- Breaking v0.1.0 CLI backward compatibility or dropping test coverage below `90%`.

---

## 3. Selected Architecture & Interfaces

### 3.1 Schema Additions (`src/agoraiq/models.py`)
- `DeliberationTurn`: `tick: int`, `world: Literal["baseline", "counterfactual"]`, `agent_id: str`, `source_doc_id: str`, `persona_label: str`, `opinion: float`, `bounded_confidence: float`, `primary_frame: str`, `anchored_quote: str`, `utterance: str`.
- `DeliberationSummary`: `milestone_ticks: list[int]`, `turns: list[DeliberationTurn]`, `baseline_frame_counts: dict[str, int]`, `counterfactual_frame_counts: dict[str, int]`, `delta_frame_salience: dict[str, int]`.
- Extend `SimulationComparisonResult` with optional default-populated `deliberation: DeliberationSummary | None = None` (preserving full backward compatibility with v0.1.0 serialized JSON).

### 3.2 Grounded Deliberation & Re-Coding (`src/agoraiq/deliberation.py`)
- `generate_milestone_deliberation(agents, baseline_states, counterfactual_states, intervention, ticks, seed=42, force_offline=False) -> DeliberationSummary`
- Selects 4 representative focal agents spanning the empirical stance spectrum (most negative skeptic, moderate-skeptic, moderate-reformist, most positive reformist) so every milestone contrasts cross-cutting voices clearly.
- Offline mode synthesizes natural, non-repetitive CSS utterances anchored to each agent's `anchored_quote`, `primary_frame`, and numerical `opinion` / `bounded_confidence` shift; live mode calls `litellm.completion` with deterministic fallback.
- Runs deductive qualitative coding over the baseline vs. counterfactual final-milestone utterances to compute `delta_frame_salience`.

### 3.3 Observatory HTML Generator (`src/agoraiq/report_html.py`) & CLI (`agora report`)
- `render_observatory_html(corpus_records, annotations, irr, graph, agents, sim) -> str`
- Integrated into `ActionType.EXPORT_REPLICATION_PACKAGE` (`tools.py` & `verifier.py`) so `agora demo --yes` and `agora run` automatically emit both `replication_report.md` and `explorer.html`, plus standalone `agora report --dir <path>` CLI command.
