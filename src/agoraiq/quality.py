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


def assess_text_quality(
    text: str,
    *,
    extract_method: str = "plain",
    text_layer_chars: int | None = None,
) -> list[dict[str, str]]:
    """Return warn-only quality signals for one document body.

    Never mutates text. Codes are stable strings for ledger / meta aggregation.
    """
    signals: list[dict[str, str]] = []
    stripped = (text or "").strip()
    n = len(stripped)

    if n == 0:
        signals.append(
            {
                "code": "empty_body",
                "detail": "Extracted body is empty",
                "severity": "warn",
            }
        )
    elif n < _NEAR_EMPTY_CHARS:
        signals.append(
            {
                "code": "near_empty",
                "detail": f"Only {n} characters after extract",
                "severity": "warn",
            }
        )

    replacement = stripped.count("\ufffd")
    if replacement >= 3 or (n >= 20 and replacement / n >= 0.02):
        signals.append(
            {
                "code": "replacement_chars",
                "detail": (
                    f"{replacement} U+FFFD replacement character(s); "
                    "possible decode/encoding damage"
                ),
                "severity": "warn",
            }
        )

    mojibake_hits = sum(stripped.count(marker) for marker in _MOJIBAKE_MARKERS)
    if mojibake_hits >= 2:
        signals.append(
            {
                "code": "mojibake",
                "detail": (
                    f"{mojibake_hits} mojibake marker hit(s); "
                    "check source encoding"
                ),
                "severity": "warn",
            }
        )

    if n >= _NEAR_EMPTY_CHARS:
        alpha = sum(1 for ch in stripped if ch.isalpha())
        ratio = alpha / n
        if ratio < 0.35:
            signals.append(
                {
                    "code": "low_alpha_ratio",
                    "detail": (
                        f"Alphabetic ratio {ratio:.2f} (< 0.35); "
                        "body may be garbled or non-prose"
                    ),
                    "severity": "warn",
                }
            )

    method = (extract_method or "plain").strip().lower()
    if method == "pdf_ocr":
        detail = "Indra OCR fallback used"
        if text_layer_chars is not None:
            detail += f" (text layer had {text_layer_chars} char(s))"
        signals.append(
            {
                "code": "ocr_fallback",
                "detail": detail,
                "severity": "info",
            }
        )
    elif (
        method == "pdf_text"
        and text_layer_chars is not None
        and text_layer_chars < _NEAR_EMPTY_CHARS
    ):
        signals.append(
            {
                "code": "short_text_layer",
                "detail": (
                    f"PDF text layer only {text_layer_chars} char(s) "
                    f"(threshold {_NEAR_EMPTY_CHARS}); OCR not applied"
                ),
                "severity": "warn",
            }
        )

    return signals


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
