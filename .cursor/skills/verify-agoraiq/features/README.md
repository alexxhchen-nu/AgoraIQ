# AgoraIQ verification map

This directory is the maintained source for verifying researcher-facing behavior of AgoraIQ. Read the index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- Install editable package: `pip install -e ".[dev,web]"` and put `$HOME/.local/bin` on `PATH`.
- Launch with `.cursor/skills/verify-agoraiq/bin/verify-agoraiq launch` into a disposable `AGORAIQ_VERIFY_STATE_DIR`.
- Run `verify-agoraiq doctor` and require `ok: true` with matching workspace and `offline_default`.
- Never drive a Workbench or SQLite DB that this verification run did not start.
- Prefer offline deterministic paths (`CI=true`, no LLM API keys).

## Driving conventions

- Start every recipe from a freshly launched instance unless preconditions say otherwise.
- Prefer Workbench REST paths the SPA uses and CLI flags from `agora --help` over scraping DOM coordinates.
- Treat every command as literal. Keep dataset IDs and JSON keys unchanged.
- Restore nothing to the user's `~/.agoraiq`; isolation is mandatory.
- Retain proof artifacts under `.cursor/skills/verify-agoraiq/proofs/`.

## Proof and skip reporting

- Capture the user action and the resulting state, not only the final JSON field.
- HTTP proof includes status code + body, plus a second read (`GET /api/runs` or artifact file).
- CLI proof includes command, stdout, stderr, exit code, and on-disk `agoraiq_output/` files.
- Record the feature ID and entry point used with every artifact.
- Report an unreachable path with the attempted command and unmet precondition.
- Do not report a skipped entry point as verified through a different path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the user-visible behavior. It then uses exactly four H2 sections in this order.

1. `Sub-features`
2. `How to get to it (user POV)`
3. `Driving it with verify-agoraiq`
4. `Gotchas`

## Features

- [CLI end-to-end demo](./cli-demo.md) covers `agora demo --yes` sandbox pipeline and replication artifacts.
- [Studio verified pipeline](./studio-pipeline.md) covers Workbench Studio execute + run ledger.
- [Twin-world sandbox preview](./twin-world-sandbox.md) covers live `/api/simulate/preview` counterfactual trajectories.
- [IRR adjudication & re-simulate](./irr-adjudication.md) covers saving adjudications and immutable child runs.
- [Theme toggle](./theme-toggle.md) covers Light/Dark persistence affordance on the Workbench shell.
