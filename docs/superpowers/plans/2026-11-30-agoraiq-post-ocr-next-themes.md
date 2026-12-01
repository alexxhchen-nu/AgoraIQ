# AgoraIQ — Post OCR / Name-Policy Themes (closed)

**Status:** Themes **A–D** all merged on `main` (`#15`–`#19` line).  
**Depends on:** `main` at/after `v0.5.2`.

**Plain-language summary (for operators):** this track made messy fieldwork
(PDF/scans/names/dirty text) safer to ingest and easier to *see* in the
Workbench, without changing primary files. Offline coding scores were
re-checked and held.

**Next picks (see `HANDOVER.md` §1):** **1** small-corpus name review ·
**2** PDF/OCR smoke · **3** live Exp 5 re-measure · **4** new product theme.
README § “What the recent fieldwork & privacy work was for” uses the same
numbers.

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
| Offline eval refresh / live parity note | done (`#19`, theme D) |

## Themes

| ID | Theme | Status |
|----|-------|--------|
| A | Span grounding under `--redact-names` | **done** (`#17`) |
| B | Workbench IRB surface | **done** (`#15`) |
| C | Dirty-corpus quality signals | **done** (`#18`) |
| D | Live-LLM parity / eval refresh | **done** (`#19`; offline refresh; live optional) |

### D notes

- Offline Exp 3/5 re-verified at `v0.5.2` — metrics unchanged.
- Live cell deferred until `AGORAIQ_API_BASE` / cost approval.
- Lock test: `test_exp5_offline_parity_lock_municipal_ai_hearings`.

## Out of scope (unchanged)

- Handwriting OCR, cloud OCR APIs, multi-language OCR packs.
- Claiming any heuristic satisfies a specific IRB protocol.
