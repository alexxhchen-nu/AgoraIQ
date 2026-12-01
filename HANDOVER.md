# AgoraIQ — Project Handoff Document (`v0.5.1` + redact-names)

- **Last Updated**: `2026-11-30T23:32:27-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/redact-names-opt-in-7e5d` (off `main` @ `37c2582`)
- **Latest Release**: `v0.5.1` (on `main`; publish GitHub Release if not yet)

## 1. Current State

- **`main` baseline**: `v0.5.1` (OCR `#9`, richer warnings `#10`, candidates JSONL `#11`).
- **This PR**: opt-in `--redact-names` / `IngestOptions.redact_names` (default
  **off**), separate from `--warn-names`. After PII masking, heuristic
  person-name spans become `[REDACTED_NAME]`; warn samples (when both flags
  on) are collected **before** rewrite. Wired through CLI, ingest mapping,
  Web API schemas, and Workbench checkbox `#run-redact-names`.

## 2. Next

1. Merge this PR after CI green; operator acceptance of FP risk noted in README.
2. Publish GitHub Release `v0.5.1` if still pending.
3. Optional later: Workbench OCR badge when extract falls back to Indra.

## 3. Key Paths

- Name rewrite: `redact_person_names` / `_apply_name_policy` in `src/agoraiq/pii.py`
- Plan: `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md` (F-dir3)
