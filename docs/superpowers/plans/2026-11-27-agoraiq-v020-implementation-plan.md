# AgoraIQ v0.2.0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (Native mode) and superpowers:test-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `AgoraIQ` to `v0.2.0` with milestone-anchored Symbolic-LLM agent deliberation & post-simulation frame re-coding, an interactive `oil-ui` Twin-World Observatory (`explorer.html` + `agora report`), and a project-native `beautify-github-readme` visual redesign.

**Architecture:** Extend Pydantic schemas (`models.py`) with `DeliberationTurn` and `DeliberationSummary`, add `deliberation.py` integrated into `simulator.py`, build the air-gapped HTML observatory generator in `report_html.py` wired into `tools.py`, `verifier.py`, and `cli.py` (`agora report`), inspect & review screenshots via `oil-ui`'s `shoot.mjs` + subagent reviewers, and produce pure SVG + real screenshot assets under `assets/readme/` audited by `audit_readme.py`.

**Tech Stack:** Python 3.12+, Pydantic v2, Typer, Rich, LiteLLM, Vanilla HTML5/CSS3/SVG/JS (zero-CDN single-file observatory), Ruff (`line-length = 80`), Pytest (`>=90%` coverage).

**Spec:** `docs/superpowers/specs/2026-11-27-agoraiq-v020-deliberation-ui-design.md`

## Global Constraints

- Bump `agoraiq` version to `0.2.0` in `pyproject.toml`, `src/agoraiq/__init__.py`, and `src/agoraiq/ui.py`.
- Ruff `line-length = 80`, zero warnings across `src` and `tests`.
- Pytest coverage `>=90%` across `src/agoraiq`.
- `explorer.html` must be 100% self-contained (no external Google Fonts or CDN scripts) so IRB air-gapped environments render cleanly offline.
- Every task completion is logged in `WORKLOG.md`.

## Review Focus

1. **Duplicate milestone ticks when `ticks` is very small (e.g., `ticks=1` or `target_tick == ticks`)**: `milestone_ticks` must deduplicate while preserving ascending order `[0, ...]`.
2. **Agents with empty `empirical_quotes`**: `deliberation.py` must gracefully fall back to a concise empirical stance descriptor instead of raising `IndexError`.
3. **XSS / HTML injection from raw corpus text inside `explorer.html`**: Embedded JSON data inside `<script id="agora-data" type="application/json">` must escape `</script>` (`<\/script>`) and DOM updates must use `textContent` rather than `innerHTML` for untrusted quote strings.
4. **Backward compatibility with v0.1.0 `SimulationComparisonResult` JSON**: `deliberation: DeliberationSummary | None = None` must default to `None` so existing v0.1.0 artifacts still validate cleanly.
5. **Mobile & desktop viewport legibility in `explorer.html` and README SVGs**: Verified via `shoot.mjs --size desktop,mobile` (zero layout/contrast errors) and `audit_readme.py`.

---

### Task 1: Milestone Symbolic-LLM Deliberation & Frame Re-Coding (`models.py`, `deliberation.py`, `simulator.py`)

**Files:**
- Modify: `pyproject.toml`, `src/agoraiq/__init__.py`, `src/agoraiq/models.py`, `src/agoraiq/simulator.py`
- Create: `src/agoraiq/deliberation.py`
- Test: `tests/test_deliberation.py`

**Interfaces:**
- Produces:
  - `DeliberationTurn`, `DeliberationSummary` in `agoraiq.models`
  - `generate_milestone_deliberation(...) -> DeliberationSummary` in `agoraiq.deliberation`
  - Populated `SimulationComparisonResult.deliberation` from `run_social_simulation(...)`

- [ ] **Step 1: Write failing tests in `tests/test_deliberation.py`**
  Test deduplicated milestone ticks, quote anchoring, empty-quote fallback, deterministic offline reproducibility, live LiteLLM mock + fallback, and post-simulation `delta_frame_salience` re-coding.
- [ ] **Step 2: Run pytest to verify RED failure**
- [ ] **Step 3: Implement schemas, `deliberation.py`, and `simulator.py` integration**
- [ ] **Step 4: Run pytest + ruff to verify GREEN**
- [ ] **Step 5: Update `WORKLOG.md` and commit**

---

### Task 2: `oil-ui` Twin-World Observatory Generator (`report_html.py`), Pipeline Integration & CLI (`agora report`)

**Files:**
- Create: `src/agoraiq/report_html.py`
- Modify: `src/agoraiq/tools.py`, `src/agoraiq/verifier.py`, `src/agoraiq/ui.py`, `src/agoraiq/cli.py`
- Test: `tests/test_report_html.py`

**Interfaces:**
- Produces:
  - `render_observatory_html(corpus_records, annotations, irr, graph, agents, sim) -> str`
  - `agora report --dir <path>` CLI command
  - Automatic `explorer.html` export & disk verification in Step 5 (`EXPORT_REPLICATION_PACKAGE`)

- [ ] **Step 1: Write failing tests in `tests/test_report_html.py`**
  Test HTML generation, `</script>` XSS escaping, offline zero-CDN compliance, Step 5 `explorer.html` verification, and `agora report` CLI execution.
- [ ] **Step 2: Run pytest to verify RED failure**
- [ ] **Step 3: Implement `src/agoraiq/report_html.py` following `oil-ui` Editorial Twin-World Observatory specification, wire into `tools.py`, `verifier.py`, `ui.py`, and `cli.py`**
- [ ] **Step 4: Run `shoot.mjs` on desktop & mobile viewports, dispatch independent `oil-ui` Visual & UX Review subagents, apply refinements, and verify GREEN tests + ruff**
- [ ] **Step 5: Update `WORKLOG.md` and commit**

---

### Task 3: `beautify-github-readme` Project-Native SVG System & Bilingual Homepage Upgrade

**Files:**
- Create: `assets/readme/hero.svg`
- Create: `assets/readme/pipeline.svg`
- Create: `assets/readme/observatory-proof.png`
- Create: `LICENSE`
- Modify: `README.md`, `README.zh-CN.md`, `WORKLOG.md`

- [ ] **Step 1: Author `assets/readme/hero.svg` and `assets/readme/pipeline.svg` (`1200`-unit pure SVG, system typography, project-native twin-world & span-grounding motifs)**
- [ ] **Step 2: Capture clean high-resolution `assets/readme/observatory-proof.png` from verified `explorer.html`**
- [ ] **Step 3: Redesign `README.md` and `README.zh-CN.md` (`Value -> Real Proof -> Beyond NeurIQ Mechanism -> Quickstart -> Architecture`) and add `MIT LICENSE`**
- [ ] **Step 4: Run `audit_readme.py` on both READMEs, visually inspect rendered SVGs/screenshots, run full `CI=true pytest --cov=src/agoraiq` and `ruff check src tests`**
- [ ] **Step 5: Update `WORKLOG.md`, commit, and push `v0.2.0` to `origin/main`**
