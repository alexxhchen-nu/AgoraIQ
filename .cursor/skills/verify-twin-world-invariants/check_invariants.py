#!/usr/bin/env python3
"""Property checks for AgoraIQ twin-world causal simulation invariants.

Run from the repository root after installing agoraiq and hypothesis:

  python .cursor/skills/verify-twin-world-invariants/check_invariants.py

Exit code 0 means every property held under the stated bounds. A failure
prints a counterexample in product terms (dynamics, topology, seed, tick).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from hypothesis import HealthCheck, given, settings  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from agoraiq.dynamics import (  # noqa: E402
    SimulationState,
    get_dynamics_step,
)
from agoraiq.models import (  # noqa: E402
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
    NetworkTopology,
    SocialAgentProfile,
)
from agoraiq.simulator import (  # noqa: E402
    build_network_adjacency,
    run_social_simulation,
)

# Coverage record — keep in sync with SKILL.md after intentional changes.
COVERED_MODULES = (
    "src/agoraiq/simulator.py:run_social_simulation",
    "src/agoraiq/simulator.py:_simulate_world",
    "src/agoraiq/dynamics.py:step_*",
    "src/agoraiq/dynamics.py:_clamp_opinion",
    "src/agoraiq/dynamics.py:get_intervention_handler",
)

DYNAMICS = list(DynamicsModel)
TOPOLOGIES = list(NetworkTopology)
STRATEGIES = list(InterventionStrategy)


def _agents_from_opinions(
    opinions: list[float], seed: int
) -> list[SocialAgentProfile]:
    del seed  # seed reserved for callers; opinions already chosen
    agents: list[SocialAgentProfile] = []
    for idx, opinion in enumerate(opinions):
        conviction = 0.2 + (0.05 * (idx % 7))
        epsilon = 0.65 - 0.35 * abs(opinion)
        agents.append(
            SocialAgentProfile(
                agent_id=f"a{idx:02d}",
                source_doc_id=f"doc_{idx:02d}",
                persona_label=f"Agent {idx}",
                initial_opinion=float(opinion),
                conviction=round(min(0.85, max(0.15, conviction)), 4),
                bounded_confidence=round(min(1.0, max(0.1, epsilon)), 4),
                primary_frames=["FRAME_A"],
                empirical_quotes=[f"quote-{idx}"],
            )
        )
    return agents


@settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    dynamics=st.sampled_from(DYNAMICS),
    topology=st.sampled_from(TOPOLOGIES),
    strategy=st.sampled_from(STRATEGIES),
    seed=st.integers(min_value=0, max_value=10_000),
    ticks=st.integers(min_value=1, max_value=12),
    opinions=st.lists(
        st.floats(
            min_value=-1.0,
            max_value=1.0,
            allow_nan=False,
            allow_infinity=False,
        ),
        min_size=4,
        max_size=10,
    ),
)
def test_twin_world_invariants(
    dynamics: DynamicsModel,
    topology: NetworkTopology,
    strategy: InterventionStrategy,
    seed: int,
    ticks: int,
    opinions: list[float],
) -> None:
    """Twin worlds match at t=0; metrics stay in scientific bounds."""
    agents = _agents_from_opinions(opinions, seed)
    intervention = InterventionSpec(
        name="property-check",
        strategy=strategy,
        target_tick=max(1, ticks // 3),
        duration_ticks=1,
        opinion_shift=0.35,
        rewire_bridges=2,
        description="Hypothesis property-check intervention",
    )
    result = run_social_simulation(
        agents=agents,
        topology=topology,
        ticks=ticks,
        seed=seed,
        intervention=intervention,
        force_offline=True,
        dynamics_model=dynamics,
    )

    assert len(result.baseline_trajectory) == ticks + 1
    assert len(result.counterfactual_trajectory) == ticks + 1

    b0 = result.baseline_trajectory[0]
    c0 = result.counterfactual_trajectory[0]
    assert b0.mean_opinion == c0.mean_opinion, (
        "Twin-world t=0 mean_opinion diverged: "
        f"dynamics={dynamics.value} topology={topology.value} seed={seed}"
    )
    assert b0.polarization_index == c0.polarization_index, (
        "Twin-world t=0 polarization diverged: "
        f"dynamics={dynamics.value} topology={topology.value} seed={seed}"
    )

    for world_name, traj in (
        ("baseline", result.baseline_trajectory),
        ("counterfactual", result.counterfactual_trajectory),
    ):
        for metric in traj:
            assert -1.0 <= metric.mean_opinion <= 1.0, (
                f"{world_name} mean_opinion out of bounds at tick "
                f"{metric.tick}: {metric.mean_opinion} "
                f"(dynamics={dynamics.value}, seed={seed})"
            )
            assert 0.0 <= metric.polarization_index <= 1.0, (
                f"{world_name} polarization out of bounds at tick "
                f"{metric.tick}: {metric.polarization_index} "
                f"(dynamics={dynamics.value}, seed={seed})"
            )


@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    dynamics=st.sampled_from(DYNAMICS),
    seed=st.integers(min_value=0, max_value=10_000),
    opinions=st.lists(
        st.floats(
            min_value=-1.0,
            max_value=1.0,
            allow_nan=False,
            allow_infinity=False,
        ),
        min_size=4,
        max_size=8,
    ),
)
def test_dynamics_step_clamps_opinions(
    dynamics: DynamicsModel,
    seed: int,
    opinions: list[float],
) -> None:
    """One dynamics step never emits opinions outside [-1, 1]."""
    import random

    n = len(opinions)
    adj = build_network_adjacency(n, NetworkTopology.COMPLETE, seed=seed)
    state = SimulationState(
        opinions=list(opinions),
        initial_opinions=list(opinions),
        epsilons=[0.4] * n,
        convictions=[0.5] * n,
        adj=adj,
    )
    step = get_dynamics_step(dynamics)
    next_opinions = step(state, random.Random(seed))
    for idx, value in enumerate(next_opinions):
        assert -1.0 <= value <= 1.0, (
            f"dynamics={dynamics.value} seed={seed} agent={idx} "
            f"emitted {value}"
        )


@settings(max_examples=20, deadline=None)
@given(seed=st.integers(min_value=0, max_value=5000))
def test_same_seed_is_deterministic(seed: int) -> None:
    """Identical inputs and seed reproduce identical trajectories."""
    opinions = [-0.8, -0.2, 0.1, 0.7, 0.9, -0.5]
    agents = _agents_from_opinions(opinions, seed)
    kwargs = {
        "agents": agents,
        "topology": NetworkTopology.WATTS_STROGATZ,
        "ticks": 6,
        "seed": seed,
        "intervention": InterventionSpec(
            name="det",
            strategy=InterventionStrategy.FRAMING_SHOCK,
            target_tick=2,
            duration_ticks=1,
            opinion_shift=0.4,
            description="Determinism check intervention",
        ),
        "force_offline": True,
        "dynamics_model": DynamicsModel.BACKFIRE_POLARIZATION,
    }
    a = run_social_simulation(**kwargs)
    b = run_social_simulation(**kwargs)
    assert a.model_dump() == b.model_dump()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--list-coverage",
        action="store_true",
        help="Print covered modules and exit.",
    )
    args = parser.parse_args()
    if args.list_coverage:
        for item in COVERED_MODULES:
            print(item)
        return 0

    print("Checking twin-world causal invariants (Hypothesis)...")
    test_twin_world_invariants()
    test_dynamics_step_clamps_opinions()
    test_same_seed_is_deterministic()
    print("PASS: twin-world invariants held under stated bounds.")
    print("Bounds: ticks<=12, agents 4..10, seeds 0..10000, all dynamics/")
    print("topologies/strategies sampled; opinions in [-1,1].")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — surface property failures as rc=1
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
