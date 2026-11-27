"""Qualitative codebooks, dual-pass coding, and Cohen's kappa calculation."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import litellm

from agoraiq.models import (
    Codebook,
    CodeDefinition,
    CodingAnnotation,
    IRRReport,
)

_API_KEY_ENV_VARS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
)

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
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return True, "gemini/gemini-2.5-flash"
    if os.environ.get("OPENAI_API_KEY"):
        return True, "openai/gpt-4o-mini"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True, "anthropic/claude-3-5-haiku-latest"
    return False, ""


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
        best_span: tuple[int, int, str] | None = None
        best_hits = 0
        matched_terms: list[str] = []

        for start, end, quote in sentences:
            lower_q = quote.lower()
            if coder_id == "coder_a":
                # Coder A: exact word-boundary keyword matching
                hits = [
                    kw
                    for kw in code.keywords
                    if re.search(rf"\b{re.escape(kw.lower())}\b", lower_q)
                ]
            else:
                # Coder B: stem/prefix + semantic neighborhood heuristic
                hits = [
                    kw
                    for kw in code.keywords
                    if (
                        kw.lower()[:5] in lower_q
                        if len(kw) >= 6
                        else re.search(
                            rf"\b{re.escape(kw.lower())}\b", lower_q
                        )
                    )
                ]

            if len(hits) > best_hits:
                best_hits = len(hits)
                best_span = (start, end, quote)
                matched_terms = hits

        #Coder B applies slightly stricter multi-cue threshold on weak single
        # stem matches unless exact keyword is also present
        if best_span is not None and best_hits > 0:
            start, end, quote = best_span
            if coder_id == "coder_b" and best_hits == 1:
                kw0 = matched_terms[0].lower()
                exact_present = bool(
                    re.search(rf"\b{re.escape(kw0)}\b", quote.lower())
                )
                if not exact_present and len(quote) < 65:
                    continue

            stance = _estimate_sentence_stance(quote, code.polarity_weight)
            confidence = min(0.96, round(0.62 + 0.12 * best_hits, 3))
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


def _llm_code_document(
    doc_id: str,
    text: str,
    codebook: Codebook,
    coder_id: str,
    model: str,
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
        f"Document ({doc_id}):\n{text}"
    )
    response = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        response_format={"type": "json_object"},
    )
    raw_content = response.choices[0].message.content or "{}"
    parsed = json.loads(raw_content)
    valid_codes = {c.code_id for c in codebook.codes}
    verified: list[CodingAnnotation] = []
    seen_codes: set[str] = set()

    for item in parsed.get("annotations", []):
        code_id = str(item.get("code_id", ""))
        quote = str(item.get("quote", "")).strip()
        if code_id not in valid_codes or not quote or code_id in seen_codes:
            continue
        idx = text.find(quote)
        if idx < 0:
            continue
        seen_codes.add(code_id)
        verified.append(
            CodingAnnotation(
                doc_id=doc_id,
                coder_id=coder_id,
                code_id=code_id,
                quote=text[idx : idx + len(quote)],
                start_char=idx,
                end_char=idx + len(quote),
                stance=max(-1.0, min(1.0, float(item.get("stance", 0.0)))),
                confidence=max(
                    0.0, min(1.0, float(item.get("confidence", 0.75)))
                ),
                rationale=str(
                    item.get("rationale", "LLM grounded annotation.")
                ),
            )
        )
    return verified


def run_dual_pass_coding(
    corpus_records: list[dict[str, Any]],
    codebook: Codebook | None = None,
    force_offline: bool = False,
) -> tuple[list[CodingAnnotation], IRRReport]:
    """Execute independent Coder A and Coder B passes and compute IRR."""
    active_codebook = codebook or default_css_codebook()
    use_live, model_name = (
        (False, "") if force_offline else _has_live_api_key()
    )

    all_annotations: list[CodingAnnotation] = []
    presence_a: dict[tuple[str, str], int] = {}
    presence_b: dict[tuple[str, str], int] = {}

    for record in corpus_records:
        doc_id = str(record["doc_id"])
        text = str(record["sanitized_text"])

        if use_live:
            try:
                anns_a = _llm_code_document(
                    doc_id, text, active_codebook, "coder_a", model_name
                )
                anns_b = _llm_code_document(
                    doc_id, text, active_codebook, "coder_b", model_name
                )
            except Exception:
                anns_a = _offline_code_document(
                    doc_id, text, active_codebook, "coder_a"
                )
                anns_b = _offline_code_document(
                    doc_id, text, active_codebook, "coder_b"
                )
        else:
            anns_a = _offline_code_document(
                doc_id, text, active_codebook, "coder_a"
            )
            anns_b = _offline_code_document(
                doc_id, text, active_codebook, "coder_b"
            )

        all_annotations.extend(anns_a)
        all_annotations.extend(anns_b)

        coded_a = {a.code_id for a in anns_a}
        coded_b = {b.code_id for b in anns_b}
        for code in active_codebook.codes:
            presence_a[(doc_id, code.code_id)] = (
                1 if code.code_id in coded_a else 0
            )
            presence_b[(doc_id, code.code_id)] = (
                1 if code.code_id in coded_b else 0
            )

    doc_ids = [str(r["doc_id"]) for r in corpus_records]
    overall_a: list[int] = []
    overall_b: list[int] = []
    per_code_kappa: dict[str, float] = {}
    adjudication_needed: list[str] = []

    for code in active_codebook.codes:
        vec_a = [presence_a[(d, code.code_id)] for d in doc_ids]
        vec_b = [presence_b[(d, code.code_id)] for d in doc_ids]
        per_code_kappa[code.code_id] = compute_cohens_kappa(vec_a, vec_b)
        overall_a.extend(vec_a)
        overall_b.extend(vec_b)
        for d in doc_ids:
            if presence_a[(d, code.code_id)] != presence_b[(d, code.code_id)]:
                adjudication_needed.append(f"{d}:{code.code_id}")

    total_pairs = len(overall_a)
    agreements = sum(1 for a, b in zip(overall_a, overall_b) if a == b)
    percent_agreement = (
        round(agreements / total_pairs, 4) if total_pairs > 0 else 1.0
    )
    macro_kappa = compute_cohens_kappa(overall_a, overall_b)

    irr_report = IRRReport(
        total_documents=len(corpus_records),
        total_codes=len(active_codebook.codes),
        percent_agreement=percent_agreement,
        cohens_kappa=macro_kappa,
        per_code_kappa=per_code_kappa,
        adjudication_needed=sorted(adjudication_needed),
    )
    return all_annotations, irr_report
