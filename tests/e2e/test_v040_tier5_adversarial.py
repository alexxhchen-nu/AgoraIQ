"""Tier 5 Adversarial Hardening E2E Tests for AgoraIQ v0.4.0.

Covers all 12 backend/API adversarial specs (T5-B1..T5-B12) and all 8
frontend/observatory/charts adversarial specs (T5-1..T5-8) discovered
during Phase 2 white-box adversarial auditing.
"""

from __future__ import annotations

import json
import os
import re
import socket
import threading
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pytest

from tests.e2e.helpers import sha256_file


def _snapshot_hashes(directory: Path) -> dict[str, str]:
    """Map relative file paths under ``directory`` to SHA-256 digests."""
    return {
        str(p.relative_to(directory)): sha256_file(p)
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _make_app(workspace: Path) -> Any:
    """Create a FastAPI app bound to an isolated workspace and SQLite DB."""
    from agoraiq.storage import ProvenanceStorage
    from agoraiq.web.api import create_app

    workspace.mkdir(parents=True, exist_ok=True)
    storage = ProvenanceStorage(workspace / "agoraiq.db")
    return create_app(storage=storage, workspace_root=workspace)


@contextmanager
def _live_workbench_server(workspace: Path) -> Iterator[str]:
    """Start a real uvicorn ``agora serve`` instance in a background thread."""
    import uvicorn

    app = _make_app(workspace)
    port = _find_free_port()
    config = uvicorn.Config(
        app, host="127.0.0.1", port=port, log_level="error"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                f"{base_url}/api/health", timeout=1.0
            ) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        thread.join(timeout=5.0)
        raise RuntimeError("Live workbench server failed to start")
    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


def _create_run(
    client: Any,
    *,
    dataset_id: str = "municipal_ai_hearings",
    ticks: int = 6,
    seed: int = 42,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a real offline run via ``POST /api/runs`` and return payload."""
    body: dict[str, Any] = {
        "dataset_id": dataset_id,
        "ticks": ticks,
        "seed": seed,
        "offline": True,
    }
    if extra:
        body.update(extra)
    resp = client.post("/api/runs", json=body)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _minimal_observatory_inputs() -> dict[str, Any]:
    """Build valid minimal inputs for ``render_observatory_html``."""
    from agoraiq.models import (
        CodingAnnotation,
        DiscourseEdge,
        DiscourseGraph,
        DiscourseNode,
        InterventionSpec,
        InterventionStrategy,
        IRRReport,
        NetworkTopology,
        SimulationComparisonResult,
        SimulationTickMetrics,
        SocialAgentProfile,
    )

    corpus = [
        {
            "doc_id": "doc_1",
            "sanitized_text": "Residents demand transparency in AI audits.",
            "source_type": "hearing",
            "sha256": "a" * 64,
        }
    ]
    annotations = [
        CodingAnnotation(
            doc_id="doc_1",
            code_id="INST_TRUST",
            coder_id="coder_a",
            quote="demand transparency",
            start_char=10,
            end_char=29,
            stance=0.4,
            confidence=0.85,
            rationale="Explicit call for auditability.",
        ),
        CodingAnnotation(
            doc_id="doc_1",
            code_id="INST_TRUST",
            coder_id="coder_b",
            quote="demand transparency",
            start_char=10,
            end_char=29,
            stance=-0.3,
            confidence=0.8,
            rationale="Skepticism of agency oversight.",
        ),
    ]
    irr = IRRReport(
        total_documents=1,
        total_codes=1,
        percent_agreement=0.5,
        cohens_kappa=0.42,
        krippendorffs_alpha=0.40,
        adjudication_needed=["doc_1:INST_TRUST"],
    )
    graph = DiscourseGraph(
        nodes=[
            DiscourseNode(
                node_id="actor_1",
                node_type="actor",
                label="Resident",
                weight=1.0,
                mean_stance=0.2,
                degree_centrality=0.5,
            ),
            DiscourseNode(
                node_id="INST_TRUST",
                node_type="frame",
                label="INST_TRUST",
                weight=1.0,
                mean_stance=0.1,
                degree_centrality=0.5,
            ),
        ],
        edges=[
            DiscourseEdge(
                source="actor_1",
                target="INST_TRUST",
                edge_type="endorsement",
                weight=1.0,
                stance=0.2,
            )
        ],
    )
    agents = [
        SocialAgentProfile(
            agent_id="ag_1",
            source_doc_id="doc_1",
            persona_label="Resident",
            initial_opinion=0.2,
            conviction=0.6,
            bounded_confidence=0.3,
            primary_frames=["INST_TRUST"],
            empirical_quotes=["demand transparency"],
        )
    ]
    base_pt0 = SimulationTickMetrics(
        tick=0,
        mean_opinion=0.1,
        opinion_std=0.4,
        polarization_index=0.45,
        consensus_clusters=2,
        active_edges=2,
    )
    base_pt1 = SimulationTickMetrics(
        tick=2,
        mean_opinion=0.12,
        opinion_std=0.42,
        polarization_index=0.48,
        consensus_clusters=2,
        active_edges=2,
    )
    cf_pt1 = SimulationTickMetrics(
        tick=2,
        mean_opinion=0.20,
        opinion_std=0.30,
        polarization_index=0.35,
        consensus_clusters=1,
        active_edges=3,
    )
    sim = SimulationComparisonResult(
        topology=NetworkTopology.ECHO_CHAMBER,
        agent_count=1,
        ticks=2,
        seed=42,
        intervention=InterventionSpec(
            name="Framing Shock",
            strategy=InterventionStrategy.FRAMING_SHOCK,
            target_tick=1,
            opinion_shift=0.1,
            confidence_boost=0.05,
            target_fraction=0.5,
            duration_ticks=1,
            rewire_bridges=2,
            description="Test intervention.",
        ),
        baseline_trajectory=[base_pt0, base_pt1],
        counterfactual_trajectory=[base_pt0, cf_pt1],
        delta_polarization=-0.13,
        delta_mean_opinion=0.08,
        summary="Counterfactual lowered polarization.",
    )
    return {
        "corpus_records": corpus,
        "annotations": annotations,
        "irr": irr,
        "graph": graph,
        "agents": agents,
        "sim": sim,
    }


# =========================================================================
# Backend / API Tier 5 Adversarial Tests (T5-B1 .. T5-B12)
# =========================================================================


def test_t5_b1_empty_or_blank_intervention_text_returns_422(
    tmp_path: Path,
) -> None:
    """T5-B1: Empty/blank intervention name or description returns 422."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]

    bad_payloads = [
        {"strategy": "framing_shock", "name": ""},
        {"strategy": "framing_shock", "name": "   "},
        {"strategy": "framing_shock", "description": ""},
        {"strategy": "framing_shock", "description": "\t \n"},
    ]
    for bad in bad_payloads:
        r_prev = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "ticks": 5,
                "intervention": bad,
            },
        )
        assert r_prev.status_code == 422, (bad, r_prev.text)

        r_resim = client.post(
            f"/api/runs/{run_id}/resimulate",
            json={"intervention": bad},
        )
        assert r_resim.status_code == 422, (bad, r_resim.text)


def test_t5_b2_corrupt_non_utf8_workspace_artifacts(tmp_path: Path) -> None:
    """T5-B2: Non-UTF-8 workspace artifacts never cause HTTP 500."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]
    out_dir = Path(run["target_directory"]) / "agoraiq_output"

    bad_bytes = b"\xff\xfe\x00\x80"
    (out_dir / "explorer.html").write_bytes(bad_bytes)
    (out_dir / "replication_report.md").write_bytes(bad_bytes)
    (out_dir / "sanitized_corpus.jsonl").write_bytes(bad_bytes)

    r_html = client.get(f"/api/runs/{run_id}/export/html")
    assert r_html.status_code == 200
    assert "<!DOCTYPE html>" in r_html.text

    r_md = client.get(f"/api/runs/{run_id}/export/markdown")
    assert r_md.status_code == 200
    assert run_id in r_md.text

    r_resim = client.post(f"/api/runs/{run_id}/resimulate", json={})
    assert r_resim.status_code == 400
    assert "UTF-8" in r_resim.json()["detail"]


def test_t5_b3_corrupt_jsonl_non_dict_or_missing_doc_id(
    tmp_path: Path,
) -> None:
    """T5-B3: Non-dict JSONL or missing doc_id in corpus returns HTTP 400."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]
    corpus_file = (
        Path(run["target_directory"])
        / "agoraiq_output"
        / "sanitized_corpus.jsonl"
    )

    for bad_jsonl in ("123\n", '{"foo": "bar"}\n', '{"doc_id": "   "}\n'):
        corpus_file.write_text(bad_jsonl, encoding="utf-8")
        resp = client.post(f"/api/runs/{run_id}/resimulate", json={})
        assert resp.status_code == 400, (bad_jsonl, resp.text)


def test_t5_b4_intervention_param_merge_and_parent_preservation(
    tmp_path: Path,
) -> None:
    """T5-B4: Top-level fields & parent strategy preserved on partial merge."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))

    # (a) preview with top-level duration_ticks/rewire_bridges + nested strategy
    r_prev = client.post(
        "/api/simulate/preview",
        json={
            "dataset_id": "municipal_ai_hearings",
            "ticks": 8,
            "duration_ticks": 5,
            "rewire_bridges": 7,
            "intervention": {"strategy": "norm_broadcast"},
        },
    )
    assert r_prev.status_code == 200, r_prev.text
    interv = r_prev.json()["intervention"]
    assert interv["strategy"] == "norm_broadcast"
    assert interv["duration_ticks"] == 5
    assert interv["rewire_bridges"] == 7

    # (b) resimulate on hub_inoculation parent with partial override
    parent = _create_run(
        client,
        extra={
            "intervention_strategy": "hub_inoculation",
            "duration_ticks": 3,
        },
    )
    parent_id = parent["run_id"]
    r_resim = client.post(
        f"/api/runs/{parent_id}/resimulate",
        json={"duration_ticks": 1},
    )
    assert r_resim.status_code == 200, r_resim.text
    child_interv = r_resim.json()["simulation"]["intervention"]
    assert child_interv["strategy"] == "hub_inoculation"
    assert child_interv["duration_ticks"] == 1


def test_t5_b5_nan_infinity_rejected_422(tmp_path: Path) -> None:
    """T5-B5: NaN/Infinity strings rejected with HTTP 422."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]

    for bad_val in ("NaN", "Infinity", "-Infinity"):
        for field in ("opinion_shift", "confidence_boost", "target_fraction"):
            r = client.post(
                "/api/simulate/preview",
                json={
                    "dataset_id": "municipal_ai_hearings",
                    "ticks": 5,
                    "intervention": {
                        "strategy": "framing_shock",
                        field: bad_val,
                    },
                },
            )
            assert r.status_code == 422, (field, bad_val, r.text)

        r_adj = client.post(
            f"/api/runs/{run_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": "doc_1",
                        "code_id": "INST_TRUST",
                        "decision": "custom",
                        "resolved_stance": bad_val,
                    }
                ]
            },
        )
        assert r_adj.status_code == 422, (bad_val, r_adj.text)


def test_t5_b6_adjudications_filesystem_anomaly_matrix(
    tmp_path: Path,
) -> None:
    """T5-B6: Filesystem anomaly matrix returns 403/400 with zero mutations."""
    from fastapi.testclient import TestClient

    from agoraiq.storage import ProvenanceStorage

    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside_escape"
    outside.mkdir()

    client = TestClient(_make_app(ws))
    storage = ProvenanceStorage(ws / "agoraiq.db")
    payload = {
        "adjudications": [
            {
                "doc_id": "doc_1",
                "code_id": "INST_TRUST",
                "decision": "accept_coder_a",
            }
        ]
    }

    # (a) agoraiq_output is a regular file -> 403
    r_a = _create_run(client)
    out_a = Path(r_a["target_directory"]) / "agoraiq_output"
    for p in sorted(out_a.rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    out_a.rmdir()
    out_a.write_text("not a dir", encoding="utf-8")
    resp_a = client.post(
        f"/api/runs/{r_a['run_id']}/adjudications", json=payload
    )
    assert resp_a.status_code == 403
    assert storage.list_adjudications(r_a["run_id"]) == []

    # (b) adjudications.json is a directory -> 400
    r_b = _create_run(client)
    adj_dir = (
        Path(r_b["target_directory"]) / "agoraiq_output" / "adjudications.json"
    )
    adj_dir.mkdir()
    resp_b = client.post(
        f"/api/runs/{r_b['run_id']}/adjudications", json=payload
    )
    assert resp_b.status_code == 400
    assert storage.list_adjudications(r_b["run_id"]) == []

    # (c) adjudications.json is a circular symlink loop -> 403
    r_c = _create_run(client)
    out_c = Path(r_c["target_directory"]) / "agoraiq_output"
    loop_a = out_c / "adjudications.json"
    loop_b = out_c / "loop_target.json"
    os.symlink(loop_b, loop_a)
    os.symlink(loop_a, loop_b)
    resp_c = client.post(
        f"/api/runs/{r_c['run_id']}/adjudications", json=payload
    )
    assert resp_c.status_code == 403
    assert storage.list_adjudications(r_c["run_id"]) == []

    # (d) agoraiq_output is a dangling symlink escaping workspace -> 403
    r_d = _create_run(client)
    out_d = Path(r_d["target_directory"]) / "agoraiq_output"
    for p in sorted(out_d.rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    out_d.rmdir()
    os.symlink(outside / "dangling_out", out_d)
    resp_d = client.post(
        f"/api/runs/{r_d['run_id']}/adjudications", json=payload
    )
    assert resp_d.status_code == 403
    assert list(outside.iterdir()) == []
    assert storage.list_adjudications(r_d["run_id"]) == []


def test_t5_b7_duplicate_and_whitespace_variant_adjudications_deduped(
    tmp_path: Path,
) -> None:
    """T5-B7: Whitespace-variant duplicate pairs deduped last-write-wins."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]

    resp = client.post(
        f"/api/runs/{run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": "doc_1",
                    "code_id": "INST_TRUST",
                    "decision": "accept_coder_a",
                    "note": "first",
                },
                {
                    "doc_id": " doc_1 ",
                    "code_id": " INST_TRUST ",
                    "decision": "reject",
                    "note": "second",
                },
            ]
        },
    )
    assert resp.status_code == 200, resp.text
    listed = client.get(f"/api/runs/{run_id}/adjudications").json()[
        "adjudications"
    ]
    assert len(listed) == 1
    assert listed[0]["decision"] == "reject"
    assert listed[0]["note"] == "second"

    disk_adj = json.loads(
        (
            Path(run["target_directory"])
            / "agoraiq_output"
            / "adjudications.json"
        ).read_text(encoding="utf-8")
    )
    disk_items = (
        disk_adj["adjudications"] if isinstance(disk_adj, dict) else disk_adj
    )
    assert len(disk_items) == 1
    assert disk_items[0]["decision"] == "reject"


def test_t5_b8_sql_injection_payloads_harmless(tmp_path: Path) -> None:
    """T5-B8: SQL injection payloads in run_id/doc_id/code_id/note harmless."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]
    sqli = "'; DROP TABLE workflow_runs; --"

    r_get = client.get(f"/api/runs/{sqli}/adjudications")
    assert r_get.status_code == 404

    r_post = client.post(
        f"/api/runs/{run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": sqli,
                    "code_id": sqli,
                    "decision": "custom",
                    "resolved_stance": 0.25,
                    "note": sqli,
                }
            ]
        },
    )
    assert r_post.status_code == 200, r_post.text
    saved = client.get(f"/api/runs/{run_id}/adjudications").json()[
        "adjudications"
    ]
    assert len(saved) == 1
    assert saved[0]["doc_id"] == sqli
    assert saved[0]["note"] == sqli

    # Confirm workflow_runs table is completely intact
    runs = client.get("/api/runs").json()
    assert isinstance(runs, list)
    assert any(r["run_id"] == run_id for r in runs)


def test_t5_b9_xss_in_adjudication_note_resimulate_export_html(
    tmp_path: Path,
) -> None:
    """T5-B9: XSS in custom adjudication note safely escaped in child HTML."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]
    detail = client.get(f"/api/runs/{run_id}").json()
    first_ann = detail["annotations"][0]
    xss = "</script><script>alert(1)</script><img src=x onerror=alert(1)>"

    r_adj = client.post(
        f"/api/runs/{run_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": first_ann["doc_id"],
                    "code_id": first_ann["code_id"],
                    "decision": "custom",
                    "resolved_stance": 0.5,
                    "note": xss,
                }
            ]
        },
    )
    assert r_adj.status_code == 200, r_adj.text

    r_resim = client.post(f"/api/runs/{run_id}/resimulate", json={})
    assert r_resim.status_code == 200, r_resim.text
    child_id = r_resim.json()["new_run_id"]

    r_html = client.get(f"/api/runs/{child_id}/export/html")
    assert r_html.status_code == 200
    assert "</script><script>" not in r_html.text
    assert "<img src=x" not in r_html.text


def test_t5_b10_multi_generation_chained_resimulation_immutability(
    tmp_path: Path,
) -> None:
    """T5-B10: Multi-generation R1 -> R2 -> R3 preserves full immutability."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    r1 = _create_run(client)
    r1_id = r1["run_id"]
    r1_dir = Path(r1["target_directory"])
    r1_detail = client.get(f"/api/runs/{r1_id}").json()
    ann0 = r1_detail["annotations"][0]

    # Save adjudication on R1 (before hashing R1's non-adj artifacts)
    client.post(
        f"/api/runs/{r1_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": ann0["doc_id"],
                    "code_id": ann0["code_id"],
                    "decision": "custom",
                    "resolved_stance": 0.6,
                    "note": "gen1",
                }
            ]
        },
    )
    r1_hashes_before = _snapshot_hashes(r1_dir)

    resim2 = client.post(f"/api/runs/{r1_id}/resimulate", json={})
    assert resim2.status_code == 200, resim2.text
    r2_id = resim2.json()["new_run_id"]
    r2_detail = client.get(f"/api/runs/{r2_id}").json()
    assert r2_detail["parent_run_id"] == r1_id
    r2_dir = Path(r2_detail["target_directory"])

    client.post(
        f"/api/runs/{r2_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": ann0["doc_id"],
                    "code_id": ann0["code_id"],
                    "decision": "custom",
                    "resolved_stance": -0.6,
                    "note": "gen2",
                }
            ]
        },
    )
    r2_hashes_before = _snapshot_hashes(r2_dir)

    resim3 = client.post(f"/api/runs/{r2_id}/resimulate", json={})
    assert resim3.status_code == 200, resim3.text
    r3_id = resim3.json()["new_run_id"]
    r3_detail = client.get(f"/api/runs/{r3_id}").json()
    assert r3_detail["parent_run_id"] == r2_id

    # Both R1 and R2 disk trees remain 100% immutable
    assert _snapshot_hashes(r1_dir) == r1_hashes_before
    assert _snapshot_hashes(r2_dir) == r2_hashes_before

    # All 4 export formats succeed for R3
    for fmt in ("json", "csv", "html", "markdown"):
        r_exp = client.get(f"/api/runs/{r3_id}/export/{fmt}")
        assert r_exp.status_code == 200, (fmt, r_exp.text)


def test_t5_b11_csv_formula_injection_neutralized(tmp_path: Path) -> None:
    """T5-B11: CSV formula injection neutralized in discourse_edges & export."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    run = _create_run(client)
    run_id = run["run_id"]
    out_dir = Path(run["target_directory"]) / "agoraiq_output"

    # Inject formula-prefixed doc_id & code_id into parent artifacts
    formulas = [
        "=HYPERLINK(\"http://evil\",\"click\")",
        "+cmd|' /C calc'!A0",
        "-1+1",
        "@SUM(1,2)",
    ]
    corpus_rows = [
        {
            "doc_id": f,
            "sanitized_text": "Public hearing transcript excerpt.",
            "source_type": "hearing",
            "sha256": "b" * 64,
        }
        for f in formulas
    ]
    ann_rows = [
        {
            "doc_id": f,
            "code_id": formulas[0],
            "coder_id": "coder_a",
            "quote": "transcript excerpt",
            "start_char": 15,
            "end_char": 33,
            "stance": 0.2,
            "confidence": 0.9,
            "rationale": "test",
        }
        for f in formulas
    ]
    (out_dir / "sanitized_corpus.jsonl").write_text(
        "\n".join(json.dumps(r) for r in corpus_rows) + "\n",
        encoding="utf-8",
    )
    (out_dir / "qualitative_annotations.jsonl").write_text(
        "\n".join(json.dumps(r) for r in ann_rows) + "\n",
        encoding="utf-8",
    )

    resim = client.post(f"/api/runs/{run_id}/resimulate", json={})
    assert resim.status_code == 200, resim.text
    child_id = resim.json()["new_run_id"]
    child_detail = client.get(f"/api/runs/{child_id}").json()
    edges_csv = (
        Path(child_detail["target_directory"])
        / "agoraiq_output"
        / "discourse_edges.csv"
    ).read_text(encoding="utf-8")

    for line in edges_csv.splitlines()[1:]:
        for cell in line.split(","):
            stripped = cell.strip('"')
            if stripped:
                assert stripped[0] not in ("=", "+", "-", "@"), stripped

    r_csv = client.get(f"/api/runs/{child_id}/export/csv")
    assert r_csv.status_code == 200


def test_t5_b12_boundary_queries_runs_limit_and_compare(
    tmp_path: Path,
) -> None:
    """T5-B12: Boundary query limits and compare validation."""
    from fastapi.testclient import TestClient

    client = TestClient(_make_app(tmp_path))
    r1 = _create_run(client)["run_id"]

    for lim in (0, -5, 9999):
        resp = client.get(f"/api/runs?limit={lim}")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    assert client.post("/api/compare", json={"run_ids": []}).status_code == 422
    assert (
        client.post("/api/compare", json={"run_ids": [r1]}).status_code == 422
    )
    assert (
        client.post(
            "/api/compare", json={"run_ids": [r1, "missing_run_id"]}
        ).status_code
        == 404
    )
    r_same = client.post("/api/compare", json={"run_ids": [r1, r1]})
    assert r_same.status_code == 200
    assert r_same.json()["delta_polarization_spread"] == 0.0


# =========================================================================
# Frontend / Observatory / Charts Tier 5 Adversarial Tests (T5-1 .. T5-8)
# =========================================================================


def test_t5_1_explorer_mobile_overflow_long_unbreakable_tokens(
    tmp_path: Path,
) -> None:
    """T5-1: explorer.html has zero horizontal overflow at 390x844."""
    playwright = pytest.importorskip("playwright.sync_api")
    from agoraiq.report_html import render_observatory_html

    long_tok = (
        "super_long_unbreakable_policy_construct_identifier_"
        "without_spaces_2026_v040"
    )
    data = _minimal_observatory_inputs()
    data["corpus_records"][0]["doc_id"] = long_tok
    data["corpus_records"][0]["sanitized_text"] = f"{long_tok} {long_tok}"
    for ann in data["annotations"]:
        ann.doc_id = long_tok
        ann.code_id = long_tok
        ann.quote = long_tok
        ann.rationale = long_tok
    data["irr"].adjudication_needed = [f"{long_tok}:{long_tok}"]
    data["agents"][0].primary_frames = [long_tok]
    data["agents"][0].empirical_quotes = [long_tok]
    data["agents"][0].source_doc_id = long_tok
    data["sim"].intervention.name = long_tok
    data["sim"].intervention.description = long_tok

    html_out = render_observatory_html(**data)
    html_path = tmp_path / "long_explorer.html"
    html_path.write_text(html_out, encoding="utf-8")

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda m: errors.append(m.text) if m.type == "error" else None,
        )
        page.goto(html_path.as_uri(), wait_until="load")

        for theme_step in range(2):
            for tab_id in ("tab-1", "tab-2", "tab-3", "tab-4"):
                page.click(f'button[data-tab="{tab_id}"]')
                dims = page.evaluate(
                    "() => ({sw: document.documentElement.scrollWidth,"
                    " iw: window.innerWidth})"
                )
                assert dims["sw"] <= dims["iw"] + 1, (
                    theme_step,
                    tab_id,
                    dims,
                )
            if theme_step == 0:
                page.click("#theme-toggle")

        browser.close()
    assert errors == []


def test_t5_2_explorer_degenerate_sim_and_agents_no_crash_or_nan(
    tmp_path: Path,
) -> None:
    """T5-2: Degenerate sim/agents fields render without crash or NaN."""
    playwright = pytest.importorskip("playwright.sync_api")
    from agoraiq.report_html import render_observatory_html

    data = _minimal_observatory_inputs()
    sim_dict = data["sim"].model_dump(mode="json")
    sim_dict["deliberation"] = {
        "milestones": [0, 2],
        "turns": [
            {
                "tick": 0,
                "world": "baseline",
                "agent_id": "ag_1",
                "persona_label": "Resident",
                "utterance": "Debating policy.",
                "source_doc_id": None,
                "frame_salience": {"INST_TRUST": 0.5},
            }
        ],
        "delta_frame_salience": {
            "INST_TRUST": -0.5,
            "ZERO_FRAME": 0,
            "NULL_FRAME": None,
        },
    }
    agents_dicts = [
        {
            "agent_id": "ag_zero",
            "persona_label": "ZeroBC",
            "initial_opinion": "bad",
            "conviction": 0.5,
            "bounded_confidence": 0.0,
            "primary_frames": ["INST_TRUST"],
            "empirical_quotes": [],
            "source_doc_ids": ["doc_1"],
        },
        {
            "agent_id": "ag_neg",
            "persona_label": "NegBC",
            "initial_opinion": -0.4,
            "conviction": 0.7,
            "bounded_confidence": -1.0,
            "primary_frames": ["INST_TRUST"],
            "empirical_quotes": [],
            "source_doc_ids": ["doc_1"],
        },
    ]

    html_out = render_observatory_html(
        corpus_records=data["corpus_records"],
        annotations=data["annotations"],
        irr=data["irr"],
        graph=data["graph"],
        agents=agents_dicts,
        sim=sim_dict,
    )
    html_path = tmp_path / "degenerate_explorer.html"
    html_path.write_text(html_out, encoding="utf-8")

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(html_path.as_uri(), wait_until="load")
        page.click('button[data-tab="tab-3"]')

        radii = page.evaluate(
            "() => Array.from(document.querySelectorAll("
            "'#agent-scatter-svg circle')).map(c => parseFloat("
            "c.getAttribute('r')))"
        )
        assert radii == [5.0, 5.0], radii

        bad_svg = page.evaluate(
            """() => {
              const bad = [];
              document.querySelectorAll('svg *').forEach(el => {
                ['cx','cy','r','d','x1','y1','x2','y2','x','y','width']
                  .forEach(attr => {
                    const v = el.getAttribute(attr);
                    if (v && (v.includes('NaN') || v.includes('Infinity'))) {
                      bad.push(attr + '=' + v);
                    }
                  });
              });
              return bad;
            }"""
        )
        browser.close()
    assert errors == []
    assert bad_svg == []


def test_t5_3_discourse_network_prototype_key_collision(
    tmp_path: Path,
) -> None:
    """T5-3: Prototype keys in network node/edge IDs never corrupt SVG."""
    playwright = pytest.importorskip("playwright.sync_api")
    charts_js = Path("src/agoraiq/web/static/charts.js").read_text(
        encoding="utf-8"
    )
    probe_html = tmp_path / "net_probe.html"
    probe_html.write_text(
        "<!DOCTYPE html><html><body><div id='host'></div>"
        f"<script>{charts_js}</script></body></html>",
        encoding="utf-8",
    )

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(probe_html.as_uri(), wait_until="load")
        result = page.evaluate(
            """() => {
              const host = document.getElementById('host');
              window.AgoraCharts.renderDiscourseNetwork(host, {
                nodes: [
                  {node_id: 'toString', node_type: 'actor',
                   label: 'toString', degree_centrality: 0.4},
                  {node_id: 'hasOwnProperty', node_type: 'frame',
                   label: 'hasOwnProperty', degree_centrality: 0.5}
                ],
                edges: [
                  {source: 'constructor', target: 'valueOf',
                   edge_type: 'co_occurrence', weight: 1},
                  {source: 'toString', target: 'hasOwnProperty',
                   edge_type: 'endorsement', weight: 2}
                ]
              });
              const bad = [];
              host.querySelectorAll('svg path, svg line').forEach(el => {
                ['d','x1','y1','x2','y2'].forEach(a => {
                  const v = el.getAttribute(a);
                  if (v && (v.includes('NaN') || v.includes('undefined'))) {
                    bad.push(a + '=' + v);
                  }
                });
              });
              return {
                bad: bad,
                lineCount: host.querySelectorAll('svg line').length,
                pathCount: host.querySelectorAll('svg path').length
              };
            }"""
        )
        browser.close()
    assert result["bad"] == []
    assert result["lineCount"] == 1
    assert result["pathCount"] == 0


def test_t5_4_trajectory_chart_single_point_and_extreme_floats(
    tmp_path: Path,
) -> None:
    """T5-4: Single-point, ±1e308, and partial trajectories stay finite."""
    playwright = pytest.importorskip("playwright.sync_api")
    charts_js = Path("src/agoraiq/web/static/charts.js").read_text(
        encoding="utf-8"
    )
    probe_html = tmp_path / "traj_probe.html"
    probe_html.write_text(
        "<!DOCTYPE html><html><body><div id='host'></div>"
        f"<script>{charts_js}</script></body></html>",
        encoding="utf-8",
    )

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(probe_html.as_uri(), wait_until="load")

        bad_attrs = page.evaluate(
            """() => {
              const cases = [
                {
                  ticks: 0,
                  baseline_trajectory: [{tick: 0, polarization_index: 0.4}],
                  counterfactual_trajectory: [
                    {tick: 0, polarization_index: 0.3}
                  ],
                  delta_polarization: -0.1
                },
                {
                  ticks: 2,
                  baseline_trajectory: [
                    {tick: 0, polarization_index: 1e308},
                    {tick: 2, polarization_index: -1e308}
                  ],
                  counterfactual_trajectory: [
                    {tick: 0, polarization_index: -1e308},
                    {tick: 2, polarization_index: 1e308}
                  ],
                  delta_polarization: 0.0
                },
                {
                  ticks: 2,
                  baseline_trajectory: [{tick: 0, polarization_index: 0.5}],
                  counterfactual_trajectory: [],
                  delta_polarization: -0.2
                }
              ];
              const host = document.getElementById('host');
              const bad = [];
              cases.forEach((sim, idx) => {
                window.AgoraCharts.renderTrajectoryChart(host, sim, {
                  showScrubber: true,
                  showExport: false
                });
                const playBtn = host.querySelector('.agora-play-btn');
                if (playBtn) { playBtn.click(); playBtn.click(); }
                const slider = host.querySelector('input[type="range"]');
                if (slider) {
                  slider.dispatchEvent(new Event('input'));
                }
                const svg = host.querySelector('svg');
                if (svg) {
                  svg.dispatchEvent(new MouseEvent('mousemove', {
                    clientX: 120, clientY: 60
                  }));
                  svg.dispatchEvent(new MouseEvent('click', {
                    clientX: 120, clientY: 60
                  }));
                }
                host.querySelectorAll('svg *').forEach(el => {
                  ['d','x1','y1','x2','y2','cx','cy','x','y','width','points']
                    .forEach(a => {
                      const v = el.getAttribute(a);
                      if (v && (v.includes('NaN') || v.includes('Infinity'))) {
                        bad.push('case' + idx + ':' + a + '=' + v);
                      }
                    });
                });
              });
              return bad;
            }"""
        )
        browser.close()
    assert errors == []
    assert bad_attrs == []


def test_t5_5_ablation_chart_zero_negative_null_and_extreme_values(
    tmp_path: Path,
) -> None:
    """T5-5: Ablation chart handles zero, negative, null, and 1e308 cells."""
    playwright = pytest.importorskip("playwright.sync_api")
    charts_js = Path("src/agoraiq/web/static/charts.js").read_text(
        encoding="utf-8"
    )
    probe_html = tmp_path / "abl_probe.html"
    probe_html.write_text(
        "<!DOCTYPE html><html><body><div id='host'></div>"
        f"<script>{charts_js}</script></body></html>",
        encoding="utf-8",
    )

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(probe_html.as_uri(), wait_until="load")
        result = page.evaluate(
            """() => {
              const host = document.getElementById('host');
              window.AgoraCharts.renderAblationChart(host, {
                cells: [
                  null,
                  {
                    condition_id: 'z',
                    mean_delta_polarization: 0,
                    ci95_delta_polarization: 0
                  },
                  {
                    condition_id: 'neg',
                    mean_delta_polarization: -0.5,
                    ci95_delta_polarization: 0.25
                  },
                  {
                    condition_id: 'huge',
                    mean_delta_polarization: 1e308,
                    ci95_delta_polarization: 1e308
                  }
                ]
              });
              const bad = [];
              host.querySelectorAll('svg *').forEach(el => {
                ['x','y','width','x1','x2','y1','y2','cx','cy'].forEach(a => {
                  const v = el.getAttribute(a);
                  if (v && (v.includes('NaN') || v.includes('Infinity'))) {
                    bad.push(a + '=' + v);
                  }
                });
              });
              const widths = Array.from(
                host.querySelectorAll('svg .agora-ablation-row rect')
              ).map(r => parseFloat(r.getAttribute('width')));
              const hmCells = host.querySelectorAll('.agora-heatmap-cell')
                .length;
              return {bad: bad, widths: widths, hmCells: hmCells};
            }"""
        )
        browser.close()
    assert result["bad"] == []
    assert all(w > 0 for w in result["widths"])
    assert result["hmCells"] >= 1


def test_t5_6_restricted_localstorage_and_theme_priority(
    tmp_path: Path,
) -> None:
    """T5-6: SecurityError localStorage & stored light vs dark priority."""
    playwright = pytest.importorskip("playwright.sync_api")
    from agoraiq.report_html import render_observatory_html

    data = _minimal_observatory_inputs()
    html_path = tmp_path / "ls_explorer.html"
    html_path.write_text(render_observatory_html(**data), encoding="utf-8")

    block_ls_script = (
        "Object.defineProperty(window, 'localStorage', {"
        "  get() { throw new DOMException('Blocked', 'SecurityError'); }"
        "});"
    )

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()

        # 1. Restricted localStorage on explorer.html
        ctx1 = browser.new_context()
        ctx1.add_init_script(block_ls_script)
        p1 = ctx1.new_page()
        errs1: list[str] = []
        p1.on("pageerror", lambda e: errs1.append(str(e)))
        p1.goto(html_path.as_uri(), wait_until="load")
        t0 = p1.evaluate("document.documentElement.getAttribute('data-theme')")
        p1.click("#theme-toggle")
        t1 = p1.evaluate("document.documentElement.getAttribute('data-theme')")
        p1.click("#theme-toggle")
        t2 = p1.evaluate("document.documentElement.getAttribute('data-theme')")
        assert (t0, t1, t2) == ("light", "dark", "light")
        assert errs1 == []
        ctx1.close()

        # 2. Restricted localStorage on live agora serve
        with _live_workbench_server(tmp_path / "ws") as base_url:
            ctx2 = browser.new_context()
            ctx2.add_init_script(block_ls_script)
            p2 = ctx2.new_page()
            errs2: list[str] = []
            p2.on("pageerror", lambda e: errs2.append(str(e)))
            p2.goto(base_url, wait_until="networkidle")
            w0 = p2.evaluate(
                "document.documentElement.getAttribute('data-theme')"
            )
            p2.click("#theme-toggle")
            w1 = p2.evaluate(
                "document.documentElement.getAttribute('data-theme')"
            )
            p2.click("#theme-toggle")
            w2 = p2.evaluate(
                "document.documentElement.getAttribute('data-theme')"
            )
            assert (w0, w1, w2) == ("light", "dark", "light")
            assert errs2 == []
            ctx2.close()

        # 3. Stored "light" takes precedence over pre-set data-theme="dark"
        charts_js = Path("src/agoraiq/web/static/charts.js").read_text(
            encoding="utf-8"
        )
        prio_html = tmp_path / "prio.html"
        prio_html.write_text(
            "<!DOCTYPE html><html data-theme='dark'><body>"
            "<button id='btn'></button>"
            f"<script>{charts_js}</script></body></html>",
            encoding="utf-8",
        )
        p3 = browser.new_page()
        p3.add_init_script(
            "window.localStorage.setItem('agoraiq-theme', 'light');"
        )
        p3.goto(prio_html.as_uri(), wait_until="load")
        resolved = p3.evaluate(
            "() => window.AgoraCharts.initThemeToggle("
            "document.getElementById('btn'))"
        )
        attr = p3.evaluate(
            "document.documentElement.getAttribute('data-theme')"
        )
        assert resolved == "light"
        assert attr == "light"
        browser.close()


def test_t5_7_workbench_422_error_ux_and_irr_adjudication_needed_matching(
    tmp_path: Path,
) -> None:
    """T5-7: 422 validation UX (no [object Object]) & doc_id:code_id match."""
    playwright = pytest.importorskip("playwright.sync_api")

    with _live_workbench_server(tmp_path) as base_url:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(base_url, wait_until="networkidle")

            # (a) Trigger FastAPI 422 via ticks=0
            page.fill("#run-ticks", "0")
            page.click("#launch-run-btn")
            page.wait_for_function(
                "() => (document.getElementById('run-status').textContent"
                " || '').includes('Error')"
            )
            status_txt = page.text_content("#run-status") or ""
            assert "[object Object]" not in status_txt
            assert "ticks" in status_txt.lower() or "greater" in status_txt

            # (b) Verify IRR adjudication_needed doc_id:code_id matching
            page.route(
                re.compile(r"/api/runs(\?.*)?$"),
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(
                        [
                            {
                                "run_id": "mock_adj_run",
                                "goal": "Mock IRR check",
                                "status": "completed",
                                "topology": "echo_chamber",
                                "seed": 42,
                                "cohens_kappa": 0.5,
                                "delta_polarization": -0.05,
                            }
                        ]
                    ),
                ),
            )
            page.route(
                "**/api/runs/mock_adj_run",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(
                        {
                            "run_id": "mock_adj_run",
                            "status": "completed",
                            "topology": "echo_chamber",
                            "seed": 42,
                            "corpus": [
                                {
                                    "doc_id": "01_hearing",
                                    "sanitized_text": "Audit AI systems.",
                                }
                            ],
                            "annotations": [
                                {
                                    "doc_id": "01_hearing",
                                    "code_id": "INST_TRUST",
                                    "coder_id": "coder_a",
                                    "quote": "Audit AI",
                                    "stance": 0.40,
                                    "confidence": 0.9,
                                    "rationale": "a",
                                },
                                {
                                    "doc_id": "01_hearing",
                                    "code_id": "INST_TRUST",
                                    "coder_id": "coder_b",
                                    "quote": "Audit AI",
                                    "stance": 0.35,
                                    "confidence": 0.9,
                                    "rationale": "b",
                                },
                            ],
                            "irr": {
                                "cohens_kappa": 0.5,
                                "krippendorffs_alpha": 0.5,
                                "percent_agreement": 0.5,
                                "adjudication_needed": [
                                    "01_hearing:INST_TRUST"
                                ],
                            },
                            "graph": {"nodes": [], "edges": []},
                            "agents": [],
                            "simulation": {
                                "ticks": 5,
                                "delta_polarization": -0.05,
                                "baseline_trajectory": [],
                                "counterfactual_trajectory": [],
                            },
                        }
                    ),
                ),
            )
            page.route(
                "**/api/runs/mock_adj_run/adjudications",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(
                        {"run_id": "mock_adj_run", "adjudications": []}
                    ),
                ),
            )
            page.click("#refresh-all-btn")
            page.wait_for_selector("#runs-table-host button")
            page.locator("#runs-table-host button").first.click()
            page.click('button[data-tab="adjudication"]')
            page.wait_for_selector("#adj-queue-host .adj-card")
            card_txt = page.text_content("#adj-queue-host") or ""
            assert "01_hearing" in card_txt
            assert "INST_TRUST" in card_txt
            # KPI card should count 1 disagreement despite stanceGap=0.05
            kpi_txt = page.text_content("#adj-kpis") or ""
            assert "1" in kpi_txt
            browser.close()


def test_t5_8_adversarial_xss_and_breakout_all_secondary_surfaces(
    tmp_path: Path,
) -> None:
    """T5-8: Breakout/XSS payloads across all surfaces never execute."""
    playwright = pytest.importorskip("playwright.sync_api")
    from agoraiq.report_html import render_observatory_html

    xss = (
        "</script></style>\u2028\u2029"
        "<svg onload=window.__xss=1>__SHARED_CHARTS_JS__"
    )
    data = _minimal_observatory_inputs()
    data["corpus_records"][0]["doc_id"] = xss
    data["corpus_records"][0]["sanitized_text"] = xss
    for ann in data["annotations"]:
        ann.doc_id = xss
        ann.code_id = xss
        ann.quote = xss
        ann.rationale = xss
    data["irr"].adjudication_needed = [f"{xss}:{xss}"]
    data["graph"].nodes[0].label = xss
    data["graph"].nodes[1].label = xss
    data["agents"][0].persona_label = xss
    data["agents"][0].empirical_quotes = [xss]
    data["agents"][0].source_doc_id = xss

    ablation_dict = {
        "cells": [
            {
                "condition_id": xss,
                "grounded": True,
                "topology": xss,
                "dynamics_model": xss,
                "intervention_strategy": xss,
                "mean_delta_polarization": -0.1,
                "ci95_delta_polarization": 0.02,
                "num_seeds": 2,
            }
        ]
    }
    eval_dict = {
        "dataset_id": xss,
        "telemetry": [{"model": xss, "error": xss}],
    }

    html_out = render_observatory_html(
        **data,
        ablation=ablation_dict,
        evaluation=eval_dict,
    )
    baseline_html = render_observatory_html(**_minimal_observatory_inputs())
    expected_scripts = len(
        re.findall(r"<script\b", baseline_html, flags=re.IGNORECASE)
    )
    script_tags = re.findall(r"<script\b", html_out, flags=re.IGNORECASE)
    assert len(script_tags) == expected_scripts

    html_path = tmp_path / "xss_explorer.html"
    html_path.write_text(html_out, encoding="utf-8")

    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda m: errors.append(m.text) if m.type == "error" else None,
        )
        page.goto(html_path.as_uri(), wait_until="load")
        for tab_id in ("tab-1", "tab-2", "tab-3", "tab-4"):
            page.click(f'button[data-tab="{tab_id}"]')
        page.click('button[data-tab="tab-2"]')
        node = page.locator("#net-svg circle").first
        if node.count() > 0 and node.is_visible():
            node.click()
        page.click('button[data-tab="tab-3"]')
        quote_btn = page.locator("#agent-table .cite-btn").first
        if quote_btn.count() > 0 and quote_btn.is_visible():
            quote_btn.click()
        xss_flag = page.evaluate("() => window.__xss")
        browser.close()
    assert xss_flag is None
    assert errors == []
