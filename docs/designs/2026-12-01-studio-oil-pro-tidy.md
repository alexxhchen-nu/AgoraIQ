# Studio tidy (existing workbench)

- **Date**: 2026-12-01 (America/Chicago)
- **Intent**: tidy one shared page. Keep Warm Editorial Lab tokens, type, and controls. Do not rebrand.
- **Stage**: confirmed scope from the prior recommendation, then implemented.

## What this page is

Studio is where a researcher picks a dataset and runs the verified pipeline, then reads the ledger and IRB name samples.

## Reference

Uizze had no direct research-workbench match. Closest screens:

- [yr.no Oslo forecast table](https://uizze.com/packs/6e05b402-c124-41d2-b3fb-8cc6faeabab5) — identity in one band, then the table.
- [Appwrite Cloud member settings](https://uizze.com/packs/e74c503e-3e5d-42f5-8809-1105a80a6637) — one primary action beside the table it affects.

Colors, fonts, and radii stay on `tokens.css`. Utopia’s type calculator was a related table, not the layout source.

## Changes

1. Top bar keeps the name, version, air-gap badge, active run, and theme. κ and ΔPol stay on the ledger and the observatory, not in the header.
2. Workspace, LLM, and run count sit on the ledger card.
3. Every view uses one title per card. The eyebrow line is gone.
4. “Execute Verified Pipeline” is alone on its row. Name toggles sit underneath. The button shows a running state, then restores its label.
5. With no runs, study setup is open and first. After the first run, the ledger and IRB panel move first and setup collapses. A later refresh does not close setup if the researcher opened it again.
6. The dataset control spans the card so the full dataset id is visible. The run card does not stretch to the dataset card’s height.
7. At 520px and below, the run button and name toggles stay pinned to the bottom of the Studio view while setup is open. They hide when setup is collapsed or another view is active.
8. Topology, dynamics, and intervention menus show a readable name. The option value stays the method id (`echo_chamber`, `hegselmann_krause`, `framing_shock`, and the rest). The ledger and comparison tables use the same names.
9. Adjudication keeps one filled button, “Save Adjudications”. “Re-compile & Re-simulate” is an outline button and says it writes a new child run.

Oil UI Pro showcase cards (`assets/cards/showcase`) are brand posters: one short line and one link. That one-action idea is what the adjudication row uses. The posters, glow, and wordmarks stay out of the workbench.

## Review

An isolated pass over the 1440×900 and 390×844 screenshots found no blocker. It asked for the run button on the first phone screen, a full dataset id, and less empty stretch in the run card. Those three are in. Input text at 13.5px and the 10px flag chip were already in the workbench and were left alone.
