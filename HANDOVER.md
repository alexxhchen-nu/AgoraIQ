# AgoraIQ — Project Handoff Document (`v0.5.1`)

- **Last Updated**: `2026-11-30T23:23:52-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/v051-and-name-export-7e5d`
- **Latest Release**: `v0.5.1` (pending publish after merge)

## 1. Current State

- **`main` baseline**: `v0.5.0` + OCR `#9` + richer warnings `#10`.
- **This PR**: package bump to **`v0.5.1`**; `--warn-names` writes
  `agoraiq_output/irb_name_candidates.jsonl` for offline adjudication
  (still no auto name redaction).

## 2. Next

1. Publish GitHub Release `v0.5.1` after merge.
2. Optional later: Workbench OCR badge; `--redact-names` (explicitly deferred).

## 3. Key Paths

- Candidates writer: `write_irb_name_candidates_jsonl` in `src/agoraiq/pii.py`
- Plan: `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md`
