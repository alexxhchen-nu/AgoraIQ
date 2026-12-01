# AgoraIQ — OCR PDFs & Stricter Name Policy (follow-up)

**Status:** PR-E `#9`, F-dir1 `#10`, F-dir2 `#11` merged. F-dir3 opt-in `--redact-names` in progress.  
**Depends on:** `main` at/after `v0.5.1` (rich-doc ingest + warn-only IRB names + candidates export).

## Why

1. Many fieldwork PDFs are **image-only / scanned** (no text layer). Current
   `pypdf` path returns empty or near-empty text and is explicitly out of scope
   for `v0.5.0`.
2. Heuristic `--warn-names` is warn-only by design; some IRB protocols may later
   want **stricter adjudication aids** (still preferably without silent rewrite).

## Proposed stack

```
PR-E  optional OCR extra          (independent; review-gated for deps)
PR-F  stricter name / entity UX   (waits on product call; review-gated)
```

| PR | Base | Depends | Auto-merge OK? | Operator review? |
|----|------|---------|----------------|------------------|
| **PR-E** `ocr-docs-extra` | `main` | — | no | **yes** (dependency weight, license, CPU) |
| **PR-F** `stricter-name-policy` | `main` | product call | no | **yes** (false-positive / IRB copy) |

## PR-E — Optional OCR for scanned PDFs

- [ ] Files: `pyproject.toml` extra e.g. `[docs-ocr]` (or nested optional),
      thin wrapper beside `docs_extract.py`, tests with a tiny scanned fixture,
      bilingual README install note.
- [ ] One change: when text-layer extract yields empty/near-empty body **and**
      OCR extra is installed, run OCR and feed plaintext into the existing
      sanitize → PII pipeline. Missing OCR extra → clear install hint (same
      pattern as `DocsExtraMissingError`).
- [ ] Default install stays lean: OCR libs **not** in `[docs]` or core deps.
- [ ] Verification:
  - [ ] Unit: text-layer PDF unchanged; scanned fixture produces non-empty
        extract only with OCR extra.
  - [ ] Perf: document wall-time budget; skip OCR in CI unless extra marked.
  - [ ] Safety: never mutate primary PDF bytes; SHA-256 provenance unchanged.

## PR-F — Stricter name / entity policy (product-gated)

Candidate directions (pick **one** before coding):

1. **Richer warnings only**: expand denylist / honorifics; surface per-doc
   warning samples in CLI/Workbench (still no rewrite).
2. **Adjudication export**: write `irb_name_candidates.jsonl` for offline
   human review without touching `sanitized_text`.
3. **Opt-in redaction** (higher risk): `--redact-names` separate from
   `--warn-names`; default off; require operator acceptance of FP impact on
   span grounding.

- [x] Do **not** auto-enable name redaction in default ingest.
- [x] Update bilingual README IRB section + verification skill recipes.
- [x] CLI / API / Workbench wiring; warn samples collected before rewrite.

## Product calls (operator)

1. Accept OCR engine choice (e.g. `ocrmypdf`/`pytesseract` vs cloud OCR — prefer
   offline/local for IRB air-gap).
2. Which PR-F direction (1 / 2 / 3) for the next IRB hardening step.
3. Whether Workbench needs an OCR status badge when extract falls back.

## Out of scope until a later plan

- Handwriting recognition, multi-language OCR packs, or server-side OCR APIs
  that leave the air-gapped path.
- Legal certification that any heuristic satisfies a specific IRB protocol.
