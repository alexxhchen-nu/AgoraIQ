# AgoraIQ — Project Handoff Document (`v0.5.0`)

- **Last Updated**: `2026-11-30T23:03:57-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/stricter-name-warnings-7e5d` (PR-F dir 1: richer IRB warnings)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.0`

## 1. Current Verified State

- **`origin/main`**: `v0.5.0` + Indra OCR (`#9`).
- **This PR**: richer `--warn-names` — expanded honorifics/denylist, initial+last
  pattern, `irb_warnings.samples` + `by_doc` (still no rewrite).

## 2. Next-Session Priorities

1. Merge this PR after CI; optional `v0.5.1` release notes.
2. Remaining plan calls: Workbench OCR badge; PR-F directions 2/3 if wanted later.
3. Skills: keep `verify-agoraiq` studio recipe aligned with ingest samples.

## 3. Key Paths

- Plan: `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md`
- IRB: `src/agoraiq/pii.py` (`collect_person_name_warnings`)
