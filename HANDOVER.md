# AgoraIQ — Project Handoff Document (`v0.5.2` + theme B done)

- **Last Updated**: `2026-11-30T23:59:27-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `f438c98` (merged `#15`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

- OCR / name-policy line **complete** on `main` through `v0.5.2`.
- Theme **B** (Workbench IRB surface) **merged** via `#15`:
  - `irb_ingest_meta.json` on ingest; `irb_flags` / `irb_warnings` on APIs.
  - Studio `#irb-panel-host` + candidates download + ledger Flags.

## 2. Next

Pick remaining theme from
`docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md`:

| ID | Theme | Risk |
|----|-------|------|
| **A** | Span grounding under `--redact-names` | medium (`codebook` / eval) |
| **C** | Dirty-corpus quality signals | medium (ingest telemetry) |
| **D** | Live-LLM parity / eval refresh | low offline; live needs creds |

Suggested default if unsure: **C** (quality signals next to OCR path).

## 3. Key Paths (theme B)

- Meta writer: ingest branch in `src/agoraiq/tools.py`
- API: `_attach_irb_fields`, candidates download in `src/agoraiq/web/api.py`
- UI: `#irb-panel-host`, `renderIrbPanel` / `renderIrbFlagsCell` in `app.js`
