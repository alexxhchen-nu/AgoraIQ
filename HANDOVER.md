# AgoraIQ — Project Handoff Document (`v0.4.1` → `v0.4.2` / `v0.5.0`)

- **Last Updated**: `2026-11-30T16:05:34-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` (v0.4.1 released, CI green on Python 3.12 & 3.13 + Playwright Chromium)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.4.1`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State on `origin/main`

- **Release `v0.4.1` Live & CI Green (`Run 46518002294`)**:
  - Unified zero-build **Warm Editorial Lab** design system (`src/agoraiq/web/static/tokens.css`, `charts.js`) with Light/Dark theme toggle shared identically by air-gapped `explorer.html` (`src/agoraiq/report_html.py`) and the 5-view FastAPI Local Workbench (`agora serve`).
  - Client-facing **OAuth & Custom API Endpoint** support (`src/agoraiq/llm.py`): `AGORAIQ_API_BASE` / `OPENAI_API_BASE`, optional `AGORAIQ_OAUTH_TOKEN`, `AGORAIQ_MODEL`, Google OAuth ADC (`GOOGLE_APPLICATION_CREDENTIALS`), plus standard API keys.
  - **All 5 Empirical Benchmarks Verified (`docs/benchmark-results.md`)**:
    - Experiment 1: 80-run grounded vs. ungrounded ablation (`3.7×–10.6×` variance reduction).
    - Experiment 2: 6-cell policy deliberation & backfire stress test on `civic_housing_survey`.
    - Experiment 3: 3-dataset deductive coding accuracy & inductive theme discovery (`100.00%` span grounding).
    - Experiment 4: Human-in-the-loop IRR adjudication sensitivity (`41.6%–47.8%` $\Delta\text{Pol}$ shift with immutable `parent_run_id` lineage).
    - Experiment 5: Offline vs. Live LLM parity test on `municipal_ai_hearings` via `openai/google/gemini-3.1-pro-preview` (`Macro F1 = 0.9815`, `Micro F1 = 0.9796`, `Cohen's κ = 0.9712`, `Krippendorff's α = 0.9714`, `100.00%` verbatim span grounding across 51 annotations and 28 zero-fallback calls, `$0.005305` est. cost).
  - **Runnable Bilingual Quickstart Notebook**: `notebooks/agoraiq_quickstart_colab_kaggle.ipynb` with 1-click **Open In Colab** & **Open In Kaggle** badges and plain-language "policy flight simulator" intro in `README.md` & `README.zh-CN.md`.
  - **Quality Gate**: `ruff check src tests` clean (0 warnings, 80-col), `95.31%` statement coverage (`>=90%` gate).

## 2. Local Toolchain Notes

- Use **`mise`** + **`uv`** (`uv venv --python 3.12`, `uv pip install -e ".[dev,web]"`).
- On Windows PowerShell 5.1: use `;` instead of `&&`, and set `AGORAIQ_DB_PATH` inside a writable temp directory when running sandboxed CLI commands.

## 3. Planned Next Focus (`v0.4.2` / `v0.5.0` — Dirty-Data Ingestion Resilience)

Current ingestion lives in `src/agoraiq/pii.py` (`_SUPPORTED_SUFFIXES = {".txt", ".md", ".csv", ".json", ".jsonl"}`, `_TEXT_FIELD_CANDIDATES = ("text", "utterance", "content", "body")`).

Plan and implement with TDD:
1. **HTML & Web-Scraping Noise Sanitization**: strip HTML tags, `<script>`/`<style>` blocks, and boilerplate cleanly while preserving exact character-span grounding against sanitized copies.
2. **Custom Column Mapping**: add `--text-column` (and optional `--speaker-column`, `--group-column`, `--id-column`) across `pii.py`, `tools.py`, `cli.py`, and `web/api.py` so real-world public CSV/JSONL exports (Regulations.gov, Kaggle surveys, Reddit/Polis dumps) parse per-row without requiring manual column renaming.
3. **Optional Rich Document Ingestion & Stricter IRB PII Guidance**: evaluate optional `.pdf` / `.docx` extraction (keeping core dependencies lightweight) and opt-in entity/name redaction warnings for strict IRB compliance.

## 4. Key Reference Paths

- Ingestion & PII: `src/agoraiq/pii.py`
- Benchmarks: `docs/benchmarks-and-use-cases.md`, `docs/benchmark-results.md`
- Engineering log: `WORKLOG.md`
- Agent conventions: `AGENTS.md`
- Bilingual quickstart notebook: `notebooks/agoraiq_quickstart_colab_kaggle.ipynb`

## 5. Suggested Skills for Next Session

- `writing-plans`: draft and approve the TDD implementation plan for dirty-data ingestion before editing code.
- `test-driven-development`: write failing unit & E2E tests for dirty HTML, custom CSV columns, and edge cases first.
- `verification-before-completion`: verify `ruff check src tests` and `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` before reporting completion.
