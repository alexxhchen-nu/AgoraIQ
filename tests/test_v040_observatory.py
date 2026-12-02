"""Tests for v0.4.0 shared zero-build assets and air-gapped observatory."""

from __future__ import annotations

import importlib.resources as importlib_resources
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agoraiq.codebook import run_dual_pass_coding
from agoraiq.discourse import build_discourse_graph
from agoraiq.models import (
    AblationCellSummary,
    AblationExperimentSpec,
    AblationResult,
    ActionType,
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
    NetworkTopology,
    RiskLevel,
    WorkflowStep,
)
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.report_html import _read_shared_asset, render_observatory_html
from agoraiq.simulator import compile_grounded_agents, run_social_simulation
from agoraiq.verifier import verify_step_execution

STATIC_DIR = (
    Path(__file__).resolve().parent.parent
    / "src"
    / "agoraiq"
    / "web"
    / "static"
)
TOKENS_CSS_PATH = STATIC_DIR / "tokens.css"
CHARTS_JS_PATH = STATIC_DIR / "charts.js"


def _build_pipeline(tmp_path: Path) -> tuple[Any, ...]:
    """Run a compact deterministic offline CSS pipeline for tests."""
    corpus_dir = tmp_path / "obs_corpus"
    corpus_dir.mkdir(exist_ok=True)
    (corpus_dir / "doc_gov.txt").write_text(
        "Transparent public oversight and citizen assemblies restore trust.",
        encoding="utf-8",
    )
    (corpus_dir / "doc_labor.txt").write_text(
        "Workers face automation layoffs and corporate monopolies.",
        encoding="utf-8",
    )
    ingested = ingest_and_redact_corpus(corpus_dir)
    records = ingested["records"]
    anns, irr = run_dual_pass_coding(records, force_offline=True)
    graph = build_discourse_graph(anns)
    agents = compile_grounded_agents(records, anns, min_agents=6, seed=42)
    sim = run_social_simulation(agents, ticks=6, seed=42)
    return records, anns, irr, graph, agents, sim


def _run_node_charts_harness(test_body_js: str) -> dict[str, Any]:
    """Execute charts.js in Node.js with a minimal DOM/SVG mock."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available")

    harness = (
        "const fs = require('fs');\n"
        "const vm = require('vm');\n"
        "class MockElement {\n"
        "  constructor(tag, ns) {\n"
        "    this.tagName = String(tag).toLowerCase();\n"
        "    this.namespaceURI = ns || null;\n"
        "    this.attributes = {};\n"
        "    this.children = [];\n"
        "    this.style = {};\n"
        "    this.dataset = {};\n"
        "    this.listeners = {};\n"
        "    this.className = '';\n"
        "    this.textContent = '';\n"
        "    this.value = '';\n"
        "    this.type = '';\n"
        "    this.parentNode = null;\n"
        "  }\n"
        "  get firstChild() { return this.children[0] || null; }\n"
        "  appendChild(ch) {\n"
        "    ch.parentNode = this;\n"
        "    this.children.push(ch);\n"
        "    return ch;\n"
        "  }\n"
        "  insertBefore(ch, ref) {\n"
        "    ch.parentNode = this;\n"
        "    const idx = this.children.indexOf(ref);\n"
        "    if (idx >= 0) this.children.splice(idx, 0, ch);\n"
        "    else this.children.push(ch);\n"
        "    return ch;\n"
        "  }\n"
        "  removeChild(ch) {\n"
        "    const idx = this.children.indexOf(ch);\n"
        "    if (idx >= 0) this.children.splice(idx, 1);\n"
        "    ch.parentNode = null;\n"
        "    return ch;\n"
        "  }\n"
        "  setAttribute(k, v) {\n"
        "    this.attributes[k] = String(v);\n"
        "    if (k === 'class') this.className = String(v);\n"
        "    if (k === 'id') this.id = String(v);\n"
        "  }\n"
        "  getAttribute(k) {\n"
        "    return Object.prototype.hasOwnProperty.call(this.attributes, k)\n"
        "      ? this.attributes[k] : null;\n"
        "  }\n"
        "  addEventListener(ev, fn) {\n"
        "    if (!this.listeners[ev]) this.listeners[ev] = [];\n"
        "    this.listeners[ev].push(fn);\n"
        "  }\n"
        "  dispatch(ev, payload) {\n"
        "    const list = this.listeners[ev] || [];\n"
        "    for (const fn of list) fn(payload || {});\n"
        "  }\n"
        "  click() { this.dispatch('click'); }\n"
        "  getBoundingClientRect() {\n"
        "    return { left: 0, top: 0, width: 640, height: 320 };\n"
        "  }\n"
        "  cloneNode() {\n"
        "    return new MockElement(this.tagName, this.namespaceURI);\n"
        "  }\n"
        "  findAll(pred, acc) {\n"
        "    const out = acc || [];\n"
        "    if (pred(this)) out.push(this);\n"
        "    for (const c of this.children) {\n"
        "      if (c instanceof MockElement) c.findAll(pred, out);\n"
        "    }\n"
        "    return out;\n"
        "  }\n"
        "}\n"
        "const store = {};\n"
        "const docEl = new MockElement('html');\n"
        "const bodyEl = new MockElement('body');\n"
        "const doc = {\n"
        "  documentElement: docEl,\n"
        "  body: bodyEl,\n"
        "  createElement: (t) => new MockElement(t, null),\n"
        "  createElementNS: (ns, t) => new MockElement(t, ns),\n"
        "  createTextNode: (txt) => ({\n"
        "    nodeType: 3, textContent: String(txt)\n"
        "  }),\n"
        "  querySelectorAll: () => [],\n"
        "  dispatchEvent: () => true\n"
        "};\n"
        "const sandbox = {\n"
        "  document: doc,\n"
        "  localStorage: {\n"
        "    getItem: (k) => (k in store ? store[k] : null),\n"
        "    setItem: (k, v) => { store[k] = String(v); }\n"
        "  },\n"
        "  setInterval: (fn) => 1,\n"
        "  clearInterval: () => {},\n"
        "  setTimeout: (fn) => 1,\n"
        "  CustomEvent: function(name, opts) {\n"
        "    this.type = name; this.detail = opts;\n"
        "  },\n"
        "  MockElement,\n"
        "  store\n"
        "};\n"
        "sandbox.window = sandbox;\n"
        "sandbox.globalThis = sandbox;\n"
        f"const chartsPath = {json.dumps(str(CHARTS_JS_PATH))};\n"
        "const code = fs.readFileSync(chartsPath, 'utf8');\n"
        "vm.runInNewContext(code, sandbox);\n"
        "const runResult = (function() {\n"
        f"{test_body_js}\n"
        "})();\n"
        "process.stdout.write(JSON.stringify(runResult));\n"
    )
    proc = subprocess.run(
        [node_bin, "-e", harness],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Node harness failed: {proc.stderr}"
    return json.loads(proc.stdout)


# --- Section A: F1 (tokens.css) ---


def test_tokens_css_exists_and_loadable_via_resources() -> None:
    """tokens.css exists on disk and loads cleanly via importlib.resources."""
    assert TOKENS_CSS_PATH.exists()
    pkg_text = (
        importlib_resources.files("agoraiq.web")
        .joinpath("static", "tokens.css")
        .read_text(encoding="utf-8")
    )
    assert pkg_text == TOKENS_CSS_PATH.read_text(encoding="utf-8")
    assert len(pkg_text) > 500


def test_tokens_css_defines_light_and_dark_themes() -> None:
    """tokens.css defines Warm Editorial Lab Light and Dark custom props."""
    css = TOKENS_CSS_PATH.read_text(encoding="utf-8")
    assert '[data-theme="light"]' in css
    assert '[data-theme="dark"]' in css
    assert "#faf9f6" in css.lower()
    for token in (
        "--bg:",
        "--surface:",
        "--surface-elev:",
        "--ink:",
        "--ink-muted:",
        "--rule:",
        "--cf:",
        "--base:",
        "--pos:",
    ):
        assert css.count(token) >= 2, f"Expected {token} in light & dark themes"


def test_tokens_css_defines_typography_and_tabular_nums() -> None:
    """tokens.css defines local font stacks and tabular-nums alignment."""
    css = TOKENS_CSS_PATH.read_text(encoding="utf-8")
    assert "--serif:" in css
    assert "--sans:" in css
    assert "--mono:" in css
    assert "tabular-nums" in css


def test_tokens_css_strict_zero_external_urls() -> None:
    """tokens.css contains zero external URLs or @import directives."""
    low = TOKENS_CSS_PATH.read_text(encoding="utf-8").lower()
    assert "http://" not in low
    assert "https://" not in low
    assert "@import" not in low
    assert "url(" not in low


# --- Section B: F2 (charts.js) ---


def test_charts_js_exists_and_strict_hygiene() -> None:
    """charts.js loads via resources, has zero innerHTML, single SVG_NS URL."""
    assert CHARTS_JS_PATH.exists()
    pkg_text = (
        importlib_resources.files("agoraiq.web")
        .joinpath("static", "charts.js")
        .read_text(encoding="utf-8")
    )
    assert pkg_text == CHARTS_JS_PATH.read_text(encoding="utf-8")
    low = pkg_text.lower()
    assert "innerhtml" not in low
    assert "https://" not in low
    assert "</script" not in low
    http_urls = re.findall(r"http://[^\s'\"<>]+", pkg_text)
    assert http_urls == ["http://www.w3.org/2000/svg"]


def test_charts_js_passes_node_syntax_check() -> None:
    """charts.js passes `node --check` cleanly."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available")
    proc = subprocess.run(
        [node_bin, "--check", str(CHARTS_JS_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_charts_js_node_runtime_api_and_theme_toggle() -> None:
    """AgoraCharts exports full API and handles theme toggle + SecurityError."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const exportsOk = Boolean(
          api &&
          api.SVG_NS === 'http://www.w3.org/2000/svg' &&
          typeof api.applyTheme === 'function' &&
          typeof api.initThemeToggle === 'function' &&
          typeof api.renderTrajectoryChart === 'function' &&
          typeof api.renderDiscourseNetwork === 'function' &&
          typeof api.renderAblationChart === 'function'
        );
        const docEl = sandbox.document.documentElement;
        const rDark = api.applyTheme('dark');
        const attrDark = docEl.getAttribute('data-theme');
        const rLight = api.applyTheme('light');
        const rInvalid = api.applyTheme('invalid-mode');

        const btn = new sandbox.MockElement('button');
        const initTheme = api.initThemeToggle(btn);
        btn.dispatch('click');
        const afterClick1 = docEl.getAttribute('data-theme');
        const pressed1 = btn.getAttribute('aria-pressed');
        btn.dispatch('click');
        const afterClick2 = docEl.getAttribute('data-theme');

        // SecurityError resilience when localStorage throws
        sandbox.window.localStorage = {
          getItem: () => { throw new Error('SecurityError'); },
          setItem: () => { throw new Error('SecurityError'); }
        };
        const safeNull = api.initThemeToggle(null);
        const safeBtn = new sandbox.MockElement('button');
        const safeInit = api.initThemeToggle(safeBtn);
        safeBtn.dispatch('click');
        const afterSecClick = docEl.getAttribute('data-theme');

        return {
          exportsOk, rDark, attrDark, rLight, rInvalid,
          initTheme, afterClick1, pressed1, afterClick2,
          safeNull, safeInit, afterSecClick
        };
        """
    )
    assert res["exportsOk"] is True
    assert res["rDark"] == "dark"
    assert res["attrDark"] == "dark"
    assert res["rLight"] == "light"
    assert res["rInvalid"] == "light"
    assert res["initTheme"] == "light"
    assert res["afterClick1"] == "dark"
    assert res["pressed1"] == "true"
    assert res["afterClick2"] == "light"
    assert res["safeNull"] == "light"
    assert res["safeInit"] == "light"
    assert res["afterSecClick"] == "dark"


def test_charts_js_node_render_trajectory_chart_valid_and_empty() -> None:
    """renderTrajectoryChart handles paths, controls, callbacks & empty."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const host = new sandbox.MockElement('div');
        const ticksSeen = [];
        const simData = {
          ticks: 4,
          delta_polarization: -0.15,
          intervention: { target_tick: 2, duration_ticks: 2, name: 'Shock' },
          baseline_trajectory: [
            { tick: 0, polarization_index: 0.40, consensus_clusters: 2 },
            { tick: 2, polarization_index: 0.42, consensus_clusters: 2 },
            { tick: 4, polarization_index: 0.44, consensus_clusters: 2 }
          ],
          counterfactual_trajectory: [
            { tick: 0, polarization_index: 0.40, consensus_clusters: 2 },
            { tick: 2, polarization_index: 0.35, consensus_clusters: 2 },
            { tick: 4, polarization_index: 0.29, consensus_clusters: 1 }
          ]
        };
        const ctrl = api.renderTrajectoryChart(host, simData, {
          activeTick: 2,
          svgId: 'traj-svg',
          showControls: true,
          onTickChange: (t) => ticksSeen.push(t)
        });
        const svg = ctrl.getSvg();
        const paths = svg.findAll((el) => el.tagName === 'path');
        const sliders = host.findAll((el) => el.tagName === 'input');
        sliders[0].value = '4';
        sliders[0].dispatch('input');
        ctrl.setActiveTick(0);
        ctrl.destroy();

        // Empty and degenerate inputs
        const emptyHost = new sandbox.MockElement('div');
        const emptyCtrl = api.renderTrajectoryChart(emptyHost, {
          baseline_trajectory: [],
          counterfactual_trajectory: []
        });
        const nullCtrl = api.renderTrajectoryChart(emptyHost, null);

        return {
          svgId: svg.getAttribute('id'),
          role: svg.getAttribute('role'),
          pathCount: paths.length,
          sliderCount: sliders.length,
          ticksSeen,
          emptySvgExists: Boolean(emptyCtrl.getSvg()),
          nullSvgExists: Boolean(nullCtrl.getSvg())
        };
        """
    )
    assert res["svgId"] == "traj-svg"
    assert res["role"] == "img"
    assert res["pathCount"] == 2
    assert res["sliderCount"] == 1
    assert res["ticksSeen"] == [4]
    assert res["emptySvgExists"] is True
    assert res["nullSvgExists"] is True


def test_charts_js_node_render_discourse_network_valid_and_empty() -> None:
    """renderDiscourseNetwork renders nodes/edges, filters, and click select."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const host = new sandbox.MockElement('div');
        const selected = [];
        const graphData = {
          nodes: [
            {
              node_id: 'actor:d1', node_type: 'actor', label: 'd1',
              weight: 2, mean_stance: 0.4, degree_centrality: 0.8
            },
            {
              node_id: 'frame:F1', node_type: 'frame', label: 'F1',
              weight: 3, mean_stance: 0.2, degree_centrality: 0.9
            },
            {
              node_id: 'frame:F2', node_type: 'frame', label: 'F2',
              weight: 1, mean_stance: -0.3, degree_centrality: 0.2
            }
          ],
          edges: [
            {
              source: 'actor:d1', target: 'frame:F1',
              edge_type: 'endorsement', weight: 1.5, stance: 0.4
            },
            {
              source: 'frame:F1', target: 'frame:F2',
              edge_type: 'co_occurrence', weight: 1.0, stance: 0.0
            }
          ]
        };
        const ctrl = api.renderDiscourseNetwork(host, graphData, {
          svgId: 'net-svg',
          onNodeSelect: (n) => selected.push(n.node_id)
        });
        const svg = ctrl.getSvg();
        const isNode = (el) => el.className === 'agora-net-node';
        const nodeGroups = svg.findAll(isNode);
        nodeGroups[0].dispatch('click');

        ctrl.setFilters({ nodeType: 'actor', minDegree: 0.5 });
        const actorOnlyCount = svg.findAll(isNode).length;
        ctrl.resetView();

        // Empty graph
        const emptyHost = new sandbox.MockElement('div');
        const emptyCtrl = api.renderDiscourseNetwork(
          emptyHost, { nodes: [], edges: [] }
        );

        return {
          svgId: svg.getAttribute('id'),
          initialNodes: nodeGroups.length,
          selected,
          actorOnlyCount,
          emptySvgExists: Boolean(emptyCtrl.getSvg())
        };
        """
    )
    assert res["svgId"] == "net-svg"
    assert res["initialNodes"] == 3
    assert res["selected"] == ["actor:d1"]
    assert res["actorOnlyCount"] == 1
    assert res["emptySvgExists"] is True


def test_charts_js_node_render_ablation_chart_valid_and_empty() -> None:
    """renderAblationChart renders 95% CI whiskers, heatmap, and empty state."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const host = new sandbox.MockElement('div');
        const ablationData = {
          total_runs: 4,
          cells: [
            {
              condition_id: 'grounded|echo|hk|shock',
              grounded: true,
              topology: 'echo_chamber',
              dynamics_model: 'hegselmann_krause',
              intervention_strategy: 'framing_shock',
              num_seeds: 2,
              mean_delta_polarization: -0.12,
              ci95_delta_polarization: 0.02
            },
            {
              condition_id: 'ungrounded|complete|fj|bridge',
              grounded: false,
              topology: 'complete',
              dynamics_model: 'friedkin_johnsen',
              intervention_strategy: 'bridge_tie_injection',
              num_seeds: 2,
              mean_delta_polarization: 0.03,
              ci95_delta_polarization: 0.01
            }
          ]
        };
        const ctrl = api.renderAblationChart(host, ablationData, {
          svgId: 'ablation-svg',
          showHeatmap: true
        });
        const svg = ctrl.getSvg();
        const rows = svg.findAll((el) => el.className === 'agora-ablation-row');
        const heatmapTables = host.findAll(
          (el) => el.className === 'agora-heatmap-table'
        );

        const emptyHost = new sandbox.MockElement('div');
        const emptyCtrl = api.renderAblationChart(emptyHost, { cells: [] });
        const emptyMsgs = emptyHost.findAll(
          (el) => el.className === 'agora-empty'
        );

        return {
          svgId: svg.getAttribute('id'),
          rowCount: rows.length,
          heatmapCount: heatmapTables.length,
          emptySvg: emptyCtrl.getSvg(),
          emptyMsgCount: emptyMsgs.length
        };
        """
    )
    assert res["svgId"] == "ablation-svg"
    assert res["rowCount"] == 2
    assert res["heatmapCount"] == 1
    assert res["emptySvg"] is None
    assert res["emptyMsgCount"] == 1


# --- Section C: F4 (report_html.py) ---


def test_report_html_inlines_tokens_css_and_charts_js_with_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """report_html.py inlines tokens.css & charts.js and supports fallback."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    assert '[data-theme="dark"]' in html_doc
    assert "window.AgoraCharts" in html_doc
    assert "root.AgoraCharts" in html_doc

    def _boom(_pkg: str) -> Any:
        raise FileNotFoundError("simulated packaging miss")

    monkeypatch.setattr("agoraiq.report_html.resources.files", _boom)
    assert "--bg: #FAF9F6;" in _read_shared_asset("tokens.css")
    assert "AgoraCharts" in _read_shared_asset("charts.js")
    fallback_html = render_observatory_html(
        records, anns, irr, graph, agents, sim
    )
    assert fallback_html == html_doc


def test_report_html_single_script_single_svg_ns_and_node_check(
    tmp_path: Path,
) -> None:
    """Generated explorer.html keeps 1 bare script, 1 SVG_NS, zero innerHTML."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    scripts = re.findall(r"<script>(.*?)</script>", html_doc, flags=re.DOTALL)
    assert len(scripts) == 1
    js_code = scripts[0]
    assert "innerhtml" not in js_code.lower()
    assert "https://" not in html_doc.lower()
    http_urls = re.findall(r"http://[^\s'\"<>]+", html_doc)
    assert http_urls == ["http://www.w3.org/2000/svg"]

    node_bin = shutil.which("node")
    if node_bin:
        js_file = tmp_path / "extracted_obs.js"
        js_file.write_text(js_code, encoding="utf-8")
        proc = subprocess.run(
            [node_bin, "--check", str(js_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr


def test_report_html_theme_toggle_present_and_wired(tmp_path: Path) -> None:
    """Observatory header includes accessible theme toggle wired to init."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    assert '<html lang="en" data-theme="light">' in html_doc
    assert 'id="theme-toggle"' in html_doc
    assert 'aria-pressed="false"' in html_doc
    assert "AgoraCharts.initThemeToggle" in html_doc


def test_report_html_tabs_1_2_4_wired_to_agora_charts(tmp_path: Path) -> None:
    """Tabs 1, 2, and 4 call AgoraCharts while preserving all DOM IDs."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    ablation = AblationResult(
        spec=AblationExperimentSpec(
            seeds=[42],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            ticks=4,
        ),
        cells=[
            AblationCellSummary(
                condition_id="grounded_hk",
                grounded=True,
                topology=NetworkTopology.ECHO_CHAMBER,
                dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
                intervention_strategy=InterventionStrategy.FRAMING_SHOCK,
                num_seeds=1,
                mean_delta_polarization=-0.08,
                std_delta_polarization=0.0,
                ci95_delta_polarization=0.0,
                mean_final_counterfactual_polarization=0.32,
                mean_final_baseline_polarization=0.40,
            )
        ],
        total_runs=1,
    )
    html_doc = render_observatory_html(
        records, anns, irr, graph, agents, sim, ablation=ablation
    )

    assert "AgoraCharts.renderTrajectoryChart" in html_doc
    assert "AgoraCharts.renderDiscourseNetwork" in html_doc
    assert "AgoraCharts.renderAblationChart" in html_doc
    for required_id in (
        "tab-btn-1",
        "tab-btn-2",
        "tab-btn-3",
        "tab-btn-4",
        "tab-panel-1",
        "tab-panel-2",
        "tab-panel-3",
        "tab-panel-4",
        "btn-exp-traj",
        "btn-exp-edges",
        "btn-exp-svg",
        "btn-exp-adj",
        "milestone-btns",
        "edge-filter-btns",
        "node-detail",
        "node-quotes",
    ):
        assert f'id="{required_id}"' in html_doc


def test_report_html_xss_and_placeholder_safety_with_inlined_assets(
    tmp_path: Path,
) -> None:
    """User text with script breakout or asset placeholders stays inert."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    evil = (
        "</script><script>alert(1)</script>"
        "<img src=x onerror=alert(1)>"
        "__SHARED_TOKENS_CSS____SHARED_CHARTS_JS____EMBEDDED_JSON__"
    )
    records[0]["sanitized_text"] = f"Prefix {evil} Suffix"
    evil_int = InterventionSpec(
        name=f"Name {evil}",
        target_tick=2,
        description=f"Desc {evil}",
        strategy=InterventionStrategy.FRAMING_SHOCK,
    )
    evil_sim = sim.model_copy(update={"intervention": evil_int})
    html_doc = render_observatory_html(
        records, anns, irr, graph, agents, evil_sim
    )

    assert "</script><script>alert(1)</script>" not in html_doc
    assert "<img src=x onerror=alert(1)>" not in html_doc
    scripts = re.findall(r"<script>(.*?)</script>", html_doc, flags=re.DOTALL)
    assert len(scripts) == 1
    m = re.search(
        r'<script id="agora-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    assert m is not None
    payload = json.loads(m.group(1))
    assert evil in payload["corpus"][0]["text"]
    assert payload["sim"]["intervention"]["name"] == f"Name {evil}"


def test_report_html_offline_adjudication_and_json_export_preserved(
    tmp_path: Path,
) -> None:
    """Tab 3 offline adjudication queue and JSON export stay intact."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    assert 'id="adj-progress"' in html_doc
    assert 'id="adj-filter-btns"' in html_doc
    assert 'id="adj-list"' in html_doc
    assert 'id="btn-exp-adj"' in html_doc
    assert "adjudication_decisions.json" in html_doc


def test_report_html_passes_independent_verifier(tmp_path: Path) -> None:
    """Generated explorer.html passes verifier.verify_step_execution."""
    records, anns, irr, graph, agents, sim = _build_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    out_dir = tmp_path / "agoraiq_output"
    out_dir.mkdir(exist_ok=True)
    rep_path = out_dir / "replication_report.md"
    rep_path.write_text(
        "# Replication Report\n\n## Cohen's Kappa\n\n## Simulation\n",
        encoding="utf-8",
    )
    html_path = out_dir / "explorer.html"
    html_path.write_text(html_doc, encoding="utf-8")

    step = WorkflowStep(
        step_id=6,
        title="Export Replication Package",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        description="Write replication report and air-gapped observatory",
        risk_level=RiskLevel.WRITE_SAFE,
        expected_artifact=str(rep_path),
    )
    result = verify_step_execution(
        step,
        {
            "replication_report_path": str(rep_path),
            "explorer_html_path": str(html_path),
        },
    )
    assert result.verified is True, result.message


# --- Section D: Adversarial Runtime & SVG Edge-Case Regressions ---


def test_charts_js_trajectory_filters_null_and_non_object_entries() -> None:
    """Defect 1: null/non-object trajectory entries do not crash rendering."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const mixedHost = new sandbox.MockElement('div');
        const mixedCtrl = api.renderTrajectoryChart(mixedHost, {
          ticks: 2,
          delta_polarization: -0.1,
          baseline_trajectory: [null, { tick: 1, polarization_index: 0.5 }],
          counterfactual_trajectory: [
            { tick: 0, polarization_index: 0.4 },
            null
          ]
        });
        const mixedPaths = mixedCtrl.getSvg().findAll(
          (el) => el.tagName === 'path'
        );

        const allNullHost = new sandbox.MockElement('div');
        const allNullCtrl = api.renderTrajectoryChart(allNullHost, {
          ticks: 2,
          baseline_trajectory: [null, undefined, 'bad'],
          counterfactual_trajectory: [null]
        });
        const allNullTexts = allNullCtrl.getSvg().findAll(
          (el) => el.tagName === 'text'
        );
        return {
          mixedPathCount: mixedPaths.length,
          emptyText: allNullTexts.length ? allNullTexts[0].textContent : ''
        };
        """
    )
    assert res["mixedPathCount"] == 2
    assert "No trajectory points" in res["emptyText"]


def test_report_html_explorer_boot_survives_nan_infinity_polarization(
    tmp_path: Path,
) -> None:
    """Defect 2: explorer.html boots cleanly when polarization is NaN/Inf."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available")

    html_doc = render_observatory_html(
        corpus_records=[],
        annotations=[],
        irr={},
        graph={"nodes": [], "edges": []},
        agents=[],
        sim={
            "ticks": 2,
            "baseline_trajectory": [
                {"tick": 0, "polarization_index": float("nan")},
            ],
            "counterfactual_trajectory": [
                {"tick": 0, "polarization_index": float("inf")},
            ],
        },
    )
    data_match = re.search(
        r'<script id="agora-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    script_match = re.search(
        r"<script>(.*?)</script>", html_doc, flags=re.DOTALL
    )
    assert data_match is not None
    assert script_match is not None

    boot_js = (
        "const vm = require('vm');\n"
        "class MockEl {\n"
        "  constructor(tag, id) {\n"
        "    this.tagName = String(tag).toLowerCase();\n"
        "    this.id = id || '';\n"
        "    this.attributes = {};\n"
        "    this.children = [];\n"
        "    this.style = {};\n"
        "    this.className = '';\n"
        "    this.textContent = '';\n"
        "    this.value = '';\n"
        "    this.hidden = false;\n"
        "    this.classList = { toggle: () => {}, add: () => {},"
        "      remove: () => {} };\n"
        "  }\n"
        "  get firstChild() { return this.children[0] || null; }\n"
        "  appendChild(c) { this.children.push(c); return c; }\n"
        "  insertBefore(c) { this.children.push(c); return c; }\n"
        "  removeChild(c) {\n"
        "    const i = this.children.indexOf(c);\n"
        "    if (i >= 0) this.children.splice(i, 1);\n"
        "    return c;\n"
        "  }\n"
        "  setAttribute(k, v) { this.attributes[k] = String(v); }\n"
        "  getAttribute(k) { return this.attributes[k] || null; }\n"
        "  addEventListener() {}\n"
        "  scrollIntoView() {}\n"
        "  getBoundingClientRect() {\n"
        "    return { left: 0, top: 0, width: 640, height: 320 };\n"
        "  }\n"
        "}\n"
        "const byId = {};\n"
        "const dataEl = new MockEl('script', 'agora-data');\n"
        f"dataEl.textContent = {json.dumps(data_match.group(1))};\n"
        "byId['agora-data'] = dataEl;\n"
        "const doc = {\n"
        "  documentElement: new MockEl('html'),\n"
        "  body: new MockEl('body'),\n"
        "  getElementById: (id) => {\n"
        "    if (!byId[id]) byId[id] = new MockEl('div', id);\n"
        "    return byId[id];\n"
        "  },\n"
        "  createElement: (t) => new MockEl(t),\n"
        "  createElementNS: (_ns, t) => new MockEl(t),\n"
        "  createTextNode: (t) => ({ nodeType: 3, textContent: String(t) }),\n"
        "  querySelectorAll: () => [],\n"
        "  dispatchEvent: () => true\n"
        "};\n"
        "const sb = {\n"
        "  document: doc,\n"
        "  setTimeout: () => 1,\n"
        "  setInterval: () => 1,\n"
        "  clearInterval: () => {},\n"
        "  CustomEvent: function(n, o) { this.type = n; this.detail = o; }\n"
        "};\n"
        "sb.window = sb; sb.globalThis = sb;\n"
        f"vm.runInNewContext({json.dumps(script_match.group(1))}, sb);\n"
        "process.stdout.write(JSON.stringify({\n"
        "  baseStat: byId['base-tick-stat'].textContent,\n"
        "  cfStat: byId['cf-tick-stat'].textContent\n"
        "}));\n"
    )
    boot_file = tmp_path / "boot.js"
    boot_file.write_text(boot_js, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(boot_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"explorer.html boot crashed: {proc.stderr}"
    out = json.loads(proc.stdout)
    assert out["baseStat"] == "Pol N/A"
    assert out["cfStat"] == "Pol N/A"


def test_charts_js_trajectory_y_axis_monotonic_for_negative_and_gt_one() -> (
    None
):
    """Defect 3: Y-axis ticks stay strictly increasing for <0 and >1 values."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        function yLabelsFor(vals) {
          const host = new sandbox.MockElement('div');
          const ctrl = api.renderTrajectoryChart(host, {
            ticks: 2,
            baseline_trajectory: vals.map((v, i) => ({
              tick: i,
              polarization_index: v
            })),
            counterfactual_trajectory: []
          });
          return ctrl.getSvg()
            .findAll(
              (el) => el.tagName === 'text' &&
                el.getAttribute('text-anchor') === 'end'
            )
            .map((el) => Number(el.textContent));
        }
        return {
          neg: yLabelsFor([-2.0, -1.5]),
          gtOne: yLabelsFor([1.5, 2.5]),
          sameNeg: yLabelsFor([-2.0, -2.0])
        };
        """
    )
    for key in ("neg", "gtOne", "sameNeg"):
        labels = res[key]
        assert len(labels) == 3, f"Expected 3 Y labels for {key}: {labels}"
        assert labels[0] < labels[1] < labels[2], (
            f"Inverted/non-monotonic Y-axis for {key}: {labels}"
        )


def test_charts_js_network_clamps_negative_edge_weight_and_degree() -> None:
    """Defect 4: negative edge weights & centrality stay positive in SVG."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const host = new sandbox.MockElement('div');
        const ctrl = api.renderDiscourseNetwork(host, {
          nodes: [
            {
              node_id: 'a1', node_type: 'actor', label: 'a1',
              weight: -2, mean_stance: 0, degree_centrality: -5
            },
            {
              node_id: 'f1', node_type: 'frame', label: 'f1',
              weight: -1, mean_stance: 0, degree_centrality: -3
            }
          ],
          edges: [
            {
              source: 'a1', target: 'f1',
              edge_type: 'endorsement', weight: -10, stance: 0
            },
            {
              source: 'f1', target: 'a1',
              edge_type: 'co_occurrence', weight: -25, stance: 0
            }
          ]
        }, { minDegree: -10 });
        const svg = ctrl.getSvg();
        const edgeWidths = svg
          .findAll((el) => el.tagName === 'line' || el.tagName === 'path')
          .map((el) => Number(el.getAttribute('stroke-width')));
        const circleRadii = svg
          .findAll((el) => el.tagName === 'circle')
          .map((el) => Number(el.getAttribute('r')));
        const rectWidths = svg
          .findAll((el) => el.tagName === 'rect')
          .map((el) => Number(el.getAttribute('width')));
        return { edgeWidths, circleRadii, rectWidths };
        """
    )
    assert len(res["edgeWidths"]) == 2
    assert all(w >= 0.5 for w in res["edgeWidths"])
    assert len(res["circleRadii"]) == 1
    assert res["circleRadii"][0] >= 7.0
    assert len(res["rectWidths"]) == 1
    assert res["rectWidths"][0] >= 14.0


def test_charts_js_export_svg_survives_missing_window_url() -> None:
    """Defect 5: exportSvgElement handles missing window.URL gracefully."""
    res = _run_node_charts_harness(
        """
        const api = sandbox.window.AgoraCharts;
        const svg = sandbox.document.createElementNS(api.SVG_NS, 'svg');
        sandbox.window.XMLSerializer = function() {
          this.serializeToString = () => '<svg/>';
        };
        sandbox.window.Blob = function(parts, opts) {
          this.parts = parts;
          this.opts = opts;
        };
        sandbox.window.URL = undefined;
        api.exportSvgElement(svg, 'test.svg');

        let created = 0;
        let timeoutCb = null;
        sandbox.window.setTimeout = (fn) => { timeoutCb = fn; return 1; };
        sandbox.window.URL = {
          createObjectURL: () => { created += 1; return 'blob:1'; }
        };
        api.exportSvgElement(svg, 'test2.svg');
        if (timeoutCb) timeoutCb();
        return { created };
        """
    )
    assert res["created"] == 1

