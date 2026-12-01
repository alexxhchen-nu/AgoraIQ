# AgoraIQ — Project Handoff Document (`v0.5.0`)

- **Last Updated**: `2026-11-30T22:25:22-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/warn-names-workbench-7e5d` (Workbench warn-names + v0.5.0 cut)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.0` (pending publish after this PR)

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State on `main` (plus this PR)

- **Merged**: dirty-data, verification skills, README/plan, PR-B/C/D rich-doc stack (`#4`/`#5`/`#7`).
- **This PR**: Workbench `#run-warn-names` checkbox → `warn_names` on `POST /api/runs`; package bump to **`v0.5.0`**; follow-up OCR/name-policy plan.
- **Spot-check (operator step 1)**: PDF+DOCX+TXT fixture ingest OK; default path has no `irb_warnings`; `--warn-names` counted 6 person-name-like hits; denylist phrases alone = 0; `sanitized_text` unchanged; live `agora code --warn-names --offline` printed IRB counts.

## 2. Local Toolchain Notes

- `pip install -e ".[dev,web]"`; optional docs: `pip install -e ".[docs]"`.
- Quality gates: `ruff check src tests`; `CI=true pytest --cov=src/agoraiq --cov-fail-under=90`; `node --check` on `app.js` / `charts.js` after frontend edits.

## 3. Next-Session Priorities

1. Publish GitHub Release `v0.5.0` if not yet live.
2. Operator go on follow-up plan:
   `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md` (OCR extra + stricter name UX).
3. Suggested skills: `/maintain-verification-skill` after OCR/Workbench changes; Feature playbook for PR-E/F.

## 4. Key Reference Paths

- Rich-doc plan (done): `docs/superpowers/plans/2026-11-30-agoraiq-rich-doc-irb-plan.md`
- Follow-up plan: `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md`
- Ingest / IRB: `src/agoraiq/pii.py`, `src/agoraiq/docs_extract.py`
- Workbench: `src/agoraiq/web/static/{index.html,app.js}`
- Verification: `.cursor/skills/verify-agoraiq/`, `.cursor/skills/verify-twin-world-invariants/`
