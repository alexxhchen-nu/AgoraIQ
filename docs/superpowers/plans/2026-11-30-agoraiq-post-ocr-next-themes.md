# AgoraIQ — Post OCR / Name-Policy Themes (operator pick)

**Status:** Themes **A–D** complete (D in this PR).  
**Depends on:** `main` at/after `v0.5.2` + themes A–C merges.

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
| Dirty-corpus quality signals | done (`#18`, theme C) |
| Offline eval refresh / live parity note | **this PR** (theme D) |

## Candidate themes

| ID | Theme | Status |
|----|-------|--------|
| A | Span grounding under `--redact-names` | **done** (`#17`) |
| B | Workbench IRB surface | **done** (`#15`) |
| C | Dirty-corpus quality signals | **done** (`#18`) |
| D | Live-LLM parity / eval refresh | **done** (offline refresh; live deferred) |

### D — Offline eval refresh (this PR)

- Re-ran Experiment 5 offline + Experiment 3 offline on `v0.5.2`.
- Metrics unchanged; documented in `docs/benchmark-results.md` §5.5.
- Live LLM cell deferred pending `AGORAIQ_API_BASE` / cost approval.
- Lock test: `test_exp5_offline_parity_lock_municipal_ai_hearings`.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
