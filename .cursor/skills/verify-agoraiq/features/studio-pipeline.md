# Studio verified pipeline

Studio & Runner lets a researcher pick a built-in dataset, set dynamics/intervention parameters, execute the verified pipeline, and inspect the Run Ledger with κ and ΔPol.

## Sub-features

- `studio-datasets` lists built-in CC0 datasets.
- `studio-execute` posts a full offline pipeline run.
- `studio-warn-names` optionally posts `warn_names: true` (IRB name-like counts; no rewrite).
- `studio-irb-panel` surfaces samples / by_doc after a warn-names run; download via `/api/runs/{id}/artifacts/irb_name_candidates`.
- `studio-ledger` shows the new run in `GET /api/runs` with completed status, metrics, and IRB/OCR flag chips.

## How to get to it (user POV)

- Open Workbench tab `1. Studio & Runner`.
- Choose a dataset, set ticks/seed, optionally enable `Warn names (IRB heuristic)` (`#run-warn-names`), click `Execute Verified Pipeline`.
- Inspect the Run Ledger table for the new run.

## Driving it with verify-agoraiq

Preconditions:

- `verify-agoraiq doctor` reports `ok: true`.
- Built-in dataset `municipal_ai_hearings` is available from `GET /api/datasets`.

- **List datasets.** Run `verify-agoraiq http GET /api/datasets`. Status `200`; body is a non-empty list including `dataset_id` `municipal_ai_hearings`.
- **Execute pipeline.** Run `verify-agoraiq http POST /api/runs --json '{"goal":"Verify studio pipeline","dataset_id":"municipal_ai_hearings","topology":"echo_chamber","dynamics_model":"hegselmann_krause","intervention_strategy":"framing_shock","ticks":8,"seed":7,"offline":true}'`. Status `200`; body includes a `run_id` and completed/success status fields used by the SPA.
- **Optional warn-names.** Same POST with `"warn_names":true` must still return `200`; SPA `#run-warn-names` maps to this field. Detail should include `irb_warnings` / `irb_flags`; `#irb-panel-host` renders samples. Download candidates: `GET /api/runs/{run_id}/artifacts/irb_name_candidates` (200 + JSONL). Optional `"redact_names":true` sets `irb_flags.redact_names` without dropping warn samples.
- **Read ledger.** Run `verify-agoraiq http GET /api/runs`. The new `run_id` appears with `irb_flags`; detail via `GET /api/runs/{run_id}` includes simulation metrics and `parent_run_id: null`.
- **Proof.** Save the POST response and the matching GET detail under `proofs/<id>/studio-run.json` and `studio-run-detail.json`. Confirm workspace `agoraiq_output` (or run target dir) contains `simulation_results.json` and (when warn-names) `irb_ingest_meta.json` + `irb_name_candidates.jsonl`.

## Gotchas

- Long runs: keep `--timeout` high on `http` (default 120s). Tiny `ticks` (8) keeps proofs fast.
- `offline: true` must be set for deterministic CI; omitting it still defaults offline in health, but be explicit.
- Browser-only proof without the ledger GET is incomplete — the SPA may show a transient status while the API already finished.
