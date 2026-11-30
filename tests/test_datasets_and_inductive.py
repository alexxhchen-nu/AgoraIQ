"""Tests for built-in CSS datasets, codebook loader, and inductive coding."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from agoraiq.codebook import (
    default_css_codebook,
    discover_inductive_codebook,
    load_codebook,
    run_dual_pass_coding,
)
from agoraiq.datasets import (
    BUILTIN_DATASET_IDS,
    get_builtin_dataset,
    list_builtin_datasets,
    materialize_dataset,
)
from agoraiq.models import Codebook, DatasetSummary
from agoraiq.pii import ingest_and_redact_corpus


def test_list_builtin_datasets_returns_three_cc0_summaries() -> None:
    """list_builtin_datasets returns 3 curated CC0-1.0 DatasetSummary items."""
    summaries = list_builtin_datasets()
    assert len(summaries) == 3
    assert [s.dataset_id for s in summaries] == list(BUILTIN_DATASET_IDS)
    expected_codes = {c.code_id for c in default_css_codebook().codes}

    for summary in summaries:
        assert isinstance(summary, DatasetSummary)
        assert summary.license == "CC0-1.0"
        assert summary.document_count >= 12
        assert summary.has_gold_codes is True
        assert len(summary.groups) >= 3
        assert set(summary.code_ids) == expected_codes


def test_get_builtin_dataset_invariants_and_defensive_copy() -> None:
    """Each built-in corpus has >=12 docs, balanced gold_codes, deep copy."""
    valid_codes = {c.code_id for c in default_css_codebook().codes}

    for dataset_id in BUILTIN_DATASET_IDS:
        records = get_builtin_dataset(dataset_id)
        assert len(records) >= 12

        doc_ids = [r["doc_id"] for r in records]
        assert len(doc_ids) == len(set(doc_ids))

        code_counts: Counter[str] = Counter()
        for rec in records:
            assert rec["text"] == rec["sanitized_text"]
            assert rec["speaker"]
            assert rec["group"]
            assert rec["timestamp"]
            assert isinstance(rec["metadata"], dict)
            assert len(rec["gold_codes"]) >= 1
            for code in rec["gold_codes"]:
                assert code in valid_codes
                code_counts[code] += 1

        # Every default CSS code is represented >= 4 times per dataset
        for code_id in valid_codes:
            assert code_counts[code_id] >= 4

    # Defensive copy check
    first = get_builtin_dataset("municipal_ai_hearings")
    first[0]["text"] = "MUTATED"
    first[0]["gold_codes"].append("FAKE")
    second = get_builtin_dataset("municipal_ai_hearings")
    assert second[0]["text"] != "MUTATED"
    assert "FAKE" not in second[0]["gold_codes"]

    with pytest.raises(ValueError, match="Unknown built-in dataset"):
        get_builtin_dataset("does_not_exist")


def test_materialize_dataset_collision_safe_and_pipeline_roundtrip(
    tmp_path: Path,
) -> None:
    """materialize_dataset is collision-safe and aligns with offline coders."""
    # Invalid dataset raises before touching disk
    with pytest.raises(ValueError, match="Unknown built-in dataset"):
        materialize_dataset("unknown_ds", tmp_path / "never_created")
    assert not (tmp_path / "never_created").exists()

    # Passing a file as target_dir raises NotADirectoryError
    file_path = tmp_path / "not_a_dir.txt"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        materialize_dataset("climate_grid_forum", file_path)

    corpus_dir = tmp_path / "corpus"
    out_1 = materialize_dataset("municipal_ai_hearings", corpus_dir)
    assert out_1 == corpus_dir / "municipal_ai_hearings.jsonl"
    assert out_1.exists()

    # Second materialization does not overwrite; creates _1 suffix
    out_2 = materialize_dataset("municipal_ai_hearings", corpus_dir)
    assert out_2 == corpus_dir / "municipal_ai_hearings_1.jsonl"
    assert out_2.exists()
    out_2.unlink()

    # Round-trip through structured ingestion and dual-pass coding
    ingested = ingest_and_redact_corpus(corpus_dir, structured=True)
    assert ingested["document_count"] == 14
    anns, irr = run_dual_pass_coding(ingested["records"], force_offline=True)
    assert irr.cohens_kappa >= 0.85

    coder_a_by_doc: dict[str, set[str]] = {}
    for ann in anns:
        if ann.coder_id == "coder_a":
            coder_a_by_doc.setdefault(ann.doc_id, set()).add(ann.code_id)

    exact_matches = sum(
        1
        for rec in ingested["records"]
        if coder_a_by_doc.get(rec["doc_id"], set()) == set(rec["gold_codes"])
    )
    assert exact_matches == len(ingested["records"])


def test_load_codebook_valid_and_error_cases(tmp_path: Path) -> None:
    """load_codebook validates JSON files and rejects invalid inputs."""
    cb_file = tmp_path / "custom_codebook.json"
    cb_payload = {
        "name": "Custom Civic Codebook",
        "domain": "Local Policy",
        "codes": [
            {
                "code_id": "TRANSIT_ACCESS",
                "label": "Transit Access",
                "description": "Public transit accessibility.",
                "keywords": ["transit", "bus", "rail"],
                "polarity_weight": 0.4,
            }
        ],
    }
    cb_file.write_text(json.dumps(cb_payload), encoding="utf-8")
    loaded = load_codebook(cb_file)
    assert isinstance(loaded, Codebook)
    assert loaded.name == "Custom Civic Codebook"
    assert loaded.codes[0].code_id == "TRANSIT_ACCESS"

    with pytest.raises(FileNotFoundError):
        load_codebook(tmp_path / "missing.json")

    with pytest.raises(ValueError, match="directory"):
        load_codebook(tmp_path)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        load_codebook(bad_json)

    list_json = tmp_path / "list.json"
    list_json.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON must be an object"):
        load_codebook(list_json)

    dup_json = tmp_path / "dup.json"
    dup_json.write_text(
        json.dumps(
            {
                "name": "Dup",
                "domain": "Test",
                "codes": [
                    {
                        "code_id": "A",
                        "label": "A",
                        "description": "A",
                        "keywords": ["a"],
                    },
                    {
                        "code_id": "A",
                        "label": "A2",
                        "description": "A2",
                        "keywords": ["b"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="Duplicate code_id"):
        load_codebook(dup_json)


def test_discover_inductive_codebook_offline_determinism_and_coding() -> None:
    """Offline inductive discovery is deterministic and usable for coding."""
    records = get_builtin_dataset("climate_grid_forum")
    cb_1 = discover_inductive_codebook(
        records, max_codes=5, force_offline=True
    )
    cb_2 = discover_inductive_codebook(
        records, max_codes=5, force_offline=True
    )
    assert cb_1.model_dump() == cb_2.model_dump()
    assert 3 <= len(cb_1.codes) <= 5

    snake_re = re.compile(r"^[a-z][a-z0-9_]*$")
    for code in cb_1.codes:
        assert snake_re.match(code.code_id)
        assert len(code.keywords) >= 1
        assert -1.0 <= code.polarity_weight <= 1.0

    # Directly usable by run_dual_pass_coding with exact character spans
    anns, irr = run_dual_pass_coding(records, codebook=cb_1, force_offline=True)
    assert len(anns) > 0
    assert -1.0 <= irr.cohens_kappa <= 1.0
    text_by_id = {r["doc_id"]: r["sanitized_text"] for r in records}
    for ann in anns:
        span = text_by_id[ann.doc_id][ann.start_char : ann.end_char]
        assert span == ann.quote


def test_discover_inductive_codebook_edge_cases() -> None:
    """Inductive discovery validates inputs and degrades on tiny corpora."""
    with pytest.raises(ValueError, match="max_codes"):
        discover_inductive_codebook(
            [{"sanitized_text": "hello world"}], max_codes=0, force_offline=True
        )

    with pytest.raises(ValueError, match="empty corpus"):
        discover_inductive_codebook([], force_offline=True)

    with pytest.raises(ValueError, match="no lexical tokens"):
        discover_inductive_codebook(
            [{"sanitized_text": "12345 !!! ---"}], force_offline=True
        )

    # Tiny 1-doc corpus with short words degrades cleanly
    tiny_cb = discover_inductive_codebook(
        [{"text": "solar microgrid battery"}],
        max_codes=2,
        force_offline=True,
    )
    assert 1 <= len(tiny_cb.codes) <= 2

    # Stopword-only corpus falls back to 2-char alphabetic tokens
    stop_cb = discover_inductive_codebook(
        [{"sanitized_text": "we do go to it"}],
        max_codes=2,
        force_offline=True,
    )
    assert len(stop_cb.codes) >= 1


def test_discover_inductive_codebook_live_llm_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live LLM inductive discovery normalizes IDs and falls back on error."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-key")
    records = get_builtin_dataset("civic_housing_survey")

    llm_payload = {
        "name": "LLM Housing Themes",
        "domain": "Housing & Zoning",
        "codes": [
            {
                "code_id": "123 Rent-Burden!",
                "label": "Rent Burden",
                "description": "Housing affordability pressure.",
                "keywords": ["wages", "rent", "workers"],
                "polarity_weight": -0.7,
            },
            {
                "code_id": "Civic Voices",
                "label": "Civic Voices",
                "description": "Neighborhood participatory planning.",
                "keywords": ["assemblies", "dialogue", "citizens"],
                "polarity_weight": 0.65,
            },
            {
                "code_id": "Civic Voices",
                "label": "Duplicate Normalized",
                "description": "Should be deduplicated.",
                "keywords": ["zoning", "audits"],
                "polarity_weight": 1.8,
            },
            {
                "code_id": "empty_kw",
                "label": "Ignored",
                "description": "No keywords",
                "keywords": [],
                "polarity_weight": 0.0,
            },
        ],
    }
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(llm_payload)
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch("agoraiq.codebook.litellm.completion", return_value=mock_resp):
        cb = discover_inductive_codebook(
            records, max_codes=4, force_offline=False
        )
        assert cb.name == "LLM Housing Themes"
        assert [c.code_id for c in cb.codes] == [
            "theme_123_rent_burden",
            "civic_voices",
            "civic_voices_2",
        ]
        assert cb.codes[2].polarity_weight == 1.0

    # Fallback to offline when LiteLLM raises an exception
    with patch(
        "agoraiq.codebook.litellm.completion",
        side_effect=RuntimeError("LLM unavailable"),
    ):
        cb_fb = discover_inductive_codebook(
            records, max_codes=4, force_offline=False
        )
        assert 3 <= len(cb_fb.codes) <= 4
        assert cb_fb.name == "Inductively Discovered Codebook"


def test_discover_inductive_strips_pii_placeholders_and_no_raw_fallback(
) -> None:
    """Offline inductive strips [REDACTED_*] and honors empty sanitized_text."""
    # Placeholder-only corpus raises ValueError
    with pytest.raises(ValueError, match="no lexical tokens"):
        discover_inductive_codebook(
            [
                {
                    "doc_id": "d1",
                    "sanitized_text": "[REDACTED_EMAIL] [REDACTED_PHONE]",
                },
                {
                    "doc_id": "d2",
                    "sanitized_text": "[REDACTED_ID] [REDACTED_HANDLE]",
                },
            ],
            force_offline=True,
        )

    # Placeholder + 2-char words must never emit redacted/email tokens
    cb = discover_inductive_codebook(
        [{"doc_id": "d1", "sanitized_text": "[REDACTED_EMAIL] ok go"}],
        max_codes=3,
        force_offline=True,
    )
    all_kw = {kw for code in cb.codes for kw in code.keywords}
    assert "redacted" not in all_kw
    assert "email" not in all_kw
    assert all_kw <= {"ok", "go"}

    # Explicit empty sanitized_text must never fall back to raw text
    with pytest.raises(ValueError, match="empty corpus"):
        discover_inductive_codebook(
            [
                {
                    "doc_id": "d1",
                    "sanitized_text": "",
                    "text": "Contact alice@example.com about housing.",
                }
            ],
            max_codes=3,
            force_offline=True,
        )


def test_discover_inductive_llm_sanitizes_null_whitespace_and_nan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM inductive discovery filters null keywords, blank text, and NaN."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-key")
    records = get_builtin_dataset("civic_housing_survey")

    llm_payload = {
        "name": "Sanitized LLM Codes",
        "domain": "Civic Policy",
        "codes": [
            {
                "code_id": "only_null",
                "label": "Only Null",
                "description": "Should be dropped.",
                "keywords": [None, "   ", {"nested": 1}, True],
                "polarity_weight": 0.0,
            },
            {
                "code_id": "k1",
                "label": "   ",
                "description": "   ",
                "keywords": [None, "audit", "  "],
                "polarity_weight": "nan",
            },
            {
                "code_id": "k2",
                "label": "Inf Polarity",
                "description": "Positive infinity check.",
                "keywords": ["zoning"],
                "polarity_weight": "inf",
            },
            {
                "code_id": "k3",
                "label": "Neg Inf Polarity",
                "description": "Negative infinity check.",
                "keywords": ["transit"],
                "polarity_weight": "-inf",
            },
        ],
    }
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(llm_payload)
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch("agoraiq.codebook.litellm.completion", return_value=mock_resp):
        cb = discover_inductive_codebook(
            records, max_codes=4, force_offline=False
        )

    assert [c.code_id for c in cb.codes] == ["k1", "k2", "k3"]
    assert cb.codes[0].keywords == ["audit"]
    assert cb.codes[0].label == "K1"
    assert cb.codes[0].description == "K1"
    assert cb.codes[0].polarity_weight == 0.0
    assert cb.codes[1].polarity_weight == 0.0
    assert cb.codes[2].polarity_weight == 0.0

