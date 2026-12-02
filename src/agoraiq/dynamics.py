"""Pluggable social opinion dynamics models and intervention strategies."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

from agoraiq.models import (
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
)


@dataclass
class SimulationState:
    """Mutable per-world simulation state for dynamics and interventions."""

    opinions: list[float]
    initial_opinions: list[float]
    epsilons: list[float]
    convictions: list[float]
    adj: dict[int, list[int]]


DynamicsStepFn = Callable[[SimulationState, random.Random], list[float]]
InterventionPrepareFn = Callable[
    [SimulationState, InterventionSpec, random.Random], list[int]
]
InterventionApplyFn = Callable[
    [SimulationState, InterventionSpec, list[int], int, random.Random], None
]


@dataclass(frozen=True)
class InterventionHandler:
    """Lifecycle hooks for preparing and applying an intervention strategy."""

    prepare: InterventionPrepareFn
    apply: InterventionApplyFn


def _clamp_opinion(value: float) -> float:
    """Clamp an opinion value to the canonical [-1.0, 1.0] interval."""
    return max(-1.0, min(1.0, value))


def _clamp_epsilon(value: float) -> float:
    """Clamp bounded-confidence openness to [0.1, 1.0]."""
    return max(0.1, min(1.0, value))


def _is_active_tick(tick: int, spec: InterventionSpec) -> bool:
    """Return True if ``tick`` lies within the intervention active window."""
    return spec.target_tick <= tick < spec.target_tick + spec.duration_ticks


def step_hegselmann_krause(
    state: SimulationState,
    rng: random.Random,
) -> list[float]:
    """Run one synchronous conviction-weighted Hegselmann-Krause step.

    Preserves exact v0.2.0 neighbor-only bounded-confidence averaging.
    """
    del rng
    n = len(state.opinions)
    next_opinions: list[float] = []
    for i in range(n):
        influencers = [
            j
            for j in state.adj[i]
            if abs(state.opinions[i] - state.opinions[j]) <= state.epsilons[i]
        ]
        if not influencers:
            next_opinions.append(state.opinions[i])
        else:
            neighbor_mean = sum(state.opinions[j] for j in influencers) / len(
                influencers
            )
            updated = (
                state.convictions[i] * state.opinions[i]
                + (1.0 - state.convictions[i]) * neighbor_mean
            )
            next_opinions.append(_clamp_opinion(updated))
    return next_opinions


def step_deffuant_weisbuch(
    state: SimulationState,
    rng: random.Random,
) -> list[float]:
    """Run one tick of asynchronous pairwise Deffuant-Weisbuch dynamics.

    Performs ``len(opinions)`` pairwise interactions sampled from active
    undirected edges using only the caller-provided local ``rng``.
    """
    edges = [
        (u, v) for u in sorted(state.adj) for v in state.adj[u] if u < v
    ]
    next_opinions = list(state.opinions)
    if not edges:
        return next_opinions

    for _ in range(len(next_opinions)):
        u, v = rng.choice(edges)
        x_u = next_opinions[u]
        x_v = next_opinions[v]
        diff = abs(x_u - x_v)
        if diff <= state.epsilons[u]:
            mu_u = 0.5 * (1.0 - state.convictions[u])
            next_opinions[u] = _clamp_opinion(x_u + mu_u * (x_v - x_u))
        if diff <= state.epsilons[v]:
            mu_v = 0.5 * (1.0 - state.convictions[v])
            next_opinions[v] = _clamp_opinion(x_v + mu_v * (x_u - x_v))
    return next_opinions


def step_friedkin_johnsen(
    state: SimulationState,
    rng: random.Random,
) -> list[float]:
    """Run one synchronous Friedkin-Johnsen stubborn-anchoring step.

    Implements canonical Friedkin-Johnsen (1990) dynamics over the full graph
    neighborhood ``N(i)``: each agent blends its immutable initial opinion
    ``x_i(0)`` weighted by conviction ``c_i`` with the mean opinion of all
    adjacent neighbors (falling back to ``x_i(t)`` only for isolated nodes).
    """
    del rng
    n = len(state.opinions)
    next_opinions: list[float] = []
    for i in range(n):
        neighbors = state.adj[i]
        if neighbors:
            neighbor_mean = sum(state.opinions[j] for j in neighbors) / len(
                neighbors
            )
        else:
            neighbor_mean = state.opinions[i]
        updated = (
            state.convictions[i] * state.initial_opinions[i]
            + (1.0 - state.convictions[i]) * neighbor_mean
        )
        next_opinions.append(_clamp_opinion(updated))
    return next_opinions


def step_backfire_polarization(
    state: SimulationState,
    rng: random.Random,
) -> list[float]:
    """Run one synchronous assimilation-and-backfire polarization step.

    Neighbors within ``eps_i`` trigger bounded-confidence assimilation, while
    neighbors beyond the disjoint latitude-of-rejection threshold push ``x_i``
    away from the opposing cluster mean.
    """
    del rng
    n = len(state.opinions)
    next_opinions: list[float] = []
    backfire_rate = 0.35
    for i in range(n):
        x_i = state.opinions[i]
        eps_i = state.epsilons[i]
        c_i = state.convictions[i]
        reject_threshold = min(1.5, max(eps_i + 0.35, 1.0 - 0.5 * eps_i))

        assimilate: list[float] = []
        repulse: list[float] = []
        for j in state.adj[i]:
            x_j = state.opinions[j]
            diff = abs(x_i - x_j)
            if diff <= eps_i:
                assimilate.append(x_j)
            elif diff > reject_threshold:
                repulse.append(x_j)

        updated = x_i
        if assimilate:
            assim_mean = sum(assimilate) / len(assimilate)
            updated = c_i * x_i + (1.0 - c_i) * assim_mean
        if repulse:
            rep_mean = sum(repulse) / len(repulse)
            delta = x_i - rep_mean
            if delta > 0.0:
                direction = 1.0
            elif delta < 0.0:
                direction = -1.0
            else:
                direction = 0.0
            push = (
                direction
                * backfire_rate
                * (1.0 - c_i)
                * min(1.0, abs(delta) / 2.0)
            )
            updated += push
        next_opinions.append(_clamp_opinion(updated))
    return next_opinions


def _prepare_framing_shock(
    state: SimulationState,
    spec: InterventionSpec,
    rng: random.Random,
) -> list[int]:
    """Sample target agent indices matching v0.2.0 framing-shock RNG draws."""
    n = len(state.opinions)
    if spec.target_fraction <= 0.0 or n == 0:
        return []
    target_count = max(1, round(n * spec.target_fraction))
    return sorted(rng.sample(range(n), k=min(n, target_count)))


def _apply_framing_shock(
    state: SimulationState,
    spec: InterventionSpec,
    targets: list[int],
    tick: int,
    rng: random.Random,
) -> None:
    """Apply framing-shock opinion moderation and openness boost."""
    del rng
    if not _is_active_tick(tick, spec):
        return
    for idx in targets:
        bridged = 0.75 * state.opinions[idx] + spec.opinion_shift
        state.opinions[idx] = _clamp_opinion(bridged)
        state.epsilons[idx] = _clamp_epsilon(
            state.epsilons[idx] + spec.confidence_boost
        )


def _prepare_bridge_tie_injection(
    state: SimulationState,
    spec: InterventionSpec,
    rng: random.Random,
) -> list[int]:
    """Bridge-tie injection selects edges deterministically at target_tick."""
    del state, spec, rng
    return []


def _sustain_bridged_targets(
    state: SimulationState,
    spec: InterventionSpec,
    targets: list[int],
) -> None:
    """Sustain openness and optional opinion shift on already-bridged nodes."""
    for node in targets:
        state.epsilons[node] = _clamp_epsilon(
            state.epsilons[node] + spec.confidence_boost
        )
        if spec.opinion_shift != 0.0:
            state.opinions[node] = _clamp_opinion(
                state.opinions[node] + spec.opinion_shift
            )


def _compute_median_opinion(opinions: list[float]) -> float:
    """Compute the median opinion across agents."""
    sorted_ops = sorted(opinions)
    mid = len(sorted_ops) // 2
    if len(sorted_ops) % 2 == 1:
        return sorted_ops[mid]
    return 0.5 * (sorted_ops[mid - 1] + sorted_ops[mid])


def _is_cross_cleavage(x_u: float, x_v: float, median_op: float) -> bool:
    """Return True if opinions straddle zero or the population median."""
    is_opposite_sign = (x_u < 0.0 <= x_v) or (x_v < 0.0 <= x_u)
    is_across_median = (x_u < median_op <= x_v) or (x_v < median_op <= x_u)
    return is_opposite_sign or is_across_median


def _select_bridge_candidates(
    state: SimulationState,
    max_bridges: int,
) -> list[tuple[float, int, int]]:
    """Select deterministic non-edge pairs, prioritizing cross-cleavage."""
    n = len(state.opinions)
    median_op = _compute_median_opinion(state.opinions)
    cross_cleavage: list[tuple[float, int, int]] = []
    same_side: list[tuple[float, int, int]] = []
    for u in range(n):
        existing = set(state.adj[u])
        for v in range(u + 1, n):
            if v in existing:
                continue
            x_u = state.opinions[u]
            x_v = state.opinions[v]
            candidate = (abs(x_u - x_v), u, v)
            if _is_cross_cleavage(x_u, x_v, median_op):
                cross_cleavage.append(candidate)
            else:
                same_side.append(candidate)

    cross_cleavage.sort(key=lambda item: (item[0], item[1], item[2]))
    same_side.sort(key=lambda item: (item[0], item[1], item[2]))
    return (cross_cleavage + same_side)[:max_bridges]


def _apply_bridge_tie_injection(
    state: SimulationState,
    spec: InterventionSpec,
    targets: list[int],
    tick: int,
    rng: random.Random,
) -> None:
    """Inject cross-cleavage bridges at target_tick and sustain openness."""
    del rng
    n = len(state.opinions)
    if not _is_active_tick(tick, spec) or spec.rewire_bridges <= 0 or n < 2:
        return

    if tick > spec.target_tick:
        _sustain_bridged_targets(state, spec, targets)
        return

    selected = _select_bridge_candidates(state, spec.rewire_bridges)
    bridged_nodes: set[int] = set()
    for _, u, v in selected:
        state.adj[u].append(v)
        state.adj[u].sort()
        state.adj[v].append(u)
        state.adj[v].sort()
        bridged_nodes.add(u)
        bridged_nodes.add(v)

    ordered_bridged = sorted(bridged_nodes)
    targets.clear()
    targets.extend(ordered_bridged)
    for node in ordered_bridged:
        state.epsilons[node] = _clamp_epsilon(
            state.epsilons[node] + spec.confidence_boost
        )


def _prepare_hub_inoculation(
    state: SimulationState,
    spec: InterventionSpec,
    rng: random.Random,
) -> list[int]:
    """Select top-degree hub nodes deterministically (degree desc, idx asc)."""
    del rng
    n = len(state.opinions)
    if spec.target_fraction <= 0.0 or n == 0:
        return []
    k = min(n, math.ceil(spec.target_fraction * n))
    ranked = sorted(range(n), key=lambda i: (-len(state.adj[i]), i))
    return ranked[:k]


def _apply_hub_inoculation(
    state: SimulationState,
    spec: InterventionSpec,
    targets: list[int],
    tick: int,
    rng: random.Random,
) -> None:
    """Moderate hub opinions and boost their openness across duration_ticks."""
    del rng
    if not _is_active_tick(tick, spec):
        return
    for idx in targets:
        moderated = 0.75 * state.opinions[idx] + spec.opinion_shift
        state.opinions[idx] = _clamp_opinion(moderated)
        state.epsilons[idx] = _clamp_epsilon(
            state.epsilons[idx] + spec.confidence_boost
        )


def _prepare_norm_broadcast(
    state: SimulationState,
    spec: InterventionSpec,
    rng: random.Random,
) -> list[int]:
    """Select all agents globally for institutional norm broadcast."""
    del spec, rng
    return list(range(len(state.opinions)))


def _apply_norm_broadcast(
    state: SimulationState,
    spec: InterventionSpec,
    targets: list[int],
    tick: int,
    rng: random.Random,
) -> None:
    """Pull all agents toward opinion_shift and boost openness globally."""
    del rng
    if not _is_active_tick(tick, spec):
        return
    alpha = 0.2
    for idx in targets:
        pulled = (1.0 - alpha) * state.opinions[idx] + (
            alpha * spec.opinion_shift
        )
        state.opinions[idx] = _clamp_opinion(pulled)
        state.epsilons[idx] = _clamp_epsilon(
            state.epsilons[idx] + spec.confidence_boost
        )


DYNAMICS_REGISTRY: dict[DynamicsModel, DynamicsStepFn] = {
    DynamicsModel.HEGSELMANN_KRAUSE: step_hegselmann_krause,
    DynamicsModel.DEFFUANT_WEISBUCH: step_deffuant_weisbuch,
    DynamicsModel.FRIEDKIN_JOHNSEN: step_friedkin_johnsen,
    DynamicsModel.BACKFIRE_POLARIZATION: step_backfire_polarization,
}

INTERVENTION_REGISTRY: dict[InterventionStrategy, InterventionHandler] = {
    InterventionStrategy.FRAMING_SHOCK: InterventionHandler(
        prepare=_prepare_framing_shock,
        apply=_apply_framing_shock,
    ),
    InterventionStrategy.BRIDGE_TIE_INJECTION: InterventionHandler(
        prepare=_prepare_bridge_tie_injection,
        apply=_apply_bridge_tie_injection,
    ),
    InterventionStrategy.HUB_INOCULATION: InterventionHandler(
        prepare=_prepare_hub_inoculation,
        apply=_apply_hub_inoculation,
    ),
    InterventionStrategy.NORM_BROADCAST: InterventionHandler(
        prepare=_prepare_norm_broadcast,
        apply=_apply_norm_broadcast,
    ),
}


def get_dynamics_step(model: DynamicsModel | str) -> DynamicsStepFn:
    """Resolve a registered opinion dynamics step function by enum or name."""
    try:
        key = DynamicsModel(model)
    except ValueError as exc:
        msg = f"Unknown dynamics model: {model!r}"
        raise ValueError(msg) from exc
    return DYNAMICS_REGISTRY[key]


def get_intervention_handler(
    strategy: InterventionStrategy | str,
) -> InterventionHandler:
    """Resolve a registered intervention handler by enum or name."""
    try:
        key = InterventionStrategy(strategy)
    except ValueError as exc:
        msg = f"Unknown intervention strategy: {strategy!r}"
        raise ValueError(msg) from exc
    return INTERVENTION_REGISTRY[key]
