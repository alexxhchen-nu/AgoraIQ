"""Tests for AgoraIQ core domain schemas and SQLite provenance storage."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from agoraiq.models import (
    ActionType,
    Codebook,
    CodeDefinition,
    CodingAnnotation,
    DiscourseEdge,
    DiscourseGraph,
    DiscourseNode,
    InterventionSpec,
    IRRReport,
    NetworkTopology,
    RiskLevel,
    SimulationComparisonResult,
    SimulationTickMetrics,
    SocialAgentProfile,
    StepExecutionRecord,
    StepStatus,
    VerificationResult,
    WorkflowPlan,
    WorkflowRunRecord,
    WorkflowStep,
)
from agoraiq.storage import ProvenanceStorage


def test_workflow_plan_validates_sequential_step_ids() -> None:
    """WorkflowPlan requires non-empty sequential 1-indexed step IDs."""
    step1 = WorkflowStep(
        step_id=1,
        title="Ingest corpus",
        description="Scan and redact PII",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": "/tmp/corpus"},
    )
    step2 = WorkflowStep(
        step_id=2,
        title="Qualitative coding",
        description="Run dual-pass coding",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": "/tmp/corpus"},
    )
    plan = WorkflowPlan(
        goal="Analyze AI governance transcripts",
        target_directory="/tmp/corpus",
        steps=[step1, step2],
    )
    assert len(plan.steps) == 2
    assert plan.steps[0].action_type == ActionType.INGEST_AND_REDACT

    bad_step = WorkflowStep(
        step_id=3,
        title="Out of order",
        description="Skips step 2",
        action_type=ActionType.BUILD_DISCOURSE_GRAPH,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    with pytest.raises(ValidationError, match="sequential"):
        WorkflowPlan(
            goal="Broken plan",
            target_directory="/tmp/corpus",
            steps=[step1, bad_step],
        )

    with pytest.raises(ValidationError):
        WorkflowPlan(
            goal="Empty plan",
            target_directory="/tmp/corpus",
            steps=[],
        )


def test_codebook_validates_unique_code_ids() -> None:
    """Codebook rejects duplicate code_id definitions."""
    c1 = CodeDefinition(
        code_id="INST_TRUST",
        label="Institutional Trust",
        description="Trust in public institutions",
        keywords=["trust", "transparent"],
        polarity_weight=0.7,
    )
    c2 = CodeDefinition(
        code_id="ECON_ANX",
        label="Economic Anxiety",
        description="Fear of displacement",
        keywords=["layoff", "replace"],
        polarity_weight=-0.6,
    )
    cb = Codebook(name="CSS Core", domain="AI Governance", codes=[c1, c2])
    assert len(cb.codes) == 2

    dup = CodeDefinition(
        code_id="INST_TRUST",
        label="Duplicate",
        description="Duplicate ID",
        keywords=["dup"],
        polarity_weight=0.1,
    )
    with pytest.raises(ValidationError, match="Duplicate code_id"):
        Codebook(name="Bad Codebook", domain="Test", codes=[c1, dup])


def test_coding_annotation_validates_offsets_and_quote() -> None:
    """CodingAnnotation enforces 0 <= start_char < end_char and quote."""
    valid = CodingAnnotation(
        doc_id="doc_01",
        coder_id="coder_a",
        code_id="INST_TRUST",
        quote="public oversight is essential",
        start_char=10,
        end_char=39,
        stance=0.65,
        confidence=0.9,
        rationale="Direct endorsement of oversight.",
    )
    assert valid.end_char > valid.start_char

    with pytest.raises(ValidationError):
        CodingAnnotation(
            doc_id="doc_01",
            coder_id="coder_a",
            code_id="INST_TRUST",
            quote="bad span",
            start_char=-1,
            end_char=10,
            stance=0.0,
            confidence=0.5,
            rationale="Negative start",
        )

    with pytest.raises(ValidationError, match="end_char"):
        CodingAnnotation(
            doc_id="doc_01",
            coder_id="coder_a",
            code_id="INST_TRUST",
            quote="bad span",
            start_char=20,
            end_char=20,
            stance=0.0,
            confidence=0.5,
            rationale="Zero-length span",
        )

    with pytest.raises(ValidationError):
        CodingAnnotation(
            doc_id="doc_01",
            coder_id="coder_a",
            code_id="INST_TRUST",
            quote="   ",
            start_char=0,
            end_char=3,
            stance=0.0,
            confidence=0.5,
            rationale="Whitespace-only quote",
        )


def test_discourse_agent_and_simulation_schemas() -> None:
    """Discourse, agent, and simulation schemas validate cleanly."""
    node_actor = DiscourseNode(
        node_id="actor:doc_01",
        node_type="actor",
        label="doc_01",
        weight=2.0,
        mean_stance=0.4,
        degree_centrality=0.5,
    )
    node_frame = DiscourseNode(
        node_id="frame:INST_TRUST",
        node_type="frame",
        label="INST_TRUST",
        weight=2.0,
        mean_stance=0.4,
        degree_centrality=0.5,
    )
    edge = DiscourseEdge(
        source="actor:doc_01",
        target="frame:INST_TRUST",
        edge_type="endorsement",
        weight=1.0,
        stance=0.4,
    )
    graph = DiscourseGraph(nodes=[node_actor, node_frame], edges=[edge])
    assert len(graph.nodes) == 2
    assert len(graph.edges) == 1

    agent = SocialAgentProfile(
        agent_id="agent_01",
        source_doc_id="doc_01",
        persona_label="Civic Participant 1",
        initial_opinion=0.4,
        bounded_confidence=0.51,
        conviction=0.5,
        primary_frames=["INST_TRUST"],
        empirical_quotes=["public oversight is essential"],
    )
    assert agent.initial_opinion == 0.4

    intervention = InterventionSpec(
        name="Deliberative Forum",
        target_tick=5,
        opinion_shift=0.15,
        confidence_boost=0.2,
        target_fraction=0.5,
        description="Bridging norm broadcast at tick 5.",
    )
    tick0 = SimulationTickMetrics(
        tick=0,
        mean_opinion=0.1,
        opinion_std=0.6,
        polarization_index=0.75,
        consensus_clusters=2,
        active_edges=14,
    )
    sim_res = SimulationComparisonResult(
        seed=42,
        topology=NetworkTopology.ECHO_CHAMBER,
        agent_count=12,
        ticks=10,
        intervention=intervention,
        baseline_trajectory=[tick0],
        counterfactual_trajectory=[tick0],
        delta_polarization=-0.22,
        delta_mean_opinion=0.08,
        summary="Counterfactual reduced polarization by 0.22.",
    )
    assert sim_res.topology == NetworkTopology.ECHO_CHAMBER
    assert sim_res.delta_polarization == -0.22


def test_provenance_storage_crud_roundtrip(tmp_path: Path) -> None:
    """ProvenanceStorage persists runs, steps, IRR, and simulations."""
    db_file = tmp_path / "provenance.db"
    storage = ProvenanceStorage(db_path=db_file)

    run_record = storage.create_run(
        goal="Test empirical pipeline",
        target_directory=str(tmp_path / "corpus"),
        topology="echo_chamber",
        seed=42,
    )
    assert isinstance(run_record, WorkflowRunRecord)
    assert run_record.status == StepStatus.RUNNING

    step_rec = StepExecutionRecord(
        run_id=run_record.run_id,
        step_id=1,
        title="Ingest and Redact",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
        status=StepStatus.COMPLETED,
        verified=True,
        verification_message="[✓] Verified sanitized_corpus.jsonl",
        output_summary="Redacted 3 documents",
    )
    storage.record_step(step_rec)

    irr = IRRReport(
        total_documents=5,
        total_codes=6,
        percent_agreement=0.9,
        cohens_kappa=0.78,
        per_code_kappa={"INST_TRUST": 0.8},
        adjudication_needed=["doc_03:ECON_ANX"],
    )
    storage.save_irr_report(run_record.run_id, irr)

    intervention = InterventionSpec(
        name="Bridge Norm",
        target_tick=4,
        opinion_shift=0.1,
        confidence_boost=0.2,
        target_fraction=0.5,
        description="Norm shock",
    )
    tick_metric = SimulationTickMetrics(
        tick=0,
        mean_opinion=0.0,
        opinion_std=0.5,
        polarization_index=0.6,
        consensus_clusters=2,
        active_edges=10,
    )
    sim_res = SimulationComparisonResult(
        seed=42,
        topology=NetworkTopology.WATTS_STROGATZ,
        agent_count=12,
        ticks=10,
        intervention=intervention,
        baseline_trajectory=[tick_metric],
        counterfactual_trajectory=[tick_metric],
        delta_polarization=-0.15,
        delta_mean_opinion=0.05,
        summary="Reduced polarization.",
    )
    storage.save_simulation_result(run_record.run_id, sim_res)

    storage.update_run_status(run_record.run_id, StepStatus.COMPLETED)

    fetched = storage.get_run(run_record.run_id)
    assert fetched is not None
    assert fetched.status == StepStatus.COMPLETED
    assert fetched.cohens_kappa == pytest.approx(0.78)
    assert fetched.delta_polarization == pytest.approx(-0.15)

    steps = storage.get_steps_for_run(run_record.run_id)
    assert len(steps) == 1
    assert steps[0].verified is True
    assert steps[0].action_type == ActionType.INGEST_AND_REDACT

    runs = storage.list_runs(limit=10)
    assert len(runs) == 1
    assert runs[0].run_id == run_record.run_id

    assert storage.get_run("nonexistent-run-id") is None

    ver = VerificationResult(
        verified=True,
        message="[✓] Verified",
        checked_paths=[str(db_file)],
    )
    assert ver.verified is True
