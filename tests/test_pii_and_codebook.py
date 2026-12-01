"""Tests for PII redaction and dual-pass qualitative coding."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from agoraiq.cli import app as cli_app
from agoraiq.codebook import (
    compute_cohens_kappa,
    default_css_codebook,
    run_dual_pass_coding,
)
from agoraiq.models import Codebook, CodeDefinition
from agoraiq.pii import (
    IngestOptions,
    ingest_and_redact_corpus,
    redact_pii_text,
    sanitize_markup_noise,
)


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


def test_structured_csv_ingestion_redacts_pii_and_preserves_metadata(
    tmp_path: Path,
) -> None:
    """Structured CSV expands rows, redacts PII in text/speaker/metadata."""
    csv_path = tmp_path / "hearings.csv"
    raw_csv = (
        "\ufeffdoc_id,Utterance,speaker,group,timestamp,gold_codes,"
        "metadata,district\n"
        'row_a,"Public oversight and transparent audits build trust. '
        'Contact alice@city.gov or 415-555-0199.",@speaker_alice,'
        'city_council,2025-03-01T10:00:00Z,"INST_TRUST; CIVIC_DELIBERATION",'
        '\'{"note": "reach bob@city.gov"}\',District 2\n'
        'row_a,"Workers fear automation layoffs and wage loss.",'
        'Steward Lee,labor_union,2025-03-01T10:05:00Z,'
        '"[""ECON_PRECARITY""]",plain_meta,District 4\n'
        ',   ,Nobody,none,2025-03-01T10:10:00Z,,,\n'
        ',"Citizen assemblies strengthen democratic dialogue.",'
        'Resident Kim,resident,2025-03-01T10:15:00Z,'
        '"CIVIC_DELIBERATION, COLLECTIVE_EQUITY",,District 1\n'
    )
    # Use valid JSON in metadata column for first row
    raw_csv = raw_csv.replace(
        '\'{"note": "reach bob@city.gov"}\'',
        '"{""note"": ""reach bob@city.gov""}"',
    )
    csv_path.write_text(raw_csv, encoding="utf-8")

    # Subdirectory agoraiq_output/ must be ignored by scanner
    out_sub = tmp_path / "agoraiq_output"
    out_sub.mkdir()
    (out_sub / "ignored.jsonl").write_text(
        json.dumps({"text": "should be ignored"}) + "\n", encoding="utf-8"
    )

    result = ingest_and_redact_corpus(tmp_path, structured=True)
    assert result["document_count"] == 3
    assert result["total_redactions"] >= 4
    records = result["records"]

    # First row: PII redacted across sanitized_text, speaker, and metadata
    r0 = records[0]
    assert r0["doc_id"] == "row_a"
    assert "[REDACTED_EMAIL]" in r0["sanitized_text"]
    assert "[REDACTED_PHONE]" in r0["sanitized_text"]
    assert r0["speaker"] == "[REDACTED_HANDLE]"
    assert r0["group"] == "city_council"
    assert r0["timestamp"] == "2025-03-01T10:00:00Z"
    assert r0["gold_codes"] == ["INST_TRUST", "CIVIC_DELIBERATION"]
    assert r0["metadata"]["note"] == "reach [REDACTED_EMAIL]"
    assert r0["metadata"]["district"] == "District 2"

    # Second row: duplicate doc_id deduplicated to row_a_2
    r1 = records[1]
    assert r1["doc_id"] == "row_a_2"
    assert r1["gold_codes"] == ["ECON_PRECARITY"]
    assert r1["metadata"]["metadata"] == "plain_meta"

    # Fourth CSV line (blank row 3 skipped) gets <stem>_row4 fallback ID
    r2 = records[2]
    assert r2["doc_id"] == "hearings_row4"
    assert r2["gold_codes"] == ["CIVIC_DELIBERATION", "COLLECTIVE_EQUITY"]

    # All rows share source file sha256 and raw file is untouched
    assert r0["sha256"] == r1["sha256"] == r2["sha256"]
    assert csv_path.read_text(encoding="utf-8") == raw_csv


def test_structured_jsonl_ingestion_and_dual_pass_coding_integration(
    tmp_path: Path,
) -> None:
    """Structured JSONL expands rows and flows cleanly into dual-pass coding."""
    jsonl_path = tmp_path / "forum.jsonl"
    rows = [
        {
            "id": "j_01",
            "content": (
                "Transparent governance and independent audits build "
                "institutional trust. Contact dev@example.org."
            ),
            "speaker": "Commissioner @grid_chair",
            "group": "local_official",
            "timestamp": "2025-04-01T09:00:00Z",
            "gold_codes": ["INST_TRUST"],
            "metadata": {"tags": ["ssn 123-45-6789"]},
            "region": "North",
        },
        {
            "body": (
                "Utility monopolies use corporate lobby capture to push "
                "unchecked mandates."
            ),
            "speaker": "Resident A",
            "group": "ratepayer",
            "gold_codes": ["ELITE_SKEPTICISM"],
        },
        {
            "content": "   ",
        },
    ]
    jsonl_path.write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
    )

    result = ingest_and_redact_corpus(tmp_path, structured=True)
    assert result["document_count"] == 2
    recs = result["records"]
    assert recs[0]["doc_id"] == "j_01"
    assert recs[1]["doc_id"] == "forum_row2"
    assert "[REDACTED_EMAIL]" in recs[0]["sanitized_text"]
    assert "[REDACTED_HANDLE]" in recs[0]["speaker"]
    assert recs[0]["metadata"]["tags"] == ["ssn [REDACTED_ID]"]
    assert recs[0]["metadata"]["region"] == "North"

    anns, irr = run_dual_pass_coding(recs, force_offline=True)
    assert len(anns) >= 2
    assert -1.0 <= irr.cohens_kappa <= 1.0
    text_by_id = {r["doc_id"]: r["sanitized_text"] for r in recs}
    for ann in anns:
        span = text_by_id[ann.doc_id][ann.start_char : ann.end_char]
        assert span == ann.quote


def test_structured_ingestion_fallbacks_to_flat_mode(tmp_path: Path) -> None:
    """Flat fallback triggers on structured=False, missing text, bad JSON."""
    # 1. structured=False on valid JSONL
    valid_dir = tmp_path / "valid_jsonl"
    valid_dir.mkdir()
    (valid_dir / "data.jsonl").write_text(
        json.dumps({"text": "Line one"}) + "\n"
        + json.dumps({"text": "Line two"}) + "\n",
        encoding="utf-8",
    )
    flat_res = ingest_and_redact_corpus(valid_dir, structured=False)
    assert flat_res["document_count"] == 1
    assert set(flat_res["records"][0].keys()) == {
        "doc_id",
        "filename",
        "sha256",
        "char_length",
        "redaction_counts",
        "sanitized_text",
        "extract_method",
    }
    assert flat_res["records"][0]["extract_method"] == "plain"

    # 2. CSV without recognized text column + malformed JSONL + JSONL w/o text
    fallback_dir = tmp_path / "fallbacks"
    fallback_dir.mkdir()
    (fallback_dir / "no_text.csv").write_text(
        "col_a,col_b\n1,2\n", encoding="utf-8"
    )
    (fallback_dir / "bad.jsonl").write_text(
        "{not valid json}\n", encoding="utf-8"
    )
    (fallback_dir / "no_text_key.jsonl").write_text(
        json.dumps({"foo": "bar"}) + "\n", encoding="utf-8"
    )
    (fallback_dir / "plain.json").write_text(
        json.dumps({"hello": "world"}), encoding="utf-8"
    )

    fb_res = ingest_and_redact_corpus(fallback_dir, structured=True)
    assert fb_res["document_count"] == 4
    for rec in fb_res["records"]:
        assert "speaker" not in rec
        assert "gold_codes" not in rec


def test_structured_ingestion_redacts_all_fields_and_metadata_keys(
    tmp_path: Path,
) -> None:
    """PII in doc_id, group, timestamp, and metadata keys is redacted."""
    jsonl_path = tmp_path / "pii_everywhere.jsonl"
    row = {
        "doc_id": "user_alice@example.com",
        "text": "Normal utterance.",
        "speaker": "Speaker @spk_handle",
        "group": "Team contact@civic.org (@civic_team)",
        "timestamp": "2026-01-01 555-123-4567",
        "metadata": {
            "owner@domain.com": "val",
            "nested": {"@key_handle": "123-45-6789"},
        },
    }
    jsonl_path.write_text(
        json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8"
    )

    res = ingest_and_redact_corpus(tmp_path, structured=True)
    assert res["document_count"] == 2
    r0, r1 = res["records"]

    assert r0["doc_id"] == "[REDACTED_EMAIL]"
    assert r1["doc_id"] == "[REDACTED_EMAIL]_2"
    assert r0["speaker"] == "Speaker [REDACTED_HANDLE]"
    assert r0["group"] == "Team [REDACTED_EMAIL] ([REDACTED_HANDLE])"
    assert r0["timestamp"] == "2026-01-01 [REDACTED_PHONE]"
    assert r0["metadata"] == {
        "[REDACTED_EMAIL]": "val",
        "nested": {"[REDACTED_HANDLE]": "[REDACTED_ID]"},
    }

    # Ensure zero raw PII leaked anywhere in serialized record
    serialized = json.dumps(r0)
    for raw_pii in (
        "alice@example.com",
        "@spk_handle",
        "contact@civic.org",
        "@civic_team",
        "555-123-4567",
        "owner@domain.com",
        "@key_handle",
        "123-45-6789",
    ):
        assert raw_pii not in serialized

    assert r0["redaction_counts"] == {
        "email": 3,
        "id": 1,
        "phone": 1,
        "handle": 3,
        "name": 0,
    }
    assert res["total_redactions"] == 16


def test_parse_gold_codes_skips_none_and_json_null(tmp_path: Path) -> None:
    """None / JSON null entries in gold_codes are skipped, not 'None'."""
    (tmp_path / "a.jsonl").write_text(
        json.dumps(
            {
                "id": "1",
                "text": "hello",
                "gold_codes": ["FRAME_X", None, "  ", "FRAME_Y"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (tmp_path / "b.csv").write_text(
        'id,text,gold_codes\n2,"world","[null, ""A"", ""  ""]"\n',
        encoding="utf-8",
    )

    res = ingest_and_redact_corpus(tmp_path, structured=True)
    by_id = {r["doc_id"]: r["gold_codes"] for r in res["records"]}
    assert by_id["1"] == ["FRAME_X", "FRAME_Y"]
    assert by_id["2"] == ["A"]


def test_oversized_and_malformed_csv_falls_back_to_flat_redaction(
    tmp_path: Path,
) -> None:
    """Oversized/unclosed-quote CSVs fall back cleanly without csv.Error."""
    oversized_csv = tmp_path / "unclosed_quote.csv"
    raw_oversized = (
        'doc_id,text\nd1,"'
        + ("A" * 140_000)
        + " secret@example.com id_123-45-6789\n"
    )
    oversized_csv.write_text(raw_oversized, encoding="utf-8")

    oversized_header_csv = tmp_path / "oversized_header.csv"
    oversized_header_csv.write_text(
        ("H" * 140_000) + ",text\nd1,Contact ops@civic.org\n",
        encoding="utf-8",
    )

    res = ingest_and_redact_corpus(tmp_path, structured=True)
    assert res["document_count"] == 2
    by_name = {r["filename"]: r for r in res["records"]}

    rec_big = by_name["unclosed_quote.csv"]
    assert "speaker" not in rec_big
    assert "secret@example.com" not in rec_big["sanitized_text"]
    assert "123-45-6789" not in rec_big["sanitized_text"]
    assert "[REDACTED_EMAIL]" in rec_big["sanitized_text"]
    assert "id_[REDACTED_ID]" in rec_big["sanitized_text"]
    assert rec_big["redaction_counts"]["email"] == 1
    assert rec_big["redaction_counts"]["id"] == 1
    assert oversized_csv.read_text(encoding="utf-8") == raw_oversized

    rec_hdr = by_name["oversized_header.csv"]
    assert "speaker" not in rec_hdr
    assert "ops@civic.org" not in rec_hdr["sanitized_text"]
    assert "[REDACTED_EMAIL]" in rec_hdr["sanitized_text"]


def test_underscore_delimited_ssn_redaction_and_alphanumeric_boundaries(
    tmp_path: Path,
) -> None:
    """Underscore-delimited SSNs are redacted; longer tokens are preserved."""
    sanitized, counts = redact_pii_text(
        "id_123-45-6789 and 123-45-6789_suffix and AB123-45-67890"
    )
    assert sanitized == (
        "id_[REDACTED_ID] and [REDACTED_ID]_suffix and AB123-45-67890"
    )
    assert counts["id"] == 2

    (tmp_path / "ids.csv").write_text(
        "doc_id,text,speaker,metadata\n"
        'id_123-45-6789,"Ref AB123-45-67890.",'
        'spk_987-65-4321,"{""tag"": ""meta_111-22-3333_v1""}"\n',
        encoding="utf-8",
    )
    (tmp_path / "ids.jsonl").write_text(
        json.dumps(
            {
                "doc_id": "j_987-65-4321",
                "text": "Token AB123-45-67890 stays intact.",
                "speaker": "user_555-66-7777",
                "metadata": {"ref_222-33-4444": "val_333-44-5555_end"},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    res = ingest_and_redact_corpus(tmp_path, structured=True)
    assert res["document_count"] == 2
    by_file = {r["filename"]: r for r in res["records"]}

    csv_rec = by_file["ids.csv"]
    assert csv_rec["doc_id"] == "id_[REDACTED_ID]"
    assert csv_rec["speaker"] == "spk_[REDACTED_ID]"
    assert csv_rec["metadata"] == {"tag": "meta_[REDACTED_ID]_v1"}
    assert "AB123-45-67890" in csv_rec["sanitized_text"]
    assert csv_rec["redaction_counts"]["id"] == 3

    jsonl_rec = by_file["ids.jsonl"]
    assert jsonl_rec["doc_id"] == "j_[REDACTED_ID]"
    assert jsonl_rec["speaker"] == "user_[REDACTED_ID]"
    assert jsonl_rec["metadata"] == {
        "ref_[REDACTED_ID]": "val_[REDACTED_ID]_end"
    }
    assert "AB123-45-67890" in jsonl_rec["sanitized_text"]
    assert jsonl_rec["redaction_counts"]["id"] == 4


def test_sanitize_markup_noise_strips_script_style_tags_and_entities() -> None:
    """sanitize_markup_noise removes markup noise and decodes entities."""
    dirty = (
        "<html><head><style>.x{color:red}</style>"
        "<script>alert('xss')</script></head>"
        "<body><p>Public oversight &amp; audits</p>"
        "<div>  preserve   spacing  </div></body></html>"
    )
    clean = sanitize_markup_noise(dirty)
    assert "<" not in clean
    assert "script" not in clean.lower() or "alert" not in clean
    assert "alert(" not in clean
    assert ".x{color:red}" not in clean
    assert "Public oversight & audits" in clean
    assert "preserve spacing" in clean

    with_seps = (
        "Transparent public oversight\u2028and citizen assemblies"
        "\u2029strengthen institutional trust."
    )
    kept = sanitize_markup_noise(with_seps)
    assert "\u2028" in kept
    assert "\u2029" in kept
    assert "Transparent public oversight" in kept


def test_html_file_ingest_sanitizes_pii_and_preserves_primary_bytes(
    tmp_path: Path,
) -> None:
    """``.html`` ingest strips markup, redacts PII, never mutates primary."""
    corpus_dir = tmp_path / "html_fieldwork"
    corpus_dir.mkdir()
    quote = "Transparent audits restore trust."
    html_body = (
        "<!DOCTYPE html><html><head>"
        "<style>body{font-size:14px}</style>"
        "<script>window.track()</script></head><body>"
        f"<p>Contact alice@example.com.</p>"
        f"<blockquote>{quote}</blockquote>"
        "</body></html>"
    )
    html_path = corpus_dir / "hearing_notes.html"
    html_path.write_text(html_body, encoding="utf-8")
    original_bytes = html_path.read_bytes()

    result = ingest_and_redact_corpus(corpus_dir)
    assert result["document_count"] == 1
    rec = result["records"][0]
    text = rec["sanitized_text"]
    assert "[REDACTED_EMAIL]" in text
    assert "alice@example.com" not in text
    assert quote in text
    assert "<script" not in text.lower()
    assert "window.track" not in text
    assert "font-size" not in text
    start = text.index(quote)
    assert text[start : start + len(quote)] == quote
    assert html_path.read_bytes() == original_bytes


def test_ingest_options_can_disable_html_sanitize(tmp_path: Path) -> None:
    """IngestOptions.sanitize_html=False keeps tags before PII redaction."""
    corpus_dir = tmp_path / "raw_html"
    corpus_dir.mkdir()
    (corpus_dir / "page.htm").write_text(
        "<p>Reach bob@civic.org for notes.</p>",
        encoding="utf-8",
    )
    opts = IngestOptions(sanitize_html=False)
    rec = ingest_and_redact_corpus(corpus_dir, options=opts)["records"][0]
    assert "<p>" in rec["sanitized_text"]
    assert "[REDACTED_EMAIL]" in rec["sanitized_text"]


def test_custom_columns_without_options_fall_back_to_flat(
    tmp_path: Path,
) -> None:
    """Nonstandard CSV/JSONL columns stay flat without IngestOptions."""
    (tmp_path / "comments.csv").write_text(
        "uid,author,cohort,comment\n"
        "u1,Alice,north,Public oversight builds trust.\n",
        encoding="utf-8",
    )
    (tmp_path / "comments.jsonl").write_text(
        json.dumps(
            {
                "uid": "u2",
                "author": "Bob",
                "cohort": "south",
                "comment": "Automation layoffs worry workers.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    result = ingest_and_redact_corpus(tmp_path, structured=True)
    assert result["document_count"] == 2
    for rec in result["records"]:
        assert "speaker" not in rec
        assert "group" not in rec
        assert "comment" in rec["sanitized_text"].lower() or "uid" in rec[
            "sanitized_text"
        ].lower()


def test_custom_column_options_map_structured_csv_and_jsonl(
    tmp_path: Path,
) -> None:
    """IngestOptions column overrides produce structured speaker/group/id."""
    (tmp_path / "comments.csv").write_text(
        "UID,Author,Cohort,Comment\n"
        "u1,Alice,north,Public oversight builds trust.\n"
        "u2,Bob,south,Transparent audits restore trust.\n",
        encoding="utf-8",
    )
    (tmp_path / "comments.jsonl").write_text(
        json.dumps(
            {
                "uid": "j1",
                "author": "Cara",
                "cohort": "east",
                "comment": "Citizen assemblies empower communities.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    opts = IngestOptions(
        text_column="comment",
        speaker_column="author",
        group_column="cohort",
        id_column="uid",
    )
    result = ingest_and_redact_corpus(tmp_path, options=opts)
    assert result["document_count"] == 3
    by_id = {r["doc_id"]: r for r in result["records"]}
    assert by_id["u1"]["speaker"] == "Alice"
    assert by_id["u1"]["group"] == "north"
    assert by_id["u1"]["sanitized_text"] == (
        "Public oversight builds trust."
    )
    assert by_id["u2"]["speaker"] == "Bob"
    assert by_id["u2"]["group"] == "south"
    assert by_id["j1"]["speaker"] == "Cara"
    assert by_id["j1"]["group"] == "east"
    assert "Citizen assemblies" in by_id["j1"]["sanitized_text"]


def test_cli_code_honors_custom_column_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``agora code`` threads --*-column flags into structured ingest."""
    monkeypatch.setenv("AGORAIQ_DB_PATH", str(tmp_path / "cli_cols.db"))
    corpus = tmp_path / "cols_corpus"
    corpus.mkdir()
    (corpus / "comments.csv").write_text(
        "uid,author,cohort,comment\n"
        "u9,Dana,west,Public oversight builds trust.\n",
        encoding="utf-8",
    )
    runner = CliRunner()
    result = runner.invoke(
        cli_app,
        [
            "code",
            "--dir",
            str(corpus),
            "--offline",
            "--text-column",
            "comment",
            "--speaker-column",
            "author",
            "--group-column",
            "cohort",
            "--id-column",
            "uid",
        ],
    )
    assert result.exit_code == 0, result.output
    corpus_out = corpus / "agoraiq_output" / "sanitized_corpus.jsonl"
    assert corpus_out.exists()
    rows = [
        json.loads(line)
        for line in corpus_out.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(rows) == 1
    assert rows[0]["doc_id"] == "u9"
    assert rows[0]["speaker"] == "Dana"
    assert rows[0]["group"] == "west"
    assert rows[0]["sanitized_text"] == "Public oversight builds trust."




def test_pdf_ingest_extracts_text_redacts_pii_and_keeps_bytes(
    tmp_path: Path,
) -> None:
    """PDF ingest uses extractor then PII redact; primary bytes unchanged."""
    import importlib.util
    import shutil

    if importlib.util.find_spec("pypdf") is None:
        pytest.skip("agoraiq[docs] / pypdf not installed")

    fixture = Path(__file__).resolve().parent / "fixtures" / "minimal_text.pdf"
    target = tmp_path / "hearing.pdf"
    shutil.copy(fixture, target)
    # Fixture has no email; assert quote text and immutable primary bytes.
    before = target.read_bytes()
    result = ingest_and_redact_corpus(tmp_path)
    assert before == target.read_bytes()
    assert result["document_count"] == 1
    text = result["records"][0]["sanitized_text"]
    assert "Civic hearing quote" in text
    assert result["records"][0]["sha256"] == hashlib.sha256(before).hexdigest()


def test_docx_ingest_extracts_text_and_keeps_primary_bytes(
    tmp_path: Path,
) -> None:
    """DOCX ingest extracts paragraphs then runs sanitize+redact pipeline."""
    import importlib.util

    if importlib.util.find_spec("docx") is None:
        pytest.skip("agoraiq[docs] / python-docx not installed")

    from docx import Document

    doc = Document()
    doc.add_paragraph(
        "Contact maria.lopez@university.edu about zoning."
    )
    path = tmp_path / "notes.docx"
    doc.save(path)
    before = path.read_bytes()
    result = ingest_and_redact_corpus(tmp_path)
    assert before == path.read_bytes()
    text = result["records"][0]["sanitized_text"]
    assert "maria.lopez@university.edu" not in text
    assert "[REDACTED_EMAIL]" in text
    assert "zoning" in text


def test_pdf_ingest_without_docs_extra_raises_hint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Missing [docs] during PDF ingest surfaces DocsExtraMissingError."""
    from agoraiq import docs_extract
    from agoraiq.docs_extract import DocsExtraMissingError, PdfExtractResult

    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    def _boom(
        _path: Path | str, *, allow_ocr: bool = True
    ) -> PdfExtractResult:
        del allow_ocr
        raise DocsExtraMissingError(
            f"Optional dependency 'pypdf' is required. "
            f"Install with: {docs_extract.DOCS_INSTALL_HINT}"
        )

    monkeypatch.setattr(docs_extract, "extract_pdf_with_meta", _boom)
    with pytest.raises(DocsExtraMissingError) as exc_info:
        ingest_and_redact_corpus(tmp_path)
    assert docs_extract.DOCS_INSTALL_HINT in str(exc_info.value)


def test_scan_person_name_warnings_counts_and_denylists() -> None:
    """Heuristic name scanner counts hits and skips denylisted phrases."""
    from agoraiq.pii import (
        collect_person_name_warnings,
        scan_person_name_warnings,
    )

    text = (
        "Dr. Ada Lovelace spoke while United States policy and "
        "Jordan Lee replied. Mayor Jane Smith and J. Patel attended."
    )
    samples = collect_person_name_warnings(text)
    assert scan_person_name_warnings(text) == len(samples)
    assert scan_person_name_warnings(text) >= 3
    assert scan_person_name_warnings("United States alone") == 0
    assert scan_person_name_warnings("White House briefing") == 0
    joined = " | ".join(samples)
    assert "Dr. Ada Lovelace" in joined
    assert "Jordan Lee" in joined
    assert "Mayor Jane Smith" in joined or "Jane Smith" in joined
    assert "J. Patel" in joined


def test_warn_names_opt_in_adds_irb_warnings_without_rewrite(
    tmp_path: Path,
) -> None:
    """warn_names adds summary counts; sanitized_text stays unchanged."""
    from agoraiq.pii import IngestOptions, write_irb_name_candidates_jsonl

    doc = tmp_path / "hearing.txt"
    body = "Jordan Lee supports zoning. Email keep@example.com stays redacted."
    doc.write_text(body, encoding="utf-8")
    baseline = ingest_and_redact_corpus(tmp_path)
    warned = ingest_and_redact_corpus(
        tmp_path, options=IngestOptions(warn_names=True)
    )
    assert "irb_warnings" not in baseline
    assert warned["irb_warnings"]["person_name_like"] >= 1
    assert "Jordan Lee" in warned["irb_warnings"]["samples"]
    assert warned["irb_warnings"]["by_doc"][0]["doc_id"]
    assert (
        baseline["records"][0]["sanitized_text"]
        == warned["records"][0]["sanitized_text"]
    )
    assert "[REDACTED_EMAIL]" in warned["records"][0]["sanitized_text"]
    cand = write_irb_name_candidates_jsonl(
        tmp_path / "out" / "irb_name_candidates.jsonl",
        warned["irb_warnings"],
    )
    lines = [
        line
        for line in cand.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert lines
    row = json.loads(lines[0])
    assert row["sample"] == "Jordan Lee"
    assert row["doc_id"]


def test_warn_names_scan_overhead_within_budget(tmp_path: Path) -> None:
    """Heuristic name scan should stay under +20% of baseline ingest time."""
    import time

    from agoraiq.pii import IngestOptions

    for i in range(100):
        (tmp_path / f"doc_{i:03d}.txt").write_text(
            f"Speaker Jordan Lee discusses zoning item {i}. "
            "Contact keep@example.com for follow-up.\n",
            encoding="utf-8",
        )
    t0 = time.perf_counter()
    ingest_and_redact_corpus(tmp_path)
    baseline = time.perf_counter() - t0
    t1 = time.perf_counter()
    ingest_and_redact_corpus(
        tmp_path, options=IngestOptions(warn_names=True)
    )
    warned = time.perf_counter() - t1
    # Cold-start noise: allow absolute slack on tiny corpora.
    assert warned <= max(baseline * 1.2, baseline + 0.5)


def test_redact_names_opt_in_rewrites_after_pii(tmp_path: Path) -> None:
    """redact_names replaces name spans; default ingest leaves them intact."""
    from agoraiq.pii import IngestOptions, redact_person_names

    doc = tmp_path / "hearing.txt"
    body = "Jordan Lee supports zoning. Email keep@example.com stays redacted."
    doc.write_text(body, encoding="utf-8")
    baseline = ingest_and_redact_corpus(tmp_path)
    redacted = ingest_and_redact_corpus(
        tmp_path, options=IngestOptions(redact_names=True)
    )
    base_text = baseline["records"][0]["sanitized_text"]
    red_text = redacted["records"][0]["sanitized_text"]
    assert "Jordan Lee" in base_text
    assert "Jordan Lee" not in red_text
    assert "[REDACTED_NAME]" in red_text
    assert "[REDACTED_EMAIL]" in red_text
    assert redacted["redaction_breakdown"]["name"] >= 1
    assert redacted["records"][0]["redaction_counts"]["name"] >= 1
    assert "irb_warnings" not in redacted

    rewritten, hits, samples = redact_person_names(
        "Ms. Jordan Lee and Dr. Sam Park spoke."
    )
    assert hits >= 1
    assert "[REDACTED_NAME]" in rewritten
    assert samples


def test_redact_names_with_warn_preserves_samples(tmp_path: Path) -> None:
    """When both flags are on, warn samples come from pre-redact spans."""
    from agoraiq.pii import IngestOptions

    doc = tmp_path / "hearing.txt"
    doc.write_text(
        "Jordan Lee supports zoning near City Hall.\n",
        encoding="utf-8",
    )
    both = ingest_and_redact_corpus(
        tmp_path,
        options=IngestOptions(warn_names=True, redact_names=True),
    )
    assert "Jordan Lee" not in both["records"][0]["sanitized_text"]
    assert "[REDACTED_NAME]" in both["records"][0]["sanitized_text"]
    assert "Jordan Lee" in both["irb_warnings"]["samples"]
    assert both["irb_warnings"]["person_name_like"] >= 1


def test_ingest_options_maps_redact_names() -> None:
    """Mapping helper accepts redact_names independently of warn_names."""
    from agoraiq.pii import ingest_options_from_mapping

    opts = ingest_options_from_mapping({"redact_names": True})
    assert opts.redact_names is True
    assert opts.warn_names is False
    default = ingest_options_from_mapping({})
    assert default.redact_names is False


def test_name_redaction_span_map_roundtrip_and_offsets() -> None:
    """Span map aligns pre/post offsets and round-trips projections."""
    from agoraiq.pii import (
        project_span_through_name_map,
        redact_person_names_with_map,
    )

    text = "Ms. Jordan Lee endorsed public oversight of AI systems."
    rewritten, hits, samples, span_map = redact_person_names_with_map(text)
    assert hits >= 1
    assert samples
    assert span_map
    assert "[REDACTED_NAME]" in rewritten
    for entry in span_map:
        assert (
            text[entry["original_start"] : entry["original_end"]]
            == entry["original_text"]
        )
        assert (
            rewritten[entry["redacted_start"] : entry["redacted_end"]]
            == entry["placeholder"]
        )
        fwd = project_span_through_name_map(
            entry["original_start"],
            entry["original_end"],
            span_map,
            to_redacted=True,
        )
        assert fwd == (entry["redacted_start"], entry["redacted_end"])
        back = project_span_through_name_map(
            *fwd, span_map, to_redacted=False
        )
        assert back == (entry["original_start"], entry["original_end"])


def test_redact_names_ingest_emits_span_map(tmp_path: Path) -> None:
    """Ingest with redact_names attaches irb_name_span_map payload."""
    from agoraiq.pii import IngestOptions, write_irb_name_span_map_jsonl

    doc = tmp_path / "hearing.txt"
    doc.write_text(
        "Ms. Jordan Lee supports zoning near City Hall.\n",
        encoding="utf-8",
    )
    out = ingest_and_redact_corpus(
        tmp_path, options=IngestOptions(redact_names=True)
    )
    assert "irb_name_span_map" in out
    assert out["irb_name_span_map"]
    entry = out["irb_name_span_map"][0]
    assert entry["doc_id"]
    assert entry["spans"]
    dest = tmp_path / "irb_name_span_map.jsonl"
    write_irb_name_span_map_jsonl(dest, out["irb_name_span_map"])
    lines = [
        line for line in dest.read_text(encoding="utf-8").splitlines() if line
    ]
    assert lines
    row = json.loads(lines[0])
    assert row["placeholder"] == "[REDACTED_NAME]"
    assert "original_text" in row


def test_dual_pass_span_fidelity_under_redact_names() -> None:
    """Offline dual-pass keeps exact spans + κ after name redaction."""
    from agoraiq.codebook import default_css_codebook, run_dual_pass_coding
    from agoraiq.evaluation import compute_span_grounding_fidelity
    from agoraiq.pii import redact_person_names_with_map

    plain = (
        "Ms. Jordan Lee said public oversight and transparent governance "
        "are essential. Citizen assemblies and participatory deliberation "
        "can bridge divides across the city."
    )
    rewritten, _hits, _samples, span_map = redact_person_names_with_map(plain)
    assert "[REDACTED_NAME]" in rewritten
    assert span_map

    records = [{"doc_id": "doc_name", "sanitized_text": rewritten}]
    anns, irr = run_dual_pass_coding(
        records, codebook=default_css_codebook(), force_offline=True
    )
    assert anns
    fidelity = compute_span_grounding_fidelity(records, anns)
    assert fidelity == pytest.approx(1.0)
    assert -1.0 <= irr.cohens_kappa <= 1.0
    # Quotes may include the IRB placeholder when names sat in the span.
    assert any("[REDACTED_NAME]" in ann.quote for ann in anns) or all(
        rewritten[ann.start_char : ann.end_char] == ann.quote for ann in anns
    )


def test_llm_coding_prompt_allows_redacted_name_token() -> None:
    """Live coder prompt teaches [REDACTED_NAME] as a verbatim token."""
    import inspect

    from agoraiq import codebook as codebook_mod

    source = inspect.getsource(codebook_mod._llm_code_document)
    assert "[REDACTED_NAME]" in source
    assert "verbatim" in source.lower()


def test_ingest_records_extract_method_and_ocr_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PDF OCR fallback stamps extract_method and corpus ocr_fallback."""
    from agoraiq import docs_extract
    from agoraiq.docs_extract import PdfExtractResult

    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    (tmp_path / "note.txt").write_text("plain note\n", encoding="utf-8")

    def _fake_pdf(
        _path: Path | str, *, allow_ocr: bool = True
    ) -> PdfExtractResult:
        del allow_ocr
        return PdfExtractResult(
            text="OCR recovered hearing text", used_ocr=True
        )

    monkeypatch.setattr(docs_extract, "extract_pdf_with_meta", _fake_pdf)
    result = ingest_and_redact_corpus(tmp_path)
    by_name = {r["filename"]: r for r in result["records"]}
    assert by_name["scan.pdf"]["extract_method"] == "pdf_ocr"
    assert by_name["note.txt"]["extract_method"] == "plain"
    assert result["ocr_fallback"]["document_count"] == 1
    assert by_name["scan.pdf"]["doc_id"] in result["ocr_fallback"]["doc_ids"]
