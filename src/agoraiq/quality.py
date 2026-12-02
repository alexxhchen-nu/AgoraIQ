"""Warn-only corpus quality heuristics for dirty fieldwork ingest."""

from __future__ import annotations

from collections import Counter
from typing import Any

# Align with docs_extract._TEXT_LAYER_MIN_CHARS (near-empty / OCR trigger).
_NEAR_EMPTY_CHARS = 40

# Common UTF-8-as-Latin-1 mojibake fragments (warn-only; never rewritten).
_MOJIBAKE_MARKERS: tuple[str, ...] = (
    "Ã¡",
    "Ã©",
    "Ã­",
    "Ã³",
    "Ãº",
    "Ã±",
    "Ã¼",
    "Ã¶",
    "Ã¤",
    "Â ",
    "â€™",
    "â€œ",
    "â€",
    "â€”",
    "Ã¢",
)


def _make_signal(
    code: str, detail: str, severity: str = "warn"
) -> dict[str, str]:
    """Construct a single warn-only quality signal dictionary."""
    return {"code": code, "detail": detail, "severity": severity}


def _check_body_length_signal(length: int) -> dict[str, str] | None:
    """Flag empty or near-empty extracted document bodies."""
    if length == 0:
        return _make_signal("empty_body", "Extracted body is empty")
    if length < _NEAR_EMPTY_CHARS:
        return _make_signal(
            "near_empty", f"Only {length} characters after extract"
        )
    return None


def _check_replacement_chars_signal(
    stripped: str, length: int
) -> dict[str, str] | None:
    """Flag excessive U+FFFD replacement characters indicating decode damage."""
    replacement = stripped.count("\ufffd")
    if replacement >= 3 or (length >= 20 and replacement / length >= 0.02):
        return _make_signal(
            "replacement_chars",
            (
                f"{replacement} U+FFFD replacement character(s); "
                "possible decode/encoding damage"
            ),
        )
    return None


def _check_mojibake_signal(stripped: str) -> dict[str, str] | None:
    """Flag repeated UTF-8-as-Latin-1 mojibake markers."""
    mojibake_hits = sum(stripped.count(marker) for marker in _MOJIBAKE_MARKERS)
    if mojibake_hits >= 2:
        return _make_signal(
            "mojibake",
            f"{mojibake_hits} mojibake marker hit(s); check source encoding",
        )
    return None


def _check_low_alpha_signal(
    stripped: str, length: int
) -> dict[str, str] | None:
    """Flag non-short bodies with a low proportion of alphabetic characters."""
    if length < _NEAR_EMPTY_CHARS:
        return None
    alpha = sum(1 for ch in stripped if ch.isalpha())
    ratio = alpha / length
    if ratio < 0.35:
        return _make_signal(
            "low_alpha_ratio",
            (
                f"Alphabetic ratio {ratio:.2f} (< 0.35); "
                "body may be garbled or non-prose"
            ),
        )
    return None


def _check_extract_method_signal(
    extract_method: str, text_layer_chars: int | None
) -> dict[str, str] | None:
    """Flag PDF OCR fallback usage or short un-OCRed PDF text layers."""
    method = (extract_method or "plain").strip().lower()
    if method == "pdf_ocr":
        detail = "Indra OCR fallback used"
        if text_layer_chars is not None:
            detail += f" (text layer had {text_layer_chars} char(s))"
        return _make_signal("ocr_fallback", detail, severity="info")
    if (
        method == "pdf_text"
        and text_layer_chars is not None
        and text_layer_chars < _NEAR_EMPTY_CHARS
    ):
        return _make_signal(
            "short_text_layer",
            (
                f"PDF text layer only {text_layer_chars} char(s) "
                f"(threshold {_NEAR_EMPTY_CHARS}); OCR not applied"
            ),
        )
    return None


def assess_text_quality(
    text: str,
    *,
    extract_method: str = "plain",
    text_layer_chars: int | None = None,
) -> list[dict[str, str]]:
    """Return warn-only quality signals for one document body.

    Never mutates text. Codes are stable strings for ledger / meta aggregation.
    """
    stripped = (text or "").strip()
    n = len(stripped)
    candidates = (
        _check_body_length_signal(n),
        _check_replacement_chars_signal(stripped, n),
        _check_mojibake_signal(stripped),
        _check_low_alpha_signal(stripped, n),
        _check_extract_method_signal(extract_method, text_layer_chars),
    )
    return [sig for sig in candidates if sig is not None]


def aggregate_corpus_quality(
    by_doc: list[dict[str, Any]],
) -> dict[str, Any]:
    """Roll up per-doc signal lists into a corpus-level summary."""
    code_counts: Counter[str] = Counter()
    warn_docs = 0
    for entry in by_doc:
        signals = entry.get("signals") or []
        if not signals:
            continue
        warn_docs += 1
        for signal in signals:
            if isinstance(signal, dict) and signal.get("code"):
                code_counts[str(signal["code"])] += 1
    return {
        "document_count_flagged": warn_docs,
        "by_code": dict(sorted(code_counts.items())),
        "by_doc": by_doc,
    }
