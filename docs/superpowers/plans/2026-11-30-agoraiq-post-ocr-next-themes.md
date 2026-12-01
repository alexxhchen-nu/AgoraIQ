# AgoraIQ — Post OCR / Name-Policy Themes (operator pick)

**Status:** Theme **A** in progress (`cursor/span-grounding-redact-7e5d`);
**B** done (`#15`). Operator order remaining: **C** then **D**.  
**Depends on:** `main` at/after `v0.5.2` + Workbench IRB surface.

## Why

The rich-doc + IRB name track is shipped:

| Item | Status |
|------|--------|
| Optional `[docs]` / PDF·DOCX | done (`v0.5.0`) |
| Indra `[docs-ocr]` | done (`#9`) |
| Richer `--warn-names` + samples | done (`#10`) |
| `irb_name_candidates.jsonl` | done (`#11`) |
| Opt-in `--redact-names` | done (`#12`) |
| Workbench OCR FALLBACK badge | done (`#13` / `v0.5.2`) |
| Workbench IRB surface | done (`#15`, theme B) |
| Span grounding under redaction | **in progress** (theme A) |

## Candidate themes

| ID | Theme | Status |
|----|-------|--------|
| A | Span grounding under `--redact-names` | **in progress** |
| B | Workbench IRB surface (samples, download, flags) | **done** (`#15`) |
| C | Dirty-corpus quality signals | open (next) |
| D | Live-LLM parity / eval refresh | open (after C) |

### A — Span grounding under name redaction (this PR)

- `redact_person_names_with_map` + `project_span_through_name_map`.
- Persist `irb_name_span_map.jsonl` on ingest when names are rewritten.
- Live coder prompt: `[REDACTED_*]` placeholders are verbatim grounding tokens.
- Tests: dual-pass span fidelity on a fixture with known name quotes.

### B — Workbench IRB surface — done

- Persist `irb_ingest_meta.json` on ingest.
- Expose `irb_warnings` / `irb_flags` on run list + detail.
- Studio panel `#irb-panel-host` + candidates download endpoint.
- Ledger Flags column (WARN / REDACT / OCR / NAMES).

### C — Dirty-corpus quality signals (next)

Short text-layer PDFs already trip OCR (`_TEXT_LAYER_MIN_CHARS`); operators
need clearer quality telemetry.

- Per-doc extract confidence / empty-body warnings.
- Encoding / mojibake / language heuristics as warn-only ingest fields.
- Risk: medium; keep primary files immutable.

### D — Fresh live-LLM parity / eval refresh (after C)

Re-run Experiment 5-style parity on `municipal_ai_hearings` after the
`v0.5.x` ingest changes; update `docs/benchmark-results.md` if deltas appear.

- Risk: low for offline; live path needs credentials / cost approval.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
