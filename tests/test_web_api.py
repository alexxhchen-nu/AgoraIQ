"""Tests for the local FastAPI Web Workbench API, SPA, and security guards."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from agoraiq import __version__
from agoraiq.cli import app as cli_app
from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import _safe_csv_cell, create_app

_EXTERNAL_URL_RE = (
    re.compile(r'src\s*=\s*["\']?(?:https?:)?//', re.IGNORECASE),
    re.compile(r'href\s*=\s*["\']?(?:https?:)?//', re.IGNORECASE),
    re.compile(r'url\(\s*["\']?(?:https?:)?//', re.IGNORECASE),
    re.compile(r'@import\s+["\']?(?:https?:)?//', re.IGNORECASE),
)


def _assert_air_gapped(html: str) -> None:
    """Assert HTML has a DOCTYPE and zero external CDN/URL references."""
    assert "<!doctype html>" in html.lower()
    for pat in _EXTERNAL_URL_RE:
        assert pat.search(html) is None, f"External URL matched: {pat.pattern}"


def _make_client(tmp_path: Path) -> tuple[TestClient, ProvenanceStorage, Path]:
    """Create an isolated TestClient, SQLite storage, and workspace root."""
    db_path = tmp_path / "web_prov.db"
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    storage = ProvenanceStorage(db_path=db_path)
    app = create_app(storage=storage, workspace_root=workspace)
    return TestClient(app), storage, workspace


def test_health_and_zero_cdn_static_spa(tmp_path: Path) -> None:
    """GET /, /static/*, and /api/health serve zero-CDN SPA and metadata."""
    client, _, workspace = _make_client(tmp_path)

    resp_root = client.get("/")
    assert resp_root.status_code == 200
    _assert_air_gapped(resp_root.text)
    assert "/static/styles.css" in resp_root.text
    assert "/static/app.js" in resp_root.text

    resp_css = client.get("/static/styles.css")
    assert resp_css.status_code == 200
    assert "--bg: #141210" in resp_css.text
    for pat in _EXTERNAL_URL_RE:
        assert pat.search(resp_css.text) is None

    resp_js = client.get("/static/app.js")
    assert resp_js.status_code == 200
    assert "apiJson" in resp_js.text

    resp_health = client.get("/api/health")
    assert resp_health.status_code == 200
    data = resp_health.json()
    assert data["version"] == __version__
    assert data["offline_default"] is True
    assert isinstance(data["has_llm_key"], bool)
    assert data["workspace"] == str(workspace.resolve())


def test_datasets_list_ingest_and_path_traversal_guard(tmp_path: Path) -> None:
    """Datasets API lists built-ins, ingests safe dirs, blocks traversal."""
    client, _, workspace = _make_client(tmp_path)

    resp_list = client.get("/api/datasets")
    assert resp_list.status_code == 200
    datasets = resp_list.json()
    ids = {d["dataset_id"] for d in datasets}
    assert {
        "municipal_ai_hearings",
        "climate_grid_forum",
        "civic_housing_survey",
    }.issubset(ids)
    assert all(d["document_count"] >= 12 for d in datasets)

    # Built-in dataset ingest
    resp_bi = client.post(
        "/api/datasets/ingest", json={"dataset_id": "municipal_ai_hearings"}
    )
    assert resp_bi.status_code == 200
    body_bi = resp_bi.json()
    assert body_bi["doc_count"] >= 12
    assert body_bi["dataset_id"] == "municipal_ai_hearings"

    # Safe local directory ingest inside workspace
    local_dir = workspace / "local_corpus"
    local_dir.mkdir()
    (local_dir / "note.txt").write_text(
        "Email test@example.org reports strong institutional trust.",
        encoding="utf-8",
    )
    resp_local = client.post(
        "/api/datasets/ingest", json={"target_directory": "local_corpus"}
    )
    assert resp_local.status_code == 200
    assert resp_local.json()["doc_count"] == 1
    assert resp_local.json()["total_redactions"] >= 1

    # Custom CSV column overrides on ingest
    custom_dir = workspace / "custom_cols"
    custom_dir.mkdir()
    (custom_dir / "comments.csv").write_text(
        "uid,author,cohort,comment\n"
        "u1,Alex,north,Public oversight builds trust.\n",
        encoding="utf-8",
    )
    resp_cols = client.post(
        "/api/datasets/ingest",
        json={
            "target_directory": "custom_cols",
            "text_column": "comment",
            "speaker_column": "author",
            "group_column": "cohort",
            "id_column": "uid",
        },
    )
    assert resp_cols.status_code == 200
    assert resp_cols.json()["doc_count"] == 1
    assert resp_cols.json()["sample_doc_ids"] == ["u1"]

    # Opt-in IRB name warnings (warn-only; no rewrite)
    names_dir = workspace / "name_warn_corpus"
    names_dir.mkdir()
    (names_dir / "hearing.txt").write_text(
        "Jordan Lee supports zoning. Email keep@example.com.\n",
        encoding="utf-8",
    )
    resp_warn = client.post(
        "/api/datasets/ingest",
        json={"target_directory": "name_warn_corpus", "warn_names": True},
    )
    assert resp_warn.status_code == 200
    body_warn = resp_warn.json()
    assert body_warn["irb_warnings"]["person_name_like"] >= 1
    assert "Jordan Lee" in body_warn["irb_warnings"]["samples"]
    assert body_warn["irb_warnings"]["by_doc"]
    resp_default = client.post(
        "/api/datasets/ingest",
        json={"target_directory": "name_warn_corpus"},
    )
    assert resp_default.status_code == 200
    assert resp_default.json().get("irb_warnings") is None

    resp_redact = client.post(
        "/api/datasets/ingest",
        json={
            "target_directory": "name_warn_corpus",
            "redact_names": True,
        },
    )
    assert resp_redact.status_code == 200
    body_redact = resp_redact.json()
    assert body_redact["redaction_counts"].get("name", 0) >= 1
    assert body_redact.get("irb_warnings") is None
    assert body_redact.get("ocr_fallback") is None

    # Path traversal rejected
    resp_trav = client.post(
        "/api/datasets/ingest", json={"target_directory": "../../etc/passwd"}
    )
    assert resp_trav.status_code in {400, 403, 422}

    # Unknown dataset / missing params rejected
    assert (
        client.post(
            "/api/datasets/ingest", json={"dataset_id": "unknown_xyz"}
        ).status_code
        == 400
    )
    assert client.post("/api/datasets/ingest", json={}).status_code == 400


def test_runs_lifecycle_exports_and_error_codes(tmp_path: Path) -> None:
    """POST/GET /api/runs and /export/{fmt} work and guard errors/traversal."""
    client, storage, _ = _make_client(tmp_path)

    # Path traversal rejected on /api/runs
    resp_trav = client.post(
        "/api/runs",
        json={"goal": "Escape test", "target_directory": "../../../etc"},
    )
    assert resp_trav.status_code in {400, 403, 422}

    # Nonexistent run -> 404
    assert client.get("/api/runs/run_missing_999").status_code == 404
    assert (
        client.get("/api/runs/run_missing_999/export/json").status_code == 404
    )

    # Valid run with v0.3.0 dynamics + intervention
    resp_create = client.post(
        "/api/runs",
        json={
            "goal": "Test web run",
            "dataset_id": "municipal_ai_hearings",
            "topology": "echo_chamber",
            "dynamics_model": "deffuant_weisbuch",
            "intervention_strategy": "bridge_tie_injection",
            "ticks": 6,
            "seed": 42,
            "offline": True,
        },
    )
    assert resp_create.status_code == 200, resp_create.text
    created = resp_create.json()
    run_id = created["run_id"]
    assert run_id
    assert created["simulation"]["dynamics_model"] == "deffuant_weisbuch"

    # List & detail
    runs = client.get("/api/runs").json()
    assert any(r["run_id"] == run_id for r in runs)
    detail = client.get(f"/api/runs/{run_id}").json()
    assert detail["run_id"] == run_id
    assert detail["irr"] is not None
    assert detail["simulation"] is not None

    # Exports: json, csv, html, markdown, and invalid format
    exp_json = client.get(f"/api/runs/{run_id}/export/json")
    assert exp_json.status_code == 200
    assert exp_json.json()["run_id"] == run_id

    exp_csv = client.get(f"/api/runs/{run_id}/export/csv")
    assert exp_csv.status_code == 200
    assert "polarization_index" in exp_csv.text

    exp_html = client.get(f"/api/runs/{run_id}/export/html")
    assert exp_html.status_code == 200
    _assert_air_gapped(exp_html.text)

    exp_md = client.get(f"/api/runs/{run_id}/export/markdown")
    assert exp_md.status_code == 200
    assert "Cohen's Kappa" in exp_md.text

    exp_bad = client.get(f"/api/runs/{run_id}/export/exe")
    assert exp_bad.status_code == 400

    # Safe CSV formula guard check
    assert _safe_csv_cell("=CMD()") == "'=CMD()"
    assert _safe_csv_cell(0.123) == "0.123"
    assert len(storage.list_runs()) == 1


def test_run_warn_names_surfaces_irb_panel_artifacts(tmp_path: Path) -> None:
    """warn_names run writes meta/candidates and exposes download + flags."""
    client, _, workspace = _make_client(tmp_path)
    names_dir = workspace / "irb_surface_corpus"
    names_dir.mkdir()
    (names_dir / "hearing.txt").write_text(
        "Jordan Lee and Dr. Ada Lovelace discussed zoning.\n",
        encoding="utf-8",
    )

    missing = client.get(
        "/api/runs/run_missing_999/artifacts/irb_name_candidates"
    )
    assert missing.status_code == 404

    resp = client.post(
        "/api/runs",
        json={
            "goal": "IRB surface check",
            "target_directory": "irb_surface_corpus",
            "ticks": 4,
            "seed": 3,
            "offline": True,
            "warn_names": True,
            "redact_names": True,
        },
    )
    assert resp.status_code == 200, resp.text
    created = resp.json()
    run_id = created["run_id"]
    assert created.get("irb_warnings", {}).get("person_name_like", 0) >= 1
    assert "Jordan Lee" in created["irb_warnings"]["samples"]
    assert created.get("irb_flags", {}).get("warn_names") is True
    assert created.get("irb_flags", {}).get("redact_names") is True
    assert created.get("irb_flags", {}).get("has_candidates") is True

    detail = client.get(f"/api/runs/{run_id}").json()
    assert detail["irb_warnings"]["person_name_like"] >= 1
    assert detail["irb_ingest_meta"]["redact_names"] is True

    listed = client.get("/api/runs").json()
    row = next(r for r in listed if r["run_id"] == run_id)
    assert row["irb_flags"]["warn_names"] is True
    assert row["irb_flags"]["name_hits"] >= 1

    cand = client.get(f"/api/runs/{run_id}/artifacts/irb_name_candidates")
    assert cand.status_code == 200
    assert "irb_name_candidates.jsonl" in cand.headers.get(
        "content-disposition", ""
    )
    lines = [
        json.loads(line)
        for line in cand.text.splitlines()
        if line.strip()
    ]
    assert lines
    assert any(row["sample"] == "Jordan Lee" for row in lines)

    meta_files = list(
        (names_dir / "agoraiq_output").glob("irb_ingest_meta*.json")
    )
    assert meta_files


def test_simulate_preview_and_compare_dual_modes(tmp_path: Path) -> None:
    """Preview and compare endpoints support both branch and run_ids modes."""
    client, _, _ = _make_client(tmp_path)

    # Preview with top-level intervention_strategy
    resp_prev = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "climate_grid_forum",
            "topology": "watts_strogatz",
            "dynamics_model": "friedkin_johnsen",
            "intervention_strategy": "hub_inoculation",
            "ticks": 6,
            "seed": 7,
        },
    )
    assert resp_prev.status_code == 200
    sim = resp_prev.json()
    assert len(sim["baseline_trajectory"]) == 7
    assert sim["dynamics_model"] == "friedkin_johnsen"
    assert sim["intervention"]["strategy"] == "hub_inoculation"

    # Preview with nested intervention dict
    resp_nested = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "climate_grid_forum",
            "ticks": 5,
            "intervention": {
                "strategy": "norm_broadcast",
                "duration_ticks": 2,
                "rewire_bridges": 4,
            },
        },
    )
    assert resp_nested.status_code == 200
    assert resp_nested.json()["intervention"]["strategy"] == "norm_broadcast"

    # Invalid dynamics or ticks <= 0 -> 422
    assert (
        client.post(
            "/api/simulate/preview",
            json={"dynamics_model": "not_a_model", "ticks": 5},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/simulate/preview",
            json={"ticks": 0},
        ).status_code
        == 422
    )

    # Branch comparison mode
    resp_cmp = client.post(
        "/api/compare",
        json={
            "dataset_id": "civic_housing_survey",
            "ticks": 6,
            "seed": 42,
            "left": {"dynamics_model": "hegselmann_krause"},
            "right": {
                "dynamics_model": "backfire_polarization",
                "intervention_strategy": "bridge_tie_injection",
            },
        },
    )
    assert resp_cmp.status_code == 200
    cmp_data = resp_cmp.json()
    assert cmp_data["mode"] == "branches"
    assert cmp_data["left"]["dynamics_model"] == "hegselmann_krause"
    assert cmp_data["right"]["dynamics_model"] == "backfire_polarization"
    assert "delta_polarization_diff" in cmp_data

    # Stored run_ids comparison mode
    r1 = client.post(
        "/api/runs",
        json={
            "goal": "Run A",
            "dataset_id": "municipal_ai_hearings",
            "ticks": 4,
        },
    ).json()["run_id"]
    r2 = client.post(
        "/api/runs",
        json={
            "goal": "Run B",
            "dataset_id": "municipal_ai_hearings",
            "dynamics_model": "deffuant_weisbuch",
            "ticks": 4,
        },
    ).json()["run_id"]
    resp_cmp_runs = client.post("/api/compare", json={"run_ids": [r1, r2]})
    assert resp_cmp_runs.status_code == 200
    assert resp_cmp_runs.json()["mode"] == "runs"
    assert len(resp_cmp_runs.json()["runs"]) == 2

    # Error cases for run_ids compare
    assert (
        client.post("/api/compare", json={"run_ids": [r1]}).status_code == 422
    )
    assert (
        client.post(
            "/api/compare", json={"run_ids": [r1, "missing_id"]}
        ).status_code
        == 404
    )


def test_ablation_eval_persistence_and_cli_export_interop(
    tmp_path: Path, monkeypatch
) -> None:
    """POST /api/ablation & /api/eval persist to SQLite; CLI runs export."""
    client, storage, workspace = _make_client(tmp_path)

    resp_eval = client.post(
        "/api/eval",
        json={"dataset_id": "municipal_ai_hearings", "offline": True},
    )
    assert resp_eval.status_code == 200
    ev = resp_eval.json()
    assert 0.0 <= ev["macro_f1"] <= 1.0
    assert ev["num_docs"] >= 12

    resp_abl = client.post(
        "/api/ablation",
        json={
            "dataset_id": "municipal_ai_hearings",
            "seeds": [42, 43],
            "topologies": ["echo_chamber"],
            "dynamics_models": ["hegselmann_krause"],
            "intervention_strategies": ["framing_shock"],
            "include_ungrounded_baseline": True,
            "ticks": 5,
        },
    )
    assert resp_abl.status_code == 200
    abl = resp_abl.json()
    assert abl["total_runs"] == 4
    assert len(abl["cells"]) == 2

    exps = storage.list_experiments()
    kinds = {e["kind"] for e in exps}
    assert {"evaluation", "ablation"}.issubset(kinds)

    # Interop: create run via CLI `agora demo` and export via Web API
    monkeypatch.setenv("AGORAIQ_DB_PATH", str(storage.db_path))
    demo_dir = workspace / "cli_demo"
    res = CliRunner().invoke(
        cli_app,
        ["demo", "--dir", str(demo_dir), "--ticks", "5", "--yes", "--offline"],
    )
    assert res.exit_code == 0, res.stdout
    cli_run_id = storage.list_runs(limit=1)[0].run_id
    exp_cli_html = client.get(f"/api/runs/{cli_run_id}/export/html")
    assert exp_cli_html.status_code == 200
    _assert_air_gapped(exp_cli_html.text)


def test_cli_serve_localhost_security_guard(tmp_path: Path) -> None:
    """agora serve refuses non-localhost without --allow-remote."""
    runner = CliRunner()
    res_refused = runner.invoke(
        cli_app, ["serve", "--host", "0.0.0.0", "--dir", str(tmp_path)]
    )
    assert res_refused.exit_code != 0
    assert "Refusing" in res_refused.stdout

    with patch("uvicorn.run") as mock_uvicorn:
        res_ok = runner.invoke(
            cli_app,
            [
                "serve",
                "--host",
                "0.0.0.0",
                "--port",
                "9123",
                "--dir",
                str(tmp_path),
                "--allow-remote",
            ],
        )
        assert res_ok.exit_code == 0, res_ok.stdout
        mock_uvicorn.assert_called_once()
        _, kwargs = mock_uvicorn.call_args
        assert kwargs["host"] == "0.0.0.0"
        assert kwargs["port"] == 9123

    # Verify JSON export fallback when target_dir is cleaned up
    client, storage, _ = _make_client(tmp_path)
    run = storage.create_run("Empty run", str(tmp_path / "gone"))
    assert client.get(f"/api/runs/{run.run_id}/export/csv").status_code == 200
    assert (
        client.get(f"/api/runs/{run.run_id}/export/markdown").status_code == 200
    )
    html_fb = client.get(f"/api/runs/{run.run_id}/export/html")
    assert html_fb.status_code == 200
    _assert_air_gapped(html_fb.text)
    assert json.loads(
        client.get(f"/api/runs/{run.run_id}/export/json").text
    )["run_id"] == run.run_id


def test_web_api_edge_cases_and_local_corpus_paths(tmp_path: Path) -> None:
    """Exercise local target_directory, codebook_path, inductive, and 400s."""
    from agoraiq.codebook import default_css_codebook

    client, _, workspace = _make_client(tmp_path)

    # Empty path rejected
    assert (
        client.post(
            "/api/datasets/ingest", json={"target_directory": "   "}
        ).status_code
        == 400
    )
    # Nonexistent local dir rejected
    assert (
        client.post(
            "/api/datasets/ingest", json={"target_directory": "missing_dir"}
        ).status_code
        == 400
    )

    # Local corpus + custom codebook inside workspace
    local_dir = workspace / "fieldwork"
    local_dir.mkdir()
    (local_dir / "doc1.txt").write_text(
        "Public oversight and citizen assemblies strengthen institutional "
        "trust while workers face wage precarity and automation layoffs.",
        encoding="utf-8",
    )
    cb_file = workspace / "cb.json"
    cb_file.write_text(
        default_css_codebook().model_dump_json(indent=2), encoding="utf-8"
    )

    # Preview on local target_directory + error cases
    resp_prev = client.post(
        "/api/simulate/preview",
        json={"target_directory": "fieldwork", "ticks": 4, "seed": 42},
    )
    assert resp_prev.status_code == 200
    assert (
        client.post(
            "/api/simulate/preview",
            json={"dataset_id": "unknown_ds", "ticks": 4},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/simulate/preview",
            json={"target_directory": "missing_dir", "ticks": 4},
        ).status_code
        == 400
    )

    # Eval with custom codebook_path and inductive=True
    resp_ev_cb = client.post(
        "/api/eval",
        json={
            "dataset_id": "municipal_ai_hearings",
            "codebook_path": "cb.json",
            "offline": True,
        },
    )
    assert resp_ev_cb.status_code == 200
    resp_ev_ind = client.post(
        "/api/eval",
        json={
            "dataset_id": "municipal_ai_hearings",
            "inductive": True,
            "offline": True,
        },
    )
    assert resp_ev_ind.status_code == 200

    # Run with local target_directory, codebook_path, and inductive
    resp_run = client.post(
        "/api/runs",
        json={
            "goal": "Local corpus run",
            "target_directory": "fieldwork",
            "codebook_path": "cb.json",
            "ticks": 4,
            "seed": 42,
        },
    )
    assert resp_run.status_code == 200
    assert (
        client.post(
            "/api/runs",
            json={"goal": "Bad ds", "dataset_id": "unknown_ds"},
        ).status_code
        == 400
    )


def test_html_export_fallback_escapes_run_id_xss(tmp_path: Path) -> None:
    """Fallback HTML export escapes run_id to prevent stored XSS."""
    client, storage, workspace = _make_client(tmp_path)
    xss_run_id = "run_<img src=x onerror=alert(1)>"
    empty_dir = workspace / "empty_run_dir"
    empty_dir.mkdir()

    with sqlite3.connect(storage.db_path) as conn:
        conn.execute(
            """
            INSERT INTO workflow_runs (
                run_id, goal, target_directory, status, topology, seed,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                xss_run_id,
                "XSS probe",
                str(empty_dir),
                "FAILED",
                "echo_chamber",
                42,
                "2026-11-30T00:00:00Z",
                "2026-11-30T00:00:00Z",
            ),
        )
        conn.commit()

    resp = client.get(f"/api/runs/{xss_run_id}/export/html")
    assert resp.status_code == 200
    _assert_air_gapped(resp.text)
    assert "&lt;img" in resp.text
    assert "<img" not in resp.text


def test_nested_symlink_file_escape_rejected(tmp_path: Path) -> None:
    """Valid workspace dir containing an escaping symlink file returns 403."""
    client, _, workspace = _make_client(tmp_path)
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("TOP SECRET EXTERNAL DATA", encoding="utf-8")

    sym_dir = workspace / "symfile_corpus"
    sym_dir.mkdir()
    (sym_dir / "secret_link.txt").symlink_to(outside_secret)

    # Ingest and runs endpoints must reject with 403
    resp_ingest = client.post(
        "/api/datasets/ingest", json={"target_directory": "symfile_corpus"}
    )
    assert resp_ingest.status_code == 403

    resp_run = client.post(
        "/api/runs",
        json={"goal": "Symlink escape", "target_directory": "symfile_corpus"},
    )
    assert resp_run.status_code == 403

    # Endpoints using _load_corpus_records must also reject with 403
    assert (
        client.post(
            "/api/simulate/preview",
            json={"target_directory": "symfile_corpus", "ticks": 4},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/eval",
            json={"target_directory": "symfile_corpus"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/ablation",
            json={
                "target_directory": "symfile_corpus",
                "seeds": [42],
                "ticks": 4,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/compare",
            json={"target_directory": "symfile_corpus", "ticks": 4},
        ).status_code
        == 403
    )

    # Self-referential symlink loop inside workspace must also return 403
    loop_dir = workspace / "loop_corpus"
    loop_dir.mkdir()
    (loop_dir / "loop.txt").symlink_to(loop_dir / "loop.txt")
    assert (
        client.post(
            "/api/datasets/ingest", json={"target_directory": "loop_corpus"}
        ).status_code
        == 403
    )


def test_top_level_symlink_loop_rejected(tmp_path: Path) -> None:
    """Top-level symlink loops as target_directory or codebook_path -> 403."""
    client, _, workspace = _make_client(tmp_path)

    loop_a = workspace / "top_loop_a"
    loop_b = workspace / "top_loop_b"
    loop_a.symlink_to(loop_b)
    loop_b.symlink_to(loop_a)

    target_dir_requests = [
        ("/api/datasets/ingest", {"target_directory": "top_loop_a"}),
        (
            "/api/runs",
            {"goal": "Loop run", "target_directory": "top_loop_a"},
        ),
        ("/api/eval", {"target_directory": "top_loop_a"}),
        (
            "/api/ablation",
            {
                "target_directory": "top_loop_a",
                "seeds": [42],
                "ticks": 4,
            },
        ),
        (
            "/api/simulate/preview",
            {"target_directory": "top_loop_a", "ticks": 4},
        ),
        ("/api/compare", {"target_directory": "top_loop_a", "ticks": 4}),
    ]
    for endpoint, payload in target_dir_requests:
        resp = client.post(endpoint, json=payload)
        assert resp.status_code == 403, (endpoint, resp.status_code, resp.text)

    cb_a = workspace / "cb_loop_a.json"
    cb_b = workspace / "cb_loop_b.json"
    cb_a.symlink_to(cb_b)
    cb_b.symlink_to(cb_a)

    codebook_requests = [
        (
            "/api/runs",
            {
                "goal": "Loop codebook",
                "dataset_id": "municipal_ai_hearings",
                "codebook_path": "cb_loop_a.json",
            },
        ),
        (
            "/api/eval",
            {
                "dataset_id": "municipal_ai_hearings",
                "codebook_path": "cb_loop_a.json",
            },
        ),
    ]
    for endpoint, payload in codebook_requests:
        resp = client.post(endpoint, json=payload)
        assert resp.status_code == 403, (endpoint, resp.status_code, resp.text)



