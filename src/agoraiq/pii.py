"""Non-destructive PII redaction and fieldwork corpus ingestion."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_ID_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}\b"
)
_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9._%+-])@[A-Za-z0-9_]{3,30}\b")

_SUPPORTED_SUFFIXES = {".txt", ".md", ".csv", ".json", ".jsonl"}


def redact_pii_text(text: str) -> tuple[str, dict[str, int]]:
    """Mask emails, IDs, phone numbers, and social handles in text."""
    counts = {"email": 0, "id": 0, "phone": 0, "handle": 0}

    sanitized, counts["email"] = _EMAIL_RE.subn("[REDACTED_EMAIL]", text)
    sanitized, counts["id"] = _ID_RE.subn("[REDACTED_ID]", sanitized)
    sanitized, counts["phone"] = _PHONE_RE.subn("[REDACTED_PHONE]", sanitized)
    sanitized, counts["handle"] = _HANDLE_RE.subn(
        "[REDACTED_HANDLE]", sanitized
    )
    return sanitized, counts


def ingest_and_redact_corpus(target_dir: Path | str) -> dict[str, Any]:
    """Read supported fieldwork files and return sanitized copies with hashes.

    Primary raw files on disk are strictly read-only and never modified.
    """
    corpus_path = Path(target_dir).expanduser().resolve()
    if not corpus_path.exists():
        msg = f"Target corpus directory does not exist: {corpus_path}"
        raise FileNotFoundError(msg)
    if not corpus_path.is_dir():
        msg = f"Target path is a file, not a directory: {corpus_path}"
        raise NotADirectoryError(msg)

    candidate_files = sorted(
        p
        for p in corpus_path.iterdir()
        if p.is_file()
        and not p.name.startswith(".")
        and p.suffix.lower() in _SUPPORTED_SUFFIXES
    )
    if not candidate_files:
        msg = f"No supported text documents found in {corpus_path}"
        raise ValueError(msg)

    records: list[dict[str, Any]] = []
    aggregate_counts = {"email": 0, "id": 0, "phone": 0, "handle": 0}

    for file_path in candidate_files:
        raw_bytes = file_path.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        raw_text = raw_bytes.decode("utf-8", errors="replace")
        sanitized_text, counts = redact_pii_text(raw_text)
        for key, value in counts.items():
            aggregate_counts[key] += value
        records.append(
            {
                "doc_id": file_path.stem,
                "filename": file_path.name,
                "sha256": sha256_hex,
                "char_length": len(sanitized_text),
                "redaction_counts": counts,
                "sanitized_text": sanitized_text,
            }
        )

    total_redactions = sum(aggregate_counts.values())
    return {
        "target_directory": str(corpus_path),
        "document_count": len(records),
        "total_redactions": total_redactions,
        "redaction_breakdown": aggregate_counts,
        "records": records,
    }
