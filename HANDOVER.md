# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-11-30T23:47:18-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/v052-and-ocr-badge-7e5d` (off `main` @ `c722b46`)
- **Latest Release**: `v0.5.1` on GitHub; **this PR cuts `v0.5.2`**

## 1. Current State

- **`main`**: OCR + warn/candidates + `--redact-names` (`#12`).
- **This PR**: package **`v0.5.2`**; Workbench **OCR FALLBACK** badge
  (`#ocr-badge`) when Indra OCR was used; records carry `extract_method`;
  ingest/API expose `ocr_fallback`.

## 2. Next

1. Merge this PR; publish GitHub Release `v0.5.2`.
2. Spot-check `--warn-names` + `--redact-names` on a real/fixture corpus.
3. Draft next-theme plan (OCR/name policy line is complete).

## 3. Key Paths

- OCR meta: `extract_pdf_with_meta` / `PdfExtractResult` in `docs_extract.py`
- Badge: `src/agoraiq/web/static/index.html` `#ocr-badge` + `app.js`
  `updateOcrBadge`
