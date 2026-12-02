"""Unit, integration, and Playwright tests for the v0.4.0 5-view workbench."""

from __future__ import annotations

import re
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app


def sync_playwright():
    """Lazily import Playwright sync API, skipping cleanly if absent."""
    return pytest.importorskip("playwright.sync_api").sync_playwright()


REPO_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = REPO_ROOT / "src" / "agoraiq" / "web" / "static"


def _make_app(workspace: Path):
    storage = ProvenanceStorage(workspace / "provenance.db")
    return create_app(storage=storage, workspace_root=workspace)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextmanager
def _live_workbench_server(workspace: Path) -> Iterator[str]:
    """Start a real uvicorn server bound to an ephemeral localhost port."""
    app = _make_app(workspace)
    port = _free_port()
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="error",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10.0
    while time.time() < deadline:
        if server.started:
            break
        time.sleep(0.05)
    assert server.started, "uvicorn workbench server failed to start"

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


# ---------------------------------------------------------------------------
# 1. Static asset hygiene & non-regression checks
# ---------------------------------------------------------------------------


def test_workbench_index_html_loads_shared_assets_and_five_views(
    tmp_path: Path,
) -> None:
    app = _make_app(tmp_path)
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "no-store" in resp.headers.get("cache-control", "").lower()

    html = resp.text
    assert "<!doctype html>" in html.lower()
    assert 'data-theme="light"' in html

    # Shared zero-build assets in required load order
    idx_tokens = html.index("/static/tokens.css")
    idx_styles = html.index("/static/styles.css")
    idx_charts = html.index("/static/charts.js")
    idx_app = html.index("/static/app.js")
    assert idx_tokens < idx_styles
    assert idx_charts < idx_app

    # Exactly 5 distinct data-tab buttons
    tabs = re.findall(r'data-tab\s*=\s*["\']([^"\']+)["\']', html)
    assert tabs == ["studio", "observatory", "network", "adjudication", "lab"]

    # Accessible theme toggle
    assert 'id="theme-toggle"' in html
    assert 'data-theme-toggle="1"' in html
    assert "theme" in html.lower()

    # Zero external URLs
    assert "http://" not in html.lower()
    assert "https://" not in html.lower()
    assert "//cdn" not in html.lower()

    studio = html.split('id="tab-studio"', 1)[1].split(
        'id="tab-observatory"', 1
    )[0]
    assert 'id="studio-setup"' in studio
    assert 'id="studio-results"' in studio
    assert "eyebrow" not in studio
    launch_row = studio.split('class="actions-row run-launch"', 1)[1]
    assert "run-warn-names" not in launch_row.split("</div>", 1)[0]
    assert 'id="active-run-label"' in html
    assert "topbar-kappa-label" not in html


def test_workbench_styles_css_tokens_and_dark_safety(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    client = TestClient(app)
    resp = client.get("/static/styles.css")
    assert resp.status_code == 200
    assert "no-store" in resp.headers.get("cache-control", "").lower()

    css = resp.text
    assert "--bg: #FAF9F6" in css
    assert ':root:not([data-theme="dark"])' in css
    assert "http://" not in css.lower()
    assert "https://" not in css.lower()
    assert "@import" not in css.lower()
    font_urls = re.findall(r"url\(['\"]?([^'\")]+)['\"]?\)", css)
    assert font_urls, "expected self-hosted local font URLs in styles.css"
    for font_url in font_urls:
        assert re.fullmatch(r"/static/fonts/[a-z0-9-]+\.woff2", font_url), (
            f"unexpected non-local CSS url(): {font_url}"
        )
    assert client.get(font_urls[0]).status_code == 200
    assert client.get("/static/fonts/not-allowed.woff2").status_code == 404
    assert "#ffffff" not in css.lower()
    assert "@media (max-width: 900px)" in css
    assert "@media (max-width: 520px)" in css


def test_workbench_app_js_non_regression_and_syntax(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    client = TestClient(app)
    resp = client.get("/static/app.js")
    assert resp.status_code == 200
    assert "no-store" in resp.headers.get("cache-control", "").lower()

    js = resp.text
    # Hard non-regression markers
    assert "apiJson" in js
    assert "function parseIntOr(" in js
    assert 'parseIntOr("run-seed", 42)' in js
    assert 'parseIntOr("prev-seed", 42)' in js

    # Zero innerHTML anywhere (even comments) and zero external URLs
    assert "innerhtml" not in js.lower()
    assert "http://" not in js.lower()
    assert "https://" not in js.lower()

    # Shared chart suite & v0.4.0 endpoints wired
    for symbol in (
        "AgoraCharts.initThemeToggle",
        "AgoraCharts.renderTrajectoryChart",
        "AgoraCharts.renderDiscourseNetwork",
        "AgoraCharts.renderAblationChart",
        "/api/simulate/preview",
        "/adjudications",
        "/resimulate",
    ):
        assert symbol in js

    proc = subprocess.run(
        ["node", "--check", str(STATIC_DIR / "app.js")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_workbench_irb_panel_expands_samples_by_document(
    tmp_path: Path,
) -> None:
    """IRB Studio panel must use expandable per-document sample rows."""
    app = _make_app(tmp_path)
    client = TestClient(app)
    js = client.get("/static/app.js").text
    css = client.get("/static/styles.css").text

    assert 'mkEl("details"' in js
    assert 'mkEl("summary"' in js
    assert "irb-doc-details" in js
    assert "irb-doc-summary" in js
    assert "irb-doc-samples" in js
    # Flat one-line by-doc join is replaced by expandable bodies.
    assert 'entry.samples.slice(0, 3).join(", ")' not in js
    assert "irb-doc-details" in css
    assert "irb-doc-summary" in css

    proc = subprocess.run(
        ["node", "--check", str(STATIC_DIR / "app.js")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_workbench_a11y_mobile_and_dead_hook_hygiene(tmp_path: Path) -> None:
    """Guard focus outlines, native agent buttons, mobile layout, dead hooks."""
    app = _make_app(tmp_path)
    client = TestClient(app)
    styles = client.get("/static/styles.css").text
    tokens = client.get("/static/tokens.css").text
    js = client.get("/static/app.js").text

    focus_block = styles.split(".export-menu-item:focus-visible", 1)[1].split(
        "}", 1
    )[0]
    assert "outline: none" not in focus_block

    mobile_520 = styles.split("@media (max-width: 520px)", 1)[1]
    assert "position: fixed" not in mobile_520
    assert ".wrap {" not in mobile_520
    assert "padding: 8px 2px 9px" not in mobile_520

    assert "160ms ease" not in tokens

    assert 'mkEl("button", "agent-card")' in js
    assert 'mkEl("div", "agent-card")' not in js
    assert "topbar-kappa-label" not in js
    assert "topbar-delta-label" not in js


def test_workbench_dynamic_bilingual_i18n_coverage(tmp_path: Path) -> None:
    """Dynamic JS UI strings must use t() with 1:1 EN/ZH dictionary parity."""
    app = _make_app(tmp_path)
    client = TestClient(app)
    js = client.get("/static/app.js").text

    assert "function t(" in js
    assert 't("opt_" + id)' in js
    assert 'labelKey: "dec_accept_coder_a"' in js
    assert 't("btn_load_runner")' in js
    assert 't("btn_open_sandbox")' in js
    assert 't("col_run_lineage")' in js
    assert 't("irb_summary_title")' in js
    assert 't("kpi_dynamics")' in js
    assert 't("world_baseline")' in js
    assert 't("world_counterfactual")' in js
    assert "rerenderActiveViews(" in js

    en_block = js.split("var I18N_EN = {", 1)[1].split("};", 1)[0]
    zh_block = js.split("var I18N_ZH = {", 1)[1].split("};", 1)[0]
    en_keys = set(re.findall(r"^\s*([a-z0-9_]+)\s*:", en_block, re.MULTILINE))
    zh_keys = set(re.findall(r"^\s*([a-z0-9_]+)\s*:", zh_block, re.MULTILINE))
    assert en_keys, "I18N_EN keys must not be empty"
    assert en_keys == zh_keys, (
        f"EN/ZH key mismatch: only_en={en_keys - zh_keys}, "
        f"only_zh={zh_keys - en_keys}"
    )


def test_workbench_ledger_flags_and_export_menu_polish(
    tmp_path: Path,
) -> None:
    """Ledger shows only active IRB chips and collapses export formats."""
    app = _make_app(tmp_path)
    client = TestClient(app)
    js = client.get("/static/app.js").text
    css = client.get("/static/styles.css").text

    # Active-only chips: do not unconditionally paint muted WARN/REDACT/OCR.
    assert "chip(\"WARN\", !!f.warn_names);" not in js
    assert "if (f.warn_names)" in js
    assert "if (f.redact_names)" in js
    assert "if (Number(f.ocr_count) > 0)" in js
    assert "export-menu" in js
    assert 'mkEl("details", "export-menu")' in js
    assert "export-menu" in css
    # When by_doc exists, skip duplicate corpus-level sample list.
    assert "Skip flat corpus samples when by_doc is present" in js

    proc = subprocess.run(
        ["node", "--check", str(STATIC_DIR / "app.js")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------------------
# 2. FastAPI TestClient integration flow
# ---------------------------------------------------------------------------


def test_workbench_end_to_end_api_flow(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    client = TestClient(app)

    run_resp = client.post(
        "/api/runs",
        json={
            "goal": "Workbench API integration test",
            "dataset_id": "municipal_ai_hearings",
            "topology": "echo_chamber",
            "dynamics_model": "hegselmann_krause",
            "intervention_strategy": "framing_shock",
            "ticks": 8,
            "seed": 42,
            "offline": True,
        },
    )
    assert run_resp.status_code == 200
    parent_id = run_resp.json()["run_id"]

    hydrated = client.get(f"/api/runs/{parent_id}")
    assert hydrated.status_code == 200
    run_data = hydrated.json()
    assert run_data["parent_run_id"] is None
    assert len(run_data["annotations"]) > 0
    assert len(run_data["agents"]) > 0
    assert run_data["graph"] is not None

    first_ann = run_data["annotations"][0]
    save_resp = client.post(
        f"/api/runs/{parent_id}/adjudications",
        json={
            "adjudications": [
                {
                    "doc_id": first_ann["doc_id"],
                    "code_id": first_ann["code_id"],
                    "decision": "accept_coder_a",
                    "note": "Verified in workbench integration test",
                }
            ]
        },
    )
    assert save_resp.status_code == 200
    assert len(save_resp.json()["adjudications"]) == 1

    resim_resp = client.post(
        f"/api/runs/{parent_id}/resimulate",
        json={"offline": True},
    )
    assert resim_resp.status_code == 200
    child_id = resim_resp.json()["new_run_id"]
    assert child_id != parent_id
    assert resim_resp.json()["parent_run_id"] == parent_id

    cmp_resp = client.post(
        "/api/compare",
        json={"run_ids": [parent_id, child_id]},
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["mode"] == "runs"
    assert len(cmp_resp.json()["runs"]) == 2


# ---------------------------------------------------------------------------
# 3. Live Playwright Headless Chromium Verification
# ---------------------------------------------------------------------------


def test_playwright_workbench_navigation_theme_and_responsive_audit(
    tmp_path: Path,
) -> None:
    with _live_workbench_server(tmp_path) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                # Seed a run via real HTTP endpoint
                api_ctx = browser.new_context()
                seed_resp = api_ctx.request.post(
                    f"{base_url}/api/runs",
                    data={
                        "goal": "Playwright audit run",
                        "dataset_id": "municipal_ai_hearings",
                        "topology": "echo_chamber",
                        "dynamics_model": "hegselmann_krause",
                        "intervention_strategy": "framing_shock",
                        "ticks": 8,
                        "seed": 42,
                        "offline": True,
                    },
                )
                assert seed_resp.status == 200
                api_ctx.close()

                for width, height in ((1440, 900), (390, 844)):
                    ctx = browser.new_context(
                        viewport={"width": width, "height": height}
                    )
                    page = ctx.new_page()
                    console_errors: list[str] = []
                    page_errors: list[str] = []
                    external_reqs: list[str] = []

                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text)
                        if msg.type == "error"
                        else None,
                    )
                    page.on(
                        "pageerror",
                        lambda err: page_errors.append(str(err)),
                    )
                    page.on(
                        "request",
                        lambda req: external_reqs.append(req.url)
                        if not req.url.startswith(
                            (base_url, "data:", "blob:")
                        )
                        else None,
                    )

                    page.goto(f"{base_url}/", wait_until="networkidle")

                    # Light mode overflow check
                    overflow_light = page.evaluate(
                        "document.documentElement.scrollWidth "
                        "<= window.innerWidth + 1"
                    )
                    assert overflow_light, (
                        f"Light overflow at {width}x{height}"
                    )

                    # Toggle Light -> Dark
                    toggle = page.locator("#theme-toggle")
                    assert toggle.count() == 1
                    assert (
                        page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"
                        )
                        == "light"
                    )
                    toggle.click()
                    assert (
                        page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"
                        )
                        == "dark"
                    )

                    # Dark mode overflow check
                    overflow_dark = page.evaluate(
                        "document.documentElement.scrollWidth "
                        "<= window.innerWidth + 1"
                    )
                    assert overflow_dark, f"Dark overflow at {width}x{height}"

                    # Persistence across reload
                    page.reload(wait_until="networkidle")
                    assert (
                        page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"
                        )
                        == "dark"
                    )

                    # Toggle Dark -> Light
                    page.locator("#theme-toggle").click()
                    assert (
                        page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"
                        )
                        == "light"
                    )

                    # Desktop tab switching across all 5 views
                    if width == 1440:
                        tabs = page.locator("[data-tab]")
                        assert tabs.count() == 5
                        for i in range(tabs.count()):
                            tabs.nth(i).click()
                            page.wait_for_timeout(100)

                    assert console_errors == [], console_errors
                    assert page_errors == [], page_errors
                    assert external_reqs == [], external_reqs
                    ctx.close()
            finally:
                browser.close()


def test_playwright_sandbox_network_adjudication_resim_and_lab(
    tmp_path: Path,
) -> None:
    with _live_workbench_server(tmp_path) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(
                    viewport={"width": 1440, "height": 900}
                )
                seed_resp = ctx.request.post(
                    f"{base_url}/api/runs",
                    data={
                        "goal": "Interactive workbench test run",
                        "dataset_id": "municipal_ai_hearings",
                        "topology": "echo_chamber",
                        "dynamics_model": "hegselmann_krause",
                        "intervention_strategy": "framing_shock",
                        "ticks": 8,
                        "seed": 42,
                        "offline": True,
                    },
                )
                assert seed_resp.status == 200
                parent_id = seed_resp.json()["run_id"]

                page = ctx.new_page()
                console_errors: list[str] = []
                page_errors: list[str] = []
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                page.goto(f"{base_url}/", wait_until="networkidle")

                # View 2: Live Counterfactual Parameter Sandbox
                page.locator('[data-tab="observatory"]').click()
                page.select_option("#prev-dynamics", "deffuant_weisbuch")
                page.select_option("#prev-intervention", "bridge_tie_injection")
                page.locator("#run-preview-btn").click()
                page.wait_for_selector("#preview-chart svg", timeout=5000)
                assert page.locator("#preview-kpis .kpi-card").count() >= 4
                assert (
                    page.locator("#deliberation-host .delib-card").count() >= 1
                )
                assert page.locator("#salience-host .salience-row").count() >= 1

                # View 3: Discourse Network & Agent Inspector
                page.locator('[data-tab="network"]').click()
                page.wait_for_selector("#network-chart svg", timeout=5000)
                roster_cards = page.locator("#agent-cards-host .agent-card")
                assert roster_cards.count() >= 1
                roster_cards.first.click()
                assert (
                    page.locator("#agent-inspector .inspector-title").count()
                    == 1
                )

                # View 4: IRR Adjudication Queue + Save + Re-simulate
                page.locator('[data-tab="adjudication"]').click()
                page.wait_for_selector(
                    "#adj-queue-host .adj-card", timeout=5000
                )
                assert (
                    page.locator("#adj-queue-host mark.adj-mark").count() >= 1
                )
                first_card = page.locator("#adj-queue-host .adj-card").first
                first_card.locator('[data-decision="accept_coder_a"]').click()
                first_card.locator('input[type="text"]').fill(
                    "Confirmed coder A span in Playwright"
                )
                page.locator("#save-adj-btn").click()
                page.wait_for_function(
                    "document.getElementById('adj-status')"
                    ".textContent.includes('Saved')",
                    timeout=5000,
                )

                page.locator("#resim-run-btn").click()
                page.wait_for_function(
                    "document.getElementById('resim-status')"
                    ".textContent.includes('Created immutable child run')",
                    timeout=10000,
                )
                assert (
                    parent_id
                    in (page.locator("#adj-lineage-info").text_content() or "")
                )

                # View 5: Ablation, Eval & Compare Lab
                page.locator('[data-tab="lab"]').click()
                page.locator("#run-eval-btn").click()
                page.wait_for_selector("#eval-kpis .kpi-card", timeout=5000)

                page.locator("#run-ablation-btn").click()
                page.wait_for_selector("#ablation-chart svg", timeout=10000)
                assert page.locator("#ablation-table-host table").count() == 1

                page.locator("#run-compare-btn").click()
                page.wait_for_selector(
                    "#compare-output .kpi-card", timeout=5000
                )

                page.locator("#run-compare-runs-btn").click()
                page.wait_for_selector(
                    "#compare-runs-output table", timeout=5000
                )

                assert console_errors == [], console_errors
                assert page_errors == [], page_errors
                ctx.close()
            finally:
                browser.close()


def test_playwright_workbench_xss_neutralization(tmp_path: Path) -> None:
    xss_goal = '<img src=x onerror="window.__xss=1"> adversarial goal'
    xss_note = '<img src=x onerror="window.__xss=2"> adversarial note'

    with _live_workbench_server(tmp_path) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(
                    viewport={"width": 1440, "height": 900}
                )
                seed_resp = ctx.request.post(
                    f"{base_url}/api/runs",
                    data={
                        "goal": xss_goal,
                        "dataset_id": "municipal_ai_hearings",
                        "topology": "echo_chamber",
                        "dynamics_model": "hegselmann_krause",
                        "intervention_strategy": "framing_shock",
                        "ticks": 6,
                        "seed": 42,
                        "offline": True,
                    },
                )
                assert seed_resp.status == 200
                run_id = seed_resp.json()["run_id"]
                run_detail = ctx.request.get(
                    f"{base_url}/api/runs/{run_id}"
                ).json()
                ann = run_detail["annotations"][0]
                adj_resp = ctx.request.post(
                    f"{base_url}/api/runs/{run_id}/adjudications",
                    data={
                        "adjudications": [
                            {
                                "doc_id": ann["doc_id"],
                                "code_id": ann["code_id"],
                                "decision": "accept_coder_a",
                                "note": xss_note,
                            }
                        ]
                    },
                )
                assert adj_resp.status == 200

                page = ctx.new_page()
                page.goto(f"{base_url}/", wait_until="networkidle")
                studio_text = page.locator("#runs-table-host").text_content()
                assert "<img src=x" in (studio_text or "")

                page.locator('[data-tab="adjudication"]').click()
                page.wait_for_selector(
                    "#adj-queue-host .adj-card", timeout=5000
                )

                assert page.evaluate("window.__xss") is None
                ctx.close()
            finally:
                browser.close()


def test_playwright_workbench_mobile_no_overflow_long_tokens(
    tmp_path: Path,
) -> None:
    """Regression test for chl1_r1: no horizontal overflow at 390x844."""
    with _live_workbench_server(tmp_path) as base_url:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                api_ctx = browser.new_context()
                seed_resp = api_ctx.request.post(
                    f"{base_url}/api/runs",
                    data={
                        "goal": "Mobile overflow regression run",
                        "dataset_id": "municipal_ai_hearings",
                        "topology": "echo_chamber",
                        "dynamics_model": "backfire_polarization",
                        "intervention_strategy": "bridge_tie_injection",
                        "ticks": 8,
                        "seed": 42,
                        "offline": True,
                    },
                )
                assert seed_resp.status == 200
                api_ctx.close()

                ctx = browser.new_context(
                    viewport={"width": 390, "height": 844}
                )
                page = ctx.new_page()
                console_errors: list[str] = []
                page_errors: list[str] = []
                external_reqs: list[str] = []
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on(
                    "request",
                    lambda req: external_reqs.append(req.url)
                    if not req.url.startswith((base_url, "data:", "blob:"))
                    else None,
                )

                page.goto(f"{base_url}/", wait_until="networkidle")

                # Preview still submits method ids; cards show the names.
                page.locator('[data-tab="observatory"]').click()
                page.select_option("#prev-dynamics", "backfire_polarization")
                page.select_option(
                    "#prev-intervention", "bridge_tie_injection"
                )
                assert (
                    page.locator("#prev-dynamics").input_value()
                    == "backfire_polarization"
                )
                assert (
                    page.locator("#prev-intervention").input_value()
                    == "bridge_tie_injection"
                )
                page.locator("#run-preview-btn").click()
                page.wait_for_selector("#preview-chart svg", timeout=5000)
                kpis_text = page.locator("#preview-kpis").text_content() or ""
                assert "Backfire" in kpis_text
                assert "Bridge ties" in kpis_text

                tabs = (
                    "studio",
                    "observatory",
                    "network",
                    "adjudication",
                    "lab",
                )
                for theme in ("light", "dark"):
                    current_theme = page.evaluate(
                        "document.documentElement.getAttribute('data-theme')"
                    )
                    if current_theme != theme:
                        page.locator("#theme-toggle").click()
                        assert (
                            page.evaluate(
                                "document.documentElement"
                                ".getAttribute('data-theme')"
                            )
                            == theme
                        )

                    for tab in tabs:
                        page.locator(f'[data-tab="{tab}"]').click()
                        page.wait_for_timeout(80)
                        dims = page.evaluate(
                            "({sw: document.documentElement.scrollWidth,"
                            " iw: window.innerWidth})"
                        )
                        assert dims["sw"] <= dims["iw"] + 1, (
                            f"Mobile overflow in {theme} theme on tab={tab}: "
                            f"scrollWidth={dims['sw']} > innerWidth="
                            f"{dims['iw']}"
                        )

                assert console_errors == [], console_errors
                assert page_errors == [], page_errors
                assert external_reqs == [], external_reqs
                ctx.close()
            finally:
                browser.close()

