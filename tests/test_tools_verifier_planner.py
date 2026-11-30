"""Tests for pipeline tools, post-step disk verifier, and workflow planner."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from agoraiq.models import ActionType, RiskLevel, WorkflowStep
from agoraiq.planner import WorkflowPlanner, build_fallback_plan
from agoraiq.tools import (
    execute_step_action,
    preview_step_action,
    resolve_collision_safe_path,
)
from agoraiq.verifier import verify_step_execution


def _write_sample_corpus(corpus_dir: Path) -> None:
    """Populate sample CSS fieldwork files in corpus_dir."""
    corpus_dir.mkdir(parents=True, exist_ok=True)
    (corpus_dir / "doc_01.txt").write_text(
        "Participant alice@civic.org (415-555-1234): Transparent public "
        "oversight and citizen assemblies strengthen institutional trust.",
        encoding="utf-8",
    )
    (corpus_dir / "doc_02.txt").write_text(
        "Warehouse workers face automation layoffs and wage precarity while "
        "corporate monopolies capture regulatory agencies.",
        encoding="utf-8",
    )
    (corpus_dir / "doc_03.txt").write_text(
        "Scientific innovation and climate equity require participatory "
        "community deliberation and universal public health protection.",
        encoding="utf-8",
    )


def test_resolve_collision_safe_path(tmp_path: Path) -> None:
    """Collision-safe path appends _1, _2 instead of overwriting files."""
    first = tmp_path / "report.json"
    assert resolve_collision_safe_path(first) == first

    first.write_text("{}", encoding="utf-8")
    second = resolve_collision_safe_path(first)
    assert second == tmp_path / "report_1.json"

    second.write_text("{}", encoding="utf-8")
    third = resolve_collision_safe_path(first)
    assert third == tmp_path / "report_2.json"


def test_full_five_step_tools_and_verifier_pass_and_collision(
    tmp_path: Path,
) -> None:
    """All 5 pipeline steps preview, execute, verify, and protect collisions."""
    corpus_dir = tmp_path / "corpus"
    _write_sample_corpus(corpus_dir)

    plan = build_fallback_plan(
        goal="Run full CSS study",
        target_directory=corpus_dir,
        topology="echo_chamber",
        seed=42,
    )
    assert len(plan.steps) == 5

    for step in plan.steps:
        preview_lines = preview_step_action(step)
        assert len(preview_lines) >= 1
        output = execute_step_action(step)
        ver = verify_step_execution(step, output)
        assert ver.verified is True
        assert "[✓] Verified" in ver.message

    out_dir = corpus_dir / "agoraiq_output"
    assert (out_dir / "sanitized_corpus.jsonl").exists()
    assert (out_dir / "qualitative_annotations.jsonl").exists()
    assert (out_dir / "irr_report.json").exists()
    assert (out_dir / "discourse_graph.json").exists()
    assert (out_dir / "discourse_edges.csv").exists()
    assert (out_dir / "grounded_agents.json").exists()
    assert (out_dir / "simulation_results.json").exists()
    assert (out_dir / "replication_report.md").exists()

    # Re-running step 1 without overwrite flag creates _1 collision-safe file
    out_again = execute_step_action(plan.steps[0])
    ver_again = verify_step_execution(plan.steps[0], out_again)
    assert ver_again.verified is True
    assert Path(out_again["sanitized_corpus_path"]).name == (
        "sanitized_corpus_1.jsonl"
    )


def test_verifier_detects_missing_corrupt_or_hallucinated_artifacts(
    tmp_path: Path,
) -> None:
    """verify_step_execution rejects missing files and bad quote offsets."""
    step_ingest = WorkflowStep(
        step_id=1,
        title="Ingest",
        description="Ingest corpus",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    bad_ver = verify_step_execution(
        step_ingest, {"sanitized_corpus_path": str(tmp_path / "missing.jsonl")}
    )
    assert bad_ver.verified is False

    # Corrupt quote mismatch check for QUALITATIVE_CODING
    corpus_file = tmp_path / "sanitized_corpus.jsonl"
    corpus_file.write_text(
        json.dumps({"doc_id": "d1", "sanitized_text": "Actual text here."})
        + "\n",
        encoding="utf-8",
    )
    ann_file = tmp_path / "qualitative_annotations.jsonl"
    ann_file.write_text(
        json.dumps(
            {
                "doc_id": "d1",
                "coder_id": "coder_a",
                "code_id": "INST_TRUST",
                "quote": "Hallucinated quote!",
                "start_char": 0,
                "end_char": 19,
                "stance": 0.5,
                "confidence": 0.8,
                "rationale": "Bad",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    irr_file = tmp_path / "irr_report.json"
    irr_file.write_text(
        json.dumps(
            {
                "total_documents": 1,
                "total_codes": 1,
                "percent_agreement": 1.0,
                "cohens_kappa": 1.0,
                "per_code_kappa": {"INST_TRUST": 1.0},
                "adjudication_needed": [],
            }
        ),
        encoding="utf-8",
    )
    step_code = WorkflowStep(
        step_id=2,
        title="Code",
        description="Code",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    hallucinated_ver = verify_step_execution(
        step_code,
        {
            "sanitized_corpus_path": str(corpus_file),
            "annotations_path": str(ann_file),
            "irr_report_path": str(irr_file),
        },
    )
    assert hallucinated_ver.verified is False
    assert "quote" in hallucinated_ver.message.lower()

    # Empty (0-byte) file check
    empty_file = tmp_path / "empty.jsonl"
    empty_file.write_text("", encoding="utf-8")
    empty_ver = verify_step_execution(
        step_ingest, {"sanitized_corpus_path": str(empty_file)}
    )
    assert empty_ver.verified is False
    assert "empty" in empty_ver.message.lower()

    # Simulation trajectory tick mismatch check
    bad_sim_file = tmp_path / "bad_sim.json"
    bad_sim_file.write_text(
        json.dumps(
            {
                "seed": 42,
                "topology": "echo_chamber",
                "agent_count": 4,
                "ticks": 5,
                "intervention": {
                    "name": "Test",
                    "target_tick": 2,
                    "opinion_shift": 0.1,
                    "confidence_boost": 0.1,
                    "target_fraction": 0.5,
                    "description": "Test",
                },
                "baseline_trajectory": [
                    {
                        "tick": 0,
                        "mean_opinion": 0.0,
                        "opinion_std": 0.2,
                        "polarization_index": 0.2,
                        "consensus_clusters": 1,
                        "active_edges": 2,
                    }
                ],
                "counterfactual_trajectory": [
                    {
                        "tick": 0,
                        "mean_opinion": 0.0,
                        "opinion_std": 0.2,
                        "polarization_index": 0.2,
                        "consensus_clusters": 1,
                        "active_edges": 2,
                    }
                ],
                "delta_polarization": 0.0,
                "delta_mean_opinion": 0.0,
                "summary": "Short trajectory",
            }
        ),
        encoding="utf-8",
    )
    step_sim = WorkflowStep(
        step_id=4,
        title="Sim",
        description="Sim",
        action_type=ActionType.RUN_SOCIAL_SIMULATION,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    bad_sim_ver = verify_step_execution(
        step_sim, {"simulation_results_path": str(bad_sim_file)}
    )
    assert bad_sim_ver.verified is False

    # Incomplete replication report check
    bad_rep_file = tmp_path / "bad_rep.md"
    bad_rep_file.write_text("# Incomplete Report\n", encoding="utf-8")
    step_rep = WorkflowStep(
        step_id=5,
        title="Export",
        description="Export",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    bad_rep_ver = verify_step_execution(
        step_rep, {"replication_report_path": str(bad_rep_file)}
    )
    assert bad_rep_ver.verified is False


def test_workflow_planner_offline_and_live_llm_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WorkflowPlanner generates deterministic fallback or live LLM plans."""
    offline_planner = WorkflowPlanner(force_offline=True)
    plan = offline_planner.create_plan(
        goal="Study civic deliberation",
        target_directory=tmp_path,
        topology="watts_strogatz",
        seed=99,
    )
    assert len(plan.steps) == 5
    assert plan.steps[3].parameters["topology"] == "watts_strogatz"
    assert plan.steps[3].parameters["seed"] == 99

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    online_planner = WorkflowPlanner(force_offline=False)
    llm_plan_dict = plan.model_dump(mode="json")
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(llm_plan_dict)
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch("agoraiq.planner.litellm.completion", return_value=mock_resp):
        live_plan = online_planner.create_plan(
            goal="Study civic deliberation",
            target_directory=tmp_path,
        )
        assert len(live_plan.steps) == 5

    with patch(
        "agoraiq.planner.litellm.completion",
        side_effect=RuntimeError("Network down"),
    ):
        fb_plan = online_planner.create_plan(
            goal="Study civic deliberation",
            target_directory=tmp_path,
        )
        assert len(fb_plan.steps) == 5


def test_v030_parameterized_planner_tools_and_verifiers(tmp_path: Path) -> None:
    """v0.3.0 planner, inductive coding, dynamics, and standalone verifiers."""
    from agoraiq.ablation import run_ablation_study, write_ablation_result
    from agoraiq.codebook import default_css_codebook, run_dual_pass_coding
    from agoraiq.datasets import get_builtin_dataset
    from agoraiq.evaluation import evaluate_coding, write_evaluation_report
    from agoraiq.models import (
        AblationExperimentSpec,
        DynamicsModel,
        InterventionStrategy,
        NetworkTopology,
    )
    from agoraiq.tools import (
        ParameterizedWorkflowPlanner,
        build_intervention_from_params,
    )
    from agoraiq.verifier import (
        verify_ablation_result,
        verify_evaluation_report,
    )

    assert build_intervention_from_params({}, 10) is None
    iv_dict = build_intervention_from_params(
        {"intervention": {"strategy": "norm_broadcast", "duration_ticks": 2}},
        10,
    )
    assert iv_dict is not None
    assert iv_dict.strategy == InterventionStrategy.NORM_BROADCAST
    assert iv_dict.duration_ticks == 2

    iv_str = build_intervention_from_params(
        {
            "intervention_strategy": "bridge_tie_injection",
            "duration_ticks": 3,
            "rewire_bridges": 5,
        },
        10,
    )
    assert iv_str is not None
    assert iv_str.strategy == InterventionStrategy.BRIDGE_TIE_INJECTION
    assert iv_str.rewire_bridges == 5

    # Run full 5-stage pipeline with dataset_id, inductive=True, custom dynamics
    run_dir = tmp_path / "v030_run"
    planner = ParameterizedWorkflowPlanner(
        force_offline=True,
        extra_params={
            "dataset_id": "municipal_ai_hearings",
            "inductive": True,
            "dynamics_model": DynamicsModel.DEFFUANT_WEISBUCH.value,
            "intervention_strategy": InterventionStrategy.HUB_INOCULATION.value,
            "duration_ticks": 2,
        },
    )
    plan = planner.create_plan(
        goal="v0.3.0 pipeline test",
        target_directory=str(run_dir),
        topology="echo_chamber",
        seed=42,
        ticks=6,
    )
    for step in plan.steps:
        preview = preview_step_action(step)
        assert len(preview) >= 1
        out = execute_step_action(step)
        ver = verify_step_execution(step, out)
        assert ver.verified is True, ver.message

    out_dir = run_dir / "agoraiq_output"
    assert (out_dir / "inductive_codebook.json").exists()

    # Air-gapped HTML verifier rejects external CDN URLs
    bad_html = tmp_path / "bad_explorer.html"
    bad_html.write_text(
        '<!DOCTYPE html><html><script src="https://cdn.example.com/a.js">'
        "</script></html>",
        encoding="utf-8",
    )
    good_md = tmp_path / "good_rep.md"
    good_md.write_text(
        "# Report\nCohen's Kappa\nSimulation\n", encoding="utf-8"
    )
    step_exp = WorkflowStep(
        step_id=5,
        title="Export",
        description="Export",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    cdn_ver = verify_step_execution(
        step_exp,
        {
            "replication_report_path": str(good_md),
            "explorer_html_path": str(bad_html),
        },
    )
    assert cdn_ver.verified is False
    assert "zero-cdn" in cdn_ver.message.lower()

    # Standalone evaluation & ablation verifiers
    records = get_builtin_dataset("municipal_ai_hearings")
    eval_rep = evaluate_coding(
        records, codebook=default_css_codebook(), force_offline=True
    )
    eval_path = write_evaluation_report(eval_rep, out_dir)
    assert verify_evaluation_report(eval_path).verified is True
    assert verify_evaluation_report(tmp_path / "nope.json").verified is False
    bad_json = tmp_path / "bad_eval.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    assert verify_evaluation_report(bad_json).verified is False

    anns, _ = run_dual_pass_coding(records, force_offline=True)
    spec = AblationExperimentSpec(
        seeds=[42],
        topologies=[NetworkTopology.ECHO_CHAMBER],
        dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
        intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
        include_ungrounded_baseline=True,
        ticks=5,
    )
    abl_res = run_ablation_study(records, anns, spec, force_offline=True)
    abl_path = write_ablation_result(abl_res, out_dir)
    assert verify_ablation_result(abl_path).verified is True
    assert verify_ablation_result(tmp_path / "nope_abl.json").verified is False
    assert verify_ablation_result(bad_json).verified is False

    # Re-export picks up evaluation_report.json & ablation_results.json
    re_out = execute_step_action(plan.steps[4])
    assert verify_step_execution(plan.steps[4], re_out).verified is True

    # Verifier rejects empty ablation cells and mismatched total_runs
    empty_abl = tmp_path / "empty_abl.json"
    empty_abl.write_text(
        abl_res.model_copy(update={"cells": []}).model_dump_json(),
        encoding="utf-8",
    )
    assert verify_ablation_result(empty_abl).verified is False

    bad_runs_abl = tmp_path / "bad_runs_abl.json"
    bad_runs_abl.write_text(
        abl_res.model_copy(update={"total_runs": 999}).model_dump_json(),
        encoding="utf-8",
    )
    assert verify_ablation_result(bad_runs_abl).verified is False


def test_jsonl_unicode_line_separators_roundtrip_and_verify(
    tmp_path: Path,
) -> None:
    """CSV and JSONL records with U+2028/U+2029 survive ingest and coding."""
    from agoraiq.tools import _load_jsonl

    corpus_dir = tmp_path / "unicode_sep_corpus"
    corpus_dir.mkdir(parents=True, exist_ok=True)

    # Structured CSV containing U+2028 and U+2029 inside speaker and text
    csv_text = (
        "doc_id,speaker,text\n"
        'csv_1,"Facilitator\u2028LineSep\u2029ParaSep",'
        '"Transparent public oversight\u2028and citizen assemblies\u2029'
        'strengthen institutional trust."\n'
    )
    (corpus_dir / "fieldwork.csv").write_text(csv_text, encoding="utf-8")

    # Structured JSONL containing raw unescaped U+2028 and U+2029
    raw_jsonl_line = json.dumps(
        {
            "doc_id": "jsonl_1",
            "speaker": "Resident\u2028A\u2029B",
            "text": (
                "Scientific innovation\u2028and climate equity\u2029"
                "require participatory community deliberation."
            ),
        },
        ensure_ascii=False,
    )
    assert "\u2028" in raw_jsonl_line and "\u2029" in raw_jsonl_line
    (corpus_dir / "external.jsonl").write_text(
        raw_jsonl_line + "\n", encoding="utf-8"
    )

    step_ingest = WorkflowStep(
        step_id=1,
        title="Ingest",
        description="Ingest corpus",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(corpus_dir)},
    )
    ingest_out = execute_step_action(step_ingest)
    ingest_ver = verify_step_execution(step_ingest, ingest_out)
    assert ingest_ver.verified is True, ingest_ver.message

    sanitized_path = Path(ingest_out["sanitized_corpus_path"])
    raw_sanitized = sanitized_path.read_text(encoding="utf-8")
    assert "\u2028" not in raw_sanitized
    assert "\u2029" not in raw_sanitized

    loaded_records = _load_jsonl(sanitized_path)
    by_id = {rec["doc_id"]: rec for rec in loaded_records}
    assert set(by_id) == {"csv_1", "jsonl_1"}
    assert "\u2028" in by_id["csv_1"]["sanitized_text"]
    assert "\u2029" in by_id["jsonl_1"]["sanitized_text"]

    step_code = WorkflowStep(
        step_id=2,
        title="Code",
        description="Code corpus",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(corpus_dir), "force_offline": True},
    )
    code_out = execute_step_action(step_code)
    code_ver = verify_step_execution(step_code, code_out)
    assert code_ver.verified is True, code_ver.message
    assert code_out["annotation_count"] > 0

    ann_path = Path(code_out["annotations_path"])
    raw_ann = ann_path.read_text(encoding="utf-8")
    assert "\u2028" not in raw_ann
    assert "\u2029" not in raw_ann

    step_graph = WorkflowStep(
        step_id=3,
        title="Graph",
        description="Build discourse graph",
        action_type=ActionType.BUILD_DISCOURSE_GRAPH,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(corpus_dir), "seed": 42},
    )
    graph_out = execute_step_action(step_graph)
    graph_ver = verify_step_execution(step_graph, graph_out)
    assert graph_ver.verified is True, graph_ver.message

    # Direct verification of externally created JSONL with raw U+2028/U+2029
    ext_corpus = tmp_path / "raw_sep_corpus.jsonl"
    ext_corpus.write_text(
        json.dumps(
            {
                "doc_id": "raw_1",
                "sha256": "abc123",
                "sanitized_text": "Line\u2028Para\u2029Text",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    ext_ver = verify_step_execution(
        step_ingest, {"sanitized_corpus_path": str(ext_corpus)}
    )
    assert ext_ver.verified is True, ext_ver.message
    assert _load_jsonl(ext_corpus)[0]["sanitized_text"] == (
        "Line\u2028Para\u2029Text"
    )


def test_verifier_allows_urls_inside_inert_json_script_and_rejects_external(
    tmp_path: Path,
) -> None:
    """Inert JSON payload URLs pass air-gap check; DOM/tag/style URLs fail."""
    from agoraiq.verifier import _has_external_urls

    # (a) Inert application/json payload with unquoted href= and single-quoted
    # XSS payload passes _has_external_urls() and EXPORT_REPLICATION_PACKAGE.
    inert_payload = (
        json.dumps(
            {
                "quotes": [
                    "See href=https://city.gov/audit for oversight details.",
                    "<img src='https://evil.example.com/x.png' "
                    "onerror='alert(1)'>",
                ]
            }
        )
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    safe_html = (
        "<!DOCTYPE html><html><head><style>body{color:#111;}</style></head>"
        "<body><h1>Observatory</h1>"
        f'<script id="agora-data" type="application/json">'
        f"{inert_payload}</script>"
        "<script>const x = 1;</script></body></html>"
    )
    assert _has_external_urls(safe_html) is False

    # Single-quoted and uppercase type='APPLICATION/JSON' are also inert.
    safe_single_quote = (
        "<!DOCTYPE html><html><body>"
        "<script TYPE='APPLICATION/JSON'>\n"
        '{"url": "href=https://city.gov/audit"}\n'
        "</script></body></html>"
    )
    assert _has_external_urls(safe_single_quote) is False

    # End-to-end 5-step pipeline on corpus containing both snippets verifies.
    corpus_dir = tmp_path / "url_corpus"
    corpus_dir.mkdir(parents=True, exist_ok=True)
    (corpus_dir / "forum.jsonl").write_text(
        json.dumps(
            {
                "doc_id": "d1",
                "text": (
                    "Public oversight and transparent audit restore "
                    "institutional trust (see href=https://city.gov/audit "
                    "for details)."
                ),
            }
        )
        + "\n"
        + json.dumps(
            {
                "doc_id": "d2",
                "text": (
                    "Workers face automation layoffs and wage precarity: "
                    "<img src='https://evil.example.com/x.png' "
                    "onerror='alert(1)'>."
                ),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    plan = build_fallback_plan(
        goal="Verify inert JSON URL handling",
        target_directory=corpus_dir,
        topology="echo_chamber",
        seed=42,
        ticks=5,
    )
    last_out: dict[str, object] = {}
    for step in plan.steps:
        last_out = execute_step_action(step)
        ver = verify_step_execution(step, last_out)
        assert ver.verified is True, f"Step {step.step_id}: {ver.message}"
    explorer_path = Path(str(last_out["explorer_html_path"]))
    explorer_html = explorer_path.read_text(encoding="utf-8")
    assert _has_external_urls(explorer_html) is False

    # (b) External src on an application/json <script> opening tag MUST fail.
    bad_json_tag_after = (
        '<!DOCTYPE html><html><script type="application/json" '
        'src="https://cdn.example.com/x.js">{"a": 1}</script></html>'
    )
    bad_json_tag_before = (
        '<!DOCTYPE html><html><script src="https://cdn.example.com/x.js" '
        "type='application/json'>{\"a\": 1}</script></html>"
    )
    assert _has_external_urls(bad_json_tag_after) is True
    assert _has_external_urls(bad_json_tag_before) is True

    good_md = tmp_path / "rep.md"
    good_md.write_text(
        "# Report\nCohen's Kappa\nSimulation\n", encoding="utf-8"
    )
    bad_tag_html = tmp_path / "bad_json_tag.html"
    bad_tag_html.write_text(bad_json_tag_after, encoding="utf-8")
    step_exp = WorkflowStep(
        step_id=5,
        title="Export",
        description="Export",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": str(tmp_path)},
    )
    tag_ver = verify_step_execution(
        step_exp,
        {
            "replication_report_path": str(good_md),
            "explorer_html_path": str(bad_tag_html),
        },
    )
    assert tag_ver.verified is False
    assert "zero-cdn" in tag_ver.message.lower()

    # (c) External URLs outside inert JSON blocks MUST remain rejected.
    rejected_cases = [
        (
            '<!DOCTYPE html><html><head>'
            '<link rel="stylesheet" href="https://cdn.example.com/app.css">'
            "</head></html>"
        ),
        (
            '<!DOCTYPE html><html><script src="https://cdn.example.com/app.js">'
            "</script></html>"
        ),
        (
            "<!DOCTYPE html><html><head><style>"
            "@font-face { src: url(https://cdn.example.com/font.woff2); }"
            "</style></head></html>"
        ),
        (
            "<!DOCTYPE html><html><head><style>"
            '@import "https://cdn.example.com/theme.css";'
            "</style></head></html>"
        ),
        (
            "<!DOCTYPE html><html><body>"
            '<script>const s = "src=https://cdn.example.com/x.js";</script>'
            "</body></html>"
        ),
    ]
    for case_html in rejected_cases:
        assert _has_external_urls(case_html) is True, case_html

