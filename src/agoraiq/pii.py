"""Non-destructive PII redaction and fieldwork corpus ingestion."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from agoraiq.quality import (
    aggregate_corpus_quality,
    assess_text_quality,
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_ID_RE = re.compile(r"(?<![A-Za-z0-9])\d{3}-\d{2}-\d{4}(?![A-Za-z0-9])")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}\b"
)
_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9._%+-])@[A-Za-z0-9_]{3,30}\b")

_SUPPORTED_SUFFIXES = {
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".jsonl",
    ".html",
    ".htm",
    ".pdf",
    ".docx",
}
_RICH_DOC_SUFFIXES = {".pdf", ".docx"}
_TEXT_FIELD_CANDIDATES = ("text", "utterance", "content", "body")
_DOC_ID_CANDIDATES = ("doc_id", "id")
_SPEAKER_FIELD_CANDIDATES = ("speaker",)
_GROUP_FIELD_CANDIDATES = ("group",)
_OPTIONAL_FIELDS = frozenset(
    {"speaker", "group", "timestamp", "gold_codes", "metadata"}
)
_SKIP_MARKUP_TAGS = frozenset({"script", "style"})
_BLOCK_MARKUP_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "div",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tr",
        "ul",
    }
)
_MULTI_SPACE_RE = re.compile(r"[ \t\f\v]+")


_HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Mr|Ms|Mrs|Mx|Dr|Prof|Rev|Hon|Rep|Sen|Gov|Mayor|"
    r"Judge|Senator|Congressman|Congresswoman)\.?\s+"
    r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"
)
_INITIAL_NAME_RE = re.compile(r"\b[A-Z]\.\s+[A-Z][a-z]{2,}\b")
_PAIR_NAME_RE = re.compile(r"\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b")
_NAME_DENYLIST = frozenset(
    {
        "united states",
        "united kingdom",
        "new york",
        "new jersey",
        "los angeles",
        "san francisco",
        "san diego",
        "north america",
        "south america",
        "european union",
        "supreme court",
        "city council",
        "school board",
        "public health",
        "climate change",
        "artificial intelligence",
        "machine learning",
        "social media",
        "open source",
        "white house",
        "city hall",
        "community board",
        "housing authority",
    }
)
_IRB_SAMPLE_CAP = 12
_IRB_DOC_SAMPLE_CAP = 5


@dataclass(frozen=True)
class IngestOptions:
    """Frozen knobs for fieldwork corpus ingestion and markup cleanup."""

    structured: bool = True
    text_column: str | None = None
    speaker_column: str | None = None
    group_column: str | None = None
    id_column: str | None = None
    sanitize_html: bool = True
    warn_names: bool = False
    redact_names: bool = False


class _MarkupNoiseStripper(HTMLParser):
    """Collect visible text while dropping tags and script/style blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def _emit_break(self) -> None:
        """Insert a newline so adjacent blocks do not glue tokens."""
        if self._skip_depth == 0:
            self._chunks.append("\n")

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        _ = attrs
        lowered = tag.lower()
        if lowered in _SKIP_MARKUP_TAGS:
            self._skip_depth += 1
            return
        if lowered in _BLOCK_MARKUP_TAGS:
            self._emit_break()

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in _SKIP_MARKUP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if lowered in _BLOCK_MARKUP_TAGS:
            self._emit_break()

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        _ = attrs
        if tag.lower() in _BLOCK_MARKUP_TAGS:
            self._emit_break()

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        """Return concatenated visible text chunks."""
        return "".join(self._chunks)


def sanitize_markup_noise(text: str) -> str:
    """Strip HTML/script noise and decode entities with stdlib only.

    Preserves meaningful newlines for transcript-like content while collapsing
    runs of horizontal whitespace and excessive blank lines.
    """
    stripper = _MarkupNoiseStripper()
    try:
        stripper.feed(text)
        stripper.close()
    except Exception:  # noqa: BLE001 - malformed markup falls back to text
        stripper = _MarkupNoiseStripper()
        stripper.feed(re.sub(r"<[^>]+>", " ", text))
        stripper.close()
    visible = stripper.get_text()

    # Split only on LF/CR so Unicode LS/PS (U+2028/U+2029) survive for
    # downstream JSONL escaping. Avoid str.splitlines()/str.strip().
    normalized = visible.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    blank_run = 0
    for raw_line in normalized.split("\n"):
        collapsed = _MULTI_SPACE_RE.sub(" ", raw_line).strip(" \t\f\v")
        if not collapsed:
            blank_run += 1
            if blank_run <= 1:
                lines.append("")
            continue
        blank_run = 0
        lines.append(collapsed)
    return "\n".join(lines).strip(" \t\f\v\n")


def _extract_rich_document_text(
    file_path: Path, suffix: str
) -> tuple[str, str, int | None]:
    """Extract plain text from optional PDF/DOCX fieldwork files.

    Returns ``(text, extract_method, text_layer_chars)`` where
    ``extract_method`` is one of ``pdf_text``, ``pdf_ocr``, or ``docx``.
    ``text_layer_chars`` is set for PDFs (pre-OCR layer length) else
    ``None``.
    """
    from agoraiq.docs_extract import (
        extract_pdf_with_meta,
        extract_text_from_docx,
    )

    if suffix == ".pdf":
        result = extract_pdf_with_meta(file_path)
        method = "pdf_ocr" if result.used_ocr else "pdf_text"
        return result.text, method, int(result.text_layer_chars)
    if suffix == ".docx":
        return extract_text_from_docx(file_path), "docx", None
    msg = f"Unsupported rich document suffix: {suffix}"
    raise ValueError(msg)


def _prepare_text_body(raw_text: str, options: IngestOptions) -> str:
    """Apply optional markup sanitize before PII redaction."""
    if options.sanitize_html:
        return sanitize_markup_noise(raw_text)
    return raw_text


def collect_person_name_warnings(text: str) -> list[str]:
    """Return ordered unique person-name-like spans (warn-only; no rewrite)."""
    samples: list[str] = []
    seen: set[str] = set()

    def _add(raw: str) -> None:
        cleaned = raw.strip()
        key = cleaned.lower()
        if not cleaned or key in seen or key in _NAME_DENYLIST:
            return
        # Skip shorter spans already covered by a longer honorific sample.
        if any(key in existing.lower() for existing in samples):
            return
        seen.add(key)
        samples.append(cleaned)

    for match in _HONORIFIC_NAME_RE.finditer(text):
        _add(match.group(0))
    for match in _INITIAL_NAME_RE.finditer(text):
        _add(match.group(0))
    for match in _PAIR_NAME_RE.finditer(text):
        phrase = match.group(0)
        if _HONORIFIC_NAME_RE.search(phrase):
            continue
        if _INITIAL_NAME_RE.search(phrase):
            continue
        _add(phrase)
    return samples


def scan_person_name_warnings(text: str) -> int:
    """Count heuristic person-name-like spans (warn-only; never rewrites)."""
    return len(collect_person_name_warnings(text))


def _merge_irb_doc_warning(
    by_doc: list[dict[str, Any]],
    *,
    doc_id: str,
    samples: list[str],
) -> None:
    """Append a capped per-document warning entry when samples exist."""
    if not samples:
        return
    by_doc.append(
        {
            "doc_id": doc_id,
            "count": len(samples),
            "samples": samples[:_IRB_DOC_SAMPLE_CAP],
        }
    )


def _override_candidates(
    override: str | None, defaults: tuple[str, ...]
) -> tuple[str, ...]:
    """Prefer an explicit column override; else keep built-in candidates."""
    if override is None:
        return defaults
    cleaned = override.strip().lower()
    return (cleaned,) if cleaned else defaults


def _resolve_options(
    structured: bool,
    options: IngestOptions | None,
) -> IngestOptions:
    """Map legacy ``structured=`` into ``IngestOptions`` when needed."""
    if options is not None:
        return options
    return IngestOptions(structured=structured)


def ingest_options_from_mapping(
    params: dict[str, Any] | None = None,
    *,
    structured: bool | None = None,
) -> IngestOptions:
    """Build ``IngestOptions`` from CLI/API/step parameter dictionaries."""
    raw = params or {}
    structured_flag = (
        bool(structured)
        if structured is not None
        else bool(raw.get("structured", True))
    )
    sanitize_raw = raw.get("sanitize_html", True)
    warn_raw = raw.get("warn_names", False)
    redact_raw = raw.get("redact_names", False)
    return IngestOptions(
        structured=structured_flag,
        text_column=_clean_optional_str(raw.get("text_column")),
        speaker_column=_clean_optional_str(raw.get("speaker_column")),
        group_column=_clean_optional_str(raw.get("group_column")),
        id_column=_clean_optional_str(raw.get("id_column")),
        sanitize_html=bool(sanitize_raw),
        warn_names=bool(warn_raw),
        redact_names=bool(redact_raw),
    )


def redact_pii_text(text: str) -> tuple[str, dict[str, int]]:
    """Mask emails, IDs, phone numbers, and social handles in text."""
    counts = {"email": 0, "id": 0, "phone": 0, "handle": 0, "name": 0}

    sanitized, counts["email"] = _EMAIL_RE.subn("[REDACTED_EMAIL]", text)
    sanitized, counts["id"] = _ID_RE.subn("[REDACTED_ID]", sanitized)
    sanitized, counts["phone"] = _PHONE_RE.subn("[REDACTED_PHONE]", sanitized)
    sanitized, counts["handle"] = _HANDLE_RE.subn(
        "[REDACTED_HANDLE]", sanitized
    )
    return sanitized, counts


_REDACTED_NAME_TOKEN = "[REDACTED_NAME]"


def _find_nonoverlapping_name_spans(
    text: str, samples: list[str]
) -> list[tuple[int, int, str]]:
    """Greedy longest-first non-overlapping name spans in ``text``."""
    claimed = [False] * len(text)
    spans: list[tuple[int, int, str]] = []
    for sample in sorted(samples, key=len, reverse=True):
        if not sample:
            continue
        start = 0
        while True:
            idx = text.find(sample, start)
            if idx < 0:
                break
            end = idx + len(sample)
            if not any(claimed[idx:end]):
                for pos in range(idx, end):
                    claimed[pos] = True
                spans.append((idx, end, sample))
            start = idx + 1
    spans.sort(key=lambda item: item[0])
    return spans


def redact_person_names_with_map(
    text: str,
) -> tuple[str, int, list[str], list[dict[str, Any]]]:
    """Replace person-name spans and return a pre/post offset map.

    The map lists each replacement with offsets in the pre-name-redact text
    (``original_*``) and the rewritten text (``redacted_*``). Coders should
    ground quotes against the rewritten corpus; the map remaps spans back to
    the pre-redact view for adjudication.
    """
    samples = collect_person_name_warnings(text)
    if not samples:
        return text, 0, [], []
    matches = _find_nonoverlapping_name_spans(text, samples)
    if not matches:
        return text, 0, samples, []

    chunks: list[str] = []
    span_map: list[dict[str, Any]] = []
    cursor = 0
    out_len = 0
    for start, end, sample in matches:
        chunks.append(text[cursor:start])
        out_len += start - cursor
        redacted_start = out_len
        chunks.append(_REDACTED_NAME_TOKEN)
        out_len += len(_REDACTED_NAME_TOKEN)
        span_map.append(
            {
                "original_start": start,
                "original_end": end,
                "original_text": sample,
                "redacted_start": redacted_start,
                "redacted_end": out_len,
                "placeholder": _REDACTED_NAME_TOKEN,
            }
        )
        cursor = end
    chunks.append(text[cursor:])
    rewritten = "".join(chunks)
    return rewritten, len(matches), samples, span_map


def redact_person_names(text: str) -> tuple[str, int, list[str]]:
    """Replace heuristic person-name spans with ``[REDACTED_NAME]``.

    Opt-in only (``IngestOptions.redact_names``). Longer spans are replaced
    first to avoid partial overlaps. Returns rewritten text, replacement
    count, and the unique sample spans that were considered.
    """
    rewritten, replacements, samples, _span_map = redact_person_names_with_map(
        text
    )
    return rewritten, replacements, samples


def project_span_through_name_map(
    start: int,
    end: int,
    span_map: list[dict[str, Any]],
    *,
    to_redacted: bool = True,
) -> tuple[int, int]:
    """Project a half-open char span across a name-redaction map.

    ``to_redacted=True`` maps pre-redact offsets → rewritten offsets;
    ``False`` maps rewritten → pre-redact. Spans that only partially overlap
    a replacement are projected to the full replacement interval.
    """
    if end < start:
        msg = "end must be >= start for span projection"
        raise ValueError(msg)
    if not span_map:
        return start, end

    if to_redacted:
        src_start_key, src_end_key = "original_start", "original_end"
        dst_start_key, dst_end_key = "redacted_start", "redacted_end"
    else:
        src_start_key, src_end_key = "redacted_start", "redacted_end"
        dst_start_key, dst_end_key = "original_start", "original_end"

    def _map_point(pos: int, *, is_end: bool) -> int:
        shift = 0
        for entry in span_map:
            s0 = int(entry[src_start_key])
            s1 = int(entry[src_end_key])
            d0 = int(entry[dst_start_key])
            d1 = int(entry[dst_end_key])
            src_len = s1 - s0
            dst_len = d1 - d0
            if pos < s0:
                return pos + shift
            if pos < s1 or (is_end and pos == s1):
                # Inside (or end-aligned to) a replacement: snap to dst edge.
                if is_end and pos == s1:
                    return d1
                return d0 if not is_end else d1
            if pos == s1 and not is_end:
                return d1
            shift += dst_len - src_len
        return pos + shift

    new_start = _map_point(start, is_end=False)
    new_end = _map_point(end, is_end=True)
    if new_end < new_start:
        new_end = new_start
    return new_start, new_end


def _apply_name_policy(
    text: str, options: IngestOptions, counts: dict[str, int]
) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Optionally warn-scan and/or redact names; return text, samples, map."""
    if options.redact_names:
        rewritten, name_hits, samples, span_map = (
            redact_person_names_with_map(text)
        )
        counts["name"] = counts.get("name", 0) + name_hits
        warn_samples = samples if options.warn_names else []
        return rewritten, warn_samples, span_map
    if options.warn_names:
        return text, collect_person_name_warnings(text), []
    return text, [], []


def _merge_counts(
    target: dict[str, int], addition: dict[str, int]
) -> None:
    """Accumulate per-category PII redaction counts in place."""
    for key, value in addition.items():
        target[key] = target.get(key, 0) + value


def _redact_metadata_value(
    value: Any, counts: dict[str, int]
) -> Any:
    """Recursively redact PII from string keys and values inside metadata."""
    if isinstance(value, str):
        sanitized, sub_counts = redact_pii_text(value)
        _merge_counts(counts, sub_counts)
        return sanitized
    if isinstance(value, dict):
        redacted_dict: dict[Any, Any] = {}
        for k, v in value.items():
            if isinstance(k, str):
                redacted_key, key_counts = redact_pii_text(k)
                _merge_counts(counts, key_counts)
            else:
                redacted_key = k
            redacted_dict[redacted_key] = _redact_metadata_value(v, counts)
        return redacted_dict
    if isinstance(value, list):
        return [_redact_metadata_value(item, counts) for item in value]
    return value


def _clean_code_items(items: list[Any] | tuple[Any, ...]) -> list[str]:
    """Trim non-empty stringified items from a sequence of gold codes."""
    result: list[str] = []
    for item in items:
        if item is None:
            continue
        cleaned = str(item).strip()
        if cleaned:
            result.append(cleaned)
    return result


def _parse_gold_codes_str(raw: str) -> list[str]:
    """Parse gold codes from a JSON array string or semicolon/comma text."""
    stripped = raw.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return _clean_code_items(parsed)
    parts = re.split(r"[;,]", stripped)
    return [part.strip() for part in parts if part.strip()]


def _parse_gold_codes(value: Any) -> list[str]:
    """Normalize gold_codes from list, JSON array string, or delimited text."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return _clean_code_items(value)
    if isinstance(value, str):
        return _parse_gold_codes_str(value)
    scalar = str(value).strip()
    return [scalar] if scalar else []


def _ensure_unique_doc_id(candidate: str, seen: set[str]) -> str:
    """Guarantee a globally unique doc_id across an ingestion batch."""
    if candidate not in seen:
        seen.add(candidate)
        return candidate
    suffix = 2
    while f"{candidate}_{suffix}" in seen:
        suffix += 1
    unique_id = f"{candidate}_{suffix}"
    seen.add(unique_id)
    return unique_id


def _clean_optional_str(value: Any) -> str | None:
    """Return trimmed non-empty string or None."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def _redact_optional_str(
    value: str | None, counts: dict[str, int]
) -> str | None:
    """Redact PII from an optional string field and merge counts."""
    if value is None:
        return None
    sanitized, sub_counts = redact_pii_text(value)
    _merge_counts(counts, sub_counts)
    return sanitized


def _build_structured_record(
    *,
    raw_row_text: str,
    candidate_doc_id: str,
    filename: str,
    sha256_hex: str,
    speaker: str | None,
    group: str | None,
    timestamp: str | None,
    gold_codes: list[str],
    metadata: dict[str, Any],
    seen_doc_ids: set[str],
    options: IngestOptions,
) -> tuple[dict[str, Any], dict[str, int]]:
    """Redact a structured row and construct the canonical record dict."""
    prepared = _prepare_text_body(raw_row_text, options)
    sanitized_text, row_counts = redact_pii_text(prepared)
    sanitized_text, name_samples, name_span_map = _apply_name_policy(
        sanitized_text, options, row_counts
    )
    sanitized_speaker = _redact_optional_str(speaker, row_counts)
    sanitized_group = _redact_optional_str(group, row_counts)
    sanitized_timestamp = _redact_optional_str(timestamp, row_counts)

    sanitized_candidate_id, id_counts = redact_pii_text(candidate_doc_id)
    _merge_counts(row_counts, id_counts)

    sanitized_metadata = _redact_metadata_value(metadata, row_counts)
    sanitized_gold_codes: list[str] = []
    for code in gold_codes:
        clean_code, code_counts = redact_pii_text(code)
        _merge_counts(row_counts, code_counts)
        sanitized_gold_codes.append(clean_code)
    doc_id = _ensure_unique_doc_id(sanitized_candidate_id, seen_doc_ids)

    record: dict[str, Any] = {
        "doc_id": doc_id,
        "filename": filename,
        "sha256": sha256_hex,
        "char_length": len(sanitized_text),
        "redaction_counts": row_counts,
        "sanitized_text": sanitized_text,
        "speaker": sanitized_speaker,
        "group": sanitized_group,
        "timestamp": sanitized_timestamp,
        "metadata": sanitized_metadata,
        "gold_codes": sanitized_gold_codes,
    }
    if name_samples:
        record["_irb_name_samples"] = name_samples
    if name_span_map:
        record["_irb_name_span_map"] = name_span_map
    return record, row_counts


def _pick_mapped_column(
    norm_to_orig: dict[str, str],
    candidates: tuple[str, ...],
) -> str | None:
    """Return the original column name matching the first candidate."""
    for candidate in candidates:
        if candidate in norm_to_orig:
            return norm_to_orig[candidate]
    return None


@dataclass(frozen=True)
class _ColumnCandidates:
    """Resolved column name candidates for structured row ingestion."""

    text: tuple[str, ...]
    doc_id: tuple[str, ...]
    speaker: tuple[str, ...]
    group: tuple[str, ...]


@dataclass(frozen=True)
class _ResolvedColumns:
    """Original column/key names resolved for one table header or JSON row."""

    text: str
    doc_id: str | None
    speaker: str | None
    group: str | None
    timestamp: str | None
    gold_codes: str | None
    metadata: str | None
    reserved: frozenset[str]


def _build_column_candidates(options: IngestOptions) -> _ColumnCandidates:
    """Resolve column candidate tuples honoring explicit option overrides."""
    return _ColumnCandidates(
        text=_override_candidates(options.text_column, _TEXT_FIELD_CANDIDATES),
        doc_id=_override_candidates(options.id_column, _DOC_ID_CANDIDATES),
        speaker=_override_candidates(
            options.speaker_column, _SPEAKER_FIELD_CANDIDATES
        ),
        group=_override_candidates(
            options.group_column, _GROUP_FIELD_CANDIDATES
        ),
    )


def _normalize_field_map(keys: Iterable[Any]) -> dict[str, str]:
    """Map normalized lowercase field names to their first original key."""
    norm_to_orig: dict[str, str] = {}
    for key in keys:
        if key is None:
            continue
        norm = str(key).strip().lower()
        if norm and norm not in norm_to_orig:
            norm_to_orig[norm] = key
    return norm_to_orig


def _resolve_columns(
    norm_to_orig: dict[str, str],
    candidates: _ColumnCandidates,
) -> _ResolvedColumns | None:
    """Resolve required text and optional structured columns for a row."""
    text_col = _pick_mapped_column(norm_to_orig, candidates.text)
    if text_col is None:
        return None
    doc_id_col = _pick_mapped_column(norm_to_orig, candidates.doc_id)
    speaker_col = _pick_mapped_column(norm_to_orig, candidates.speaker)
    group_col = _pick_mapped_column(norm_to_orig, candidates.group)

    reserved_items = [
        col
        for col in (text_col, doc_id_col, speaker_col, group_col)
        if col is not None
    ]
    reserved_items.extend(
        norm_to_orig[opt] for opt in _OPTIONAL_FIELDS if opt in norm_to_orig
    )
    return _ResolvedColumns(
        text=text_col,
        doc_id=doc_id_col,
        speaker=speaker_col,
        group=group_col,
        timestamp=norm_to_orig.get("timestamp"),
        gold_codes=norm_to_orig.get("gold_codes"),
        metadata=norm_to_orig.get("metadata"),
        reserved=frozenset(reserved_items),
    )


def _row_field_value(row: dict[Any, Any], col: str | None) -> Any:
    """Return row[col] when col is resolved, else None."""
    return row.get(col) if col is not None else None


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    """Decode a JSON object string, returning None if malformed or non-dict."""
    if not raw.startswith("{"):
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _extract_csv_row_metadata(
    row: dict[Any, Any], cols: _ResolvedColumns
) -> dict[str, Any]:
    """Build per-row metadata dict from a CSV row and non-reserved columns."""
    metadata: dict[str, Any] = {}
    raw_meta = _clean_optional_str(_row_field_value(row, cols.metadata))
    if raw_meta is not None:
        parsed_meta = _parse_json_object(raw_meta)
        if parsed_meta is not None:
            metadata.update(parsed_meta)
        else:
            metadata["metadata"] = raw_meta

    for orig_key, val in row.items():
        if orig_key is None or orig_key in cols.reserved:
            continue
        key_name = orig_key.strip()
        if key_name and val is not None and str(val).strip() != "":
            metadata[key_name] = val
    return metadata


def _build_csv_row_record(
    *,
    row: dict[Any, Any],
    row_idx: int,
    cols: _ResolvedColumns,
    file_path: Path,
    sha256_hex: str,
    local_seen: set[str],
    options: IngestOptions,
) -> tuple[dict[str, Any], dict[str, int]] | None:
    """Convert one CSV row into a sanitized record, or None when empty."""
    raw_row_text = str(row.get(cols.text) or "")
    if not raw_row_text.strip():
        return None
    raw_doc_id = _clean_optional_str(_row_field_value(row, cols.doc_id))
    candidate_doc_id = raw_doc_id or f"{file_path.stem}_row{row_idx}"
    return _build_structured_record(
        raw_row_text=raw_row_text,
        candidate_doc_id=candidate_doc_id,
        filename=file_path.name,
        sha256_hex=sha256_hex,
        speaker=_clean_optional_str(_row_field_value(row, cols.speaker)),
        group=_clean_optional_str(_row_field_value(row, cols.group)),
        timestamp=_clean_optional_str(_row_field_value(row, cols.timestamp)),
        gold_codes=_parse_gold_codes(_row_field_value(row, cols.gold_codes)),
        metadata=_extract_csv_row_metadata(row, cols),
        seen_doc_ids=local_seen,
        options=options,
    )


def _ingest_structured_csv(
    file_path: Path,
    raw_text: str,
    sha256_hex: str,
    seen_doc_ids: set[str],
    options: IngestOptions,
) -> tuple[list[dict[str, Any]], dict[str, int]] | None:
    """Parse a CSV file into per-row records, or return None to fall back."""
    cleaned_text = raw_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(cleaned_text))
    try:
        fieldnames = reader.fieldnames
    except csv.Error:
        return None
    if not fieldnames:
        return None

    norm_to_orig = _normalize_field_map(fieldnames)
    cols = _resolve_columns(norm_to_orig, _build_column_candidates(options))
    if cols is None:
        return None

    rows_out: list[dict[str, Any]] = []
    file_counts = {"email": 0, "id": 0, "phone": 0, "handle": 0}
    local_seen = set(seen_doc_ids)

    try:
        for row_idx, row in enumerate(reader, start=1):
            built = _build_csv_row_record(
                row=row,
                row_idx=row_idx,
                cols=cols,
                file_path=file_path,
                sha256_hex=sha256_hex,
                local_seen=local_seen,
                options=options,
            )
            if built is None:
                continue
            record, row_counts = built
            rows_out.append(record)
            _merge_counts(file_counts, row_counts)
    except csv.Error:
        return None

    if not rows_out:
        return None

    seen_doc_ids.update(local_seen)
    return rows_out, file_counts


def _parse_jsonl_objects(raw_text: str) -> list[dict[str, Any]] | None:
    """Parse non-empty JSONL lines into dicts, or return None on bad input."""
    lines = [
        line
        for line in raw_text.lstrip("\ufeff").split("\n")
        if line.strip()
    ]
    if not lines:
        return None
    parsed_rows: list[dict[str, Any]] = []
    for line in lines:
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(obj, dict):
            return None
        parsed_rows.append(obj)
    return parsed_rows


def _has_any_text_field(
    parsed_rows: list[dict[str, Any]], text_candidates: tuple[str, ...]
) -> bool:
    """Return True if any JSONL object contains a recognized text field."""
    for obj in parsed_rows:
        norm_keys = {str(k).strip().lower() for k in obj}
        if any(cand in norm_keys for cand in text_candidates):
            return True
    return False


def _extract_jsonl_row_metadata(
    obj: dict[str, Any], cols: _ResolvedColumns
) -> dict[str, Any]:
    """Build per-row metadata dict from a JSONL object and extra keys."""
    metadata: dict[str, Any] = {}
    if cols.metadata is not None:
        meta_val = obj.get(cols.metadata)
        if isinstance(meta_val, dict):
            metadata.update(meta_val)
        elif meta_val is not None:
            metadata["metadata"] = meta_val

    for orig_key, val in obj.items():
        if orig_key in cols.reserved:
            continue
        key_name = str(orig_key).strip()
        if key_name:
            metadata[key_name] = val
    return metadata


def _build_jsonl_row_record(
    *,
    obj: dict[str, Any],
    row_idx: int,
    candidates: _ColumnCandidates,
    file_path: Path,
    sha256_hex: str,
    local_seen: set[str],
    options: IngestOptions,
) -> tuple[dict[str, Any], dict[str, int]] | None:
    """Convert one JSONL object into a sanitized record, or None to skip."""
    cols = _resolve_columns(_normalize_field_map(obj.keys()), candidates)
    if cols is None:
        return None
    raw_val = obj.get(cols.text)
    raw_row_text = "" if raw_val is None else str(raw_val)
    if not raw_row_text.strip():
        return None
    raw_doc_id = _clean_optional_str(_row_field_value(obj, cols.doc_id))
    candidate_doc_id = raw_doc_id or f"{file_path.stem}_row{row_idx}"
    return _build_structured_record(
        raw_row_text=raw_row_text,
        candidate_doc_id=candidate_doc_id,
        filename=file_path.name,
        sha256_hex=sha256_hex,
        speaker=_clean_optional_str(_row_field_value(obj, cols.speaker)),
        group=_clean_optional_str(_row_field_value(obj, cols.group)),
        timestamp=_clean_optional_str(_row_field_value(obj, cols.timestamp)),
        gold_codes=_parse_gold_codes(_row_field_value(obj, cols.gold_codes)),
        metadata=_extract_jsonl_row_metadata(obj, cols),
        seen_doc_ids=local_seen,
        options=options,
    )


def _ingest_structured_jsonl(
    file_path: Path,
    raw_text: str,
    sha256_hex: str,
    seen_doc_ids: set[str],
    options: IngestOptions,
) -> tuple[list[dict[str, Any]], dict[str, int]] | None:
    """Parse a JSONL file into per-row records, or return None to fall back."""
    parsed_rows = _parse_jsonl_objects(raw_text)
    if parsed_rows is None:
        return None

    candidates = _build_column_candidates(options)
    if not _has_any_text_field(parsed_rows, candidates.text):
        return None

    rows_out: list[dict[str, Any]] = []
    file_counts = {"email": 0, "id": 0, "phone": 0, "handle": 0}
    local_seen = set(seen_doc_ids)

    for row_idx, obj in enumerate(parsed_rows, start=1):
        built = _build_jsonl_row_record(
            obj=obj,
            row_idx=row_idx,
            candidates=candidates,
            file_path=file_path,
            sha256_hex=sha256_hex,
            local_seen=local_seen,
            options=options,
        )
        if built is None:
            continue
        record, row_counts = built
        rows_out.append(record)
        _merge_counts(file_counts, row_counts)

    if not rows_out:
        return None

    seen_doc_ids.update(local_seen)
    return rows_out, file_counts


@dataclass
class _CorpusIngestState:
    """Mutable accumulator for corpus-level ingestion records and summaries."""

    records: list[dict[str, Any]] = field(default_factory=list)
    aggregate_counts: dict[str, int] = field(
        default_factory=lambda: {
            "email": 0,
            "id": 0,
            "phone": 0,
            "handle": 0,
            "name": 0,
        }
    )
    irb_name_hits: int = 0
    irb_sample_seen: set[str] = field(default_factory=set)
    irb_samples: list[str] = field(default_factory=list)
    irb_by_doc: list[dict[str, Any]] = field(default_factory=list)
    irb_span_maps: list[dict[str, Any]] = field(default_factory=list)
    quality_by_doc: list[dict[str, Any]] = field(default_factory=list)
    seen_doc_ids: set[str] = field(default_factory=set)
    ocr_doc_ids: list[str] = field(default_factory=list)

    def accumulate_name_warnings(
        self, doc_id: str, samples: list[str]
    ) -> None:
        """Record per-doc and capped corpus-level person-name warnings."""
        if not samples:
            return
        self.irb_name_hits += len(samples)
        _merge_irb_doc_warning(self.irb_by_doc, doc_id=doc_id, samples=samples)
        for sample in samples:
            key = sample.lower()
            if key in self.irb_sample_seen:
                continue
            if len(self.irb_samples) >= _IRB_SAMPLE_CAP:
                break
            self.irb_sample_seen.add(key)
            self.irb_samples.append(sample)

    def record_quality(
        self,
        record: dict[str, Any],
        doc_id: str,
        signals: list[dict[str, str]],
    ) -> None:
        """Attach non-empty quality signals to a record and corpus ledger."""
        if not signals:
            return
        record["quality_signals"] = signals
        self.quality_by_doc.append({"doc_id": doc_id, "signals": signals})

    def absorb_structured_records(
        self,
        file_records: list[dict[str, Any]],
        file_counts: dict[str, int],
        opts: IngestOptions,
    ) -> None:
        """Merge structured row records, IRB metadata, and quality signals."""
        _merge_counts(self.aggregate_counts, file_counts)
        for rec in file_records:
            doc_id = str(rec.get("doc_id", ""))
            samples = list(rec.pop("_irb_name_samples", []) or [])
            span_map = list(rec.pop("_irb_name_span_map", []) or [])
            if opts.warn_names:
                self.accumulate_name_warnings(doc_id, samples)
            if span_map:
                self.irb_span_maps.append({"doc_id": doc_id, "spans": span_map})
            q_signals = assess_text_quality(
                str(rec.get("sanitized_text", "") or ""),
                extract_method="plain",
            )
            self.record_quality(rec, doc_id, q_signals)
        self.records.extend(file_records)

    def build_payload(
        self, corpus_path: Path, opts: IngestOptions
    ) -> dict[str, Any]:
        """Assemble the final corpus ingestion payload dictionary."""
        payload: dict[str, Any] = {
            "target_directory": str(corpus_path),
            "document_count": len(self.records),
            "total_redactions": sum(self.aggregate_counts.values()),
            "redaction_breakdown": self.aggregate_counts,
            "records": self.records,
            "ocr_fallback": {
                "document_count": len(self.ocr_doc_ids),
                "doc_ids": self.ocr_doc_ids,
            },
        }
        if opts.warn_names:
            payload["irb_warnings"] = {
                "person_name_like": self.irb_name_hits,
                "samples": self.irb_samples,
                "by_doc": self.irb_by_doc,
            }
        if self.irb_span_maps:
            payload["irb_name_span_map"] = self.irb_span_maps
        if self.quality_by_doc:
            payload["corpus_quality"] = aggregate_corpus_quality(
                self.quality_by_doc
            )
        return payload


def _collect_corpus_files(target_dir: Path | str) -> tuple[Path, list[Path]]:
    """Validate corpus directory and return sorted supported file paths."""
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
    return corpus_path, candidate_files


def _read_corpus_file(file_path: Path) -> tuple[str, str, str, int | None]:
    """Read raw bytes, compute SHA-256, and extract plain or rich text."""
    raw_bytes = file_path.read_bytes()
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    suffix = file_path.suffix.lower()
    if suffix in _RICH_DOC_SUFFIXES:
        raw_text, extract_method, text_layer_chars = (
            _extract_rich_document_text(file_path, suffix)
        )
        return raw_text, sha256_hex, extract_method, text_layer_chars
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    return raw_text, sha256_hex, "plain", None


def _try_structured_ingest(
    file_path: Path,
    suffix: str,
    raw_text: str,
    sha256_hex: str,
    seen_doc_ids: set[str],
    opts: IngestOptions,
) -> tuple[list[dict[str, Any]], dict[str, int]] | None:
    """Attempt CSV or JSONL structured row expansion when enabled."""
    if not opts.structured:
        return None
    if suffix == ".csv":
        return _ingest_structured_csv(
            file_path, raw_text, sha256_hex, seen_doc_ids, opts
        )
    if suffix == ".jsonl":
        return _ingest_structured_jsonl(
            file_path, raw_text, sha256_hex, seen_doc_ids, opts
        )
    return None


def _ingest_flat_document(
    *,
    file_path: Path,
    raw_text: str,
    sha256_hex: str,
    extract_method: str,
    text_layer_chars: int | None,
    state: _CorpusIngestState,
    opts: IngestOptions,
) -> None:
    """Redact and append a single flat document record to corpus state."""
    prepared = _prepare_text_body(raw_text, opts)
    sanitized_text, counts = redact_pii_text(prepared)
    sanitized_text, name_samples, name_span_map = _apply_name_policy(
        sanitized_text, opts, counts
    )
    sanitized_stem, stem_counts = redact_pii_text(file_path.stem)
    _merge_counts(counts, stem_counts)
    _merge_counts(state.aggregate_counts, counts)
    doc_id = _ensure_unique_doc_id(sanitized_stem, state.seen_doc_ids)

    record: dict[str, Any] = {
        "doc_id": doc_id,
        "filename": file_path.name,
        "sha256": sha256_hex,
        "char_length": len(sanitized_text),
        "redaction_counts": counts,
        "sanitized_text": sanitized_text,
        "extract_method": extract_method,
    }
    if text_layer_chars is not None:
        record["text_layer_chars"] = text_layer_chars
    q_signals = assess_text_quality(
        sanitized_text,
        extract_method=extract_method,
        text_layer_chars=text_layer_chars,
    )
    state.record_quality(record, doc_id, q_signals)
    state.records.append(record)
    if extract_method == "pdf_ocr":
        state.ocr_doc_ids.append(doc_id)
    if opts.warn_names:
        state.accumulate_name_warnings(doc_id, name_samples)
    if name_span_map:
        state.irb_span_maps.append({"doc_id": doc_id, "spans": name_span_map})


def ingest_and_redact_corpus(
    target_dir: Path | str,
    structured: bool = True,
    options: IngestOptions | None = None,
) -> dict[str, Any]:
    """Read supported fieldwork files and return sanitized copies with hashes.

    When structured mode is enabled (default), ``.csv`` and ``.jsonl`` files
    with a recognized text column/field (``text``, ``utterance``, ``content``,
    or ``body``, or an ``IngestOptions.text_column`` override) are expanded
    into per-row records with optional ``speaker``, ``group``, ``timestamp``,
    ``metadata``, and ``gold_codes`` fields. Files lacking recognized structure
    (or ``.txt``/``.md``/``.json``/``.html``/``.htm``/``.pdf``/``.docx``)
    fall back to flat single-document ingestion.

    Text bodies are markup-sanitized (when enabled) then PII-redacted. Spans
    ground against the sanitized copies. Primary raw files are never modified.
    ``.pdf``/``.docx`` require optional ``agoraiq[docs]`` extractors; SHA-256
    hashes still cover the raw on-disk bytes.
    """
    opts = _resolve_options(structured, options)
    corpus_path, candidate_files = _collect_corpus_files(target_dir)
    state = _CorpusIngestState()

    for file_path in candidate_files:
        raw_text, sha256_hex, extract_method, text_layer_chars = (
            _read_corpus_file(file_path)
        )
        structured_result = _try_structured_ingest(
            file_path,
            file_path.suffix.lower(),
            raw_text,
            sha256_hex,
            state.seen_doc_ids,
            opts,
        )
        if structured_result is not None:
            file_records, file_counts = structured_result
            state.absorb_structured_records(file_records, file_counts, opts)
            continue
        _ingest_flat_document(
            file_path=file_path,
            raw_text=raw_text,
            sha256_hex=sha256_hex,
            extract_method=extract_method,
            text_layer_chars=text_layer_chars,
            state=state,
            opts=opts,
        )

    return state.build_payload(corpus_path, opts)


def write_irb_name_candidates_jsonl(
    destination: Path | str,
    irb_warnings: dict[str, Any],
) -> Path:
    """Write per-sample IRB name candidates for offline adjudication.

    Does not modify primary fieldwork files or sanitized corpus text. Each
    JSONL row is one ``{doc_id, sample}`` candidate span.
    """
    out_path = Path(destination)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[str] = []
    for entry in irb_warnings.get("by_doc") or []:
        doc_id = str(entry.get("doc_id", ""))
        for sample in entry.get("samples") or []:
            rows.append(
                json.dumps(
                    {"doc_id": doc_id, "sample": str(sample)},
                    ensure_ascii=False,
                )
            )
    out_path.write_text(
        ("\n".join(rows) + ("\n" if rows else "")),
        encoding="utf-8",
    )
    return out_path


def write_irb_name_span_map_jsonl(
    destination: Path | str,
    span_maps: list[dict[str, Any]],
) -> Path:
    """Write per-replacement name-redaction span alignments as JSONL.

    Each row is one replacement: ``doc_id`` plus original/redacted offsets and
    texts. Primary fieldwork files remain untouched.
    """
    out_path = Path(destination)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[str] = []
    for entry in span_maps:
        doc_id = str(entry.get("doc_id", ""))
        for span in entry.get("spans") or []:
            if not isinstance(span, dict):
                continue
            rows.append(
                json.dumps(
                    {
                        "doc_id": doc_id,
                        "original_start": int(span["original_start"]),
                        "original_end": int(span["original_end"]),
                        "original_text": str(span["original_text"]),
                        "redacted_start": int(span["redacted_start"]),
                        "redacted_end": int(span["redacted_end"]),
                        "placeholder": str(
                            span.get("placeholder", _REDACTED_NAME_TOKEN)
                        ),
                    },
                    ensure_ascii=False,
                )
            )
    out_path.write_text(
        ("\n".join(rows) + ("\n" if rows else "")),
        encoding="utf-8",
    )
    return out_path
