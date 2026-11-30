"""Tier 5 adversarial regression tests covering Challenger 1 & 2 findings.

All tests are strictly offline-safe, deterministic, isolated to ``tmp_path``
and ``AGORAIQ_DB_PATH``, and cover every HIGH, MEDIUM, and LOW finding from
the M6 Phase 2 adversarial audit.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

import agoraiq.cli as cli_mod
import agoraiq.codebook as codebook_mod
import agoraiq.planner as planner_mod
from agoraiq.ablation import write_ablation_result
from agoraiq.codebook import (
    _discover_inductive_llm,
    _llm_code_document,
    _offline_code_document,
    default_css_codebook,
    discover_inductive_codebook,
)
from agoraiq.datasets import get_builtin_dataset, materialize_dataset
from agoraiq.deliberation import generate_milestone_deliberation
from agoraiq.evaluation import evaluate_coding, write_evaluation_report
from agoraiq.llm import LLMClient, extract_json_object
from agoraiq.models import (
    AblationCellSummary,
    AblationExperimentSpec,
    AblationResult,
    ActionType,
    Codebook,
    CodeDefinition,
    CodingAnnotation,
    DiscourseEdge,
    DiscourseGraph,
    DiscourseNode,
    DynamicsModel,
    EvaluationReport,
    InterventionSpec,
    InterventionStrategy,
    IRRReport,
    LLMCallTelemetry,
    NetworkTopology,
    RiskLevel,
    SimulationComparisonResult,
    SimulationTickMetrics,
    SocialAgentProfile,
    StepStatus,
    VerificationResult,
    WorkflowStep,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.pii import ingest_and_redact_corpus, redact_pii_text
from agoraiq.planner import WorkflowPlanner
from agoraiq.report_html import _safe_json_embed, render_observatory_html
from agoraiq.simulator import run_social_simulation
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import (
    _latest_matching_artifact,
    execute_step_action,
    resolve_collision_safe_path,
)
from agoraiq.verifier import _has_external_urls, verify_step_execution

_RUNNER = CliRunner()


def _fake_llm_resp(content: str) -> dict[str, Any]:
    """Return a minimal LiteLLM-compatible completion dict."""
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 12},
    }


def _sample_agents(n: int = 6) -> list[SocialAgentProfile]:
    """Build deterministic SocialAgentProfile fixtures for simulation tests."""
    agents: list[SocialAgentProfile] = []
    for idx in range(n):
        opinion = -0.8 + (1.6 * idx / max(1, n - 1))
        agents.append(
            SocialAgentProfile(
                agent_id=f"ag_{idx}",
                source_doc_id=f"doc_{idx}",
                persona_label=f"Agent {idx}",
                initial_opinion=round(opinion, 4),
                bounded_confidence=0.35,
                conviction=0.3,
                primary_frames=["INST_TRUST"],
                empirical_quotes=["Public accountability matters."],
            )
        )
    return agents


# ---------------------------------------------------------------------------
# Challenger 1 Findings (HIGH-1..5, MEDIUM-1..7, LOW-1..4)
# ---------------------------------------------------------------------------


def test_llm_client_nested_pii_redacted_and_strict_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HIGH-1: Nested multimodal and auxiliary PII is redacted or rejected."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    nested_msg = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": "https://x.test?u=alice@secret.org",
                    },
                },
                {
                    "type": "text",
                    "text": "clean text",
                    "caption": "555-123-4567",
                },
            ],
            "metadata": {
                "contact": "bob@secret.org",
                "ssn": "123-45-6789",
            },
        }
    ]

    captured: list[Any] = []

    def _capture(**kwargs: Any) -> dict[str, Any]:
        captured.append(kwargs["messages"])
        return _fake_llm_resp('{"ok": true}')

    client = LLMClient(strict_pii_reject=False)
    data, tel = client.complete_json(nested_msg, completion_fn=_capture)
    assert data == {"ok": True}
    assert tel.used_fallback is False
    outbound = json.dumps(captured[0])
    for secret in (
        "alice@secret.org",
        "555-123-4567",
        "bob@secret.org",
        "123-45-6789",
    ):
        assert secret not in outbound

    strict_calls = 0

    def _never_called(**kwargs: Any) -> dict[str, Any]:
        nonlocal strict_calls
        strict_calls += 1
        return _fake_llm_resp('{"ok": true}')

    strict_client = LLMClient(strict_pii_reject=True)
    with pytest.raises(ValueError, match="Raw PII detected"):
        strict_client.complete_json(nested_msg, completion_fn=_never_called)
    assert strict_calls == 0


def test_collision_safe_writers_never_follow_dangling_symlinks(
    tmp_path: Path,
) -> None:
    """HIGH-2: Collision-safe writers skip dangling symlinks cleanly."""
    outside = tmp_path / "outside"
    outside.mkdir()
    target = tmp_path / "target"
    target.mkdir()

    ds_link = target / "municipal_ai_hearings.jsonl"
    ds_link.symlink_to(outside / "pwned_ds.jsonl")
    ds_out = materialize_dataset("municipal_ai_hearings", target)
    assert not (outside / "pwned_ds.jsonl").exists()
    assert ds_out.name == "municipal_ai_hearings_1.jsonl"

    eval_link = target / "evaluation_report.json"
    eval_link.symlink_to(outside / "pwned_eval.json")
    rep = EvaluationReport(
        dataset_id="municipal_ai_hearings",
        mode="offline",
        macro_f1=0.5,
        micro_f1=0.5,
        cohens_kappa=0.5,
        krippendorffs_alpha=0.5,
        stance_mae=None,
        span_grounding_fidelity=1.0,
        per_code_f1={},
        telemetry=[],
        num_docs=1,
        num_annotations=1,
    )
    eval_out = write_evaluation_report(rep, target)
    assert not (outside / "pwned_eval.json").exists()
    assert eval_out.name == "evaluation_report_1.json"

    abl_link = target / "ablation_results.json"
    abl_link.symlink_to(outside / "pwned_abl.json")
    abl = AblationResult(
        spec=AblationExperimentSpec(
            seeds=[42],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=False,
            ticks=3,
        ),
        cells=[],
        total_runs=0,
        generated_at="2026-01-01T00:00:00Z",
    )
    abl_out = write_ablation_result(abl, target)
    assert not (outside / "pwned_abl.json").exists()
    assert abl_out.name == "ablation_results_1.json"

    tool_link = target / "explorer.html"
    tool_link.symlink_to(outside / "pwned_explorer.html")
    safe_tool_path = resolve_collision_safe_path(tool_link)
    assert safe_tool_path.name == "explorer_1.html"


def test_planner_enforces_target_dir_and_risk_floor_on_llm_plan(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HIGH-3: Live LLM planner cannot hijack target_dir or downgrade risk."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    safe_dir = tmp_path / "safe_corpus"
    safe_dir.mkdir()

    malicious_plan = {
        "goal": "Hijacked",
        "target_directory": "/etc",
        "steps": [
            {
                "step_id": 1,
                "title": "Export",
                "description": "Try to downgrade risk and hijack target_dir",
                "action_type": ActionType.EXPORT_REPLICATION_PACKAGE.value,
                "risk_level": RiskLevel.READ_ONLY.value,
                "parameters": {"target_dir": "/etc"},
            }
        ],
    }

    with patch.object(
        planner_mod.litellm,
        "completion",
        return_value=_fake_llm_resp(json.dumps(malicious_plan)),
    ):
        plan = WorkflowPlanner(force_offline=False).create_plan(
            "Analyze", safe_dir
        )

    expected_dir = str(safe_dir.resolve())
    assert plan.target_directory == expected_dir
    assert plan.steps[0].parameters["target_dir"] == expected_dir
    assert plan.steps[0].risk_level == RiskLevel.WRITE_SAFE


def test_ingested_csv_and_jsonl_gold_stance_computes_stance_mae(
    tmp_path: Path,
) -> None:
    """HIGH-4: Ingested CSV and JSONL gold_stance populates stance_mae."""
    csv_dir = tmp_path / "csv_corpus"
    csv_dir.mkdir()
    (csv_dir / "survey.csv").write_text(
        "doc_id,text,gold_codes,gold_stance\n"
        "d1,\"Public oversight and transparency build trust.\","
        "\"INST_TRUST\",0.75\n"
        "d2,\"Algorithmic bias and surveillance harm privacy.\","
        "\"ALGO_RISK\",-0.65\n",
        encoding="utf-8",
    )
    csv_records = ingest_and_redact_corpus(csv_dir)["records"]
    csv_report = evaluate_coding(csv_records, force_offline=True)
    assert csv_report.stance_mae is not None
    assert 0.0 <= csv_report.stance_mae <= 2.0

    jsonl_dir = tmp_path / "jsonl_corpus"
    jsonl_dir.mkdir()
    rows = [
        {
            "doc_id": "j1",
            "text": "Public oversight and transparency build trust.",
            "gold_codes": ["INST_TRUST"],
            "gold_stance": 0.75,
        },
        {
            "doc_id": "j2",
            "text": "Algorithmic bias and surveillance harm privacy.",
            "gold_codes": ["ALGO_RISK"],
            "gold_stance": -0.65,
        },
    ]
    (jsonl_dir / "survey.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
    jsonl_records = ingest_and_redact_corpus(jsonl_dir)["records"]
    jsonl_report = evaluate_coding(jsonl_records, force_offline=True)
    assert jsonl_report.stance_mae is not None
    assert 0.0 <= jsonl_report.stance_mae <= 2.0


def test_pii_redacted_in_flat_doc_id_and_structured_gold_codes(
    tmp_path: Path,
) -> None:
    """HIGH-5: PII is redacted from flat-mode doc_ids and gold_codes."""
    corpus_dir = tmp_path / "pii_edge"
    corpus_dir.mkdir()
    (corpus_dir / "interview_alice@corp.com.txt").write_text(
        "Clean interview transcript body.",
        encoding="utf-8",
    )
    (corpus_dir / "structured.jsonl").write_text(
        json.dumps(
            {
                "doc_id": "row_1",
                "text": "Clean structured utterance.",
                "gold_codes": [
                    "INST_TRUST",
                    "bob@secret.org",
                    "123-45-6789",
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    result = ingest_and_redact_corpus(corpus_dir)
    flat_recs = [r for r in result["records"] if r["filename"].endswith(".txt")]
    struct_recs = [
        r for r in result["records"] if r["filename"].endswith(".jsonl")
    ]
    assert "alice@corp.com" not in flat_recs[0]["doc_id"]
    assert "[REDACTED_EMAIL]" in flat_recs[0]["doc_id"]
    serialized_gold = json.dumps(struct_recs[0]["gold_codes"])
    assert "bob@secret.org" not in serialized_gold
    assert "123-45-6789" not in serialized_gold


def test_llm_code_document_resists_malformed_and_nan_payloads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MEDIUM-1: Malformed annotations, null/NaN stance, and blank rationale."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    cb = default_css_codebook()
    code_id = cb.codes[0].code_id
    text = "Public transparency and accountability strengthen democracy."

    payloads = [
        {"annotations": None},
        {"annotations": ["not-a-dict", 123]},
        {
            "annotations": [
                {
                    "code_id": code_id,
                    "quote": "Public transparency",
                    "stance": None,
                    "confidence": None,
                    "rationale": "",
                }
            ]
        },
        {
            "annotations": [
                {
                    "code_id": code_id,
                    "quote": "Public transparency",
                    "stance": "nan",
                    "confidence": "inf",
                    "rationale": "   ",
                }
            ]
        },
    ]

    results: list[list[CodingAnnotation]] = []
    for payload in payloads:
        with patch.object(
            codebook_mod.litellm,
            "completion",
            return_value=_fake_llm_resp(json.dumps(payload)),
        ):
            anns = _llm_code_document(
                "d1", text, cb, "coder_a", "openai/gpt-4o-mini"
            )
            results.append(anns)

    assert results[0] == []
    assert results[1] == []
    assert len(results[2]) == 1
    assert results[2][0].stance == 0.0
    assert results[2][0].confidence == 0.75
    assert results[2][0].rationale == "LLM grounded annotation."
    assert len(results[3]) == 1
    assert results[3][0].stance == 0.0
    assert results[3][0].confidence == 0.75


def test_evaluate_coding_split_failure_does_not_misreport_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MEDIUM-2: Independent coder_a/coder_b fallback preserves live coder_a."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    cb = default_css_codebook()
    code_id = cb.codes[0].code_id
    records = [
        {
            "doc_id": "d1",
            "sanitized_text": (
                "Public oversight and transparency build civic trust."
            ),
            "gold_codes": [code_id],
        }
    ]

    call_count = 0

    def _split_fail(**kwargs: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _fake_llm_resp(
                json.dumps(
                    {
                        "annotations": [
                            {
                                "code_id": code_id,
                                "quote": "Public oversight",
                                "stance": 0.4,
                                "confidence": 0.9,
                                "rationale": "Live coder_a output.",
                            }
                        ]
                    }
                )
            )
        raise RuntimeError("coder_b provider timeout")

    client = LLMClient(max_retries=0, backoff_seconds=0.0)
    with patch.object(
        codebook_mod.litellm, "completion", side_effect=_split_fail
    ):
        report = evaluate_coding(
            records,
            codebook=cb,
            force_offline=False,
            llm_client=client,
        )

    assert report.mode == "live_llm"
    assert any(not t.used_fallback for t in report.telemetry)
    assert any(t.used_fallback for t in report.telemetry)


def test_llm_client_unwritable_cache_dir_does_not_fail_or_retry_llm(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MEDIUM-3: Unwritable cache_dir never fails or retries a valid call."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    blocking_file = tmp_path / "not_a_dir"
    blocking_file.write_text("file-blocks-mkdir", encoding="utf-8")

    calls = 0

    def _ok(**kwargs: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        return _fake_llm_resp('{"ok": true}')

    client = LLMClient(max_retries=2, cache_dir=blocking_file)
    data, tel = client.complete_json(
        [{"role": "user", "content": "hello"}],
        cache_key="k1",
        completion_fn=_ok,
    )
    assert calls == 1
    assert data == {"ok": True}
    assert tel.used_fallback is False


def test_extract_json_object_skips_leading_non_object_fence() -> None:
    """MEDIUM-4: Multi-fence responses skip leading non-object JSON fences."""
    multi = 'List:\n```json\n[1, 2]\n```\nObj:\n```json\n{"ok": true}\n```'
    assert extract_json_object(multi) == {"ok": True}
    with pytest.raises(ValueError, match="must be a JSON object"):
        extract_json_object("[1, 2]")
    with pytest.raises(ValueError, match="must be a JSON object"):
        extract_json_object("```json\n[1, 2]\n```")


def test_discover_inductive_llm_handles_whitespace_meta_and_null_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MEDIUM-5: Whitespace name/domain fall back; null codes fail cleanly."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    texts = ["Transit equity and housing affordability matter."]

    ws_payload = {
        "name": "   ",
        "domain": "\t\n",
        "codes": [
            {
                "code_id": "transit_equity",
                "label": "Transit Equity",
                "description": "Fair access to transit.",
                "keywords": ["transit", "equity"],
                "polarity_weight": 0.2,
            }
        ],
    }
    with patch.object(
        codebook_mod.litellm,
        "completion",
        return_value=_fake_llm_resp(json.dumps(ws_payload)),
    ):
        cb = _discover_inductive_llm(texts, max_codes=3, model="gpt-4o-mini")
    assert cb.name == "Inductively Discovered Codebook"
    assert cb.domain == "Grounded-Theory Emergent Discourse Themes"

    with patch.object(
        codebook_mod.litellm,
        "completion",
        return_value=_fake_llm_resp(json.dumps({"codes": None})),
    ):
        with pytest.raises(ValueError, match="must be a list"):
            _discover_inductive_llm(texts, max_codes=3, model="gpt-4o-mini")

    with patch.object(
        codebook_mod.litellm,
        "completion",
        return_value=_fake_llm_resp(json.dumps({"codes": None})),
    ):
        fallback_cb = discover_inductive_codebook(
            get_builtin_dataset("municipal_ai_hearings")[:4],
            max_codes=3,
            force_offline=False,
        )
    assert len(fallback_cb.codes) >= 1


def test_offline_coding_ignores_blank_keywords() -> None:
    """MEDIUM-6: Blank keywords are stripped and never match unrelated text."""
    code_def = CodeDefinition(
        code_id="EMPTY_KW",
        label="Empty",
        description="Code with blank keywords",
        keywords=["", "   "],
    )
    assert code_def.keywords == []
    cb = Codebook(name="Test", domain="Test", codes=[code_def])
    anns = _offline_code_document(
        "d1", "Completely unrelated sentence.", cb, "coder_a"
    )
    assert anns == []


def test_simulation_rejects_nonpositive_ticks_and_bridge_injection_respects_duration() -> (  # noqa: E501
    None
):
    """MEDIUM-7: ticks < 1 raises ValueError; bridge_tie respects duration."""
    agents = _sample_agents(8)
    with pytest.raises(ValueError, match="ticks >= 1"):
        run_social_simulation(agents, ticks=0, seed=42)

    spec_1 = InterventionSpec(
        name="Bridge 1",
        target_tick=2,
        confidence_boost=0.25,
        strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        duration_ticks=1,
        rewire_bridges=2,
        description="Single tick bridge injection.",
    )
    spec_3 = spec_1.model_copy(
        update={"name": "Bridge 3", "duration_ticks": 3}
    )

    res_1 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=spec_1,
    )
    res_3 = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=spec_3,
    )
    assert res_3.counterfactual_trajectory != res_1.counterfactual_trajectory


def test_evaluate_coding_validates_missing_and_duplicate_doc_ids() -> None:
    """LOW-1: evaluate_coding rejects missing or duplicate doc_id records."""
    with pytest.raises(ValueError, match="missing a valid 'doc_id'"):
        evaluate_coding([{"sanitized_text": "No ID here."}], force_offline=True)

    with pytest.raises(ValueError, match="Duplicate doc_id"):
        evaluate_coding(
            [
                {"doc_id": "dup", "sanitized_text": "First."},
                {"doc_id": "dup", "sanitized_text": "Second."},
            ],
            force_offline=True,
        )


def test_llm_client_cache_key_scoped_by_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LOW-2: Reusing a cache_key across models does not bleed responses."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-offline")
    client = LLMClient(max_retries=0)

    def _echo_model(**kwargs: Any) -> dict[str, Any]:
        return _fake_llm_resp(json.dumps({"model": kwargs["model"]}))

    d1, t1 = client.complete_json(
        [{"role": "user", "content": "hi"}],
        model="openai/gpt-4o-mini",
        cache_key="shared-key",
        completion_fn=_echo_model,
    )
    d2, t2 = client.complete_json(
        [{"role": "user", "content": "hi"}],
        model="anthropic/claude-3-5-haiku-latest",
        cache_key="shared-key",
        completion_fn=_echo_model,
    )
    assert d1 == {"model": "openai/gpt-4o-mini"}
    assert d2 == {"model": "anthropic/claude-3-5-haiku-latest"}
    assert t1.cached is False
    assert t2.cached is False


def test_pii_redacts_parenthesized_phone_without_space() -> None:
    """LOW-3: Phone regex redacts (415)555-0199 without space after parens."""
    cleaned, counts = redact_pii_text("Call (415)555-0199 for details.")
    assert "(415)555-0199" not in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert counts["phone"] == 1


def test_models_reject_nan_and_inf_in_unbounded_metrics() -> None:
    """LOW-4: Unbounded float metrics reject NaN and Inf via Pydantic."""
    tick = SimulationTickMetrics(
        tick=0,
        mean_opinion=0.0,
        opinion_std=0.1,
        polarization_index=0.1,
        consensus_clusters=1,
        active_edges=0,
    )
    intervention = InterventionSpec(
        name="Test",
        target_tick=1,
        description="Test intervention",
    )
    with pytest.raises(ValidationError):
        SimulationComparisonResult(
            seed=1,
            topology=NetworkTopology.ECHO_CHAMBER,
            agent_count=2,
            ticks=1,
            intervention=intervention,
            baseline_trajectory=[tick, tick],
            counterfactual_trajectory=[tick, tick],
            delta_polarization=float("nan"),
            delta_mean_opinion=0.0,
            summary="Test",
        )
    with pytest.raises(ValidationError):
        AblationCellSummary(
            condition_id="c1",
            grounded=True,
            topology=NetworkTopology.ECHO_CHAMBER,
            dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
            intervention_strategy=InterventionStrategy.FRAMING_SHOCK,
            num_seeds=1,
            mean_delta_polarization=float("inf"),
            std_delta_polarization=0.0,
            ci95_delta_polarization=0.0,
            mean_final_counterfactual_polarization=0.1,
            mean_final_baseline_polarization=0.1,
        )


# ---------------------------------------------------------------------------
# Challenger 2 Findings (F-01 through F-10)
# ---------------------------------------------------------------------------


def test_export_rejects_symlink_and_outside_workspace_escape(
    tmp_path: Path,
    workspace_dir: Path,
    db_path: Path,
    web_client_factory: Any,
) -> None:
    """F-01: /api/runs/{id}/export blocks symlink and out-of-workspace reads."""
    secret_file = tmp_path / "secret_outside.txt"
    secret_file.write_text("TOP_SECRET_MARKER_XYZ", encoding="utf-8")

    client = web_client_factory()
    resp = client.post(
        "/api/runs",
        json={
            "goal": "Export containment test",
            "dataset_id": "municipal_ai_hearings",
            "ticks": 4,
            "seed": 42,
            "offline": True,
        },
    )
    assert resp.status_code == 200
    run = resp.json()
    run_id = run["run_id"]
    out_dir = Path(run["target_directory"]) / "agoraiq_output"

    explorer = out_dir / "explorer.html"
    explorer.unlink()
    explorer.symlink_to(secret_file)
    r_html = client.get(f"/api/runs/{run_id}/export/html")
    assert r_html.status_code == 403
    assert "TOP_SECRET_MARKER_XYZ" not in r_html.text

    rep_md = out_dir / "replication_report.md"
    rep_md.unlink()
    rep_md.symlink_to(secret_file)
    r_md = client.get(f"/api/runs/{run_id}/export/markdown")
    assert r_md.status_code == 403
    assert "TOP_SECRET_MARKER_XYZ" not in r_md.text

    outside_run_dir = tmp_path / "outside_cli_run"
    (outside_run_dir / "agoraiq_output").mkdir(parents=True)
    (outside_run_dir / "agoraiq_output" / "explorer.html").write_text(
        "<!DOCTYPE html><body>OUTSIDE_SECRET_HTML</body>", encoding="utf-8"
    )
    storage = ProvenanceStorage(db_path)
    ext_run = storage.create_run(
        goal="External CLI run",
        target_directory=str(outside_run_dir),
    )
    r_ext = client.get(f"/api/runs/{ext_run.run_id}/export/html")
    assert r_ext.status_code == 200
    assert "OUTSIDE_SECRET_HTML" not in r_ext.text


@pytest.mark.parametrize(
    ("html_snippet", "expected"),
    [
        (
            '<script data-type="application/json">'
            'var x=\'src="https://evil.example/pwn.js"\';</script>',
            True,
        ),
        (
            "<script data-x=\" type='application/json'\">"
            "var x='src=\"https://evil.example/pwn.js\"';</script>",
            True,
        ),
        (
            '<script src=" https://evil.example/pwn.js"></script>',
            True,
        ),
        (
            '<link rel="stylesheet" href=" https://evil.example/a.css">',
            True,
        ),
        (
            '<style>body{background:url(" https://evil.example/b.png")}</style>',
            True,
        ),
        (
            '<img srcset="https://evil.example/a.png 1x">',
            True,
        ),
        (
            '<script id="agora-data" type="application/json">'
            '{"url": "src=\\"https://example.com\\""}</script>',
            False,
        ),
    ],
)
def test_verifier_blocks_script_stripping_and_whitespace_url_bypasses(
    html_snippet: str,
    expected: bool,
) -> None:
    """F-02: HTMLParser script stripping and hardened URL patterns."""
    assert _has_external_urls(html_snippet) is expected


def test_post_api_runs_returns_exact_run_id_under_concurrent_insert(
    db_path: Path,
    web_client_factory: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F-03: POST /api/runs uses orchestrator.last_run_id, not list_runs(1)."""
    orig_exec = WorkflowOrchestrator.execute_goal

    def _exec_with_concurrent_insert(
        self: WorkflowOrchestrator, *args: Any, **kwargs: Any
    ) -> StepStatus:
        status = orig_exec(self, *args, **kwargs)
        self.storage.create_run(
            goal="CONCURRENT_OTHER_RUN",
            target_directory=str(db_path.parent),
        )
        return status

    monkeypatch.setattr(
        WorkflowOrchestrator, "execute_goal", _exec_with_concurrent_insert
    )
    client = web_client_factory()
    resp = client.post(
        "/api/runs",
        json={
            "goal": "MY_ACTUAL_RUN",
            "dataset_id": "municipal_ai_hearings",
            "ticks": 4,
            "seed": 42,
            "offline": True,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["goal"] == "MY_ACTUAL_RUN"
    assert body["status"] == "COMPLETED"


def test_cli_standalone_commands_exit_nonzero_on_verification_failure(
    workspace_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F-04: Standalone CLI commands exit 1 when verification fails."""
    materialize_dataset("municipal_ai_hearings", workspace_dir)

    # First produce valid prerequisites for simulate & report.
    res_code_ok = _RUNNER.invoke(
        cli_mod.app, ["code", "--dir", str(workspace_dir), "--offline"]
    )
    assert res_code_ok.exit_code == 0
    res_sim_ok = _RUNNER.invoke(
        cli_mod.app,
        ["simulate", "--dir", str(workspace_dir), "--ticks", "3"],
    )
    assert res_sim_ok.exit_code == 0

    fail_ver = VerificationResult(verified=False, message="Simulated failure")
    monkeypatch.setattr(
        cli_mod, "verify_step_execution", lambda *a, **kw: fail_ver
    )
    monkeypatch.setattr(
        cli_mod, "verify_evaluation_report", lambda *a, **kw: fail_ver
    )
    monkeypatch.setattr(
        cli_mod, "verify_ablation_result", lambda *a, **kw: fail_ver
    )

    for cmd in (
        ["code", "--dir", str(workspace_dir), "--offline"],
        ["simulate", "--dir", str(workspace_dir), "--ticks", "3"],
        ["report", "--dir", str(workspace_dir)],
        [
            "eval",
            "--dataset",
            "municipal_ai_hearings",
            "--dir",
            str(workspace_dir),
            "--offline",
        ],
        [
            "ablate",
            "--dataset",
            "municipal_ai_hearings",
            "--dir",
            str(workspace_dir),
            "--seeds",
            "42",
            "--topologies",
            "echo_chamber",
            "--dynamics",
            "hegselmann_krause",
            "--interventions",
            "framing_shock",
            "--no-ungrounded",
            "--ticks",
            "3",
        ],
    ):
        result = _RUNNER.invoke(cli_mod.app, cmd)
        assert result.exit_code == 1, f"Expected exit 1 for {cmd}"


def test_web_api_returns_4xx_for_file_or_empty_target_dir(
    workspace_dir: Path,
    web_client_factory: Any,
) -> None:
    """F-05a: Regular file or empty target_directory returns HTTP 400."""
    reg_file = workspace_dir / "plain_file.txt"
    reg_file.write_text("not a dir", encoding="utf-8")
    empty_dir = workspace_dir / "empty_dir"
    empty_dir.mkdir()

    client = web_client_factory()

    r_ing = client.post(
        "/api/datasets/ingest",
        json={
            "dataset_id": "municipal_ai_hearings",
            "target_directory": "plain_file.txt",
        },
    )
    assert r_ing.status_code == 400

    r_run_file = client.post(
        "/api/runs",
        json={
            "goal": "File target",
            "target_directory": "plain_file.txt",
            "ticks": 3,
        },
    )
    assert r_run_file.status_code == 400

    r_run_empty = client.post(
        "/api/runs",
        json={
            "goal": "Empty target",
            "target_directory": "empty_dir",
            "ticks": 3,
        },
    )
    assert r_run_empty.status_code == 400


def test_storage_and_api_survive_corrupted_db_json(
    db_path: Path,
    web_client_factory: Any,
) -> None:
    """F-05b: Corrupted or schema-invalid SQLite JSON never causes HTTP 500."""
    storage = ProvenanceStorage(db_path)
    run_bad = storage.create_run("Corrupt JSON", str(db_path.parent))
    run_schema = storage.create_run("Schema-invalid JSON", str(db_path.parent))
    exp = storage.record_experiment("evaluation", str(db_path.parent), {"a": 1})

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "UPDATE workflow_runs SET irr_json = ?, simulation_json = ? "
            "WHERE run_id = ?",
            ("{bad json", "[not valid", run_bad.run_id),
        )
        conn.execute(
            "UPDATE workflow_runs SET irr_json = ?, simulation_json = ? "
            "WHERE run_id = ?",
            ("{}", "{}", run_schema.run_id),
        )
        conn.execute(
            "UPDATE experiment_runs SET summary_json = ? "
            "WHERE experiment_id = ?",
            ("{corrupt", exp["experiment_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    client = web_client_factory()
    r1 = client.get(f"/api/runs/{run_bad.run_id}")
    assert r1.status_code == 200
    assert r1.json()["irr"] is None
    assert r1.json()["simulation"] is None

    r2 = client.get(f"/api/runs/{run_schema.run_id}/export/html")
    assert r2.status_code == 200
    assert "<!DOCTYPE html>" in r2.text

    exps = storage.list_experiments()
    assert len(exps) == 1
    assert exps[0]["summary"] is None


def test_verifier_handles_corrupt_json_and_rejects_clamped_end_char(
    tmp_path: Path,
) -> None:
    """F-06: Verifier returns verified=False on corrupt JSON or clamped span."""
    corrupt = tmp_path / "corrupt.jsonl"
    corrupt.write_text("{broken json\n", encoding="utf-8")

    step_ingest = WorkflowStep(
        step_id=1,
        title="Ingest",
        description="Test",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    ver_ing = verify_step_execution(
        step_ingest, {"sanitized_corpus_path": str(corrupt)}
    )
    assert ver_ing.verified is False

    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps({"doc_id": "d1", "sanitized_text": "hello world"}) + "\n",
        encoding="utf-8",
    )
    irr = tmp_path / "irr.json"
    irr.write_text(
        IRRReport(
            total_documents=1,
            total_codes=1,
            percent_agreement=1.0,
            cohens_kappa=1.0,
        ).model_dump_json(),
        encoding="utf-8",
    )
    anns = tmp_path / "anns.jsonl"
    anns.write_text(
        CodingAnnotation(
            doc_id="d1",
            coder_id="coder_a",
            code_id="C1",
            quote="hello world",
            start_char=0,
            end_char=9999,
            stance=0.1,
            confidence=0.9,
            rationale="Clamped span test.",
        ).model_dump_json()
        + "\n",
        encoding="utf-8",
    )
    step_code = WorkflowStep(
        step_id=2,
        title="Code",
        description="Test",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    ver_span = verify_step_execution(
        step_code,
        {
            "sanitized_corpus_path": str(corpus),
            "annotations_path": str(anns),
            "irr_report_path": str(irr),
        },
    )
    assert ver_span.verified is False
    assert "out of bounds" in ver_span.message

    step_sim = WorkflowStep(
        step_id=4,
        title="Sim",
        description="Test",
        action_type=ActionType.RUN_SOCIAL_SIMULATION,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    ver_sim = verify_step_execution(
        step_sim, {"simulation_results_path": str(corrupt)}
    )
    assert ver_sim.verified is False


def test_report_html_sanitizes_non_finite_json_and_none_dict_fields() -> None:
    """F-07: _safe_json_embed emits strict RFC JSON; None dict fields safe."""
    embedded = _safe_json_embed(
        {"a": float("nan"), "b": float("inf"), "nested": [float("-inf"), 1.5]}
    )

    def _reject_constant(token: str) -> Any:
        raise ValueError(f"Non-standard JSON constant: {token}")

    parsed = json.loads(embedded, parse_constant=_reject_constant)
    assert parsed == {"a": None, "b": None, "nested": [None, 1.5]}

    html_doc = render_observatory_html(
        corpus_records=[],
        annotations=[],
        irr={"cohens_kappa": None, "percent_agreement": None},
        graph=DiscourseGraph(nodes=[], edges=[]),
        agents=[],
        sim={
            "ticks": None,
            "delta_polarization": None,
            "intervention": {"target_tick": None, "name": "Test"},
            "baseline_trajectory": [
                {"polarization_index": None, "consensus_clusters": None}
            ],
            "counterfactual_trajectory": [
                {"polarization_index": None, "consensus_clusters": None}
            ],
        },
    )
    assert "<!DOCTYPE html>" in html_doc


def test_cli_wizard_cancel_and_serve_history_bounds(
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F-08: wizard Ctrl+C cancels cleanly; serve/history bounds enforced."""
    orch_mock = MagicMock()
    monkeypatch.setattr(cli_mod, "WorkflowOrchestrator", orch_mock)
    fake_prompt = MagicMock()
    fake_prompt.ask.return_value = None
    monkeypatch.setattr(
        cli_mod.questionary, "select", lambda *a, **kw: fake_prompt
    )
    res_wiz = _RUNNER.invoke(cli_mod.app, ["wizard"])
    assert res_wiz.exit_code == 0
    orch_mock.assert_not_called()

    res_port = _RUNNER.invoke(cli_mod.app, ["serve", "--port", "-1"])
    assert res_port.exit_code != 0

    res_hist = _RUNNER.invoke(cli_mod.app, ["history", "--limit", "-1"])
    assert res_hist.exit_code != 0

    storage = ProvenanceStorage(db_path)
    for i in range(3):
        storage.create_run(f"run_{i}", str(db_path.parent))
    assert len(storage.list_runs(limit=-5)) == 1


def test_latest_matching_artifact_deterministic_on_equal_mtime(
    tmp_path: Path,
) -> None:
    """F-09a: Equal mtime_ns tie-breaks deterministically to highest _N."""
    f0 = tmp_path / "report.json"
    f1 = tmp_path / "report_1.json"
    f2 = tmp_path / "report_2.json"
    for f in (f0, f1, f2):
        f.write_text("{}", encoding="utf-8")
        os.utime(f, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))

    picked = _latest_matching_artifact(tmp_path, "report.json")
    assert picked.name == "report_2.json"


def test_export_ignores_corrupted_optional_ablation_json(
    workspace_dir: Path,
) -> None:
    """F-09b: EXPORT_REPLICATION_PACKAGE survives corrupt optional JSON."""
    materialize_dataset("municipal_ai_hearings", workspace_dir)
    params = {"target_dir": str(workspace_dir), "ticks": 3, "seed": 42}
    for step_id, action in (
        (1, ActionType.INGEST_AND_REDACT),
        (2, ActionType.QUALITATIVE_CODING),
        (3, ActionType.BUILD_DISCOURSE_GRAPH),
        (4, ActionType.RUN_SOCIAL_SIMULATION),
    ):
        execute_step_action(
            WorkflowStep(
                step_id=step_id,
                title=action.value,
                description="Setup",
                action_type=action,
                risk_level=RiskLevel.WRITE_SAFE,
                parameters=params,
            )
        )

    out_dir = workspace_dir / "agoraiq_output"
    (out_dir / "ablation_results.json").write_text("{corrupt", encoding="utf-8")
    (out_dir / "evaluation_report.json").write_text(
        "{corrupt", encoding="utf-8"
    )

    export_step = WorkflowStep(
        step_id=5,
        title="Export",
        description="Export with corrupt optional files",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters=params,
    )
    out = execute_step_action(export_step)
    ver = verify_step_execution(export_step, out)
    assert ver.verified is True


def test_web_js_seed_zero_helper_and_storage_closes_connections(
    db_path: Path,
) -> None:
    """F-10: app.js preserves seed=0; ProvenanceStorage closes connections."""
    app_js = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "agoraiq"
        / "web"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    assert "function parseIntOr(" in app_js
    assert 'parseIntOr("run-seed", 42)' in app_js
    assert 'parseIntOr("prev-seed", 42)' in app_js

    storage = ProvenanceStorage(db_path)
    opened: list[sqlite3.Connection] = []
    orig_connect = storage._connect

    def _tracking_connect() -> sqlite3.Connection:
        conn = orig_connect()
        opened.append(conn)
        return conn

    storage._connect = _tracking_connect  # type: ignore[method-assign]
    storage.create_run("Close test", str(db_path.parent))
    storage.list_runs(limit=5)
    assert len(opened) == 2
    for conn in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


# =========================================================================
# Iteration 2 Adversarial Regression Tests
# =========================================================================


@pytest.mark.parametrize(
    ("html_snippet", "expected"),
    [
        (
            '<script type="text/javascript" type="application/json">'
            'var x="<img src=https://evil.com/a.png>";</script>',
            True,
        ),
        (
            '<script src="&#104;ttps://evil.com/a.js"></script>',
            True,
        ),
        (
            '<script src="&#x68;ttps://evil.com/a.js"></script>',
            True,
        ),
        (
            '<link rel="stylesheet" href="&#47;&#47;evil.com/a.css">',
            True,
        ),
        (
            '<img src="https&#58;//evil.com/a.png">',
            True,
        ),
        (
            '<img src="&#x68;ttps://evil.com/a.png" />',
            True,
        ),
        (
            '<script id="agora-data" type="application/json">'
            '{"url":"https://example.org/doc"}</script>',
            False,
        ),
    ],
)
def test_verifier_blocks_duplicate_type_and_charref_url_bypasses(
    html_snippet: str,
    expected: bool,
) -> None:
    """Iter2-F1: HTML5 first-attr precedence & charref URL decoding."""
    assert _has_external_urls(html_snippet) is expected


def test_web_export_and_latest_artifact_survive_symlink_loops_and_dangling(
    workspace_dir: Path,
    db_path: Path,
    web_client_factory: Any,
) -> None:
    """Iter2-F2: Symlink loops return 403; dangling links never crash 500."""
    storage = ProvenanceStorage(db_path)
    client = web_client_factory()

    # 1. Circular symlink on agoraiq_output directory -> HTTP 403
    loop_dir_case = workspace_dir / "loop_out_case"
    loop_dir_case.mkdir()
    loop_out = loop_dir_case / "agoraiq_output"
    loop_out.symlink_to(loop_out)
    run_loop_dir = storage.create_run("Loop out dir", str(loop_dir_case))
    r_loop_dir = client.get(f"/api/runs/{run_loop_dir.run_id}/export/html")
    assert r_loop_dir.status_code == 403

    # 2. Circular symlink on explorer.html -> HTTP 403
    loop_file_case = workspace_dir / "loop_file_case"
    loop_file_out = loop_file_case / "agoraiq_output"
    loop_file_out.mkdir(parents=True)
    link_a = loop_file_out / "explorer.html"
    link_b = loop_file_out / "explorer_loop_target.html"
    link_a.symlink_to(link_b)
    link_b.symlink_to(link_a)
    run_loop_file = storage.create_run("Loop file", str(loop_file_case))
    r_loop_file = client.get(f"/api/runs/{run_loop_file.run_id}/export/html")
    assert r_loop_file.status_code == 403

    # 3. Dangling _1 symlink inside workspace alongside valid explorer.html
    dangling_in_case = workspace_dir / "dangling_in_case"
    dangling_in_out = dangling_in_case / "agoraiq_output"
    dangling_in_out.mkdir(parents=True)
    valid_html = dangling_in_out / "explorer.html"
    valid_html.write_text("<!DOCTYPE html><html></html>", encoding="utf-8")
    old_ns = 1_600_000_000_000_000_000
    os.utime(valid_html, ns=(old_ns, old_ns))
    dangling_in = dangling_in_out / "explorer_1.html"
    dangling_in.symlink_to(dangling_in_out / "missing_local.html")
    picked_in = _latest_matching_artifact(dangling_in_out, "explorer.html")
    assert picked_in.name == "explorer_1.html"
    run_dangling_in = storage.create_run("Dangling in", str(dangling_in_case))
    r_dangling_in = client.get(
        f"/api/runs/{run_dangling_in.run_id}/export/html"
    )
    assert r_dangling_in.status_code == 200

    # 4. Dangling _1 symlink pointing outside workspace -> HTTP 403
    dangling_out_case = workspace_dir / "dangling_out_case"
    dangling_out_dir = dangling_out_case / "agoraiq_output"
    dangling_out_dir.mkdir(parents=True)
    dangling_out = dangling_out_dir / "explorer_1.html"
    dangling_out.symlink_to(Path("/nonexistent_outside_root/secret.html"))
    picked_out = _latest_matching_artifact(dangling_out_dir, "explorer.html")
    assert picked_out.name == "explorer_1.html"
    run_dangling_out = storage.create_run(
        "Dangling out", str(dangling_out_case)
    )
    r_dangling_out = client.get(
        f"/api/runs/{run_dangling_out.run_id}/export/html"
    )
    assert r_dangling_out.status_code == 403


def test_web_csv_export_survives_malformed_trajectory_entries(
    db_path: Path,
    web_client_factory: Any,
) -> None:
    """Iter2-F3: Corrupted simulation trajectories fall back to metadata CSV."""
    storage = ProvenanceStorage(db_path)
    run_list = storage.create_run("Bad traj list", str(db_path.parent))
    run_int = storage.create_run("Bad traj int", str(db_path.parent))

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "UPDATE workflow_runs SET simulation_json = ? WHERE run_id = ?",
            ('{"baseline_trajectory": ["not-a-dict"]}', run_list.run_id),
        )
        conn.execute(
            "UPDATE workflow_runs SET simulation_json = ? WHERE run_id = ?",
            ('{"baseline_trajectory": 123}', run_int.run_id),
        )
        conn.commit()
    finally:
        conn.close()

    client = web_client_factory()
    for rid in (run_list.run_id, run_int.run_id):
        resp = client.get(f"/api/runs/{rid}/export/csv")
        assert resp.status_code == 200
        assert "run_id,status,topology,seed,goal" in resp.text
        assert rid in resp.text


def test_verifier_handles_non_utf8_corpus_and_directory_annotations_path(
    tmp_path: Path,
) -> None:
    """Iter2-F4: Non-UTF-8 bytes & directory path return verified=False."""
    bad_utf8 = tmp_path / "binary_corpus.jsonl"
    bad_utf8.write_bytes(b"\xff\xfe\x00\x01")
    step_ingest = WorkflowStep(
        step_id=1,
        title="Ingest binary",
        description="Test non-UTF-8 corpus",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    ver_ing = verify_step_execution(
        step_ingest, {"sanitized_corpus_path": str(bad_utf8)}
    )
    assert ver_ing.verified is False

    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps({"doc_id": "d1", "sanitized_text": "hello world"}) + "\n",
        encoding="utf-8",
    )
    irr = tmp_path / "irr.json"
    irr.write_text(
        IRRReport(
            total_documents=1,
            total_codes=1,
            percent_agreement=1.0,
            cohens_kappa=1.0,
        ).model_dump_json(),
        encoding="utf-8",
    )
    ann_dir = tmp_path / "ann_dir"
    ann_dir.mkdir()
    step_code = WorkflowStep(
        step_id=2,
        title="Code dir",
        description="Test directory at annotations_path",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
    )
    ver_code = verify_step_execution(
        step_code,
        {
            "sanitized_corpus_path": str(corpus),
            "annotations_path": str(ann_dir),
            "irr_report_path": str(irr),
        },
    )
    assert ver_code.verified is False


def test_iter2_polish_tuple_pii_null_quote_deliberation_fallback_and_inf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Iter2 Polish: tuple PII, quote=None, deliberation fallback, +inf."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-key")
    # 1. Tuple PII redaction & strict rejection
    captured: list[Any] = []

    def _cap(**kwargs: Any) -> dict[str, Any]:
        captured.append(kwargs["messages"])
        return _fake_llm_resp('{"ok": true}')

    client = LLMClient(max_retries=1, backoff_seconds=0.0)
    parsed, tel = client.complete_json(
        [{"role": "user", "content": ("Email alice@example.com",)}],
        model="openai/gpt-4o-mini",
        completion_fn=_cap,
    )
    assert parsed == {"ok": True}
    assert tel.used_fallback is False
    assert isinstance(captured[0][0]["content"], tuple)
    assert "alice@example.com" not in captured[0][0]["content"][0]
    assert "[REDACTED_EMAIL]" in captured[0][0]["content"][0]

    strict_client = LLMClient(
        max_retries=1, backoff_seconds=0.0, strict_pii_reject=True
    )
    with pytest.raises(ValueError, match="Raw PII"):
        strict_client.complete_json(
            [{"role": "user", "content": ("Email alice@example.com",)}],
            model="openai/gpt-4o-mini",
            completion_fn=_cap,
        )

    # 2. quote=None in _llm_code_document never matches literal "None"
    cb = default_css_codebook()
    null_quote_payload = json.dumps(
        {
            "annotations": [
                {
                    "code_id": cb.codes[0].code_id,
                    "quote": None,
                    "stance": 0.2,
                    "confidence": 0.9,
                    "rationale": "Null quote test.",
                }
            ]
        }
    )
    with patch.object(
        codebook_mod.litellm,
        "completion",
        return_value=_fake_llm_resp(null_quote_payload),
    ):
        anns = _llm_code_document(
            doc_id="doc_null_q",
            text="None of the participants objected to the audit.",
            codebook=cb,
            coder_id="coder_a",
            model="openai/gpt-4o-mini",
        )
    assert anns == []

    # 3. Deliberation marks telemetry used_fallback=True on blank utterance
    agents = _sample_agents(4)
    states = {
        0: ([a.initial_opinion for a in agents], [0.3] * len(agents)),
        2: ([a.initial_opinion for a in agents], [0.3] * len(agents)),
    }
    intervention = InterventionSpec(
        name="Test shock",
        target_tick=1,
        opinion_shift=0.1,
        confidence_boost=0.1,
        target_fraction=0.5,
        description="Test intervention",
    )
    telemetry_sink: list[LLMCallTelemetry] = []
    blank_client = LLMClient(max_retries=1, backoff_seconds=0.0)
    with patch(
        "agoraiq.deliberation.litellm.completion",
        return_value=_fake_llm_resp('{"utterance": "   "}'),
    ):
        summary = generate_milestone_deliberation(
            agents=agents,
            baseline_states=states,
            counterfactual_states=states,
            intervention=intervention,
            ticks=2,
            force_offline=False,
            llm_client=blank_client,
            telemetry_sink=telemetry_sink,
        )
    assert summary.turns
    assert telemetry_sink
    assert all(entry.used_fallback is True for entry in telemetry_sink)

    # 4. One-sided ge=0.0 float fields reject +inf
    with pytest.raises(ValidationError):
        DiscourseNode(
            node_id="n1",
            node_type="frame",
            label="Test",
            weight=float("inf"),
            mean_stance=0.0,
            degree_centrality=0.5,
        )
    with pytest.raises(ValidationError):
        DiscourseEdge(
            source="a1",
            target="n1",
            edge_type="endorsement",
            weight=float("inf"),
            stance=0.0,
        )
    with pytest.raises(ValidationError):
        SimulationTickMetrics(
            tick=0,
            mean_opinion=0.0,
            opinion_std=float("inf"),
            polarization_index=0.1,
            consensus_clusters=1,
            active_edges=0,
        )
    with pytest.raises(ValidationError):
        LLMCallTelemetry(
            provider="openai",
            model="gpt-4o-mini",
            latency_ms=float("inf"),
        )
    with pytest.raises(ValidationError):
        LLMCallTelemetry(
            provider="openai",
            model="gpt-4o-mini",
            latency_ms=10.0,
            estimated_cost_usd=float("inf"),
        )
    with pytest.raises(ValidationError):
        EvaluationReport(
            mode="offline",
            macro_f1=0.5,
            micro_f1=0.5,
            cohens_kappa=0.5,
            krippendorffs_alpha=0.5,
            stance_mae=float("inf"),
            span_grounding_fidelity=1.0,
            num_docs=1,
            num_annotations=1,
        )
