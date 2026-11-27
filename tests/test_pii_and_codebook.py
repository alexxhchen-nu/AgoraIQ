"""Tests for PII redaction and dual-pass qualitative coding."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from agoraiq.codebook import (
    compute_cohens_kappa,
    default_css_codebook,
    run_dual_pass_coding,
)
from agoraiq.models import Codebook, CodeDefinition
from agoraiq.pii import ingest_and_redact_corpus, redact_pii_text


def test_redact_pii_text_masks_emails_phones_ids_and_handles() -> None:
    """redact_pii_text masks sensitive patterns and counts replacements."""
    raw = (
        "Contact Maria at maria.lopez@university.edu or (415) 555-0199. "
        "Participant SSN 123-45-6789 posted as @civic_maria."
    )
    sanitized, counts = redact_pii_text(raw)
    assert "[REDACTED_EMAIL]" in sanitized
    assert "[REDACTED_PHONE]" in sanitized
    assert "[REDACTED_ID]" in sanitized
    assert "[REDACTED_HANDLE]" in sanitized
    assert "maria.lopez@university.edu" not in sanitized
    assert "123-45-6789" not in sanitized
    assert counts["email"] == 1
    assert counts["phone"] == 1
    assert counts["id"] == 1
    assert counts["handle"] == 1


def test_ingest_and_redact_corpus_non_destructive_and_error_cases(
    tmp_path: Path,
) -> None:
    """ingest_and_redact_corpus preserves raw files and validates paths."""
    missing = tmp_path / "does_not_exist"
    with pytest.raises(FileNotFoundError):
        ingest_and_redact_corpus(missing)

    single_file = tmp_path / "single.txt"
    single_file.write_text("hello", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        ingest_and_redact_corpus(single_file)

    empty_dir = tmp_path / "empty_corpus"
    empty_dir.mkdir()
    with pytest.raises(ValueError, match="No supported text documents"):
        ingest_and_redact_corpus(empty_dir)

    corpus_dir = tmp_path / "fieldwork"
    corpus_dir.mkdir()
    raw_doc = corpus_dir / "interview_01.txt"
    original_text = (
        "Interviewee john@example.org (555-234-5678): Public oversight and "
        "transparent audits build institutional trust."
    )
    raw_doc.write_text(original_text, encoding="utf-8")

    md_doc = corpus_dir / "notes_02.md"
    md_doc.write_text(
        "Workers fear automation layoffs and wage stagnation.",
        encoding="utf-8",
    )

    result = ingest_and_redact_corpus(corpus_dir)
    assert result["document_count"] == 2
    assert result["total_redactions"] >= 2
    records = result["records"]
    assert len(records) == 2
    assert records[0]["sha256"]
    assert "[REDACTED_EMAIL]" in records[0]["sanitized_text"]

    # Anti-goal check: primary raw file on disk is completely untouched
    assert raw_doc.read_text(encoding="utf-8") == original_text


def test_compute_cohens_kappa_standard_and_degenerate_cases() -> None:
    """compute_cohens_kappa handles partial, zero, and degenerate agreement."""
    # Degenerate 1 - p_e == 0 (all 1s or all 0s)
    assert compute_cohens_kappa([1, 1, 1, 1], [1, 1, 1, 1]) == 1.0
    assert compute_cohens_kappa([0, 0, 0, 0], [0, 0, 0, 0]) == 1.0
    assert compute_cohens_kappa([], []) == 1.0

    # Perfect non-degenerate agreement
    assert compute_cohens_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == pytest.approx(
        1.0
    )

    # Partial agreement
    labels_a = [1, 1, 0, 0, 1, 0]
    labels_b = [1, 0, 0, 0, 1, 0]
    kappa = compute_cohens_kappa(labels_a, labels_b)
    assert 0.5 < kappa < 1.0

    with pytest.raises(ValueError, match="equal length"):
        compute_cohens_kappa([1, 0], [1])


def test_run_dual_pass_coding_offline_exact_spans_and_reproducibility() -> None:
    """Offline dual-pass coder emits exact char offsets and stable IRR."""
    corpus_records: list[dict[str, Any]] = [
        {
            "doc_id": "doc_01",
            "sanitized_text": (
                "Public oversight and transparent governance are essential to "
                "restore institutional trust in AI systems. However, citizen "
                "assemblies and participatory deliberation can bridge divides."
            ),
        },
        {
            "doc_id": "doc_02",
            "sanitized_text": (
                "Factory workers face severe automation layoffs, job loss, and "
                "economic precarity while corporate monopolies capture profits."
            ),
        },
        {
            "doc_id": "doc_03",
            "sanitized_text": (
                "Unrelated short note with no matching keywords at all."
            ),
        },
    ]

    cb = default_css_codebook()
    assert len(cb.codes) >= 5

    ann_1, irr_1 = run_dual_pass_coding(
        corpus_records, codebook=cb, force_offline=True
    )
    ann_2, irr_2 = run_dual_pass_coding(
        corpus_records, codebook=cb, force_offline=True
    )

    assert len(ann_1) > 0
    assert irr_1.cohens_kappa == irr_2.cohens_kappa
    assert [a.model_dump() for a in ann_1] == [a.model_dump() for a in ann_2]
    assert -1.0 <= irr_1.cohens_kappa <= 1.0
    assert 0.0 <= irr_1.percent_agreement <= 1.0

    text_by_id = {r["doc_id"]: r["sanitized_text"] for r in corpus_records}
    for ann in ann_1:
        source_text = text_by_id[ann.doc_id]
        extracted = source_text[ann.start_char : ann.end_char]
        assert extracted == ann.quote


def test_run_dual_pass_coding_live_llm_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When an API key is present, live LiteLLM runs or falls back cleanly."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-key")
    records = [
        {
            "doc_id": "doc_live",
            "sanitized_text": (
                "Transparent public oversight builds institutional trust."
            ),
        }
    ]
    cb = Codebook(
        name="Mini",
        domain="Test",
        codes=[
            CodeDefinition(
                code_id="INST_TRUST",
                label="Institutional Trust",
                description="Trust in public oversight",
                keywords=["oversight", "trust"],
                polarity_weight=0.6,
            )
        ],
    )

    llm_payload = {
        "annotations": [
            {
                "code_id": "INST_TRUST",
                "quote": (
                    "Transparent public oversight builds institutional trust."
                ),
                "stance": 0.75,
                "confidence": 0.92,
                "rationale": "Explicit trust statement.",
            }
        ]
    }
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(llm_payload)
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch("agoraiq.codebook.litellm.completion", return_value=mock_resp):
        anns, irr = run_dual_pass_coding(
            records, codebook=cb, force_offline=False
        )
        assert len(anns) == 2
        assert irr.cohens_kappa == 1.0

    # Fallback to deterministic offline coder if LiteLLM raises an error
    with patch(
        "agoraiq.codebook.litellm.completion",
        side_effect=RuntimeError("API unreachable"),
    ):
        anns_fb, irr_fb = run_dual_pass_coding(
            records, codebook=cb, force_offline=False
        )
        assert len(anns_fb) >= 1
        assert -1.0 <= irr_fb.cohens_kappa <= 1.0
