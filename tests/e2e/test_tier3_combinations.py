"""Tier 3 E2E Tests: Pairwise and multi-feature combinations across F1-F11.

Provides 16 distinct cross-feature integration tests exercising interactions
between ingestion, datasets, inductive coding, dynamics, interventions, LLM
adapter, evaluation, ablation, static observatory, web workbench, and CLI.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.e2e.helpers import (
    XSS_SCRIPT_BREAKOUT,
    assert_air_gapped_html,
    assert_exact_span_grounding,
    assert_no_raw_pii,
    assert_valid_simulation_result,
    extract_embedded_json,
    extract_ingested_records,
    invoke_agora,
    make_mock_litellm_response,
    make_polarized_agents,
    patch_litellm_completion,
    resolve_ablation_callable,
    resolve_eval_callable,
    write_custom_codebook_json,
    write_structured_csv,
)


class TestTier3CrossFeatureCombinations:
    """16 cross-feature pairwise and multi-feature E2E combination tests."""

    def test_combo_01_builtin_dataset_and_inductive_coding(
        self, workspace_dir: Path
    ) -> None:
        """F2 x F3: Built-in dataset materialized -> inductive coding."""
        from agoraiq.codebook import (
            discover_inductive_codebook,
            run_dual_pass_coding,
        )
        from agoraiq.datasets import materialize_dataset
        from agoraiq.pii import ingest_and_redact_corpus

        ds_dir = workspace_dir / "grid_forum"
        materialize_dataset("climate_grid_forum", ds_dir)
        records = extract_ingested_records(
            ingest_and_redact_corpus(ds_dir, structured=True)
        )
        cb = discover_inductive_codebook(
            records, max_codes=5, force_offline=True
        )
        assert 3 <= len(cb.codes) <= 5
        anns, irr = run_dual_pass_coding(
            records, codebook=cb, force_offline=True
        )
        assert len(anns) > 0
        assert_exact_span_grounding(records, anns)
        assert math.isfinite(irr.cohens_kappa)

    def test_combo_02_structured_csv_and_custom_codebook(
        self, workspace_dir: Path
    ) -> None:
        """F1 x F2: Structured CSV with PII + custom JSON codebook."""
        from agoraiq.codebook import load_codebook, run_dual_pass_coding
        from agoraiq.pii import ingest_and_redact_corpus

        corpus_dir = workspace_dir / "corpus"
        write_structured_csv(
            corpus_dir,
            "fieldwork.csv",
            [
                {
                    "doc_id": "f1",
                    "text": (
                        "Commuter rail and bus transit need public audit; "
                        "contact maya@city.org."
                    ),
                    "speaker": "Maya",
                    "group": "riders",
                },
                {
                    "doc_id": "f2",
                    "text": (
                        "Rising rent and strict zoning cause eviction; "
                        "call (415) 555-0122."
                    ),
                    "speaker": "Luis",
                    "group": "tenants",
                },
            ],
        )
        cb_path = write_custom_codebook_json(workspace_dir / "cb.json")
        cb = load_codebook(cb_path)
        records = extract_ingested_records(
            ingest_and_redact_corpus(corpus_dir, structured=True)
        )
        assert len(records) == 2
        assert_no_raw_pii(
            " ".join(r["sanitized_text"] for r in records),
            ["maya@city.org", "415) 555-0122"],
        )
        assert records[0].get("speaker") == "Maya"
        anns, _ = run_dual_pass_coding(
            records, codebook=cb, force_offline=True
        )
        assert len(anns) > 0
        assert {a.code_id for a in anns}.issubset(
            {c.code_id for c in cb.codes}
        )

    def test_combo_03_inductive_codebook_and_friedkin_johnsen(self) -> None:
        """F3 x F4: Inductive codebook -> agents -> Friedkin-Johnsen."""
        from agoraiq.codebook import (
            discover_inductive_codebook,
            run_dual_pass_coding,
        )
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = get_builtin_dataset("civic_housing_survey")
        cb = discover_inductive_codebook(
            records, max_codes=5, force_offline=True
        )
        assert 3 <= len(cb.codes) <= 5
        anns, _ = run_dual_pass_coding(
            records, codebook=cb, force_offline=True
        )
        assert len(anns) > 0
        assert_exact_span_grounding(records, anns)
        agents = compile_grounded_agents(
            records, anns, min_agents=12, seed=42
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=8,
            seed=42,
            dynamics_model=DynamicsModel.FRIEDKIN_JOHNSEN,
            force_offline=True,
        )
        assert_valid_simulation_result(
            sim, expected_ticks=8, expected_model="friedkin_johnsen"
        )

    def test_combo_04_builtin_dataset_and_bridge_tie_injection(self) -> None:
        """F2 x F5: Built-in dataset -> grounded agents -> bridge ties."""
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = get_builtin_dataset("municipal_ai_hearings")
        anns, _ = run_dual_pass_coding(records, force_offline=True)
        agents = compile_grounded_agents(
            records, anns, min_agents=14, seed=42
        )
        spec = InterventionSpec(
            name="civic_bridges",
            target_tick=3,
            confidence_boost=0.3,
            rewire_bridges=5,
            description="Bridge cross-group actors",
            strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=8,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=8)
        assert max(
            m.active_edges for m in sim.counterfactual_trajectory[3:]
        ) > max(m.active_edges for m in sim.baseline_trajectory[3:])

    def test_combo_05_backfire_and_multi_tick_hub_inoculation(
        self, workspace_dir: Path
    ) -> None:
        """F4 x F5: Backfire polarization + multi-tick hub inoculation."""
        from agoraiq.models import (
            ActionType,
            DynamicsModel,
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
            RiskLevel,
            WorkflowStep,
        )
        from agoraiq.simulator import run_social_simulation
        from agoraiq.verifier import verify_step_execution

        agents = make_polarized_agents(n=14, seed=42)
        spec = InterventionSpec(
            name="multi_hub_inoc",
            target_tick=2,
            duration_ticks=3,
            opinion_shift=0.1,
            confidence_boost=0.25,
            target_fraction=0.3,
            description="Sustained hub inoculation",
            strategy=InterventionStrategy.HUB_INOCULATION,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.BARABASI_ALBERT,
            ticks=8,
            seed=42,
            intervention=spec,
            dynamics_model=DynamicsModel.BACKFIRE_POLARIZATION,
            force_offline=True,
        )
        assert_valid_simulation_result(
            sim, expected_ticks=8, expected_model="backfire_polarization"
        )
        out_path = workspace_dir / "sim.json"
        out_path.write_text(sim.model_dump_json(indent=2), encoding="utf-8")
        step = WorkflowStep(
            step_id=4,
            title="Sim",
            description="Verify",
            action_type=ActionType.RUN_SOCIAL_SIMULATION,
            risk_level=RiskLevel.WRITE_SAFE,
        )
        assert verify_step_execution(
            step, {"simulation_results_path": str(out_path)}
        ).verified

    def test_combo_06_deffuant_weisbuch_and_norm_broadcast(self) -> None:
        """F4 x F5: Deffuant-Weisbuch dynamics + norm broadcast."""
        from agoraiq.models import (
            DynamicsModel,
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        spec = InterventionSpec(
            name="norm_shift",
            target_tick=3,
            duration_ticks=2,
            opinion_shift=0.15,
            confidence_boost=0.2,
            target_fraction=0.75,
            description="Broad norm broadcast",
            strategy=InterventionStrategy.NORM_BROADCAST,
        )
        sim1 = run_social_simulation(
            agents,
            topology=NetworkTopology.WATTS_STROGATZ,
            ticks=8,
            seed=77,
            intervention=spec,
            dynamics_model=DynamicsModel.DEFFUANT_WEISBUCH,
            force_offline=True,
        )
        sim2 = run_social_simulation(
            agents,
            topology=NetworkTopology.WATTS_STROGATZ,
            ticks=8,
            seed=77,
            intervention=spec,
            dynamics_model=DynamicsModel.DEFFUANT_WEISBUCH,
            force_offline=True,
        )
        assert_valid_simulation_result(
            sim1, expected_ticks=8, expected_model="deffuant_weisbuch"
        )
        assert sim1.model_dump() == sim2.model_dump()

    def test_combo_07_llm_client_and_milestone_deliberation(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """F6 x F11: Mocked LLMClient wired into milestone deliberation."""
        from agoraiq.deliberation import generate_milestone_deliberation
        from agoraiq.models import InterventionSpec

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-combo7")
        expected_utterance = "Shared civic oversight bridges polarized views."
        calls = {"n": 0}

        def _fake_completion(**kwargs: Any) -> Any:
            calls["n"] += 1
            return make_mock_litellm_response(
                json.dumps(
                    {
                        "utterance": expected_utterance,
                        "primary_frame": "CIVIC_DELIBERATION",
                    }
                )
            )

        patch_litellm_completion(monkeypatch, _fake_completion)
        agents = make_polarized_agents(n=6, seed=42)
        states = {
            0: ([a.initial_opinion for a in agents], [0.3] * len(agents)),
            2: (
                [a.initial_opinion * 0.85 for a in agents],
                [0.4] * len(agents),
            ),
            4: (
                [a.initial_opinion * 0.7 for a in agents],
                [0.4] * len(agents),
            ),
        }
        spec = InterventionSpec(
            name="delib_test", target_tick=2, description="Deliberation test"
        )
        summary = generate_milestone_deliberation(
            agents,
            states,
            states,
            spec,
            ticks=4,
            seed=42,
            force_offline=False,
        )
        assert calls["n"] >= 1
        assert len(summary.turns) > 0
        assert any(expected_utterance in t.utterance for t in summary.turns)
        assert isinstance(summary.delta_frame_salience, dict)

    def test_combo_08_builtin_dataset_and_evaluation_harness(self) -> None:
        """F2 x F7: Built-in gold-labeled dataset -> EvaluationReport."""
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import EvaluationReport

        records = get_builtin_dataset("municipal_ai_hearings")
        report = resolve_eval_callable()(
            records, dataset_id="municipal_ai_hearings", force_offline=True
        )
        assert isinstance(report, EvaluationReport)
        assert 0.0 <= report.macro_f1 <= 1.0
        assert 0.0 <= report.micro_f1 <= 1.0
        assert report.span_grounding_fidelity == pytest.approx(1.0)

    def test_combo_09_evaluation_harness_and_provenance_storage(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """F7 x F11: EvaluationReport persisted in SQLite experiment_runs."""
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.storage import ProvenanceStorage

        records = get_builtin_dataset("climate_grid_forum")
        report = resolve_eval_callable()(
            records, dataset_id="climate_grid_forum", force_offline=True
        )
        storage = ProvenanceStorage(db_path=db_path)
        storage.record_experiment(
            experiment_id="eval_combo_09",
            kind="evaluation",
            target_directory=str(workspace_dir),
            summary=report,
        )
        exps = storage.list_experiments(kind="evaluation")
        assert len(exps) >= 1
        found = [
            e
            for e in exps
            if (
                e.get("experiment_id")
                if isinstance(e, dict)
                else e.experiment_id
            )
            == "eval_combo_09"
        ]
        assert len(found) == 1

    def test_combo_10_ablation_across_dynamics_and_strategies(self) -> None:
        """F4 x F5 x F8: Factorial sweep across dynamics & strategies."""
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        agents = make_polarized_agents(n=10, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42, 43],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[
                DynamicsModel.HEGSELMANN_KRAUSE,
                DynamicsModel.DEFFUANT_WEISBUCH,
            ],
            intervention_strategies=[
                InterventionStrategy.FRAMING_SHOCK,
                InterventionStrategy.BRIDGE_TIE_INJECTION,
            ],
            include_ungrounded_baseline=True,
            ticks=5,
        )
        res = resolve_ablation_callable()(agents, spec)
        assert len(res.cells) == 8
        assert res.total_runs == 16
        assert all(c.ci95_delta_polarization >= 0.0 for c in res.cells)

    def test_combo_11_ablation_and_eval_into_observatory_html(self) -> None:
        """F7 x F8 x F9: Embed both evaluation and ablation in explorer."""
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.report_html import render_observatory_html
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = get_builtin_dataset("municipal_ai_hearings")
        anns, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(anns)
        agents = compile_grounded_agents(
            records, anns, min_agents=12, seed=42
        )
        sim = run_social_simulation(
            agents, ticks=5, seed=42, force_offline=True
        )
        ev = resolve_eval_callable()(
            records, dataset_id="municipal_ai_hearings", force_offline=True
        )
        ab = resolve_ablation_callable()(
            agents,
            AblationExperimentSpec(
                seeds=[42],
                topologies=[NetworkTopology.ECHO_CHAMBER],
                dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
                intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
                include_ungrounded_baseline=False,
                ticks=5,
            ),
        )
        html = render_observatory_html(
            records, anns, irr, graph, agents, sim, ablation=ab, evaluation=ev
        )
        assert_air_gapped_html(html)
        payload = extract_embedded_json(html)
        assert payload["ablation"]["total_runs"] == ab.total_runs
        assert payload["evaluation"]["macro_f1"] == pytest.approx(ev.macro_f1)

    def test_combo_12_structured_csv_with_xss_and_pii_to_html(
        self, workspace_dir: Path
    ) -> None:
        """F1 x F9: Structured CSV with PII + XSS -> safe explorer HTML."""
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.pii import ingest_and_redact_corpus
        from agoraiq.report_html import render_observatory_html
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        write_structured_csv(
            workspace_dir,
            "hostile.csv",
            [
                {
                    "doc_id": "h1",
                    "text": (
                        f"Civic trust {XSS_SCRIPT_BREAKOUT} "
                        "SSN 123-45-6789 email evil@host.org."
                    ),
                },
                {
                    "doc_id": "h2",
                    "text": "Economic precarity hurts local families.",
                },
            ],
        )
        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        anns, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(anns)
        agents = compile_grounded_agents(
            records, anns, min_agents=8, seed=42
        )
        sim = run_social_simulation(
            agents, ticks=4, seed=42, force_offline=True
        )
        html = render_observatory_html(records, anns, irr, graph, agents, sim)
        assert_air_gapped_html(html)
        assert_no_raw_pii(html, ["123-45-6789", "evil@host.org"])
        assert "</script><script>alert" not in html

    def test_combo_13_cli_run_and_fastapi_workbench_inspection(
        self,
        workspace_dir: Path,
        db_path: Path,
        web_client_factory: Callable[..., Any],
    ) -> None:
        """F10 x F11: CLI demo run inspected & exported via FastAPI."""
        demo = invoke_agora(
            [
                "demo",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "5",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert demo.exit_code == 0, demo.output

        client = web_client_factory(root=workspace_dir, db=db_path)
        runs_resp = client.get("/api/runs")
        assert runs_resp.status_code == 200
        runs = runs_resp.json()
        if isinstance(runs, dict) and "runs" in runs:
            runs = runs["runs"]
        assert len(runs) >= 1
        run_id = runs[0].get("run_id") or runs[0].get("id")
        exp = client.get(f"/api/runs/{run_id}/export/html")
        assert exp.status_code == 200
        assert_air_gapped_html(exp.text)

    def test_combo_14_fastapi_ingest_preview_and_compare(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        """F1 x F4 x F10: Web ingest -> preview HK & Backfire -> compare."""
        client = web_client_factory()
        ing = client.post(
            "/api/datasets/ingest",
            json={"dataset_id": "climate_grid_forum"},
        )
        assert ing.status_code in (200, 201)
        assert isinstance(ing.json(), dict)

        p1 = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "climate_grid_forum",
                "dynamics_model": "hegselmann_krause",
                "ticks": 5,
                "seed": 42,
            },
        )
        p2 = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "climate_grid_forum",
                "dynamics_model": "backfire_polarization",
                "ticks": 5,
                "seed": 42,
            },
        )
        assert p1.status_code == 200
        assert p2.status_code == 200
        p1_body = p1.json()
        p2_body = p2.json()
        assert isinstance(p1_body, dict) and p1_body
        assert isinstance(p2_body, dict) and p2_body

        cmp = client.post(
            "/api/compare",
            json={
                "dataset_id": "climate_grid_forum",
                "ticks": 5,
                "seed": 42,
                "left": {"dynamics_model": "hegselmann_krause"},
                "right": {"dynamics_model": "backfire_polarization"},
            },
        )
        assert cmp.status_code == 200
        cmp_body = cmp.json()
        assert isinstance(cmp_body, dict) and cmp_body

    def test_combo_15_fastapi_eval_and_ablation_persist_experiments(
        self,
        workspace_dir: Path,
        db_path: Path,
        web_client_factory: Callable[..., Any],
    ) -> None:
        """F7 x F8 x F10 x F11: API eval & ablation persist in SQLite."""
        from agoraiq.storage import ProvenanceStorage

        client = web_client_factory(root=workspace_dir, db=db_path)
        ev = client.post(
            "/api/eval",
            json={"dataset_id": "municipal_ai_hearings", "offline": True},
        )
        assert ev.status_code == 200
        ab = client.post(
            "/api/ablation",
            json={
                "dataset_id": "municipal_ai_hearings",
                "seeds": [42],
                "topologies": ["echo_chamber"],
                "dynamics_models": ["hegselmann_krause"],
                "intervention_strategies": ["framing_shock"],
                "include_ungrounded_baseline": False,
                "ticks": 4,
            },
        )
        assert ab.status_code == 200

        storage = ProvenanceStorage(db_path=db_path)
        exps = storage.list_experiments()
        kinds = {
            e.get("kind") if isinstance(e, dict) else e.kind for e in exps
        }
        assert {"evaluation", "ablation"}.issubset(kinds)

    def test_combo_16_custom_codebook_cli_run_and_observatory(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """F2 x F9 x F11: Custom codebook + CLI run -> explorer HTML."""
        from agoraiq.datasets import materialize_dataset

        ds_dir = workspace_dir / "custom_study"
        materialize_dataset("civic_housing_survey", ds_dir)
        cb_path = write_custom_codebook_json(workspace_dir / "housing_cb.json")

        res = invoke_agora(
            [
                "run",
                "Housing policy study",
                "--dir",
                str(ds_dir),
                "--codebook",
                str(cb_path),
                "--dynamics",
                "deffuant_weisbuch",
                "--intervention",
                "norm_broadcast",
                "--ticks",
                "6",
                "--seed",
                "42",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert res.exit_code == 0, res.output
        html_path = ds_dir / "agoraiq_output" / "explorer.html"
        assert html_path.exists()
        html = html_path.read_text(encoding="utf-8")
        assert_air_gapped_html(html)
        assert "deffuant_weisbuch" in html
        assert "norm_broadcast" in html
