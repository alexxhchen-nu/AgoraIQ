# Twin-world sandbox preview

The Twin-World & Sandbox view lets a researcher tweak topology, dynamics, and intervention parameters and preview Baseline vs Counterfactual trajectories with live ΔPolarization without writing a full provenance run.

## Sub-features

- `sandbox-preview` posts `/api/simulate/preview` with parameter deck values.
- `sandbox-t0-identity` checks tick-0 baseline and counterfactual metrics match.
- `sandbox-bounds` checks opinions/polarization stay in scientific bounds in returned trajectories.

## How to get to it (user POV)

- Open Workbench tab `2. Twin-World & Sandbox`.
- Adjust dataset / dynamics / intervention / ticks controls.
- With live toggle on, the SPA refreshes the SVG chart from `/api/simulate/preview`.

## Driving it with verify-agoraiq

Preconditions:

- `verify-agoraiq doctor` reports `ok: true`.

- **Preview.** Run `verify-agoraiq http POST /api/simulate/preview --json '{"dataset_id":"municipal_ai_hearings","ticks":8,"seed":7,"topology":"echo_chamber","dynamics_model":"hegselmann_krause","intervention_strategy":"framing_shock"}'`. Status `200`.
- **Confirm twin-world identity at t=0.** Response is a `SimulationComparisonResult` JSON dump. Assert `baseline_trajectory[0].mean_opinion == counterfactual_trajectory[0].mean_opinion` and the same for `polarization_index`.
- **Confirm bounds.** For every metric in both trajectories, assert `polarization_index` ∈ [0, 1] and `mean_opinion` ∈ [-1, 1].
- **Proof.** Save the preview JSON via `evidence write --name sandbox-preview.json` and record top-level `delta_polarization`.

## Gotchas

- Preview does not create a ledger run; do not treat missing `GET /api/runs` entries as failure for this feature.
- Changing only the intervention should keep t=0 identical; if t=0 diverges, the causal twin-world contract is broken.
- Request field is `dynamics_model` (not `dynamics`); intervention may be a strategy name string accepted by `SimulatePreviewRequest`.
