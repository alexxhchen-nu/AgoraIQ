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
