"""Tests for dirty-corpus quality heuristics (theme C)."""

from __future__ import annotations

from pathlib import Path

from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.quality import (
    aggregate_corpus_quality,
    assess_text_quality,
)


def test_assess_empty_and_near_empty() -> None:
    """Empty / short bodies emit warn codes."""
    empty = assess_text_quality("")
    assert any(s["code"] == "empty_body" for s in empty)
    near = assess_text_quality("short")
    assert any(s["code"] == "near_empty" for s in near)


def test_assess_mojibake_and_replacement_chars() -> None:
    """Mojibake markers and U+FFFD trigger warn-only signals."""
    mojibake = assess_text_quality(
        "The cafÃ© vote was â€™yesâ€™ after review by staff. " * 2
    )
    assert any(s["code"] == "mojibake" for s in mojibake)
    damaged = "x\ufffd" * 20 + " more text here for length padding ok"
    repl = assess_text_quality(damaged)
    assert any(s["code"] == "replacement_chars" for s in repl)


def test_assess_pdf_ocr_and_short_layer_info() -> None:
    """PDF extract_method maps to ocr_fallback / short_text_layer."""
    ocr = assess_text_quality(
        "Recovered hearing text about public oversight of AI systems.",
        extract_method="pdf_ocr",
        text_layer_chars=12,
    )
    assert any(s["code"] == "ocr_fallback" for s in ocr)
    short = assess_text_quality(
        "Recovered hearing text about public oversight of AI systems.",
        extract_method="pdf_text",
        text_layer_chars=12,
    )
    assert any(s["code"] == "short_text_layer" for s in short)


def test_ingest_emits_corpus_quality(tmp_path: Path) -> None:
    """Ingest attaches quality_signals and corpus_quality for dirty text."""
    clean = tmp_path / "clean.txt"
    clean.write_text(
        "Public oversight and transparent governance restore trust.\n",
        encoding="utf-8",
    )
    dirty = tmp_path / "dirty.txt"
    dirty.write_text(
        "The cafÃ© vote was â€™yesâ€™ after Ã± review. " * 3 + "\n",
        encoding="utf-8",
    )
    empty = tmp_path / "empty.txt"
    empty.write_text("\n", encoding="utf-8")

    out = ingest_and_redact_corpus(tmp_path)
    assert "corpus_quality" in out
    cq = out["corpus_quality"]
    assert cq["document_count_flagged"] >= 1
    assert isinstance(cq["by_code"], dict)
    codes = set(cq["by_code"])
    assert "mojibake" in codes or "empty_body" in codes or "near_empty" in codes

    by_id = {r["doc_id"]: r for r in out["records"]}
    dirty_rec = by_id["dirty"]
    assert dirty_rec.get("quality_signals")
    # Primary files stay untouched.
    assert dirty.read_text(encoding="utf-8").startswith("The caf")


def test_aggregate_corpus_quality_counts() -> None:
    """Aggregator tallies codes and flagged docs."""
    summary = aggregate_corpus_quality(
        [
            {
                "doc_id": "a",
                "signals": [
                    {"code": "mojibake", "detail": "x", "severity": "warn"}
                ],
            },
            {
                "doc_id": "b",
                "signals": [
                    {"code": "empty_body", "detail": "y", "severity": "warn"},
                    {"code": "mojibake", "detail": "z", "severity": "warn"},
                ],
            },
            {"doc_id": "c", "signals": []},
        ]
    )
    assert summary["document_count_flagged"] == 2
    assert summary["by_code"]["mojibake"] == 2
    assert summary["by_code"]["empty_body"] == 1
