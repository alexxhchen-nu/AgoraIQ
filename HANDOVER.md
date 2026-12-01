# AgoraIQ — Project Handoff Document (`v0.4.1` → `v0.4.2` / `v0.5.0`)

- **Last Updated**: `2026-11-30T21:56:00-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/setup-pstack-verification-skills-7e5d` (verification skills rebased onto main after dirty-data merge)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.4.1`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State on `origin/main`

- **Release `v0.4.1`** plus merged dirty-data ingestion (`#2`):
  - Frozen `IngestOptions` + stdlib `sanitize_markup_noise` in `src/agoraiq/pii.py`.
  - Markup sanitize → PII redact → `sanitized_text`; `.html`/`.htm` supported.
  - CLI/Web column overrides: `--text-column` / `--speaker-column` /
    `--group-column` / `--id-column`.
  - Primary fieldwork files remain read-only (IRB invariant).
- **This PR branch** adds project-local verification skills:
  - `.cursor/skills/verify-agoraiq/` (Workbench/CLI control harness + feature map).
  - `.cursor/skills/verify-twin-world-invariants/` (Hypothesis twin-world checks).
- **Quality Gate**: `ruff check src tests` clean; coverage gate `>=90%` (dirty-data
  branch measured **95.29%** / 444 passed).

## 2. Local Toolchain Notes

- Use **`mise`** + **`uv`** (`uv venv --python 3.12`, `uv pip install -e ".[dev,web]"`),
  or `pip install -e ".[dev,web]"`.
- Put `$HOME/.local/bin` on `PATH` for user-site installs.
- Formal skill extra:
  `pip install -r .cursor/skills/verify-twin-world-invariants/requirements.txt`.

## 3. Planned Next Focus (`v0.4.2` / `v0.5.0`)

Done on main:
1. HTML & web-scraping noise sanitization.
2. Custom column mapping.

Still open:
3. **Optional rich document ingestion & stricter IRB PII guidance** (`.pdf` /
   `.docx` as optional extras; opt-in name-entity warnings). See upcoming plan
   under `docs/superpowers/plans/`.
4. Bilingual README mention of HTML ingest + column flags.

## 4. Key Reference Paths

- Verification: `.cursor/skills/verify-agoraiq/`,
  `.cursor/skills/verify-twin-world-invariants/`
- Ingestion & PII: `src/agoraiq/pii.py` (`IngestOptions`, `sanitize_markup_noise`)
- CLI column flags: `src/agoraiq/cli.py`
- Web ingest DTO: `src/agoraiq/web/schemas.py`
- Benchmarks: `docs/benchmarks-and-use-cases.md`, `docs/benchmark-results.md`
- Engineering log: `WORKLOG.md`
- Agent conventions: `AGENTS.md`

## 5. Suggested Skills for Next Session

- `/maintain-verification-skill` after Workbench/CLI UX changes.
- `/maintain-formal-verification-skill` after `simulator.py` / `dynamics.py` changes.
- Execute the PDF/docx IRB plan only after operator go.
