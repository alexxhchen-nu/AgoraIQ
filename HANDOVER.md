# AgoraIQ — Project Handoff Document (`v0.4.1` → `v0.4.2` / `v0.5.0`)

- **Last Updated**: `2026-11-30T22:08:48-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/irb-name-warnings-7e5d` (PR-D; stacked on PR-C `#5`)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.4.1`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State

- **`origin/main`**: `v0.4.1` + dirty-data `#2` + verification skills `#1` + README/plan `#3`.
- **Open stack (all CI green as of handoff)**:
  - **PR-B `#4`** `cursor/optional-doc-extras-7e5d` → `main`: optional `[docs]` extras + `docs_extract`.
  - **PR-C `#5`** `cursor/ingest-pdf-docx-7e5d` → `#4`: wire `.pdf`/`.docx` into ingest.
  - **PR-D** `cursor/irb-name-warnings-7e5d` → `#5`: opt-in `--warn-names` (warn-only; no Workbench checkbox).

## 2. Local Toolchain Notes

- `pip install -e ".[dev,web]"`; optional docs: `pip install -e ".[docs]"`.
- Put `$HOME/.local/bin` on `PATH` if needed.
- Quality gates: `ruff check src tests`; `CI=true pytest --cov=src/agoraiq --cov-fail-under=90`.

## 3. Completed This Session (PR-D)

- `IngestOptions.warn_names` + `scan_person_name_warnings` (denylist; no rewrite).
- Ingest payload `irb_warnings.person_name_like` when enabled.
- CLI `--warn-names` on `run`/`demo`/`code`/`eval`/`ablate`; live `agora code` prints counts.
- Web schema/API field (no Workbench UI checkbox — deferred).
- Bilingual README IRB note; unit + +20% wall-time budget test.
- Local gate: **455 passed**, **13 skipped**, **~95%** coverage.

## 4. Next-Session Priorities

1. Merge stack bottom-up after review: `#4` → `#5` → PR-D (operator review for false-positive policy).
2. Workbench checkbox for `--warn-names` remains explicitly deferred.
3. Suggested skills: `/maintain-verification-skill` after Workbench UX if checkbox lands later.

## 5. Key Reference Paths

- Plan: `docs/superpowers/plans/2026-11-30-agoraiq-rich-doc-irb-plan.md`
- Ingest / IRB: `src/agoraiq/pii.py`, `src/agoraiq/docs_extract.py`
- Verification: `.cursor/skills/verify-agoraiq/`, `.cursor/skills/verify-twin-world-invariants/`
- `WORKLOG.md`, `AGENTS.md`
