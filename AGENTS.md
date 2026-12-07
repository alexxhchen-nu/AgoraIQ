# AGENTS.md — Repository Conventions for AI Agents

This file defines mandatory operating rules for every coding agent working on **AgoraIQ**.

## 1. Session Start Protocol

1. Read `HANDOVER.md` and the latest entry in `WORKLOG.md` before proposing changes.
2. Check `git status` and `git log --max-count=5 --oneline` to confirm current branch and HEAD.

## 2. Mandatory Session End & Handoff Protocol

Before finishing any meaningful work session or cutting a release, **always**:
1. **Update `HANDOVER.md` with an explicit ISO-8601 timestamp** (`Last Updated: YYYY-MM-DDTHH:MM:SS±HH:MM`) reflecting:
   - Current branch, commit/release version, and CI status.
   - Completed work (referencing commits/files rather than duplicating full specs).
   - Clear next-session priorities and suggested skills.
   - **Zero secrets, API keys, passwords, or PII.**
2. **Append a concise entry to `WORKLOG.md`** for any milestone, feature, benchmark, or release.
3. **Verify repository hygiene**: remove any temporary run directories (`bench_*`, scratch SQLite `.db` files) before committing.

## 3. Code, Documentation & Communication Standards

- **Language**: Write all code, tests, docstrings, specs, commit messages, and technical docs in **English** (keep `README.zh-CN.md` synchronized with `README.md`). Communicate with the user in **Simplified Chinese** unless requested otherwise.
- **Python & Toolchain**: Python `>=3.12`, managed via `mise` + `uv` (`uv pip install -e ".[dev,web]"`).
- **Quality Gates (required before completion)**:
  - `ruff check src tests` — 0 warnings (`line-length = 80`).
  - `CI=true pytest --cov=src/agoraiq --cov-fail-under=90` — all tests passing, `>=90%` statement coverage. Run it on GitHub CI or Colab, not on the owner's machine (see §5).
  - `node --check src/agoraiq/web/static/charts.js` and `app.js` when editing frontend assets.
- **Safety & IRB Invariants**:
  - Never mutate or overwrite raw primary fieldwork files in place.
  - Never introduce external CDN URLs or `innerHTML` into `report_html.py` or `src/agoraiq/web/static/`.
  - Never commit API keys, OAuth tokens, credentials, or personal data.
  - Standing approval (owner, 2026-12-05): push to `origin/main`, deploy GitHub Pages, run Colab jobs and update CI without asking first; report what was done afterwards. Still ask before force-pushes, history rewrites, deleting data, tags/releases, or anything that spends money.

## 4. Skill stack order (under poteto)

`/poteto-mode` owns routing. Do not hand-sequence skills past what the matched
playbook needs. When gstack, Superpowers, and Impeccable all apply to one
feature, use this phase order:

1. **gstack** — discovery and plan when scope is unclear
   (`/office-hours`, `/spec`, plan reviews). After code exists, also review,
   QA, and ship (`/review`, `/qa`, `/gstack-ship`).
2. **Superpowers** — implementation loop once the shape is clear
   (`brainstorming` → `writing-plans` → TDD / SDD / `systematic-debugging`).
3. **Impeccable** — frontend visual craft only (`/impeccable init`, then the
   craft flow). Skip it for non-UI work.

Quick map:

| Situation | Start with |
|-----------|------------|
| Non-trivial task | `/poteto-mode` + goal + checkable done |
| Idea unclear | gstack `/office-hours` or `/spec` |
| Scope clear, ready to build | Superpowers `brainstorming` |
| Bug while coding | Superpowers `systematic-debugging` |
| UI redesign or visual polish | Impeccable |
| Code ready to land | gstack `/review` → `/qa` → `/gstack-ship` |

Project proof skills stay first-class for verification:
`.cursor/skills/verify-agoraiq/` and
`.cursor/skills/verify-twin-world-invariants/`.

## 5. Where work runs (owner decision, 2026-12-05)

Heavy work does not run on the owner's machine.

- **Local**: edits, `ruff`, `node --check`, and only the tests that cover
  the change (`pytest tests/test_<area>.py`).
- **Full suite**: GitHub CI on push. After pushing, wait with
  `gh run watch` (or `gh run list`) and report the result; a change is not
  done until CI is green. A red CI run is a blocker, never a footnote.
- **Heavy jobs** (full suite before a release, GovInfo corpus refresh,
  live reader comparisons, live LLM experiments): Colab.
  `notebooks/agoraiq_heavy_jobs_colab.ipynb` (jobs A–C) and
  `notebooks/agoraiq_quickstart_colab_kaggle.ipynb` (live LLM, Step 4).
  Agents prepare parameters and tell the owner which cells to run; keys
  live in Colab Secrets, never in the repo.
- **Ledger**: any `agora` command an agent runs locally sets
  `AGORAIQ_DB_PATH` to a temp file so `~/.agoraiq/provenance.db` stays
  untouched.

## 6. Design

Interface design decisions live in `DESIGN.md` (colour roles, type, components, rules) and `docs/designs/2026-12-06-workbench-redesign-decisions.md` (why). Read both before changing any UI. Colours come only from `frontend/src/theme/roles.css`, which `scripts/make_theme.py` generates and tests; never hard-code a colour in a component.

## Agent skills

### Issue tracker

Local markdown under `.scratch/` (gitignored, never pushed). See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root, created lazily. See `docs/agents/domain.md`.
