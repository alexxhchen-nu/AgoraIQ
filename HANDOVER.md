# AgoraIQ — Project Handoff Document (`v0.4.1` → `v0.4.2` / `v0.5.0`)

- **Last Updated**: `2026-11-30T22:03:00-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/readme-dirty-data-and-pdf-plan-7e5d` (rebased onto main after `#1`)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.4.1`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State on `origin/main`

- **`v0.4.1` + dirty-data `#2` + verification skills `#1`**:
  - HTML sanitize, `.html`/`.htm`, custom column overrides; primary files read-only.
  - Project skills: `.cursor/skills/verify-agoraiq/`,
    `.cursor/skills/verify-twin-world-invariants/`.
- **This PR**: bilingual README for dirty-data flags; rich-doc/IRB multi-PR plan at
  `docs/superpowers/plans/2026-11-30-agoraiq-rich-doc-irb-plan.md`.

## 2. Local Toolchain Notes

- `pip install -e ".[dev,web]"`; put `$HOME/.local/bin` on `PATH` if needed.
- Formal skill:
  `pip install -r .cursor/skills/verify-twin-world-invariants/requirements.txt`.

## 3. Planned Next Focus

- Execute rich-doc/IRB plan **only after operator go** (PR-B → PR-C → PR-D).
- Product calls: accept optional `[docs]` extras; warn-only names for v1;
  whether Workbench needs a `--warn-names` checkbox in PR-D.

## 4. Key Reference Paths

- Plan: `docs/superpowers/plans/2026-11-30-agoraiq-rich-doc-irb-plan.md`
- Ingest: `src/agoraiq/pii.py`
- Verification: `.cursor/skills/verify-agoraiq/`,
  `.cursor/skills/verify-twin-world-invariants/`
- `WORKLOG.md`, `AGENTS.md`

## 5. Suggested Skills

- After operator go on the plan: Feature playbook with TDD per PR-B/C/D.
- `/maintain-verification-skill` after Workbench/CLI UX changes.
