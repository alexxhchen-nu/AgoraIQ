# AgoraIQ — Project Handoff Document (`v0.4.1` → `v0.4.2` / `v0.5.0`)

- **Last Updated**: `2026-12-01T03:49:39+00:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/dirty-data-ingestion-7e5d` (dirty-data ingestion hardening; PR pending from parent)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.4.1`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State on This Branch

- **Dirty-data ingestion resilience (HTML + custom columns) implemented on**
  `cursor/dirty-data-ingestion-7e5d`:
  - Frozen `IngestOptions` + stdlib `sanitize_markup_noise` in `src/agoraiq/pii.py`.
  - Pipeline order: markup sanitize (optional) → `redact_pii_text` → `sanitized_text`.
  - Supported suffixes now include `.html` / `.htm` (flat ingest after sanitize).
  - Case-insensitive `--text-column` / `--speaker-column` / `--group-column` /
    `--id-column` overrides for CSV/JSONL; wired through CLI (`run`/`demo`/`code`/
    `eval`/`ablate`), `tools.execute_step_action`, and
    `POST /api/datasets/ingest` + `POST /api/runs`.
  - Primary fieldwork files remain read-only (IRB invariant).
- **Quality Gate (measured on this branch)**:
  - `ruff check src tests` clean (0 warnings, 80-col).
  - `CI=true pytest --cov=src/agoraiq --cov-fail-under=90`: **444 passed**,
    **13 skipped**, **95.29%** statement coverage.

## 2. Local Toolchain Notes

- Use **`mise`** + **`uv`** (`uv venv --python 3.12`, `uv pip install -e ".[dev,web]"`).
- On Windows PowerShell 5.1: use `;` instead of `&&`, and set `AGORAIQ_DB_PATH`
  inside a writable temp directory when running sandboxed CLI commands.
- Focused ingest tests:
  `CI=true pytest tests/test_pii_and_codebook.py tests/test_web_api.py -q`

## 3. Planned Next Focus (`v0.4.2` / `v0.5.0`)

Completed on this branch:
1. HTML & web-scraping noise sanitization with span-friendly sanitized copies.
2. Custom column mapping across `pii.py`, `tools.py`, `cli.py`, `web/api.py`.

Still open:
3. **Optional rich document ingestion & stricter IRB PII guidance**: evaluate
   optional `.pdf` / `.docx` extraction (keep core deps light) and opt-in
   entity/name redaction warnings for strict IRB compliance.
4. Parent opens PR for `cursor/dirty-data-ingestion-7e5d`; babysit CI on 3.12/3.13.

## 4. Key Reference Paths

- Ingestion & PII: `src/agoraiq/pii.py` (`IngestOptions`, `sanitize_markup_noise`,
  `ingest_options_from_mapping`)
- CLI column flags: `src/agoraiq/cli.py`
- Web ingest DTO: `src/agoraiq/web/schemas.py` (`IngestDatasetRequest`, `RunRequest`)
- Tests: `tests/test_pii_and_codebook.py`, `tests/test_web_api.py`
- Benchmarks: `docs/benchmarks-and-use-cases.md`, `docs/benchmark-results.md`
- Engineering log: `WORKLOG.md`
- Agent conventions: `AGENTS.md`

## 5. Suggested Skills for Next Session

- `verification-before-completion`: re-run full coverage gate after any follow-up.
- Optional PDF/docx design: `writing-plans` then TDD before adding optional deps.
