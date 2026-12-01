# AgoraIQ — Project Handoff Document (`v0.5.0`)

- **Last Updated**: `2026-11-30T22:32:01-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/ocr-docs-extra-7e5d` (PR-E: Indra OCR optional extra)
- **Latest Release**: `https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.0`

> **Instructions / 使用说明:** Open this `HANDOVER.md` (or attach it to a new agent conversation) to seamlessly pick up AgoraIQ from the latest verified state. Per `AGENTS.md`, every agent MUST refresh this file with a current timestamp before finishing a session.

---

## 1. Current Verified State

- **`origin/main`**: `v0.5.0` — rich-doc ingest, `--warn-names`, Workbench checkbox.
- **This PR (PR-E)**: optional `[docs-ocr]` with **Indra OCR** (`indra-ocr`, CPU/ONNX).
  Text-layer PDFs unchanged; empty/near-empty PDFs fall back to OCR when the
  extra is installed. Primary PDF bytes never mutated.

## 2. Engine choice (operator-aligned)

- **Indra** selected over ocrmypdf/tesseract: pure-pip, no system Ghostscript/
  Tesseract, CPU-first, offline after model cache (`INDRA_OCR_MODEL_DIR`).
- Note: Indra **weights** use a modified OpenRAIL-M (free for research / startups
  under $20M); code is Apache-2.0. Documented in README.

## 3. Next-Session Priorities

1. Merge PR-E after CI; optional Workbench OCR badge remains deferred.
2. Operator call on PR-F name-policy direction (richer warnings / export /
   opt-in redact).
3. Skills: `/maintain-verification-skill` after OCR UX lands in Workbench.

## 4. Key Reference Paths

- OCR plan: `docs/superpowers/plans/2026-11-30-agoraiq-ocr-name-policy-plan.md`
- Extractors: `src/agoraiq/docs_extract.py`
- Fixture: `tests/fixtures/minimal_scan.pdf`
