# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-11-30T23:50:30-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `479e862` (`v0.5.2`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

- OCR / name-policy line **complete** on `main`:
  `[docs]` / `[docs-ocr]`, `--warn-names`, candidates JSONL,
  `--redact-names`, Workbench OCR FALLBACK badge.
- Spot-check (local, America/Chicago session): warn+redact on a toy corpus
  kept samples pre-rewrite, replaced names with `[REDACTED_NAME]`, preserved
  email/phone redaction; CLI `agora code --warn-names --redact-names --offline`
  wrote candidates + sanitized corpus as expected.

## 2. Next

1. Operator picks next theme from
   `docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md`
   (**A** span grounding / **B** Workbench IRB / **C** dirty-corpus signals /
   **D** live eval refresh). Suggested default: **B**.

## 3. Key Paths

- Name rewrite: `redact_person_names` in `src/agoraiq/pii.py`
- OCR meta / badge: `docs_extract.extract_pdf_with_meta`, `#ocr-badge`
- Next themes plan: `docs/superpowers/plans/2026-11-30-agoraiq-post-ocr-next-themes.md`
