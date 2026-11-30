# AgoraIQ — Project Handoff Document (`v0.4.0` → `v0.4.1`)

> **Instructions / 使用说明:** Pull `origin/main` (or paste the block below into your local Antigravity IDE session in `AgoraIQ`) to seamlessly run **Experiment 5 (Offline vs. Live LLM via OAuth / Custom Endpoint)** and cut the **`v0.4.1`** bilingual release.

---

```markdown
Please continue our work on **AgoraIQ** (`https://github.com/alexxhchen-nu/AgoraIQ`) from `main` (currently at `v0.4.0` + post-release OAuth/custom-endpoint & benchmark updates).

**Communication Rule**: Always explain to me in **Chinese (中文)**, and write all code, tests, docstrings, specifications, and technical documentation in **English**.

**Local Toolchain**: I use **`mise`** and **`uv`** in Antigravity IDE. Use `uv venv` / `uv pip install -e ".[dev,web]"` (or `uv run`) instead of plain `pip`.

## 1. Current State Already Live on GitHub (`origin/main`)
- **`v0.4.0` Released & CI Green (Python 3.12 & 3.13 + Playwright Chromium)**:
  - Unified zero-build **Warm Editorial Lab** design system (`src/agoraiq/web/static/tokens.css`, `charts.js`) with Light/Dark theme toggle shared identically by air-gapped `explorer.html` (`src/agoraiq/report_html.py`) and the 5-view FastAPI Local Workbench (`agora serve`).
  - Live Counterfactual Parameter Sandbox (`/api/simulate/preview`), Interactive Discourse Belief Network, and End-to-End IRR Adjudication Loop (SQLite `adjudications` table + `adjudications.json` + immutable `parent_run_id` re-simulation via `POST /api/runs/{run_id}/resimulate`).
  - Client-facing **OAuth & Custom API Endpoint** support in `src/agoraiq/llm.py`:
    - Custom OpenAI-compatible endpoints / local OAuth proxies (e.g., CPA, Ollama, LiteLLM Proxy): `AGORAIQ_API_BASE` (or `OPENAI_API_BASE`), optional `AGORAIQ_OAUTH_TOKEN`, optional `AGORAIQ_MODEL`.
    - Google OAuth / Vertex AI ADC: `GOOGLE_APPLICATION_CREDENTIALS` -> `vertex_ai/gemini-2.5-flash`.
    - Standard API keys: `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `LITELLM_API_KEY`.
  - **449+ tests passing** (`95%+` coverage, `ruff` 80-col clean, 8/8 multi-viewport Light/Dark Playwright audit passing).
- **Docs & Empirical Benchmarks Already Recorded**:
  - Plain-language "AgoraIQ vs. NeurIQ" comparison added to `README.md` and `README.zh-CN.md`.
  - 6 runnable benchmark protocols documented in `docs/benchmarks-and-use-cases.md`.
  - **Experiments 1, 2, 3, and 4** already executed, verified, and recorded in `docs/benchmark-results.md` (Experiment 6 is covered by CI's 449-test suite).

## 2. Immediate Next Task: Run Experiment 5 & Cut `v0.4.1` Bilingual Release
1. **Sync & install locally with `mise` + `uv`**:
   - Ensure Python 3.12+ via `mise` and install editable package via `uv venv && uv pip install -e ".[dev,web]"`.
2. **Run Experiment 5 (Offline Baseline vs. Live LLM Parity Test)** on `municipal_ai_hearings`:
   - Option A (CPA / custom OpenAI-compatible endpoint): set `AGORAIQ_API_BASE`, `AGORAIQ_MODEL`, and optional `AGORAIQ_OAUTH_TOKEN`.
   - Option B (Google OAuth ADC): `gcloud auth application-default login` + `GOOGLE_APPLICATION_CREDENTIALS`.
   - Execute:
     - `uv run agora eval --dataset municipal_ai_hearings --offline --dir ./bench_exp5_offline`
     - `uv run agora eval --dataset municipal_ai_hearings --live    --dir ./bench_exp5_live`
   - Inspect `./bench_exp5_live/agoraiq_output/evaluation_report.json` (Macro/Micro F1, Cohen's kappa, Krippendorff's alpha, Span Grounding Fidelity, and `llm_telemetry` tokens/latency/cost/cache hits).
   - Clean up temporary `./bench_exp5_*` directories after recording verified metrics into `docs/benchmark-results.md` (Section 5).
3. **Cut `v0.4.1` Release**:
   - Bump version to `0.4.1` (`pyproject.toml`, `src/agoraiq/__init__.py`, `README.md`, `README.zh-CN.md`, `WORKLOG.md`, and any version assertions in tests).
   - Verify `ruff check src tests` and `CI=true uv run pytest --cov=src/agoraiq --cov-fail-under=90` pass cleanly.
   - Commit, push to `origin/main`, confirm GitHub Actions CI is green on Python 3.12 & 3.13, tag `v0.4.1`, and publish a **bilingual (English + 简体中文)** GitHub Release via `gh release create v0.4.1`.
```
