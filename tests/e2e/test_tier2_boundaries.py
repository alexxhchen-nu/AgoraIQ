"""Tier 2 E2E Tests: Boundary, edge, security, and negative cases (F1-F11).

Provides 5 distinct opaque-box boundary/negative tests per feature (55 tests
total). All v0.3.0 imports are lazy inside test bodies for collection safety.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.e2e.helpers import (
    DYNAMICS_MODEL_NAMES,
    XSS_IMG_PAYLOAD,
    XSS_SCRIPT_BREAKOUT,
    assert_air_gapped_html,
    assert_no_raw_pii,
    assert_valid_simulation_result,
    build_polarized_corpus_records,
    create_v020_sqlite_db,
    extract_embedded_json,
    extract_ingested_records,
    invoke_agora,
    make_mock_litellm_response,
    make_polarized_agents,
    patch_litellm_completion,
    resolve_ablation_callable,
    resolve_eval_callable,
    write_structured_csv,
    write_structured_jsonl,
)


# ---------------------------------------------------------------------------
# F1: Structured Corpus Ingestion Boundaries
# ---------------------------------------------------------------------------
class TestF1Boundaries:
    """Boundary and negative tests for F1 structured corpus ingestion."""

    def test_f1_csv_jsonl_missing_text_column_falls_back_to_flat(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        write_structured_csv(
            workspace_dir,
            "metrics.csv",
            [{"region": "north", "score": "0.85"}],
            fieldnames=["region", "score"],
        )
        write_structured_jsonl(
            workspace_dir,
            "counters.jsonl",
            [{"metric": "turnout", "value": 42}],
        )

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 2
        assert {r["doc_id"] for r in records} == {"metrics", "counters"}

    def test_f1_malformed_jsonl_and_empty_rows_handled_safely(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        bad_path = workspace_dir / "corrupt.jsonl"
        raw_content = (
            '{"doc_id": "ok1", "text": "Email leak@test.org here"}\n'
            "\n"
            "{not valid json\n"
        )
        bad_path.write_text(raw_content, encoding="utf-8")

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 1
        assert records[0]["doc_id"] == "corrupt"
        assert "[REDACTED_EMAIL]" in records[0]["sanitized_text"]
        assert_no_raw_pii(records[0]["sanitized_text"], ["leak@test.org"])
        assert bad_path.read_text(encoding="utf-8") == raw_content

    def test_f1_missing_path_file_path_and_empty_dir_errors(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        with pytest.raises(FileNotFoundError):
            ingest_and_redact_corpus(workspace_dir / "does_not_exist")

        single_file = workspace_dir / "plain.txt"
        single_file.write_text("hello", encoding="utf-8")
        with pytest.raises(NotADirectoryError):
            ingest_and_redact_corpus(single_file)

        empty_dir = workspace_dir / "empty_sub"
        empty_dir.mkdir()
        (empty_dir / ".hidden.txt").write_text("secret", encoding="utf-8")
        (empty_dir / "ignore.png").write_bytes(b"\x89PNG")
        with pytest.raises(ValueError):
            ingest_and_redact_corpus(empty_dir)

    def test_f1_missing_doc_id_and_unicode_utf8_handling(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        write_structured_csv(
            workspace_dir,
            "utf8_rows.csv",
            [
                {"text": "Délibération civique et équité urbaine 🌍"},
                {"text": "城市公共治理与透明听证会测试记录"},
            ],
            fieldnames=["text"],
        )

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 2
        ids = [r["doc_id"] for r in records]
        assert len(ids) == len(set(ids))
        for rec in records:
            assert rec["doc_id"].startswith("utf8_rows_row")
            assert rec["char_length"] == len(rec["sanitized_text"])
            assert len(rec["sha256"]) == 64

    def test_f1_pii_redaction_preserves_raw_file_and_strips_adjacent_punct(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        csv_path = write_structured_csv(
            workspace_dir,
            "punct_pii.csv",
            [
                {
                    "doc_id": "p1",
                    "text": (
                        '("alice.smith@civic.edu"), SSN:123-45-6789; '
                        "tel:(415) 555-0199! (@civic_lead)."
                    ),
                }
            ],
        )
        raw_before = csv_path.read_bytes()
        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 1
        assert_no_raw_pii(
            records[0]["sanitized_text"],
            [
                "alice.smith@civic.edu",
                "123-45-6789",
                "415) 555-0199",
                "@civic_lead",
            ],
        )
        assert csv_path.read_bytes() == raw_before


# ---------------------------------------------------------------------------
# F2: Built-In Datasets & Custom Codebook Boundaries
# ---------------------------------------------------------------------------
class TestF2Boundaries:
    """Boundary and negative tests for F2 datasets and custom codebooks."""

    def test_f2_unknown_dataset_id_raises_key_or_value_error(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.datasets import get_builtin_dataset, materialize_dataset

        with pytest.raises((KeyError, ValueError)):
            get_builtin_dataset("nonexistent_css_corpus")
        with pytest.raises((KeyError, ValueError)):
            materialize_dataset("nonexistent_css_corpus", workspace_dir)

    def test_f2_materialize_dataset_non_destructive_on_existing_files(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.datasets import materialize_dataset

        sentinel = workspace_dir / "researcher_notes.txt"
        sentinel.write_text("DO NOT OVERWRITE", encoding="utf-8")
        materialize_dataset("civic_housing_survey", workspace_dir)
        assert sentinel.read_text(encoding="utf-8") == "DO NOT OVERWRITE"

    def test_f2_load_codebook_rejects_duplicate_ids_and_empty_codes(
        self, workspace_dir: Path
    ) -> None:
        from pydantic import ValidationError

        from agoraiq.codebook import load_codebook

        dup_path = workspace_dir / "dup_cb.json"
        dup_path.write_text(
            json.dumps(
                {
                    "name": "Dup",
                    "domain": "test",
                    "codes": [
                        {
                            "code_id": "SAME",
                            "label": "A",
                            "description": "A",
                            "keywords": ["a"],
                        },
                        {
                            "code_id": "SAME",
                            "label": "B",
                            "description": "B",
                            "keywords": ["b"],
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises((ValidationError, ValueError)):
            load_codebook(dup_path)

        empty_path = workspace_dir / "empty_cb.json"
        empty_path.write_text(
            json.dumps({"name": "Empty", "domain": "test", "codes": []}),
            encoding="utf-8",
        )
        with pytest.raises((ValidationError, ValueError)):
            load_codebook(empty_path)

    def test_f2_load_codebook_rejects_out_of_range_polarity_and_missing_fields(
        self, workspace_dir: Path
    ) -> None:
        from pydantic import ValidationError

        from agoraiq.codebook import load_codebook

        bad_pol = workspace_dir / "bad_pol.json"
        bad_pol.write_text(
            json.dumps(
                {
                    "name": "BadPol",
                    "domain": "test",
                    "codes": [
                        {
                            "code_id": "C1",
                            "label": "C1",
                            "description": "Desc",
                            "polarity_weight": 1.8,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises((ValidationError, ValueError)):
            load_codebook(bad_pol)

        missing_label = workspace_dir / "missing_label.json"
        missing_label.write_text(
            json.dumps(
                {
                    "name": "Missing",
                    "domain": "test",
                    "codes": [{"code_id": "C1", "description": "Desc"}],
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises((ValidationError, ValueError)):
            load_codebook(missing_label)

    def test_f2_load_codebook_missing_file_and_corrupt_json(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.codebook import load_codebook

        with pytest.raises(FileNotFoundError):
            load_codebook(workspace_dir / "missing_cb.json")

        corrupt = workspace_dir / "corrupt_cb.json"
        corrupt.write_text("{not valid json", encoding="utf-8")
        with pytest.raises((json.JSONDecodeError, ValueError)):
            load_codebook(corrupt)


# ---------------------------------------------------------------------------
# F3: Inductive Codebook Discovery Boundaries
# ---------------------------------------------------------------------------
class TestF3Boundaries:
    """Boundary and negative tests for F3 inductive codebook discovery."""

    def test_f3_empty_corpus_raises_value_error(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook

        with pytest.raises(ValueError):
            discover_inductive_codebook([], force_offline=True)

    def test_f3_minimal_single_short_document_handled_cleanly(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.models import Codebook

        records = [
            {
                "doc_id": "only_1",
                "filename": "only_1.txt",
                "sha256": "0" * 64,
                "char_length": 36,
                "redaction_counts": {},
                "sanitized_text": "Public transit funding matters today.",
            }
        ]
        cb = discover_inductive_codebook(
            records, max_codes=4, force_offline=True
        )
        assert isinstance(cb, Codebook)
        assert 1 <= len(cb.codes) <= 4
        assert all(len(c.keywords) >= 1 for c in cb.codes)
        assert all(-1.0 <= c.polarity_weight <= 1.0 for c in cb.codes)

    def test_f3_stopword_and_punctuation_only_corpus_no_crash(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.models import Codebook

        stopword_records = [
            {
                "doc_id": f"sw_{i}",
                "filename": f"sw_{i}.txt",
                "sha256": f"{i:064x}",
                "char_length": 23,
                "redaction_counts": {},
                "sanitized_text": "The and of to in... !!!",
            }
            for i in range(4)
        ]
        cb = discover_inductive_codebook(
            stopword_records, max_codes=4, force_offline=True
        )
        assert isinstance(cb, Codebook)
        assert 1 <= len(cb.codes) <= 4
        assert all(len(c.keywords) >= 1 for c in cb.codes)

        punct_records = [
            {
                "doc_id": "punct_1",
                "filename": "punct_1.txt",
                "sha256": "1" * 64,
                "char_length": 11,
                "redaction_counts": {},
                "sanitized_text": "!!! ... ???",
            }
        ]
        with pytest.raises(ValueError, match=r"\S+"):
            discover_inductive_codebook(
                punct_records, max_codes=4, force_offline=True
            )

    def test_f3_identical_duplicate_documents_no_zero_division(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.models import Codebook

        text = "Municipal housing zoning reform and transparent oversight."
        records = [
            {
                "doc_id": f"dup_{i}",
                "filename": f"dup_{i}.txt",
                "sha256": f"{i:064x}",
                "char_length": len(text),
                "redaction_counts": {},
                "sanitized_text": text,
            }
            for i in range(8)
        ]
        cb = discover_inductive_codebook(
            records, max_codes=5, force_offline=True
        )
        assert isinstance(cb, Codebook)
        ids = [c.code_id for c in cb.codes]
        assert len(ids) == len(set(ids))
        assert all(-1.0 <= c.polarity_weight <= 1.0 for c in cb.codes)

    def test_f3_max_codes_boundary_values(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook

        records = build_polarized_corpus_records()
        with pytest.raises(ValueError):
            discover_inductive_codebook(
                records, max_codes=0, force_offline=True
            )
        cb_large = discover_inductive_codebook(
            records, max_codes=20, force_offline=True
        )
        assert 1 <= len(cb_large.codes) <= 20
        ids = [c.code_id for c in cb_large.codes]
        assert len(ids) == len(set(ids))


# ---------------------------------------------------------------------------
# F4: Opinion Dynamics Model Boundaries
# ---------------------------------------------------------------------------
class TestF4Boundaries:
    """Boundary and negative tests for F4 opinion dynamics models."""

    def test_f4_invalid_dynamics_model_string_rejected(self) -> None:
        from pydantic import ValidationError

        from agoraiq.models import DynamicsModel
        from agoraiq.simulator import run_social_simulation

        with pytest.raises(ValueError):
            DynamicsModel("nonexistent_dynamics_model")

        agents = make_polarized_agents(n=6, seed=42)
        with pytest.raises((ValueError, KeyError, ValidationError)):
            run_social_simulation(
                agents,
                ticks=4,
                seed=42,
                dynamics_model="nonexistent_dynamics_model",  # type: ignore[arg-type]
                force_offline=True,
            )

    def test_f4_single_and_two_agent_edge_cases(self) -> None:
        from agoraiq.models import (
            DynamicsModel,
            NetworkTopology,
            SocialAgentProfile,
        )
        from agoraiq.simulator import run_social_simulation

        one_agent = [
            SocialAgentProfile(
                agent_id="a0",
                source_doc_id="d0",
                persona_label="Solo",
                initial_opinion=0.4,
                bounded_confidence=0.3,
                conviction=0.5,
                primary_frames=["INST_TRUST"],
                empirical_quotes=["Solo quote."],
            )
        ]
        two_agents = one_agent + [
            SocialAgentProfile(
                agent_id="a1",
                source_doc_id="d1",
                persona_label="Peer",
                initial_opinion=-0.4,
                bounded_confidence=0.3,
                conviction=0.5,
                primary_frames=["ELITE_SKEPTICISM"],
                empirical_quotes=["Peer quote."],
            )
        ]
        for name in DYNAMICS_MODEL_NAMES:
            model = DynamicsModel(name)
            sim1 = run_social_simulation(
                one_agent,
                topology=NetworkTopology.COMPLETE,
                ticks=5,
                seed=42,
                dynamics_model=model,
                force_offline=True,
            )
            assert_valid_simulation_result(
                sim1, expected_ticks=5, expected_model=name
            )
            assert sim1.baseline_trajectory[-1].polarization_index == 0.0

            sim2 = run_social_simulation(
                two_agents,
                topology=NetworkTopology.COMPLETE,
                ticks=5,
                seed=42,
                dynamics_model=model,
                force_offline=True,
            )
            assert_valid_simulation_result(
                sim2, expected_ticks=5, expected_model=name
            )

    def test_f4_minimal_tick_count_ticks_eq_1(self) -> None:
        from agoraiq.models import (
            DynamicsModel,
            InterventionSpec,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=8, seed=42)
        spec = InterventionSpec(
            name="tick1_shock",
            target_tick=1,
            opinion_shift=0.1,
            description="Single tick run",
        )
        for name in DYNAMICS_MODEL_NAMES:
            sim = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=1,
                seed=42,
                intervention=spec,
                dynamics_model=DynamicsModel(name),
                force_offline=True,
            )
            assert_valid_simulation_result(
                sim, expected_ticks=1, expected_model=name
            )

    def test_f4_extreme_initial_opinions_stay_clamped_in_bounds(self) -> None:
        from agoraiq.models import (
            DynamicsModel,
            InterventionSpec,
            NetworkTopology,
            SocialAgentProfile,
        )
        from agoraiq.simulator import run_social_simulation

        extremes = [
            SocialAgentProfile(
                agent_id=f"ext_{i}",
                source_doc_id=f"d_{i}",
                persona_label=f"Extreme {i}",
                initial_opinion=-1.0 if i % 2 == 0 else 1.0,
                bounded_confidence=0.2,
                conviction=0.9,
                primary_frames=["INST_TRUST"],
                empirical_quotes=["Extreme stance."],
            )
            for i in range(10)
        ]
        spec = InterventionSpec(
            name="max_push",
            target_tick=2,
            opinion_shift=1.0,
            confidence_boost=0.5,
            target_fraction=1.0,
            description="Maximum positive push",
        )
        for name in DYNAMICS_MODEL_NAMES:
            sim = run_social_simulation(
                extremes,
                topology=NetworkTopology.COMPLETE,
                ticks=8,
                seed=42,
                intervention=spec,
                dynamics_model=DynamicsModel(name),
                force_offline=True,
            )
            assert_valid_simulation_result(
                sim, expected_ticks=8, expected_model=name
            )

    def test_f4_empty_agents_raises_value_error_for_all_models(self) -> None:
        from agoraiq.models import DynamicsModel
        from agoraiq.simulator import run_social_simulation

        for name in DYNAMICS_MODEL_NAMES:
            with pytest.raises(ValueError):
                run_social_simulation(
                    [],
                    ticks=5,
                    seed=42,
                    dynamics_model=DynamicsModel(name),
                    force_offline=True,
                )


# ---------------------------------------------------------------------------
# F5: Intervention Strategy Boundaries
# ---------------------------------------------------------------------------
class TestF5Boundaries:
    """Boundary and negative tests for F5 intervention strategies."""

    def test_f5_invalid_intervention_spec_bounds_rejected(self) -> None:
        from pydantic import ValidationError

        from agoraiq.models import InterventionSpec

        invalid_kwargs = [
            {"duration_ticks": 0},
            {"rewire_bridges": -1},
            {"target_tick": 0},
            {"confidence_boost": 0.9},
            {"target_fraction": 1.5},
            {"strategy": "unknown_strategy"},
        ]
        for bad in invalid_kwargs:
            with pytest.raises((ValidationError, ValueError)):
                InterventionSpec(
                    name="invalid",
                    target_tick=bad.get("target_tick", 2),
                    description="Invalid spec",
                    **{k: v for k, v in bad.items() if k != "target_tick"},
                )

    def test_f5_zero_target_fraction_and_zero_bridges_noop(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=10, seed=42)
        noop_specs = [
            InterventionSpec(
                name="noop_shock",
                target_tick=2,
                opinion_shift=0.5,
                confidence_boost=0.3,
                target_fraction=0.0,
                description="Zero target fraction",
                strategy=InterventionStrategy.FRAMING_SHOCK,
            ),
            InterventionSpec(
                name="noop_bridge",
                target_tick=2,
                opinion_shift=0.0,
                confidence_boost=0.0,
                target_fraction=0.0,
                rewire_bridges=0,
                description="Zero rewired bridges",
                strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
            ),
        ]
        for spec in noop_specs:
            sim = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=6,
                seed=42,
                intervention=spec,
                force_offline=True,
            )
            assert sim.delta_polarization == 0.0
            assert sim.delta_mean_opinion == 0.0

    def test_f5_target_tick_beyond_simulation_ticks_is_noop(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=10, seed=42)
        spec = InterventionSpec(
            name="late_shock",
            target_tick=25,
            opinion_shift=0.4,
            confidence_boost=0.3,
            target_fraction=1.0,
            description="Beyond end of simulation",
            strategy=InterventionStrategy.NORM_BROADCAST,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=8,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=8)
        assert sim.delta_polarization == 0.0
        assert sim.delta_mean_opinion == 0.0

    def test_f5_duration_ticks_exceeding_remaining_ticks_clamps_safely(
        self,
    ) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=10, seed=42)
        spec = InterventionSpec(
            name="long_duration",
            target_tick=6,
            duration_ticks=12,
            opinion_shift=0.1,
            confidence_boost=0.2,
            target_fraction=0.5,
            description="Duration exceeds ticks",
            strategy=InterventionStrategy.HUB_INOCULATION,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.BARABASI_ALBERT,
            ticks=8,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=8)

    def test_f5_bridge_tie_injection_on_complete_graph_and_excessive_bridges(
        self,
    ) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=4, seed=42)
        spec = InterventionSpec(
            name="excessive_bridges",
            target_tick=2,
            rewire_bridges=100,
            confidence_boost=0.2,
            description="More bridges than possible pairs",
            strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.COMPLETE,
            ticks=5,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=5)
        max_possible_edges = len(agents) * (len(agents) - 1) // 2
        for m in sim.counterfactual_trajectory:
            assert m.active_edges <= max_possible_edges


# ---------------------------------------------------------------------------
# F6: Unified LLM Adapter Boundaries
# ---------------------------------------------------------------------------
class TestF6Boundaries:
    """Boundary and negative tests for F6 unified LLM adapter."""

    def test_f6_missing_api_key_forces_fallback_even_when_offline_false(
        self,
    ) -> None:
        from agoraiq.llm import LLMClient

        client = LLMClient()
        payload, telemetry = client.complete_json(
            [{"role": "user", "content": "No key set"}],
            force_offline=False,
        )
        assert payload is None
        assert telemetry.used_fallback is True

    def test_f6_malformed_json_from_llm_falls_back_gracefully(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-malformed")
        patch_litellm_completion(
            monkeypatch,
            lambda **kwargs: make_mock_litellm_response("not json {{{"),
        )
        client = LLMClient()
        payload, telemetry = client.complete_json(
            [{"role": "user", "content": "Return JSON"}],
            model="openai/gpt-4o-mini",
        )
        assert payload is None
        assert telemetry.used_fallback is True
        assert telemetry.error

    def test_f6_retry_exhaustion_returns_fallback_with_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-timeout")

        def _always_fail(**kwargs: Any) -> Any:
            raise TimeoutError("Provider timed out")

        patch_litellm_completion(monkeypatch, _always_fail)
        client = LLMClient()
        payload, telemetry = client.complete_json(
            [{"role": "user", "content": "Timeout test"}],
            model="openai/gpt-4o-mini",
        )
        assert payload is None
        assert telemetry.used_fallback is True
        assert telemetry.error

    def test_f6_pii_safety_guard_blocks_or_redacts_raw_pii(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-pii")
        captured: list[str] = []

        def _capture(**kwargs: Any) -> Any:
            captured.append(json.dumps(kwargs.get("messages", [])))
            return make_mock_litellm_response(json.dumps({"ok": True}))

        patch_litellm_completion(monkeypatch, _capture)
        client = LLMClient()
        raw_msgs = [
            {
                "role": "user",
                "content": (
                    "Analyze SSN 123-45-6789 and email alice@secret.org"
                ),
            }
        ]
        try:
            client.complete_json(raw_msgs, model="openai/gpt-4o-mini")
        except ValueError as exc:
            assert str(exc).strip(), "Expected descriptive PII guard error"
            assert captured == [], (
                "Raw PII request must be blocked before calling litellm"
            )
            return
        joined = " ".join(captured)
        assert_no_raw_pii(joined, ["123-45-6789", "alice@secret.org"])

    def test_f6_markdown_fenced_json_extracted_cleanly(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fence")
        fenced = '```json\n{"theme": "transit", "score": 0.8}\n```'
        patch_litellm_completion(
            monkeypatch,
            lambda **kwargs: make_mock_litellm_response(fenced),
        )
        client = LLMClient()
        payload, telemetry = client.complete_json(
            [{"role": "user", "content": "Return fenced JSON"}],
            model="openai/gpt-4o-mini",
        )
        assert payload == {"theme": "transit", "score": 0.8}
        assert telemetry.used_fallback is False


# ---------------------------------------------------------------------------
# F7: Evaluation Harness Boundaries
# ---------------------------------------------------------------------------
class TestF7Boundaries:
    """Boundary and negative tests for F7 coding evaluation harness."""

    def test_f7_empty_corpus_or_zero_annotations_no_zero_division(
        self,
    ) -> None:
        eval_fn = resolve_eval_callable()
        try:
            report = eval_fn([], force_offline=True)
        except ValueError as exc:
            assert str(exc).strip(), (
                "Expected descriptive error on empty corpus"
            )
            return
        assert report.num_docs == 0
        assert math.isfinite(report.macro_f1)
        assert 0.0 <= report.macro_f1 <= 1.0
        assert 0.0 <= report.span_grounding_fidelity <= 1.0

    def test_f7_degenerate_single_class_kappa_and_alpha_finite(self) -> None:
        eval_fn = resolve_eval_callable()
        records = [
            {
                "doc_id": f"single_{i}",
                "filename": f"single_{i}.txt",
                "sha256": f"{i:064x}",
                "char_length": 44,
                "redaction_counts": {},
                "sanitized_text": (
                    "Public trust and transparent civic oversight."
                ),
                "gold_codes": ["INST_TRUST"],
            }
            for i in range(4)
        ]
        report = eval_fn(records, force_offline=True)
        assert math.isfinite(report.cohens_kappa)
        assert -1.0 <= report.cohens_kappa <= 1.0
        assert math.isfinite(report.krippendorffs_alpha)
        assert -1.0 <= report.krippendorffs_alpha <= 1.0

    def test_f7_corrupted_span_reduces_grounding_fidelity(self) -> None:
        import agoraiq.evaluation as eval_mod

        from agoraiq.models import CodingAnnotation

        records = [
            {
                "doc_id": "d1",
                "sanitized_text": "Public oversight builds civic trust.",
            }
        ]
        valid_ann = CodingAnnotation(
            doc_id="d1",
            coder_id="c1",
            code_id="INST_TRUST",
            quote="Public oversight",
            start_char=0,
            end_char=16,
            stance=0.5,
            confidence=0.9,
            rationale="Matches exact span.",
        )
        corrupt_ann = CodingAnnotation(
            doc_id="d1",
            coder_id="c1",
            code_id="CIVIC_DELIBERATION",
            quote="Fabricated quote",
            start_char=0,
            end_char=16,
            stance=0.4,
            confidence=0.8,
            rationale="Mismatched span.",
        )
        fidelity_fn = getattr(eval_mod, "compute_span_grounding_fidelity", None)
        if callable(fidelity_fn):
            score = fidelity_fn(records, [valid_ann, corrupt_ann])
            assert score == pytest.approx(0.5)
        else:
            eval_fn = resolve_eval_callable()
            report = eval_fn(
                records,
                annotations=[valid_ann, corrupt_ann],
                force_offline=True,
            )
            assert report.span_grounding_fidelity < 1.0

    def test_f7_missing_gold_codes_handled_gracefully(self) -> None:
        eval_fn = resolve_eval_callable()
        records = build_polarized_corpus_records()
        try:
            report = eval_fn(records, force_offline=True)
        except ValueError as exc:
            assert str(exc).strip(), (
                "Expected descriptive error when gold_codes are absent"
            )
            return
        assert math.isfinite(report.cohens_kappa)
        assert 0.0 <= report.span_grounding_fidelity <= 1.0

    def test_f7_unknown_dataset_id_rejected_by_cli(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        res = invoke_agora(
            [
                "eval",
                "--dataset",
                "nonexistent_dataset_xyz",
                "--dir",
                str(workspace_dir),
                "--offline",
            ],
            db_path=db_path,
        )
        assert res.exit_code != 0
        out_path = workspace_dir / "agoraiq_output" / "evaluation_report.json"
        assert not out_path.exists()


# ---------------------------------------------------------------------------
# F8: Ablation Runner Boundaries
# ---------------------------------------------------------------------------
class TestF8Boundaries:
    """Boundary and negative tests for F8 factorial ablation runner."""

    def test_f8_single_seed_zero_std_and_ci95(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=10, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=False,
            ticks=5,
        )
        res = ablate_fn(agents, spec)
        assert len(res.cells) == 1
        assert res.cells[0].std_delta_polarization == 0.0
        assert res.cells[0].ci95_delta_polarization == 0.0

    def test_f8_empty_seeds_or_topologies_rejected_by_pydantic(self) -> None:
        from pydantic import ValidationError

        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        with pytest.raises((ValidationError, ValueError)):
            AblationExperimentSpec(
                seeds=[],
                topologies=[NetworkTopology.ECHO_CHAMBER],
                dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
                intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            )
        with pytest.raises((ValidationError, ValueError)):
            AblationExperimentSpec(
                seeds=[42],
                topologies=[],
                dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
                intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            )
        with pytest.raises((ValidationError, ValueError)):
            AblationExperimentSpec(
                seeds=[42],
                topologies=[NetworkTopology.ECHO_CHAMBER],
                dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
                intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
                ticks=0,
            )

    def test_f8_include_ungrounded_false_omits_ungrounded_cells(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=10, seed=42)
        spec_true = AblationExperimentSpec(
            seeds=[42],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=True,
            ticks=4,
        )
        spec_false = spec_true.model_copy(
            update={"include_ungrounded_baseline": False}
        )
        r_true = ablate_fn(agents, spec_true)
        r_false = ablate_fn(agents, spec_false)
        assert all(c.grounded is True for c in r_false.cells)
        assert len(r_true.cells) == 2 * len(r_false.cells)

    def test_f8_small_ticks_edge_case_ticks_1(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=8, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel(n) for n in DYNAMICS_MODEL_NAMES],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=False,
            ticks=1,
        )
        res = ablate_fn(agents, spec)
        assert len(res.cells) == 4
        assert all(math.isfinite(c.mean_delta_polarization) for c in res.cells)

    def test_f8_invalid_cli_dynamics_fails_cleanly(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        res = invoke_agora(
            [
                "ablate",
                "--dir",
                str(workspace_dir),
                "--dynamics",
                "invalid_dynamics_xyz",
            ],
            db_path=db_path,
        )
        assert res.exit_code != 0


# ---------------------------------------------------------------------------
# F9: Air-Gapped Static Observatory Boundaries
# ---------------------------------------------------------------------------
class TestF9Boundaries:
    """Boundary, XSS security, and edge tests for F9 static observatory."""

    def _minimal_inputs(
        self,
        *,
        text_override: str | None = None,
        int_name: str = "Safe Intervention",
        int_desc: str = "Safe description",
        with_deliberation: bool = True,
        empty_graph: bool = False,
    ) -> tuple[Any, ...]:
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.models import (
            DiscourseGraph,
            InterventionSpec,
            NetworkTopology,
        )
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = build_polarized_corpus_records()
        if text_override is not None:
            records[0]["sanitized_text"] = (
                f"{records[0]['sanitized_text']} {text_override}"
            )
            records[0]["char_length"] = len(records[0]["sanitized_text"])
        anns, irr = run_dual_pass_coding(records, force_offline=True)
        graph = (
            DiscourseGraph(nodes=[], edges=[])
            if empty_graph
            else build_discourse_graph(anns)
        )
        agents = compile_grounded_agents(
            records, anns, min_agents=8, seed=42
        )
        spec = InterventionSpec(
            name=int_name,
            target_tick=2,
            description=int_desc,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=5,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        if not with_deliberation:
            sim = sim.model_copy(update={"deliberation": None})
        return records, anns, irr, graph, agents, sim

    def test_f9_xss_payload_in_corpus_and_intervention_escaped(self) -> None:
        from agoraiq.report_html import render_observatory_html

        inputs = self._minimal_inputs(
            text_override=f"{XSS_SCRIPT_BREAKOUT} {XSS_IMG_PAYLOAD}",
            int_name=XSS_SCRIPT_BREAKOUT,
            int_desc=XSS_IMG_PAYLOAD,
        )
        html = render_observatory_html(*inputs)
        assert "</script><script>alert" not in html
        assert "<img src=x onerror=alert(1)>" not in html
        assert_air_gapped_html(html)
        payload = extract_embedded_json(html)
        assert isinstance(payload, dict)

    def test_f9_empty_deliberation_and_adjudication_renders_cleanly(
        self,
    ) -> None:
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._minimal_inputs(
            with_deliberation=False
        )
        irr_clean = irr.model_copy(update={"adjudication_needed": []})
        html = render_observatory_html(
            records, anns, irr_clean, graph, agents, sim
        )
        assert_air_gapped_html(html)
        payload = extract_embedded_json(html)
        assert isinstance(payload, dict)

    def test_f9_unicode_and_non_ascii_corpus_roundtrip(self) -> None:
        from agoraiq.report_html import render_observatory_html

        unicode_text = "Délibération 市政听证会 🏛️ équité"
        inputs = self._minimal_inputs(text_override=unicode_text)
        html = render_observatory_html(*inputs)
        payload = extract_embedded_json(html)
        serialized = json.dumps(payload, ensure_ascii=False)
        assert "市政听证会" in serialized or "Délibération" in serialized

    def test_f9_ablation_and_evaluation_dict_or_model_accepted(self) -> None:
        from agoraiq.report_html import render_observatory_html

        inputs = self._minimal_inputs()
        html = render_observatory_html(
            *inputs,
            ablation={"total_runs": 2, "cells": []},
            evaluation={"macro_f1": 0.82, "micro_f1": 0.85},
        )
        payload = extract_embedded_json(html)
        assert payload["ablation"]["total_runs"] == 2
        assert payload["evaluation"]["macro_f1"] == pytest.approx(0.82)

    def test_f9_empty_graph_zero_edges_renders_without_error(self) -> None:
        from agoraiq.report_html import render_observatory_html

        inputs = self._minimal_inputs(empty_graph=True)
        html = render_observatory_html(*inputs)
        assert_air_gapped_html(html)
        payload = extract_embedded_json(html)
        assert isinstance(payload, dict)


# ---------------------------------------------------------------------------
# F10: Local Web Workbench & Security Guard Boundaries
# ---------------------------------------------------------------------------
class TestF10Boundaries:
    """Boundary and security tests for F10 web workbench and agora serve."""

    def test_f10_serve_refuses_non_localhost_without_allow_remote(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        for host in ("0.0.0.0", "192.168.1.10"):
            res = invoke_agora(
                [
                    "serve",
                    "--host",
                    host,
                    "--port",
                    "8765",
                    "--dir",
                    str(workspace_dir),
                ],
                db_path=db_path,
            )
            assert res.exit_code != 0, (
                f"Expected refusal for host {host}, got exit 0"
            )

    def test_f10_get_nonexistent_run_returns_404(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        assert client.get("/api/runs/nonexistent_run_id").status_code == 404
        assert (
            client.get("/api/runs/nonexistent_run_id/export/json").status_code
            == 404
        )

    def test_f10_invalid_export_format_returns_400_or_422(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        created = client.post(
            "/api/runs",
            json={
                "goal": "Invalid export test",
                "dataset_id": "municipal_ai_hearings",
                "ticks": 4,
                "seed": 42,
                "offline": True,
            },
        )
        assert created.status_code in (200, 201)
        run_id = created.json().get("run_id") or created.json().get("id")
        bad = client.get(f"/api/runs/{run_id}/export/exe")
        assert bad.status_code in (400, 422)

    def test_f10_path_traversal_rejected_on_ingest_or_run(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/datasets/ingest",
            json={"target_directory": "../../etc/passwd"},
        )
        assert resp.status_code in (400, 403, 422)

        resp2 = client.post(
            "/api/runs",
            json={
                "goal": "Traversal attempt",
                "target_directory": "../../../etc",
                "ticks": 4,
                "offline": True,
            },
        )
        assert resp2.status_code in (400, 403, 422)

    def test_f10_invalid_dynamics_or_ticks_payload_returns_422(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        resp = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "dynamics_model": "invalid_dynamics_model",
                "ticks": -5,
            },
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# F11: Pipeline, Storage & CLI Integration Boundaries
# ---------------------------------------------------------------------------
class TestF11Boundaries:
    """Boundary and compatibility tests for F11 storage and CLI."""

    def test_f11_storage_backward_compat_with_v020_sqlite_schema(
        self, db_path: Path
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        create_v020_sqlite_db(db_path, run_id="legacy_v020_run")
        storage = ProvenanceStorage(db_path=db_path)

        runs = storage.list_runs(limit=10)
        assert any(r.run_id == "legacy_v020_run" for r in runs)
        artifacts = storage.get_run_artifacts("legacy_v020_run")
        assert isinstance(artifacts, dict)

        storage.record_experiment(
            experiment_id="exp_after_upgrade",
            kind="evaluation",
            target_directory="/tmp/legacy",
            summary={"macro_f1": 0.9},
        )
        assert len(storage.list_experiments()) >= 1

    def test_f11_storage_get_run_artifacts_missing_id_clean(
        self, db_path: Path
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        storage = ProvenanceStorage(db_path=db_path)
        res = storage.get_run_artifacts("does_not_exist_id")
        assert res == {}

    def test_f11_collision_safe_output_artifacts_preserved(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        demo = invoke_agora(
            [
                "demo",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "4",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert demo.exit_code == 0, demo.output
        out_dir = workspace_dir / "agoraiq_output"
        first_html = (out_dir / "explorer.html").read_text(encoding="utf-8")

        rep1 = invoke_agora(
            ["report", "--dir", str(workspace_dir)], db_path=db_path
        )
        assert rep1.exit_code == 0
        assert (out_dir / "explorer.html").read_text(
            encoding="utf-8"
        ) == first_html
        assert (out_dir / "explorer_1.html").exists()
        assert (out_dir / "replication_report_1.md").exists()

    def test_f11_invalid_codebook_path_and_malformed_json_cli_error(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        (workspace_dir / "doc.txt").write_text(
            "Civic trust and oversight.", encoding="utf-8"
        )
        missing_res = invoke_agora(
            [
                "code",
                "--dir",
                str(workspace_dir),
                "--codebook",
                str(workspace_dir / "no_such_cb.json"),
                "--offline",
            ],
            db_path=db_path,
        )
        assert missing_res.exit_code != 0

        bad_cb = workspace_dir / "bad_cb.json"
        bad_cb.write_text("{broken json", encoding="utf-8")
        bad_res = invoke_agora(
            [
                "code",
                "--dir",
                str(workspace_dir),
                "--codebook",
                str(bad_cb),
                "--offline",
            ],
            db_path=db_path,
        )
        assert bad_res.exit_code != 0

    def test_f11_unapproved_run_without_yes_in_ci_does_not_hang(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        (workspace_dir / "sample.txt").write_text(
            "Public hearings build civic trust.", encoding="utf-8"
        )
        res = invoke_agora(
            [
                "run",
                "Non-interactive guardrail test",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "4",
                "--offline",
            ],
            db_path=db_path,
        )
        assert res.exception is None or isinstance(res.exception, SystemExit)
        assert res.exit_code == 0, res.output
        out_dir = workspace_dir / "agoraiq_output"
        assert (out_dir / "sanitized_corpus.jsonl").exists()
        assert (out_dir / "explorer.html").exists()

        from agoraiq.models import StepStatus
        from agoraiq.storage import ProvenanceStorage

        runs = ProvenanceStorage(db_path=db_path).list_runs(limit=5)
        assert len(runs) >= 1
        assert runs[0].status == StepStatus.COMPLETED
