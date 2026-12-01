# AgoraIQ — Project Handoff Document (`v0.5.2`)

- **Last Updated**: `2026-12-01T00:20:08-06:00`
- **Repository**: `https://github.com/alexxhchen-nu/AgoraIQ`
- **Branch / HEAD**: `main` @ `af6f2da`
- **Latest Release**: [`v0.5.2`](https://github.com/alexxhchen-nu/AgoraIQ/releases/tag/v0.5.2)

## 1. Next — operator pick (reply with a number)

Post-OCR / name-policy track is **closed**. Choose one:

| # | Next step | What it means | Needs |
|---|-----------|---------------|-------|
| **1** | Real small-corpus name review | Turn on name *warnings*, review samples, then decide whether name *replacement* fits your IRB protocol | A small real fieldwork folder |
| **2** | Mixed PDF / OCR smoke | Run a folder with a few PDFs (+ one scan if you use OCR); confirm Workbench flags and quality cues | `[docs]` / optional `[docs-ocr]` |
| **3** | Live Exp 5 re-measure | Re-run municipal hearings eval with a live LLM; update benchmark docs only if numbers move | `AGORAIQ_API_BASE` (or keys) + cost approval |
| **4** | New product theme | Start work outside the fieldwork/privacy plan (e.g. policy narratives, multilingual corpora, teaching packs) | A short theme brief |

Reply **`1` / `2` / `3` / `4`** (or a custom theme one-liner).

## 2. Current State (plain language)

Shipped on `main` (`#15`–`#22`):

- Messier fieldwork ingest (PDF/DOCX, optional scan OCR) without touching originals.
- Preview or optionally replace person-name-like spans for IRB review.
- Quote evidence stays usable after name masking; privacy flags in Workbench.
- Warn-only cues for empty / garbled / weak-extract documents.
- Offline coding benchmarks re-checked (unchanged).
- Bilingual README: “What the recent fieldwork & privacy work was for” /
  「这轮田野与隐私改动是为了什么」.
- Handoff lists next picks **1–4** first (`#22`).

| Theme | PR | One-line purpose |
|-------|-----|------------------|
| **B** Workbench IRB surface | `#15` | See name/OCR status in the browser |
| **A** Span grounding | `#17` | Quotes stay trustworthy after name masking |
| **C** Quality signals | `#18` | Early warn on dirty text |
| **D** Eval refresh | `#19` | Offline scores re-checked; live optional |
| Docs (plain language) | `#21` | README / handoff for operators |
| Docs (next picks 1–4) | `#22` | HANDOVER §1 operator menu |

## 3. Key Paths (maintainers)

- Span map: `src/agoraiq/pii.py`
- Quality: `src/agoraiq/quality.py`
- IRB UI: `src/agoraiq/web/static/app.js`
- Benchmarks: `docs/benchmark-results.md` §5.5
- Operator README: `README.md` / `README.zh-CN.md`
