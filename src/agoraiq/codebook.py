"""Qualitative codebooks, dual-pass coding, and Cohen's kappa calculation."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import litellm

from agoraiq.llm import (
    SUPPORTED_API_KEY_ENV_VARS,
    LLMClient,
    detect_live_model,
)
from agoraiq.models import (
    AdjudicationDecision,
    Codebook,
    CodeDefinition,
    CodingAnnotation,
    IRRReport,
    LLMCallTelemetry,
)

_API_KEY_ENV_VARS = SUPPORTED_API_KEY_ENV_VARS

_SENTENCE_SPLIT_RE = re.compile(r"[^.!?\n]+[.!?]?")

_POSITIVE_CUES = {
    "support",
    "essential",
    "restore",
    "trust",
    "transparent",
    "benefit",
    "empower",
    "fair",
    "bridge",
    "protect",
    "accountable",
    "strengthen",
    "effective",
    "shared",
}
_NEGATIVE_CUES = {
    "fear",
    "distrust",
    "corrupt",
    "harm",
    "layoff",
    "layoffs",
    "loss",
    "precarity",
    "exploit",
    "rigged",
    "betray",
    "capture",
    "unfair",
    "threat",
    "reject",
    "fail",
    "stagnation",
}
_NEGATION_WORDS = {"not", "never", "no", "neither", "without", "hardly"}

_INDUCTIVE_STOPWORDS = frozenset(
    {
        "about",
        "above",
        "across",
        "after",
        "again",
        "against",
        "all",
        "almost",
        "along",
        "also",
        "although",
        "always",
        "among",
        "and",
        "another",
        "any",
        "are",
        "around",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "can",
        "cannot",
        "could",
        "did",
        "does",
        "doing",
        "done",
        "down",
        "during",
        "each",
        "either",
        "email",
        "enough",
        "even",
        "ever",
        "every",
        "few",
        "for",
        "from",
        "further",
        "get",
        "give",
        "had",
        "handle",
        "has",
        "have",
        "having",
        "her",
        "here",
        "hers",
        "him",
        "his",
        "how",
        "however",
        "into",
        "its",
        "itself",
        "just",
        "keep",
        "less",
        "let",
        "like",
        "make",
        "many",
        "may",
        "might",
        "more",
        "most",
        "much",
        "must",
        "need",
        "neither",
        "never",
        "new",
        "next",
        "nor",
        "not",
        "now",
        "off",
        "often",
        "once",
        "one",
        "only",
        "onto",
        "other",
        "others",
        "our",
        "ours",
        "out",
        "over",
        "own",
        "per",
        "phone",
        "put",
        "quite",
        "rather",
        "redacted",
        "same",
        "see",
        "set",
        "several",
        "shall",
        "she",
        "should",
        "since",
        "some",
        "still",
        "such",
        "take",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "too",
        "toward",
        "towards",
        "two",
        "under",
        "until",
        "upon",
        "use",
        "used",
        "using",
        "very",
        "via",
        "want",
        "was",
        "way",
        "well",
        "were",
        "what",
        "when",
        "where",
        "whether",
        "which",
        "while",
        "who",
        "whom",
        "whose",
        "why",
        "will",
        "with",
        "within",
        "without",
        "would",
        "yet",
        "you",
        "your",
        "yours",
    }
)


def default_css_codebook() -> Codebook:
    """Return the built-in Computational Social Science theoretical codebook."""
    return Codebook(
        name="AgoraIQ Core CSS Codebook",
        domain="Governance, Technology, Economy & Civic Deliberation",
        codes=[
            CodeDefinition(
                code_id="INST_TRUST",
                label="Institutional Trust & Accountability",
                description=(
                    "Evaluations of public oversight, regulatory transparency, "
                    "audits, and legitimacy of governing institutions."
                ),
                keywords=[
                    "oversight",
                    "transparent",
                    "transparency",
                    "trust",
                    "audit",
                    "audits",
                    "regulator",
                    "accountability",
                    "institution",
                    "institutional",
                    "governance",
                ],
                polarity_weight=0.55,
            ),
            CodeDefinition(
                code_id="ECON_PRECARITY",
                label="Economic Precarity & Labor Displacement",
                description=(
                    "Concerns over automation, job loss, wage stagnation, "
                    "cost of living, and worker vulnerability."
                ),
                keywords=[
                    "automation",
                    "layoff",
                    "layoffs",
                    "wage",
                    "wages",
                    "job",
                    "jobs",
                    "worker",
                    "workers",
                    "precarity",
                    "displace",
                    "livelihood",
                ],
                polarity_weight=-0.60,
            ),
            CodeDefinition(
                code_id="CIVIC_DELIBERATION",
                label="Civic Deliberation & Participatory Voice",
                description=(
                    "Calls for citizen assemblies, community dialogue, "
                    "democratic inclusion, and cross-partisan listening."
                ),
                keywords=[
                    "citizen",
                    "citizens",
                    "assembly",
                    "assemblies",
                    "participatory",
                    "deliberation",
                    "community",
                    "dialogue",
                    "bridge",
                    "democratic",
                    "public forum",
                ],
                polarity_weight=0.65,
            ),
            CodeDefinition(
                code_id="TECH_OPTIMISM",
                label="Technological Innovation & Efficiency",
                description=(
                    "Belief that technological deployment accelerates "
                    "scientific progress, healthcare, or productivity."
                ),
                keywords=[
                    "innovation",
                    "breakthrough",
                    "productivity",
                    "efficiency",
                    "modernize",
                    "accelerate",
                    "scientific",
                    "opportunity",
                ],
                polarity_weight=0.50,
            ),
            CodeDefinition(
                code_id="ELITE_SKEPTICISM",
                label="Anti-Elite & Corporate Capture Skepticism",
                description=(
                    "Critiques of corporate monopolies, lobbying capture, "
                    "technocratic elitism, or top-down mandates."
                ),
                keywords=[
                    "monopoly",
                    "monopolies",
                    "corporate",
                    "elite",
                    "elites",
                    "lobby",
                    "capture",
                    "mandate",
                    "mandates",
                    "rigged",
                    "unchecked",
                ],
                polarity_weight=-0.65,
            ),
            CodeDefinition(
                code_id="COLLECTIVE_EQUITY",
                label="Distributive Justice & Public Goods",
                description=(
                    "Emphasis on fair resource sharing, climate transition "
                    "justice, universal access, and social safety nets."
                ),
                keywords=[
                    "equity",
                    "equitable",
                    "justice",
                    "universal",
                    "safety net",
                    "climate",
                    "public health",
                    "redistribution",
                    "protection",
                    "solidarity",
                ],
                polarity_weight=0.45,
            ),
        ],
    )


def compute_cohens_kappa(labels_a: list[int], labels_b: list[int]) -> float:
    """Compute binary Cohen's kappa between two coder decision vectors."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Coder label sequences must have equal length.")
    n = len(labels_a)
    if n == 0:
        return 1.0

    agreements = sum(1 for a, b in zip(labels_a, labels_b) if a == b)
    p_o = agreements / n

    p_a1 = sum(1 for a in labels_a if a == 1) / n
    p_b1 = sum(1 for b in labels_b if b == 1) / n
    p_a0 = 1.0 - p_a1
    p_b0 = 1.0 - p_b1
    p_e = (p_a1 * p_b1) + (p_a0 * p_b0)

    if abs(1.0 - p_e) < 1e-12:
        return 1.0 if abs(p_o - 1.0) < 1e-12 else 0.0

    kappa = (p_o - p_e) / (1.0 - p_e)
    return max(-1.0, min(1.0, round(kappa, 4)))


def _has_live_api_key() -> tuple[bool, str]:
    """Check environment for supported LLM provider credentials."""
    return detect_live_model()


def _iter_sentence_spans(text: str) -> list[tuple[int, int, str]]:
    """Split text into exact trimmed sentence spans (start, end, quote)."""
    spans: list[tuple[int, int, str]] = []
    for match in _SENTENCE_SPLIT_RE.finditer(text):
        raw = match.group(0)
        stripped = raw.strip()
        if not stripped:
            continue
        left_trim = len(raw) - len(raw.lstrip())
        start = match.start() + left_trim
        end = start + len(stripped)
        spans.append((start, end, text[start:end]))
    return spans


def _estimate_sentence_stance(
    sentence: str, base_polarity: float
) -> float:
    """Compute bounded [-1, 1] stance combining code polarity and cues."""
    tokens = re.findall(r"[a-z]+", sentence.lower())
    pos_hits = sum(1 for t in tokens if t in _POSITIVE_CUES)
    neg_hits = sum(1 for t in tokens if t in _NEGATIVE_CUES)
    has_negation = any(t in _NEGATION_WORDS for t in tokens)

    lexical_shift = 0.18 * (pos_hits - neg_hits)
    score = base_polarity + lexical_shift
    if has_negation and abs(base_polarity) > 0.1:
        score *= -0.55
    return round(max(-1.0, min(1.0, score)), 4)


def _match_sentence_keywords(
    quote_lower: str,
    active_keywords: list[str],
    coder_id: str,
) -> list[str]:
    """Match active codebook keywords against a lowercased sentence."""
    if coder_id == "coder_a":
        # Coder A: exact word-boundary keyword matching
        return [
            kw
            for kw in active_keywords
            if re.search(rf"\b{re.escape(kw.lower())}\b", quote_lower)
        ]
    # Coder B: stem/prefix + semantic neighborhood heuristic
    return [
        kw
        for kw in active_keywords
        if (
            kw.lower()[:5] in quote_lower
            if len(kw) >= 6
            else re.search(rf"\b{re.escape(kw.lower())}\b", quote_lower)
        )
    ]


def _find_best_code_span(
    sentences: list[tuple[int, int, str]],
    active_keywords: list[str],
    coder_id: str,
) -> tuple[tuple[int, int, str] | None, list[str]]:
    """Return the highest-hit sentence span and its matched keywords."""
    best_span: tuple[int, int, str] | None = None
    best_hits = 0
    matched_terms: list[str] = []

    for start, end, quote in sentences:
        hits = _match_sentence_keywords(
            quote.lower(), active_keywords, coder_id
        )
        if len(hits) > best_hits:
            best_hits = len(hits)
            best_span = (start, end, quote)
            matched_terms = hits

    return best_span, matched_terms


def _is_weak_coder_b_stem_match(
    quote: str, matched_terms: list[str], coder_id: str
) -> bool:
    """Filter weak single-stem Coder B matches lacking an exact keyword."""
    if coder_id != "coder_b" or len(matched_terms) != 1:
        return False
    kw0 = matched_terms[0].lower()
    exact_present = bool(re.search(rf"\b{re.escape(kw0)}\b", quote.lower()))
    return not exact_present and len(quote) < 65


def _offline_code_document(
    doc_id: str,
    text: str,
    codebook: Codebook,
    coder_id: str,
) -> list[CodingAnnotation]:
    """Deterministic lexicon-and-stem coder pass for coder_a or coder_b."""
    sentences = _iter_sentence_spans(text)
    annotations: list[CodingAnnotation] = []

    for code in codebook.codes:
        active_keywords = [
            kw.strip()
            for kw in code.keywords
            if isinstance(kw, str) and kw.strip()
        ]
        if not active_keywords:
            continue

        best_span, matched_terms = _find_best_code_span(
            sentences, active_keywords, coder_id
        )
        if best_span is None or not matched_terms:
            continue

        start, end, quote = best_span
        # Coder B applies slightly stricter multi-cue threshold on weak single
        # stem matches unless exact keyword is also present
        if _is_weak_coder_b_stem_match(quote, matched_terms, coder_id):
            continue

        stance = _estimate_sentence_stance(quote, code.polarity_weight)
        confidence = min(0.96, round(0.62 + 0.12 * len(matched_terms), 3))
        terms_str = ", ".join(matched_terms[:3])
        annotations.append(
            CodingAnnotation(
                doc_id=doc_id,
                coder_id=coder_id,
                code_id=code.code_id,
                quote=quote,
                start_char=start,
                end_char=end,
                stance=stance,
                confidence=confidence,
                rationale=(
                    f"Matched construct '{code.label}' via empirical "
                    f"indicators ({terms_str})."
                ),
            )
        )

    return annotations


def _safe_finite_float(value: Any, default: float) -> float:
    """Return finite float from value, or default for None/bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _parse_llm_annotation(
    item: Any,
    *,
    doc_id: str,
    text: str,
    coder_id: str,
    valid_codes: set[str],
    seen_codes: set[str],
) -> CodingAnnotation | None:
    """Validate and ground a single LLM annotation item against text."""
    if not isinstance(item, dict):
        return None
    code_id = str(item.get("code_id", ""))
    raw_quote = item.get("quote")
    quote = raw_quote.strip() if isinstance(raw_quote, str) else ""
    if code_id not in valid_codes or not quote or code_id in seen_codes:
        return None
    idx = text.find(quote)
    if idx < 0:
        return None

    seen_codes.add(code_id)
    stance_val = max(
        -1.0, min(1.0, _safe_finite_float(item.get("stance"), 0.0))
    )
    conf_val = max(
        0.0, min(1.0, _safe_finite_float(item.get("confidence"), 0.75))
    )
    raw_rationale = item.get("rationale")
    rationale = (
        str(raw_rationale).strip() if raw_rationale is not None else ""
    ) or "LLM grounded annotation."
    return CodingAnnotation(
        doc_id=doc_id,
        coder_id=coder_id,
        code_id=code_id,
        quote=text[idx : idx + len(quote)],
        start_char=idx,
        end_char=idx + len(quote),
        stance=stance_val,
        confidence=conf_val,
        rationale=rationale,
    )


def _llm_code_document(
    doc_id: str,
    text: str,
    codebook: Codebook,
    coder_id: str,
    model: str,
    *,
    llm_client: LLMClient | None = None,
) -> list[CodingAnnotation]:
    """Invoke LiteLLM for deductive coding and verify exact character spans."""
    codes_desc = "\n".join(
        f"- {c.code_id} ({c.label}): {c.description}" for c in codebook.codes
    )
    temperature = 0.0 if coder_id == "coder_a" else 0.2
    prompt = (
        "You are an expert Computational Social Science qualitative coder.\n"
        f"Codebook:\n{codes_desc}\n\n"
        "Return JSON with key 'annotations', a list of objects containing: "
        "'code_id', 'quote' (MUST be an exact verbatim substring of the text), "
        "'stance' (-1.0 to 1.0), 'confidence' (0.0 to 1.0), and 'rationale'.\n"
        "IRB placeholders such as [REDACTED_NAME], [REDACTED_EMAIL], "
        "[REDACTED_PHONE], [REDACTED_ID], and [REDACTED_HANDLE] are literal "
        "tokens in the document. When a chosen span includes them, copy those "
        "tokens verbatim into 'quote'—do not restore original personal data.\n"
        f"Document ({doc_id}):\n{text}"
    )
    client = llm_client or LLMClient(max_retries=1, backoff_seconds=0.0)
    parsed, _ = client.complete_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=temperature,
        completion_fn=litellm.completion,
    )
    if parsed is None:
        raise ValueError("LLM deductive coding returned no valid JSON object.")
    raw_annotations = parsed.get("annotations")
    if not isinstance(raw_annotations, list):
        return []

    valid_codes = {c.code_id for c in codebook.codes}
    verified: list[CodingAnnotation] = []
    seen_codes: set[str] = set()

    for item in raw_annotations:
        ann = _parse_llm_annotation(
            item,
            doc_id=doc_id,
            text=text,
            coder_id=coder_id,
            valid_codes=valid_codes,
            seen_codes=seen_codes,
        )
        if ann is not None:
            verified.append(ann)
    return verified


def _mark_fallback_telemetry(
    active_client: LLMClient | None,
    start_idx: int,
    exc: Exception,
) -> None:
    """Annotate client telemetry entries from a failed live pass."""
    if active_client is None:
        return
    for item in active_client.telemetry_history[start_idx:]:
        item.used_fallback = True
        if item.error is None:
            item.error = f"{type(exc).__name__}: {exc}"


def _run_single_coder_pass(
    doc_id: str,
    text: str,
    codebook: Codebook,
    coder_id: str,
    *,
    use_live: bool,
    model_name: str,
    active_client: LLMClient | None,
) -> list[CodingAnnotation]:
    """Run one coder pass via live LLM (with offline fallback) or offline."""
    if not use_live:
        return _offline_code_document(doc_id, text, codebook, coder_id)

    tel_start = (
        len(active_client.telemetry_history)
        if active_client is not None
        else 0
    )
    try:
        return _llm_code_document(
            doc_id,
            text,
            codebook,
            coder_id,
            model_name,
            llm_client=active_client,
        )
    except Exception as exc:
        _mark_fallback_telemetry(active_client, tel_start, exc)
        return _offline_code_document(doc_id, text, codebook, coder_id)


def _build_irr_report(
    doc_ids: list[str],
    codebook: Codebook,
    presence_a: dict[tuple[str, str], int],
    presence_b: dict[tuple[str, str], int],
) -> IRRReport:
    """Compute per-code and macro IRR metrics from binary presence tables."""
    overall_a: list[int] = []
    overall_b: list[int] = []
    per_code_kappa: dict[str, float] = {}
    adjudication_needed: list[str] = []

    for code in codebook.codes:
        vec_a = [presence_a[(d, code.code_id)] for d in doc_ids]
        vec_b = [presence_b[(d, code.code_id)] for d in doc_ids]
        per_code_kappa[code.code_id] = compute_cohens_kappa(vec_a, vec_b)
        overall_a.extend(vec_a)
        overall_b.extend(vec_b)
        adjudication_needed.extend(
            f"{d}:{code.code_id}"
            for d in doc_ids
            if presence_a[(d, code.code_id)] != presence_b[(d, code.code_id)]
        )

    total_pairs = len(overall_a)
    agreements = sum(1 for a, b in zip(overall_a, overall_b) if a == b)
    percent_agreement = (
        round(agreements / total_pairs, 4) if total_pairs > 0 else 1.0
    )
    macro_kappa = compute_cohens_kappa(overall_a, overall_b)

    return IRRReport(
        total_documents=len(doc_ids),
        total_codes=len(codebook.codes),
        percent_agreement=percent_agreement,
        cohens_kappa=macro_kappa,
        per_code_kappa=per_code_kappa,
        adjudication_needed=sorted(adjudication_needed),
    )


def _record_doc_presence(
    doc_id: str,
    codebook: Codebook,
    anns_a: list[CodingAnnotation],
    anns_b: list[CodingAnnotation],
    presence_a: dict[tuple[str, str], int],
    presence_b: dict[tuple[str, str], int],
) -> None:
    """Populate binary code presence maps for one document across coders."""
    coded_a = {a.code_id for a in anns_a}
    coded_b = {b.code_id for b in anns_b}
    for code in codebook.codes:
        presence_a[(doc_id, code.code_id)] = int(code.code_id in coded_a)
        presence_b[(doc_id, code.code_id)] = int(code.code_id in coded_b)


def run_dual_pass_coding(
    corpus_records: list[dict[str, Any]],
    codebook: Codebook | None = None,
    force_offline: bool = False,
    *,
    model: str | None = None,
    llm_client: LLMClient | None = None,
    telemetry_sink: list[LLMCallTelemetry] | None = None,
) -> tuple[list[CodingAnnotation], IRRReport]:
    """Execute independent Coder A and Coder B passes and compute IRR."""
    active_codebook = codebook or default_css_codebook()
    use_live, detected_model = (
        (False, "") if force_offline else _has_live_api_key()
    )
    model_name = model or detected_model
    active_client = (
        llm_client or LLMClient(max_retries=1, backoff_seconds=0.0)
        if use_live
        else None
    )
    history_start = (
        len(active_client.telemetry_history)
        if active_client is not None
        else 0
    )

    all_annotations: list[CodingAnnotation] = []
    presence_a: dict[tuple[str, str], int] = {}
    presence_b: dict[tuple[str, str], int] = {}

    for record in corpus_records:
        doc_id = str(record["doc_id"])
        text = str(record["sanitized_text"])

        anns_a = _run_single_coder_pass(
            doc_id,
            text,
            active_codebook,
            "coder_a",
            use_live=use_live,
            model_name=model_name,
            active_client=active_client,
        )
        anns_b = _run_single_coder_pass(
            doc_id,
            text,
            active_codebook,
            "coder_b",
            use_live=use_live,
            model_name=model_name,
            active_client=active_client,
        )

        all_annotations.extend(anns_a)
        all_annotations.extend(anns_b)
        _record_doc_presence(
            doc_id, active_codebook, anns_a, anns_b, presence_a, presence_b
        )

    if telemetry_sink is not None and active_client is not None:
        telemetry_sink.extend(active_client.telemetry_history[history_start:])

    doc_ids = [str(r["doc_id"]) for r in corpus_records]
    irr_report = _build_irr_report(
        doc_ids, active_codebook, presence_a, presence_b
    )
    return all_annotations, irr_report


def load_codebook(path: Path | str) -> Codebook:
    """Load and validate a custom JSON qualitative codebook from disk."""
    cb_path = Path(path).expanduser()
    if not cb_path.exists():
        msg = f"Codebook file not found: {cb_path}"
        raise FileNotFoundError(msg)
    if cb_path.is_dir():
        msg = f"Codebook path is a directory, not a JSON file: {cb_path}"
        raise ValueError(msg)

    raw_text = cb_path.read_text(encoding="utf-8")
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON in codebook file '{cb_path}': {exc}"
        raise ValueError(msg) from exc

    if not isinstance(payload, dict):
        msg = (
            "Codebook JSON must be an object with 'name', 'domain', and "
            "'codes'."
        )
        raise ValueError(msg)

    return Codebook.model_validate(payload)


def _to_snake_case(raw: str, fallback: str = "theme") -> str:
    """Normalize an identifier string into valid lowercase snake_case."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")
    if not cleaned:
        return fallback
    if cleaned[0].isdigit():
        return f"{fallback}_{cleaned}"
    return cleaned


def _dedupe_code_id(base_id: str, used: set[str]) -> str:
    """Ensure a unique snake_case code_id by appending _2, _3, ... if needed."""
    if base_id not in used:
        used.add(base_id)
        return base_id
    idx = 2
    while f"{base_id}_{idx}" in used:
        idx += 1
    unique_id = f"{base_id}_{idx}"
    used.add(unique_id)
    return unique_id


def _cosine_similarity(
    vec_a: dict[int, float], vec_b: dict[int, float]
) -> float:
    """Compute cosine similarity between two sparse document-weight vectors."""
    if not vec_a or not vec_b:
        return 0.0
    shared = set(vec_a) & set(vec_b)
    if not shared:
        return 0.0
    dot = sum(vec_a[d] * vec_b[d] for d in shared)
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def _estimate_cluster_polarity(
    texts: list[str], keywords: list[str]
) -> float:
    """Estimate bounded [-1, 1] polarity from sentences mentioning keywords."""
    kw_patterns = [
        re.compile(rf"\b{re.escape(kw.lower())}\b") for kw in keywords
    ]
    pos = 0
    neg = 0
    for text in texts:
        for _, _, sentence in _iter_sentence_spans(text):
            lower_s = sentence.lower()
            if not any(pat.search(lower_s) for pat in kw_patterns):
                continue
            tokens = re.findall(r"[a-z]+", lower_s)
            pos += sum(1 for tok in tokens if tok in _POSITIVE_CUES)
            neg += sum(1 for tok in tokens if tok in _NEGATIVE_CUES)
    raw = (pos - neg) / max(1, pos + neg + 2)
    return round(max(-1.0, min(1.0, raw)), 4)


_REDACTED_PLACEHOLDER_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")


def _tokenize_inductive_corpus(texts: list[str]) -> list[list[str]]:
    """Tokenize sanitized texts for offline inductive TF-IDF discovery."""
    cleaned_texts = [
        _REDACTED_PLACEHOLDER_RE.sub(" ", text) for text in texts
    ]
    doc_tokens: list[list[str]] = []
    for text in cleaned_texts:
        filtered = [
            tok
            for tok in re.findall(r"[a-z]{3,}", text.lower())
            if tok not in _INDUCTIVE_STOPWORDS
        ]
        doc_tokens.append(filtered)

    if not any(doc_tokens):
        doc_tokens = [
            re.findall(r"[a-z]{2,}", text.lower()) for text in cleaned_texts
        ]
    if not any(doc_tokens):
        msg = "Corpus contains no lexical tokens for inductive discovery."
        raise ValueError(msg)
    return doc_tokens


def _build_tfidf_vectors(
    doc_tokens: list[list[str]],
    max_codes: int,
) -> tuple[dict[str, dict[int, float]], dict[str, float]]:
    """Build term-to-document TF-IDF vectors and aggregate term scores."""
    n_docs = len(doc_tokens)
    df: Counter[str] = Counter()
    for tokens in doc_tokens:
        df.update(set(tokens))

    min_preferred = max(3, max_codes)
    preferred_vocab = [
        term
        for term, freq in df.items()
        if freq >= 2 and (freq / n_docs) <= 0.85
    ]
    if n_docs >= 4 and len(preferred_vocab) >= min_preferred:
        vocab = preferred_vocab
    else:
        vocab = list(df.keys())

    idf = {
        term: math.log((n_docs + 1) / (df[term] + 1)) + 1.0
        for term in vocab
    }

    tfidf_vecs: dict[str, dict[int, float]] = {term: {} for term in vocab}
    for doc_idx, tokens in enumerate(doc_tokens):
        if not tokens:
            continue
        counts = Counter(tokens)
        doc_len = len(tokens)
        for term, count in counts.items():
            if term in tfidf_vecs:
                tfidf_vecs[term][doc_idx] = (count / doc_len) * idf[term]

    term_scores = {
        term: sum(vec.values()) for term, vec in tfidf_vecs.items()
    }
    return tfidf_vecs, term_scores


def _compute_target_cluster_count(num_candidates: int, max_codes: int) -> int:
    """Choose deterministic cluster count bounded by candidates & max_codes."""
    if max_codes < 3:
        return min(max_codes, num_candidates)
    if num_candidates >= 3:
        return min(max_codes, max(3, num_candidates // 3), num_candidates)
    return num_candidates


def _select_cluster_seeds(
    candidates: list[str],
    tfidf_vecs: dict[str, dict[int, float]],
    term_scores: dict[str, float],
    target_k: int,
) -> list[str]:
    """Greedily select high-scoring, mutually diverse seed terms."""
    top_score = max(term_scores[candidates[0]], 1e-12)
    score_norm = {t: term_scores[t] / top_score for t in candidates}

    seeds: list[str] = [candidates[0]]
    while len(seeds) < target_k:
        best_term = max(
            (t for t in candidates if t not in seeds),
            key=lambda t: (
                score_norm[t]
                * (
                    1.0
                    - max(
                        _cosine_similarity(tfidf_vecs[t], tfidf_vecs[s])
                        for s in seeds
                    )
                ),
                -candidates.index(t),
            ),
        )
        seeds.append(best_term)
    return seeds


def _assign_terms_to_clusters(
    candidates: list[str],
    seeds: list[str],
    tfidf_vecs: dict[str, dict[int, float]],
) -> list[list[str]]:
    """Assign candidate terms to their most similar seed cluster."""
    clusters: list[list[str]] = [[seed] for seed in seeds]
    seed_set = set(seeds)
    for term in candidates:
        if term in seed_set:
            continue
        best_idx = 0
        best_sim = -1.0
        for idx, seed in enumerate(seeds):
            sim = _cosine_similarity(tfidf_vecs[term], tfidf_vecs[seed])
            if sim > best_sim:
                best_sim = sim
                best_idx = idx
        if best_sim > 0.0:
            clusters[best_idx].append(term)
        else:
            smallest_idx = min(
                range(len(clusters)), key=lambda i: (len(clusters[i]), i)
            )
            if len(clusters[smallest_idx]) < 3:
                clusters[smallest_idx].append(term)
    return clusters


def _build_cluster_code_definitions(
    clusters: list[list[str]],
    tfidf_vecs: dict[str, dict[int, float]],
    term_scores: dict[str, float],
    texts: list[str],
) -> list[CodeDefinition]:
    """Convert term clusters into deduplicated CodeDefinition objects."""
    used_ids: set[str] = set()
    code_defs: list[CodeDefinition] = []
    for cluster in clusters:
        seed = cluster[0]
        members = sorted(
            cluster[1:],
            key=lambda t: (
                -_cosine_similarity(tfidf_vecs[t], tfidf_vecs[seed]),
                -term_scores[t],
                t,
            ),
        )
        keywords = list(dict.fromkeys([seed] + members[:5]))
        if len(keywords) >= 2:
            raw_id = f"{keywords[0]}_{keywords[1]}"
            label = f"{keywords[0].title()} & {keywords[1].title()}"
        else:
            raw_id = f"theme_{keywords[0]}"
            label = f"{keywords[0].title()} Theme"

        code_id = _dedupe_code_id(_to_snake_case(raw_id), used_ids)
        polarity = _estimate_cluster_polarity(texts, keywords)
        terms_csv = ", ".join(keywords)
        code_defs.append(
            CodeDefinition(
                code_id=code_id,
                label=label,
                description=(
                    "Inductively discovered empirical theme anchored by "
                    f"terms: {terms_csv}."
                ),
                keywords=keywords,
                polarity_weight=polarity,
            )
        )
    return code_defs


def _discover_inductive_offline(
    texts: list[str], *, max_codes: int = 6
) -> Codebook:
    """Deterministically discover emergent themes via TF-IDF & co-occurrence."""
    doc_tokens = _tokenize_inductive_corpus(texts)
    tfidf_vecs, term_scores = _build_tfidf_vectors(doc_tokens, max_codes)

    ranked_vocab = sorted(tfidf_vecs, key=lambda t: (-term_scores[t], t))
    top_v = min(len(ranked_vocab), max(18, max_codes * 7))
    candidates = ranked_vocab[:top_v]

    target_k = _compute_target_cluster_count(len(candidates), max_codes)
    seeds = _select_cluster_seeds(
        candidates, tfidf_vecs, term_scores, target_k
    )
    clusters = _assign_terms_to_clusters(candidates, seeds, tfidf_vecs)
    code_defs = _build_cluster_code_definitions(
        clusters, tfidf_vecs, term_scores, texts
    )

    return Codebook(
        name="Inductively Discovered Codebook",
        domain="Grounded-Theory Emergent Discourse Themes",
        codes=code_defs,
    )


def _clean_optional_str(value: Any, default: str) -> str:
    """Return stripped non-empty string representation, or default."""
    cleaned = str(value).strip() if value is not None else ""
    return cleaned or default


def _clean_inductive_keywords(raw_keywords: Any) -> list[str]:
    """Normalize and deduplicate inductive keyword entries from LLM output."""
    if not isinstance(raw_keywords, list):
        return []
    return list(
        dict.fromkeys(
            str(kw).strip().lower()
            for kw in raw_keywords
            if kw is not None
            and isinstance(kw, (str, int, float))
            and not isinstance(kw, bool)
            and str(kw).strip()
        )
    )


def _parse_inductive_polarity(raw_val: Any) -> float:
    """Parse finite bounded [-1.0, 1.0] polarity weight from LLM output."""
    try:
        raw_pol = float(raw_val)
    except (TypeError, ValueError):
        raw_pol = 0.0
    if not math.isfinite(raw_pol):
        raw_pol = 0.0
    return round(max(-1.0, min(1.0, raw_pol)), 4)


def _normalize_llm_code_item(
    item: Any, used_ids: set[str]
) -> dict[str, Any] | None:
    """Validate and normalize a single LLM-proposed inductive code dict."""
    if not isinstance(item, dict):
        return None
    keywords = _clean_inductive_keywords(item.get("keywords", []))
    if not keywords:
        return None

    raw_id = str(item.get("code_id") or keywords[0])
    code_id = _dedupe_code_id(_to_snake_case(raw_id), used_ids)
    cleaned_label = _clean_optional_str(
        item.get("label"), code_id.replace("_", " ").title()
    )
    cleaned_desc = _clean_optional_str(item.get("description"), cleaned_label)
    polarity = _parse_inductive_polarity(item.get("polarity_weight", 0.0))
    return {
        "code_id": code_id,
        "label": cleaned_label,
        "description": cleaned_desc,
        "keywords": keywords,
        "polarity_weight": polarity,
    }


def _discover_inductive_llm(
    texts: list[str],
    *,
    max_codes: int,
    model: str,
    llm_client: LLMClient | None = None,
) -> Codebook:
    """Discover emergent themes via LiteLLM over sanitized excerpts."""
    min_codes = min(3, max_codes)
    excerpts = "\n".join(
        f"[{idx}] {text[:400]}"
        for idx, text in enumerate(texts[:24], start=1)
    )
    prompt = (
        "You are an expert grounded-theory Computational Social Science "
        "researcher. Discover between "
        f"{min_codes} and {max_codes} distinct emergent thematic codes from "
        "the following sanitized corpus excerpts.\n"
        "Return JSON with keys: 'name' (str), 'domain' (str), and 'codes' "
        "(list of objects with 'code_id' in snake_case, 'label', "
        "'description', 'keywords' as non-empty list of lowercase terms, and "
        "'polarity_weight' in [-1.0, 1.0]).\n\n"
        f"Excerpts:\n{excerpts}"
    )
    client = llm_client or LLMClient(max_retries=1, backoff_seconds=0.0)
    parsed, _ = client.complete_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.2,
        completion_fn=litellm.completion,
    )
    if not isinstance(parsed, dict):
        raise ValueError("LLM inductive response must be a JSON object.")

    raw_codes = parsed.get("codes", [])
    if not isinstance(raw_codes, list):
        raise ValueError("LLM inductive 'codes' field must be a list.")

    used_ids: set[str] = set()
    cleaned_codes: list[dict[str, Any]] = []
    for item in raw_codes:
        normalized = _normalize_llm_code_item(item, used_ids)
        if normalized is None:
            continue
        cleaned_codes.append(normalized)
        if len(cleaned_codes) >= max_codes:
            break

    if not cleaned_codes:
        raise ValueError("LLM inductive discovery returned zero valid codes.")

    cleaned_name = _clean_optional_str(
        parsed.get("name"), "Inductively Discovered Codebook"
    )
    cleaned_domain = _clean_optional_str(
        parsed.get("domain"), "Grounded-Theory Emergent Discourse Themes"
    )

    return Codebook.model_validate(
        {
            "name": cleaned_name,
            "domain": cleaned_domain,
            "codes": cleaned_codes,
        }
    )


def discover_inductive_codebook(
    corpus_records: list[dict[str, Any]],
    *,
    max_codes: int = 6,
    force_offline: bool = False,
    model: str | None = None,
    llm_client: LLMClient | None = None,
) -> Codebook:
    """Discover an emergent qualitative codebook from sanitized corpus records.

    Uses deterministic TF-IDF and co-occurrence clustering offline, or invokes
    LiteLLM when ``force_offline=False`` and a supported API key is configured
    (falling back cleanly to offline discovery on any error).
    """
    if max_codes < 1:
        raise ValueError("max_codes must be at least 1.")

    texts: list[str] = []
    for rec in corpus_records:
        if "sanitized_text" in rec:
            raw_text = rec["sanitized_text"]
        else:
            raw_text = rec.get("text")
        cleaned = str(raw_text or "").strip()
        if cleaned:
            texts.append(cleaned)
    if not texts:
        raise ValueError("Cannot discover codebook from an empty corpus.")

    use_live, detected_model = (
        (False, "") if force_offline else _has_live_api_key()
    )
    if use_live:
        active_model = model or detected_model
        try:
            return _discover_inductive_llm(
                texts,
                max_codes=max_codes,
                model=active_model,
                llm_client=llm_client,
            )
        except Exception:
            pass

    return _discover_inductive_offline(texts, max_codes=max_codes)


def _resolve_custom_adjudication(
    group: list[CodingAnnotation],
    coder_a: list[CodingAnnotation],
    coder_b: list[CodingAnnotation],
    adj: AdjudicationDecision,
) -> CodingAnnotation:
    """Build a custom adjudicated annotation from a coder group."""
    base = coder_a[0] if coder_a else (coder_b[0] if coder_b else group[0])
    if adj.resolved_stance is not None:
        stance = round(max(-1.0, min(1.0, float(adj.resolved_stance))), 4)
    else:
        mean_stance = sum(a.stance for a in group) / len(group)
        stance = round(max(-1.0, min(1.0, mean_stance)), 4)
    note_clean = adj.note.strip()
    rationale = (
        f"Adjudicated ({note_clean}) | {base.rationale}"
        if note_clean
        else f"Adjudicated custom resolution | {base.rationale}"
    )
    return base.model_copy(
        update={
            "coder_id": "adjudicated",
            "stance": stance,
            "confidence": 1.0,
            "rationale": rationale,
        }
    )


def _resolve_adjudication_group(
    group: list[CodingAnnotation],
    adj: AdjudicationDecision,
) -> list[CodingAnnotation]:
    """Apply a single adjudication decision to one (doc_id, code_id) group."""
    coder_a = [a for a in group if a.coder_id == "coder_a"]
    coder_b = [a for a in group if a.coder_id == "coder_b"]

    if adj.decision == "accept_coder_a":
        return [a.model_copy() for a in coder_a]
    if adj.decision == "accept_coder_b":
        return [a.model_copy() for a in coder_b]
    if adj.decision == "accept_both":
        return [a.model_copy() for a in group]
    if adj.decision == "reject":
        return []
    if adj.decision == "custom":
        return [_resolve_custom_adjudication(group, coder_a, coder_b, adj)]
    return []


def apply_adjudications(
    annotations: list[CodingAnnotation],
    adjudications: list[AdjudicationDecision | dict[str, Any]],
) -> list[CodingAnnotation]:
    """Deterministically apply researcher adjudications without mutating inputs.

    Supports ``accept_coder_a``, ``accept_coder_b``, ``accept_both``,
    ``reject``, and ``custom`` (with optional ``resolved_stance``).
    Unadjudicated ``(doc_id, code_id)`` pairs are preserved verbatim.
    """
    if not adjudications:
        return [ann.model_copy() for ann in annotations]

    decision_map: dict[tuple[str, str], AdjudicationDecision] = {}
    for item in adjudications:
        adj = AdjudicationDecision.model_validate(item)
        decision_map[(adj.doc_id, adj.code_id)] = adj

    groups: dict[tuple[str, str], list[CodingAnnotation]] = {}
    for ann in annotations:
        groups.setdefault((ann.doc_id, ann.code_id), []).append(ann)

    resolved: list[CodingAnnotation] = []
    for key, group in groups.items():
        if key not in decision_map:
            resolved.extend(a.model_copy() for a in group)
        else:
            resolved.extend(
                _resolve_adjudication_group(group, decision_map[key])
            )

    return resolved
