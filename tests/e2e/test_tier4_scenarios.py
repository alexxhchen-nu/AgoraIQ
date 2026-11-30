"""Tier 4 E2E Tests: Realistic end-to-end CSS research workflows.

Provides 6 comprehensive multi-stage research scenarios exercising the full
AgoraIQ v0.3.0 platform (CLI, Python API, FastAPI workbench, air-gapped HTML
observatory, SQLite provenance ledger, evaluation, and ablation).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.e2e.helpers import (
    XSS_IMG_PAYLOAD,
    XSS_SCRIPT_BREAKOUT,
    assert_air_gapped_html,
    assert_no_raw_pii,
    create_v020_sqlite_db,
    extract_embedded_json,
    invoke_agora,
    make_mock_litellm_response,
    patch_litellm_completion,
    resolve_eval_callable,
    write_structured_csv,
)


class TestTier4ResearchWorkflowScenarios:
    """Six realistic end-to-end Computational Social Science scenarios."""

    def test_scenario_01_municipal_ai_governance_cli_study(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """Scenario 1: CLI full study + eval + report on built-in dataset."""
        from agoraiq.models import EvaluationReport, SimulationComparisonResult
        from agoraiq.storage import ProvenanceStorage

        run_res = invoke_agora(
            [
                "run",
                "Compare Friedkin-Johnsen and bridge ties on AI hearings",
                "--dataset",
                "municipal_ai_hearings",
                "--dir",
                str(workspace_dir),
                "--dynamics",
                "friedkin_johnsen",
                "--intervention",
                "bridge_tie_injection",
                "--ticks",
                "8",
                "--seed",
                "42",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert run_res.exit_code == 0, run_res.output

        eval_res = invoke_agora(
            [
                "eval",
                "--dataset",
                "municipal_ai_hearings",
                "--dir",
                str(workspace_dir),
                "--offline",
            ],
            db_path=db_path,
        )
        assert eval_res.exit_code == 0, eval_res.output

        out_dir = workspace_dir / "agoraiq_output"
        for fname in (
            "sanitized_corpus.jsonl",
            "qualitative_annotations.jsonl",
            "irr_report.json",
            "simulation_results.json",
            "evaluation_report.json",
            "replication_report.md",
            "explorer.html",
        ):
            assert (out_dir / fname).exists(), f"Missing artifact: {fname}"

        sim = SimulationComparisonResult.model_validate_json(
            (out_dir / "simulation_results.json").read_text(encoding="utf-8")
        )
        assert str(sim.dynamics_model) == "friedkin_johnsen"
        assert len(sim.baseline_trajectory) == 9

        ev = EvaluationReport.model_validate_json(
            (out_dir / "evaluation_report.json").read_text(encoding="utf-8")
        )
        assert 0.0 <= ev.macro_f1 <= 1.0
        assert ev.span_grounding_fidelity == pytest.approx(1.0)

        html = (out_dir / "explorer.html").read_text(encoding="utf-8")
        assert_air_gapped_html(html)
        assert "friedkin_johnsen" in html

        storage = ProvenanceStorage(db_path=db_path)
        assert len(storage.list_runs(limit=10)) >= 1

    def test_scenario_02_inductive_fieldwork_csv_to_observatory(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """Scenario 2: Fieldwork CSV -> inductive coding -> sim -> HTML."""
        rows = [
            {
                "doc_id": f"fw_{i}",
                "text": text,
                "speaker": f"Speaker_{i}",
                "group": "pro_transit" if i % 2 == 0 else "anti_tax",
                "timestamp": f"2026-02-0{(i % 8) + 1}T09:00:00Z",
            }
            for i, text in enumerate(
                [
                    "Electric commuter rail expands neighborhood mobility; "
                    "email r1@civic.org.",
                    "Property taxes and rent spikes hurt working families; "
                    "call (415) 555-0101.",
                    "Safe bus lanes and transit equity reduce congestion.",
                    "Small landlords warn zoning fines risk housing supply.",
                    "Public hearings on rail transit build civic trust.",
                    "Closed-door tax increases fuel elite skepticism.",
                    "Clean grid buses support collective climate equity.",
                    "Sudden rent inflation deepens economic precarity.",
                ]
            )
        ]
        csv_path = write_structured_csv(workspace_dir, "fieldwork.csv", rows)
        raw_before = csv_path.read_bytes()

        r_code = invoke_agora(
            ["code", "--dir", str(workspace_dir), "--inductive", "--offline"],
            db_path=db_path,
        )
        assert r_code.exit_code == 0, r_code.output

        r_sim = invoke_agora(
            [
                "simulate",
                "--dir",
                str(workspace_dir),
                "--dynamics",
                "backfire_polarization",
                "--intervention",
                "hub_inoculation",
                "--ticks",
                "8",
                "--seed",
                "42",
            ],
            db_path=db_path,
        )
        assert r_sim.exit_code == 0, r_sim.output

        r_rep = invoke_agora(
            ["report", "--dir", str(workspace_dir)], db_path=db_path
        )
        assert r_rep.exit_code == 0, r_rep.output

        assert csv_path.read_bytes() == raw_before
        out_dir = workspace_dir / "agoraiq_output"
        corpus_txt = (out_dir / "sanitized_corpus.jsonl").read_text(
            encoding="utf-8"
        )
        assert_no_raw_pii(corpus_txt, ["r1@civic.org", "415) 555-0101"])
        html = (out_dir / "explorer.html").read_text(encoding="utf-8")
        assert_air_gapped_html(html)
        assert "backfire_polarization" in html

    def test_scenario_03_publication_grade_factorial_ablation(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """Scenario 3: Multi-seed factorial ablation -> storage -> HTML."""
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.models import (
            AblationExperimentSpec,
            AblationResult,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.report_html import render_observatory_html
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )
        from agoraiq.storage import ProvenanceStorage

        records = get_builtin_dataset("climate_grid_forum")
        anns, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(anns)
        agents = compile_grounded_agents(
            records, anns, min_agents=12, seed=42
        )
        sim = run_social_simulation(
            agents, ticks=6, seed=42, force_offline=True
        )

        from tests.e2e.helpers import resolve_ablation_callable

        spec = AblationExperimentSpec(
            seeds=[42, 43, 44],
            topologies=[
                NetworkTopology.ECHO_CHAMBER,
                NetworkTopology.WATTS_STROGATZ,
            ],
            dynamics_models=[
                DynamicsModel.HEGSELMANN_KRAUSE,
                DynamicsModel.DEFFUANT_WEISBUCH,
            ],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=True,
            ticks=6,
        )
        ab_res = resolve_ablation_callable()(agents, spec)
        assert isinstance(ab_res, AblationResult)
        assert len(ab_res.cells) == 8
        assert ab_res.total_runs == 24

        storage = ProvenanceStorage(db_path=db_path)
        storage.record_experiment(
            experiment_id="pub_ablation_03",
            kind="ablation",
            target_directory=str(workspace_dir),
            summary=ab_res,
        )
        assert len(storage.list_experiments(kind="ablation")) >= 1

        html = render_observatory_html(
            records, anns, irr, graph, agents, sim, ablation=ab_res
        )
        assert_air_gapped_html(html)
        payload = extract_embedded_json(html)
        assert payload["ablation"]["total_runs"] == 24

    def test_scenario_04_hybrid_mocked_llm_eval_and_telemetry_audit(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Scenario 4: Mocked LLMClient cache/retry + eval + deliberation."""
        from agoraiq.llm import LLMClient

        from agoraiq.datasets import get_builtin_dataset

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-scenario4")
        calls = {"n": 0}
        sent_prompts: list[str] = []

        def _fake_llm(**kwargs: Any) -> Any:
            calls["n"] += 1
            sent_prompts.append(json.dumps(kwargs.get("messages", [])))
            if calls["n"] == 1:
                raise RuntimeError("Transient rate limit")
            return make_mock_litellm_response(
                json.dumps(
                    {
                        "code_id": "ECON_PRECARITY",
                        "stance": -0.4,
                        "utterance": "Housing affordability needs reform.",
                    }
                ),
                prompt_tokens=95,
                completion_tokens=30,
            )

        patch_litellm_completion(monkeypatch, _fake_llm)
        client = LLMClient()
        d1, t1 = client.complete_json(
            [{"role": "user", "content": "Analyze sanitized housing text."}],
            model="openai/gpt-4o-mini",
            cache_key="sc4-key",
        )
        d2, t2 = client.complete_json(
            [{"role": "user", "content": "Analyze sanitized housing text."}],
            model="openai/gpt-4o-mini",
            cache_key="sc4-key",
        )
        assert d1 == d2
        assert calls["n"] == 2
        assert len(sent_prompts) == 2
        assert any("Analyze sanitized housing text." in p for p in sent_prompts)
        assert t1.used_fallback is False
        assert t1.prompt_tokens == 95
        assert t2.cached is True

        records = get_builtin_dataset("civic_housing_survey")
        report = resolve_eval_callable()(
            records, dataset_id="civic_housing_survey", force_offline=True
        )
        assert report.span_grounding_fidelity == pytest.approx(1.0)
        assert report.num_docs >= 12

    def test_scenario_05_interactive_web_workbench_session(
        self,
        workspace_dir: Path,
        db_path: Path,
        web_client_factory: Callable[..., Any],
    ) -> None:
        """Scenario 5: Full FastAPI workbench session + SPA + exports."""
        from agoraiq.storage import ProvenanceStorage

        client = web_client_factory(root=workspace_dir, db=db_path)

        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        assert isinstance(health_resp.json(), dict)
        assert_air_gapped_html(client.get("/").text)
        ds_resp = client.get("/api/datasets")
        assert ds_resp.status_code == 200
        assert len(ds_resp.json()) >= 1
        ing_resp = client.post(
            "/api/datasets/ingest",
            json={"dataset_id": "municipal_ai_hearings"},
        )
        assert ing_resp.status_code in (200, 201)
        assert isinstance(ing_resp.json(), dict)

        run_resp = client.post(
            "/api/runs",
            json={
                "goal": "Workbench session run",
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "dynamics_model": "hegselmann_krause",
                "intervention_strategy": "bridge_tie_injection",
                "ticks": 6,
                "seed": 42,
                "offline": True,
            },
        )
        assert run_resp.status_code in (200, 201), run_resp.text
        run_id = run_resp.json().get("run_id") or run_resp.json().get("id")
        assert run_id

        prev_resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "dynamics_model": "friedkin_johnsen",
                "ticks": 5,
                "seed": 42,
            },
        )
        assert prev_resp.status_code == 200
        assert isinstance(prev_resp.json(), dict) and prev_resp.json()

        ab_resp = client.post(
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
        assert ab_resp.status_code == 200
        assert isinstance(ab_resp.json(), dict) and ab_resp.json()

        cmp_resp = client.post(
            "/api/compare",
            json={
                "dataset_id": "municipal_ai_hearings",
                "ticks": 5,
                "seed": 42,
                "left": {"dynamics_model": "hegselmann_krause"},
                "right": {"dynamics_model": "friedkin_johnsen"},
            },
        )
        assert cmp_resp.status_code == 200
        assert isinstance(cmp_resp.json(), dict) and cmp_resp.json()

        for fmt in ("json", "csv", "html"):
            exp = client.get(f"/api/runs/{run_id}/export/{fmt}")
            assert exp.status_code == 200
            if fmt == "html":
                assert_air_gapped_html(exp.text)

        storage = ProvenanceStorage(db_path=db_path)
        assert len(storage.list_runs(limit=10)) >= 1
        assert len(storage.list_experiments()) >= 1

    def test_scenario_06_irb_air_gapped_audit_and_v020_upgrade(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        """Scenario 6: v0.2.0 DB upgrade + PII/XSS audit + localhost guard."""
        from agoraiq.storage import ProvenanceStorage

        create_v020_sqlite_db(db_path, run_id="legacy_irb_run_001")
        write_structured_csv(
            workspace_dir,
            "sensitive_fieldwork.csv",
            [
                {
                    "doc_id": "irb_1",
                    "text": (
                        "Civic deliberation protects communities; contact "
                        "irb@uni.edu or 123-45-6789 "
                        f"{XSS_SCRIPT_BREAKOUT}"
                    ),
                },
                {
                    "doc_id": "irb_2",
                    "text": (
                        "Economic precarity affects residents; "
                        f"call (415) 555-0188 @local_rep {XSS_IMG_PAYLOAD}"
                    ),
                },
            ],
        )

        run_res = invoke_agora(
            [
                "run",
                "IRB-sensitive air-gapped audit",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "5",
                "--seed",
                "42",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert run_res.exit_code == 0, run_res.output

        serve_refusal = invoke_agora(
            [
                "serve",
                "--host",
                "0.0.0.0",
                "--port",
                "8765",
                "--dir",
                str(workspace_dir),
            ],
            db_path=db_path,
        )
        assert serve_refusal.exit_code != 0

        out_dir = workspace_dir / "agoraiq_output"
        for artifact in (
            "sanitized_corpus.jsonl",
            "replication_report.md",
            "explorer.html",
        ):
            content = (out_dir / artifact).read_text(encoding="utf-8")
            assert_no_raw_pii(
                content,
                ["irb@uni.edu", "123-45-6789", "415) 555-0188", "@local_rep"],
            )

        html = (out_dir / "explorer.html").read_text(encoding="utf-8")
        assert_air_gapped_html(html)
        assert "</script><script>alert" not in html
        assert "<img src=x onerror=alert(1)>" not in html

        storage = ProvenanceStorage(db_path=db_path)
        run_ids = {r.run_id for r in storage.list_runs(limit=20)}
        assert "legacy_irb_run_001" in run_ids
        assert len(run_ids) >= 2
