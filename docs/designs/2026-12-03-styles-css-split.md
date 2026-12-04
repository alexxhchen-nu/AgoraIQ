# Workbench `styles.css` split

- **Date**: 2026-12-03 (America/Chicago)
- **Status**: Approved by the owner 2026-12-03 with the amendments in
  "Decisions after review" below; implemented in `3a9eee3`.
- **Goal**: Break `src/agoraiq/web/static/styles.css` (2,086 lines) into
  view-sized files so a change to one view touches one file, with **zero
  visual change** and no new build step.
- **Trigger**: `oil-code-review` flagged the file as over its 500-line
  guideline while reviewing the icon work (`0523d7c`).

## Constraints (from the repo, not negotiable)

| Constraint | Source |
|---|---|
| No Node build, no CDN, no `@import` in Workbench CSS | `tests/test_v040_workbench.py::test_workbench_styles_css_tokens_and_dark_safety`, README "zero-CDN, zero-Node-build" |
| Only `/static/fonts/*.woff2` may appear in `url(...)` | same test |
| Static assets are served from the installed package (`importlib.resources`) with `Cache-Control: no-store` | `web/api.py::_read_static_asset`, `_static_asset_response` |
| `tokens.css` loads before layout CSS | `tests/test_v040_workbench.py` (`idx_tokens < idx_styles`) |
| HTML report exports inline `tokens.css` only | `report_html.py:1127`, so exports are unaffected by this split |

## Existing solutions considered

1. **Do nothing (keep one file).** The file already has 13 section headers that
   map to views (lines 1, 70, 302, 592, 624, 786, 846, 1029, 1228, 1417,
   1483, 1501, 2056). Cost: zero. Downside: merge conflicts and long scrolls
   when two views change at once. **This is a real option.**
2. **Bundler (Lightning CSS, esbuild, PostCSS `postcss-import`).** Standard way
   to author many files and ship one. **Rejected**: adds a Node/Rust build step
   the project explicitly avoids.
3. **Native CSS `@import`.** No build, browser fetches each file.
   **Rejected**: banned by the dark-safety test, and it serialises downloads.
4. **Starlette `StaticFiles(packages=[("agoraiq.web", "static")])` mount.**
   The framework's own way to serve a package's static folder
   ([Starlette docs](https://github.com/encode/starlette/blob/master/docs/staticfiles.md)).
   **Not recommended now**: it serves every file in the folder (today's routes
   are an explicit allowlist), and adding `no-store` needs a subclass. It is a
   larger security-relevant change than the split needs.
5. **Multiple `<link>` tags plus the repo's own allowlist pattern.** Reuse the
   `_ALLOWED_FONTS` + one parameterised route pattern already in `api.py`
   for CSS. Cascade order is preserved because browsers apply `<link>` sheets
   in document order, so contiguous slices concatenated in order equal the
   original file. **Recommended if we split.**

CSS cascade layers (`@layer`) are not needed: slicing contiguously keeps the
exact source order, so specificity and order ties resolve the same way.

## Proposed file map (contiguous slices, original order)

| New file | Current lines | Contents | ~Lines |
|---|---|---|---|
| `css/shell.css` | 1–623 | App shell, overflow guards, table wrapper | 623 |
| `css/studio.css` | 624–845 | IRB warnings panel, dataset preview | 222 |
| `css/views-observatory-network.css` | 846–1227 | Views 2 and 3 | 382 |
| `css/views-adjudication-lab.css` | 1228–1482 | Views 4 and 5 | 255 |
| `css/surfaces.css` | 1483–2055 | Shared typography, dark editorial surfaces | 573 |
| `css/icons.css` | 2056–2086 | Icon sprite and `.ico` | 31 |

Two files stay slightly over 500 lines. Splitting them further means cutting
inside a section, so leave them.

## Implementation steps

1. **Equivalence check first**: before deleting `styles.css`, confirm the new
   sheets concatenated in `_WORKBENCH_STYLES` order equal it byte for byte
   (normalising line endings), for example by diffing against
   `git show HEAD:src/agoraiq/web/static/styles.css`. After the split, keep a
   permanent test that `/static/styles.css` (the compatibility route) equals
   the concatenation, so the order cannot drift.
2. `api.py`: add `_WORKBENCH_STYLES` (ordered tuple) and one route
   `/static/css/{filename}` that 404s anything not in the tuple, mirroring
   `static_font`. Keep `/static/styles.css` for one release, serving the
   concatenation, so cached tabs and external links keep working.
3. `index.html`: replace the single `<link href="/static/styles.css">` with
   the six links, in order, after `tokens.css`.
4. Tests: add a helper `_workbench_css(client)` that fetches and joins all
   sheets; switch the tests that read `styles.css` text (`test_v040_workbench.py`
   lines ~126, 196, 221, 279, 309; `test_web_api.py` ~54;
   `test_v040_backend.py` ~364) to it. Assertions stay the same.
5. Packaging: confirm the hatch wheel includes `static/css/*.css`
   (`[tool.hatch.build.targets.wheel]`), and add a test that each allowlisted
   sheet loads via `importlib.resources`.
6. Verify: ruff, full pytest with coverage gate, `node --check`, and
   desktop/mobile EN/ZH screenshots compared against current ones (expect
   pixel-identical).

## Decisions after review (owner, 2026-12-03)

These override the implementation steps above where they differ.

- **No compatibility route.** `/static/styles.css` is removed, not kept for a
  release. Only `index.html`, tests and historical docs referenced it, all
  assets are `no-store`, and HTML exports inline `tokens.css` only.
- **Equivalence is a one-time check**, run when the split is made (the six
  sheets concatenated in order must equal the old file byte for byte). No
  permanent equivalence test, since the old file no longer exists.
- **Agreed test seams** (`tests/test_workbench_css_sheets.py`):
  1. `GET /static/css/<sheet>` returns 200, `text/css`, `no-store` for each
     allowlisted sheet; anything else is 404.
  2. `/` links `tokens.css` first, then the six sheets in cascade order.
  3. Each sheet loads through `importlib.resources`.
- **Existing tests** read the layout CSS through `tests/css_helpers.py`,
  which follows the sheet links on `/` (the same path a browser takes).
- **Manual check, not a test**: computed styles of every element (including
  `::before`/`::after`) compared between the old and new builds across the
  5 views, EN/ZH, desktop 1440x900 and mobile 390x844.

## Risks

- **Silent cascade change** if a slice is reordered. Mitigated by the
  one-time byte-equivalence check at split time and the link-order test
  (seam 2).
- **Installed-wheel 404** if the new folder is not packaged. Mitigated by
  step 5.
- **Six requests instead of one.** Local server, `no-store`; negligible.

## Recommendation

Low urgency. Do it when the next multi-view CSS change is planned, as its
first commit. Until then, option 1 is acceptable.
