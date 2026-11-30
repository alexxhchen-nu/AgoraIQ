"""Tier 1 E2E Tests: Isolated happy-path feature coverage across F1-F11.

Provides 5 distinct opaque-box tests per feature (55 tests total). All
imports of v0.3.0 modules are lazy inside test bodies to guarantee clean
pytest collection during concurrent milestone development.
"""

from __future__ import annotations

import json
import random
import tomllib
from pathlib import Path
from typing import Any, Callable

import pytest

from tests.e2e.helpers import (
    BUILTIN_DATASET_IDS,
    DYNAMICS_MODEL_NAMES,
    INTERVENTION_STRATEGY_NAMES,
    assert_air_gapped_html,
    assert_exact_span_grounding,
    assert_no_raw_pii,
    assert_valid_simulation_result,
    build_polarized_corpus_records,
    extract_dataset_doc_count,
    extract_dataset_id,
    extract_embedded_json,
    extract_ingested_records,
    invoke_agora,
    make_mock_litellm_response,
    make_polarized_agents,
    patch_litellm_completion,
    resolve_ablation_callable,
    resolve_eval_callable,
    sha256_file,
    write_custom_codebook_json,
    write_structured_csv,
    write_structured_jsonl,
)


# ---------------------------------------------------------------------------
# F1: Structured Corpus Ingestion (CSV/JSONL)
# ---------------------------------------------------------------------------
class TestF1StructuredIngestion:
    """Happy-path tests for F1 structured CSV/JSONL ingestion."""

    def test_f1_csv_per_row_ingestion_and_metadata(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        rows = [
            {
                "doc_id": "hearing_01",
                "text": "Transparent public oversight strengthens civic trust.",
                "speaker": "Elena",
                "group": "civic_coalition",
                "timestamp": "2026-01-10T10:00:00Z",
                "gold_codes": "INST_TRUST,CIVIC_DELIBERATION",
            },
            {
                "doc_id": "hearing_02",
                "text": (
                    "Contact alice@civic.org or (415) 555-0199 regarding "
                    "rising rent and economic precarity."
                ),
                "speaker": "Marcus",
                "group": "tenants_union",
                "timestamp": "2026-01-10T10:15:00Z",
                "gold_codes": "ECON_PRECARITY",
            },
            {
                "doc_id": "hearing_03",
                "text": "Community innovation supports equitable transit.",
                "speaker": "Priya",
                "group": "planners",
                "timestamp": "2026-01-10T10:30:00Z",
                "gold_codes": "TECH_OPTIMISM",
            },
            {
                "doc_id": "hearing_04",
                "text": "Insiders ignore public hearings on housing equity.",
                "speaker": "Devon",
                "group": "tenants_union",
                "timestamp": "2026-01-10T10:45:00Z",
                "gold_codes": "ELITE_SKEPTICISM",
            },
        ]
        csv_path = write_structured_csv(workspace_dir, "hearings.csv", rows)
        before_bytes = csv_path.read_bytes()
        expected_sha = sha256_file(csv_path)

        res = ingest_and_redact_corpus(workspace_dir, structured=True)
        records = extract_ingested_records(res)

        assert len(records) == 4
        assert [r["doc_id"] for r in records] == [
            "hearing_01",
            "hearing_02",
            "hearing_03",
            "hearing_04",
        ]
        assert all(r["sha256"] == expected_sha for r in records)
        assert records[0].get("speaker") == "Elena"
        assert records[0].get("group") == "civic_coalition"
        assert records[0].get("timestamp") == "2026-01-10T10:00:00Z"
        assert "[REDACTED_EMAIL]" in records[1]["sanitized_text"]
        assert "[REDACTED_PHONE]" in records[1]["sanitized_text"]
        assert_no_raw_pii(
            records[1]["sanitized_text"],
            ["alice@civic.org", "415) 555-0199"],
        )
        assert csv_path.read_bytes() == before_bytes

    def test_f1_jsonl_per_row_with_alternate_text_fields(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        write_structured_jsonl(
            workspace_dir,
            "alt_fields.jsonl",
            [
                {
                    "id": "u_1",
                    "utterance": "Civic deliberation improves policy.",
                    "gold_codes": ["CIVIC_DELIBERATION"],
                },
                {
                    "content": "Economic precarity affects local workers.",
                    "gold_codes": ["ECON_PRECARITY"],
                },
                {
                    "body": "Collective equity requires open oversight.",
                    "gold_codes": ["COLLECTIVE_EQUITY"],
                },
            ],
        )

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 3
        assert records[0]["doc_id"] == "u_1"
        assert records[1]["doc_id"].startswith("alt_fields_row")
        for rec in records:
            for key in (
                "doc_id",
                "filename",
                "sha256",
                "char_length",
                "redaction_counts",
                "sanitized_text",
            ):
                assert key in rec
            assert rec["char_length"] == len(rec["sanitized_text"])
            assert isinstance(rec.get("gold_codes", []), list)

    def test_f1_mixed_directory_flat_and_structured(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.models import ActionType, RiskLevel, WorkflowStep
        from agoraiq.pii import ingest_and_redact_corpus
        from agoraiq.verifier import verify_step_execution

        (workspace_dir / "note.txt").write_text(
            "Civic trust and public hearings matter.", encoding="utf-8"
        )
        (workspace_dir / "memo.md").write_text(
            "# Memo\nCollective equity in urban planning.", encoding="utf-8"
        )
        (workspace_dir / "single.json").write_text(
            json.dumps({"note": "Technology optimism in transit"}),
            encoding="utf-8",
        )
        write_structured_csv(
            workspace_dir,
            "rows.csv",
            [
                {"doc_id": "r1", "text": "Row one about civic deliberation."},
                {"doc_id": "r2", "text": "Row two about economic precarity."},
                {"doc_id": "r3", "text": "Row three about elite skepticism."},
            ],
        )

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=True)
        )
        assert len(records) == 6
        doc_ids = {r["doc_id"] for r in records}
        assert {"note", "memo", "single", "r1", "r2", "r3"}.issubset(doc_ids)

        out_file = workspace_dir / "sanitized_corpus.jsonl"
        out_file.write_text(
            "\n".join(json.dumps(r) for r in records) + "\n",
            encoding="utf-8",
        )
        step = WorkflowStep(
            step_id=1,
            title="Ingest",
            description="Verify ingestion",
            action_type=ActionType.INGEST_AND_REDACT,
            risk_level=RiskLevel.READ_ONLY,
        )
        ver = verify_step_execution(
            step, {"sanitized_corpus_path": str(out_file)}
        )
        assert ver.verified is True

    def test_f1_structured_false_forces_flat_ingestion(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        write_structured_csv(
            workspace_dir,
            "table.csv",
            [
                {"doc_id": "a", "text": "Email bob@test.org about policy."},
                {"doc_id": "b", "text": "Second row of civic commentary."},
            ],
        )
        write_structured_jsonl(
            workspace_dir,
            "stream.jsonl",
            [
                {"doc_id": "c", "text": "Handle @civic_user spoke today."},
                {"doc_id": "d", "text": "Fourth commentary entry."},
            ],
        )

        records = extract_ingested_records(
            ingest_and_redact_corpus(workspace_dir, structured=False)
        )
        assert len(records) == 2
        assert {r["doc_id"] for r in records} == {"table", "stream"}
        combined = " ".join(r["sanitized_text"] for r in records)
        assert_no_raw_pii(combined, ["bob@test.org", "@civic_user"])

    def test_f1_pii_redaction_all_four_types_in_rows(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.pii import ingest_and_redact_corpus

        write_structured_jsonl(
            workspace_dir,
            "pii_rows.jsonl",
            [
                {"doc_id": "p1", "text": "Reach me at dana@example.org today."},
                {"doc_id": "p2", "text": "My ID number is 123-45-6789."},
                {"doc_id": "p3", "text": "Call (212) 555-0147 for details."},
                {"doc_id": "p4", "text": "Follow @mayor_watch for updates."},
            ],
        )

        res = ingest_and_redact_corpus(workspace_dir, structured=True)
        records = extract_ingested_records(res)
        assert len(records) == 4
        combined = " ".join(r["sanitized_text"] for r in records)
        assert_no_raw_pii(
            combined,
            [
                "dana@example.org",
                "123-45-6789",
                "212) 555-0147",
                "@mayor_watch",
            ],
        )
        assert "[REDACTED_EMAIL]" in records[0]["sanitized_text"]
        assert "[REDACTED_ID]" in records[1]["sanitized_text"]
        assert "[REDACTED_PHONE]" in records[2]["sanitized_text"]
        assert "[REDACTED_HANDLE]" in records[3]["sanitized_text"]
        total_from_rows = sum(
            sum(r["redaction_counts"].values()) for r in records
        )
        assert total_from_rows >= 4
        if isinstance(res, dict) and "total_redactions" in res:
            assert res["total_redactions"] == total_from_rows


# ---------------------------------------------------------------------------
# F2: Built-In Empirical CSS Datasets & Custom Codebook Loader
# ---------------------------------------------------------------------------
class TestF2DatasetsAndCustomCodebook:
    """Happy-path tests for F2 built-in datasets and custom codebook loader."""

    def test_f2_list_builtin_datasets_exposes_all_three(self) -> None:
        from agoraiq.datasets import list_builtin_datasets

        summaries = list_builtin_datasets()
        ids = {extract_dataset_id(item) for item in summaries}
        assert set(BUILTIN_DATASET_IDS).issubset(ids)
        for item in summaries:
            if extract_dataset_id(item) in BUILTIN_DATASET_IDS:
                assert extract_dataset_doc_count(item) >= 12

    def test_f2_get_builtin_dataset_structure_and_gold_codes(self) -> None:
        from agoraiq.datasets import get_builtin_dataset

        for dataset_id in BUILTIN_DATASET_IDS:
            records = get_builtin_dataset(dataset_id)
            assert len(records) >= 12
            doc_ids = [r["doc_id"] for r in records]
            assert len(doc_ids) == len(set(doc_ids))
            has_gold = False
            for rec in records:
                text = rec.get("sanitized_text") or rec.get("text")
                assert isinstance(text, str) and text.strip()
                assert rec.get("speaker")
                assert rec.get("group")
                gold = rec.get("gold_codes")
                assert isinstance(gold, list)
                if gold:
                    has_gold = True
            assert has_gold, f"No gold_codes found in {dataset_id}"

    def test_f2_materialize_dataset_creates_ingestible_corpus(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.datasets import materialize_dataset
        from agoraiq.pii import ingest_and_redact_corpus

        ds_dir = workspace_dir / "ai_hearings"
        out_path = materialize_dataset("municipal_ai_hearings", ds_dir)
        assert out_path.exists()
        jsonl_files = list(ds_dir.glob("*.jsonl"))
        assert len(jsonl_files) >= 1

        records = extract_ingested_records(
            ingest_and_redact_corpus(ds_dir, structured=True)
        )
        assert len(records) >= 12
        assert all(len(r["sha256"]) == 64 for r in records)

    def test_f2_load_codebook_valid_custom_json(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.codebook import load_codebook, run_dual_pass_coding
        from agoraiq.models import Codebook

        cb_path = write_custom_codebook_json(workspace_dir / "custom_cb.json")
        cb = load_codebook(cb_path)
        assert isinstance(cb, Codebook)
        assert cb.name == "Civic Policy Custom Codebook"
        assert len(cb.codes) == 3

        records = [
            {
                "doc_id": "d1",
                "filename": "d1.txt",
                "sha256": "a" * 64,
                "char_length": 62,
                "redaction_counts": {},
                "sanitized_text": (
                    "Public transit rail funding needs transparent "
                    "oversight audit."
                ),
            },
            {
                "doc_id": "d2",
                "filename": "d2.txt",
                "sha256": "b" * 64,
                "char_length": 55,
                "redaction_counts": {},
                "sanitized_text": (
                    "Rising rent and strict zoning increase eviction risk."
                ),
            },
        ]
        anns, irr = run_dual_pass_coding(
            records, codebook=cb, force_offline=True
        )
        assert len(anns) > 0
        assert {a.code_id for a in anns}.issubset(
            {c.code_id for c in cb.codes}
        )
        assert_exact_span_grounding(records, anns)
        assert -1.0 <= irr.cohens_kappa <= 1.0

    def test_f2_builtin_datasets_coding_compatibility(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.datasets import materialize_dataset
        from agoraiq.pii import ingest_and_redact_corpus

        for ds_id in ("climate_grid_forum", "civic_housing_survey"):
            ds_dir = workspace_dir / ds_id
            materialize_dataset(ds_id, ds_dir)
            records = extract_ingested_records(
                ingest_and_redact_corpus(ds_dir, structured=True)
            )
            anns, irr = run_dual_pass_coding(records, force_offline=True)
            assert len(anns) > 0
            assert -1.0 <= irr.cohens_kappa <= 1.0
            assert_exact_span_grounding(records, anns)


# ---------------------------------------------------------------------------
# F3: Inductive (Grounded-Theory) Codebook Discovery
# ---------------------------------------------------------------------------
class TestF3InductiveCodebookDiscovery:
    """Happy-path tests for F3 inductive codebook discovery."""

    def test_f3_discover_inductive_codebook_returns_valid_model(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import Codebook

        records = get_builtin_dataset("municipal_ai_hearings")
        cb = discover_inductive_codebook(
            records, max_codes=5, force_offline=True
        )
        assert isinstance(cb, Codebook)
        assert 3 <= len(cb.codes) <= 5
        code_ids = [c.code_id for c in cb.codes]
        assert len(code_ids) == len(set(code_ids))
        for code in cb.codes:
            assert len(code.keywords) >= 1
            assert -1.0 <= code.polarity_weight <= 1.0

    def test_f3_discover_inductive_codebook_offline_determinism(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.datasets import get_builtin_dataset

        records = get_builtin_dataset("climate_grid_forum")
        cb1 = discover_inductive_codebook(
            records, max_codes=6, force_offline=True
        )
        cb2 = discover_inductive_codebook(
            records, max_codes=6, force_offline=True
        )
        assert cb1.model_dump() == cb2.model_dump()

    def test_f3_discovered_codebook_respects_max_codes_cap(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook
        from agoraiq.datasets import get_builtin_dataset

        records = get_builtin_dataset("civic_housing_survey")
        for cap in (3, 4, 6):
            cb = discover_inductive_codebook(
                records, max_codes=cap, force_offline=True
            )
            assert 3 <= len(cb.codes) <= cap

    def test_f3_discovered_codebook_integrates_with_dual_pass(self) -> None:
        from agoraiq.codebook import (
            discover_inductive_codebook,
            run_dual_pass_coding,
        )
        from agoraiq.datasets import get_builtin_dataset

        records = get_builtin_dataset("municipal_ai_hearings")
        cb = discover_inductive_codebook(
            records, max_codes=5, force_offline=True
        )
        anns, irr = run_dual_pass_coding(
            records, codebook=cb, force_offline=True
        )
        assert len(anns) > 0
        valid_ids = {c.code_id for c in cb.codes}
        assert all(a.code_id in valid_ids for a in anns)
        assert_exact_span_grounding(records, anns)
        assert -1.0 <= irr.cohens_kappa <= 1.0

    def test_f3_discovered_codebook_surfaces_domain_themes(self) -> None:
        from agoraiq.codebook import discover_inductive_codebook

        domain_docs = [
            "Commuter rail and electric transit corridors reduce traffic.",
            "Expanding commuter bus transit improves neighborhood mobility.",
            "Public rail stations need safe bicycle commuter access.",
            "Affordable zoning reform lowers monthly rent and eviction.",
            "Tenant protections stop sudden eviction and rent spikes.",
            "Inclusionary housing zoning keeps working families housed.",
            "Solar microgrid batteries stabilize municipal electricity.",
            "Clean wind turbines and grid storage cut carbon emissions.",
        ]
        records = [
            {
                "doc_id": f"dom_{i}",
                "filename": f"dom_{i}.txt",
                "sha256": f"{i:064x}",
                "char_length": len(text),
                "redaction_counts": {},
                "sanitized_text": text,
            }
            for i, text in enumerate(domain_docs)
        ]
        cb = discover_inductive_codebook(
            records, max_codes=4, force_offline=True
        )
        all_keywords = {
            kw.lower() for code in cb.codes for kw in code.keywords
        }
        domain_vocab = {
            "commuter",
            "rail",
            "transit",
            "zoning",
            "rent",
            "eviction",
            "housing",
            "solar",
            "grid",
        }
        assert all_keywords & domain_vocab
        assert not (all_keywords & {"the", "and", "of", "to"})


# ---------------------------------------------------------------------------
# F4: Pluggable Opinion Dynamics Models (DynamicsModel)
# ---------------------------------------------------------------------------
class TestF4OpinionDynamicsModels:
    """Happy-path tests for F4 pluggable opinion dynamics models."""

    def test_f4_all_four_dynamics_models_execute(self) -> None:
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        for name in DYNAMICS_MODEL_NAMES:
            model = DynamicsModel(name)
            sim = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=10,
                seed=42,
                dynamics_model=model,
                force_offline=True,
            )
            assert_valid_simulation_result(
                sim, expected_ticks=10, expected_model=name
            )

    def test_f4_hegselmann_krause_default_matches_explicit(self) -> None:
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        sim_default = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=10,
            seed=42,
            force_offline=True,
        )
        sim_explicit = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=10,
            seed=42,
            dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
            force_offline=True,
        )
        assert sim_default.dynamics_model == DynamicsModel.HEGSELMANN_KRAUSE
        assert sim_default.model_dump() == sim_explicit.model_dump()

    def test_f4_all_models_deterministic_with_isolated_rng(self) -> None:
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        for name in DYNAMICS_MODEL_NAMES:
            model = DynamicsModel(name)
            random.seed(111)
            sim1 = run_social_simulation(
                agents,
                topology=NetworkTopology.WATTS_STROGATZ,
                ticks=8,
                seed=123,
                dynamics_model=model,
                force_offline=True,
            )
            random.seed(999)
            sim2 = run_social_simulation(
                agents,
                topology=NetworkTopology.WATTS_STROGATZ,
                ticks=8,
                seed=123,
                dynamics_model=model,
                force_offline=True,
            )
            assert sim1.model_dump() == sim2.model_dump()

    def test_f4_behavioral_differentiation_across_models(self) -> None:
        from agoraiq.models import DynamicsModel, NetworkTopology
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        finals: dict[str, float] = {}
        for name in DYNAMICS_MODEL_NAMES:
            sim = run_social_simulation(
                agents,
                topology=NetworkTopology.COMPLETE,
                ticks=15,
                seed=42,
                dynamics_model=DynamicsModel(name),
                force_offline=True,
            )
            finals[name] = sim.baseline_trajectory[-1].polarization_index

        assert len(set(finals.values())) >= 2
        assert finals["friedkin_johnsen"] > 0.0
        assert finals["backfire_polarization"] >= finals["hegselmann_krause"]

    def test_f4_all_models_pass_independent_verifier(
        self, workspace_dir: Path
    ) -> None:
        from agoraiq.models import (
            ActionType,
            DynamicsModel,
            NetworkTopology,
            RiskLevel,
            WorkflowStep,
        )
        from agoraiq.simulator import run_social_simulation
        from agoraiq.verifier import verify_step_execution

        agents = make_polarized_agents(n=12, seed=42)
        step = WorkflowStep(
            step_id=4,
            title="Simulate",
            description="Verify dynamics model",
            action_type=ActionType.RUN_SOCIAL_SIMULATION,
            risk_level=RiskLevel.WRITE_SAFE,
        )
        for name in DYNAMICS_MODEL_NAMES:
            sim = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=6,
                seed=42,
                dynamics_model=DynamicsModel(name),
                force_offline=True,
            )
            sim_path = workspace_dir / f"sim_{name}.json"
            sim_path.write_text(sim.model_dump_json(indent=2), encoding="utf-8")
            ver = verify_step_execution(
                step, {"simulation_results_path": str(sim_path)}
            )
            assert ver.verified is True, f"{name} failed verifier: {ver}"


# ---------------------------------------------------------------------------
# F5: Structural & Targeted Intervention Strategies (InterventionStrategy)
# ---------------------------------------------------------------------------
class TestF5InterventionStrategies:
    """Happy-path tests for F5 intervention strategies."""

    def test_f5_all_four_interventions_execute_deterministically(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=14, seed=42)
        for name in INTERVENTION_STRATEGY_NAMES:
            spec = InterventionSpec(
                name=f"test_{name}",
                target_tick=3,
                opinion_shift=0.1,
                confidence_boost=0.25,
                target_fraction=0.5,
                description=f"Apply {name}",
                strategy=InterventionStrategy(name),
                duration_ticks=2,
                rewire_bridges=4,
            )
            sim1 = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=10,
                seed=42,
                intervention=spec,
                force_offline=True,
            )
            sim2 = run_social_simulation(
                agents,
                topology=NetworkTopology.ECHO_CHAMBER,
                ticks=10,
                seed=42,
                intervention=spec,
                force_offline=True,
            )
            assert_valid_simulation_result(sim1, expected_ticks=10)
            assert sim1.model_dump() == sim2.model_dump()

    def test_f5_framing_shock_default_preserves_v020(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        spec_default = InterventionSpec(
            name="default_shock",
            target_tick=4,
            opinion_shift=0.1,
            confidence_boost=0.2,
            target_fraction=0.5,
            description="Default v0.2.0 fields",
        )
        assert spec_default.strategy == InterventionStrategy.FRAMING_SHOCK
        assert spec_default.duration_ticks == 1
        assert spec_default.rewire_bridges == 3

        spec_explicit = InterventionSpec(
            name="default_shock",
            target_tick=4,
            opinion_shift=0.1,
            confidence_boost=0.2,
            target_fraction=0.5,
            description="Default v0.2.0 fields",
            strategy=InterventionStrategy.FRAMING_SHOCK,
            duration_ticks=1,
            rewire_bridges=3,
        )
        sim1 = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=10,
            seed=42,
            intervention=spec_default,
            force_offline=True,
        )
        sim2 = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=10,
            seed=42,
            intervention=spec_explicit,
            force_offline=True,
        )
        assert sim1.model_dump() == sim2.model_dump()

    def test_f5_bridge_tie_injection_increases_active_edges(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=14, seed=42)
        spec = InterventionSpec(
            name="bridge_ties",
            target_tick=3,
            opinion_shift=0.0,
            confidence_boost=0.35,
            target_fraction=0.5,
            description="Inject cross-community bridges",
            strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
            rewire_bridges=6,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=10,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=10)
        cf_edges = [m.active_edges for m in sim.counterfactual_trajectory[3:]]
        base_edges = [m.active_edges for m in sim.baseline_trajectory[3:]]
        assert max(cf_edges) > max(base_edges)

    def test_f5_hub_inoculation_on_barabasi_albert(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=14, seed=42)
        spec = InterventionSpec(
            name="hub_inoc",
            target_tick=3,
            opinion_shift=0.15,
            confidence_boost=0.35,
            target_fraction=0.25,
            description="Inoculate scale-free hubs",
            strategy=InterventionStrategy.HUB_INOCULATION,
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.BARABASI_ALBERT,
            ticks=10,
            seed=42,
            intervention=spec,
            force_offline=True,
        )
        assert_valid_simulation_result(sim, expected_ticks=10)
        assert (
            sim.delta_polarization != 0.0 or sim.delta_mean_opinion != 0.0
        )

    def test_f5_multi_tick_duration_and_norm_broadcast(self) -> None:
        from agoraiq.models import (
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import run_social_simulation

        agents = make_polarized_agents(n=12, seed=42)
        spec_1 = InterventionSpec(
            name="norm_1",
            target_tick=3,
            opinion_shift=0.12,
            confidence_boost=0.15,
            target_fraction=0.8,
            description="Single tick norm broadcast",
            strategy=InterventionStrategy.NORM_BROADCAST,
            duration_ticks=1,
        )
        spec_4 = InterventionSpec(
            name="norm_4",
            target_tick=3,
            opinion_shift=0.12,
            confidence_boost=0.15,
            target_fraction=0.8,
            description="Four tick norm broadcast",
            strategy=InterventionStrategy.NORM_BROADCAST,
            duration_ticks=4,
        )
        sim1 = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=12,
            seed=42,
            intervention=spec_1,
            force_offline=True,
        )
        sim4 = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=12,
            seed=42,
            intervention=spec_4,
            force_offline=True,
        )
        assert_valid_simulation_result(sim1, expected_ticks=12)
        assert_valid_simulation_result(sim4, expected_ticks=12)
        for tick in range(3):
            assert (
                sim4.baseline_trajectory[tick].mean_opinion
                == sim4.counterfactual_trajectory[tick].mean_opinion
            )
        assert sim4.delta_mean_opinion != sim1.delta_mean_opinion


# ---------------------------------------------------------------------------
# F6: Unified LLM Adapter with Telemetry & Caching (llm.py)
# ---------------------------------------------------------------------------
class TestF6UnifiedLLMAdapter:
    """Happy-path tests for F6 unified LLM client, telemetry, and caching."""

    def test_f6_offline_mode_returns_none_and_telemetry(self) -> None:
        from agoraiq.llm import LLMClient

        from agoraiq.models import LLMCallTelemetry

        client = LLMClient()
        payload, telemetry = client.complete_json(
            [{"role": "user", "content": "Return JSON."}],
            force_offline=True,
        )
        assert payload is None
        assert isinstance(telemetry, LLMCallTelemetry)
        assert telemetry.used_fallback is True
        assert telemetry.cached is False
        assert telemetry.latency_ms >= 0.0
        assert telemetry.prompt_tokens == 0
        assert telemetry.completion_tokens == 0
        assert telemetry.estimated_cost_usd == 0.0

    def test_f6_live_mocked_json_completion_and_telemetry(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-e2e")
        patch_litellm_completion(
            monkeypatch,
            lambda **kwargs: make_mock_litellm_response(
                json.dumps({"code_id": "INST_TRUST", "stance": 0.6}),
                prompt_tokens=88,
                completion_tokens=24,
            ),
        )
        client = LLMClient()
        data, telemetry = client.complete_json(
            [{"role": "user", "content": "Classify civic text."}],
            model="openai/gpt-4o-mini",
            force_offline=False,
        )
        assert data == {"code_id": "INST_TRUST", "stance": 0.6}
        assert telemetry.used_fallback is False
        assert telemetry.model == "openai/gpt-4o-mini"
        assert telemetry.prompt_tokens == 88
        assert telemetry.completion_tokens == 24
        assert telemetry.error is None

    def test_f6_deterministic_cache_hit_skips_second_call(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-cache")
        call_count = {"n": 0}

        def _fake(**kwargs: Any) -> Any:
            call_count["n"] += 1
            return make_mock_litellm_response(json.dumps({"ok": True}))

        patch_litellm_completion(monkeypatch, _fake)
        client = LLMClient()
        msgs = [{"role": "user", "content": "Cacheable prompt"}]

        d1, t1 = client.complete_json(
            msgs, model="openai/gpt-4o-mini", cache_key="e2e-cache-key-1"
        )
        d2, t2 = client.complete_json(
            msgs, model="openai/gpt-4o-mini", cache_key="e2e-cache-key-1"
        )
        assert call_count["n"] == 1
        assert d1 == {"ok": True}
        assert d2 == d1
        assert t1.cached is False
        assert t2.cached is True

    def test_f6_retry_succeeds_after_transient_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.llm import LLMClient

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-retry")
        attempts = {"n": 0}

        def _flaky(**kwargs: Any) -> Any:
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise RuntimeError("Transient 503 error")
            return make_mock_litellm_response(json.dumps({"recovered": True}))

        patch_litellm_completion(monkeypatch, _flaky)
        client = LLMClient()
        data, telemetry = client.complete_json(
            [{"role": "user", "content": "Retry test"}],
            model="openai/gpt-4o-mini",
        )
        assert attempts["n"] >= 2
        assert data == {"recovered": True}
        assert telemetry.used_fallback is False

    def test_f6_deliberation_and_planner_work_with_llm_adapter(
        self, workspace_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from agoraiq.deliberation import generate_milestone_deliberation
        from agoraiq.models import InterventionSpec
        from agoraiq.planner import WorkflowPlanner

        agents = make_polarized_agents(n=6, seed=42)
        base_states = {
            0: ([a.initial_opinion for a in agents], [0.3] * len(agents)),
            2: ([a.initial_opinion * 0.9 for a in agents], [0.3] * len(agents)),
            4: ([a.initial_opinion * 0.8 for a in agents], [0.3] * len(agents)),
        }
        spec = InterventionSpec(
            name="test_int",
            target_tick=2,
            description="Test deliberation",
        )
        delib_off = generate_milestone_deliberation(
            agents,
            base_states,
            base_states,
            spec,
            ticks=4,
            seed=42,
            force_offline=True,
        )
        assert len(delib_off.turns) > 0

        plan_off = WorkflowPlanner(force_offline=True).create_plan(
            "Study housing", workspace_dir
        )
        assert len(plan_off.steps) == 5

        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-delib")
        patch_litellm_completion(
            monkeypatch,
            lambda **kwargs: make_mock_litellm_response(
                json.dumps(
                    {
                        "utterance": (
                            "Public hearings and civic trust matter."
                        ),
                        "primary_frame": "CIVIC_DELIBERATION",
                    }
                )
            ),
        )
        delib_live = generate_milestone_deliberation(
            agents,
            base_states,
            base_states,
            spec,
            ticks=4,
            seed=42,
            force_offline=False,
        )
        assert len(delib_live.turns) > 0


# ---------------------------------------------------------------------------
# F7: Coding & Deliberation Evaluation Harness (evaluation.py)
# ---------------------------------------------------------------------------
class TestF7EvaluationHarness:
    """Happy-path tests for F7 coding and deliberation evaluation harness."""

    def test_f7_offline_eval_on_builtin_dataset_valid_report(self) -> None:
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import EvaluationReport

        eval_fn = resolve_eval_callable()
        records = get_builtin_dataset("municipal_ai_hearings")
        report = eval_fn(
            records, dataset_id="municipal_ai_hearings", force_offline=True
        )
        assert isinstance(report, EvaluationReport)
        assert 0.0 <= report.macro_f1 <= 1.0
        assert 0.0 <= report.micro_f1 <= 1.0
        assert -1.0 <= report.cohens_kappa <= 1.0
        assert -1.0 <= report.krippendorffs_alpha <= 1.0
        assert 0.0 <= report.span_grounding_fidelity <= 1.0
        assert report.num_docs >= 12
        assert report.num_annotations >= 1

    def test_f7_per_code_f1_covers_evaluated_constructs(self) -> None:
        from agoraiq.datasets import get_builtin_dataset

        eval_fn = resolve_eval_callable()
        records = get_builtin_dataset("climate_grid_forum")
        report = eval_fn(
            records, dataset_id="climate_grid_forum", force_offline=True
        )
        assert isinstance(report.per_code_f1, dict)
        assert len(report.per_code_f1) >= 1
        for code_id, score in report.per_code_f1.items():
            assert isinstance(code_id, str) and code_id
            assert 0.0 <= score <= 1.0

    def test_f7_span_grounding_fidelity_exact_on_offline_coder(self) -> None:
        from agoraiq.datasets import get_builtin_dataset

        eval_fn = resolve_eval_callable()
        records = get_builtin_dataset("civic_housing_survey")
        report = eval_fn(
            records, dataset_id="civic_housing_survey", force_offline=True
        )
        assert report.span_grounding_fidelity == pytest.approx(1.0)

    def test_f7_cli_eval_writes_evaluation_report_json(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        from agoraiq.models import EvaluationReport

        result = invoke_agora(
            [
                "eval",
                "--dataset",
                "municipal_ai_hearings",
                "--dir",
                str(workspace_dir),
                "--offline",
            ],
            db_path=db_path,
        )
        assert result.exit_code == 0, result.output
        out_path = workspace_dir / "agoraiq_output" / "evaluation_report.json"
        assert out_path.exists()
        parsed = EvaluationReport.model_validate_json(
            out_path.read_text(encoding="utf-8")
        )
        assert parsed.num_docs >= 12

    def test_f7_eval_deterministic_across_repeated_runs(self) -> None:
        from agoraiq.datasets import get_builtin_dataset

        eval_fn = resolve_eval_callable()
        records = get_builtin_dataset("municipal_ai_hearings")
        r1 = eval_fn(
            records, dataset_id="municipal_ai_hearings", force_offline=True
        )
        r2 = eval_fn(
            records, dataset_id="municipal_ai_hearings", force_offline=True
        )
        assert r1.macro_f1 == r2.macro_f1
        assert r1.micro_f1 == r2.micro_f1
        assert r1.cohens_kappa == r2.cohens_kappa
        assert r1.krippendorffs_alpha == r2.krippendorffs_alpha
        assert r1.per_code_f1 == r2.per_code_f1
        assert r1.span_grounding_fidelity == r2.span_grounding_fidelity


# ---------------------------------------------------------------------------
# F8: Multi-Seed & Grounded-vs-Ungrounded Ablation Runner (ablation.py)
# ---------------------------------------------------------------------------
class TestF8AblationRunner:
    """Happy-path tests for F8 factorial ablation runner."""

    def test_f8_factorial_sweep_cell_count_and_total_runs(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            AblationResult,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=12, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42, 43],
            topologies=[
                NetworkTopology.ECHO_CHAMBER,
                NetworkTopology.COMPLETE,
            ],
            dynamics_models=[
                DynamicsModel.HEGSELMANN_KRAUSE,
                DynamicsModel.FRIEDKIN_JOHNSEN,
            ],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=True,
            ticks=6,
        )
        res = ablate_fn(agents, spec)
        assert isinstance(res, AblationResult)
        assert len(res.cells) == 8
        assert res.total_runs == 16

    def test_f8_cell_summary_statistics_valid_ranges(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=12, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42, 43, 44],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
            include_ungrounded_baseline=True,
            ticks=6,
        )
        res = ablate_fn(agents, spec)
        cond_ids = [c.condition_id for c in res.cells]
        assert len(cond_ids) == len(set(cond_ids))
        for cell in res.cells:
            assert cell.num_seeds == 3
            assert cell.std_delta_polarization >= 0.0
            assert cell.ci95_delta_polarization >= 0.0
            assert 0.0 <= cell.mean_final_baseline_polarization <= 1.0
            assert 0.0 <= cell.mean_final_counterfactual_polarization <= 1.0

    def test_f8_grounded_and_ungrounded_conditions_balanced(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=12, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42, 43],
            topologies=[NetworkTopology.WATTS_STROGATZ],
            dynamics_models=[
                DynamicsModel.HEGSELMANN_KRAUSE,
                DynamicsModel.DEFFUANT_WEISBUCH,
            ],
            intervention_strategies=[
                InterventionStrategy.BRIDGE_TIE_INJECTION
            ],
            include_ungrounded_baseline=True,
            ticks=5,
        )
        res = ablate_fn(agents, spec)
        grounded = [c for c in res.cells if c.grounded]
        ungrounded = [c for c in res.cells if not c.grounded]
        assert len(grounded) == len(ungrounded) == 2

    def test_f8_ablation_deterministic_for_same_spec(self) -> None:
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )

        ablate_fn = resolve_ablation_callable()
        agents = make_polarized_agents(n=12, seed=42)
        spec = AblationExperimentSpec(
            seeds=[42, 43],
            topologies=[NetworkTopology.ECHO_CHAMBER],
            dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
            intervention_strategies=[InterventionStrategy.NORM_BROADCAST],
            include_ungrounded_baseline=True,
            ticks=5,
        )
        r1 = ablate_fn(agents, spec)
        r2 = ablate_fn(agents, spec)
        assert [c.model_dump() for c in r1.cells] == [
            c.model_dump() for c in r2.cells
        ]

    def test_f8_cli_ablate_writes_ablation_results_json(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        from agoraiq.models import AblationResult

        demo_res = invoke_agora(
            [
                "demo",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "5",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert demo_res.exit_code == 0, demo_res.output

        abl_res = invoke_agora(
            [
                "ablate",
                "--dir",
                str(workspace_dir),
                "--seeds",
                "42,43",
                "--ticks",
                "5",
            ],
            db_path=db_path,
        )
        assert abl_res.exit_code == 0, abl_res.output
        out_path = workspace_dir / "agoraiq_output" / "ablation_results.json"
        assert out_path.exists()
        parsed = AblationResult.model_validate_json(
            out_path.read_text(encoding="utf-8")
        )
        assert parsed.total_runs >= 2


# ---------------------------------------------------------------------------
# F9: Upgraded Air-Gapped Static Observatory (report_html.py)
# ---------------------------------------------------------------------------
class TestF9UpgradedStaticObservatory:
    """Happy-path tests for F9 air-gapped 4-tab static HTML observatory."""

    def _build_pipeline_inputs(
        self,
        dynamics_name: str = "hegselmann_krause",
        strategy_name: str = "framing_shock",
    ) -> tuple[Any, ...]:
        from agoraiq.codebook import run_dual_pass_coding
        from agoraiq.discourse import build_discourse_graph
        from agoraiq.models import (
            DynamicsModel,
            InterventionSpec,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.simulator import (
            compile_grounded_agents,
            run_social_simulation,
        )

        records = build_polarized_corpus_records()
        anns, irr = run_dual_pass_coding(records, force_offline=True)
        graph = build_discourse_graph(anns)
        agents = compile_grounded_agents(
            records, anns, min_agents=12, seed=42
        )
        spec = InterventionSpec(
            name="observatory_test_int",
            target_tick=3,
            description="Test observatory intervention",
            strategy=InterventionStrategy(strategy_name),
        )
        sim = run_social_simulation(
            agents,
            topology=NetworkTopology.ECHO_CHAMBER,
            ticks=8,
            seed=42,
            intervention=spec,
            dynamics_model=DynamicsModel(dynamics_name),
            force_offline=True,
        )
        return records, anns, irr, graph, agents, sim

    def test_f9_backward_compatible_v020_call_renders_4_tabs(self) -> None:
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._build_pipeline_inputs()
        html = render_observatory_html(
            records, anns, irr, graph, agents, sim
        )
        assert "<!DOCTYPE html>" in html or "<!doctype html>" in html
        payload = extract_embedded_json(html)
        assert isinstance(payload, dict)
        lowered = html.lower()
        assert "discourse" in lowered
        assert "adjudicat" in lowered
        assert "ablation" in lowered or "evaluation" in lowered

    def test_f9_zero_cdn_air_gapped_invariant(self) -> None:
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._build_pipeline_inputs()
        html = render_observatory_html(
            records, anns, irr, graph, agents, sim
        )
        assert_air_gapped_html(html)

    def test_f9_embeds_ablation_and_evaluation_when_provided(self) -> None:
        from agoraiq.datasets import get_builtin_dataset
        from agoraiq.models import (
            AblationExperimentSpec,
            DynamicsModel,
            InterventionStrategy,
            NetworkTopology,
        )
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._build_pipeline_inputs()
        eval_report = resolve_eval_callable()(
            get_builtin_dataset("municipal_ai_hearings"),
            dataset_id="municipal_ai_hearings",
            force_offline=True,
        )
        ablation_res = resolve_ablation_callable()(
            agents,
            AblationExperimentSpec(
                seeds=[42],
                topologies=[NetworkTopology.ECHO_CHAMBER],
                dynamics_models=[DynamicsModel.HEGSELMANN_KRAUSE],
                intervention_strategies=[InterventionStrategy.FRAMING_SHOCK],
                include_ungrounded_baseline=False,
                ticks=5,
            ),
        )
        html = render_observatory_html(
            records,
            anns,
            irr,
            graph,
            agents,
            sim,
            ablation=ablation_res,
            evaluation=eval_report,
        )
        payload = extract_embedded_json(html)
        assert payload.get("ablation") is not None
        assert payload.get("evaluation") is not None
        assert payload["ablation"]["total_runs"] == ablation_res.total_runs
        assert payload["evaluation"]["macro_f1"] == pytest.approx(
            eval_report.macro_f1
        )

    def test_f9_displays_dynamics_and_intervention_badges(self) -> None:
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._build_pipeline_inputs(
            dynamics_name="friedkin_johnsen",
            strategy_name="bridge_tie_injection",
        )
        html = render_observatory_html(
            records, anns, irr, graph, agents, sim
        )
        assert "friedkin_johnsen" in html
        assert "bridge_tie_injection" in html

    def test_f9_client_side_export_controls_present(self) -> None:
        from agoraiq.report_html import render_observatory_html

        records, anns, irr, graph, agents, sim = self._build_pipeline_inputs()
        html = render_observatory_html(
            records, anns, irr, graph, agents, sim
        )
        lowered = html.lower()
        assert "csv" in lowered
        assert "svg" in lowered
        assert "json" in lowered
        assert "blob" in lowered or "download" in lowered


# ---------------------------------------------------------------------------
# F10: Local Interactive FastAPI Web Workbench (web/ + agora serve)
# ---------------------------------------------------------------------------
class TestF10LocalWebWorkbench:
    """Happy-path tests for F10 local FastAPI web workbench REST API & SPA."""

    def test_f10_health_and_root_spa_zero_cdn(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        health = client.get("/api/health")
        assert health.status_code == 200
        body = health.json()
        assert body.get("version") == "0.3.0" or "0.3.0" in str(body)

        spa = client.get("/")
        assert spa.status_code == 200
        assert_air_gapped_html(spa.text)

    def test_f10_datasets_list_and_ingest(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        ds_resp = client.get("/api/datasets")
        assert ds_resp.status_code == 200
        items = ds_resp.json()
        if isinstance(items, dict) and "datasets" in items:
            items = items["datasets"]
        ids = {extract_dataset_id(item) for item in items}
        assert set(BUILTIN_DATASET_IDS).issubset(ids)

        ingest_resp = client.post(
            "/api/datasets/ingest",
            json={"dataset_id": "municipal_ai_hearings"},
        )
        assert ingest_resp.status_code in (200, 201)
        data = ingest_resp.json()
        assert isinstance(data, dict)

    def test_f10_runs_create_list_and_detail(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        create = client.post(
            "/api/runs",
            json={
                "goal": "E2E workbench run",
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "dynamics_model": "hegselmann_krause",
                "intervention_strategy": "framing_shock",
                "ticks": 6,
                "seed": 42,
                "offline": True,
            },
        )
        assert create.status_code in (200, 201), create.text
        created = create.json()
        run_id = created.get("run_id") or created.get("id")
        assert run_id

        listed = client.get("/api/runs")
        assert listed.status_code == 200
        runs = listed.json()
        if isinstance(runs, dict) and "runs" in runs:
            runs = runs["runs"]
        assert any((r.get("run_id") or r.get("id")) == run_id for r in runs)

        detail = client.get(f"/api/runs/{run_id}")
        assert detail.status_code == 200
        assert detail.json()

    def test_f10_simulate_preview_and_compare(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        preview = client.post(
            "/api/simulate/preview",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "dynamics_model": "friedkin_johnsen",
                "intervention_strategy": "bridge_tie_injection",
                "ticks": 6,
                "seed": 42,
            },
        )
        assert preview.status_code == 200, preview.text
        body = preview.json()
        assert "baseline_trajectory" in body
        assert len(body["baseline_trajectory"]) == 7

        compare = client.post(
            "/api/compare",
            json={
                "dataset_id": "municipal_ai_hearings",
                "topology": "echo_chamber",
                "ticks": 6,
                "seed": 42,
                "left": {
                    "dynamics_model": "hegselmann_krause",
                    "intervention_strategy": "framing_shock",
                },
                "right": {
                    "dynamics_model": "friedkin_johnsen",
                    "intervention_strategy": "bridge_tie_injection",
                },
            },
        )
        assert compare.status_code == 200, compare.text
        assert isinstance(compare.json(), dict)

    def test_f10_ablation_eval_and_export_endpoints(
        self, web_client_factory: Callable[..., Any]
    ) -> None:
        client = web_client_factory()
        ev = client.post(
            "/api/eval",
            json={"dataset_id": "municipal_ai_hearings", "offline": True},
        )
        assert ev.status_code == 200, ev.text
        assert "macro_f1" in ev.json()

        ab = client.post(
            "/api/ablation",
            json={
                "dataset_id": "municipal_ai_hearings",
                "seeds": [42],
                "topologies": ["echo_chamber"],
                "dynamics_models": ["hegselmann_krause"],
                "intervention_strategies": ["framing_shock"],
                "include_ungrounded_baseline": False,
                "ticks": 5,
            },
        )
        assert ab.status_code == 200, ab.text
        assert "cells" in ab.json()

        run_resp = client.post(
            "/api/runs",
            json={
                "goal": "Export check",
                "dataset_id": "municipal_ai_hearings",
                "ticks": 5,
                "seed": 42,
                "offline": True,
            },
        )
        assert run_resp.status_code in (200, 201)
        run_id = run_resp.json().get("run_id") or run_resp.json().get("id")
        for fmt in ("json", "csv", "html"):
            exp = client.get(f"/api/runs/{run_id}/export/{fmt}")
            assert exp.status_code == 200, f"Export {fmt} failed: {exp.text}"
            assert len(exp.content) > 0


# ---------------------------------------------------------------------------
# F11: Pipeline, Storage, CLI, Version 0.3.0 & Docs Integration
# ---------------------------------------------------------------------------
class TestF11IntegrationAndStorage:
    """Happy-path tests for F11 version, storage, and CLI integration."""

    def test_f11_version_is_0_3_0_in_package_and_pyproject(self) -> None:
        import agoraiq

        assert agoraiq.__version__ == "0.3.0"
        repo_root = Path(__file__).resolve().parents[2]
        pyproject = tomllib.loads(
            (repo_root / "pyproject.toml").read_text(encoding="utf-8")
        )
        assert pyproject["project"]["version"] == "0.3.0"

    def test_f11_storage_get_run_artifacts_and_experiment_runs(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        from agoraiq.storage import ProvenanceStorage

        demo = invoke_agora(
            [
                "demo",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "5",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert demo.exit_code == 0, demo.output

        storage = ProvenanceStorage(db_path=db_path)
        runs = storage.list_runs(limit=5)
        assert len(runs) >= 1
        artifacts = storage.get_run_artifacts(runs[0].run_id)
        assert isinstance(artifacts, dict)
        assert artifacts["run_id"] == runs[0].run_id
        assert isinstance(artifacts.get("irr"), dict)
        assert isinstance(artifacts.get("simulation"), dict)

        storage.record_experiment(
            experiment_id="exp_eval_1",
            kind="evaluation",
            target_directory=str(workspace_dir),
            summary={"macro_f1": 0.75},
        )
        storage.record_experiment(
            experiment_id="exp_abl_1",
            kind="ablation",
            target_directory=str(workspace_dir),
            summary={"total_runs": 4},
        )
        all_exps = storage.list_experiments()
        assert len(all_exps) >= 2

    def test_f11_cli_run_accepts_v030_flags(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        res = invoke_agora(
            [
                "run",
                "Municipal AI governance study",
                "--dataset",
                "municipal_ai_hearings",
                "--dir",
                str(workspace_dir),
                "--dynamics",
                "friedkin_johnsen",
                "--intervention",
                "bridge_tie_injection",
                "--ticks",
                "6",
                "--seed",
                "42",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert res.exit_code == 0, res.output
        out_dir = workspace_dir / "agoraiq_output"
        assert (out_dir / "sanitized_corpus.jsonl").exists()
        assert (out_dir / "simulation_results.json").exists()
        assert (out_dir / "explorer.html").exists()

    def test_f11_cli_code_supports_custom_codebook_and_inductive(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        from agoraiq.datasets import materialize_dataset

        ds_custom = workspace_dir / "custom_run"
        materialize_dataset("municipal_ai_hearings", ds_custom)
        cb_path = write_custom_codebook_json(workspace_dir / "my_cb.json")

        r_custom = invoke_agora(
            [
                "code",
                "--dir",
                str(ds_custom),
                "--codebook",
                str(cb_path),
                "--offline",
            ],
            db_path=db_path,
        )
        assert r_custom.exit_code == 0, r_custom.output
        assert (ds_custom / "agoraiq_output" / "irr_report.json").exists()

        ds_ind = workspace_dir / "inductive_run"
        materialize_dataset("climate_grid_forum", ds_ind)
        r_ind = invoke_agora(
            ["code", "--dir", str(ds_ind), "--inductive", "--offline"],
            db_path=db_path,
        )
        assert r_ind.exit_code == 0, r_ind.output
        assert (ds_ind / "agoraiq_output" / "irr_report.json").exists()

    def test_f11_cli_history_and_report_after_demo_run(
        self, workspace_dir: Path, db_path: Path
    ) -> None:
        demo = invoke_agora(
            [
                "demo",
                "--dir",
                str(workspace_dir),
                "--ticks",
                "5",
                "--yes",
                "--offline",
            ],
            db_path=db_path,
        )
        assert demo.exit_code == 0, demo.output

        hist = invoke_agora(["history", "--limit", "5"], db_path=db_path)
        assert hist.exit_code == 0, hist.output

        rep = invoke_agora(
            ["report", "--dir", str(workspace_dir)], db_path=db_path
        )
        assert rep.exit_code == 0, rep.output
        out_dir = workspace_dir / "agoraiq_output"
        assert (out_dir / "explorer.html").exists()
        assert (out_dir / "explorer_1.html").exists()
