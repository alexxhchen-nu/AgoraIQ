"""Tests for pluggable opinion dynamics models and intervention strategies."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from agoraiq.dynamics import (
    DYNAMICS_REGISTRY,
    INTERVENTION_REGISTRY,
    SimulationState,
    get_dynamics_step,
    get_intervention_handler,
    step_backfire_polarization,
    step_deffuant_weisbuch,
    step_friedkin_johnsen,
    step_hegselmann_krause,
)
from agoraiq.models import (
    ActionType,
    CodingAnnotation,
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
    NetworkTopology,
    RiskLevel,
    SocialAgentProfile,
    WorkflowStep,
)
from agoraiq.simulator import (
    compile_grounded_agents,
    compute_polarization_index,
    run_social_simulation,
)
from agoraiq.verifier import verify_step_execution


def _make_agent(
    idx: int,
    opinion: float,
    eps: float = 0.5,
    conviction: float = 0.5,
) -> SocialAgentProfile:
    """Create a minimal deterministic SocialAgentProfile for unit tests."""
    return SocialAgentProfile(
        agent_id=f"agent_{idx:02d}",
        source_doc_id=f"doc_{idx:02d}",
        persona_label=f"Actor {idx}",
        initial_opinion=opinion,
        bounded_confidence=eps,
        conviction=conviction,
        primary_frames=["TEST_FRAME"],
        empirical_quotes=["Synthetic test quote."],
    )


def _make_polarized_agents(n: int = 12) -> list[SocialAgentProfile]:
    """Create a balanced polarized population of n deterministic agents."""
    half = n // 2
    agents: list[SocialAgentProfile] = []
    for i in range(n):
        if i < half:
            op = round(-0.85 + 0.04 * i, 4)
        else:
            op = round(0.85 - 0.04 * (i - half), 4)
        agents.append(_make_agent(i, op, eps=0.35, conviction=0.5))
    return agents


def _sample_grounded_agents() -> list[SocialAgentProfile]:
    """Mirror the v0.2.0 golden fixture from test_discourse_and_simulator."""
    annotations = [
        CodingAnnotation(
            doc_id="doc_01",
            coder_id="coder_a",
            code_id="INST_TRUST",
            quote="Public oversight builds trust.",
            start_char=0,
            end_char=30,
            stance=0.75,
            confidence=0.9,
            rationale="Pro-oversight",
        ),
        CodingAnnotation(
            doc_id="doc_01",
            coder_id="coder_a",
            code_id="CIVIC_DELIBERATION",
            quote="Citizen assemblies foster consensus.",
            start_char=31,
            end_char=67,
            stance=0.80,
            confidence=0.85,
            rationale="Pro-deliberation",
        ),
        CodingAnnotation(
            doc_id="doc_02",
            coder_id="coder_a",
            code_id="ECON_PRECARITY",
            quote="Automation causes mass layoffs.",
            start_char=0,
            end_char=31,
            stance=-0.80,
            confidence=0.92,
            rationale="Labor fear",
        ),
        CodingAnnotation(
            doc_id="doc_02",
            coder_id="coder_b",
            code_id="ELITE_SKEPTICISM",
            quote="Corporate monopolies rig the rules.",
            start_char=32,
            end_char=67,
            stance=-0.75,
            confidence=0.88,
            rationale="Anti-elite",
        ),
    ]
    records = [
        {"doc_id": "doc_01", "sanitized_text": "Public oversight..."},
        {"doc_id": "doc_02", "sanitized_text": "Automation layoffs..."},
    ]
    return compile_grounded_agents(records, annotations, min_agents=12, seed=42)


def test_dynamics_registry_lookup_and_invalid_key() -> None:
    """All 4 DynamicsModel entries resolve cleanly; unknown keys fail."""
    assert set(DYNAMICS_REGISTRY.keys()) == set(DynamicsModel)
    for model in DynamicsModel:
        fn_enum = get_dynamics_step(model)
        fn_str = get_dynamics_step(model.value)
        assert fn_enum is fn_str
        assert callable(fn_enum)

    with pytest.raises(ValueError, match="Unknown dynamics model"):
        get_dynamics_step("nonexistent_model")


def test_intervention_registry_lookup_and_invalid_key() -> None:
    """All 4 InterventionStrategy entries resolve cleanly; unknown fail."""
    assert set(INTERVENTION_REGISTRY.keys()) == set(InterventionStrategy)
    for strat in InterventionStrategy:
        h_enum = get_intervention_handler(strat)
        h_str = get_intervention_handler(strat.value)
        assert h_enum is h_str
        assert callable(h_enum.prepare)
        assert callable(h_enum.apply)

    with pytest.raises(ValueError, match="Unknown intervention strategy"):
        get_intervention_handler("nonexistent_strategy")


def test_v020_golden_regression_hk_framing_shock() -> None:
    """Default HK + framing_shock matches v0.2.0 trajectories bit-for-bit."""
    agents = _sample_grounded_agents()
    intervention = InterventionSpec(
        name="Bridging Deliberation",
        target_tick=4,
        opinion_shift=0.1,
        confidence_boost=0.35,
        target_fraction=0.8,
        description="Deliberative norm widening openness at tick 4.",
    )
    res_default = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=12,
        seed=42,
        intervention=intervention,
    )
    res_explicit = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=12,
        seed=42,
        intervention=intervention,
        dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
    )

    assert res_default.model_dump() == res_explicit.model_dump()
    assert res_default.dynamics_model == DynamicsModel.HEGSELMANN_KRAUSE
    assert res_default.delta_polarization == -0.1916
    assert res_default.delta_mean_opinion == 0.1128

    base = res_default.baseline_trajectory
    cf = res_default.counterfactual_trajectory
    assert (base[0].mean_opinion, base[0].opinion_std) == (-0.0021, 0.7653)
    assert (base[0].polarization_index, base[0].active_edges) == (1.0, 25)
    assert (base[4].mean_opinion, base[4].opinion_std) == (-0.0023, 0.7645)
    assert (base[12].mean_opinion, base[12].opinion_std) == (-0.0024, 0.7645)

    assert (cf[0].mean_opinion, cf[0].opinion_std) == (-0.0021, 0.7653)
    assert (cf[3].mean_opinion, cf[3].opinion_std) == (-0.0023, 0.7645)
    assert (cf[4].mean_opinion, cf[4].opinion_std) == (0.1123, 0.5877)
    assert (cf[4].polarization_index, cf[4].active_edges) == (0.8121, 25)
    assert (cf[12].mean_opinion, cf[12].opinion_std) == (0.1104, 0.5856)
    assert (cf[12].polarization_index, cf[12].active_edges) == (0.8084, 25)


def test_hegselmann_krause_bounded_confidence_averaging() -> None:
    """HK averages only bounded neighbors and leaves isolated nodes intact."""
    state = SimulationState(
        opinions=[0.0, 0.4, 0.9],
        initial_opinions=[0.0, 0.4, 0.9],
        epsilons=[0.5, 0.5, 0.2],
        convictions=[0.5, 0.5, 0.5],
        adj={0: [1, 2], 1: [0], 2: [0]},
    )
    updated = step_hegselmann_krause(state, random.Random(7))
    # Agent 0 listens to agent 1 (|0.0 - 0.4| <= 0.5) and ignores agent 2
    assert updated[0] == pytest.approx(0.2)
    # Agent 1 listens to agent 0: 0.5 * 0.4 + 0.5 * 0.0 = 0.2
    assert updated[1] == pytest.approx(0.2)
    # Agent 2 has no neighbors within eps=0.2 -> retains 0.9
    assert updated[2] == pytest.approx(0.9)


def test_deffuant_weisbuch_pairwise_async_and_determinism() -> None:
    """DW performs conviction-modulated pairwise updates and respects seed."""
    state = SimulationState(
        opinions=[-0.2, 0.2],
        initial_opinions=[-0.2, 0.2],
        epsilons=[0.6, 0.6],
        convictions=[0.8, 0.2],
        adj={0: [1], 1: [0]},
    )
    out_a = step_deffuant_weisbuch(state, random.Random(42))
    out_b = step_deffuant_weisbuch(state, random.Random(42))
    assert out_a == out_b
    # Both move toward each other; lower-conviction agent 1 moves more
    assert out_a[0] > -0.2
    assert out_a[1] < 0.2
    assert abs(out_a[1] - 0.2) > abs(out_a[0] - (-0.2))

    # Pair outside bounded confidence does not move
    wide = SimulationState(
        opinions=[-0.8, 0.8],
        initial_opinions=[-0.8, 0.8],
        epsilons=[0.2, 0.2],
        convictions=[0.3, 0.3],
        adj={0: [1], 1: [0]},
    )
    assert step_deffuant_weisbuch(wide, random.Random(42)) == [-0.8, 0.8]

    # Edgeless graph is a safe no-op
    edgeless = SimulationState(
        opinions=[-0.5, 0.5],
        initial_opinions=[-0.5, 0.5],
        epsilons=[0.5, 0.5],
        convictions=[0.5, 0.5],
        adj={0: [], 1: []},
    )
    assert step_deffuant_weisbuch(edgeless, random.Random(42)) == [-0.5, 0.5]

    # Twin-world pre-treatment alignment for stochastic DW
    agents = _make_polarized_agents(8)
    spec = InterventionSpec(
        name="Delayed DW Shock",
        target_tick=5,
        opinion_shift=0.1,
        confidence_boost=0.3,
        target_fraction=0.5,
        description="Tests pre-treatment alignment.",
    )
    sim = run_social_simulation(
        agents,
        topology=NetworkTopology.WATTS_STROGATZ,
        ticks=8,
        seed=42,
        intervention=spec,
        dynamics_model=DynamicsModel.DEFFUANT_WEISBUCH,
    )
    for t in range(5):
        assert sim.baseline_trajectory[t] == sim.counterfactual_trajectory[t]


def test_friedkin_johnsen_stubborn_anchoring_and_fallback() -> None:
    """FJ anchors to immutable x_i(0) and falls back to full neighborhood."""
    # Pinning test: c_0 = 1.0 remains anchored to x_0(0) = -0.7 even if shifted
    pinned = SimulationState(
        opinions=[0.1, 0.7],
        initial_opinions=[-0.7, 0.7],
        epsilons=[1.0, 1.0],
        convictions=[1.0, 0.0],
        adj={0: [1], 1: [0]},
    )
    step1 = step_friedkin_johnsen(pinned, random.Random(1))
    assert step1[0] == pytest.approx(-0.7)
    assert step1[1] == pytest.approx(0.1)

    # Multi-tick partial stubbornness verifies anchoring to x_i(0), not x_i(t)
    partial = SimulationState(
        opinions=[0.0, 0.8],
        initial_opinions=[0.0, 0.8],
        epsilons=[1.0, 1.0],
        convictions=[0.5, 0.5],
        adj={0: [1], 1: [0]},
    )
    t1 = step_friedkin_johnsen(partial, random.Random(1))
    assert t1[0] == pytest.approx(0.4)
    assert t1[1] == pytest.approx(0.4)
    partial.opinions = t1
    t2 = step_friedkin_johnsen(partial, random.Random(1))
    # x_0(2) = 0.5 * 0.0 + 0.5 * 0.4 = 0.2 (anchored to x_0(0)=0.0!)
    assert t2[0] == pytest.approx(0.2)
    # x_1(2) = 0.5 * 0.8 + 0.5 * 0.4 = 0.6 (anchored to x_1(0)=0.8!)
    assert t2[1] == pytest.approx(0.6)

    # Fallback when no bounded neighbors: uses full neighborhood mean
    fallback = SimulationState(
        opinions=[-0.8, 0.8, 0.2],
        initial_opinions=[-0.8, 0.8, 0.2],
        epsilons=[0.1, 0.1, 0.1],
        convictions=[0.5, 0.5, 0.5],
        adj={0: [1], 1: [0], 2: []},
    )
    fb_out = step_friedkin_johnsen(fallback, random.Random(1))
    assert fb_out[0] == pytest.approx(0.0)
    assert fb_out[1] == pytest.approx(0.0)
    # Isolated node retains anchor/current opinion
    assert fb_out[2] == pytest.approx(0.2)


def test_friedkin_johnsen_uses_full_neighborhood_unlike_hk() -> None:
    """FJ averages out-of-epsilon neighbors even when in-epsilon peers exist."""
    state = SimulationState(
        opinions=[0.8, 0.7, -0.8],
        initial_opinions=[0.8, 0.7, -0.8],
        epsilons=[0.2, 0.2, 0.2],
        convictions=[0.5, 0.5, 0.5],
        adj={0: [1, 2], 1: [0, 2], 2: [0, 1]},
    )
    hk_out = step_hegselmann_krause(state, random.Random(1))
    fj_out = step_friedkin_johnsen(state, random.Random(1))

    # HK filters out agent 2 for agent 0 (|0.8 - (-0.8)| > 0.2)
    assert hk_out[0] == pytest.approx(0.75)
    assert hk_out[2] == pytest.approx(-0.8)

    # FJ averages all adjacent neighbors: 0.5 * 0.8 + 0.5 * mean(0.7, -0.8)
    assert fj_out[0] == pytest.approx(0.375)
    # Agent 2 averages neighbors {0, 1}: 0.5 * (-0.8) + 0.5 * mean(0.8, 0.7)
    assert fj_out[2] == pytest.approx(-0.025)
    assert fj_out != hk_out


def test_backfire_polarization_assimilation_repulsion_and_clamping() -> None:
    """Backfire assimilates close peers, repels distant peers, and clamps."""
    # Assimilation regime
    close = SimulationState(
        opinions=[0.1, 0.3],
        initial_opinions=[0.1, 0.3],
        epsilons=[0.5, 0.5],
        convictions=[0.5, 0.5],
        adj={0: [1], 1: [0]},
    )
    close_out = step_backfire_polarization(close, random.Random(1))
    assert close_out[0] > 0.1
    assert close_out[1] < 0.3

    # Repulsion / backfire regime increases polarization
    repel = SimulationState(
        opinions=[-0.6, 0.6],
        initial_opinions=[-0.6, 0.6],
        epsilons=[0.3, 0.3],
        convictions=[0.5, 0.5],
        adj={0: [1], 1: [0]},
    )
    pol_before = compute_polarization_index(repel.opinions)
    repel_out = step_backfire_polarization(repel, random.Random(1))
    assert repel_out[0] < -0.6
    assert repel_out[1] > 0.6
    assert compute_polarization_index(repel_out) > pol_before

    # Extreme pair clamps strictly inside [-1.0, 1.0]
    extreme = SimulationState(
        opinions=[-0.98, 0.98],
        initial_opinions=[-0.98, 0.98],
        epsilons=[0.2, 0.2],
        convictions=[0.1, 0.1],
        adj={0: [1], 1: [0]},
    )
    ext_out = step_backfire_polarization(extreme, random.Random(1))
    assert -1.0 <= ext_out[0] <= 1.0
    assert -1.0 <= ext_out[1] <= 1.0

    # Neutral mid-zone (between eps=0.2 and reject_threshold=0.9) stays steady
    mid = SimulationState(
        opinions=[-0.25, 0.25],
        initial_opinions=[-0.25, 0.25],
        epsilons=[0.2, 0.2],
        convictions=[0.5, 0.5],
        adj={0: [1], 1: [0]},
    )
    assert step_backfire_polarization(mid, random.Random(1)) == [-0.25, 0.25]


def test_framing_shock_single_tick_and_multi_tick() -> None:
    """Framing shock supports single-tick, multi-tick, and zero-fraction."""
    agents = _make_polarized_agents(10)
    spec_1 = InterventionSpec(
        name="Single Tick Shock",
        target_tick=3,
        opinion_shift=0.1,
        confidence_boost=0.15,
        target_fraction=0.7,
        strategy=InterventionStrategy.FRAMING_SHOCK,
        duration_ticks=1,
        description="Applies once at tick 3.",
    )
    spec_3 = spec_1.model_copy(
        update={"name": "Sustained Shock", "duration_ticks": 3}
    )
    res_1 = run_social_simulation(
        agents, ticks=8, seed=42, intervention=spec_1
    )
    res_3 = run_social_simulation(
        agents, ticks=8, seed=42, intervention=spec_3
    )

    assert (
        res_1.counterfactual_trajectory[3] == res_3.counterfactual_trajectory[3]
    )
    assert (
        res_1.counterfactual_trajectory[4] != res_3.counterfactual_trajectory[4]
    )

    # Zero target_fraction is a no-op
    spec_0 = spec_1.model_copy(update={"target_fraction": 0.0})
    res_0 = run_social_simulation(
        agents, ticks=6, seed=42, intervention=spec_0
    )
    assert res_0.baseline_trajectory == res_0.counterfactual_trajectory


def test_bridge_tie_injection_structural_and_edge_cases() -> None:
    """Bridge-tie injection adds symmetric cross-cleavage edges cleanly."""
    # Direct unit test verifying non-mutation and active_edges growth
    orig_adj = {0: [1], 1: [0], 2: [3], 3: [2]}
    state = SimulationState(
        opinions=[-0.4, -0.5, 0.4, 0.5],
        initial_opinions=[-0.4, -0.5, 0.4, 0.5],
        epsilons=[0.4, 0.4, 0.4, 0.4],
        convictions=[0.5, 0.5, 0.5, 0.5],
        adj={k: list(v) for k, v in orig_adj.items()},
    )
    handler = get_intervention_handler(
        InterventionStrategy.BRIDGE_TIE_INJECTION
    )
    spec = InterventionSpec(
        name="Cross-Cleavage Bridges",
        target_tick=2,
        confidence_boost=0.45,
        rewire_bridges=2,
        strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        duration_ticks=3,
        description="Inject 2 cross-cleavage bridges at tick 2.",
    )
    targets = handler.prepare(state, spec, random.Random(42))
    handler.apply(state, spec, targets, tick=1, rng=random.Random(42))
    assert state.adj == orig_adj  # Before target_tick: no edges added

    handler.apply(state, spec, targets, tick=2, rng=random.Random(42))
    total_edges = sum(len(nbs) for nbs in state.adj.values()) // 2
    assert total_edges == 4  # 2 original + 2 injected
    assert orig_adj == {0: [1], 1: [0], 2: [3], 3: [2]}
    for u, nbs in state.adj.items():
        assert nbs == sorted(set(nbs))
        assert u not in nbs
        for v in nbs:
            assert u in state.adj[v]

    # Calling apply again on tick 3 (duration_ticks=3) must NOT duplicate edges
    adj_snapshot = {k: list(v) for k, v in state.adj.items()}
    handler.apply(state, spec, targets, tick=3, rng=random.Random(42))
    assert state.adj == adj_snapshot

    # Full simulation: measurable active_edges increase on ECHO_CHAMBER
    agents = [
        _make_agent(i, -0.35 if i < 6 else 0.35, eps=0.4, conviction=0.5)
        for i in range(12)
    ]
    sim_spec = InterventionSpec(
        name="Echo Chamber Bridge Injection",
        target_tick=3,
        confidence_boost=0.45,
        rewire_bridges=4,
        strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        description="Inject 4 cross-community bridges.",
    )
    sim_a = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=6,
        seed=42,
        intervention=sim_spec,
    )
    sim_b = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=6,
        seed=42,
        intervention=sim_spec,
    )
    assert sim_a.model_dump() == sim_b.model_dump()
    assert (
        sim_a.counterfactual_trajectory[3].active_edges
        > sim_a.baseline_trajectory[3].active_edges
    )

    # rewire_bridges == 0 -> identical trajectories
    zero_spec = sim_spec.model_copy(
        update={"rewire_bridges": 0, "confidence_boost": 0.0}
    )
    sim_zero = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=6,
        seed=42,
        intervention=zero_spec,
    )
    assert sim_zero.baseline_trajectory == sim_zero.counterfactual_trajectory

    # Already-complete graph -> graceful no-op
    sim_complete = run_social_simulation(
        agents[:6],
        topology=NetworkTopology.COMPLETE,
        ticks=5,
        seed=42,
        intervention=sim_spec,
    )
    assert len(sim_complete.counterfactual_trajectory) == 6


def test_hub_inoculation_targets_highest_degree_hubs_and_duration() -> None:
    """Hub inoculation deterministically selects top-degree nodes."""
    # Node 2: degree 5; Node 0: degree 3; Node 1: degree 3; others: degree 1
    adj = {
        0: [2, 3, 4],
        1: [2, 5, 6],
        2: [0, 1, 3, 5, 7],
        3: [0, 2],
        4: [0],
        5: [1, 2],
        6: [1],
        7: [2],
    }
    state = SimulationState(
        opinions=[0.8] * 8,
        initial_opinions=[0.8] * 8,
        epsilons=[0.3] * 8,
        convictions=[0.5] * 8,
        adj=adj,
    )
    handler = get_intervention_handler(InterventionStrategy.HUB_INOCULATION)
    spec = InterventionSpec(
        name="Hub Inoculation",
        target_tick=2,
        opinion_shift=0.0,
        confidence_boost=0.25,
        target_fraction=0.25,  # ceil(0.25 * 8) = 2
        strategy=InterventionStrategy.HUB_INOCULATION,
        duration_ticks=2,
        description="Target top 2 hubs.",
    )
    targets = handler.prepare(state, spec, random.Random(42))
    assert targets == [2, 0]  # Degree desc, index asc tie-break

    handler.apply(state, spec, targets, tick=2, rng=random.Random(42))
    assert state.opinions[2] == pytest.approx(0.6)
    assert state.opinions[0] == pytest.approx(0.6)
    assert state.opinions[1] == pytest.approx(0.8)  # Non-hub untouched
    assert state.epsilons[2] == pytest.approx(0.55)
    assert state.epsilons[1] == pytest.approx(0.3)

    # Tick 3 (second active tick) applies again
    handler.apply(state, spec, targets, tick=3, rng=random.Random(42))
    assert state.opinions[2] == pytest.approx(0.45)
    assert state.epsilons[2] == pytest.approx(0.8)

    # Tick 4 (outside window) does not apply
    handler.apply(state, spec, targets, tick=4, rng=random.Random(42))
    assert state.opinions[2] == pytest.approx(0.45)

    # Zero target_fraction targets 0 nodes
    spec_zero = spec.model_copy(update={"target_fraction": 0.0})
    assert handler.prepare(state, spec_zero, random.Random(42)) == []


def test_norm_broadcast_global_pull_and_openness_boost() -> None:
    """Norm broadcast pulls all agents toward opinion_shift and boosts eps."""
    state = SimulationState(
        opinions=[-0.8, -0.2, 0.4, 0.9],
        initial_opinions=[-0.8, -0.2, 0.4, 0.9],
        epsilons=[0.3, 0.4, 0.5, 0.9],
        convictions=[0.5, 0.5, 0.5, 0.5],
        adj={0: [1], 1: [0, 2], 2: [1, 3], 3: [2]},
    )
    handler = get_intervention_handler(InterventionStrategy.NORM_BROADCAST)
    spec = InterventionSpec(
        name="Global Norm Broadcast",
        target_tick=2,
        opinion_shift=0.0,
        confidence_boost=0.25,
        target_fraction=0.1,  # Ignored by global broadcast
        strategy=InterventionStrategy.NORM_BROADCAST,
        duration_ticks=2,
        description="Global consensus broadcast.",
    )
    targets = handler.prepare(state, spec, random.Random(42))
    assert targets == [0, 1, 2, 3]

    pol_before = compute_polarization_index(state.opinions)
    handler.apply(state, spec, targets, tick=2, rng=random.Random(42))
    assert state.opinions == pytest.approx([-0.64, -0.16, 0.32, 0.72])
    assert state.epsilons == pytest.approx([0.55, 0.65, 0.75, 1.0])
    assert compute_polarization_index(state.opinions) < pol_before

    # Second tick compounds moderation and openness clamping
    handler.apply(state, spec, targets, tick=3, rng=random.Random(42))
    assert state.opinions[0] == pytest.approx(-0.512)
    assert state.epsilons[3] == pytest.approx(1.0)


@pytest.mark.parametrize("dynamics_model", list(DynamicsModel))
@pytest.mark.parametrize("strategy", list(InterventionStrategy))
def test_cross_product_matrix_all_dynamics_and_interventions(
    dynamics_model: DynamicsModel,
    strategy: InterventionStrategy,
) -> None:
    """Every (DynamicsModel, InterventionStrategy) pair satisfies invariants."""
    agents = _make_polarized_agents(10)
    spec = InterventionSpec(
        name=f"Matrix {strategy.value}",
        target_tick=3,
        opinion_shift=0.05,
        confidence_boost=0.25,
        target_fraction=0.5,
        strategy=strategy,
        duration_ticks=2,
        rewire_bridges=3,
        description="Matrix test intervention.",
    )
    res_1 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=spec,
        dynamics_model=dynamics_model,
    )
    res_2 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=spec,
        dynamics_model=dynamics_model,
    )

    assert res_1.model_dump() == res_2.model_dump()
    assert res_1.dynamics_model == dynamics_model
    assert res_1.intervention.strategy == strategy
    assert len(res_1.baseline_trajectory) == 9
    assert len(res_1.counterfactual_trajectory) == 9
    assert res_1.baseline_trajectory[0] == res_1.counterfactual_trajectory[0]

    for traj in (res_1.baseline_trajectory, res_1.counterfactual_trajectory):
        for m in traj:
            assert -1.0 <= m.mean_opinion <= 1.0
            assert 0.0 <= m.polarization_index <= 1.0
            assert m.opinion_std >= 0.0
            assert m.consensus_clusters >= 1
            assert m.active_edges >= 0


@pytest.mark.parametrize("topology", list(NetworkTopology))
def test_all_topologies_with_non_default_dynamics(
    topology: NetworkTopology,
) -> None:
    """All 4 topologies run cleanly with non-default dynamics & strategies."""
    agents = _make_polarized_agents(10)
    spec = InterventionSpec(
        name="Topology Sweep",
        target_tick=2,
        confidence_boost=0.2,
        strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        rewire_bridges=2,
        description="Sweep topology compatibility.",
    )
    res = run_social_simulation(
        agents,
        topology=topology,
        ticks=6,
        seed=42,
        intervention=spec,
        dynamics_model=DynamicsModel.FRIEDKIN_JOHNSEN,
    )
    assert len(res.baseline_trajectory) == 7
    assert len(res.counterfactual_trajectory) == 7


def test_zero_global_rng_mutation() -> None:
    """Running all dynamics models and strategies never mutates global RNG."""
    agents = _make_polarized_agents(8)
    before = random.getstate()
    for dyn, strat in zip(list(DynamicsModel), list(InterventionStrategy)):
        spec = InterventionSpec(
            name=f"RNG Isolation {strat.value}",
            target_tick=2,
            strategy=strat,
            description="Verify local RNG isolation.",
        )
        run_social_simulation(
            agents,
            topology=NetworkTopology.WATTS_STROGATZ,
            ticks=5,
            seed=99,
            intervention=spec,
            dynamics_model=dyn,
        )
    assert random.getstate() == before


def test_verifier_passes_for_all_dynamics_and_interventions(
    tmp_path: Path,
) -> None:
    """Serialized results from all 4 dynamics & 4 strategies pass verifier."""
    agents = _make_polarized_agents(8)
    step = WorkflowStep(
        step_id=4,
        title="Run Social Simulation",
        description="Verify M2 simulation outputs.",
        action_type=ActionType.RUN_SOCIAL_SIMULATION,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    for dyn, strat in zip(list(DynamicsModel), list(InterventionStrategy)):
        spec = InterventionSpec(
            name=f"Verify {dyn.value} + {strat.value}",
            target_tick=2,
            strategy=strat,
            description="Verifier integration test.",
        )
        res = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=6,
            seed=42,
            intervention=spec,
            dynamics_model=dyn,
        )
        out_file = tmp_path / f"sim_{dyn.value}_{strat.value}.json"
        out_file.write_text(res.model_dump_json(indent=2), encoding="utf-8")
        ver = verify_step_execution(
            step, {"simulation_results_path": str(out_file)}
        )
        assert ver.verified is True


def test_edge_cases_single_agent_and_late_target_tick() -> None:
    """Single-agent graphs, late target_tick, and long durations stay safe."""
    single = [_make_agent(0, 0.4, eps=0.5, conviction=0.5)]
    for dyn, strat in zip(list(DynamicsModel), list(InterventionStrategy)):
        spec = InterventionSpec(
            name="Single Agent",
            target_tick=2,
            strategy=strat,
            duration_ticks=5,
            description="Single agent safety test.",
        )
        res = run_social_simulation(
            single,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=4,
            seed=42,
            intervention=spec,
            dynamics_model=dyn,
        )
        assert len(res.baseline_trajectory) == 5
        assert len(res.counterfactual_trajectory) == 5
        assert all(m.active_edges == 0 for m in res.counterfactual_trajectory)

    # target_tick > ticks -> intervention never fires; trajectories match
    agents = _make_polarized_agents(6)
    late_spec = InterventionSpec(
        name="Late Intervention",
        target_tick=10,
        strategy=InterventionStrategy.NORM_BROADCAST,
        description="Fires after simulation ends.",
    )
    late_res = run_social_simulation(
        agents,
        topology=NetworkTopology.BARABASI_ALBERT,
        ticks=5,
        seed=42,
        intervention=late_spec,
        dynamics_model=DynamicsModel.DEFFUANT_WEISBUCH,
    )
    assert late_res.baseline_trajectory == late_res.counterfactual_trajectory
