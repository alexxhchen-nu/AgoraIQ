"""Tests for AgoraIQ core domain schemas and SQLite provenance storage."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from agoraiq import __version__
from agoraiq.models import (
    AblationCellSummary,
    AblationExperimentSpec,
    AblationResult,
    ActionType,
    Codebook,
    CodeDefinition,
    CodingAnnotation,
    DatasetSummary,
    DiscourseEdge,
    DiscourseGraph,
    DiscourseNode,
    DynamicsModel,
    EvaluationReport,
    InterventionSpec,
    InterventionStrategy,
    IRRReport,
    LLMCallTelemetry,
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


def test_version_and_v030_enums_and_backward_compat_models() -> None:
    """v0.3.0 enums, additive defaults, and v0.2.0 JSON payloads validate."""
    assert __version__ == "0.6.1"
    assert DynamicsModel.HEGSELMANN_KRAUSE == "hegselmann_krause"
    assert DynamicsModel.DEFFUANT_WEISBUCH == "deffuant_weisbuch"
    assert DynamicsModel.FRIEDKIN_JOHNSEN == "friedkin_johnsen"
    assert DynamicsModel.BACKFIRE_POLARIZATION == "backfire_polarization"

    assert InterventionStrategy.FRAMING_SHOCK == "framing_shock"
    assert InterventionStrategy.BRIDGE_TIE_INJECTION == "bridge_tie_injection"
    assert InterventionStrategy.HUB_INOCULATION == "hub_inoculation"
    assert InterventionStrategy.NORM_BROADCAST == "norm_broadcast"

    # Backward-compatible v0.2.0 payload without new v0.3.0 fields
    v020_intervention = InterventionSpec.model_validate(
        {
            "name": "Legacy Norm",
            "target_tick": 4,
            "opinion_shift": 0.1,
            "confidence_boost": 0.2,
            "target_fraction": 0.5,
            "description": "Legacy v0.2.0 spec.",
        }
    )
    assert v020_intervention.strategy == InterventionStrategy.FRAMING_SHOCK
    assert v020_intervention.duration_ticks == 1
    assert v020_intervention.rewire_bridges == 3

    with pytest.raises(ValidationError):
        InterventionSpec(
            name="Bad Duration",
            target_tick=2,
            description="Invalid duration",
            duration_ticks=0,
        )
    with pytest.raises(ValidationError):
        InterventionSpec(
            name="Bad Bridges",
            target_tick=2,
            description="Invalid bridges",
            rewire_bridges=-1,
        )

    v020_sim = SimulationComparisonResult.model_validate(
        {
            "seed": 7,
            "topology": "echo_chamber",
            "agent_count": 10,
            "ticks": 5,
            "intervention": v020_intervention.model_dump(),
            "baseline_trajectory": [
                {
                    "tick": 0,
                    "mean_opinion": 0.0,
                    "opinion_std": 0.4,
                    "polarization_index": 0.5,
                    "consensus_clusters": 2,
                    "active_edges": 8,
                }
            ],
            "counterfactual_trajectory": [
                {
                    "tick": 0,
                    "mean_opinion": 0.0,
                    "opinion_std": 0.4,
                    "polarization_index": 0.5,
                    "consensus_clusters": 2,
                    "active_edges": 8,
                }
            ],
            "delta_polarization": -0.1,
            "delta_mean_opinion": 0.02,
            "summary": "Legacy simulation payload.",
        }
    )
    assert v020_sim.dynamics_model == DynamicsModel.HEGSELMANN_KRAUSE


def test_v030_dataset_telemetry_eval_and_ablation_models() -> None:
    """DatasetSummary, telemetry, evaluation, and ablation schemas validate."""
    summary = DatasetSummary(
        dataset_id="municipal_ai_hearings",
        title="Municipal AI Hearings",
        domain="Urban AI Governance",
        description="Structured hearing corpus.",
        document_count=14,
        groups=["city_council", "resident"],
        code_ids=["INST_TRUST"],
    )
    assert summary.license == "CC0-1.0"
    assert summary.has_gold_codes is True

    telemetry = LLMCallTelemetry(
        provider="openai",
        model="openai/gpt-4o-mini",
        latency_ms=125.5,
        prompt_tokens=300,
        completion_tokens=90,
        estimated_cost_usd=0.0004,
    )
    eval_report = EvaluationReport(
        dataset_id="municipal_ai_hearings",
        mode="offline",
        macro_f1=0.92,
        micro_f1=0.94,
        cohens_kappa=0.88,
        krippendorffs_alpha=0.86,
        stance_mae=0.12,
        span_grounding_fidelity=1.0,
        per_code_f1={"INST_TRUST": 0.95},
        telemetry=[telemetry],
        num_docs=14,
        num_annotations=40,
    )
    assert eval_report.macro_f1 == pytest.approx(0.92)

    with pytest.raises(ValidationError):
        EvaluationReport(
            mode="offline",
            macro_f1=1.5,
            micro_f1=0.5,
            cohens_kappa=0.5,
            krippendorffs_alpha=0.5,
            span_grounding_fidelity=1.0,
            num_docs=1,
            num_annotations=1,
        )

    spec = AblationExperimentSpec(
        seeds=[42, 43],
        topologies=[NetworkTopology.ECHO_CHAMBER],
        dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
        intervention_strategies=[InterventionStrategy.BRIDGE_TIE_INJECTION],
        include_ungrounded_baseline=True,
        ticks=12,
    )
    cell = AblationCellSummary(
        condition_id="grounded_echo_hk_bridge",
        grounded=True,
        topology=NetworkTopology.ECHO_CHAMBER,
        dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
        intervention_strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        num_seeds=2,
        mean_delta_polarization=-0.18,
        std_delta_polarization=0.03,
        ci95_delta_polarization=0.04,
        mean_final_counterfactual_polarization=0.42,
        mean_final_baseline_polarization=0.60,
    )
    ablation = AblationResult(spec=spec, cells=[cell], total_runs=2)
    assert ablation.total_runs == 2
    assert ablation.generated_at


def test_storage_get_run_artifacts_experiments_and_v020_migration(
    tmp_path: Path,
) -> None:
    """ProvenanceStorage supports artifacts, experiments, and v0.2.0 DBs."""
    # Create a legacy v0.2.0 SQLite DB without experiment_runs table
    db_file = tmp_path / "legacy_v020.db"
    with sqlite3.connect(str(db_file)) as conn:
        conn.executescript(
            """
            CREATE TABLE workflow_runs (
                run_id TEXT PRIMARY KEY,
                goal TEXT NOT NULL,
                target_directory TEXT NOT NULL,
                topology TEXT NOT NULL,
                seed INTEGER NOT NULL,
                status TEXT NOT NULL,
                cohens_kappa REAL,
                delta_polarization REAL,
                irr_json TEXT,
                simulation_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE step_executions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                step_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                action_type TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                status TEXT NOT NULL,
                verified INTEGER NOT NULL,
                verification_message TEXT NOT NULL,
                output_summary TEXT NOT NULL,
                executed_at TEXT NOT NULL
            );
            """
        )

    storage = ProvenanceStorage(db_path=db_file)
    assert storage.get_run_artifacts("missing_run") == {}

    run = storage.create_run(
        goal="Artifact inspection test",
        target_directory=str(tmp_path / "corpus"),
    )
    empty_artifacts = storage.get_run_artifacts(run.run_id)
    assert empty_artifacts["run_id"] == run.run_id
    assert empty_artifacts["irr"] is None
    assert empty_artifacts["simulation"] is None
    assert empty_artifacts["steps"] == []

    irr = IRRReport(
        total_documents=3,
        total_codes=2,
        percent_agreement=1.0,
        cohens_kappa=1.0,
    )
    storage.save_irr_report(run.run_id, irr)
    storage.record_step(
        StepExecutionRecord(
            run_id=run.run_id,
            step_id=1,
            title="Step 1",
            action_type=ActionType.INGEST_AND_REDACT,
            risk_level=RiskLevel.WRITE_SAFE,
            status=StepStatus.COMPLETED,
            verified=True,
            verification_message="ok",
            output_summary="done",
        )
    )
    full_artifacts = storage.get_run_artifacts(run.run_id)
    assert full_artifacts["irr"]["cohens_kappa"] == pytest.approx(1.0)
    assert len(full_artifacts["steps"]) == 1

    # Experiment CRUD with both Pydantic model and raw dict
    eval_model = EvaluationReport(
        dataset_id="municipal_ai_hearings",
        mode="offline",
        macro_f1=0.91,
        micro_f1=0.92,
        cohens_kappa=0.87,
        krippendorffs_alpha=0.85,
        span_grounding_fidelity=1.0,
        num_docs=14,
        num_annotations=36,
    )
    rec_eval = storage.record_experiment(
        kind="evaluation",
        target_directory=str(tmp_path / "corpus"),
        summary=eval_model,
    )
    assert rec_eval["kind"] == "evaluation"
    assert rec_eval["summary"]["macro_f1"] == pytest.approx(0.91)

    rec_ablate = storage.record_experiment(
        kind="ablation",
        target_directory=str(tmp_path / "corpus"),
        summary={"total_runs": 6, "mean_delta": -0.12},
        experiment_id="exp_custom_01",
    )
    assert rec_ablate["experiment_id"] == "exp_custom_01"

    all_exps = storage.list_experiments(limit=10)
    assert len(all_exps) == 2
    eval_only = storage.list_experiments(kind="evaluation", limit=10)
    assert len(eval_only) == 1
    assert eval_only[0]["experiment_id"] == rec_eval["experiment_id"]

    with pytest.raises(ValueError, match="Invalid experiment kind"):
        storage.record_experiment(
            kind="unknown", target_directory="/tmp", summary={}
        )
    with pytest.raises(ValueError, match="Invalid experiment kind"):
        storage.list_experiments(kind="unknown")
