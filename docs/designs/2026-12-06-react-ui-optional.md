# Design: an optional React UI that keeps one-file, no-Node delivery

Status: spike on branch `feat/react-ui` (2026-12-06). Owner asked to try
React so libraries such as Glisse, beUI and Bencho can be used, without
losing the single offline file and the no-build install.

## The two promises, restated

- **No build for users.** `pip install agoraiq` (including from git, as the
  Colab notebooks do) must never run Node. Developers of the React UI need
  Node; users do not.
- **One offline file.** `explorer.html` and the demo page open from disk with
  no network. Python already assembles these by inlining CSS, an embedded
  JSON payload and the JS.

## How both hold with React

1. `frontend/` is a Vite + React + TypeScript project.
2. `vite build` (library mode, IIFE) writes exactly one `demo.js` and one
   `demo.css` into `src/agoraiq/demo_assets/react/`. That output is
   **committed**, so installs from PyPI or git carry it.
3. `render_demo_html(payload, ui="react")` inlines those two files the same
   way it inlines the vanilla ones. Same `#demo-data` JSON contract.
4. CI job `frontend` runs `npm ci && npm run build` and fails if the
   committed bundle differs (`.gitattributes` keeps it byte-exact).
5. The vanilla UI stays the default (`--ui vanilla`); React is opt-in
   (`agora demo-site --ui react`) until it is clearly better.

## What changes in the invariants

- **`innerHTML`**: React DOM's own code contains it. The rule becomes: none
  of `innerHTML`, `outerHTML`, `insertAdjacentHTML` or
  `dangerouslySetInnerHTML` in our source (`frontend/src`), enforced by
  `tests/test_demo_react.py`.
- **No external URLs**: the bundle contains namespace strings
  (`http://www.w3.org/2000/svg`) and React's error-doc link. The rule
  becomes "the page makes no network request", checked in a real browser.

## Costs

- Size: React demo bundle is about 223 KB (70 KB gzip) against about 7 KB
  for the vanilla script. Fine for a page; worth watching for
  `explorer.html`, which may hold large payloads already.
- Two front ends to keep in step while both exist. The parity test compares
  visible text in English and Chinese after the same clicks.
- Contributors need Node 26 (`frontend/.nvmrc`) to change the React UI.
- A minified bundle is harder for reviewers to read inside a replication
  package than plain JS. The source is in the repo at the tagged version.

## Library notes (checked 2026-12-06)

- Glisse: MIT, React 18+. Glass needs content behind it; over flat pages it
  reads as an outline. Fits nav bars, sheets and the demo hero, not dense
  tables or charts.
- beUI: MIT, needs Tailwind 4 + Motion + shadcn CLI.
- Bencho: blocks MIT (site excluded), copy-a-folder React blocks.
- `charts.js` (plain SVG) can be wrapped in a React component instead of
  rewritten.

## Design passes (2026-12-06)

- **Glisse**: hero is Liquid Glass over a canvas that draws one dot per
  speaker turn in three role-coloured clusters (local pixels, so the glass
  can bend them). Glass top bar with an EN/中文 `SegmentedControl`, glass
  hero card, filled primary `Button`.
- **beUI** (vendored under `frontend/src/vendor/beui/`, MIT, see its
  `LICENSE.md`): pill `Tabs` for concerns, segment `Tabs` for strategies,
  spring-grown meters (Motion), and a `NumberTicker` headline shown only when
  every run moves the same way and the mean change is at least 1%.
- **Bencho**: reviewed, not used. Its blocks are showcase pieces whose props
  tune feel (bounce, pull) and whose options are hard-coded, so each would
  need rewriting to take data.
- **CSS layers**: Tailwind (utilities only, no preflight) lives in layers;
  Python wraps `tokens.css` in `@layer agoraiq-tokens` for the React page,
  because its unlayered `* { padding: 0 }` reset otherwise beats every
  utility. A small button reset sits in `@layer base` for beUI.
- **Size**: 634 KB JS (200 KB gzip) and 15 KB CSS after both passes.
- **Parity test** compares what assistive tech reads (aria-hidden overlays
  and the decorative figure excluded), with whitespace normalised.

## Order

1. Demo page (done in the spike: parity with vanilla).
2. Design pass on the React demo with one library at a time.
3. Workbench, one view at a time, behind `agora serve --ui react`.
4. `explorer.html` last (largest payloads, strictest offline needs).
