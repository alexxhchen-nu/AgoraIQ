# AgoraIQ — Post OCR / Name-Policy Themes (operator pick)

**Status:** DRAFT — OCR/name policy line complete (`v0.5.2`).  
**Depends on:** `main` at/after `v0.5.2` (`--redact-names`, OCR badge, candidates JSONL).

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

Next work should pick **one** product theme so PRs stay reviewable.

## Candidate themes (pick one)

### A — Span grounding under name redaction

When `--redact-names` rewrites to `[REDACTED_NAME]`, offline/live coders may lose
quote anchors that contained person names.

- Map redacted spans → original offsets (sidecar) **or** teach coder prompts
  that `[REDACTED_NAME]` is an allowed grounding token.
- Tests: dual-pass κ / span fidelity on a fixture with known name quotes.
- Risk: medium; touches `codebook.py` / eval metrics.

### B — Workbench IRB surface

CLI already prints samples + candidates path; Studio only has checkboxes.

- Show `irb_warnings` samples / by_doc after ingest or run.
- Link or download `irb_name_candidates.jsonl`.
- Optional: reflect OCR badge + name redact status in run ledger columns.
- Risk: low–medium; mostly `web/` + static JS (no CDN / no `innerHTML`).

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

Reply with **A / B / C / D** (or a short custom theme). Default suggestion if
unsure: **B** (Workbench IRB surface) — smallest UI gap after the CLI/API
flags already shipped.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
