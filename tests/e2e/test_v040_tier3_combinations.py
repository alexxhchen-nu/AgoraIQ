"""Tier 3 E2E Tests for AgoraIQ v0.4.0 — Pairwise Cross-Feature Combinations.

Covers 10 genuine cross-feature combination tests:
1. Adjudicate + Resimulate + Export (json, csv, html, markdown)
2. Adjudicate + Resimulate + Compare (parent vs. child)
3. Live Sandbox Preview across 4 dynamics x 4 interventions with ``shock_tick``
4. Pre-v0.4.0 SQLite DB upgrade + Adjudicate + Resimulate
5. Inlined ``explorer.html`` with Ablation & Eval + Verifier + ``node --check``
6. Multi-round Adjudication Upsert + Chained Resimulation (parent->child->grand)
7. Resimulate with Dynamics & Intervention Overrides + Compare
8. ``adjudications.json`` Sync + Additive ``GET /api/runs/{id}`` Consistency
9. Live Sandbox Preview with Local Custom Corpus + ``shock_tick``
10. CLI ``agora run`` + Workbench Adjudicate & Resimulate + ``agora history``

All ``agoraiq.*`` imports are kept lazy inside test methods/helpers so
``pytest --collect-only`` always succeeds cleanly during parallel development.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from tests.e2e.helpers import (
    DYNAMICS_MODEL_NAMES,
    INTERVENTION_STRATEGY_NAMES,
    assert_air_gapped_html,
    assert_valid_simulation_result,
    build_polarized_corpus_records,
    create_v020_sqlite_db,
    invoke_agora,
    sha256_file,
    write_structured_jsonl,
)


def _assert_valid_simulation_payload(
    payload: dict[str, Any],
    *,
    expected_ticks: int,
    expected_model: str | None = None,
) -> None:
    """Validate a JSON simulation payload via the Pydantic model contract."""
    from agoraiq.models import SimulationComparisonResult

    sim = SimulationComparisonResult.model_validate(payload)
    assert_valid_simulation_result(
        sim,
        expected_ticks=expected_ticks,
        expected_model=expected_model,
    )


def _seed_api_run(
    client: Any,
    dataset_id: str = "municipal_ai_hearings",
    ticks: int = 8,
    seed: int = 42,
) -> dict[str, Any]:
    """Create an offline pipeline run via ``POST /api/runs``."""
    resp = client.post(
        "/api/runs",
        json={
            "dataset_id": dataset_id,
            "topology": "echo_chamber",
            "ticks": ticks,
            "seed": seed,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _pick_target_pair(run_detail: dict[str, Any]) -> tuple[str, str]:
    """Derive an actual ``(doc_id, code_id)`` pair from a run's annotations."""
    irr = run_detail.get("irr") or {}
    needed = irr.get("adjudication_needed") or []
    if needed and isinstance(needed[0], str) and ":" in needed[0]:
        doc_id, code_id = needed[0].split(":", 1)
        return doc_id, code_id
    annotations = run_detail.get("annotations") or []
    assert annotations, "Expected non-empty annotations in run detail"
    first = annotations[0]
    return str(first["doc_id"]), str(first["code_id"])


def _snapshot_hashes(directory: Path) -> dict[str, str]:
    """Map relative file paths under ``directory`` to SHA-256 hex digests."""
    return {
        str(p.relative_to(directory)): sha256_file(p)
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


class TestV040CrossFeatureCombinations:
    """Pairwise cross-feature E2E combination tests for AgoraIQ v0.4.0."""

    def test_adjudicate_resimulate_and_export_all_four_formats(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client, dataset_id="municipal_ai_hearings")
        parent_id = parent["run_id"]
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                        "note": "Export combination test",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{parent_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        for fmt in ("json", "csv", "html", "markdown"):
            exp = client.get(f"/api/runs/{child_id}/export/{fmt}")
            assert exp.status_code == 200, f"Export {fmt} failed: {exp.text}"
            assert len(exp.text.strip()) > 0
            if fmt == "json":
                parsed = json.loads(exp.text)
                assert parsed["run_id"] == child_id
            elif fmt == "html":
                assert_air_gapped_html(exp.text)
                assert "AgoraCharts" in exp.text
            elif fmt == "csv":
                assert "tick" in exp.text.lower()
            elif fmt == "markdown":
                assert "#" in exp.text

    def test_adjudicate_resimulate_and_compare_parent_vs_child(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client, dataset_id="climate_grid_forum")
        parent_id = parent["run_id"]
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "custom",
                        "resolved_stance": -0.95,
                        "note": "Strong negative stance override",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{parent_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        cmp_resp = client.post(
            "/api/compare",
            json={"run_ids": [parent_id, child_id]},
        )
        assert cmp_resp.status_code == 200, cmp_resp.text
        cmp_data = cmp_resp.json()
        assert cmp_data["mode"] == "runs"
        assert len(cmp_data["runs"]) == 2
        assert isinstance(cmp_data["delta_polarization_spread"], (int, float))

    def test_sandbox_preview_matrix_dynamics_x_interventions_with_shock_tick(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        for idx, dyn in enumerate(DYNAMICS_MODEL_NAMES):
            for jdx, strat in enumerate(INTERVENTION_STRATEGY_NAMES):
                shock = 2 + ((idx + jdx) % 4)
                resp = client.post(
                    "/api/simulate/preview",
                    json={
                        "dataset_id": "municipal_ai_hearings",
                        "dynamics_model": dyn,
                        "intervention_strategy": strat,
                        "topology": "echo_chamber",
                        "ticks": 8,
                        "seed": 42,
                        "shock_tick": shock,
                        "duration_ticks": 2,
                        "rewire_bridges": 3,
                    },
                )
                assert resp.status_code == 200, (
                    f"Failed {dyn} x {strat}: {resp.text}"
                )
                payload = resp.json()
                _assert_valid_simulation_payload(
                    payload, expected_ticks=8, expected_model=dyn
                )
                assert payload["intervention"]["strategy"] == strat
                assert payload["intervention"]["target_tick"] == shock

    def test_legacy_db_upgrade_then_adjudicate_and_resimulate(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
        tmp_path: Path,
    ) -> None:
        legacy_db = tmp_path / "upgraded_v020.db"
        create_v020_sqlite_db(legacy_db, run_id="run_v020_001")

        client = web_client_factory(root=workspace_dir, db=legacy_db)
        legacy_resp = client.get("/api/runs/run_v020_001")
        assert legacy_resp.status_code == 200
        assert legacy_resp.json()["parent_run_id"] is None

        parent = _seed_api_run(client, dataset_id="civic_housing_survey")
        parent_id = parent["run_id"]
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_both",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{parent_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        runs_by_id = {r["run_id"]: r for r in client.get("/api/runs").json()}
        assert "run_v020_001" in runs_by_id
        assert runs_by_id["run_v020_001"]["parent_run_id"] is None
        assert runs_by_id[child_id]["parent_run_id"] == parent_id

    def test_inlined_explorer_html_with_ablation_and_eval_verifier_and_node(
        self,
        tmp_path: Path,
    ) -> None:
        from agoraiq.ablation import run_ablation_study
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.evaluation import evaluate_coding
        from agoraiq.models import (
            AblationExperimentSpec,
            ActionType,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
            RiskLevel,
            WorkflowStep,
        )
        from agoraiq.report_html import render_observatory_html
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )
        from agoraiq.verifier import verify_step_execution

        records = build_polarized_corpus_records()
        annotations, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(annotations)
        agents = compile_grounded_agents(
            records, annotations, min_agents=8, seed=42
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=6,
            seed=42,
            force_offline=True,
            dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
        )
        spec = AblationExperimentSpec(
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            seeds=[42, 43],
            ticks=6,
            include_ungrounded_baseline=True,
        )
        ablation = run_ablation_study(records, annotations, spec)
        evaluation = evaluate_coding(
            records, annotations=annotations, force_offline=True
        )

        html_doc = render_observatory_html(
            records,
            annotations,
            irr,
            graph,
            agents,
            sim,
            ablation=ablation,
            evaluation=evaluation,
        )
        assert_air_gapped_html(html_doc)
        assert "https://" not in html_doc.lower()
        http_urls = re.findall(r"http://[^\s'\"<>]+", html_doc)
        assert http_urls == ["http://www.w3.org/2000/svg"]
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        assert "innerHTML" not in scripts[0]
        assert "renderAblationChart" in scripts[0]

        node_bin = shutil.which("node")
        if node_bin:
            js_file = tmp_path / "full_explorer.js"
            js_file.write_text(scripts[0], encoding="utf-8")
            proc = subprocess.run(
                [node_bin, "--check", str(js_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr

        md_path = tmp_path / "replication_report.md"
        md_path.write_text(
            "# Report\n\n## Cohen's Kappa\n\n## Simulation\n",
            encoding="utf-8",
        )
        html_path = tmp_path / "explorer.html"
        html_path.write_text(html_doc, encoding="utf-8")
        step = WorkflowStep(
            step_id=5,
            title="Export",
            action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
            risk_level=RiskLevel.WRITE_SAFE,
            description="Verify full explorer HTML",
        )
        ver = verify_step_execution(
            step,
            {
                "replication_report_path": str(md_path),
                "explorer_html_path": str(html_path),
            },
        )
        assert ver.verified is True, ver.message

    def test_multi_round_adjudication_upsert_and_chained_resimulation(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client, dataset_id="municipal_ai_hearings")
        parent_id = parent["run_id"]
        parent_dir = Path(parent["target_directory"])
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        # Round 1 on parent -> child
        r1 = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                        "note": "Round 1",
                    }
                ]
            },
        )
        assert r1.status_code in (200, 201), r1.text
        parent_hashes_before = _snapshot_hashes(parent_dir)

        child_resp = client.post(
            f"/api/runs/{parent_id}/resimulate", json={"ticks": 6, "seed": 42}
        )
        assert child_resp.status_code in (200, 201), child_resp.text
        child_id = child_resp.json()["new_run_id"]
        child_detail = client.get(f"/api/runs/{child_id}").json()
        child_dir = Path(child_detail["target_directory"])

        # Round 2 upsert on child -> grandchild
        r2 = client.post(
            f"/api/runs/{child_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "custom",
                        "resolved_stance": 0.75,
                        "note": "Round 2 override",
                    }
                ]
            },
        )
        assert r2.status_code in (200, 201), r2.text
        child_hashes_before = _snapshot_hashes(child_dir)

        grand_resp = client.post(
            f"/api/runs/{child_id}/resimulate", json={"ticks": 6, "seed": 43}
        )
        assert grand_resp.status_code in (200, 201), grand_resp.text
        grand_id = grand_resp.json()["new_run_id"]

        assert grand_id not in (parent_id, child_id)
        assert client.get(f"/api/runs/{child_id}").json()["parent_run_id"] == (
            parent_id
        )
        assert client.get(f"/api/runs/{grand_id}").json()["parent_run_id"] == (
            child_id
        )
        assert _snapshot_hashes(parent_dir) == parent_hashes_before
        assert _snapshot_hashes(child_dir) == child_hashes_before

    def test_resimulate_with_override_dynamics_and_intervention_plus_compare(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client, dataset_id="municipal_ai_hearings")
        parent_id = parent["run_id"]

        resim_resp = client.post(
            f"/api/runs/{parent_id}/resimulate",
            json={
                "dynamics_model": "backfire_polarization",
                "intervention_strategy": "bridge_tie_injection",
                "topology": "watts_strogatz",
                "ticks": 8,
                "seed": 55,
                "shock_tick": 3,
                "rewire_bridges": 4,
            },
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text
        resim = resim_resp.json()
        assert resim["simulation"]["dynamics_model"] == "backfire_polarization"
        assert (
            resim["simulation"]["intervention"]["strategy"]
            == "bridge_tie_injection"
        )
        assert resim["simulation"]["intervention"]["target_tick"] == 3

        cmp_resp = client.post(
            "/api/compare",
            json={"run_ids": [parent_id, resim["new_run_id"]]},
        )
        assert cmp_resp.status_code == 200, cmp_resp.text
        assert len(cmp_resp.json()["runs"]) == 2

    def test_adjudications_json_sync_and_additive_get_run_consistency(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client, dataset_id="climate_grid_forum")
        run_id = run["run_id"]
        detail = client.get(f"/api/runs/{run_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        post_resp = client.post(
            f"/api/runs/{run_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_b",
                        "note": "Three-way sync check",
                    }
                ]
            },
        )
        assert post_resp.status_code in (200, 201), post_resp.text

        from_adj_api = client.get(f"/api/runs/{run_id}/adjudications").json()[
            "adjudications"
        ]
        from_run_api = client.get(f"/api/runs/{run_id}").json()["adjudications"]
        adj_file = (
            Path(run["target_directory"])
            / "agoraiq_output"
            / "adjudications.json"
        )
        assert adj_file.exists()
        raw_disk = json.loads(adj_file.read_text(encoding="utf-8"))
        from_disk = (
            raw_disk["adjudications"]
            if isinstance(raw_disk, dict) and "adjudications" in raw_disk
            else raw_disk
        )

        assert len(from_adj_api) == 1
        assert len(from_run_api) == 1
        assert len(from_disk) == 1
        assert (
            from_adj_api[0]["decision"]
            == from_run_api[0]["decision"]
            == from_disk[0]["decision"]
            == "accept_coder_b"
        )

    def test_sandbox_preview_with_local_custom_corpus_and_shock_tick(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
    ) -> None:
        corpus_dir = workspace_dir / "custom_jsonl_corpus"
        write_structured_jsonl(
            corpus_dir,
            "hearing.jsonl",
            [
                {
                    "doc_id": "c1",
                    "text": (
                        "Community oversight and transparency build strong "
                        "public trust in municipal governance."
                    ),
                },
                {
                    "doc_id": "c2",
                    "text": (
                        "Unchecked automation creates severe safety risks and "
                        "unfair bias against vulnerable residents."
                    ),
                },
            ],
        )
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "target_directory": str(corpus_dir),
                "dynamics_model": "friedkin_johnsen",
                "intervention_strategy": "norm_broadcast",
                "topology": "echo_chamber",
                "ticks": 9,
                "seed": 42,
                "shock_tick": 4,
                "duration_ticks": 2,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        _assert_valid_simulation_payload(
            payload, expected_ticks=9, expected_model="friedkin_johnsen"
        )
        assert payload["intervention"]["target_tick"] == 4
        assert payload["intervention"]["duration_ticks"] == 2

    def test_cli_run_then_workbench_adjudicate_and_resimulate(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
        db_path: Path,
    ) -> None:
        cli_target = workspace_dir / "cli_run_dir"
        cli_target.mkdir(parents=True, exist_ok=True)
        run_res = invoke_agora(
            [
                "run",
                "Municipal AI governance study",
                "--dir",
                str(cli_target),
                "--dataset",
                "municipal_ai_hearings",
                "--ticks",
                "6",
                "--yes",
            ],
            db_path=db_path,
        )
        assert run_res.exit_code == 0, run_res.output

        client = web_client_factory(root=workspace_dir, db=db_path)
        runs = client.get("/api/runs").json()
        assert len(runs) >= 1
        parent_id = runs[0]["run_id"]
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{parent_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        hist = invoke_agora(["history"], db_path=db_path)
        assert hist.exit_code == 0, hist.output
        assert child_id in hist.output or parent_id in hist.output
