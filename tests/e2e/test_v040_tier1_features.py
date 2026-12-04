"""Tier 1 E2E Tests for AgoraIQ v0.4.0 — Isolated Happy-Path Features.

Covers all 6 v0.4.0 feature areas (>= 5 isolated tests per area, 32 total):
1. Shared Zero-Build Design Assets (``tokens.css``, ``charts.js``, static)
2. Light / Dark Theme Toggle (``explorer.html`` & ``agora serve``)
3. Live Counterfactual Sandbox (``/api/simulate/preview`` + ``shock_tick``)
4. IRR Adjudication Persistence, Deterministic Helper & HTTP API
5. Immutable Re-Simulation (``/api/runs/{id}/resimulate`` & ``parent_run_id``)
6. 5-View Workbench UI & Zero-CDN / Zero-``innerHTML`` Invariants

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

from tests.css_helpers import workbench_css, workbench_sheet_paths
from tests.e2e.helpers import (
    assert_air_gapped_html,
    assert_valid_simulation_result,
    build_polarized_corpus_records,
    extract_embedded_json,
    sha256_file,
)


def _node_check_js(js_source: str, tmp_path: Path, name: str) -> None:
    """Validate JS syntax with ``node --check`` when ``node`` is available."""
    node_bin = shutil.which("node")
    if not node_bin:
        return
    js_file = tmp_path / name
    js_file.write_text(js_source, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, "--check", str(js_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node --check failed on {name}: {proc.stderr}"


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


def _render_sample_explorer_html() -> tuple[str, dict[str, Any]]:
    """Build a minimal offline pipeline payload and render ``explorer.html``."""
    from agoraiq.codebook import run_dual_pass_coding
    from agoraiq.discourse import build_discourse_graph
    from agoraiq.models import DynamicsModel, NetworkTopology
    from agoraiq.report_html import render_observatory_html
    from agoraiq.simulator import (
        compile_grounded_agents,
        run_social_simulation,
    )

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
    html_doc = render_observatory_html(
        records, annotations, irr, graph, agents, sim
    )
    return html_doc, {
        "records": records,
        "annotations": annotations,
        "irr": irr,
        "graph": graph,
        "agents": agents,
        "sim": sim,
    }


def _seed_api_run(
    client: Any,
    dataset_id: str = "municipal_ai_hearings",
    ticks: int = 8,
    seed: int = 42,
) -> dict[str, Any]:
    """Create a real offline pipeline run via ``POST /api/runs``."""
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


def _snapshot_directory_hashes(directory: Path) -> dict[str, str]:
    """Map relative file paths under ``directory`` to SHA-256 hex digests."""
    hashes: dict[str, str] = {}
    if not directory.exists():
        return hashes
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            rel = str(path.relative_to(directory))
            hashes[rel] = sha256_file(path)
    return hashes


# ---------------------------------------------------------------------------
# Area A: Shared Zero-Build Design Assets (tokens.css, charts.js, static API)
# ---------------------------------------------------------------------------


class TestV040SharedAssets:
    """Verify shared zero-build CSS/JS assets and observatory inlining."""

    def test_static_tokens_css_served_with_no_store_and_themes(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/static/tokens.css")
        assert resp.status_code == 200
        assert "text/css" in resp.headers.get("content-type", "")
        assert "no-store" in resp.headers.get("cache-control", "").lower()
        body = resp.text
        assert "tabular-nums" in body
        assert 'data-theme="dark"' in body or "data-theme='dark'" in body
        assert "http://" not in body.lower()
        assert "https://" not in body.lower()

    def test_static_charts_js_served_with_no_store_and_api(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/static/charts.js")
        assert resp.status_code == 200
        assert "javascript" in resp.headers.get("content-type", "")
        assert "no-store" in resp.headers.get("cache-control", "").lower()
        body = resp.text
        for symbol in (
            "AgoraCharts",
            "SVG_NS",
            "renderTrajectoryChart",
            "renderDiscourseNetwork",
            "renderAblationChart",
            "applyTheme",
            "initThemeToggle",
        ):
            assert symbol in body, f"Missing {symbol} in charts.js"

    def test_static_styles_css_and_app_js_no_store_and_non_regression_markers(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        for css_path in workbench_sheet_paths(client):
            css_resp = client.get(css_path)
            assert css_resp.status_code == 200
            assert "text/css" in css_resp.headers.get("content-type", "")
            assert "no-store" in css_resp.headers.get(
                "cache-control", ""
            ).lower()
        assert "--bg: #141210" in workbench_css(client)

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "javascript" in js_resp.headers.get("content-type", "")
        assert "no-store" in js_resp.headers.get("cache-control", "").lower()
        for marker in (
            "apiJson",
            "function parseIntOr(",
            'parseIntOr("run-seed", 42)',
            'parseIntOr("prev-seed", 42)',
        ):
            assert marker in js_resp.text, f"Missing marker {marker} in app.js"

    def test_charts_js_and_app_js_pass_node_syntax_check(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        client = web_client_factory()
        charts_resp = client.get("/static/charts.js")
        app_resp = client.get("/static/app.js")
        assert charts_resp.status_code == 200
        assert app_resp.status_code == 200
        _node_check_js(charts_resp.text, tmp_path, "charts.js")
        _node_check_js(app_resp.text, tmp_path, "app.js")

    def test_explorer_html_inlines_tokens_css_and_charts_js_single_script(
        self,
    ) -> None:
        html_doc, _ = _render_sample_explorer_html()
        assert_air_gapped_html(html_doc)
        assert "https://" not in html_doc.lower()
        http_urls = re.findall(r"http://[^\s'\"<>]+", html_doc)
        assert http_urls == ["http://www.w3.org/2000/svg"]
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        assert "AgoraCharts" in scripts[0]
        assert "tabular-nums" in html_doc

    def test_explorer_html_passes_verifier_and_node_check(
        self,
        tmp_path: Path,
    ) -> None:
        from agoraiq.models import ActionType, RiskLevel, WorkflowStep
        from agoraiq.verifier import verify_step_execution

        html_doc, _ = _render_sample_explorer_html()
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        _node_check_js(scripts[0], tmp_path, "explorer_inline.js")

        report_md = tmp_path / "replication_report.md"
        report_md.write_text(
            "# Replication Report\n\n## Cohen's Kappa\n\n## Simulation\n",
            encoding="utf-8",
        )
        explorer_path = tmp_path / "explorer.html"
        explorer_path.write_text(html_doc, encoding="utf-8")

        step = WorkflowStep(
            step_id=5,
            title="Export replication package",
            action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
            risk_level=RiskLevel.WRITE_SAFE,
            description="Export report and explorer HTML",
        )
        result = verify_step_execution(
            step,
            {
                "replication_report_path": str(report_md),
                "explorer_html_path": str(explorer_path),
            },
        )
        assert result.verified is True, result.message


# ---------------------------------------------------------------------------
# Area B: Light / Dark Theme Toggle (explorer.html & agora serve)
# ---------------------------------------------------------------------------


class TestV040ThemeToggle:
    """Verify Light/Dark theme tokens, toggle hooks, and persistence logic."""

    def test_tokens_css_defines_light_and_dark_theme_palettes(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/static/tokens.css")
        assert resp.status_code == 200
        css = resp.text
        assert ":root" in css or 'data-theme="light"' in css
        assert 'data-theme="dark"' in css
        assert "#FAF9F6" in css or "#faf9f6" in css.lower()

    def test_explorer_html_contains_theme_toggle_and_data_theme_hooks(
        self,
    ) -> None:
        html_doc, _ = _render_sample_explorer_html()
        assert "data-theme" in html_doc
        assert "initThemeToggle" in html_doc
        assert "applyTheme" in html_doc
        assert "localStorage" in html_doc

    def test_workbench_index_html_contains_theme_toggle_and_loads_assets(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.text
        assert "/static/tokens.css" in html
        assert "/static/charts.js" in html
        assert "/static/css/" in html
        assert "/static/app.js" in html
        assert "theme" in html.lower()

    def test_charts_js_exports_apply_theme_and_init_theme_toggle(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/static/charts.js")
        assert resp.status_code == 200
        js = resp.text
        assert "applyTheme" in js
        assert "initThemeToggle" in js
        assert "data-theme" in js
        assert "localStorage" in js

    def test_tokens_css_preserves_editorial_palette_tokens(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/static/tokens.css")
        assert resp.status_code == 200
        lower_css = resp.text.lower()
        assert "#6d28d9" in lower_css or "--cf" in lower_css
        assert "#b45309" in lower_css or "--base" in lower_css
        assert "#0f766e" in lower_css or "--pos" in lower_css


# ---------------------------------------------------------------------------
# Area C: Live Counterfactual Parameter Sandbox (/api/simulate/preview)
# ---------------------------------------------------------------------------


class TestV040LiveSandbox:
    """Verify live counterfactual sandbox preview API and shock_tick support."""

    def test_simulate_preview_default_returns_valid_twin_world(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 10,
                "seed": 42,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        _assert_valid_simulation_payload(payload, expected_ticks=10)
        assert isinstance(payload["delta_polarization"], (int, float))
        assert isinstance(payload["delta_mean_opinion"], (int, float))

    def test_simulate_preview_accepts_shock_tick_parameter(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 12,
                "seed": 42,
                "shock_tick": 4,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        _assert_valid_simulation_payload(payload, expected_ticks=12)
        assert payload["intervention"]["target_tick"] == 4

    def test_simulate_preview_shock_tick_deterministic_replay(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        req_a = {
            "dataset_id": "climate_grid_forum",
            "topology": "echo_chamber",
            "ticks": 12,
            "seed": 77,
            "shock_tick": 2,
        }
        req_b = {**req_a, "shock_tick": 9}

        r1 = client.post("/api/simulate/preview", json=req_a)
        r2 = client.post("/api/simulate/preview", json=req_a)
        r3 = client.post("/api/simulate/preview", json=req_b)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 200

        p1, p2, p3 = r1.json(), r2.json(), r3.json()
        assert p1["delta_polarization"] == p2["delta_polarization"]
        assert (
            p1["counterfactual_trajectory"] == p2["counterfactual_trajectory"]
        )
        assert p1["intervention"]["target_tick"] == 2
        assert p3["intervention"]["target_tick"] == 9

    def test_simulate_preview_supports_duration_ticks_and_rewire_bridges(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 10,
                "seed": 42,
                "intervention_strategy": "bridge_tie_injection",
                "shock_tick": 3,
                "duration_ticks": 3,
                "rewire_bridges": 5,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        _assert_valid_simulation_payload(payload, expected_ticks=10)
        iv = payload["intervention"]
        assert iv["strategy"] == "bridge_tie_injection"
        assert iv["target_tick"] == 3
        assert iv["duration_ticks"] == 3
        assert iv["rewire_bridges"] == 5

    def test_simulate_preview_supports_custom_dynamics_model_and_topology(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "civic_housing_survey",
                "dynamics_model": "deffuant_weisbuch",
                "topology": "watts_strogatz",
                "ticks": 10,
                "seed": 19,
                "shock_tick": 5,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        _assert_valid_simulation_payload(
            payload, expected_ticks=10, expected_model="deffuant_weisbuch"
        )
        assert payload["topology"] == "watts_strogatz"
        assert payload["intervention"]["target_tick"] == 5


# ---------------------------------------------------------------------------
# Area D: IRR Adjudication Persistence, Deterministic Helper & HTTP API
# ---------------------------------------------------------------------------


class TestV040IrrAdjudication:
    """Verify AdjudicationDecision model, SQLite storage, helper, and API."""

    def test_adjudication_decision_model_defaults_and_validation(self) -> None:
        from agoraiq.models import AdjudicationDecision

        item = AdjudicationDecision(
            doc_id="doc_01",
            code_id="INST_TRUST",
            decision="custom",
            resolved_stance=-0.45,
            note="Manual consensus resolution",
        )
        assert item.doc_id == "doc_01"
        assert item.code_id == "INST_TRUST"
        assert item.decision == "custom"
        assert item.resolved_stance == -0.45
        assert item.note == "Manual consensus resolution"
        assert isinstance(item.updated_at, str) and len(item.updated_at) > 0

    def test_storage_upsert_and_list_adjudications_roundtrip(
        self,
        db_path: Path,
        workspace_dir: Path,
    ) -> None:
        from agoraiq.models import AdjudicationDecision
        from agoraiq.storage import ProvenanceStorage

        storage = ProvenanceStorage(db_path=db_path)
        run = storage.create_run(
            goal="IRR roundtrip",
            target_directory=str(workspace_dir),
        )
        saved = storage.upsert_adjudications(
            run.run_id,
            [
                AdjudicationDecision(
                    doc_id="doc_01",
                    code_id="SAFETY_RISK",
                    decision="accept_coder_a",
                    note="Coder A quote is tighter",
                ),
                {
                    "doc_id": "doc_02",
                    "code_id": "EQUITY_JUSTICE",
                    "decision": "custom",
                    "resolved_stance": 0.25,
                    "note": "Split stance",
                },
            ],
        )
        assert len(saved) == 2

        listed = storage.list_adjudications(run.run_id)
        assert len(listed) == 2
        by_key = {(x["doc_id"], x["code_id"]): x for x in listed}
        assert by_key[("doc_01", "SAFETY_RISK")]["decision"] == "accept_coder_a"
        assert by_key[("doc_02", "EQUITY_JUSTICE")]["resolved_stance"] == 0.25

    def test_storage_upsert_adjudications_updates_existing_key_in_place(
        self,
        db_path: Path,
        workspace_dir: Path,
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        storage = ProvenanceStorage(db_path=db_path)
        run = storage.create_run(
            goal="IRR upsert",
            target_directory=str(workspace_dir),
        )
        storage.upsert_adjudications(
            run.run_id,
            [
                {
                    "doc_id": "doc_01",
                    "code_id": "INST_TRUST",
                    "decision": "accept_coder_a",
                    "note": "Initial pass",
                }
            ],
        )
        storage.upsert_adjudications(
            run.run_id,
            [
                {
                    "doc_id": "doc_01",
                    "code_id": "INST_TRUST",
                    "decision": "accept_coder_b",
                    "note": "Revised after team review",
                }
            ],
        )
        listed = storage.list_adjudications(run.run_id)
        assert len(listed) == 1
        assert listed[0]["decision"] == "accept_coder_b"
        assert listed[0]["note"] == "Revised after team review"

    def test_apply_adjudications_accept_coder_a_and_coder_b(self) -> None:
        from agoraiq.codebook import apply_adjudications
        from agoraiq.models import CodingAnnotation

        ann_a = CodingAnnotation(
            doc_id="d1",
            coder_id="coder_a",
            code_id="C1",
            quote="alpha quote",
            start_char=0,
            end_char=11,
            stance=0.6,
            confidence=0.9,
            rationale="a",
        )
        ann_b = CodingAnnotation(
            doc_id="d1",
            coder_id="coder_b",
            code_id="C1",
            quote="beta quote",
            start_char=0,
            end_char=10,
            stance=-0.4,
            confidence=0.8,
            rationale="b",
        )
        original = [ann_a, ann_b]

        only_a = apply_adjudications(
            original,
            [{"doc_id": "d1", "code_id": "C1", "decision": "accept_coder_a"}],
        )
        assert [a.coder_id for a in only_a] == ["coder_a"]

        only_b = apply_adjudications(
            original,
            [{"doc_id": "d1", "code_id": "C1", "decision": "accept_coder_b"}],
        )
        assert [a.coder_id for a in only_b] == ["coder_b"]
        # Pure helper must not mutate original list
        assert len(original) == 2

    def test_apply_adjudications_accept_both_reject_and_custom_stance(
        self,
    ) -> None:
        from agoraiq.codebook import apply_adjudications
        from agoraiq.models import CodingAnnotation

        def _make(doc: str, coder: str, code: str, stance: float) -> Any:
            return CodingAnnotation(
                doc_id=doc,
                coder_id=coder,
                code_id=code,
                quote="sample text",
                start_char=0,
                end_char=11,
                stance=stance,
                confidence=0.85,
                rationale="r",
            )

        anns = [
            _make("d1", "coder_a", "C1", 0.5),
            _make("d1", "coder_b", "C1", -0.5),
            _make("d2", "coder_a", "C2", 0.7),
            _make("d2", "coder_b", "C2", 0.3),
            _make("d3", "coder_a", "C3", 0.8),
        ]
        resolved = apply_adjudications(
            anns,
            [
                {"doc_id": "d1", "code_id": "C1", "decision": "accept_both"},
                {"doc_id": "d2", "code_id": "C2", "decision": "reject"},
                {
                    "doc_id": "d3",
                    "code_id": "C3",
                    "decision": "custom",
                    "resolved_stance": -0.25,
                },
            ],
        )
        d1_items = [a for a in resolved if a.doc_id == "d1"]
        d2_items = [a for a in resolved if a.doc_id == "d2"]
        d3_items = [a for a in resolved if a.doc_id == "d3"]
        assert len(d1_items) == 2
        assert len(d2_items) == 0
        assert len(d3_items) >= 1
        assert all(abs(a.stance - (-0.25)) < 1e-6 for a in d3_items)

    def test_api_get_and_post_adjudications_persists_sqlite_and_json_file(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_id = run["run_id"]

        detail_resp = client.get(f"/api/runs/{run_id}")
        assert detail_resp.status_code == 200
        doc_id, code_id = _pick_target_pair(detail_resp.json())

        post_resp = client.post(
            f"/api/runs/{run_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                        "note": "Verified against transcript",
                    }
                ]
            },
        )
        assert post_resp.status_code in (200, 201), post_resp.text
        post_data = post_resp.json()
        assert post_data["run_id"] == run_id
        assert len(post_data["adjudications"]) == 1
        assert post_data["adjudications"][0]["decision"] == "accept_coder_a"

        get_resp = client.get(f"/api/runs/{run_id}/adjudications")
        assert get_resp.status_code == 200
        get_data = get_resp.json()
        assert len(get_data["adjudications"]) == 1
        assert get_data["adjudications"][0]["doc_id"] == doc_id

        adj_path = (
            Path(run["target_directory"])
            / "agoraiq_output"
            / "adjudications.json"
        )
        assert adj_path.exists(), f"Expected synced file at {adj_path}"
        disk_payload = json.loads(adj_path.read_text(encoding="utf-8"))
        assert isinstance(disk_payload, (list, dict))


# ---------------------------------------------------------------------------
# Area E: Immutable Re-Simulation & Additive Run Context
# ---------------------------------------------------------------------------


class TestV040ImmutableResimulation:
    """Verify linked child re-simulation, parent_run_id, and immutability."""

    def test_storage_create_run_persists_parent_run_id_and_lists_it(
        self,
        db_path: Path,
        workspace_dir: Path,
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        storage = ProvenanceStorage(db_path=db_path)
        parent = storage.create_run(
            goal="Parent study",
            target_directory=str(workspace_dir / "parent"),
        )
        child = storage.create_run(
            goal="Child resimulation",
            target_directory=str(workspace_dir / "child"),
            parent_run_id=parent.run_id,
        )
        assert parent.parent_run_id is None
        assert child.parent_run_id == parent.run_id

        fetched = storage.get_run(child.run_id)
        assert fetched is not None
        assert fetched.parent_run_id == parent.run_id

        listed = {r.run_id: r for r in storage.list_runs(limit=10)}
        assert listed[child.run_id].parent_run_id == parent.run_id

        artifacts = storage.get_run_artifacts(child.run_id)
        assert artifacts.get("parent_run_id") == parent.run_id

    def test_api_get_run_returns_additive_context_fields(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_id = run["run_id"]

        resp = client.get(f"/api/runs/{run_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert "parent_run_id" in data
        assert data["parent_run_id"] is None
        assert isinstance(data.get("corpus"), list) and len(data["corpus"]) > 0
        assert (
            isinstance(data.get("annotations"), list)
            and len(data["annotations"]) > 0
        )
        assert isinstance(data.get("graph"), dict)
        assert isinstance(data.get("agents"), list) and len(data["agents"]) > 0
        assert isinstance(data.get("adjudications"), list)

    def test_api_resimulate_creates_linked_child_run_with_adjudications(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client)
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
                        "resolved_stance": 0.9,
                        "note": "Shift stance for resimulation",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(
            f"/api/runs/{parent_id}/resimulate",
            json={},
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text
        resim = resim_resp.json()
        assert resim["parent_run_id"] == parent_id
        assert resim["new_run_id"] != parent_id
        assert resim["applied_adjudications"] >= 1
        assert isinstance(resim["simulation"], dict)

        child_resp = client.get(f"/api/runs/{resim['new_run_id']}")
        assert child_resp.status_code == 200
        assert child_resp.json()["parent_run_id"] == parent_id

    def test_api_resimulate_preserves_parent_run_immutability(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client)
        parent_id = parent["run_id"]
        parent_dir = Path(parent["target_directory"])
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_b",
                        "note": "Immutability test",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201)

        before_hashes = _snapshot_directory_hashes(parent_dir)
        before_parent = client.get(f"/api/runs/{parent_id}").json()

        resim_resp = client.post(
            f"/api/runs/{parent_id}/resimulate",
            json={"seed": 101, "ticks": 6},
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text

        after_hashes = _snapshot_directory_hashes(parent_dir)
        after_parent = client.get(f"/api/runs/{parent_id}").json()
        assert after_hashes == before_hashes
        assert (
            after_parent["delta_polarization"]
            == before_parent["delta_polarization"]
        )
        assert after_parent["updated_at"] == before_parent["updated_at"]
        assert (
            after_parent["target_directory"]
            == before_parent["target_directory"]
        )

    def test_api_resimulate_accepts_optional_simulation_overrides(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        parent = _seed_api_run(client, ticks=10, seed=42)
        parent_id = parent["run_id"]

        resim_resp = client.post(
            f"/api/runs/{parent_id}/resimulate",
            json={
                "dynamics_model": "friedkin_johnsen",
                "topology": "watts_strogatz",
                "ticks": 8,
                "seed": 99,
                "shock_tick": 3,
            },
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text
        sim = resim_resp.json()["simulation"]
        _assert_valid_simulation_payload(
            sim, expected_ticks=8, expected_model="friedkin_johnsen"
        )
        assert sim["topology"] == "watts_strogatz"
        assert sim["seed"] == 99
        assert sim["intervention"]["target_tick"] == 3


# ---------------------------------------------------------------------------
# Area F: 5-View Workbench UI & Zero-CDN / Zero-innerHTML Invariants
# ---------------------------------------------------------------------------


class TestV040WorkbenchUI:
    """Verify 5-view workbench layout, zero-CDN, zero-innerHTML, and lineage."""

    def test_workbench_html_exposes_five_views(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/")
        assert resp.status_code == 200
        tabs = re.findall(r'data-tab\s*=\s*["\']([^"\']+)["\']', resp.text)
        assert len(set(tabs)) >= 5, f"Expected >=5 views, found tabs: {tabs}"

    def test_workbench_html_zero_external_cdn_urls(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        index_resp = client.get("/")
        assert index_resp.status_code == 200
        assert_air_gapped_html(index_resp.text)
        for asset in ("/static/tokens.css", *workbench_sheet_paths(client)):
            css_resp = client.get(asset)
            assert css_resp.status_code == 200
            assert "http://" not in css_resp.text.lower()
            assert "https://" not in css_resp.text.lower()

    def test_zero_innerhtml_across_served_js_and_explorer_html(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        for asset in ("/static/charts.js", "/static/app.js"):
            resp = client.get(asset)
            assert resp.status_code == 200
            assert "innerHTML" not in resp.text, (
                f"Forbidden innerHTML found in {asset}"
            )
        html_doc, _ = _render_sample_explorer_html()
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        assert "innerHTML" not in scripts[0]

    def test_workbench_health_and_runs_list_include_lineage(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        import agoraiq

        client = web_client_factory()
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["version"] == agoraiq.__version__

        _seed_api_run(client)
        runs_resp = client.get("/api/runs")
        assert runs_resp.status_code == 200
        runs = runs_resp.json()
        assert len(runs) >= 1
        assert "parent_run_id" in runs[0]

    def test_explorer_html_preserves_embedded_agora_data_json(self) -> None:
        import agoraiq

        html_doc, _ = _render_sample_explorer_html()
        embedded = extract_embedded_json(html_doc)
        for key in ("corpus", "annotations", "irr", "graph", "agents", "sim"):
            assert key in embedded, f"Missing embedded key {key}"
        assert embedded.get("version") == agoraiq.__version__
