# Workbench UI polish (narrow)

- **Date**: 2026-12-01 (America/Chicago)
- **Mode**: Impeccable `polish` on Operate surface (Studio ledger / IRB)
- **Goal**: Fix noisy Studio ledger / IRB cues without redesigning the 5 views.
- **Incumbent authority**: existing `tokens.css` / `styles.css` (no PRODUCT.md /
  DESIGN.md yet — offer `/impeccable init` after ship).

## Problems (from live preview)

1. FLAGS always paints muted `WARN` / `REDACT` / `OCR` chips even when off —
   reads as if redact/OCR ran.
2. Ledger **Inspect & Export** packs 7 controls per row (3 nav + 4 formats).
3. IRB panel repeats the same name samples at corpus level and again under
   each document.

## Fixes

1. Flag chips: render **only active** signals (`warn_names`, `redact_names`,
   `ocr_count > 0`, `name_hits`, `quality_flagged`). Empty → em dash.
2. Export formats → one `<details class="export-menu">` with four links
   (inline expand; avoids `table-wrap` overflow clipping); keep Inspect /
   Network / Adjudicate as primary buttons.
3. When `by_doc` is present, skip the flat corpus “Sample spans” list (by-doc
   expand is the source of truth).

## Verification

- `ruff` / `pytest` (489) / coverage ≥90% / `node --check app.js`
- Impeccable `detect`: pre-existing side-tab borders elsewhere in
  `styles.css` left untouched (outside this polish scope)
- Screenshots: `/opt/cursor/artifacts/workbench-ui-polish-*.webp`

## Out of scope

- Token / theme redesign, full Impeccable craft/rebrand, mobile ledger
  column collapse (table still horizontal-scrolls on ~390px).
