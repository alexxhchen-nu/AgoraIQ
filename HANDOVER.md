# AgoraIQ — Project Handoff Document (`v0.5.2` + Workbench IRB)

- **Last Updated**: `2026-11-30T23:58:43-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/workbench-irb-surface-7e5d` @ `f479438` (off `main` @ `1a2c7de`)
- **CI**: green (Lint + Test 3.12/3.13); PR `#15` **MERGEABLE**
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

- OCR / name-policy line **complete** on `main` through `v0.5.2`
  (spot-check of warn+redact already recorded).
- **This PR (theme B)**: Workbench IRB surface — ready to merge —
  - Ingest writes `irb_ingest_meta.json` (warn/redact/OCR + warnings).
  - `GET /api/runs` / run detail expose `irb_flags` + `irb_warnings`.
  - Studio `#irb-panel-host` shows samples / by_doc; download
    `/api/runs/{id}/artifacts/irb_name_candidates`.
  - Ledger **Flags** column (WARN / REDACT / OCR / NAMES).

## 2. Next

1. Merge PR `#15` when ready.
2. Operator may pick remaining themes **A** / **C** / **D** from
   `docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md`.

## 3. Key Paths

- Meta writer: ingest branch in `src/agoraiq/tools.py`
- API: `_attach_irb_fields`, candidates download in `src/agoraiq/web/api.py`
- UI: `#irb-panel-host`, `renderIrbPanel` / `renderIrbFlagsCell` in `app.js`
