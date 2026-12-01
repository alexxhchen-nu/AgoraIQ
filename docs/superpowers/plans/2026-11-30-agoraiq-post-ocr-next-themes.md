# AgoraIQ — Post OCR / Name-Policy Themes (operator pick)

**Status:** Theme **B** done (`#15`). Pick **A** / **C** / **D**.  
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

## Candidate themes

| ID | Theme | Status |
|----|-------|--------|
| A | Span grounding under `--redact-names` | open |
| B | Workbench IRB surface (samples, download, flags) | **done** (`#15`) |
| C | Dirty-corpus quality signals | open |
| D | Live-LLM parity / eval refresh | open |

### A — Span grounding under name redaction

When `--redact-names` rewrites to `[REDACTED_NAME]`, offline/live coders may lose
quote anchors that contained person names.

- Map redacted spans → original offsets (sidecar) **or** teach coder prompts
  that `[REDACTED_NAME]` is an allowed grounding token.
- Tests: dual-pass κ / span fidelity on a fixture with known name quotes.
- Risk: medium; touches `codebook.py` / eval metrics.

### B — Workbench IRB surface — done

- Persist `irb_ingest_meta.json` on ingest.
- Expose `irb_warnings` / `irb_flags` on run list + detail.
- Studio panel `#irb-panel-host` + candidates download endpoint.
- Ledger Flags column (WARN / REDACT / OCR / NAMES).

### C — Dirty-corpus quality signals

Short text-layer PDFs already trip OCR (`_TEXT_LAYER_MIN_CHARS`); operators
need clearer quality telemetry.

- Per-doc extract confidence / empty-body warnings.
- Encoding / mojibake / language heuristics as warn-only ingest fields.
- Risk: medium; keep primary files immutable.

### D — Fresh live-LLM parity / eval refresh

Re-run Experiment 5-style parity on `municipal_ai_hearings` after the
`v0.5.x` ingest changes; update `docs/benchmark-results.md` if deltas appear.

- Risk: low for offline; live path needs credentials / cost approval.

## Product call

Reply with **A** / **C** / **D**. Suggested default if unsure: **C**.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
