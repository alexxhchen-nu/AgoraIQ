---
name: verify-twin-world-invariants
description: Formally check AgoraIQ twin-world causal simulation invariants (t=0 identity, opinion/polarization bounds, seed determinism) against the real Python dynamics code with Hypothesis. Use when changing simulator.py, dynamics.py, intervention handlers, or anything that affects Baseline vs Counterfactual trajectories.
---

# Verify twin-world causal invariants

## Property (plain words)

**Promise:** A twin-world run that shares the same agents, topology, seed, and ticks must start Baseline and Counterfactual in the identical macro state at tick 0; every later tick's mean opinion stays in [-1, 1] and polarization stays in [0, 1]; repeating the same inputs reproduces the same trajectories.

**Harm if broken:** Researchers would attribute policy effects to an intervention that never happened (t=0 divergence), report impossible polarization, or publish non-replicable results.

## Why Hypothesis (not TLA+)

The question is whether **this Python code** keeps those invariants for many inputs. Hypothesis searches the real `run_social_simulation` / `get_dynamics_step` implementations. A separate TLA+ model would restate the design without catching a missing `_clamp_opinion` call in one dynamics branch.

## When to run

Run before finishing any change that touches:

- `src/agoraiq/simulator.py` (`run_social_simulation`, `_simulate_world`, network build)
- `src/agoraiq/dynamics.py` (any `step_*`, clamps, intervention handlers)
- Call sites that construct `InterventionSpec` or alter seed handling

If the change is intentional (new metric range, deliberate asymmetric t=0), update this skill and move the sync commit only after confirming the checks describe the new code.

## How to run

```bash
export PATH="$HOME/.local/bin:$PATH"
pip install -e ".[dev,web]"
pip install -r .cursor/skills/verify-twin-world-invariants/requirements.txt
python3 .cursor/skills/verify-twin-world-invariants/check_invariants.py
```

One command, reproducible via the pinned Hypothesis lower bound in `requirements.txt`. Typical runtime is under a minute on a developer laptop. Expect exit code `0` on PASS and non-zero on FAIL (do not hide failures behind `| tail` without `set -o pipefail`).

List covered symbols:

```bash
python3 .cursor/skills/verify-twin-world-invariants/check_invariants.py --list-coverage
```

## Bounds and assumptions

- Agents: 4–10 with initial opinions in [-1, 1]
- Ticks: 1–12
- Seeds: 0–10000 (determinism examples 0–5000)
- All `DynamicsModel`, `NetworkTopology`, and `InterventionStrategy` enum values are sampled
- Offline-only (`force_offline=True`); deliberation text is not part of the invariant
- Does **not** prove continuous-time limits, floating-point associativity across platforms, or UI chart rendering

## Reading a failure

Hypothesis prints the shrinking counterexample. Translate it as:

1. Which dynamics / topology / strategy / seed / tick failed
2. Whether t=0 identity, a bound, or determinism broke
3. Open the matching `step_*` or `_simulate_world` path in `dynamics.py` / `simulator.py`

Do not weaken the property to silence a real violation. Report the counterexample; only change product code if the user asks.

## Distinguishing a real bug from a modeling error

- **Real bug:** Removing `_clamp_opinion` from a dynamics step, or applying the intervention on the baseline world, makes the check fail. Reverting restores PASS.
- **Modeling error:** Asserting fields the API does not expose, or forbidding legal zero-length interventions the product allows. Fix the check, not the product.

## Fault injection (skill self-test)

To confirm the check can fail, temporarily edit `src/agoraiq/dynamics.py` `_clamp_opinion` to `return value` (no clamp), re-run the script, expect FAIL, then restore the file. Never leave the scratch edit committed.

## Coverage record

| Symbol | Role |
|---|---|
| `src/agoraiq/simulator.py:run_social_simulation` | Paired twin-world entry |
| `src/agoraiq/simulator.py:_simulate_world` | Per-world tick loop |
| `src/agoraiq/dynamics.py:step_*` | Opinion updates |
| `src/agoraiq/dynamics.py:_clamp_opinion` | Bound enforcement |
| `src/agoraiq/dynamics.py:get_intervention_handler` | Counterfactual-only shocks |

**Sync commit:** update after each intentional verification change (see WORKLOG / git history for the commit that last proved PASS on clean tree and FAIL under the clamp fault).

## Maintenance

Use `/maintain-formal-verification-skill` when covered code changes without a re-check. Prefer `/statechart` only for TLA+ models — this skill is Hypothesis-on-code, so `/statechart` does not apply.
