# AgoraIQ — Project Handoff Document (`v0.5.2` + themes A–D)

- **Last Updated**: `2026-12-01T00:09:23-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `cursor/live-eval-parity-7e5d` (off `main` @ `3cc7d6b`)
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State

Post-OCR theme track **complete** on the merge path:

| Theme | Status |
|-------|--------|
| **A** Span grounding under `--redact-names` | done (`#17`) |
| **B** Workbench IRB surface | done (`#15`) |
| **C** Dirty-corpus quality signals | done (`#18`) |
| **D** Offline eval refresh / live parity note | **this PR** |

Theme **D** re-verified Exp 3 + Exp 5 **offline** baselines at `v0.5.2` (perfect
metrics unchanged). Live LLM re-run deferred (no endpoint credentials here);
historical Exp 5 live snapshot kept in `docs/benchmark-results.md` §5.2–5.4.

## 2. Next

1. Merge this PR after CI green.
2. Optional later: operator-funded live Exp 5 re-measure via `AGORAIQ_API_BASE`.
3. Otherwise pick a new product theme outside this plan.

## 3. Key Paths (theme D)

- Results: `docs/benchmark-results.md` §5.5
- Lock test: `test_exp5_offline_parity_lock_municipal_ai_hearings`
