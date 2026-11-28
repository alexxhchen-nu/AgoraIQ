"""Tests for v0.2.0 interactive HTML observatory and `agora report` CLI."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from agoraiq.cli import app, create_demo_corpus
from agoraiq.codebook import run_dual_pass_coding
from agoraiq.discourse import build_discourse_graph
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.report_html import render_observatory_html
from agoraiq.simulator import compile_grounded_agents, run_social_simulation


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

    html = render_observatory_html(
        corpus_records=records,
        annotations=anns,
        irr=irr,
        graph=graph,
        agents=agents,
        sim=sim,
    )

    assert "<!DOCTYPE html>" in html
    assert "AgoraIQ" in html
    # Air-gapped IRB check: no external http(s) script or stylesheet loads
    assert 'src="http' not in html
    assert 'href="http' not in html
    # XSS script-breakout check: raw </script><script> must be escaped in JSON
    assert "</script><script>" not in html
    assert "Baseline" in html
    assert "Counterfactual" in html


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

    # Standalone `agora report --dir` regenerates collision-safe explorer_1.html
    rep_dir = tmp_path / "standalone_rep"
    create_demo_corpus(rep_dir)
    runner.invoke(app, ["code", "--dir", str(rep_dir), "--offline"])
    runner.invoke(
        app, ["simulate", "--dir", str(rep_dir), "--ticks", "8", "--seed", "42"]
    )
    res_rep = runner.invoke(app, ["report", "--dir", str(rep_dir)])
    assert res_rep.exit_code == 0, res_rep.stdout
    assert (rep_dir / "agoraiq_output" / "explorer.html").exists()
