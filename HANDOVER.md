# AgoraIQ — Project Handoff Document (`v0.5.2` + theme A)

- **Last Updated**: `2026-12-01T00:03:20-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/span-grounding-redact-7e5d` (off `main` @ `f438c98`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

- Themes **B** done on `main` (`#15`). Theme **A** in this PR:
  - `redact_person_names_with_map` + `project_span_through_name_map`
  - Ingest emits `irb_name_span_map` / `irb_name_span_map.jsonl`
  - Live coder prompt allows `[REDACTED_NAME]` as verbatim grounding token
  - Offline dual-pass span fidelity stays 1.0 on redacted fixtures

## 2. Next

1. Merge this PR after CI green.
2. Then theme **C** (dirty-corpus quality signals), then **D** (live eval
   refresh) per operator order.

## 3. Key Paths (theme A)

- Span map: `redact_person_names_with_map`, `project_span_through_name_map`,
  `write_irb_name_span_map_jsonl` in `src/agoraiq/pii.py`
- Artifact write: ingest branch in `src/agoraiq/tools.py`
- LLM prompt: `_llm_code_document` in `src/agoraiq/codebook.py`
