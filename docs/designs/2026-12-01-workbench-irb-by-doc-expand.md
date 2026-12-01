# Workbench narrow wedge — IRB panel expand-by-document

- **Date**: 2026-12-01 (America/Chicago)
- **Pick**: **4** (Workbench UI flow)
- **Wedge**: Make Studio IRB panel show **per-document samples in
  expandable rows**, not a flat one-line summary. Do **not** redesign the
  5-view Workbench.

## Status quo

`renderIrbPanel` already lists `irb_warnings.by_doc` as plain `<li>` text:
`doc_id: N hit(s) — sample1, sample2, sample3`. Corpus-level samples are a
separate flat list. Operators cannot expand one document’s samples while
collapsing others.

## Approach (chosen)

Use native `<details>` / `<summary>` per `by_doc` entry:

- Summary: `doc_id` + hit count
- Body: full capped `samples` list for that document
- Keep corpus-level sample list and download action unchanged
- Cap displayed docs (existing slice) and reuse sample strings as text nodes
  (no `innerHTML`)

## Out of scope

- Changing `_NAME_DENYLIST` / heuristic FP rates
- Defaulting warn/redact toggles for open-gov
- Impeccable full visual redesign

## Done when

- Studio IRB panel renders expandable by-doc blocks when `by_doc` is present
- `node --check` on `app.js` passes; static/regression tests cover the markup
  contract; ruff + pytest coverage gates green
