# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T00:10:42-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `631d8d7`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

Post-OCR / name-policy theme track **complete** on `main`:

| Theme | PR | Status |
|-------|-----|--------|
| **A** Span grounding under `--redact-names` | `#17` | done |
| **B** Workbench IRB surface | `#15` | done |
| **C** Dirty-corpus quality signals | `#18` | done |
| **D** Offline eval refresh / live parity note | `#19` | done |

Offline Exp 3/5 baselines re-verified at `v0.5.2` (metrics unchanged). Live
Exp 5 re-measure still optional (needs `AGORAIQ_API_BASE` + cost approval).

## 2. Next

1. Optional: operator-funded live Exp 5 re-run; update §5.2–5.4 if deltas.
2. Otherwise pick a **new** product theme (outside the post-OCR plan).

## 3. Key Paths (recent)

- Span map: `src/agoraiq/pii.py` (`redact_person_names_with_map`)
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js` (`#irb-panel-host`)
- Benchmarks: `docs/benchmark-results.md` §5.5
