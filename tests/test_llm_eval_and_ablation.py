"""Unit tests for M3: LLMClient (F6), Evaluation Harness (F7), Ablation (F8)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from agoraiq.ablation import (
    compile_ungrounded_agents,
    run_ablation,
    run_ablation_study,
    write_ablation_result,
)
from agoraiq.codebook import run_dual_pass_coding
from agoraiq.datasets import get_builtin_dataset
from agoraiq.evaluation import (
    compute_krippendorffs_alpha,
    compute_span_grounding_fidelity,
    evaluate_coding,
    write_evaluation_report,
)
from agoraiq.llm import (
    SUPPORTED_API_KEY_ENV_VARS,
    LLMClient,
    _infer_provider,
    detect_live_model,
    extract_json_object,
)
from agoraiq.models import (
    AblationExperimentSpec,
    CodingAnnotation,
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
    LLMCallTelemetry,
    NetworkTopology,
)
from agoraiq.simulator import compile_grounded_agents
from agoraiq.storage import ProvenanceStorage


def _clear_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove all supported LLM API keys from the test environment."""
    for env_var in SUPPORTED_API_KEY_ENV_VARS:
        monkeypatch.delenv(env_var, raising=False)


def _make_response(
    content: str,
    *,
    prompt_tokens: int = 80,
    completion_tokens: int = 20,
) -> SimpleNamespace:
    """Create a lightweight LiteLLM-compatible response object."""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        ),
    )


# ---------------------------------------------------------------------------
# F6: Unified LLM Adapter (src/agoraiq/llm.py)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("env_var", "expected_model"),
    [
        ("GEMINI_API_KEY", "gemini/gemini-2.5-flash"),
        ("GOOGLE_API_KEY", "gemini/gemini-2.5-flash"),
        ("OPENAI_API_KEY", "openai/gpt-4o-mini"),
        ("ANTHROPIC_API_KEY", "anthropic/claude-3-5-haiku-latest"),
        ("OPENROUTER_API_KEY", "openrouter/openai/gpt-4o-mini"),
        ("DEEPSEEK_API_KEY", "deepseek/deepseek-chat"),
        ("LITELLM_API_KEY", "openai/gpt-4o-mini"),
    ],
)
def test_detect_live_model_all_supported_env_vars(
    monkeypatch: pytest.MonkeyPatch,
    env_var: str,
    expected_model: str,
) -> None:
    """detect_live_model recognizes all 7 supported API key env vars."""
    _clear_api_keys(monkeypatch)
    assert detect_live_model() == (False, "")

    monkeypatch.setenv(env_var, "sk-test-token")
    has_key, model = detect_live_model()
    assert has_key is True
    assert model == expected_model


def test_detect_live_model_ignores_whitespace_only_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whitespace-only API key env vars are treated as unset."""
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "   \t\n  ")
    assert detect_live_model() == (False, "")


def test_infer_provider_and_extract_json_object() -> None:
    """Provider inference and JSON extraction handle prose and edge cases."""
    assert _infer_provider("openai/gpt-4o-mini") == "openai"
    assert _infer_provider("gpt-4o") == "openai"
    assert _infer_provider("claude-3-5-haiku") == "anthropic"
    assert _infer_provider("gemini-2.5-flash") == "gemini"
    assert _infer_provider("deepseek-chat") == "deepseek"
    assert _infer_provider("custom-local") == "litellm"
    assert _infer_provider("offline") == "offline"

    assert extract_json_object('{"ok": true}') == {"ok": True}
    assert extract_json_object('```json\n{"theme": "transit"}\n```') == {
        "theme": "transit"
    }
    assert extract_json_object('```\n{"score": 0.9}\n```') == {"score": 0.9}

    # Prose-wrapped fenced and bare JSON objects (including nested dicts)
    prose_fenced = (
        'Here is the JSON result:\n```json\n{"a": 1}\n```\nHope this helps!'
    )
    assert extract_json_object(prose_fenced) == {"a": 1}
    assert extract_json_object('Sure, here is your object: {"a": 1}') == {
        "a": 1
    }
    assert extract_json_object(
        'Output: {"a": 1, "nested": {"b": 2}} (end)'
    ) == {"a": 1, "nested": {"b": 2}}

    for bad_json_val in ("[1, 2, 3]", '"hello"', "42", "null", "true"):
        with pytest.raises(ValueError, match="must be a JSON object"):
            extract_json_object(bad_json_val)
    with pytest.raises(ValueError, match="No valid JSON object"):
        extract_json_object('{"a":')
    with pytest.raises(ValueError, match="empty"):
        extract_json_object("   ")
    with pytest.raises(ValueError, match="must be a string"):
        extract_json_object(123)  # type: ignore[arg-type]


def test_llm_client_init_validation() -> None:
    """LLMClient rejects negative retry count or backoff."""
    with pytest.raises(ValueError, match="max_retries"):
        LLMClient(max_retries=-1)
    with pytest.raises(ValueError, match="backoff_seconds"):
        LLMClient(backoff_seconds=-0.5)


def test_llm_client_offline_and_missing_key_never_calls_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Offline mode and missing keys return fallback telemetry cleanly."""
    _clear_api_keys(monkeypatch)
    client = LLMClient()
    called = {"n": 0}

    def fake_completion(**kwargs: object) -> object:
        called["n"] += 1
        return _make_response('{"ok": true}')

    payload_off, tel_off = client.complete_json(
        [{"role": "user", "content": "Hello"}],
        force_offline=True,
        completion_fn=fake_completion,
    )
    assert payload_off is None
    assert isinstance(tel_off, LLMCallTelemetry)
    assert tel_off.provider == "offline"
    assert tel_off.used_fallback is True
    assert tel_off.cached is False
    assert tel_off.prompt_tokens == 0
    assert tel_off.completion_tokens == 0
    assert tel_off.estimated_cost_usd == 0.0

    payload_nokey, tel_nokey = client.complete_json(
        [{"role": "user", "content": "Hello"}],
        force_offline=False,
        completion_fn=fake_completion,
    )
    assert payload_nokey is None
    assert tel_nokey.used_fallback is True
    assert tel_nokey.error is not None
    assert called["n"] == 0
    assert len(client.telemetry_history) == 2


def test_llm_client_live_json_dict_response_and_magicmock_safety(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live JSON extraction handles object, dict, and MagicMock responses."""
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    client = LLMClient()

    # Object response with fenced JSON and real token counts
    resp_obj = _make_response(
        '```json\n{"theme": "civic", "score": 0.8}\n```',
        prompt_tokens=88,
        completion_tokens=24,
    )
    data, tel = client.complete_json(
        [{"role": "user", "content": "Analyze"}],
        model="openai/gpt-4o-mini",
        completion_fn=lambda **_: resp_obj,
    )
    assert data == {"theme": "civic", "score": 0.8}
    assert tel.used_fallback is False
    assert tel.provider == "openai"
    assert tel.model == "openai/gpt-4o-mini"
    assert tel.prompt_tokens == 88
    assert tel.completion_tokens == 24
    assert tel.estimated_cost_usd > 0.0
    assert tel.error is None

    # Dict-style response
    dict_resp = {
        "choices": [{"message": {"content": '{"status": "ok"}'}}],
        "usage": {"prompt_tokens": 50, "completion_tokens": 10},
    }
    data_d, tel_d = client.complete_json(
        [{"role": "user", "content": "Dict check"}],
        completion_fn=lambda **_: dict_resp,
    )
    assert data_d == {"status": "ok"}
    assert tel_d.prompt_tokens == 50
    assert tel_d.completion_tokens == 10

    # MagicMock response (usage attrs are MagicMocks, not ints)
    mock_choice = MagicMock()
    mock_choice.message.content = '{"mocked": 1}'
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]
    data_m, tel_m = client.complete_json(
        [{"role": "user", "content": "Mock check"}],
        completion_fn=lambda **_: mock_resp,
    )
    assert data_m == {"mocked": 1}
    assert tel_m.prompt_tokens == 0
    assert tel_m.completion_tokens == 0
    assert tel_m.used_fallback is False


def test_llm_client_malformed_json_and_retry_behavior(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed JSON falls back; transient errors retry then succeed/fail."""
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    client = LLMClient(max_retries=2, backoff_seconds=0.0)

    # Malformed JSON never raises
    bad_data, bad_tel = client.complete_json(
        [{"role": "user", "content": "Bad JSON"}],
        completion_fn=lambda **_: _make_response("not json {{{"),
    )
    assert bad_data is None
    assert bad_tel.used_fallback is True
    assert bad_tel.error is not None

    # Transient failure on attempt 1, success on attempt 2
    attempts = {"n": 0}

    def flaky_completion(**_: object) -> SimpleNamespace:
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("Transient 503 error")
        return _make_response('{"recovered": true}', prompt_tokens=95)

    ok_data, ok_tel = client.complete_json(
        [{"role": "user", "content": "Retry test"}],
        completion_fn=flaky_completion,
    )
    assert attempts["n"] == 2
    assert ok_data == {"recovered": True}
    assert ok_tel.used_fallback is False
    assert ok_tel.prompt_tokens == 95

    # Exhausted retries
    exhaust_calls = {"n": 0}

    def always_timeout(**_: object) -> SimpleNamespace:
        exhaust_calls["n"] += 1
        raise TimeoutError("Provider timed out")

    fail_data, fail_tel = client.complete_json(
        [{"role": "user", "content": "Always fail"}],
        completion_fn=always_timeout,
    )
    assert exhaust_calls["n"] == 3  # 1 initial + 2 retries
    assert fail_data is None
    assert fail_tel.used_fallback is True
    assert fail_tel.error is not None and "TimeoutError" in fail_tel.error


def test_llm_client_memory_and_disk_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Cache key avoids duplicate provider calls in memory and on disk."""
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    cache_dir = tmp_path / "llm_cache"
    client_a = LLMClient(cache_dir=cache_dir)
    calls = {"n": 0}

    def counting_completion(**_: object) -> SimpleNamespace:
        calls["n"] += 1
        return _make_response('{"answer": 42}', prompt_tokens=60)

    d1, t1 = client_a.complete_json(
        [{"role": "user", "content": "Cache me"}],
        cache_key="unit-cache-key-1",
        completion_fn=counting_completion,
    )
    assert d1 == {"answer": 42}
    assert t1.cached is False
    assert calls["n"] == 1

    # In-memory cache hit
    d2, t2 = client_a.complete_json(
        [{"role": "user", "content": "Cache me"}],
        cache_key="unit-cache-key-1",
        completion_fn=counting_completion,
    )
    assert d2 == d1
    assert t2.cached is True
    assert calls["n"] == 1

    # Fresh client hits disk cache
    client_b = LLMClient(cache_dir=cache_dir)
    d3, t3 = client_b.complete_json(
        [{"role": "user", "content": "Cache me"}],
        cache_key="unit-cache-key-1",
        completion_fn=counting_completion,
    )
    assert d3 == d1
    assert t3.cached is True
    assert calls["n"] == 1

    # Corrupt disk cache file is ignored gracefully
    corrupt_client = LLMClient(cache_dir=cache_dir)
    cache_file = corrupt_client._cache_file_path("corrupt-key")
    cache_file.write_text("{broken json", encoding="utf-8")
    d4, t4 = corrupt_client.complete_json(
        [{"role": "user", "content": "Recover"}],
        cache_key="corrupt-key",
        completion_fn=counting_completion,
    )
    assert d4 == {"answer": 42}
    assert t4.cached is False
    assert calls["n"] == 2


def test_llm_client_pii_guard_redacts_or_rejects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Outbound messages never leak raw PII; strict mode rejects upfront."""
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    raw_msg = (
        "Analyze SSN 123-45-6789, email alice@secret.org, "
        "phone 555-123-4567, handle @whistleblower."
    )

    seen_messages: list[dict[str, object]] = []

    def capture_completion(**kwargs: object) -> SimpleNamespace:
        seen_messages.extend(kwargs["messages"])  # type: ignore[arg-type]
        return _make_response('{"safe": true}')

    # Default mode redacts PII before calling provider
    client = LLMClient(strict_pii_reject=False)
    data, tel = client.complete_json(
        [
            {"role": "user", "content": raw_msg},
            {"role": "user", "content": [{"type": "text", "text": raw_msg}]},
        ],
        completion_fn=capture_completion,
    )
    assert data == {"safe": True}
    assert tel.used_fallback is False
    sent_str = json.dumps(seen_messages)
    assert "123-45-6789" not in sent_str
    assert "alice@secret.org" not in sent_str
    assert "555-123-4567" not in sent_str
    assert "@whistleblower" not in sent_str

    # Strict mode raises ValueError before calling provider
    strict_calls = {"n": 0}

    def must_not_run(**_: object) -> SimpleNamespace:
        strict_calls["n"] += 1
        return _make_response('{"safe": false}')

    strict_client = LLMClient(strict_pii_reject=True)
    with pytest.raises(ValueError, match="Raw PII detected"):
        strict_client.complete_json(
            [{"role": "user", "content": raw_msg}],
            completion_fn=must_not_run,
        )
    assert strict_calls["n"] == 0

    # Auxiliary string field (e.g. "name") PII is redacted and strict-rejected
    aux_seen: list[dict[str, object]] = []

    def capture_aux(**kwargs: object) -> SimpleNamespace:
        aux_seen.extend(kwargs["messages"])  # type: ignore[arg-type]
        return _make_response('{"safe": true}')

    aux_msg = [
        {
            "role": "user",
            "name": "alice@secret.org",
            "content": "Clean content",
        }
    ]
    aux_data, aux_tel = client.complete_json(
        aux_msg, completion_fn=capture_aux
    )
    assert aux_data == {"safe": True}
    assert aux_tel.used_fallback is False
    assert "alice@secret.org" not in json.dumps(aux_seen)
    assert aux_msg[0]["name"] == "alice@secret.org"

    with pytest.raises(ValueError, match="Raw PII detected"):
        strict_client.complete_json(aux_msg, completion_fn=must_not_run)
    assert strict_calls["n"] == 0


# ---------------------------------------------------------------------------
# F7: Evaluation Harness (src/agoraiq/evaluation.py)
# ---------------------------------------------------------------------------


def test_span_grounding_fidelity_and_krippendorffs_alpha() -> None:
    """Span fidelity and Krippendorff's alpha handle normal and edge cases."""
    records = [
        {"doc_id": "d1", "sanitized_text": "Public oversight restores trust."}
    ]
    valid_ann = CodingAnnotation(
        doc_id="d1",
        coder_id="coder_a",
        code_id="INST_TRUST",
        quote="Public oversight",
        start_char=0,
        end_char=16,
        stance=0.6,
        confidence=0.9,
        rationale="Exact span.",
    )
    corrupt_ann = CodingAnnotation(
        doc_id="d1",
        coder_id="coder_a",
        code_id="INST_TRUST",
        quote="Wrong quote",
        start_char=0,
        end_char=11,
        stance=0.6,
        confidence=0.9,
        rationale="Mismatched span.",
    )
    missing_doc_ann = CodingAnnotation(
        doc_id="unknown_doc",
        coder_id="coder_a",
        code_id="INST_TRUST",
        quote="Public",
        start_char=0,
        end_char=6,
        stance=0.5,
        confidence=0.8,
        rationale="Unknown doc.",
    )

    assert compute_span_grounding_fidelity(records, []) == 0.0
    assert compute_span_grounding_fidelity(
        records, [valid_ann, corrupt_ann]
    ) == pytest.approx(0.5)
    assert compute_span_grounding_fidelity(records, [missing_doc_ann]) == 0.0

    # Krippendorff's alpha properties
    assert compute_krippendorffs_alpha([[1, 0, 1, 0], [1, 0, 1, 0]]) == 1.0
    assert compute_krippendorffs_alpha([[1, 1, 1, 1], [1, 1, 1, 1]]) == 1.0
    assert compute_krippendorffs_alpha([[1, 0], [0, 1]]) == pytest.approx(-0.5)
    assert compute_krippendorffs_alpha([[1, 0]]) == 1.0
    assert compute_krippendorffs_alpha([[], []]) == 1.0
    with pytest.raises(ValueError, match="equal length"):
        compute_krippendorffs_alpha([[1, 0], [1]])


def test_evaluate_coding_builtin_dataset_and_determinism() -> None:
    """evaluate_coding produces deterministic, bounded metrics on datasets."""
    records = get_builtin_dataset("municipal_ai_hearings")
    rep1 = evaluate_coding(
        records, dataset_id="municipal_ai_hearings", force_offline=True
    )
    rep2 = evaluate_coding(
        records, dataset_id="municipal_ai_hearings", force_offline=True
    )

    assert rep1.dataset_id == "municipal_ai_hearings"
    assert rep1.mode == "offline"
    assert rep1.num_docs == len(records)
    assert rep1.num_annotations >= 1
    assert 0.0 <= rep1.macro_f1 <= 1.0
    assert 0.0 <= rep1.micro_f1 <= 1.0
    assert -1.0 <= rep1.cohens_kappa <= 1.0
    assert -1.0 <= rep1.krippendorffs_alpha <= 1.0
    assert rep1.span_grounding_fidelity == pytest.approx(1.0)
    assert rep1.stance_mae is None
    assert len(rep1.per_code_f1) >= 6
    assert rep1.model_dump() == rep2.model_dump()


def test_exp5_offline_parity_lock_municipal_ai_hearings() -> None:
    """Theme D: Exp 5 offline baseline stays perfect on municipal hearings."""
    records = get_builtin_dataset("municipal_ai_hearings")
    report = evaluate_coding(
        records, dataset_id="municipal_ai_hearings", force_offline=True
    )
    assert report.num_docs == 14
    assert report.num_annotations == 48
    assert report.macro_f1 == pytest.approx(1.0)
    assert report.micro_f1 == pytest.approx(1.0)
    assert report.cohens_kappa == pytest.approx(1.0)
    assert report.krippendorffs_alpha == pytest.approx(1.0)
    assert report.span_grounding_fidelity == pytest.approx(1.0)
    for code_id, score in report.per_code_f1.items():
        assert score == pytest.approx(1.0), code_id


def test_evaluate_coding_edge_cases_and_live_telemetry(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Cover empty corpus, single-class, stance MAE, no gold, live LLM, I/O."""
    # Empty corpus
    empty_rep = evaluate_coding([], force_offline=True)
    assert empty_rep.num_docs == 0
    assert empty_rep.num_annotations == 0
    assert empty_rep.stance_mae is None
    assert 0.0 <= empty_rep.macro_f1 <= 1.0

    # Degenerate single-class corpus + gold_stance
    single_class = [
        {
            "doc_id": f"sc_{i}",
            "text": (
                "Public oversight and transparent governance restore trust."
            ),
            "gold_codes": ["INST_TRUST"],
            "gold_stance": 0.65,
        }
        for i in range(4)
    ]
    sc_rep = evaluate_coding(single_class, force_offline=True)
    assert math.isfinite(sc_rep.cohens_kappa)
    assert math.isfinite(sc_rep.krippendorffs_alpha)
    assert -1.0 <= sc_rep.cohens_kappa <= 1.0
    assert -1.0 <= sc_rep.krippendorffs_alpha <= 1.0
    assert sc_rep.stance_mae is not None and sc_rep.stance_mae >= 0.0

    # Missing gold_codes fallback (dual-pass IRR evaluation)
    no_gold = [
        {
            "doc_id": "ng_1",
            "sanitized_text": (
                "Workers face automation layoffs while monopolies profit."
            ),
        },
        {
            "doc_id": "ng_2",
            "sanitized_text": (
                "Citizen assemblies and transparent public oversight help."
            ),
        },
    ]
    ng_rep = evaluate_coding(no_gold, force_offline=True)
    assert ng_rep.num_docs == 2
    assert math.isfinite(ng_rep.cohens_kappa)
    assert ng_rep.span_grounding_fidelity == pytest.approx(1.0)

    # Precomputed annotations
    pre_ann = CodingAnnotation(
        doc_id="ng_1",
        coder_id="coder_a",
        code_id="ECON_PRECARITY",
        quote="Workers face automation layoffs",
        start_char=0,
        end_char=31,
        stance=-0.7,
        confidence=0.9,
        rationale="Exact match.",
    )
    pre_rep = evaluate_coding(no_gold, annotations=[pre_ann])
    assert pre_rep.mode == "precomputed"
    assert pre_rep.span_grounding_fidelity == pytest.approx(1.0)

    # Live mocked LLM evaluation records telemetry
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    live_resp = _make_response(
        json.dumps(
            {
                "annotations": [
                    {
                        "code_id": "INST_TRUST",
                        "quote": "Public oversight",
                        "stance": 0.7,
                        "confidence": 0.9,
                        "rationale": "LLM grounded.",
                    }
                ]
            }
        ),
        prompt_tokens=110,
        completion_tokens=35,
    )
    with patch(
        "agoraiq.codebook.litellm.completion", return_value=live_resp
    ):
        live_rep = evaluate_coding(single_class[:1], force_offline=False)
    assert live_rep.mode == "live_llm"
    assert len(live_rep.telemetry) == 2
    assert all(t.prompt_tokens == 110 for t in live_rep.telemetry)

    # Collision-safe writing & ProvenanceStorage recording
    storage = ProvenanceStorage(db_path=tmp_path / "prov.db")
    p1 = write_evaluation_report(live_rep, tmp_path / "out", storage=storage)
    p2 = write_evaluation_report(live_rep, tmp_path / "out")
    assert p1.name == "evaluation_report.json"
    assert p2.name == "evaluation_report_1.json"
    exps = storage.list_experiments(kind="evaluation")
    assert len(exps) == 1
    assert exps[0]["summary"]["mode"] == "live_llm"


# ---------------------------------------------------------------------------
# F8: Factorial Ablation Runner (src/agoraiq/ablation.py)
# ---------------------------------------------------------------------------


def test_compile_ungrounded_agents_determinism_and_validation() -> None:
    """Ungrounded baseline generator is deterministic and validates input."""
    with pytest.raises(ValueError, match="at least 1"):
        compile_ungrounded_agents(0, seed=42)

    a1 = compile_ungrounded_agents(6, seed=99)
    a2 = compile_ungrounded_agents(6, seed=99)
    assert len(a1) == 6
    assert [x.model_dump() for x in a1] == [x.model_dump() for x in a2]
    assert all(x.primary_frames == ["UNGROUNDED"] for x in a1)
    assert all(x.empirical_quotes == [] for x in a1)


def test_run_ablation_factorial_determinism_and_baseline_toggle() -> None:
    """run_ablation computes exact Cartesian grid, CI95, and is reproducible."""
    records = get_builtin_dataset("municipal_ai_hearings")
    anns, _ = run_dual_pass_coding(records, force_offline=True)
    agents = compile_grounded_agents(records, anns, min_agents=8, seed=42)

    spec_both = AblationExperimentSpec(
        seeds=[11, 22],
        topologies=[
            NetworkTopology.ECHO_CHAMBER,
            NetworkTopology.WATTS_STROGATZ,
        ],
        dynamics_models=[
            DynamicsModel.HEGSELMANN_KRAUSE,
            DynamicsModel.DEFFUANT_WEISBUCH,
        ],
        intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
        include_ungrounded_baseline=True,
        ticks=5,
    )
    res1 = run_ablation(agents, spec_both)
    res2 = run_ablation(agents, spec_both)

    assert len(res1.cells) == 8
    assert res1.total_runs == 16
    assert len({c.condition_id for c in res1.cells}) == 8
    assert sum(1 for c in res1.cells if c.grounded) == 4
    assert sum(1 for c in res1.cells if not c.grounded) == 4
    assert [c.model_dump() for c in res1.cells] == [
        c.model_dump() for c in res2.cells
    ]
    for cell in res1.cells:
        assert cell.num_seeds == 2
        assert cell.std_delta_polarization >= 0.0
        assert cell.ci95_delta_polarization >= 0.0
        assert 0.0 <= cell.mean_final_baseline_polarization <= 1.0
        assert 0.0 <= cell.mean_final_counterfactual_polarization <= 1.0

    # Grounded-only toggle halves cell count
    spec_grounded = spec_both.model_copy(
        update={"include_ungrounded_baseline": False}
    )
    res_grounded = run_ablation(agents, spec_grounded)
    assert len(res_grounded.cells) == 4
    assert all(c.grounded is True for c in res_grounded.cells)
    assert res_grounded.total_runs == 8

    with pytest.raises(ValueError, match="empty agent list"):
        run_ablation([], spec_both)


def test_ablation_single_seed_ticks_one_template_study_and_io(
    tmp_path: Path,
) -> None:
    """Cover single-seed std/ci=0, ticks=1 across all models, study & I/O."""
    records = get_builtin_dataset("civic_housing_survey")[:6]
    anns, _ = run_dual_pass_coding(records, force_offline=True)

    spec_edge = AblationExperimentSpec(
        seeds=[42],
        topologies=[NetworkTopology.COMPLETE],
        dynamics_models=list(DynamicsModel),
        intervention_strategies=list(InterventionStrategy),
        include_ungrounded_baseline=False,
        ticks=1,
    )
    template = InterventionSpec(
        name="Custom Template",
        target_tick=5,  # Must be clamped cleanly to ticks=1
        opinion_shift=0.1,
        confidence_boost=0.2,
        target_fraction=0.5,
        description="Custom template.",
    )
    result = run_ablation_study(
        records,
        anns,
        spec_edge,
        min_agents=6,
        intervention_template=template,
    )
    assert len(result.cells) == 16  # 4 dynamics x 4 strategies
    assert result.total_runs == 16
    for cell in result.cells:
        assert cell.std_delta_polarization == 0.0
        assert cell.ci95_delta_polarization == 0.0
        assert math.isfinite(cell.mean_delta_polarization)

    storage = ProvenanceStorage(db_path=tmp_path / "ablation.db")
    p1 = write_ablation_result(result, tmp_path / "out", storage=storage)
    p2 = write_ablation_result(result, tmp_path / "out")
    assert p1.name == "ablation_results.json"
    assert p2.name == "ablation_results_1.json"
    exps = storage.list_experiments(kind="ablation")
    assert len(exps) == 1
    assert exps[0]["summary"]["total_runs"] == 16


def test_detect_live_model_oauth_and_custom_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """detect_live_model supports custom endpoints, OAuth tokens, and ADC."""
    _clear_api_keys(monkeypatch)
    monkeypatch.delenv("AGORAIQ_MODEL", raising=False)
    assert detect_live_model() == (False, "")

    # 1. Local OAuth proxy / CPA / custom OpenAI-compatible endpoint
    monkeypatch.setenv("AGORAIQ_API_BASE", "http://127.0.0.1:8317/v1")
    assert detect_live_model() == (True, "openai/gpt-4o-mini")

    # Optional model override
    monkeypatch.setenv("AGORAIQ_MODEL", "openai/gemini-2.5-pro")
    assert detect_live_model() == (True, "openai/gemini-2.5-pro")

    # 2. Google OAuth / ADC (Vertex AI)
    _clear_api_keys(monkeypatch)
    monkeypatch.delenv("AGORAIQ_MODEL", raising=False)
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/adc.json")
    assert detect_live_model() == (True, "vertex_ai/gemini-2.5-flash")

    # 3. Direct OAuth Bearer token
    _clear_api_keys(monkeypatch)
    monkeypatch.setenv("AGORAIQ_OAUTH_TOKEN", "ya29.oauth-bearer-token")
    assert detect_live_model() == (True, "openai/gpt-4o-mini")


def test_llm_client_passes_custom_endpoint_and_oauth_kwargs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLMClient forwards api_base and oauth token without fake API keys."""
    _clear_api_keys(monkeypatch)
    monkeypatch.delenv("AGORAIQ_MODEL", raising=False)

    captured: list[dict[str, object]] = []

    def fake_completion(**kwargs: object) -> SimpleNamespace:
        captured.append(kwargs)
        return _make_response('{"status": "ok"}')

    # Case A: Env-configured local OAuth proxy (CPA / custom endpoint)
    monkeypatch.setenv("AGORAIQ_API_BASE", "http://127.0.0.1:8317/v1")
    client = LLMClient()
    parsed, tel = client.complete_json(
        [{"role": "user", "content": "ping"}],
        completion_fn=fake_completion,
    )
    assert parsed == {"status": "ok"}
    assert tel.used_fallback is False
    assert captured[-1]["api_base"] == "http://127.0.0.1:8317/v1"
    assert captured[-1]["api_key"] == "oauth-proxy"

    # Case B: Explicit constructor api_base + oauth_token without any env vars
    _clear_api_keys(monkeypatch)
    explicit_client = LLMClient(
        api_base="http://127.0.0.1:9000/v1",
        oauth_token="ya29.explicit-token",
    )
    parsed2, tel2 = explicit_client.complete_json(
        [{"role": "user", "content": "ping"}],
        completion_fn=fake_completion,
    )
    assert parsed2 == {"status": "ok"}
    assert tel2.used_fallback is False
    assert captured[-1]["api_base"] == "http://127.0.0.1:9000/v1"
    assert captured[-1]["api_key"] == "ya29.explicit-token"

