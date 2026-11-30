"""Tests for v0.3.0 interactive HTML observatory and `agora report` CLI."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from agoraiq import __version__
from agoraiq.cli import app, create_demo_corpus
from agoraiq.codebook import run_dual_pass_coding
from agoraiq.discourse import build_discourse_graph
from agoraiq.models import (
    AblationCellSummary,
    AblationExperimentSpec,
    AblationResult,
    DiscourseGraph,
    DynamicsModel,
    EvaluationReport,
    InterventionSpec,
    InterventionStrategy,
    IRRReport,
    LLMCallTelemetry,
    NetworkTopology,
    SimulationComparisonResult,
)
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.report_html import render_observatory_html
from agoraiq.simulator import compile_grounded_agents, run_social_simulation


def _extract_embedded_json(html_doc: str) -> dict[str, Any]:
    """Parse the embedded `<script id="agora-data">` JSON payload."""
    match = re.search(
        r'<script id="agora-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    assert match is not None, "Missing embedded agora-data JSON script tag"
    return json.loads(match.group(1))


def _build_sample_pipeline(tmp_path: Path) -> tuple[Any, ...]:
    """Build a small realistic corpus and run the offline CSS pipeline."""
    corpus_dir = tmp_path / "sample_corpus"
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


def test_render_observatory_html_self_contained_and_xss_safe(
    tmp_path: Path,
) -> None:
    """Observatory HTML embeds escaped JSON, zero external CDNs, and twin UI."""
    corpus_dir = tmp_path / "xss_corpus"
    corpus_dir.mkdir()
    (corpus_dir / "doc_xss.txt").write_text(
        "Participant note </script><script>alert(1)</script>: "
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

    html_doc = render_observatory_html(
        corpus_records=records,
        annotations=anns,
        irr=irr,
        graph=graph,
        agents=agents,
        sim=sim,
    )

    assert "<!DOCTYPE html>" in html_doc
    assert "AgoraIQ" in html_doc
    # Air-gapped IRB check: no external http(s) script or stylesheet loads
    assert 'src="http' not in html_doc
    assert 'href="http' not in html_doc
    # XSS script-breakout check: raw </script><script> must be escaped in JSON
    assert "</script><script>" not in html_doc
    assert "Baseline" in html_doc
    assert "Counterfactual" in html_doc


def test_cli_demo_and_report_generate_verified_explorer_html(
    tmp_path: Path,
) -> None:
    """`agora demo` and `agora report` emit verified explorer.html on disk."""
    runner = CliRunner()
    demo_dir = tmp_path / "obs_demo"
    res = runner.invoke(
        app,
        ["demo", "--dir", str(demo_dir), "--yes", "--offline"],
    )
    assert res.exit_code == 0, res.stdout
    explorer_file = demo_dir / "agoraiq_output" / "explorer.html"
    assert explorer_file.exists()
    assert explorer_file.stat().st_size > 2000

    # Standalone `agora report --dir` regenerates explorer.html
    rep_dir = tmp_path / "standalone_rep"
    create_demo_corpus(rep_dir)
    runner.invoke(app, ["code", "--dir", str(rep_dir), "--offline"])
    runner.invoke(
        app, ["simulate", "--dir", str(rep_dir), "--ticks", "8", "--seed", "42"]
    )
    res_rep = runner.invoke(app, ["report", "--dir", str(rep_dir)])
    assert res_rep.exit_code == 0, res_rep.stdout
    assert (rep_dir / "agoraiq_output" / "explorer.html").exists()


def test_v030_version_metadata_4_tabs_exports_and_zero_cdn(
    tmp_path: Path,
) -> None:
    """v0.3.0 HTML includes version/model badges, 4 tabs, exports, zero CDN."""
    records, anns, irr, graph, agents, sim = _build_sample_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    assert f"v{__version__}" in html_doc
    assert "hegselmann_krause" in html_doc
    assert "framing_shock" in html_doc

    # 4-tab accessible workbench structure
    assert 'role="tablist"' in html_doc
    for idx in range(1, 5):
        assert f'id="tab-btn-{idx}"' in html_doc
        assert f'id="tab-panel-{idx}"' in html_doc

    # Client-side export buttons
    for btn_id in (
        "btn-exp-traj",
        "btn-exp-edges",
        "btn-exp-svg",
        "btn-exp-adj",
    ):
        assert f'id="{btn_id}"' in html_doc

    # Strict zero-CDN invariant
    low = html_doc.lower()
    assert 'src="http' not in low
    assert 'href="http' not in low
    assert "url(http" not in low
    assert "https://" not in low
    http_urls = re.findall(r"http://[^\s'\"<>]+", html_doc)
    assert http_urls == ["http://www.w3.org/2000/svg"]

    payload = _extract_embedded_json(html_doc)
    assert payload["version"] == __version__
    assert payload["ablation"] is None
    assert payload["evaluation"] is None
    assert payload["sim"]["dynamics_model"] == "hegselmann_krause"
    assert payload["sim"]["intervention"]["strategy"] == "framing_shock"


def test_v020_backward_compatibility_with_dict_payloads() -> None:
    """Legacy v0.2.0 dict payloads lacking v0.3.0 fields default cleanly."""
    v020_sim: dict[str, Any] = {
        "seed": 7,
        "topology": "echo_chamber",
        "agent_count": 2,
        "ticks": 2,
        "intervention": {
            "name": "Legacy Framing",
            "target_tick": 1,
            "opinion_shift": 0.1,
            "confidence_boost": 0.2,
            "target_fraction": 0.5,
            "description": "v0.2.0 payload without strategy field",
        },
        "baseline_trajectory": [
            {
                "tick": 0,
                "mean_opinion": 0.0,
                "opinion_std": 0.4,
                "polarization_index": 0.4,
                "consensus_clusters": 2,
                "active_edges": 1,
            },
            {
                "tick": 2,
                "mean_opinion": 0.0,
                "opinion_std": 0.38,
                "polarization_index": 0.38,
                "consensus_clusters": 2,
                "active_edges": 1,
            },
        ],
        "counterfactual_trajectory": [
            {
                "tick": 0,
                "mean_opinion": 0.0,
                "opinion_std": 0.4,
                "polarization_index": 0.4,
                "consensus_clusters": 2,
                "active_edges": 1,
            },
            {
                "tick": 2,
                "mean_opinion": 0.05,
                "opinion_std": 0.25,
                "polarization_index": 0.25,
                "consensus_clusters": 1,
                "active_edges": 2,
            },
        ],
        "delta_polarization": -0.13,
        "delta_mean_opinion": 0.05,
        "summary": "Legacy summary",
    }
    html_doc = render_observatory_html(
        [
            {
                "doc_id": "d1",
                "filename": "d1.txt",
                "sha256": "abcdef1234567890",
                "sanitized_text": "Public hearings build consensus.",
                "speaker": "Council Member A",
                "group": "civic",
            }
        ],
        [],
        {"cohens_kappa": 0.75, "percent_agreement": 0.9, "per_code_kappa": {}},
        {"nodes": [], "edges": []},
        [],
        v020_sim,
    )
    payload = _extract_embedded_json(html_doc)
    assert payload["sim"]["dynamics_model"] == "hegselmann_krause"
    assert payload["sim"]["intervention"]["strategy"] == "framing_shock"
    assert payload["corpus"][0]["speaker"] == "Council Member A"
    assert payload["corpus"][0]["group"] == "civic"
    assert "agora ablate" in html_doc
    assert "agora eval" in html_doc


def test_ablation_and_evaluation_pydantic_and_dict_serialization(
    tmp_path: Path,
) -> None:
    """AblationResult and EvaluationReport embed cleanly as models or dicts."""
    records, anns, irr, graph, agents, sim = _build_sample_pipeline(tmp_path)

    ablation_model = AblationResult(
        spec=AblationExperimentSpec(
            seeds=[42, 43],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=True,
            ticks=6,
        ),
        cells=[
            AblationCellSummary(
                condition_id="grounded_hk_shock",
                grounded=True,
                topology=NetworkTopology.ECHO_CHAMBER,
                dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
                intervention_strategy=InterventionStrategy.FRAMING_SHOCK,
                num_seeds=2,
                mean_delta_polarization=-0.12,
                std_delta_polarization=0.02,
                ci95_delta_polarization=0.0277,
                mean_final_counterfactual_polarization=0.28,
                mean_final_baseline_polarization=0.40,
            ),
            AblationCellSummary(
                condition_id="ungrounded_hk_shock",
                grounded=False,
                topology=NetworkTopology.ECHO_CHAMBER,
                dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
                intervention_strategy=InterventionStrategy.FRAMING_SHOCK,
                num_seeds=2,
                mean_delta_polarization=-0.04,
                std_delta_polarization=0.01,
                ci95_delta_polarization=0.0139,
                mean_final_counterfactual_polarization=0.36,
                mean_final_baseline_polarization=0.40,
            ),
        ],
        total_runs=4,
    )
    eval_model = EvaluationReport(
        dataset_id="municipal_ai_hearings",
        mode="offline",
        macro_f1=0.81,
        micro_f1=0.84,
        cohens_kappa=0.72,
        krippendorffs_alpha=0.70,
        stance_mae=None,
        span_grounding_fidelity=0.98,
        per_code_f1={"PUBLIC_OVERSIGHT": 0.85, "LABOR_DISPLACEMENT": 0.77},
        telemetry=[
            LLMCallTelemetry(
                provider="offline",
                model="deterministic-lexicon",
                latency_ms=1.5,
                prompt_tokens=0,
                completion_tokens=0,
                estimated_cost_usd=0.0,
                used_fallback=True,
                cached=False,
                error=None,
            )
        ],
        num_docs=12,
        num_annotations=24,
    )

    html_pydantic = render_observatory_html(
        corpus_records=records,
        annotations=anns,
        irr=irr,
        graph=graph,
        agents=agents,
        sim=sim,
        ablation=ablation_model,
        evaluation=eval_model,
    )
    payload_p = _extract_embedded_json(html_pydantic)
    assert len(payload_p["ablation"]["cells"]) == 2
    assert payload_p["ablation"]["total_runs"] == 4
    assert payload_p["evaluation"]["stance_mae"] is None
    assert payload_p["evaluation"]["macro_f1"] == 0.81
    assert len(payload_p["evaluation"]["telemetry"]) == 1

    html_dict = render_observatory_html(
        corpus_records=records,
        annotations=anns,
        irr=irr,
        graph=graph,
        agents=agents,
        sim=sim,
        ablation=ablation_model.model_dump(mode="json"),
        evaluation=eval_model.model_dump(mode="json"),
    )
    payload_d = _extract_embedded_json(html_dict)
    assert payload_d["ablation"] == payload_p["ablation"]
    assert payload_d["evaluation"] == payload_p["evaluation"]


def test_strict_xss_and_placeholder_collision_escaping(tmp_path: Path) -> None:
    """XSS tags, HTML comments, line separators, and placeholders escape."""
    records, anns, irr, graph, agents, sim = _build_sample_pipeline(tmp_path)
    evil = (
        "</script><img src=x onerror=alert(1)>"
        "<!-- comment -->&raw=1\u2028\u2029__EMBEDDED_JSON____DPOL__"
    )
    records[0]["sanitized_text"] = f"Safe prefix {evil} safe suffix"
    evil_int = InterventionSpec(
        name=f"Shock {evil}",
        target_tick=2,
        description=f"Desc {evil}",
        strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
    )
    evil_sim = sim.model_copy(
        update={
            "intervention": evil_int,
            "dynamics_model": DynamicsModel.DEFFUANT_WEISBUCH,
        }
    )

    html_doc = render_observatory_html(
        records, anns, irr, graph, agents, evil_sim
    )

    assert "</script><img" not in html_doc
    assert "<img src=x onerror=alert(1)>" not in html_doc
    json_match = re.search(
        r'<script id="agora-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    assert json_match is not None
    raw_json = json_match.group(1)
    assert "<" not in raw_json
    assert ">" not in raw_json
    assert "&" not in raw_json
    assert "\u2028" not in raw_json
    assert "\u2029" not in raw_json
    assert "<!--" not in raw_json
    assert "-->" not in raw_json
    html_body = html_doc.replace(json_match.group(0), "")
    assert "<img src=x" not in html_body
    assert "<!-- comment -->" not in html_doc
    assert "&lt;/script&gt;&lt;img src=x onerror=alert(1)&gt;" in html_doc
    assert "deffuant_weisbuch" in html_doc
    assert "bridge_tie_injection" in html_doc

    payload = json.loads(raw_json)
    assert payload == _extract_embedded_json(html_doc)
    assert evil in payload["corpus"][0]["text"]
    assert payload["sim"]["intervention"]["name"] == f"Shock {evil}"
    assert payload["sim"]["intervention"]["description"] == f"Desc {evil}"


def test_embedded_javascript_syntax_valid_with_node(tmp_path: Path) -> None:
    """Embedded executable JS passes `node --check` without syntax errors."""
    records, anns, irr, graph, agents, sim = _build_sample_pipeline(tmp_path)
    html_doc = render_observatory_html(records, anns, irr, graph, agents, sim)

    scripts = re.findall(r"<script>(.*?)</script>", html_doc, flags=re.DOTALL)
    assert len(scripts) == 1
    js_code = scripts[0]
    assert "innerHTML" not in js_code

    node_bin = shutil.which("node")
    if node_bin:
        js_file = tmp_path / "observatory.js"
        js_file.write_text(js_code, encoding="utf-8")
        proc = subprocess.run(
            [node_bin, "--check", str(js_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr


def test_empty_and_degenerate_inputs_render_without_error() -> None:
    """Empty corpus, graph, agents, annotations, and trajectories succeed."""
    empty_sim = SimulationComparisonResult(
        seed=1,
        topology=NetworkTopology.COMPLETE,
        agent_count=1,
        ticks=1,
        intervention=InterventionSpec(
            name="No-op",
            target_tick=1,
            description="Empty trajectory edge case",
        ),
        baseline_trajectory=[],
        counterfactual_trajectory=[],
        delta_polarization=0.0,
        delta_mean_opinion=0.0,
        summary="Empty simulation",
        deliberation=None,
    )
    html_doc = render_observatory_html(
        corpus_records=[],
        annotations=[],
        irr=IRRReport(
            total_documents=0,
            total_codes=0,
            percent_agreement=1.0,
            cohens_kappa=0.0,
        ),
        graph=DiscourseGraph(),
        agents=[],
        sim=empty_sim,
    )
    assert "<!DOCTYPE html>" in html_doc
    payload = _extract_embedded_json(html_doc)
    assert payload["corpus"] == []
    assert payload["graph"] == {"nodes": [], "edges": []}
    assert payload["agents"] == []
