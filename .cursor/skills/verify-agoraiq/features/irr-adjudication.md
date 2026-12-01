# IRR adjudication & re-simulate

IRR Adjudication lets a researcher resolve Coder A vs Coder B disagreements, persist decisions, and spawn an immutable child re-simulation linked by `parent_run_id` without mutating the parent run's artifacts.

## Sub-features

- `adj-load` loads adjudication queue items for a completed parent run.
- `adj-save` persists decisions via `POST /api/runs/{id}/adjudications`.
- `adj-resim` creates a child run with `parent_run_id` set and parent artifacts unchanged.

## How to get to it (user POV)

- Complete a Studio pipeline run (or CLI demo) so a parent run exists.
- Open Workbench tab `4. IRR Adjudication`, choose decisions, save.
- Click the UI control that triggers re-compile & re-simulate (API: `POST /api/runs/{id}/resimulate`).

## Driving it with verify-agoraiq

Preconditions:

- A completed parent run exists (finish `studio-pipeline` or `cli-demo` first and note `run_id`).
- Parent artifacts include `sanitized_corpus.jsonl` and `qualitative_annotations.jsonl`.

- **Fetch queue.** Run `verify-agoraiq http GET /api/runs/{run_id}/adjudications`. Status `200`.
- **Save decisions.** If the queue is empty, still POST an empty or no-op batch only when proving the endpoint; for a real disagreement item, POST decisions matching `AdjudicationBatchRequest` (`adjudications: [...]`). Status `200`; response lists persisted rows.
- **Re-simulate.** Run `verify-agoraiq http POST /api/runs/{run_id}/resimulate --json '{}'`. Status `200`; body includes `parent_run_id` equal to the parent and a new child run id.
- **Confirm immutability.** `GET /api/runs/{parent}` still returns the same `run_id` and `parent_run_id: null`. Child detail has `parent_run_id` = parent. Parent on-disk artifact SHA-256 for `sanitized_corpus.jsonl` is unchanged after resimulate.
- **Proof.** Save parent detail, resimulate response, child detail, and the before/after SHA-256 pair under `proofs/<id>/`.

## Gotchas

- Resimulate fails with `400` if parent corpus/annotations are missing — that is a precondition failure, not a skipped pass.
- Empty adjudication queues are valid; immutability and `parent_run_id` linkage are still required proof.
- Never overwrite parent files to "fix" a failed child run; report the failure.
