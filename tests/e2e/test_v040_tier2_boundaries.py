"""Tier 2 E2E Tests for AgoraIQ v0.4.0 — Boundaries, Security & Migrations.

Covers 27 boundary, negative, security, and compatibility tests:
- Adjudication schema & validation boundaries (422 / exact bounds / empty batch)
- Unknown run 404 & missing source artifacts
- Symlink escape & symlink loop containment (403 via ``_resolve_no_loop``)
- XSS neutralization & air-gapped invariants
- Adjudication & minimal-corpus edge cases
- Pre-v0.4.0 SQLite DB migration & ``shock_tick`` / resimulate boundaries

All ``agoraiq.*`` imports are kept lazy inside test methods/helpers so
``pytest --collect-only`` always succeeds cleanly during parallel development.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.css_helpers import workbench_sheet_paths
from tests.e2e.helpers import (
    XSS_IMG_PAYLOAD,
    XSS_SCRIPT_BREAKOUT,
    assert_air_gapped_html,
    assert_valid_simulation_result,
    build_polarized_corpus_records,
    create_v020_sqlite_db,
    write_structured_csv,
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
    annotations = run_detail.get("annotations") or []
    assert annotations, "Expected non-empty annotations in run detail"
    first = annotations[0]
    return str(first["doc_id"]), str(first["code_id"])


def _create_v030_sqlite_db(
    db_path: Path,
    run_id: str = "run_v030_legacy",
) -> None:
    """Create a pre-v0.4.0 (v0.3.0) SQLite DB without parent_run_id/adj."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workflow_runs (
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
            CREATE TABLE IF NOT EXISTS step_executions (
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
                executed_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES workflow_runs(run_id)
            );
            CREATE TABLE IF NOT EXISTS experiment_runs (
                experiment_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                target_directory TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO workflow_runs (
                run_id, goal, target_directory, topology, seed, status,
                cohens_kappa, delta_polarization, irr_json, simulation_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                "Legacy v0.3.0 study",
                "/tmp/legacy_v030_workspace",
                "echo_chamber",
                42,
                "COMPLETED",
                0.78,
                -0.08,
                None,
                None,
                "2026-11-01T00:00:00+00:00",
                "2026-11-01T00:01:00+00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 1. Adjudication Schema & Validation Boundaries (7 tests)
# ---------------------------------------------------------------------------


class TestV040AdjudicationValidationBoundaries:
    """Validate Pydantic v2 constraints on POST /api/runs/{id}/adjudications."""

    def test_post_adjudications_invalid_decision_enum_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "invalid_choice",
                    }
                ]
            },
        )
        assert resp.status_code == 422

    def test_post_adjudications_stance_below_minus_one_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "custom",
                        "resolved_stance": -1.5,
                    }
                ]
            },
        )
        assert resp.status_code == 422

    def test_post_adjudications_stance_above_plus_one_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "custom",
                        "resolved_stance": 1.5,
                    }
                ]
            },
        )
        assert resp.status_code == 422

    def test_post_adjudications_stance_exact_bounds_accepted(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "custom",
                        "resolved_stance": -1.0,
                    },
                    {
                        "doc_id": "doc_02",
                        "code_id": "SAFETY_RISK",
                        "decision": "custom",
                        "resolved_stance": 1.0,
                    },
                ]
            },
        )
        assert resp.status_code in (200, 201), resp.text
        items = resp.json()["adjudications"]
        stances = {x["doc_id"]: x["resolved_stance"] for x in items}
        assert stances["doc_01"] == -1.0
        assert stances["doc_02"] == 1.0

    def test_post_adjudications_empty_doc_id_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "",
                        "code_id": "INST_TRUST",
                        "decision": "accept_coder_a",
                    }
                ]
            },
        )
        assert resp.status_code == 422

    def test_post_adjudications_empty_code_id_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "",
                        "decision": "accept_coder_a",
                    }
                ]
            },
        )
        assert resp.status_code == 422

    def test_post_adjudications_empty_batch_accepted(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={"adjudications": []},
        )
        assert resp.status_code in (200, 201), resp.text
        assert resp.json()["adjudications"] == []


# ---------------------------------------------------------------------------
# 2. Unknown Run 404 & Missing Source Artifacts (4 tests)
# ---------------------------------------------------------------------------


class TestV040UnknownRunAndMissingArtifacts:
    """Verify clean 404/400 responses on nonexistent runs or missing files."""

    def test_get_adjudications_unknown_run_returns_404(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.get("/api/runs/nonexistent_run_xyz/adjudications")
        assert resp.status_code == 404

    def test_post_adjudications_unknown_run_returns_404(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/runs/nonexistent_run_xyz/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "accept_coder_a",
                    }
                ]
            },
        )
        assert resp.status_code == 404

    def test_post_resimulate_unknown_run_returns_404(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        resp = client.post("/api/runs/nonexistent_run_xyz/resimulate", json={})
        assert resp.status_code == 404

    def test_post_resimulate_missing_source_artifacts_returns_4xx(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
        db_path: Path,
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        empty_dir = workspace_dir / "orphan_run_dir"
        empty_dir.mkdir(parents=True, exist_ok=True)
        storage = ProvenanceStorage(db_path=db_path)
        orphan = storage.create_run(
            goal="Orphan run without artifacts",
            target_directory=str(empty_dir),
        )
        client = web_client_factory()
        resp = client.post(f"/api/runs/{orphan.run_id}/resimulate", json={})
        assert resp.status_code in (400, 404), resp.text


# ---------------------------------------------------------------------------
# 3. Symlink Escape & Symlink Loop Containment (403) (5 tests)
# ---------------------------------------------------------------------------


class TestV040SymlinkContainment:
    """Verify strict _resolve_no_loop path-traversal & loop blocking (403)."""

    def test_post_adjudications_escaping_output_dir_symlink_returns_403(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        out_dir = Path(run["target_directory"]) / "agoraiq_output"
        shutil.rmtree(out_dir)

        outside = tmp_path / "outside_escape_dir"
        outside.mkdir(parents=True, exist_ok=True)
        out_dir.symlink_to(outside)

        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "accept_coder_a",
                    }
                ]
            },
        )
        assert resp.status_code == 403, resp.text
        assert not (outside / "adjudications.json").exists()

    def test_post_adjudications_escaping_json_file_symlink_returns_403(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        out_dir = Path(run["target_directory"]) / "agoraiq_output"
        outside_file = tmp_path / "outside_secret.json"
        outside_file.write_text('{"secret": true}', encoding="utf-8")

        adj_link = out_dir / "adjudications.json"
        if adj_link.exists() or adj_link.is_symlink():
            adj_link.unlink()
        adj_link.symlink_to(outside_file)

        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "accept_coder_b",
                    }
                ]
            },
        )
        assert resp.status_code == 403, resp.text
        assert outside_file.read_text(encoding="utf-8") == '{"secret": true}'

    def test_post_adjudications_symlink_loop_returns_403(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_dir = Path(run["target_directory"])
        out_dir = run_dir / "agoraiq_output"
        shutil.rmtree(out_dir)

        loop_b = run_dir / "loop_b"
        out_dir.symlink_to(loop_b)
        loop_b.symlink_to(out_dir)

        resp = client.post(
            f"/api/runs/{run['run_id']}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_01",
                        "code_id": "INST_TRUST",
                        "decision": "reject",
                    }
                ]
            },
        )
        assert resp.status_code == 403, resp.text

    def test_post_resimulate_escaping_symlink_returns_403(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        out_dir = Path(run["target_directory"]) / "agoraiq_output"
        shutil.rmtree(out_dir)

        outside = tmp_path / "outside_resim_dir"
        outside.mkdir(parents=True, exist_ok=True)
        out_dir.symlink_to(outside)

        resp = client.post(f"/api/runs/{run['run_id']}/resimulate", json={})
        assert resp.status_code == 403, resp.text

    def test_post_resimulate_symlink_loop_returns_403(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_dir = Path(run["target_directory"])
        out_dir = run_dir / "agoraiq_output"
        shutil.rmtree(out_dir)

        out_dir.symlink_to(out_dir)

        resp = client.post(f"/api/runs/{run['run_id']}/resimulate", json={})
        assert resp.status_code == 403, resp.text


# ---------------------------------------------------------------------------
# 4. XSS Neutralization & Air-Gapped Invariants (3 tests)
# ---------------------------------------------------------------------------


class TestV040XssAndAirGapBoundaries:
    """Verify XSS breakout neutralization, Cache-Control, and zero-CDN rules."""

    def test_xss_payloads_in_adjudication_notes_safely_serialized(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_id = run["run_id"]
        detail = client.get(f"/api/runs/{run_id}").json()
        doc_id, code_id = _pick_target_pair(detail)

        note_payload = f"{XSS_SCRIPT_BREAKOUT} {XSS_IMG_PAYLOAD}"
        adj_resp = client.post(
            f"/api/runs/{run_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                        "note": note_payload,
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{run_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        html_resp = client.get(f"/api/runs/{child_id}/export/html")
        assert html_resp.status_code == 200
        html_doc = html_resp.text
        assert XSS_SCRIPT_BREAKOUT not in html_doc
        assert XSS_IMG_PAYLOAD not in html_doc
        assert_air_gapped_html(html_doc)

    def test_xss_payloads_in_corpus_quotes_escaped_in_explorer_html(
        self,
        tmp_path: Path,
    ) -> None:
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.report_html import render_observatory_html
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = build_polarized_corpus_records()
        records[0]["sanitized_text"] = (
            f"{records[0]['sanitized_text']} {XSS_SCRIPT_BREAKOUT} "
            f"{XSS_IMG_PAYLOAD}"
        )
        annotations, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(annotations)
        agents = compile_grounded_agents(
            records, annotations, min_agents=6, seed=42
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=5,
            seed=42,
            force_offline=True,
            dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
        )
        html_doc = render_observatory_html(
            records, annotations, irr, graph, agents, sim
        )
        assert XSS_SCRIPT_BREAKOUT not in html_doc
        assert XSS_IMG_PAYLOAD not in html_doc
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1

        node_bin = shutil.which("node")
        if node_bin:
            js_file = tmp_path / "xss_explorer.js"
            js_file.write_text(scripts[0], encoding="utf-8")
            proc = subprocess.run(
                [node_bin, "--check", str(js_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr

    def test_static_assets_no_store_and_zero_external_urls_or_innerhtml(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        for path in (
            "/static/tokens.css",
            *workbench_sheet_paths(client),
            "/static/charts.js",
            "/static/app.js",
        ):
            resp = client.get(path)
            assert resp.status_code == 200, f"Failed GET {path}"
            assert "no-store" in resp.headers.get("cache-control", "").lower()
            assert "https://" not in resp.text.lower()
            if path.endswith(".js"):
                assert "innerHTML" not in resp.text
                http_urls = re.findall(r"http://[^\s'\"<>]+", resp.text)
                for url in http_urls:
                    assert url == "http://www.w3.org/2000/svg"
            else:
                assert "http://" not in resp.text.lower()


# ---------------------------------------------------------------------------
# 5. Adjudication & Minimal Corpus Edge Cases (4 tests)
# ---------------------------------------------------------------------------


class TestV040AdjudicationAndCorpusEdges:
    """Test edge cases in apply_adjudications and minimal 1-document runs."""

    def test_apply_adjudications_all_rejected_returns_empty_without_mutation(
        self,
    ) -> None:
        from agoraiq.codebook import apply_adjudications
        from agoraiq.models import CodingAnnotation

        anns = [
            CodingAnnotation(
                doc_id="d1",
                coder_id="coder_a",
                code_id="C1",
                quote="quote one",
                start_char=0,
                end_char=9,
                stance=0.4,
                confidence=0.8,
                rationale="r1",
            ),
            CodingAnnotation(
                doc_id="d1",
                coder_id="coder_b",
                code_id="C1",
                quote="quote two",
                start_char=0,
                end_char=9,
                stance=-0.3,
                confidence=0.7,
                rationale="r2",
            ),
        ]
        result = apply_adjudications(
            anns,
            [{"doc_id": "d1", "code_id": "C1", "decision": "reject"}],
        )
        assert result == []
        assert len(anns) == 2

    def test_apply_adjudications_unknown_key_ignored_cleanly(self) -> None:
        from agoraiq.codebook import apply_adjudications
        from agoraiq.models import CodingAnnotation

        anns = [
            CodingAnnotation(
                doc_id="d1",
                coder_id="coder_a",
                code_id="C1",
                quote="keep me",
                start_char=0,
                end_char=7,
                stance=0.5,
                confidence=0.9,
                rationale="r",
            )
        ]
        result = apply_adjudications(
            anns,
            [
                {
                    "doc_id": "unknown_doc",
                    "code_id": "NOPE",
                    "decision": "reject",
                }
            ],
        )
        assert len(result) == 1
        assert result[0].doc_id == "d1"

    def test_apply_adjudications_custom_none_stance_preserves_annotation(
        self,
    ) -> None:
        from agoraiq.codebook import apply_adjudications
        from agoraiq.models import CodingAnnotation

        anns = [
            CodingAnnotation(
                doc_id="d1",
                coder_id="coder_a",
                code_id="C1",
                quote="preserve stance",
                start_char=0,
                end_char=15,
                stance=0.65,
                confidence=0.9,
                rationale="r",
            )
        ]
        result = apply_adjudications(
            anns,
            [
                {
                    "doc_id": "d1",
                    "code_id": "C1",
                    "decision": "custom",
                    "resolved_stance": None,
                }
            ],
        )
        assert len(result) >= 1
        assert abs(result[0].stance - 0.65) < 1e-6

    def test_minimal_single_document_corpus_adjudicate_and_resimulate(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
    ) -> None:
        corpus_dir = workspace_dir / "single_doc_corpus"
        write_structured_csv(
            corpus_dir,
            "single.csv",
            [
                {
                    "doc_id": "doc_single_1",
                    "text": (
                        "Public trust and transparent governance require "
                        "independent safety oversight and fair equity audits "
                        "for municipal AI systems."
                    ),
                }
            ],
        )
        client = web_client_factory()
        run_resp = client.post(
            "/api/runs",
            json={
                "target_directory": str(corpus_dir),
                "topology": "echo_chamber",
                "ticks": 5,
                "seed": 42,
            },
        )
        assert run_resp.status_code == 200, run_resp.text
        run_id = run_resp.json()["run_id"]
        detail = client.get(f"/api/runs/{run_id}").json()

        annotations = detail.get("annotations") or []
        if annotations:
            doc_id = str(annotations[0]["doc_id"])
            code_id = str(annotations[0]["code_id"])
            adj_resp = client.post(
                f"/api/runs/{run_id}/adjudications",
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

        resim_resp = client.post(
            f"/api/runs/{run_id}/resimulate",
            json={"ticks": 5, "seed": 42},
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text
        assert resim_resp.json()["parent_run_id"] == run_id


# ---------------------------------------------------------------------------
# 6. Pre-v0.4.0 SQLite Migration & shock_tick / Resimulate Boundaries (4 tests)
# ---------------------------------------------------------------------------


class TestV040MigrationAndShockTickBoundaries:
    """Verify idempotent legacy DB upgrades and simulation parameter bounds."""

    def test_pre_v040_sqlite_migration_idempotent_and_preserves_legacy_rows(
        self,
        tmp_path: Path,
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        # Test both v0.2.0 and v0.3.0 legacy schemas
        db_v020 = tmp_path / "legacy_v020.db"
        create_v020_sqlite_db(db_v020, run_id="run_v020_001")
        s1 = ProvenanceStorage(db_path=db_v020)
        s1_again = ProvenanceStorage(db_path=db_v020)
        rec_v020 = s1_again.get_run("run_v020_001")
        assert rec_v020 is not None
        assert rec_v020.parent_run_id is None
        assert s1.list_adjudications("run_v020_001") == []

        db_v030 = tmp_path / "legacy_v030.db"
        _create_v030_sqlite_db(db_v030, run_id="run_v030_001")
        s2 = ProvenanceStorage(db_path=db_v030)
        s2_again = ProvenanceStorage(db_path=db_v030)
        rec_v030 = s2_again.get_run("run_v030_001")
        assert rec_v030 is not None
        assert rec_v030.parent_run_id is None
        assert s2.list_adjudications("run_v030_001") == []

    @pytest.mark.parametrize("bad_shock_tick", [0, -3])
    def test_simulate_preview_shock_tick_zero_or_negative_returns_422(
        self,
        web_client_factory: Callable[..., Any],
        bad_shock_tick: int,
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "ticks": 10,
                "seed": 42,
                "shock_tick": bad_shock_tick,
            },
        )
        assert resp.status_code == 422

    @pytest.mark.parametrize("edge_shock_tick", [5, 20])
    def test_simulate_preview_shock_tick_at_or_beyond_ticks_no_500(
        self,
        web_client_factory: Callable[..., Any],
        edge_shock_tick: int,
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "ticks": 5,
                "seed": 42,
                "shock_tick": edge_shock_tick,
            },
        )
        assert resp.status_code in (200, 400, 422), resp.text
        if resp.status_code == 200:
            _assert_valid_simulation_payload(resp.json(), expected_ticks=5)

    def test_resimulate_invalid_dynamics_or_zero_ticks_returns_422(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        run = _seed_api_run(client)
        run_id = run["run_id"]

        bad_dyn = client.post(
            f"/api/runs/{run_id}/resimulate",
            json={"dynamics_model": "nonexistent_dynamics"},
        )
        assert bad_dyn.status_code == 422

        bad_ticks = client.post(
            f"/api/runs/{run_id}/resimulate",
            json={"ticks": 0},
        )
        assert bad_ticks.status_code == 422
