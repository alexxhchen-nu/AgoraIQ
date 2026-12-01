# CLI end-to-end demo

The demo provisions a small CSS sandbox corpus and runs the full 5-stage pipeline offline so a researcher can see coding, discourse, twin-world simulation, and `explorer.html` without API keys.

## Sub-features

- `demo-run` executes `agora demo --yes` against the isolated workspace.
- `demo-artifacts` materializes collision-safe files under `agoraiq_output/`.
- `demo-observatory` produces air-gapped `explorer.html` with embedded study data.

## How to get to it (user POV)

- From a terminal in the project: `agora demo --yes`.
- Optional: `agora demo --yes --dataset municipal_ai_hearings --dir <study_dir>`.

## Driving it with verify-agoraiq

Preconditions:

- `verify-agoraiq doctor` reports `ok: true`.
- No prior `demo_sandbox/agoraiq_output` contents are required; the command creates them.

- **Run demo.** Execute the offline sandbox pipeline. Run `verify-agoraiq cli -- demo --yes --dir demo_sandbox --ticks 8 --seed 7`. Exit code `0`; stdout mentions completed workflow / κ / ΔPol style summary text.
- **Confirm artifacts.** List the output directory under the instance workspace. Require files `sanitized_corpus.jsonl`, `irr_report.json`, `simulation_results.json`, and `explorer.html` inside `demo_sandbox/agoraiq_output/` (or collision-safe `_N` variants).
- **Confirm air-gap.** Read `explorer.html` and assert it contains `<!DOCTYPE html>` (case-insensitive) and no `src="http` / `href="http` external CDN references.
- **Proof.** Save CLI JSON and a short `ls` of `agoraiq_output/` via `verify-agoraiq evidence write --name cli-demo.json --run-id <id> --stdin` and copy `explorer.html` into the same proof directory as `explorer.html`.

## Gotchas

- Without `--yes`, the CLI prompts for step approval and will hang in non-interactive agents.
- Default demo directory `./agoraiq_demo_sandbox` is relative to the instance workspace, not the git root.
- Collision-safe naming may yield `explorer_1.html` if a prior run left artifacts; assert via stem prefix, not only the exact basename.
- Live LLM keys in the environment can change coding behavior; the helper strips known key env vars, but do not re-export them mid-run.
