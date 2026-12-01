# AgoraIQ — Project Handoff Document (`v0.5.2` + theme C)

- **Last Updated**: `2026-12-01T00:07:36-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/dirty-corpus-signals-7e5d` (off `main` @ `948da3b`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

- Themes **A** (`#17`) and **B** (`#15`) done on `main`.
- Theme **C** (this PR): warn-only dirty-corpus quality signals —
  - `assess_text_quality` / `aggregate_corpus_quality` in `quality.py`
  - Per-doc `quality_signals`; corpus `corpus_quality` on ingest + meta
  - PDF `text_layer_chars` on `PdfExtractResult`
  - Workbench `QUALITY` ledger chip + IRB panel rollup

## 2. Next

1. Merge this PR after CI green.
2. Theme **D** (live-LLM parity / eval refresh) last in operator order.

## 3. Key Paths (theme C)

- Heuristics: `src/agoraiq/quality.py`
- Ingest wiring: `src/agoraiq/pii.py`, `src/agoraiq/tools.py`
- PDF meta: `src/agoraiq/docs_extract.py`
- API/UI: `web/api.py`, `web/schemas.py`, `web/static/app.js`
