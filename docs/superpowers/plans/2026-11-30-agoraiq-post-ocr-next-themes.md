# AgoraIQ — Post OCR / Name-Policy Themes (operator pick)

**Status:** Theme **C** in progress (`cursor/dirty-corpus-signals-7e5d`);
**A** done (`#17`), **B** done (`#15`). Remaining: **D**.  
**Depends on:** `main` at/after theme A span-map merge.

## Shipped

| Item | Status |
|------|--------|
| Optional `[docs]` / PDF·DOCX | done (`v0.5.0`) |
| Indra `[docs-ocr]` | done (`#9`) |
| Richer `--warn-names` + samples | done (`#10`) |
| `irb_name_candidates.jsonl` | done (`#11`) |
| Opt-in `--redact-names` | done (`#12`) |
| Workbench OCR FALLBACK badge | done (`#13` / `v0.5.2`) |
| Workbench IRB surface | done (`#15`, theme B) |
| Span grounding under redaction | done (`#17`, theme A) |
| Dirty-corpus quality signals | **in progress** (theme C) |

## Candidate themes

| ID | Theme | Status |
|----|-------|--------|
| A | Span grounding under `--redact-names` | **done** (`#17`) |
| B | Workbench IRB surface (samples, download, flags) | **done** (`#15`) |
| C | Dirty-corpus quality signals | **in progress** |
| D | Live-LLM parity / eval refresh | open (next) |

### C — Dirty-corpus quality signals (this PR)

- Per-doc extract / body quality: empty, near-empty, mojibake,
  replacement chars, low alpha ratio.
- PDF `text_layer_chars` + OCR / short-layer signals.
- Corpus rollup `corpus_quality` on ingest meta + Workbench QUALITY chip.
- Primary fieldwork files remain immutable.

### D — Fresh live-LLM parity / eval refresh (next)

Re-run Experiment 5-style parity on `municipal_ai_hearings` after the
`v0.5.x` ingest changes; update `docs/benchmark-results.md` if deltas appear.

- Risk: low for offline; live path needs credentials / cost approval.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
