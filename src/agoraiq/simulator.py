"""Empirically grounded agent compiler and twin-world social simulator."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any

from agoraiq.deliberation import generate_milestone_deliberation
from agoraiq.models import (
    CodingAnnotation,
    InterventionSpec,
    NetworkTopology,
    SimulationComparisonResult,
    SimulationTickMetrics,
    SocialAgentProfile,
)


def compile_grounded_agents(
    corpus_records: list[dict[str, Any]],
    annotations: list[CodingAnnotation],
    min_agents: int = 12,
    seed: int = 42,
) -> list[SocialAgentProfile]:
    """Compile fieldwork documents and annotations into grounded social agents.

    If fewer than ``min_agents`` documents exist, deterministically bootstrap
    stratified clones with small micro-perturbations while preserving
    ``source_doc_id`` provenance.
    """
    anns_by_doc: dict[str, list[CodingAnnotation]] = defaultdict(list)
    for ann in annotations:
        anns_by_doc[ann.doc_id].append(ann)

    base_agents: list[SocialAgentProfile] = []
    for idx, record in enumerate(corpus_records, start=1):
        doc_id = str(record["doc_id"])
        doc_anns = anns_by_doc.get(doc_id, [])

        if doc_anns:
            total_conf = sum(max(0.05, a.confidence) for a in doc_anns)
            weighted_stance = (
                sum(a.stance * max(0.05, a.confidence) for a in doc_anns)
                / total_conf
            )
            initial_opinion = round(max(-1.0, min(1.0, weighted_stance)), 4)
            mean_conf = sum(a.confidence for a in doc_anns) / len(doc_anns)
            density_boost = min(0.25, 0.05 * len(doc_anns))
            conviction = round(
                max(0.15, min(0.85, 0.25 + 0.45 * mean_conf + density_boost)),
                4,
            )

            frame_weights: dict[str, float] = defaultdict(float)
            quotes: list[str] = []
            for a in doc_anns:
                frame_weights[a.code_id] += a.confidence
                if a.quote not in quotes:
                    quotes.append(a.quote)
            primary_frames = [
                cid
                for cid, _ in sorted(
                    frame_weights.items(),
                    key=lambda kv: (-kv[1], kv[0]),
                )[:3]
            ]
        else:
            initial_opinion = 0.0
            conviction = 0.30
            primary_frames = ["UNANCHORED"]
            snippet = str(record.get("sanitized_text", "")).strip()[:120]
            quotes = [snippet] if snippet else []

        bounded_confidence = round(
            max(0.10, min(1.0, 0.65 - 0.35 * abs(initial_opinion))), 4
        )
        stance_tag = (
            "Reformist"
            if initial_opinion > 0.2
            else ("Skeptic" if initial_opinion < -0.2 else "Ambivalent")
        )
        base_agents.append(
            SocialAgentProfile(
                agent_id=f"agent_{idx:02d}",
                source_doc_id=doc_id,
                persona_label=f"{stance_tag} Actor ({doc_id})",
                initial_opinion=initial_opinion,
                bounded_confidence=bounded_confidence,
                conviction=conviction,
                primary_frames=primary_frames,
                empirical_quotes=quotes[:3],
            )
        )

    if not base_agents:
        raise ValueError("Cannot compile agents from an empty corpus.")

    rng = random.Random(seed)
    agents = list(base_agents)
    clone_counter = 1
    while len(agents) < min_agents:
        template = base_agents[(clone_counter - 1) % len(base_agents)]
        jitter = rng.uniform(-0.08, 0.08)
        op = round(max(-1.0, min(1.0, template.initial_opinion + jitter)), 4)
        eps = round(max(0.10, min(1.0, 0.65 - 0.35 * abs(op))), 4)
        conv_jitter = rng.uniform(-0.04, 0.04)
        conv = round(
            max(0.15, min(0.85, template.conviction + conv_jitter)), 4
        )
        agent_idx = len(agents) + 1
        agents.append(
            SocialAgentProfile(
                agent_id=f"agent_{agent_idx:02d}",
                source_doc_id=template.source_doc_id,
                persona_label=(
                    f"{template.persona_label} [Bootstrap #{clone_counter}]"
                ),
                initial_opinion=op,
                bounded_confidence=eps,
                conviction=conv,
                primary_frames=list(template.primary_frames),
                empirical_quotes=list(template.empirical_quotes),
            )
        )
        clone_counter += 1

    return agents


def _add_undirected_edge(
    adj: dict[int, set[int]], u: int, v: int
) -> None:
    """Add symmetric edge (u, v) ignoring self-loops."""
    if u != v:
        adj[u].add(v)
        adj[v].add(u)


def build_network_adjacency(
    n: int,
    topology: NetworkTopology,
    seed: int = 42,
) -> dict[int, list[int]]:
    """Generate deterministic undirected adjacency lists for N agents."""
    rng = random.Random(seed)
    adj: dict[int, set[int]] = {i: set() for i in range(n)}
    if n <= 1:
        return {i: [] for i in range(n)}

    if topology == NetworkTopology.COMPLETE:
        for i in range(n):
            for j in range(i + 1, n):
                _add_undirected_edge(adj, i, j)

    elif topology == NetworkTopology.WATTS_STROGATZ:
        k_half = max(1, min(2, (n - 1) // 2))
        for i in range(n):
            for offset in range(1, k_half + 1):
                _add_undirected_edge(adj, i, (i + offset) % n)
        # Rewire with p = 0.25
        for i in range(n):
            for offset in range(1, k_half + 1):
                target = (i + offset) % n
                if rng.random() < 0.25:
                    candidates = [
                        c for c in range(n) if c != i and c not in adj[i]
                    ]
                    if candidates:
                        new_target = rng.choice(candidates)
                        adj[i].discard(target)
                        adj[target].discard(i)
                        _add_undirected_edge(adj, i, new_target)

    elif topology == NetworkTopology.BARABASI_ALBERT:
        m = min(2, n - 1)
        initial = max(m + 1, min(3, n))
        for i in range(initial):
            for j in range(i + 1, initial):
                _add_undirected_edge(adj, i, j)
        for new_node in range(initial, n):
            degrees = [max(1, len(adj[u])) for u in range(new_node)]
            chosen: set[int] = set()
            while len(chosen) < m:
                pick = rng.choices(range(new_node), weights=degrees, k=1)[0]
                chosen.add(pick)
            for target in chosen:
                _add_undirected_edge(adj, new_node, target)

    elif topology == NetworkTopology.ECHO_CHAMBER:
        # Two modular homophilous communities (even vs odd indices) + 1 bridge
        group_a = [i for i in range(n) if i % 2 == 0]
        group_b = [i for i in range(n) if i % 2 == 1]
        for group in (group_a, group_b):
            for idx_u, u in enumerate(group):
                for v in group[idx_u + 1 :]:
                    if rng.random() < 0.75 or len(adj[u]) == 0:
                        _add_undirected_edge(adj, u, v)
        if group_a and group_b:
            _add_undirected_edge(adj, group_a[0], group_b[0])

    return {node: sorted(neighbors) for node, neighbors in adj.items()}


def compute_polarization_index(opinions: list[float]) -> float:
    """Compute bimodal dispersion polarization index in [0.0, 1.0]."""
    if len(opinions) <= 1:
        return 0.0
    mean_val = sum(opinions) / len(opinions)
    variance = sum((x - mean_val) ** 2 for x in opinions) / len(opinions)
    std_val = math.sqrt(variance)
    if std_val < 1e-9:
        return 0.0

    neg = [x for x in opinions if x < 0.0]
    pos = [x for x in opinions if x >= 0.0]
    if neg and pos:
        bimodality_gap = abs((sum(pos) / len(pos)) - (sum(neg) / len(neg))) / 2
    else:
        bimodality_gap = 0.0

    pol = min(1.0, std_val * (1.0 + 0.65 * bimodality_gap))
    return round(max(0.0, pol), 4)


def _count_consensus_clusters(
    opinions: list[float], threshold: float = 0.25
) -> int:
    """Count distinct 1D opinion clusters separated by > threshold."""
    if not opinions:
        return 1
    sorted_ops = sorted(opinions)
    clusters = 1
    for prev, curr in zip(sorted_ops, sorted_ops[1:]):
        if curr - prev > threshold:
            clusters += 1
    return clusters


def _record_tick_metrics(
    tick: int,
    opinions: list[float],
    epsilons: list[float],
    adj: dict[int, list[int]],
) -> SimulationTickMetrics:
    """Summarize macro opinion statistics and active bounded-confidence ties."""
    n = len(opinions)
    mean_op = sum(opinions) / n
    std_op = math.sqrt(sum((x - mean_op) ** 2 for x in opinions) / n)
    active_edges = 0
    for i, neighbors in adj.items():
        for j in neighbors:
            if i < j and abs(opinions[i] - opinions[j]) <= max(
                epsilons[i], epsilons[j]
            ):
                active_edges += 1

    return SimulationTickMetrics(
        tick=tick,
        mean_opinion=round(max(-1.0, min(1.0, mean_op)), 4),
        opinion_std=round(std_op, 4),
        polarization_index=compute_polarization_index(opinions),
        consensus_clusters=_count_consensus_clusters(opinions),
        active_edges=active_edges,
    )


def _simulate_world(
    agents: list[SocialAgentProfile],
    adj: dict[int, list[int]],
    ticks: int,
    seed: int,
    intervention: InterventionSpec | None,
) -> tuple[
    list[SimulationTickMetrics], dict[int, tuple[list[float], list[float]]]
]:
    """Run conviction-weighted Hegselmann-Krause dynamics for one world."""
    rng = random.Random(seed)
    n = len(agents)
    opinions = [a.initial_opinion for a in agents]
    epsilons = [a.bounded_confidence for a in agents]
    convictions = [a.conviction for a in agents]

    target_count = (
        max(1, round(n * intervention.target_fraction))
        if intervention is not None and intervention.target_fraction > 0
        else 0
    )
    treated_indices = (
        set(rng.sample(range(n), k=min(n, target_count)))
        if target_count > 0
        else set()
    )

    trajectory = [_record_tick_metrics(0, opinions, epsilons, adj)]
    states: dict[int, tuple[list[float], list[float]]] = {
        0: (list(opinions), list(epsilons))
    }

    for t in range(1, ticks + 1):
        if intervention is not None and t == intervention.target_tick:
            for idx in treated_indices:
                bridged = 0.75 * opinions[idx] + intervention.opinion_shift
                opinions[idx] = max(-1.0, min(1.0, bridged))
                epsilons[idx] = min(
                    1.0, epsilons[idx] + intervention.confidence_boost
                )

        next_opinions: list[float] = []
        for i in range(n):
            influencers = [
                j
                for j in adj[i]
                if abs(opinions[i] - opinions[j]) <= epsilons[i]
            ]
            if not influencers:
                next_opinions.append(opinions[i])
            else:
                neighbor_mean = sum(opinions[j] for j in influencers) / len(
                    influencers
                )
                updated = (
                    convictions[i] * opinions[i]
                    + (1.0 - convictions[i]) * neighbor_mean
                )
                next_opinions.append(max(-1.0, min(1.0, updated)))

        opinions = next_opinions
        trajectory.append(_record_tick_metrics(t, opinions, epsilons, adj))
        states[t] = (list(opinions), list(epsilons))

    return trajectory, states


def default_intervention(ticks: int = 15) -> InterventionSpec:
    """Return the default deliberative bridging counterfactual intervention."""
    target_tick = max(1, min(ticks, max(2, ticks // 3)))
    return InterventionSpec(
        name="Participatory Deliberation & Transparency Broadcast",
        target_tick=target_tick,
        opinion_shift=0.08,
        confidence_boost=0.30,
        target_fraction=0.65,
        description=(
            f"Injects cross-cutting deliberative framing at tick {target_tick},"
            " widening bounded-confidence openness (+0.30) for 65% of actors."
        ),
    )


def run_social_simulation(
    agents: list[SocialAgentProfile],
    topology: NetworkTopology = NetworkTopology.ECHO_CHAMBER,
    ticks: int = 15,
    seed: int = 42,
    intervention: InterventionSpec | None = None,
    force_offline: bool = True,
) -> SimulationComparisonResult:
    """Run paired Baseline and Counterfactual simulations under fixed seed."""
    if not agents:
        raise ValueError("Simulation requires at least one agent.")

    if topology == NetworkTopology.ECHO_CHAMBER and len(agents) >= 4:
        pos_sorted = sorted(agents, key=lambda a: a.initial_opinion)
        half = len(pos_sorted) // 2
        low_group = pos_sorted[:half]
        high_group = pos_sorted[half:]
        interleaved: list[SocialAgentProfile] = []
        for idx in range(max(len(low_group), len(high_group))):
            if idx < len(low_group):
                interleaved.append(low_group[idx])
            if idx < len(high_group):
                interleaved.append(high_group[idx])
        ordered_agents = interleaved
    else:
        ordered_agents = list(agents)

    active_intervention = intervention or default_intervention(ticks=ticks)
    adj = build_network_adjacency(len(ordered_agents), topology, seed=seed)

    baseline_traj, base_states = _simulate_world(
        ordered_agents, adj, ticks=ticks, seed=seed, intervention=None
    )
    counterfactual_traj, cf_states = _simulate_world(
        ordered_agents,
        adj,
        ticks=ticks,
        seed=seed,
        intervention=active_intervention,
    )

    delib_summary = generate_milestone_deliberation(
        agents=ordered_agents,
        baseline_states=base_states,
        counterfactual_states=cf_states,
        intervention=active_intervention,
        ticks=ticks,
        seed=seed,
        force_offline=force_offline,
    )

    base_final = baseline_traj[-1]
    cf_final = counterfactual_traj[-1]
    delta_pol = round(
        cf_final.polarization_index - base_final.polarization_index, 4
    )
    delta_mean = round(cf_final.mean_opinion - base_final.mean_opinion, 4)

    direction = "reduced" if delta_pol <= 0 else "increased"
    summary = (
        f"Across {ticks} ticks on '{topology.value}' (N={len(ordered_agents)}, "
        f"seed={seed}), counterfactual '{active_intervention.name}' "
        f"{direction} polarization by {abs(delta_pol):.4f} "
        f"(baseline={base_final.polarization_index:.4f} vs "
        f"counterfactual={cf_final.polarization_index:.4f}, "
        f"Δmean={delta_mean:+.4f})."
    )

    return SimulationComparisonResult(
        seed=seed,
        topology=topology,
        agent_count=len(ordered_agents),
        ticks=ticks,
        intervention=active_intervention,
        baseline_trajectory=baseline_traj,
        counterfactual_trajectory=counterfactual_traj,
        delta_polarization=delta_pol,
        delta_mean_opinion=delta_mean,
        summary=summary,
        deliberation=delib_summary,
    )
