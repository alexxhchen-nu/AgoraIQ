"""Tier 4 E2E Tests for AgoraIQ v0.4.0 — Real-World Researcher Workflows.

Implements all 6 end-to-end researcher scenarios defined in ``TEST_INFRA.md``:
1. End-to-End IRR Adjudication, Immutable Re-Simulation & Air-Gapped Export
   (``municipal_ai_hearings``)
2. Live Counterfactual Parameter Sandbox Exploration (``climate_grid_forum``)
3. Legacy Pre-v0.4.0 Workspace Upgrade & Chained Provenance
   (``civic_housing_survey``)
4. Multi-Artifact Export & Standalone Observatory Audit
5. Headless Browser Multi-Viewport Light + Dark Audit (Playwright)
6. v0.4.0 Release Readiness Consistency

All ``agoraiq.*``, ``uvicorn``, and ``playwright`` imports are kept lazy inside
test methods/helpers so ``pytest --collect-only`` always succeeds cleanly.
"""

from __future__ import annotations

import json
import re
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
import tomllib
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest

from tests.e2e.helpers import (
    DYNAMICS_MODEL_NAMES,
    INTERVENTION_STRATEGY_NAMES,
    assert_air_gapped_html,
    assert_valid_simulation_result,
    sha256_file,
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


def _pick_distinct_pairs(
    run_detail: dict[str, Any],
    count: int = 4,
) -> list[tuple[str, str]]:
    """Collect up to ``count`` distinct ``(doc_id, code_id)`` pairs."""
    seen: list[tuple[str, str]] = []
    for ann in run_detail.get("annotations") or []:
        pair = (str(ann["doc_id"]), str(ann["code_id"]))
        if pair not in seen:
            seen.append(pair)
        if len(seen) >= count:
            break
    assert seen, "Expected at least one annotation pair in run detail"
    return seen


def _snapshot_hashes(directory: Path) -> dict[str, str]:
    """Map relative file paths under ``directory`` to SHA-256 hex digests."""
    return {
        str(p.relative_to(directory)): sha256_file(p)
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def _node_check(js_source: str, tmp_path: Path, filename: str) -> None:
    """Run ``node --check`` on JS source when ``node`` is installed."""
    node_bin = shutil.which("node")
    if not node_bin:
        return
    js_path = tmp_path / filename
    js_path.write_text(js_source, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, "--check", str(js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


def _create_pre_v040_v030_db(
    db_path: Path,
    run_id: str = "run_v030_scenario3",
) -> None:
    """Create a realistic pre-v0.4.0 (v0.3.0) SQLite provenance database."""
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
                "Legacy v0.3.0 civic study",
                "/tmp/legacy_civic_workspace",
                "echo_chamber",
                42,
                "COMPLETED",
                0.76,
                -0.05,
                None,
                None,
                "2026-11-15T10:00:00+00:00",
                "2026-11-15T10:02:00+00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def _live_workbench_server(
    workspace_dir: Path,
    db_path: Path,
) -> Iterator[str]:
    """Start an ephemeral live ``agora serve`` FastAPI app on 127.0.0.1."""
    import uvicorn

    from agoraiq.storage import ProvenanceStorage
    from agoraiq.web.api import create_app

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    storage = ProvenanceStorage(db_path=db_path)
    app = create_app(storage=storage, workspace_root=workspace_dir)
    config = uvicorn.Config(
        app, host="127.0.0.1", port=port, log_level="error"
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 8.0
    ready = False
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                f"{base_url}/api/health", timeout=0.5
            ) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.1)

    if not ready:
        server.should_exit = True
        thread.join(timeout=3)
        raise RuntimeError(f"Live workbench failed to start on {base_url}")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


class TestV040ResearchScenarios:
    """Full end-to-end researcher workflows for AgoraIQ v0.4.0."""

    def test_scenario_1_irr_adjudication_immutable_resimulation_and_export(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        from agoraiq.models import ActionType, RiskLevel, WorkflowStep
        from agoraiq.verifier import verify_step_execution

        client = web_client_factory()
        run_resp = client.post(
            "/api/runs",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 10,
                "seed": 42,
            },
        )
        assert run_resp.status_code == 200, run_resp.text
        parent = run_resp.json()
        parent_id = parent["run_id"]
        parent_dir = Path(parent["target_directory"])

        detail = client.get(f"/api/runs/{parent_id}").json()
        assert len(detail["corpus"]) > 0
        assert len(detail["annotations"]) > 0
        assert isinstance(detail["graph"], dict)
        assert len(detail["agents"]) > 0

        pairs = _pick_distinct_pairs(detail, count=4)
        decisions_spec = [
            ("accept_coder_a", None, "Accept Coder A rationale"),
            ("accept_coder_b", None, "Accept Coder B rationale"),
            ("reject", None, "Reject noisy span"),
            ("custom", 0.8, "Resolved consensus stance"),
        ]
        batch = []
        for idx, (doc_id, code_id) in enumerate(pairs):
            dec, stance, note = decisions_spec[idx % len(decisions_spec)]
            batch.append(
                {
                    "doc_id": doc_id,
                    "code_id": code_id,
                    "decision": dec,
                    "resolved_stance": stance,
                    "note": note,
                }
            )

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={"adjudications": batch},
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text
        adj_file = parent_dir / "agoraiq_output" / "adjudications.json"
        assert adj_file.exists()

        parent_hashes_before = _snapshot_hashes(parent_dir)
        parent_record_before = client.get(f"/api/runs/{parent_id}").json()

        resim_resp = client.post(
            f"/api/runs/{parent_id}/resimulate",
            json={"ticks": 10, "seed": 42},
        )
        assert resim_resp.status_code in (200, 201), resim_resp.text
        resim = resim_resp.json()
        child_id = resim["new_run_id"]
        assert resim["parent_run_id"] == parent_id
        assert child_id != parent_id
        assert resim["applied_adjudications"] >= 1

        # Compare parent vs child
        cmp_resp = client.post(
            "/api/compare",
            json={"run_ids": [parent_id, child_id]},
        )
        assert cmp_resp.status_code == 200, cmp_resp.text
        assert len(cmp_resp.json()["runs"]) == 2

        # Verify parent run 100% immutable
        assert _snapshot_hashes(parent_dir) == parent_hashes_before
        parent_record_after = client.get(f"/api/runs/{parent_id}").json()
        assert (
            parent_record_after["delta_polarization"]
            == parent_record_before["delta_polarization"]
        )
        assert (
            parent_record_after["updated_at"]
            == parent_record_before["updated_at"]
        )

        # Export child explorer.html and audit with node --check + verifier
        html_resp = client.get(f"/api/runs/{child_id}/export/html")
        md_resp = client.get(f"/api/runs/{child_id}/export/markdown")
        assert html_resp.status_code == 200
        assert md_resp.status_code == 200
        html_doc = html_resp.text
        assert_air_gapped_html(html_doc)
        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        _node_check(scripts[0], tmp_path, "scenario1_explorer.js")

        exp_html = tmp_path / "scenario1_explorer.html"
        exp_md = tmp_path / "scenario1_report.md"
        exp_html.write_text(html_doc, encoding="utf-8")
        exp_md.write_text(md_resp.text, encoding="utf-8")
        step = WorkflowStep(
            step_id=5,
            title="Export",
            action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
            risk_level=RiskLevel.WRITE_SAFE,
            description="Scenario 1 export verification",
        )
        ver = verify_step_execution(
            step,
            {
                "replication_report_path": str(exp_md),
                "explorer_html_path": str(exp_html),
            },
        )
        assert ver.verified is True, ver.message

    def test_scenario_2_live_counterfactual_sandbox_exploration(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        client = web_client_factory()
        deltas: dict[tuple[str, str], float] = {}
        for idx, dyn in enumerate(DYNAMICS_MODEL_NAMES):
            strat = INTERVENTION_STRATEGY_NAMES[idx]
            payload_req = {
                "dataset_id": "climate_grid_forum",
                "dynamics_model": dyn,
                "intervention_strategy": strat,
                "topology": "echo_chamber",
                "ticks": 12,
                "seed": 42,
                "shock_tick": 3 + idx,
                "duration_ticks": 2,
                "rewire_bridges": 2 + idx,
            }
            r1 = client.post("/api/simulate/preview", json=payload_req)
            r2 = client.post("/api/simulate/preview", json=payload_req)
            assert r1.status_code == 200, r1.text
            assert r2.status_code == 200, r2.text
            p1, p2 = r1.json(), r2.json()
            _assert_valid_simulation_payload(
                p1, expected_ticks=12, expected_model=dyn
            )
            assert p1["delta_polarization"] == p2["delta_polarization"]
            assert p1["intervention"]["target_tick"] == 3 + idx
            assert p1["intervention"]["strategy"] == strat
            deltas[(dyn, strat)] = float(p1["delta_polarization"])

        assert len(deltas) == 4
        assert len(set(round(v, 6) for v in deltas.values())) >= 2

    def test_scenario_3_legacy_workspace_upgrade_and_chained_provenance(
        self,
        web_client_factory: Callable[..., Any],
        workspace_dir: Path,
        tmp_path: Path,
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        legacy_db = tmp_path / "scenario3_v030.db"
        _create_pre_v040_v030_db(legacy_db, run_id="run_v030_scenario3")

        storage = ProvenanceStorage(db_path=legacy_db)
        legacy_rec = storage.get_run("run_v030_scenario3")
        assert legacy_rec is not None
        assert legacy_rec.parent_run_id is None

        client = web_client_factory(root=workspace_dir, db=legacy_db)
        parent_resp = client.post(
            "/api/runs",
            json={
                "dataset_id": "civic_housing_survey",
                "topology": "echo_chamber",
                "ticks": 8,
                "seed": 42,
            },
        )
        assert parent_resp.status_code == 200, parent_resp.text
        parent_id = parent_resp.json()["run_id"]
        detail = client.get(f"/api/runs/{parent_id}").json()
        doc_id, code_id = _pick_distinct_pairs(detail, count=1)[0]

        adj_resp = client.post(
            f"/api/runs/{parent_id}/adjudications",
            json={
                "adjudications": [
                    {
                        "doc_id": doc_id,
                        "code_id": code_id,
                        "decision": "accept_coder_a",
                        "note": "Scenario 3 upgrade adjudication",
                    }
                ]
            },
        )
        assert adj_resp.status_code in (200, 201), adj_resp.text

        resim_resp = client.post(f"/api/runs/{parent_id}/resimulate", json={})
        assert resim_resp.status_code in (200, 201), resim_resp.text
        child_id = resim_resp.json()["new_run_id"]

        child_detail = client.get(f"/api/runs/{child_id}").json()
        assert child_detail["parent_run_id"] == parent_id

        runs_map = {r["run_id"]: r for r in client.get("/api/runs").json()}
        assert "run_v030_scenario3" in runs_map
        assert runs_map["run_v030_scenario3"]["parent_run_id"] is None
        assert runs_map[child_id]["parent_run_id"] == parent_id

    def test_scenario_4_multi_artifact_export_and_standalone_observatory_audit(
        self,
        web_client_factory: Callable[..., Any],
        tmp_path: Path,
    ) -> None:
        client = web_client_factory()
        run_resp = client.post(
            "/api/runs",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "watts_strogatz",
                "ticks": 8,
                "seed": 42,
            },
        )
        assert run_resp.status_code == 200, run_resp.text
        run_id = run_resp.json()["run_id"]

        for fmt in ("json", "csv", "html", "markdown"):
            resp = client.get(f"/api/runs/{run_id}/export/{fmt}")
            assert resp.status_code == 200, f"Export {fmt} failed"
            assert len(resp.text.strip()) > 0
            if fmt == "json":
                assert json.loads(resp.text)["run_id"] == run_id

        html_doc = client.get(f"/api/runs/{run_id}/export/html").text
        assert_air_gapped_html(html_doc)
        assert "https://" not in html_doc.lower()
        http_urls = re.findall(r"http://[^\s'\"<>]+", html_doc)
        assert http_urls == ["http://www.w3.org/2000/svg"]

        scripts = re.findall(
            r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
        )
        assert len(scripts) == 1
        assert "innerHTML" not in scripts[0]
        assert "AgoraCharts" in scripts[0]
        assert "data-theme" in html_doc
        assert "tabular-nums" in html_doc
        _node_check(scripts[0], tmp_path, "scenario4_observatory.js")

    def test_scenario_5_playwright_multi_viewport_light_dark_audit(
        self,
        workspace_dir: Path,
        db_path: Path,
        web_client_factory: Callable[..., Any],
    ) -> None:
        pw_mod = pytest.importorskip("playwright.sync_api")

        # Seed a real run so explorer.html exists on disk and workbench has data
        client = web_client_factory()
        run_resp = client.post(
            "/api/runs",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 8,
                "seed": 42,
            },
        )
        assert run_resp.status_code == 200, run_resp.text
        run_dir = Path(run_resp.json()["target_directory"])
        explorer_files = sorted(
            (run_dir / "agoraiq_output").glob("explorer*.html")
        )
        assert explorer_files, "Expected explorer.html in agoraiq_output"
        explorer_url = explorer_files[-1].resolve().as_uri()

        theme_selector = (
            "[data-theme-toggle], #theme-toggle, "
            "button[aria-label*='theme' i], "
            "button:has-text('Dark'), button:has-text('Light')"
        )

        with _live_workbench_server(workspace_dir, db_path) as base_url:
            with pw_mod.sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                try:
                    targets = [
                        ("explorer", explorer_url, False),
                        ("workbench", f"{base_url}/", True),
                    ]
                    viewports = [(1440, 900), (390, 844)]
                    for label, url, is_http in targets:
                        for width, height in viewports:
                            ctx = browser.new_context(
                                viewport={"width": width, "height": height}
                            )
                            try:
                                page = ctx.new_page()
                                console_errors: list[str] = []
                                page_errors: list[str] = []
                                external_reqs: list[str] = []

                                page.on(
                                    "console",
                                    lambda m: (
                                        console_errors.append(m.text)
                                        if m.type == "error"
                                        else None
                                    ),
                                )
                                page.on(
                                    "pageerror",
                                    lambda e: page_errors.append(str(e)),
                                )

                                def _check_req(
                                    req: Any,
                                    allowed_origin: str = base_url,
                                    sink: list[str] = external_reqs,
                                ) -> None:
                                    rurl = req.url
                                    if not rurl.startswith(
                                        (
                                            allowed_origin,
                                            "file://",
                                            "data:",
                                            "blob:",
                                        )
                                    ):
                                        sink.append(rurl)

                                page.on("request", _check_req)
                                page.goto(url, wait_until="networkidle")

                                if is_http:
                                    theme_now = page.evaluate(
                                        "() => document.documentElement"
                                        ".getAttribute('data-theme')"
                                    )
                                    assert theme_now == "dark"
                                    assert (
                                        page.locator("#theme-toggle").count()
                                        == 0
                                    )
                                    no_overflow_dark = page.evaluate(
                                        "() => document.documentElement"
                                        ".scrollWidth <= window.innerWidth + 1"
                                    )
                                    assert no_overflow_dark, (
                                        f"Horizontal overflow in {label} Dark "
                                        f"{width}x{height}"
                                    )
                                    page.reload(wait_until="networkidle")
                                    persisted = page.evaluate(
                                        "() => document.documentElement"
                                        ".getAttribute('data-theme')"
                                    )
                                    assert persisted == "dark"
                                else:
                                    no_overflow_light = page.evaluate(
                                        "() => document.documentElement"
                                        ".scrollWidth <= window.innerWidth + 1"
                                    )
                                    assert no_overflow_light
                                    toggle = page.locator(theme_selector).first
                                    assert toggle.count() >= 1
                                    toggle.click()
                                    theme_after = page.evaluate(
                                        "() => document.documentElement"
                                        ".getAttribute('data-theme')"
                                    )
                                    assert theme_after == "dark"
                                    no_overflow_dark = page.evaluate(
                                        "() => document.documentElement"
                                        ".scrollWidth <= window.innerWidth + 1"
                                    )
                                    assert no_overflow_dark
                                    page.locator(theme_selector).first.click()
                                    theme_back = page.evaluate(
                                        "() => document.documentElement"
                                        ".getAttribute('data-theme')"
                                    )
                                    assert theme_back == "light"

                                # Exercise view tabs on desktop
                                if width == 1440:
                                    tabs = page.locator("[data-tab]")
                                    tab_count = tabs.count()
                                    min_tabs = 5 if is_http else 4
                                    assert tab_count >= min_tabs, (
                                        f"Expected >={min_tabs} tabs in "
                                        f"{label}, got {tab_count}"
                                    )
                                    for i in range(tab_count):
                                        tabs.nth(i).click()

                                assert console_errors == [], (
                                    f"{label} {width}x{height} console "
                                    f"errors: {console_errors}"
                                )
                                assert page_errors == [], (
                                    f"{label} {width}x{height} page errors: "
                                    f"{page_errors}"
                                )
                                assert external_reqs == [], (
                                    f"{label} {width}x{height} external "
                                    f"requests: {external_reqs}"
                                )
                            finally:
                                ctx.close()
                finally:
                    browser.close()

    def test_scenario_6_v040_release_readiness_consistency(
        self,
        web_client_factory: Callable[..., Any],
    ) -> None:
        import agoraiq

        repo_root = Path(__file__).resolve().parents[2]
        pyproject_path = repo_root / "pyproject.toml"
        pyproject_data = tomllib.loads(
            pyproject_path.read_text(encoding="utf-8")
        )
        assert pyproject_data["project"]["version"] == "0.6.0"
        assert agoraiq.__version__ == "0.6.0"

        client = web_client_factory()
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["version"] == "0.6.0"

        index_html = client.get("/").text
        assert "0.6.0" in index_html
