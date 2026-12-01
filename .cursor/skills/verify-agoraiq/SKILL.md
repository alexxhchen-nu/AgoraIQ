---
name: verify-agoraiq
description: Drive AgoraIQ the way a researcher does — CLI pipeline (`agora demo`/`agora run`) and the localhost FastAPI Workbench (`agora serve`) — to prove user-visible behavior with retained proof artifacts. Use when verifying UI/CLI changes, pipeline regressions, or Workbench flows.
---

# Verify AgoraIQ

Scripted proof harness for AgoraIQ's primary researcher surfaces: the Typer CLI and the 5-view Local Research Workbench. Prefer this skill over inventing ad-hoc curls or killing random `uvicorn` processes.

## Surfaces

- **Primary — Local Workbench**: `agora serve` at `http://127.0.0.1:<port>` (default `8765`), FastAPI SPA in `src/agoraiq/web/`.
- **Primary — CLI**: `agora demo`, `agora run`, `agora code`, `agora simulate`, `agora report`, etc. (`src/agoraiq/cli.py`).
- **Secondary — Air-gapped observatory**: `agoraiq_output/explorer.html` produced by a pipeline run; open as a static file after CLI/Workbench execution.
- Never drive a shared `~/.agoraiq` database or a Workbench the user started. Always isolate with `AGORAIQ_DB_PATH` and a disposable workspace.

## Launch

From the repo root, with `agora` on `PATH` (`pip install -e ".[dev,web]"`):

```bash
export PATH="$HOME/.local/bin:$PATH"
export AGORAIQ_VERIFY_STATE_DIR="/tmp/agoraiq-verify-$USER-$$"
CONTROL=".cursor/skills/verify-agoraiq/bin/verify-agoraiq"
chmod +x "$CONTROL"

"$CONTROL" launch --host 127.0.0.1 --port 8765
```

Ready means `/api/health` returns JSON with `version`, `offline_default: true`, and `workspace` equal to the disposable workspace under `AGORAIQ_VERIFY_STATE_DIR`. The helper waits for that state; a mere TCP accept is not enough.

Two verification runs may share a machine if they use different `AGORAIQ_VERIFY_STATE_DIR` values and different `--port`s. Do not reuse port `8765` if another verification instance already owns it.

## Doctor

```bash
"$CONTROL" doctor
```

Require `ok: true`. Checks: process alive, `/api/health` reachable, workspace match, offline default, instance-owned SQLite file. Run doctor first whenever anything looks off.

## Drive

Control binary: `.cursor/skills/verify-agoraiq/bin/verify-agoraiq`.

- **HTTP (Workbench user paths via the same REST the SPA calls):**
  ```bash
  "$CONTROL" http GET /api/health
  "$CONTROL" http GET /api/datasets
  "$CONTROL" http POST /api/simulate/preview --json '{"dataset_id":"municipal_ai_hearings","ticks":8,"seed":7,"topology":"echo_chamber","dynamics_model":"hegselmann_krause","intervention_strategy":"framing_shock"}'
  "$CONTROL" http POST /api/runs --json '{"goal":"Verify studio pipeline","dataset_id":"municipal_ai_hearings","topology":"echo_chamber","dynamics_model":"hegselmann_krause","intervention_strategy":"framing_shock","ticks":8,"seed":7,"offline":true}'
  ```
- **CLI (same isolated DB + workspace):**
  ```bash
  "$CONTROL" cli -- demo --yes --dir demo_sandbox --ticks 8 --seed 7
  ```
- Stable Workbench handles (for browser agents): tab buttons `role=tab` with names `1. Studio & Runner`, `2. Twin-World & Sandbox`, `3. Discourse Network`, `4. IRR Adjudication`, `5. Ablation, Eval & Compare`; primary CTA `#launch-run-btn` / accessible name `Execute Verified Pipeline`; theme `#theme-toggle` / `Toggle Light and Dark theme`. Prefer `data-tab` values `studio|observatory|network|adjudication|lab` over coordinates.

Read feature recipes under `features/` before claiming a feature works. Drive the mapped user path, not internal setters or test-only helpers.

## Evidence

Proof artifacts live under `.cursor/skills/verify-agoraiq/proofs/<run-id>/` and **must survive cleanup**.

```bash
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
"$CONTROL" http GET /api/health | tee /dev/stderr | \
  "$CONTROL" evidence write --name health.json --run-id "$RUN_ID" --stdin
```

Proof standards:

- Exercise the real user path (CLI command a researcher runs, or Workbench REST the SPA posts).
- Capture the action and the resulting state (command + stdout/JSON, plus a second read such as `GET /api/runs` or on-disk `agoraiq_output/` artifacts).
- Verify side effects: SQLite run rows, `sanitized_corpus.jsonl`, `explorer.html`, `parent_run_id` on child runs.
- Stay offline (`CI=true`, no LLM keys). Do not treat dry-run names as proof that the network was untouched — observe absence of live keys and `offline_default` / `force_offline` in responses.

## Cleanup

```bash
"$CONTROL" cleanup
```

Stops only the PID recorded in the instance meta file (process group). Deletes disposable workspace + DB under `AGORAIQ_VERIFY_STATE_DIR`. Never deletes `.cursor/skills/verify-agoraiq/proofs/`. Never `pkill agora` / `pkill uvicorn` by name.

## Helpers

| Command | Purpose |
|---|---|
| `bin/verify-agoraiq launch` | Start isolated `agora serve` |
| `bin/verify-agoraiq doctor` | Read-only instance health |
| `bin/verify-agoraiq http …` | Drive Workbench REST |
| `bin/verify-agoraiq cli -- …` | Drive `agora` CLI against instance DB |
| `bin/verify-agoraiq evidence write …` | Persist proof under `proofs/` |
| `bin/verify-agoraiq cleanup` | Tear down this instance only |

## Feature map

See [`features/README.md`](features/README.md). After app changes, refresh the map with `/maintain-verification-skill`.
