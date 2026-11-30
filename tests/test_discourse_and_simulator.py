"""Tests for discourse graph extraction and grounded social simulation."""

from __future__ import annotations

import pytest

from agoraiq.discourse import build_discourse_graph
from agoraiq.models import (
    CodingAnnotation,
    DynamicsModel,
    InterventionSpec,
    NetworkTopology,
)
from agoraiq.simulator import (
    build_network_adjacency,
    compile_grounded_agents,
    compute_polarization_index,
    run_social_simulation,
)


def _sample_annotations() -> list[CodingAnnotation]:
    """Create sample empirically grounded annotations across documents."""
    return [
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


def test_build_discourse_graph_nodes_edges_and_centrality() -> None:
    """build_discourse_graph builds actor-frame and frame-frame edges."""
    empty_graph = build_discourse_graph([])
    assert empty_graph.nodes == []
    assert empty_graph.edges == []

    graph = build_discourse_graph(_sample_annotations())
    node_ids = {n.node_id for n in graph.nodes}
    assert "actor:doc_01" in node_ids
    assert "actor:doc_02" in node_ids
    assert "frame:INST_TRUST" in node_ids
    assert "frame:ECON_PRECARITY" in node_ids

    edge_types = {e.edge_type for e in graph.edges}
    assert "endorsement" in edge_types
    assert "co_occurrence" in edge_types

    for node in graph.nodes:
        assert 0.0 <= node.degree_centrality <= 1.0


def test_compile_grounded_agents_bootstraps_small_corpus() -> None:
    """compile_grounded_agents derives parameters and bootstraps <12 docs."""
    records = [
        {"doc_id": "doc_01", "sanitized_text": "Public oversight..."},
        {"doc_id": "doc_02", "sanitized_text": "Automation layoffs..."},
        {"doc_id": "doc_03", "sanitized_text": "Neutral observation."},
    ]
    agents_1 = compile_grounded_agents(
        records, _sample_annotations(), min_agents=12, seed=42
    )
    agents_2 = compile_grounded_agents(
        records, _sample_annotations(), min_agents=12, seed=42
    )

    assert len(agents_1) == 12
    assert [a.model_dump() for a in agents_1] == [
        a.model_dump() for a in agents_2
    ]

    # Check mathematical bounded-confidence formula on primary empirical agents
    doc1_agent = agents_1[0]
    assert doc1_agent.source_doc_id == "doc_01"
    expected_eps = round(0.65 - 0.35 * abs(doc1_agent.initial_opinion), 4)
    assert doc1_agent.bounded_confidence == pytest.approx(
        expected_eps, abs=0.05
    )
    assert 0.15 <= doc1_agent.conviction <= 0.85
    assert len(doc1_agent.empirical_quotes) >= 1

    # Clones preserve source_doc_id provenance
    for clone in agents_1[3:]:
        assert clone.source_doc_id in {"doc_01", "doc_02", "doc_03"}


def test_build_network_adjacency_all_four_topologies() -> None:
    """All four canonical social network topologies build symmetric graphs."""
    for topo in NetworkTopology:
        adj_a = build_network_adjacency(14, topo, seed=42)
        adj_b = build_network_adjacency(14, topo, seed=42)
        assert adj_a == adj_b
        assert len(adj_a) == 14
        for node, neighbors in adj_a.items():
            assert node not in neighbors
            for nb in neighbors:
                assert node in adj_a[nb]


def test_compute_polarization_index_extremes() -> None:
    """Polarization is 0.0 at consensus and near 1.0 for bimodal split."""
    assert compute_polarization_index([]) == 0.0
    assert compute_polarization_index([0.3, 0.3, 0.3, 0.3]) == 0.0

    bimodal = [-0.95] * 6 + [0.95] * 6
    pol = compute_polarization_index(bimodal)
    assert pol > 0.85


def test_run_social_simulation_reproducibility_and_counterfactual() -> None:
    """Twin-world simulation is bit-for-bit deterministic and measures shift."""
    records = [
        {"doc_id": "doc_01", "sanitized_text": "Public oversight..."},
        {"doc_id": "doc_02", "sanitized_text": "Automation layoffs..."},
    ]
    agents = compile_grounded_agents(
        records, _sample_annotations(), min_agents=12, seed=42
    )
    intervention = InterventionSpec(
        name="Bridging Deliberation",
        target_tick=4,
        opinion_shift=0.1,
        confidence_boost=0.35,
        target_fraction=0.8,
        description="Deliberative norm widening openness at tick 4.",
    )

    sim_1 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=12,
        seed=42,
        intervention=intervention,
    )
    sim_2 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=12,
        seed=42,
        intervention=intervention,
    )

    assert sim_1.model_dump() == sim_2.model_dump()
    assert len(sim_1.baseline_trajectory) == 13  # tick 0..12
    assert len(sim_1.counterfactual_trajectory) == 13
    # Tick 0 is identical before intervention
    assert (
        sim_1.baseline_trajectory[0].polarization_index
        == sim_1.counterfactual_trajectory[0].polarization_index
    )
    # Widening confidence boost reduces polarization relative to echo chamber
    assert sim_1.delta_polarization <= 0.0


def test_simulator_edge_cases_and_default_intervention() -> None:
    """Simulator handles empty inputs, N=1 graphs, and default intervention."""
    with pytest.raises(ValueError, match="empty corpus"):
        compile_grounded_agents([], [])

    assert build_network_adjacency(1, NetworkTopology.ECHO_CHAMBER) == {0: []}

    with pytest.raises(ValueError, match="at least one agent"):
        run_social_simulation([], ticks=4, seed=42)

    records = [
        {"doc_id": "doc_01", "sanitized_text": "Public oversight..."},
        {"doc_id": "doc_02", "sanitized_text": "Automation layoffs..."},
    ]
    agents = compile_grounded_agents(
        records, _sample_annotations(), min_agents=6, seed=42
    )
    res = run_social_simulation(
        agents,
        topology=NetworkTopology.COMPLETE,
        ticks=6,
        seed=42,
        intervention=None,
    )
    assert res.dynamics_model == DynamicsModel.HEGSELMANN_KRAUSE
    assert len(res.baseline_trajectory) == 7
    assert len(res.counterfactual_trajectory) == 7
    assert res.intervention.target_tick == 2

