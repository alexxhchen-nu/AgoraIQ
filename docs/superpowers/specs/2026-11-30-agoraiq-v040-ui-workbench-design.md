# AgoraIQ v0.4.0 — Unified Editorial Design System, Interactive Visualization Suite, Live Counterfactual Sandbox & End-to-End IRR Adjudication Workbench

- **Date**: `2026-11-30`
- **Repository**: `alexxhchen-nu/AgoraIQ`
- **Package Version**: `0.4.0`
- **Status**: `Approved Design Spec`

---

## 1. Intent and the Why

AgoraIQ `v0.3.0` shipped an upgraded 4-tab air-gapped HTML observatory (`explorer.html`, ~2,255 lines in `src/agoraiq/report_html.py`) alongside an initial FastAPI Local Research Workbench (`agora serve`, ~940 lines across `src/agoraiq/web/static/`). While `explorer.html` is visually rich, `agora serve` remains a utilitarian form-and-table preview, and the two surfaces duplicate CSS tokens and chart rendering logic instead of sharing a single source of truth.

AgoraIQ `v0.4.0` unifies both research surfaces into a cohesive, publication-grade Computational Social Science (CSS) visual experience—keeping **100% zero-CDN / air-gapped offline execution** and **zero Node.js build dependencies**—while closing three critical interactive research gaps:

1. **Unified Warm Editorial Lab Design System (Light + Dark Themes)**: Refine the existing warm-paper editorial aesthetic (`#FAF9F6`, violet `#6D28D9` counterfactual, amber `#B45309` baseline, teal `#0F766E` positive) with disciplined typographic hierarchy, `tabular-nums` metric alignment, restrained dividers, and a persistent **Light / Dark theme toggle** shared identically by `agora serve` and `explorer.html`.
2. **Publication-Grade Interactive SVG Visualization Suite**: Share a single zero-build vanilla JS chart engine (`charts.js`) across both surfaces providing:
   - Interactive Twin-World SVG Polarization Trajectory with hover crosshair/tooltips, play/pause + scrubbable tick slider, shock-window shading, and dynamics/intervention badges.
   - Interactive Discourse Belief Network (`Actor <-> Frame`) SVG graph with pan/zoom, frame/cluster filtering, and click-to-inspect grounded agent parameter cards + verbatim quotes.
   - Ablation & Evaluation charts with 95% confidence interval (CI) error bars and factorial comparison heatmaps.
3. **Live Counterfactual Parameter Sandbox**: Elevate `agora serve`'s Twin-World view into an interactive laboratory backed by `/api/simulate/preview` where researchers adjust `dynamics_model`, `intervention` strategy, `topology`, `ticks`, `shock_tick`, `duration_ticks`, `rewire_bridges`, and `seed` via live controls and immediately see Baseline vs. Counterfactual trajectories and $\Delta\text{Polarization}$ update.
4. **End-to-End IRR Adjudication Loop (Immutable Provenance)**: Persist Coder A vs. Coder B adjudication decisions in SQLite (`adjudications` table) and `agoraiq_output/adjudications.json`, expose `GET/POST /api/runs/{run_id}/adjudications`, and provide a one-click **"Re-compile & Re-simulate with Adjudications"** action (`POST /api/runs/{run_id}/resimulate`) that keeps the original run immutable and creates a linked child run for full scientific provenance.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **U1 — Zero-Build Shared Design Assets**: Extract shared `tokens.css` (Light + Dark Warm Editorial Lab tokens, typography, layout primitives) and `charts.js` (pure vanilla JS SVG chart renderers + interactive controls) as a single source of truth served by `agora serve` (`/static/tokens.css`, `/static/charts.js`) and inlined verbatim by `report_html.py` into self-contained `explorer.html`.
- **U2 — Light / Dark Theme Toggle**: Accessible header toggle in both `agora serve` and `explorer.html` with `data-theme="light" | "dark"`, CSS custom properties, high-contrast WCAG AA palette in both modes, and `localStorage` persistence with graceful fallback in sandboxed/file origins.
- **U3 — Publication-Grade SVG Chart Suite**:
  - Twin-World Polarization Trajectory (hover tooltips, scrubbable tick timeline + play/pause, shock-window annotation, adaptive Y-axis, SVG export).
  - Discourse Belief Network (zoom/pan, filter by actor/frame/min-degree, node inspector with grounded agent profile & verbatim quote links).
  - Ablation & Evaluation Visuals (grouped bar / dot-and-whisker chart with 95% CI error bars + topology × dynamics heatmap).
- **U4 — Live Counterfactual Parameter Sandbox (`agora serve`)**: Interactive control deck wired to `POST /api/simulate/preview` with debounced updates, side-by-side Baseline vs. Counterfactual KPI deltas ($\Delta\text{Polarization}$, $\Delta\text{Mean Opinion}$), and synchronized SVG trajectory rendering.
- **U5 — End-to-End IRR Adjudication & Immutable Re-Simulation**:
  - SQLite `adjudications` table in `ProvenanceStorage` keyed by `(run_id, doc_id, code_id)` with `decision`, `adjudicator_note`, and `updated_at`.
  - Synced `agoraiq_output/adjudications.json` artifact alongside workspace runs.
  - `GET /api/runs/{run_id}/adjudications`, `POST /api/runs/{run_id}/adjudications`, and `POST /api/runs/{run_id}/resimulate` (creates a new linked run with `parent_run_id` metadata while keeping the source run strictly immutable).
  - Interactive IRR Adjudication Queue tab in `agora serve` with verbatim context highlighting, Coder A / Coder B / Reject / Custom decisions, notes, save confirmation, and one-click re-simulation.
  - `explorer.html` retains offline client-side adjudication with JSON export.
- **U6 — Visual Verification, Proof Screenshots & Bilingual Docs**:
  - Headless browser verification across desktop (`1440×900`) and mobile (`390×844`) viewports in both **Light** and **Dark** themes: zero console errors, zero uncaught page errors, zero horizontal overflow, zero external network requests.
  - Updated proof screenshots in `assets/readme/` (`observatory-proof.png` and `workbench-proof.png`) embedded in bilingual `README.md` and `README.zh-CN.md`, plus `WORKLOG.md` update and version bump to `0.4.0`.

### Non-Goals & Anti-Goals
- **Zero External CDN / Zero Network Assets**: Neither `explorer.html` nor `agora serve` may reference any external URL (`http://`, `https://`, `//cdn...`) in `<script>`, `<link>`, `@import`, or `<img>`. All existing zero-CDN checks in `verifier.py` and `tests/e2e/` MUST continue to pass.
- **No Node.js Build Requirement for Users**: Installing `agoraiq` via `pip install -e ".[dev,web]"` must remain pure Python with zero frontend bundler requirement.
- **No Breaking Changes to Existing CLI, Schemas, or API Contracts**: All 305 existing unit, integration, and 5-tier E2E tests must remain green (with additive schema/API extensions and backward-compatible defaults).
- **No Destructive Mutation of Historical Runs**: Re-simulating after IRR adjudication MUST create a new run rather than overwriting the original run's artifacts or provenance record.
- **Strict XSS & Path-Traversal Containment**: All dynamic text inserted into DOM/SVG must use safe escaping (`textContent` / safe HTML escaping); `_safe_json_embed` must continue escaping `<`, `>`, `&`, `\u2028`, `\u2029`; all new API endpoints must preserve `_resolve_no_loop` and workspace containment on Python 3.12 and 3.13+.

---

## 3. Architecture & Technical Design

### 3.1 Shared Zero-Build UI Assets (`src/agoraiq/web/static/`)
- `tokens.css`: Shared Warm Editorial Lab design tokens for `[data-theme="light"]` (default) and `[data-theme="dark"]`, typography (`--serif`, `--sans`, `--mono`, `font-variant-numeric: tabular-nums`), spacing, elevation, status badges, and responsive breakpoints.
- `charts.js`: Pure vanilla JS UMD/window-scoped module (`window.AgoraCharts`) exposing deterministic, XSS-safe SVG renderers:
  - `renderTrajectoryChart(container, data, options)`: Dual-series Baseline (amber dashed/solid) vs. Counterfactual (violet solid) SVG chart with shock window shading, interactive hover tooltip, active tick cursor, and accessible ARIA labels.
  - `renderDiscourseNetwork(container, graphData, options)`: Interactive bipartite `Actor <-> Frame` SVG layout with zoom/pan controls, degree/type filter, node selection callback, and legend.
  - `renderAblationChart(container, ablationData, options)`: Dot-and-whisker / bar chart with 95% CI error bars + compact topology × dynamics matrix heatmap.
  - `applyTheme(theme)` / `initThemeToggle(buttonEl)`: Synchronized Light/Dark theme controller.
- `report_html.py`: Reads `tokens.css` and `charts.js` via `importlib.resources` (with local filesystem fallback) and inlines them directly into `explorer.html`, preserving 100% air-gapped single-file portability while eliminating visual/chart drift from `agora serve`.
- `web/api.py`: Serves `/static/tokens.css`, `/static/charts.js`, `/static/styles.css`, and `/static/app.js` with strict `Cache-Control: no-store` / safe content types.

### 3.2 Backend Extensions for IRR Adjudication & Re-Simulation
- **`src/agoraiq/storage.py`**:
  - Add `adjudications` table (idempotent `CREATE TABLE IF NOT EXISTS`):
    - `run_id TEXT NOT NULL`, `doc_id TEXT NOT NULL`, `code_id TEXT NOT NULL`, `decision TEXT NOT NULL`, `note TEXT NOT NULL DEFAULT ''`, `updated_at TEXT NOT NULL`, `PRIMARY KEY (run_id, doc_id, code_id)`.
  - Methods: `upsert_adjudications(run_id, items)` and `list_adjudications(run_id) -> list[dict]`.
- **`src/agoraiq/models.py` & `src/agoraiq/web/schemas.py`**:
  - `AdjudicationDecision`: `doc_id`, `code_id`, `decision` (`"accept_coder_a" | "accept_coder_b" | "accept_both" | "reject" | "custom"`), `resolved_stance: float | None`, `note: str = ""`, `updated_at: str`.
  - `AdjudicationBatchRequest` / `AdjudicationBatchResponse`.
  - `ResimulateRequest` (optional overrides for `dynamics_model`, `intervention`, `topology`, `ticks`, `seed`) & `ResimulateResponse` (`parent_run_id`, `new_run_id`, `applied_adjudications`, `simulation`, `report_path`).
- **`src/agoraiq/web/api.py`**:
  - `GET /api/runs/{run_id}/adjudications`: Returns persisted adjudications for `run_id` (404 if unknown run).
  - `POST /api/runs/{run_id}/adjudications`: Validates decisions, persists to SQLite, and writes sanitized `adjudications.json` inside the run's validated workspace output directory (when within `workspace_root`).
  - `POST /api/runs/{run_id}/resimulate`: Loads the source run's coded annotations + persisted adjudications, applies adjudicated overrides deterministically, recompiles `SocialAgentProfile`s, runs the twin-world simulation, writes collision-safe artifacts, and records a new immutable run in SQLite linked to `parent_run_id`.

### 3.3 Upgraded Local Web Workbench (`agora serve`) Layout
Five cohesive views under a refined editorial topbar (brand + version + air-gapped badge + KPI strip + Light/Dark toggle):
1. **Studio & Runner**: Dataset cards with corpus preview, pipeline runner form, and recent Run Ledger.
2. **Twin-World Observatory & Live Sandbox**: Full interactive trajectory chart (scrubbable tick + play/pause + hover tooltip), paired deliberation cards, $\Delta\text{Frame Salience}$ bars, AND a live Counterfactual Parameter Sandbox deck wired to `/api/simulate/preview`.
3. **Discourse Network & Agent Inspector**: Interactive SVG `Actor <-> Frame` graph with filter/zoom + grounded agent profile cards and verbatim quote grounding drawer.
4. **IRR Adjudication Queue**: Live Coder A vs. Coder B disagreement cards with highlighted verbatim context, one-click decision buttons, researcher notes, persistent Save, and one-click **"Re-compile & Re-simulate"** creating a new linked run.
5. **Ablation, Eval & Compare Lab**: Interactive CI error-bar & heatmap visualizations for `/api/ablation` and `/api/eval`, plus multi-run side-by-side comparison and HTML/Markdown/CSV/JSON export.

---

## 4. Verification & Acceptance Criteria

1. **Automated Test Suite**:
   - All existing 305 unit, integration, and 5-tier E2E tests pass without regression.
   - New unit/integration/E2E tests covering: shared asset serving & inlining, `adjudications` SQLite persistence, `GET/POST /api/runs/{run_id}/adjudications`, `POST /api/runs/{run_id}/resimulate` (including immutability of parent run & path-traversal safety), and Light/Dark + chart hooks in `explorer.html`.
   - Total coverage `>= 90%` across `src/agoraiq`, `ruff check src tests` clean (80-char line length), Python 3.12 & 3.13 compatible.
2. **Headless Browser Multi-Viewport Audit**:
   - Desktop (`1440×900`) and Mobile (`390×844`), both **Light** and **Dark** themes, for both `explorer.html` and live `agora serve`:
     - `0` console errors, `0` uncaught exceptions, `0` horizontal overflow, `0` external network requests.
   - Capture updated proof screenshots in `assets/readme/`.
3. **Documentation & Release Readiness**:
   - Version bumped to `0.4.0` in `pyproject.toml` and `src/agoraiq/__init__.py`.
   - Bilingual `README.md` & `README.zh-CN.md` updated with `v0.4.0` features and refreshed proof screenshots; `WORKLOG.md` updated.
