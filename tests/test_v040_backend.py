"""Unit and integration tests for AgoraIQ v0.4.0 M1 backend features."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from agoraiq.codebook import apply_adjudications
from agoraiq.models import AdjudicationDecision, CodingAnnotation
from agoraiq.storage import ProvenanceStorage
from agoraiq.web import api as web_api
from agoraiq.web.api import create_app
from tests.css_helpers import workbench_css, workbench_sheet_paths


def _make_client(tmp_path: Path) -> tuple[TestClient, ProvenanceStorage, Path]:
    """Create an isolated FastAPI TestClient, ProvenanceStorage, and root."""
    db_path = tmp_path / "web_prov.db"
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    storage = ProvenanceStorage(db_path=db_path)
    app = create_app(storage=storage, workspace_root=workspace)
    return TestClient(app), storage, workspace


def _make_annotation(
    doc_id: str,
    coder_id: str,
    code_id: str,
    stance: float,
    quote: str = "Community oversight protects civic trust.",
    start_char: int = 0,
) -> CodingAnnotation:
    """Build a valid CodingAnnotation for unit testing."""
    return CodingAnnotation(
        doc_id=doc_id,
        coder_id=coder_id,
        code_id=code_id,
        quote=quote,
        start_char=start_char,
        end_char=start_char + len(quote),
        stance=stance,
        confidence=0.85,
        rationale=f"{coder_id} matched {code_id}",
    )


def _snapshot_tree_hashes(directory: Path) -> dict[str, str]:
    """Compute relative path -> SHA-256 digest for all files under directory."""
    hashes: dict[str, str] = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            rel = str(path.relative_to(directory))
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


# ---------------------------------------------------------------------------
# F5 — Models & SQLite Storage
# ---------------------------------------------------------------------------


def test_adjudication_decision_validation() -> None:
    """AdjudicationDecision validates decisions, IDs, stance bounds, and UTC."""
    for decision in (
        "accept_coder_a",
        "accept_coder_b",
        "accept_both",
        "reject",
        "custom",
    ):
        item = AdjudicationDecision(
            doc_id=" doc_01 ",
            code_id=" trust ",
            decision=decision,  # type: ignore[arg-type]
            resolved_stance=0.25 if decision == "custom" else None,
            note="Reviewed verbatim span",
        )
        assert item.doc_id == "doc_01"
        assert item.code_id == "trust"
        assert item.decision == decision
        assert "T" in item.updated_at

    with pytest.raises(ValidationError):
        AdjudicationDecision(
            doc_id="   ", code_id="trust", decision="accept_coder_a"
        )

    with pytest.raises(ValidationError):
        AdjudicationDecision(
            doc_id="doc_01", code_id="", decision="accept_coder_a"
        )

    with pytest.raises(ValidationError):
        AdjudicationDecision(
            doc_id="doc_01",
            code_id="trust",
            decision="invalid_choice",  # type: ignore[arg-type]
        )

    for bad_stance in (-1.5, 1.5, float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            AdjudicationDecision(
                doc_id="doc_01",
                code_id="trust",
                decision="custom",
                resolved_stance=bad_stance,
            )


def test_storage_pre_v040_db_migration(tmp_path: Path) -> None:
    """Opening a pre-v0.4.0 DB idempotently adds parent_run_id & table."""
    db_file = tmp_path / "legacy_v030.db"
    conn = sqlite3.connect(str(db_file))
    try:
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
            INSERT INTO workflow_runs (
                run_id, goal, target_directory, topology, seed,
                status, created_at, updated_at
            ) VALUES (
                'legacy001', 'Legacy v0.3.0 study', '/tmp/legacy',
                'echo_chamber', 42, 'COMPLETED',
                '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00'
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    storage = ProvenanceStorage(db_path=db_file)
    legacy = storage.get_run("legacy001")
    assert legacy is not None
    assert legacy.parent_run_id is None
    assert storage.get_run_artifacts("legacy001")["parent_run_id"] is None
    assert storage.list_adjudications("legacy001") == []

    # Re-initializing on the migrated DB must be completely idempotent.
    storage_again = ProvenanceStorage(db_path=db_file)
    assert storage_again.get_run("legacy001") is not None


def test_storage_parent_run_id_and_adjudications_crud(tmp_path: Path) -> None:
    """ProvenanceStorage persists parent_run_id and upserts adjudications."""
    storage = ProvenanceStorage(db_path=tmp_path / "prov.db")
    parent = storage.create_run("Parent goal", str(tmp_path / "p"))
    child = storage.create_run(
        "Child goal",
        str(tmp_path / "c"),
        parent_run_id=parent.run_id,
        run_id="customchild1",
    )

    assert child.run_id == "customchild1"
    assert child.parent_run_id == parent.run_id
    fetched = storage.get_run("customchild1")
    assert fetched is not None
    assert fetched.parent_run_id == parent.run_id
    assert storage.get_run_artifacts("customchild1")["parent_run_id"] == (
        parent.run_id
    )
    assert any(
        r.run_id == "customchild1" and r.parent_run_id == parent.run_id
        for r in storage.list_runs()
    )

    saved = storage.upsert_adjudications(
        parent.run_id,
        [
            AdjudicationDecision(
                doc_id="doc_02",
                code_id="privacy",
                decision="accept_coder_b",
                note="Coder B captured nuance",
            ),
            {
                "doc_id": "doc_01",
                "code_id": "equity",
                "decision": "custom",
                "resolved_stance": -0.4,
                "note": "Consensus neutral-negative",
            },
        ],
    )
    assert [row["doc_id"] for row in saved] == ["doc_01", "doc_02"]
    assert saved[0]["resolved_stance"] == -0.4

    # Upserting an existing (run_id, doc_id, code_id) updates without duplicate.
    updated = storage.upsert_adjudications(
        parent.run_id,
        [
            {
                "doc_id": "doc_01",
                "code_id": "equity",
                "decision": "reject",
                "resolved_stance": None,
                "note": "False positive",
            }
        ],
    )
    assert len(updated) == 2
    assert updated[0]["decision"] == "reject"
    assert updated[0]["resolved_stance"] is None
    assert updated[0]["note"] == "False positive"


# ---------------------------------------------------------------------------
# F6 — Deterministic apply_adjudications()
# ---------------------------------------------------------------------------


def test_apply_adjudications_all_decisions() -> None:
    """apply_adjudications handles all 5 decisions without mutating inputs."""
    anns = [
        _make_annotation("doc_1", "coder_a", "c_a", 0.6),
        _make_annotation("doc_1", "coder_b", "c_a", -0.2),
        _make_annotation("doc_2", "coder_a", "c_b", 0.5),
        _make_annotation("doc_2", "coder_b", "c_b", -0.5),
        _make_annotation("doc_3", "coder_a", "c_both", 0.3),
        _make_annotation("doc_3", "coder_b", "c_both", 0.4),
        _make_annotation("doc_4", "coder_a", "c_rej", 0.8),
        _make_annotation("doc_5", "coder_a", "c_custom", 0.7),
        _make_annotation("doc_5", "coder_b", "c_custom", -0.1),
        _make_annotation("doc_6", "coder_a", "c_custom_avg", 0.6),
        _make_annotation("doc_6", "coder_b", "c_custom_avg", -0.2),
    ]
    before_dump = [a.model_dump() for a in anns]

    decisions = [
        AdjudicationDecision(
            doc_id="doc_1", code_id="c_a", decision="accept_coder_a"
        ),
        AdjudicationDecision(
            doc_id="doc_2", code_id="c_b", decision="accept_coder_b"
        ),
        AdjudicationDecision(
            doc_id="doc_3", code_id="c_both", decision="accept_both"
        ),
        AdjudicationDecision(
            doc_id="doc_4", code_id="c_rej", decision="reject"
        ),
        AdjudicationDecision(
            doc_id="doc_5",
            code_id="c_custom",
            decision="custom",
            resolved_stance=-0.75,
            note="Manual consensus",
        ),
        AdjudicationDecision(
            doc_id="doc_6",
            code_id="c_custom_avg",
            decision="custom",
            resolved_stance=None,
        ),
    ]

    result = apply_adjudications(anns, decisions)

    # Original inputs remain unmutated.
    assert [a.model_dump() for a in anns] == before_dump

    by_key: dict[tuple[str, str], list[CodingAnnotation]] = {}
    for item in result:
        by_key.setdefault((item.doc_id, item.code_id), []).append(item)

    assert len(by_key[("doc_1", "c_a")]) == 1
    assert by_key[("doc_1", "c_a")][0].coder_id == "coder_a"

    assert len(by_key[("doc_2", "c_b")]) == 1
    assert by_key[("doc_2", "c_b")][0].coder_id == "coder_b"

    assert len(by_key[("doc_3", "c_both")]) == 2
    assert ("doc_4", "c_rej") not in by_key

    custom_item = by_key[("doc_5", "c_custom")][0]
    assert custom_item.coder_id == "adjudicated"
    assert custom_item.stance == -0.75
    assert custom_item.confidence == 1.0
    assert "Manual consensus" in custom_item.rationale
    assert custom_item.quote == anns[7].quote
    assert custom_item.start_char == anns[7].start_char
    assert custom_item.end_char == anns[7].end_char

    avg_item = by_key[("doc_6", "c_custom_avg")][0]
    assert avg_item.coder_id == "adjudicated"
    assert avg_item.stance == pytest.approx(0.2)


def test_apply_adjudications_edge_cases() -> None:
    """Edge cases: empty decisions, absent coder, missing pair, all reject."""
    anns = [
        _make_annotation("doc_1", "coder_b", "code_x", 0.4),
        _make_annotation("doc_2", "coder_a", "code_y", -0.3),
    ]

    # Empty adjudications returns a fresh copy.
    copied = apply_adjudications(anns, [])
    assert copied == anns
    assert copied[0] is not anns[0]

    # accept_coder_a when only coder_b coded emits nothing for that pair;
    # unadjudicated pair remains untouched; missing pair is ignored.
    batch = [
        {
            "doc_id": "doc_1",
            "code_id": "code_x",
            "decision": "accept_coder_a",
        },
        {"doc_id": "doc_missing", "code_id": "none", "decision": "custom"},
    ]
    out1 = apply_adjudications(anns, batch)
    out2 = apply_adjudications(anns, batch)
    assert out1 == out2
    assert len(out1) == 1
    assert out1[0].doc_id == "doc_2"

    # Rejecting every pair returns [].
    all_rejected = apply_adjudications(
        anns,
        [
            {"doc_id": "doc_1", "code_id": "code_x", "decision": "reject"},
            {"doc_id": "doc_2", "code_id": "code_y", "decision": "reject"},
        ],
    )
    assert all_rejected == []


# ---------------------------------------------------------------------------
# F3 — Static Asset Serving & Cache-Control: no-store
# ---------------------------------------------------------------------------


def test_static_assets_cache_control_no_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Static routes serve with Cache-Control: no-store and clean 404s."""
    client, _, _ = _make_client(tmp_path)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.headers.get("cache-control") == "no-store"

    for css_path in workbench_sheet_paths(client):
        css_resp = client.get(css_path)
        assert css_resp.status_code == 200
        assert css_resp.headers.get("cache-control") == "no-store"
        assert "text/css" in css_resp.headers.get("content-type", "")
    assert "--bg: #141210" in workbench_css(client)

    js_resp = client.get("/static/app.js")
    assert js_resp.status_code == 200
    assert js_resp.headers.get("cache-control") == "no-store"
    assert "javascript" in js_resp.headers.get("content-type", "")
    assert "apiJson" in js_resp.text

    # Patch _read_static_asset to test tokens.css & charts.js independently
    # of M2 merge order, plus verify missing asset returns clean 404.
    fake_assets = {
        "tokens.css": ":root { --bg: #FAF9F6; }\n",
        "charts.js": "window.AgoraCharts = {};\n",
    }

    def _fake_reader(name: str) -> str:
        if name in fake_assets:
            return fake_assets[name]
        raise FileNotFoundError(name)

    monkeypatch.setattr(web_api, "_read_static_asset", _fake_reader)

    tok_resp = client.get("/static/tokens.css")
    assert tok_resp.status_code == 200
    assert tok_resp.headers.get("cache-control") == "no-store"
    assert "text/css" in tok_resp.headers.get("content-type", "")
    assert "--bg: #FAF9F6" in tok_resp.text

    charts_resp = client.get("/static/charts.js")
    assert charts_resp.status_code == 200
    assert charts_resp.headers.get("cache-control") == "no-store"
    assert "javascript" in charts_resp.headers.get("content-type", "")
    assert "AgoraCharts" in charts_resp.text

    fake_assets.pop("tokens.css")
    missing_resp = client.get("/static/tokens.css")
    assert missing_resp.status_code == 404


# ---------------------------------------------------------------------------
# F7 — Adjudication API (GET/POST /api/runs/{run_id}/adjudications)
# ---------------------------------------------------------------------------


def test_adjudications_api_crud_and_json_sync(tmp_path: Path) -> None:
    """GET/POST adjudications persist to SQLite and sync adjudications.json."""
    client, storage, _ = _make_client(tmp_path)

    run_resp = client.post(
        "/api/runs",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 5,
            "seed": 42,
            "offline": True,
        },
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    run_id = run_data["run_id"]

    initial = client.get(f"/api/runs/{run_id}/adjudications")
    assert initial.status_code == 200
    assert initial.json()["adjudications"] == []
    assert initial.json()["adjudications_path"] is None

    post_resp = client.post(
        f"/api/runs/{run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "mah_01",
                    "code_id": "algorithmic_opacity",
                    "decision": "accept_coder_a",
                    "note": "Clear verbatim match",
                },
                {
                    "doc_id": "mah_02",
                    "code_id": "civic_trust",
                    "decision": "custom",
                    "resolved_stance": 0.45,
                    "note": "Moderately supportive",
                },
            ]
        },
    )
    assert post_resp.status_code == 200
    body = post_resp.json()
    assert body["run_id"] == run_id
    assert len(body["adjudications"]) == 2
    adj_path = Path(body["adjudications_path"])
    assert adj_path.is_file()
    disk_payload = json.loads(adj_path.read_text(encoding="utf-8"))
    assert disk_payload["run_id"] == run_id
    assert len(disk_payload["adjudications"]) == 2

    # Subsequent GET returns persisted decisions and file path.
    after_get = client.get(f"/api/runs/{run_id}/adjudications")
    assert after_get.status_code == 200
    assert len(after_get.json()["adjudications"]) == 2
    assert after_get.json()["adjudications_path"] == str(adj_path)

    # Second POST upserts existing key cleanly.
    upsert_resp = client.post(
        f"/api/runs/{run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "mah_01",
                    "code_id": "algorithmic_opacity",
                    "decision": "reject",
                    "note": "Updated after review",
                }
            ]
        },
    )
    assert upsert_resp.status_code == 200
    decisions_map = {
        (a["doc_id"], a["code_id"]): a
        for a in upsert_resp.json()["adjudications"]
    }
    assert len(decisions_map) == 2
    assert decisions_map[("mah_01", "algorithmic_opacity")]["decision"] == (
        "reject"
    )

    # External CLI run outside workspace_root persists to SQLite without disk.
    ext_dir = tmp_path / "external_cli_run"
    ext_dir.mkdir()
    ext_run = storage.create_run("External CLI", str(ext_dir))
    ext_resp = client.post(
        f"/api/runs/{ext_run.run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "doc_1",
                    "code_id": "c1",
                    "decision": "accept_coder_a",
                }
            ]
        },
    )
    assert ext_resp.status_code == 200
    assert ext_resp.json()["adjudications_path"] is None
    assert not (ext_dir / "agoraiq_output").exists()


def test_adjudications_api_errors_and_validation(tmp_path: Path) -> None:
    """Unknown run_id -> 404; invalid payload -> 422."""
    client, storage, workspace = _make_client(tmp_path)

    assert client.get("/api/runs/doesnotexist/adjudications").status_code == 404
    assert (
        client.post(
            "/api/runs/doesnotexist/adjudications",
            json={"adjudications": []},
        ).status_code
        == 404
    )

    run = storage.create_run("Validation run", str(workspace / "vrun"))
    bad_resp = client.post(
        f"/api/runs/{run.run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "",
                    "code_id": "c1",
                    "decision": "not_a_decision",
                    "resolved_stance": 2.5,
                }
            ]
        },
    )
    assert bad_resp.status_code == 422


def test_adjudications_api_symlink_escape_and_loop_403(tmp_path: Path) -> None:
    """Escaping symlinks and circular symlink loops return 403 cleanly."""
    client, storage, workspace = _make_client(tmp_path)

    # 1. Escaping symlink on agoraiq_output
    outside_dir = tmp_path / "outside_secret_dir"
    outside_dir.mkdir()
    run_dir_escape = workspace / "run_escape"
    run_dir_escape.mkdir()
    (run_dir_escape / "agoraiq_output").symlink_to(outside_dir)
    run_escape = storage.create_run("Escape run", str(run_dir_escape))

    resp_escape = client.post(
        f"/api/runs/{run_escape.run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "doc_1",
                    "code_id": "c1",
                    "decision": "accept_coder_a",
                }
            ]
        },
    )
    assert resp_escape.status_code == 403
    assert not (outside_dir / "adjudications.json").exists()
    assert storage.list_adjudications(run_escape.run_id) == []

    # 2. Escaping symlink on adjudications.json file itself
    outside_file = tmp_path / "outside_adj.json"
    run_dir_file_escape = workspace / "run_file_escape"
    (run_dir_file_escape / "agoraiq_output").mkdir(parents=True)
    (run_dir_file_escape / "agoraiq_output" / "adjudications.json").symlink_to(
        outside_file
    )
    run_file_escape = storage.create_run(
        "File escape run", str(run_dir_file_escape)
    )
    resp_file_escape = client.post(
        f"/api/runs/{run_file_escape.run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "doc_1",
                    "code_id": "c1",
                    "decision": "accept_coder_b",
                }
            ]
        },
    )
    assert resp_file_escape.status_code == 403
    assert not outside_file.exists()

    # 3. Circular symlink loop on agoraiq_output (Python 3.12 & 3.13 safe)
    run_dir_loop = workspace / "run_loop"
    run_dir_loop.mkdir()
    loop_a = run_dir_loop / "agoraiq_output"
    loop_b = run_dir_loop / "loop_b"
    loop_a.symlink_to(loop_b)
    loop_b.symlink_to(loop_a)
    run_loop = storage.create_run("Loop run", str(run_dir_loop))

    resp_loop = client.post(
        f"/api/runs/{run_loop.run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "doc_1",
                    "code_id": "c1",
                    "decision": "reject",
                }
            ]
        },
    )
    assert resp_loop.status_code == 403


# ---------------------------------------------------------------------------
# F8 — Immutable Re-Simulation API (POST /api/runs/{run_id}/resimulate)
# ---------------------------------------------------------------------------


def test_resimulate_creates_linked_child_and_preserves_parent_immutability(
    tmp_path: Path,
) -> None:
    """Resimulate creates a linked child run while keeping parent immutable."""
    client, storage, workspace = _make_client(tmp_path)

    parent_resp = client.post(
        "/api/runs",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 5,
            "seed": 42,
            "offline": True,
        },
    )
    assert parent_resp.status_code == 200
    parent_id = parent_resp.json()["run_id"]
    parent_dir = Path(parent_resp.json()["target_directory"])

    parent_detail = client.get(f"/api/runs/{parent_id}").json()
    anns = parent_detail["annotations"]
    assert len(anns) >= 3

    unique_pairs = list(
        dict.fromkeys((a["doc_id"], a["code_id"]) for a in anns)
    )
    adj_items: list[dict[str, Any]] = [
        {
            "doc_id": unique_pairs[0][0],
            "code_id": unique_pairs[0][1],
            "decision": "accept_coder_a",
            "note": "Keep coder A",
        },
        {
            "doc_id": unique_pairs[1][0],
            "code_id": unique_pairs[1][1],
            "decision": "reject",
            "note": "Drop noise",
        },
        {
            "doc_id": unique_pairs[2][0],
            "code_id": unique_pairs[2][1],
            "decision": "custom",
            "resolved_stance": -0.8,
            "note": "Strong critique",
        },
    ]
    save_resp = client.post(
        f"/api/runs/{parent_id}/adjudications",
        json={"adjudications": adj_items},
    )
    assert save_resp.status_code == 200

    # Snapshot parent files and DB record AFTER adjudications are saved.
    parent_hashes_before = _snapshot_tree_hashes(parent_dir)
    parent_db_before = storage.get_run_artifacts(parent_id)

    resim_resp = client.post(
        f"/api/runs/{parent_id}/resimulate",
        json={
            "dynamics_model": "deffuant_weisbuch",
            "intervention_strategy": "bridge_tie_injection",
            "ticks": 6,
            "seed": 77,
            "shock_tick": 2,
            "offline": True,
        },
    )
    assert resim_resp.status_code == 200
    resim_body = resim_resp.json()
    new_run_id = resim_body["new_run_id"]
    assert resim_body["parent_run_id"] == parent_id
    assert new_run_id != parent_id
    assert resim_body["applied_adjudications"] == 3
    assert resim_body["simulation"]["dynamics_model"] == "deffuant_weisbuch"
    assert resim_body["simulation"]["intervention"]["target_tick"] == 2
    assert resim_body["simulation"]["seed"] == 77
    assert resim_body["simulation"]["ticks"] == 6

    report_path = Path(resim_body["report_path"])
    assert report_path.is_file()
    expected_child_dir = workspace / "web_runs" / f"resim_{new_run_id}"
    assert report_path.is_relative_to(expected_child_dir)

    # Child run is visible in run list, detail, exports, and compare.
    runs_list = client.get("/api/runs").json()
    child_entries = [r for r in runs_list if r["run_id"] == new_run_id]
    assert len(child_entries) == 1
    assert child_entries[0]["parent_run_id"] == parent_id

    child_detail = client.get(f"/api/runs/{new_run_id}").json()
    assert child_detail["parent_run_id"] == parent_id
    assert len(child_detail["corpus"]) > 0
    assert isinstance(child_detail["graph"], dict)
    assert len(child_detail["agents"]) > 0

    for fmt in ("json", "csv", "html", "markdown"):
        exp = client.get(f"/api/runs/{new_run_id}/export/{fmt}")
        assert exp.status_code == 200

    cmp_resp = client.post(
        "/api/compare", json={"run_ids": [parent_id, new_run_id]}
    )
    assert cmp_resp.status_code == 200

    # 100% parent immutability check (files on disk + DB record).
    assert _snapshot_tree_hashes(parent_dir) == parent_hashes_before
    assert storage.get_run_artifacts(parent_id) == parent_db_before


def test_resimulate_all_rejected_annotations_succeeds(tmp_path: Path) -> None:
    """Rejecting all coded pairs still resimulates via unanchored agents."""
    client, _, _ = _make_client(tmp_path)

    parent_resp = client.post(
        "/api/runs",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 4,
            "seed": 42,
            "offline": True,
        },
    )
    assert parent_resp.status_code == 200
    parent_id = parent_resp.json()["run_id"]
    anns = client.get(f"/api/runs/{parent_id}").json()["annotations"]

    unique_pairs = list(
        dict.fromkeys((a["doc_id"], a["code_id"]) for a in anns)
    )
    reject_all = [
        {"doc_id": d, "code_id": c, "decision": "reject"}
        for d, c in unique_pairs
    ]
    assert (
        client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={"adjudications": reject_all},
        ).status_code
        == 200
    )

    resim_resp = client.post(
        f"/api/runs/{parent_id}/resimulate", json={"ticks": 4, "offline": True}
    )
    assert resim_resp.status_code == 200
    body = resim_resp.json()
    assert body["applied_adjudications"] == len(unique_pairs)
    assert body["simulation"]["agent_count"] >= 1


def test_resimulate_errors_and_symlink_containment_403(tmp_path: Path) -> None:
    """Resimulate returns 404 for unknown run and 403 on symlink escape/loop."""
    client, storage, workspace = _make_client(tmp_path)

    assert (
        client.post("/api/runs/missingrun/resimulate", json={}).status_code
        == 404
    )

    # 1. Escaping symlink on sanitized_corpus.jsonl
    outside_corpus = tmp_path / "secret_corpus.jsonl"
    outside_corpus.write_text('{"doc_id":"x","sanitized_text":"hi"}\n')
    run_dir_1 = workspace / "resim_escape_file"
    out_1 = run_dir_1 / "agoraiq_output"
    out_1.mkdir(parents=True)
    (out_1 / "sanitized_corpus.jsonl").symlink_to(outside_corpus)
    (out_1 / "qualitative_annotations.jsonl").write_text("", encoding="utf-8")
    run_1 = storage.create_run("Escape file", str(run_dir_1))
    assert (
        client.post(f"/api/runs/{run_1.run_id}/resimulate", json={}).status_code
        == 403
    )

    # 2. Circular symlink loop on agoraiq_output
    run_dir_2 = workspace / "resim_loop_dir"
    run_dir_2.mkdir()
    la = run_dir_2 / "agoraiq_output"
    lb = run_dir_2 / "loop_target"
    la.symlink_to(lb)
    lb.symlink_to(la)
    run_2 = storage.create_run("Loop dir", str(run_dir_2))
    assert (
        client.post(f"/api/runs/{run_2.run_id}/resimulate", json={}).status_code
        == 403
    )


# ---------------------------------------------------------------------------
# F9 — Additive Run Context & SimulatePreviewRequest.shock_tick
# ---------------------------------------------------------------------------


def test_get_run_additive_workspace_context(tmp_path: Path) -> None:
    """GET /api/runs/{run_id} additively returns workspace artifacts."""
    client, storage, workspace = _make_client(tmp_path)

    run_resp = client.post(
        "/api/runs",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 5,
            "seed": 42,
            "offline": True,
        },
    )
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]

    detail = client.get(f"/api/runs/{run_id}")
    assert detail.status_code == 200
    data = detail.json()
    assert data["run_id"] == run_id
    assert data["parent_run_id"] is None
    assert isinstance(data["corpus"], list) and len(data["corpus"]) > 0
    assert isinstance(data["annotations"], list)
    assert len(data["annotations"]) > 0
    assert isinstance(data["graph"], dict)
    assert "nodes" in data["graph"] and "edges" in data["graph"]
    assert isinstance(data["agents"], list) and len(data["agents"]) > 0
    assert isinstance(data["adjudications"], list)
    assert data["irr"] is not None
    assert data["simulation"] is not None

    # DB-only run without disk artifacts still returns 200 with safe defaults.
    db_only = storage.create_run("DB only", str(workspace / "missing_dir"))
    db_detail = client.get(f"/api/runs/{db_only.run_id}")
    assert db_detail.status_code == 200
    db_data = db_detail.json()
    assert db_data["corpus"] == []
    assert db_data["annotations"] == []
    assert db_data["graph"] is None
    assert db_data["agents"] == []
    assert db_data["adjudications"] == []


def test_simulate_preview_shock_tick_mapping(tmp_path: Path) -> None:
    """shock_tick maps to intervention.target_tick with proper precedence."""
    client, _, _ = _make_client(tmp_path)

    resp = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 8,
            "shock_tick": 3,
            "seed": 42,
            "offline": True,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["intervention"]["target_tick"] == 3

    # Explicit intervention.target_tick takes precedence over shock_tick.
    resp_prec = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 8,
            "shock_tick": 2,
            "intervention": {
                "strategy": "framing_shock",
                "target_tick": 4,
            },
            "seed": 42,
            "offline": True,
        },
    )
    assert resp_prec.status_code == 200
    assert resp_prec.json()["intervention"]["target_tick"] == 4

    # Invalid shock_tick (<= 0) returns 422.
    for bad in (0, -1):
        bad_resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "ticks": 8,
                "shock_tick": bad,
            },
        )
        assert bad_resp.status_code == 422

    # shock_tick >= ticks is accepted cleanly.
    resp_high = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 6,
            "shock_tick": 10,
            "seed": 42,
            "offline": True,
        },
    )
    assert resp_high.status_code == 200
    assert resp_high.json()["intervention"]["target_tick"] == 10


def test_get_run_target_directory_symlink_containment_403(
    tmp_path: Path,
) -> None:
    """GET /api/runs/{run_id} rejects live & dangling escaping target links."""
    client, storage, workspace = _make_client(tmp_path)

    # 1. Live symlink target_directory escaping workspace_root -> 403
    outside_live = tmp_path / "outside_live_target"
    (outside_live / "agoraiq_output").mkdir(parents=True)
    (outside_live / "agoraiq_output" / "sanitized_corpus.jsonl").write_text(
        '{"doc_id":"ext","sanitized_text":"secret"}\n', encoding="utf-8"
    )
    live_link = workspace / "sym_target_escape"
    live_link.symlink_to(outside_live)
    live_run = storage.create_run("Live symlink target", str(live_link))

    assert client.get(f"/api/runs/{live_run.run_id}").status_code == 403
    assert (
        client.get(f"/api/runs/{live_run.run_id}/export/html").status_code
        == 403
    )
    assert (
        client.get(f"/api/runs/{live_run.run_id}/export/markdown").status_code
        == 403
    )

    # 2. Dangling symlink target_directory escaping workspace_root -> 403
    dangling_link = workspace / "dangling_target_escape"
    dangling_link.symlink_to(tmp_path / "outside_nonexistent_dir")
    dangling_run = storage.create_run(
        "Dangling symlink target", str(dangling_link)
    )

    assert client.get(f"/api/runs/{dangling_run.run_id}").status_code == 403
    assert (
        client.get(f"/api/runs/{dangling_run.run_id}/export/html").status_code
        == 403
    )


def test_get_run_invalid_utf8_and_external_cli_fallback_200(
    tmp_path: Path,
) -> None:
    """Non-UTF-8 optional artifacts & plain external CLI runs fall back 200."""
    client, storage, workspace = _make_client(tmp_path)

    # 1. Non-UTF-8 binary bytes in optional context files -> 200 with defaults
    corrupt_dir = workspace / "corrupt_binary_run"
    corrupt_out = corrupt_dir / "agoraiq_output"
    corrupt_out.mkdir(parents=True)
    bad_bytes = b"\xff\xfe\x00\x80"
    for name in (
        "sanitized_corpus.jsonl",
        "qualitative_annotations.jsonl",
        "discourse_graph.json",
        "grounded_agents.json",
    ):
        (corrupt_out / name).write_bytes(bad_bytes)
    corrupt_run = storage.create_run("Binary artifact run", str(corrupt_dir))

    corrupt_resp = client.get(f"/api/runs/{corrupt_run.run_id}")
    assert corrupt_resp.status_code == 200
    corrupt_data = corrupt_resp.json()
    assert corrupt_data["corpus"] == []
    assert corrupt_data["annotations"] == []
    assert corrupt_data["graph"] is None
    assert corrupt_data["agents"] == []

    # 2. Plain non-symlink external CLI run outside workspace_root -> 200
    ext_dir = tmp_path / "plain_external_cli_run"
    (ext_dir / "agoraiq_output").mkdir(parents=True)
    (ext_dir / "agoraiq_output" / "sanitized_corpus.jsonl").write_text(
        '{"doc_id":"cli_1","sanitized_text":"external"}\n', encoding="utf-8"
    )
    ext_run = storage.create_run("Plain external CLI run", str(ext_dir))

    ext_resp = client.get(f"/api/runs/{ext_run.run_id}")
    assert ext_resp.status_code == 200
    ext_data = ext_resp.json()
    assert ext_data["corpus"] == []
    assert ext_data["annotations"] == []
    assert ext_data["graph"] is None
    assert ext_data["agents"] == []

