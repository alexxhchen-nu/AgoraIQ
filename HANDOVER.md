# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T00:12:49-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `826c7bd`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Current State (plain language)

The post-OCR / name-policy track is **done** on `main` (`#15`–`#21`). In short,
AgoraIQ can now:

- Ingest messier fieldwork (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Keep quote evidence usable after name masking; show privacy flags in Workbench.
- Warn (only) about empty / garbled / weak-extract documents.
- Confirm offline coding benchmarks still match after these changes.

Bilingual plain-language README section is live:
“What the recent fieldwork & privacy work was for” /
「这轮田野与隐私改动是为了什么」.

| Theme | PR | One-line purpose |
|-------|-----|------------------|
| **B** Workbench IRB surface | `#15` | See name/OCR status in the browser |
| **A** Span grounding | `#17` | Quotes stay trustworthy after name masking |
| **C** Quality signals | `#18` | Early warn on dirty text |
| **D** Eval refresh | `#19` | Offline scores re-checked; live optional |
| Docs (plain language) | `#21` | README / handoff for operators |

## 2. Next (operator pick)

1. **On a real small corpus**: enable name *warnings*, review samples, then decide
   whether name *replacement* fits your IRB protocol.
2. **Smoke a mixed folder** with a few PDFs (+ one scan if you use OCR); confirm
   Workbench flags and quality cues.
3. **Optional**: live Exp 5 re-measure with your `AGORAIQ_API_BASE` / budget.
4. **Otherwise**: choose a *new* product theme (policy narratives, multilingual
   corpora, teaching packs, …) — the fieldwork/privacy plan is closed.

## 3. Key Paths (maintainers)

- Span map: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
