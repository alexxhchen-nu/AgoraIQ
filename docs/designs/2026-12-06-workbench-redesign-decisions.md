# Workbench redesign: decisions from the grilling session (2026-12-06)

Outcome of `/grill-with-docs`. Vocabulary is in `GLOSSARY.md`; hard-to-reverse
choices are in `docs/adr/0001` to `0003`. The next steps are `/prototype`,
then `/to-spec` and `/to-tickets`. Status: grilling complete; design exploration next.

## Why

The React spike (PR #41) swapped components into the old layout and came out
worse than the vanilla page: options hidden in scrolling tabs, glass on a flat
page, 90 times the script size, no design direction. The redesign starts from
the Researcher's workflow, not from components.

## Decided

| # | Decision |
| --- | --- |
| Scope | Everything: the Example study page and every Workbench view. |
| Q1 | Primary user is the **Researcher** who has never used a terminal. Reviewers are served by the Example study and the Report. |
| Q2 | Web UI only for now. Start it with a double-click **Launcher** and, in parallel, a Colab button. A terminal start stays documented with a tutorial. A desktop app is a later option, depending on technical difficulty. |
| Q3 | Built as if hosted: upload or fetch instead of typing local paths, a per-Study id and storage, no assumption of disk access. The server still binds to localhost with no login. |
| Q4 | Study-centred flow: a home that lists Studies, then Study steps Sources, Coding, Adjudication, Twin World, Report. The Lab is an advanced area. |
| Q5 | The public demo is the same React app showing one read-only **Example study**. |
| Q6 | The vanilla Workbench is deleted once React reaches parity and the owner approves. `explorer.html` stays vanilla (small, readable replication package). |
| Q7 | Flow: design directions through `/oil-ui-pro`, then `/prototype`, then `/to-spec`, `/to-tickets`, `/implement` with `/tdd` and `/code-review`, then `/retro`. Use Glisse, beUI and Bencho wherever they fit and do not conflict with best practice; skip a library where it does not help. More motion than the vanilla pages. |
| Q8 | Size budget in CI: Workbench at most 400 KB gzip, Example study at most 250 KB gzip. Revisit the numbers as the app grows. |
| Q9 | All copy exists in English and Chinese; the existing key-parity test applies. |
| Q10 | Launcher: see "Launcher research" below. |
| Q11 | Studies live in visible folders (ADR 0003). |
| Q12 | Existing ledger runs are grouped into a read-only "early runs" Study, not deleted. |
| Q13 | Steps are not locked: each shows a status (not started, done, needs attention) and a prominent "next step" button, and any step can be opened at any time. |
| Q14 | Sources step is one "Add material" panel: drag-and-drop upload (txt, md, pdf, docx, csv, jsonl), fetch from public providers (GovInfo hearings, OpenAlex, a single URL with an optional reader, saved bundles), and built-in datasets. Privacy options (flag names, replace names) live here. Everything that was command-line only gets a button. |
| Q15 | Long operations run in the background with live progress, a cancel button, freedom to browse elsewhere, and a notification on completion. |
| Q16 | A Settings page for the **Model connection**: offline (default) or online, endpoint and key (stored locally, never shown again), a Test connection button and model choice. Settings must reflect environment variables: show the effective value and where it comes from. |
| Q17 | The Report step can publish a **Published page**; the public Example study is generated the same way. |
| Q18 | The Report step offers: download the replication package (zip with `explorer.html`), read the methods and appendix in the page, and publish a page. |

## Launcher research (Q10)

The owner asked that a script-based launcher be left for technical users and
that better options be checked for non-technical users. Findings from public
sources (not yet tried in this repo):

| Option | What it is | Fit |
| --- | --- | --- |
| uv batch launcher (`run.bat`) | Double-click script that installs `uv`, then Python and the app on first run; updates by replacing files. Reported to trigger fewer antivirus false positives than PyInstaller. | Good for technical users and early testers. Needs internet on first run and shows a console window. |
| PyApp | A single Rust-built executable that bootstraps Python and the app on first run. | Simple to ship one file. Still needs internet on first run; unsigned executables raise SmartScreen warnings. |
| BeeWare Briefcase | Produces MSI (Windows), DMG (macOS) and Linux packages with Python embedded. | Most familiar for non-technical users (a normal installer and Start menu entry). More setup; macOS needs signing and notarisation to avoid warnings. |
| Tauri with a Python sidecar | A native window around the web UI, with the FastAPI server bundled by PyInstaller. | The "real desktop app" path. Large installers (one project reports about 500 MB) and the most work; the later option. |

Recommendation: ship the uv launcher plus the terminal tutorial now, and run a
short spike on Briefcase and PyApp to choose the non-technical installer. The
real cost for non-technical users is code signing (Windows SmartScreen, macOS
Gatekeeper), which needs paid certificates; that is a decision for the owner
before any installer is promised.

## Round 3 (settled 2026-12-07)

| # | Decision |
| --- | --- |
| Q19 | **The interface wins.** A setting saved in the Settings page overrides an environment variable. An environment variable only supplies the default shown there (with its name, so the source is visible). A hosted deployment can lock a setting through an environment variable, because there the operator, not the user, owns it. |
| Q20 | The installer spike (Briefcase, PyApp) waits until the web UI is built; the uv launcher is enough for testing. |
| Q21 | Three design directions through `/oil-ui-pro` before one is chosen and prototyped. |

The design tree has no open branches. Next: three directions, then `/prototype`, `/to-spec`, `/to-tickets`.

## Design round 1 (2026-12-07)

Three directions were compared on the same Study page: A Atelier (editorial, light), B Observatory (dark, glass over a live data field), C Guided (a big next step with colour-coded stages). **The owner chose C · Guided** and asked for different colours. Three palettes of C are being compared: C1 Dusk (indigo and coral), C2 Moss & Clay (green and clay) and C3 Graphite & Lime (near-black and lime). Candidate sources are in `.scratch/workbench-redesign/` (not committed).

Round 2 of colour: the owner liked C3 Graphite & Lime best and asked for a more academic look that fits the current rust and teal theme. Three variants were made on a graphite hero with Instrument Serif headings and paper tints from `tokens.css`: D1 Rust & Teal (our own pairing), D2 Lime (softened), D3 Gilt.

Round 3 (2026-12-07): the owner prefers D2 (lime). A font comparison (bold sans, serif, mixed; English and Chinese) and three 中国色 palettes (Z1 苍绿 x 苹果绿, Z2 水牛灰 x 橄榄黄绿, Z3 鸽蓝 x 蝶黄, from zhongguose.com) were produced. Open point for the spec: Instrument Serif has no Chinese glyphs, so Chinese titles fall back to a system serif that most laptops lack (Noto Serif SC is installed on the owner's machine only); shipping a subset CJK font costs bytes against the size budget (Q8). Chinese lines also need better line breaking.

## Typography and colour system (2026-12-07)

- **Typography: bold sans** (Inter Tight, heavy and tightly tracked). Chinese uses the system sans (PingFang SC, Microsoft YaHei, Noto Sans SC), which every OS ships, so no CJK font needs embedding and the Chinese-serif size concern is closed. Chinese line breaking still needs care (no orphan characters).
- **Colour: a Material 3 style role system**, following the owner's note (source colour, five key colours, tonal palettes, 26 roles, light and dark, three contrast levels). The source colour comes from the 中国色 lime family: 苹果绿 #bacf65, 芽绿 #96c24e or 橄榄黄绿 #bec936. Our rust #9A3412 and teal #115E59 are added as harmonised custom colours (rust marks needs-attention, teal marks saved or positive). Generated tokens and a live proof page are in `.scratch/workbench-redesign/m3/` (not committed).
- **Role mapping**: hero = inverse surface with inverse-primary button; done stages = primary and secondary containers; needs attention = rust container; upcoming = tertiary and neutral containers.
- **Verified**: all 18 combinations (3 sources x light/dark x standard/medium/high) pass 4.5:1 for text pairs (7:1 at high contrast) and 3:1 for edges; checked in a browser.
- **Gotcha**: the Python port `materialyoucolor` 3.1.0 defaults to the 2025 spec, which gave wrong dark-mode values (tertiary container unchanged) and did not reproduce Material's published baseline. Pin `spec_version=\"2021\"`. The build must pin it too.

## Round 4: less hue, more shading (2026-12-07)

The owner asked for fewer colours and more shading, referencing a 3-colour poster palette (冰粉色 #FFE5EC, 电光蓝 #4D7CFE, 深美色 #4B2E83), plus Kubai and a dot engine for icons where they fit. Three candidates keep one layout and make hierarchy from tone and elevation, not hue: S1 Tonal Lime, S2 Ice-Electric-Deep (the poster palette), S3 Graphite Shade. State is carried by shade: done = pale tonal fill, now = raised and darkest or most saturated, not started = flat with an outline.

- **Icons**: Kubai Line (`semibold-600`) for steps and actions; mapping: Sources folder-open, Coding list-checks, Adjudication scale, Twin World git-compare, Report file-text, Upload upload, Congress hearings database, Web page search, Built-in dataset flask, Settings sliders, Offline model shield-check, Language languages.
- **Dot engine**: read as the dot-matrix family (Doticon, dot-matrix-animations). Neither repo declares a licence, so their code is not used; a small 5x5 dot-grid loader was drawn from scratch and is used only for working states (background jobs), with a reduced-motion fallback.
- **Lint**: the screenshot tool caught text contrast lowered by `opacity` on the blue card; opacity is not used on text over saturated fills. Remaining `boxedGroups` note is the dashed add-material drop targets, which are intentional.


## Logged for later: user-chosen colour schemes (2026-12-07)

Not built yet; recorded so the design leaves room for it.

- **Direction**: a Researcher will be able to choose their own colour scheme in Settings (and, once hosted, per account). The Material-style role system already supports this: one source colour, a theme (light or dark) and a contrast level generate every role, so a scheme is three small values, not a full palette.
- **Presets**: the owner likes S3 Graphite Shade (neutral shading with one lime accent) and wants it kept as a preset. S2 Ice, Electric, Deep stays the current default direction.
- **Constraints to keep now**: every colour in the app is read from roles (no hard-coded hex in components), so swapping a scheme never needs component changes; every scheme must pass the same contrast checks (7:1 body text, 3:1 edges) before it can be offered, which the generator already audits.
- **Status**: no code or design change made for this. The S2 readability pass (7:1 text, larger type, reviewed copy) is prepared in `.scratch/workbench-redesign/` (`make_s2.py`) but has not been run or committed.

## S2 readability pass (2026-12-07)

The owner chose S2 and asked for more contrast, easier reading and adjusted type, plus a copy review with `/oil-tone`.

- **Contrast**: body and label text now meets 7:1 against its fill (button, "up next" card, done cards, upcoming cards, tabs, hero text at both gradient ends); outlines and dashed targets meet 3:1. The poster blue #4D7CFE only reaches 5.1:1 with dark text, so fills use the same hue and chroma at a lighter tone, #7899ff (7.0:1). The exact poster blue is kept as a brand reference, not as a fill under text.
- **Type**: body 16 px at weight 500, card text 15 px, smallest text 13 px (was 12 to 13.5 at lower weight), looser heading tracking (-0.02em instead of -0.035em), strict Chinese line breaking, hearing IDs and "read-only" kept on one line.
- **Copy review (`/oil-tone`)**: removed an invented time estimate ("About 10 minutes"); the hero now says "37 passages left", a real number. The chip says "Up next" instead of repeating "37 to decide". Hero text says which two readers disagree ("The two coders ...") instead of an unexplained "They". The source line says what the IDs are (three congressional hearings from GovInfo). Twin World is explained in plain words. Chinese: "步已完成" became "已完成", the awkward "仅按角色署名" became "发言人只显示角色", and the Twin World line was rewritten to read naturally. Step names stay consistent with the glossary (资料来源, 编码, 裁定, 平行世界, 报告).
- **Open**: the status line "Fetching hearings 62%" and "37 passages left" are mock values; real values must come from the job and the data.

## Text-on-fill rule (2026-12-07, supersedes the blue note above)

The owner found dark text hard to read on darker colours. A 7:1 ratio on a mid-tone saturated blue passed the maths but read poorly, so the earlier lightened blue (#7899ff with near-black text) is withdrawn.

- **Rule**: a fill darker than mid-tone carries light text; dark text goes only on light fills. Fills in the mid-tone band (roughly HCT tone 45 to 65) do not carry text at all. This is Material's own pairing (strong fills with on-colour text, containers with dark text) and is what the role generator should enforce.
- **Applied in S2**: the "up next" card is a deep blue #024bce with white text (7.2:1); the primary button on the hero is the light pink #FFE5EC with deep-violet text (14.4:1); the light-blue progress ring #adbfff carries no text (9.9:1 against the hero, graphic only). Done cards stay light pink with dark text; the hero stays deep violet with white text.
- **Check to add to the build**: for every role pair, fail the build when dark text sits on a fill with tone below 50, or light text on a fill above 60, in addition to the contrast ratio.