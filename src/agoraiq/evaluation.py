"""Qualitative coding & deliberation evaluation harness (F7)."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path
from typing import Any

from agoraiq.codebook import (
    compute_cohens_kappa,
    default_css_codebook,
    run_dual_pass_coding,
)
from agoraiq.llm import LLMClient
from agoraiq.models import (
    Codebook,
    CodingAnnotation,
    EvaluationReport,
    LLMCallTelemetry,
)
from agoraiq.storage import ProvenanceStorage


def _resolve_collision_safe_path(path: Path) -> Path:
    """Return path if unused, else append _1, _2, ... before suffix."""
    if not (path.exists() or path.is_symlink()):
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not (candidate.exists() or candidate.is_symlink()):
            return candidate
        counter += 1


def _record_text(record: dict[str, Any]) -> str:
    """Return sanitized_text if present on record, otherwise raw text."""
    if "sanitized_text" in record:
        return str(record["sanitized_text"] or "")
    return str(record.get("text", "") or "")


def compute_span_grounding_fidelity(
    corpus_records: list[dict[str, Any]],
    annotations: list[CodingAnnotation],
) -> float:
    """Return fraction of annotations whose quote matches exact text span."""
    if not annotations:
        return 0.0

    doc_texts = {
        str(rec["doc_id"]): _record_text(rec)
        for rec in corpus_records
        if "doc_id" in rec
    }
    valid = 0
    for ann in annotations:
        text = doc_texts.get(ann.doc_id)
        if text is None:
            continue
        if (
            0 <= ann.start_char < ann.end_char <= len(text)
            and text[ann.start_char : ann.end_char] == ann.quote
        ):
            valid += 1
    return round(max(0.0, min(1.0, valid / len(annotations))), 4)


def compute_krippendorffs_alpha(raters: list[list[int]]) -> float:
    """Compute nominal Krippendorff's alpha across >=2 equal-length raters."""
    if len(raters) < 2:
        return 1.0
    n_units = len(raters[0])
    if any(len(r) != n_units for r in raters):
        raise ValueError("All rater sequences must have equal length.")
    if n_units == 0:
        return 1.0

    m_raters = len(raters)
    pair_disagreements = 0
    all_values: list[int] = []

    for unit_idx in range(n_units):
        vals = [r[unit_idx] for r in raters]
        all_values.extend(vals)
        for i in range(m_raters):
            for j in range(m_raters):
                if vals[i] != vals[j]:
                    pair_disagreements += 1

    total_unit_pairs = n_units * m_raters * (m_raters - 1)
    d_o = pair_disagreements / total_unit_pairs

    total_ratings = len(all_values)
    if total_ratings <= 1:
        return 1.0
    counts = Counter(all_values)
    total_all_pairs = total_ratings * (total_ratings - 1)
    agree_all_pairs = sum(c * (c - 1) for c in counts.values())
    d_e = (total_all_pairs - agree_all_pairs) / total_all_pairs

    if d_e < 1e-12:
        return 1.0 if d_o < 1e-12 else 0.0

    alpha = 1.0 - (d_o / d_e)
    return max(-1.0, min(1.0, round(alpha, 4)))


def _compute_binary_f1(
    reference: list[int], predicted: list[int]
) -> tuple[float, int, int, int]:
    """Compute (f1, tp, fp, fn) for binary reference vs. predicted vectors."""
    tp = sum(1 for r, p in zip(reference, predicted) if r == 1 and p == 1)
    fp = sum(1 for r, p in zip(reference, predicted) if r == 0 and p == 1)
    fn = sum(1 for r, p in zip(reference, predicted) if r == 1 and p == 0)
    denom = (2 * tp) + fp + fn
    f1 = round((2 * tp) / denom, 4) if denom > 0 else 0.0
    return f1, tp, fp, fn


def _parse_finite_float(val: Any) -> float | None:
    """Parse finite float from int/float/numeric string, rejecting bools."""
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        fval = float(val)
        return fval if math.isfinite(fval) else None
    if isinstance(val, str):
        cleaned = val.strip()
        if not cleaned:
            return None
        try:
            fval = float(cleaned)
        except ValueError:
            return None
        return fval if math.isfinite(fval) else None
    return None


def _extract_numeric_stance(record: dict[str, Any]) -> float | None:
    """Return finite numeric gold_stance / stance from record or metadata."""
    for key in ("gold_stance", "stance"):
        parsed = _parse_finite_float(record.get(key))
        if parsed is not None:
            return parsed
    meta = record.get("metadata")
    if isinstance(meta, dict):
        for key in ("gold_stance", "stance"):
            parsed = _parse_finite_float(meta.get(key))
            if parsed is not None:
                return parsed
    return None


def _normalize_eval_records(
    corpus_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate unique doc_ids and guarantee sanitized_text on each record."""
    normalized: list[dict[str, Any]] = []
    seen_doc_ids: set[str] = set()
    for idx, rec in enumerate(corpus_records):
        raw_id = rec.get("doc_id")
        if raw_id is None or not str(raw_id).strip():
            msg = f"Corpus record at index {idx} is missing a valid 'doc_id'."
            raise ValueError(msg)
        doc_id = str(raw_id).strip()
        if doc_id in seen_doc_ids:
            msg = f"Duplicate doc_id in evaluation corpus: {doc_id}"
            raise ValueError(msg)
        seen_doc_ids.add(doc_id)

        rec_copy = dict(rec)
        rec_copy["doc_id"] = doc_id
        if "sanitized_text" not in rec_copy:
            rec_copy["sanitized_text"] = _record_text(rec_copy)
        normalized.append(rec_copy)
    return normalized


def _collect_code_universe(
    codebook: Codebook,
    records: list[dict[str, Any]],
    annotations: list[CodingAnnotation],
) -> list[str]:
    """Return sorted union of codebook, gold, and predicted code IDs."""
    code_universe: set[str] = {c.code_id for c in codebook.codes}
    for rec in records:
        raw_gold = rec.get("gold_codes")
        if not isinstance(raw_gold, list):
            continue
        for cid in raw_gold:
            if isinstance(cid, str) and cid.strip():
                code_universe.add(cid.strip())
    for ann in annotations:
        code_universe.add(ann.code_id)
    return sorted(code_universe)


def _index_annotations_by_doc(
    doc_ids: list[str],
    annotations: list[CodingAnnotation],
) -> dict[str, set[str]]:
    """Group annotation code_ids by doc_id restricted to doc_ids."""
    by_doc: dict[str, set[str]] = {d: set() for d in doc_ids}
    for ann in annotations:
        if ann.doc_id in by_doc:
            by_doc[ann.doc_id].add(ann.code_id)
    return by_doc


def _build_doc_code_sets(
    records: list[dict[str, Any]],
    annotations: list[CodingAnnotation],
    coder_a_anns: list[CodingAnnotation],
    coder_b_anns: list[CodingAnnotation],
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Build (reference, predicted) code sets per document."""
    doc_ids = [str(rec["doc_id"]) for rec in records]
    has_gold = any(
        isinstance(rec.get("gold_codes"), list) and len(rec["gold_codes"]) > 0
        for rec in records
    )
    if has_gold:
        ref_by_doc = {
            str(rec["doc_id"]): {
                str(c).strip()
                for c in (rec.get("gold_codes") or [])
                if str(c).strip()
            }
            for rec in records
        }
        pred_source = coder_a_anns or annotations
        return ref_by_doc, _index_annotations_by_doc(doc_ids, pred_source)

    ref_source = coder_a_anns or annotations
    pred_source = coder_b_anns or ref_source
    return (
        _index_annotations_by_doc(doc_ids, ref_source),
        _index_annotations_by_doc(doc_ids, pred_source),
    )


def _score_multilabel_f1(
    doc_ids: list[str],
    sorted_codes: list[str],
    ref_by_doc: dict[str, set[str]],
    pred_by_doc: dict[str, set[str]],
) -> tuple[dict[str, float], float, float, list[int], list[int]]:
    """Compute per-code F1, macro/micro F1, and flattened binary vectors."""
    per_code_f1: dict[str, float] = {}
    overall_ref: list[int] = []
    overall_pred: list[int] = []
    total_tp = 0
    total_fp = 0
    total_fn = 0

    for code_id in sorted_codes:
        vec_ref = [1 if code_id in ref_by_doc[d] else 0 for d in doc_ids]
        vec_pred = [1 if code_id in pred_by_doc[d] else 0 for d in doc_ids]
        code_f1, tp, fp, fn = _compute_binary_f1(vec_ref, vec_pred)
        per_code_f1[code_id] = code_f1
        total_tp += tp
        total_fp += fp
        total_fn += fn
        overall_ref.extend(vec_ref)
        overall_pred.extend(vec_pred)

    macro_f1 = (
        round(sum(per_code_f1.values()) / len(per_code_f1), 4)
        if per_code_f1
        else 0.0
    )
    micro_denom = (2 * total_tp) + total_fp + total_fn
    micro_f1 = (
        round((2 * total_tp) / micro_denom, 4) if micro_denom > 0 else 0.0
    )
    return per_code_f1, macro_f1, micro_f1, overall_ref, overall_pred


def _compute_stance_mae(
    records: list[dict[str, Any]],
    stance_source: list[CodingAnnotation],
) -> float | None:
    """Compute mean absolute stance error when numeric gold stances exist."""
    stances_by_doc: dict[str, list[float]] = {}
    for ann in stance_source:
        stances_by_doc.setdefault(ann.doc_id, []).append(ann.stance)

    abs_errors: list[float] = []
    for rec in records:
        gold_stance = _extract_numeric_stance(rec)
        if gold_stance is None:
            continue
        doc_stances = stances_by_doc.get(str(rec["doc_id"]), [])
        if doc_stances:
            pred_mean = sum(doc_stances) / len(doc_stances)
            abs_errors.append(abs(pred_mean - gold_stance))
    if not abs_errors:
        return None
    return round(max(0.0, sum(abs_errors) / len(abs_errors)), 4)


def _empty_evaluation_report(
    *,
    dataset_id: str | None,
    annotations: list[CodingAnnotation] | None,
    force_offline: bool,
) -> EvaluationReport:
    """Build a default EvaluationReport when corpus_records is empty."""
    if annotations is not None:
        empty_mode = "precomputed"
    elif force_offline:
        empty_mode = "offline"
    else:
        empty_mode = "live_llm"
    return EvaluationReport(
        dataset_id=dataset_id,
        mode=empty_mode,
        macro_f1=0.0,
        micro_f1=0.0,
        cohens_kappa=1.0,
        krippendorffs_alpha=1.0,
        stance_mae=None,
        span_grounding_fidelity=0.0,
        per_code_f1={},
        telemetry=[],
        num_docs=0,
        num_annotations=0,
    )


def _resolve_eval_annotations(
    normalized_records: list[dict[str, Any]],
    *,
    codebook: Codebook,
    annotations: list[CodingAnnotation] | None,
    force_offline: bool,
    model: str | None,
    llm_client: LLMClient | None,
) -> tuple[list[CodingAnnotation], str, list[LLMCallTelemetry]]:
    """Return (active_annotations, mode, telemetry) for evaluation."""
    if annotations is not None:
        return list(annotations), "precomputed", []

    telemetry: list[LLMCallTelemetry] = []
    active_annotations, _ = run_dual_pass_coding(
        normalized_records,
        codebook=codebook,
        force_offline=force_offline,
        model=model,
        llm_client=llm_client,
        telemetry_sink=telemetry,
    )
    used_live = not force_offline and any(
        not item.used_fallback for item in telemetry
    )
    mode = "live_llm" if used_live else "offline"
    return active_annotations, mode, telemetry


def evaluate_coding(
    corpus_records: list[dict[str, Any]],
    *,
    codebook: Codebook | None = None,
    annotations: list[CodingAnnotation] | None = None,
    dataset_id: str | None = None,
    force_offline: bool = True,
    model: str | None = None,
    llm_client: LLMClient | None = None,
) -> EvaluationReport:
    """Evaluate coding accuracy, agreement, stance MAE, and span grounding.

    When corpus records include ``gold_codes``, evaluates predicted codes
    against gold labels. When ``gold_codes`` are absent, falls back to
    dual-pass inter-rater evaluation (``coder_a`` vs. ``coder_b``).
    """
    if not corpus_records:
        return _empty_evaluation_report(
            dataset_id=dataset_id,
            annotations=annotations,
            force_offline=force_offline,
        )

    active_codebook = codebook or default_css_codebook()
    normalized_records = _normalize_eval_records(corpus_records)
    active_annotations, mode, telemetry = _resolve_eval_annotations(
        normalized_records,
        codebook=active_codebook,
        annotations=annotations,
        force_offline=force_offline,
        model=model,
        llm_client=llm_client,
    )

    doc_ids = [str(rec["doc_id"]) for rec in normalized_records]
    sorted_codes = _collect_code_universe(
        active_codebook, normalized_records, active_annotations
    )
    coder_a_anns = [a for a in active_annotations if a.coder_id == "coder_a"]
    coder_b_anns = [a for a in active_annotations if a.coder_id == "coder_b"]

    ref_by_doc, pred_by_doc = _build_doc_code_sets(
        normalized_records, active_annotations, coder_a_anns, coder_b_anns
    )
    per_code_f1, macro_f1, micro_f1, overall_ref, overall_pred = (
        _score_multilabel_f1(doc_ids, sorted_codes, ref_by_doc, pred_by_doc)
    )
    kappa = compute_cohens_kappa(overall_ref, overall_pred)
    alpha = compute_krippendorffs_alpha([overall_ref, overall_pred])
    stance_mae = _compute_stance_mae(
        normalized_records, coder_a_anns or active_annotations
    )
    fidelity = compute_span_grounding_fidelity(
        normalized_records, active_annotations
    )

    return EvaluationReport(
        dataset_id=dataset_id,
        mode=mode,
        macro_f1=max(0.0, min(1.0, macro_f1)),
        micro_f1=max(0.0, min(1.0, micro_f1)),
        cohens_kappa=max(-1.0, min(1.0, kappa)),
        krippendorffs_alpha=max(-1.0, min(1.0, alpha)),
        stance_mae=stance_mae,
        span_grounding_fidelity=max(0.0, min(1.0, fidelity)),
        per_code_f1=per_code_f1,
        telemetry=telemetry,
        num_docs=len(normalized_records),
        num_annotations=len(active_annotations),
    )


def write_evaluation_report(
    report: EvaluationReport,
    output_dir: Path | str,
    *,
    storage: ProvenanceStorage | None = None,
    target_directory: str | None = None,
) -> Path:
    """Write collision-safe evaluation_report.json and optionally record run."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = _resolve_collision_safe_path(out_dir / "evaluation_report.json")
    out_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    if storage is not None:
        storage.record_experiment(
            "evaluation",
            target_directory or str(out_dir.resolve()),
            report,
        )
    return out_path
