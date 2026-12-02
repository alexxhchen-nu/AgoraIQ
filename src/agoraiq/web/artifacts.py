"""Path safety, workspace artifact I/O, IRB metadata, and export builders."""

from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from agoraiq.datasets import get_builtin_dataset
from agoraiq.models import (
    DiscourseGraph,
    IRRReport,
    SimulationComparisonResult,
)
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.report_html import render_observatory_html
from agoraiq.tools import _latest_matching_artifact
from agoraiq.web.schemas import CorpusQualityPayload, OcrFallbackPayload

_DEFAULT_DATASET = "municipal_ai_hearings"
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _corpus_quality_from_ingested(
    ingested: dict[str, Any],
) -> CorpusQualityPayload | None:
    """Parse optional corpus_quality rollup from ingest payload."""
    raw = ingested.get("corpus_quality")
    if not isinstance(raw, dict):
        return None
    flagged = int(raw.get("document_count_flagged", 0) or 0)
    if flagged <= 0 and not (raw.get("by_doc") or raw.get("by_code")):
        return None
    return CorpusQualityPayload.model_validate(raw)


def _ocr_fallback_from_ingested(
    ingested: dict[str, Any],
) -> OcrFallbackPayload | None:
    """Map ingest payload OCR stats into the API DTO (omit when unused)."""
    raw = ingested.get("ocr_fallback")
    if not isinstance(raw, dict):
        return None
    count = int(raw.get("document_count", 0) or 0)
    if count <= 0:
        return None
    doc_ids = [str(d) for d in (raw.get("doc_ids") or [])]
    return OcrFallbackPayload(document_count=count, doc_ids=doc_ids)


def _ocr_fallback_from_corpus(
    records: list[dict[str, Any]] | None,
) -> dict[str, Any] | None:
    """Derive OCR badge payload from corpus ``extract_method`` fields."""
    if not records:
        return None
    ocr_ids = [
        str(rec.get("doc_id", ""))
        for rec in records
        if str(rec.get("extract_method", "")) == "pdf_ocr"
    ]
    ocr_ids = [d for d in ocr_ids if d]
    if not ocr_ids:
        return None
    return {"document_count": len(ocr_ids), "doc_ids": ocr_ids}


def _load_irb_ingest_meta(
    target_dir: str | None, workspace_root: Path
) -> dict[str, Any] | None:
    """Load optional ``irb_ingest_meta.json`` written by the ingest step."""
    raw = _load_workspace_json(
        target_dir, "irb_ingest_meta.json", workspace_root, default=None
    )
    return raw if isinstance(raw, dict) else None


def _irb_flags_from_meta(meta: dict[str, Any] | None) -> dict[str, Any]:
    """Compact ledger flags derived from ingest meta."""
    if not meta:
        return {
            "warn_names": False,
            "redact_names": False,
            "ocr_count": 0,
            "name_hits": 0,
            "has_candidates": False,
            "quality_flagged": 0,
        }
    warnings = meta.get("irb_warnings")
    name_hits = (
        int(warnings.get("person_name_like", 0) or 0)
        if isinstance(warnings, dict)
        else 0
    )
    ocr = meta.get("ocr_fallback") or {}
    ocr_count = (
        int(ocr.get("document_count", 0) or 0)
        if isinstance(ocr, dict)
        else 0
    )
    quality = meta.get("corpus_quality") or {}
    quality_flagged = (
        int(quality.get("document_count_flagged", 0) or 0)
        if isinstance(quality, dict)
        else 0
    )
    return {
        "warn_names": bool(meta.get("warn_names")),
        "redact_names": bool(meta.get("redact_names")),
        "ocr_count": ocr_count,
        "name_hits": name_hits,
        "has_candidates": bool(meta.get("irb_name_candidates_path")),
        "quality_flagged": quality_flagged,
    }


def _attach_irb_fields(
    artifacts: dict[str, Any],
    *,
    workspace_root: Path,
    corpus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Attach IRB meta, warnings, OCR fallback, and compact flags."""
    meta = _load_irb_ingest_meta(
        artifacts.get("target_directory"), workspace_root
    )
    if meta is not None:
        artifacts["irb_ingest_meta"] = meta
        for key in ("irb_warnings", "corpus_quality"):
            if meta.get(key) is not None:
                artifacts[key] = meta.get(key)
        if meta.get("irb_name_candidates_path"):
            artifacts["irb_name_candidates_path"] = meta.get(
                "irb_name_candidates_path"
            )
        ocr_meta = meta.get("ocr_fallback")
        if (
            isinstance(ocr_meta, dict)
            and int(ocr_meta.get("document_count", 0) or 0) > 0
        ):
            artifacts["ocr_fallback"] = ocr_meta
    if "ocr_fallback" not in artifacts:
        ocr_from_corpus = _ocr_fallback_from_corpus(corpus)
        if ocr_from_corpus is not None:
            artifacts["ocr_fallback"] = ocr_from_corpus
    artifacts["irb_flags"] = _irb_flags_from_meta(meta)
    return artifacts


def _safe_csv_cell(val: Any) -> str:
    """Neutralize spreadsheet formula injection on non-numeric CSV cells."""
    if isinstance(val, (int, float)):
        return str(val)
    text = str(val)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def _resolve_no_loop(path: Path, detail: str) -> Path:
    """Resolve path, rejecting symlink loops on both Python 3.12 and 3.13+."""
    try:
        return path.resolve(strict=True)
    except FileNotFoundError:
        try:
            return path.resolve(strict=False)
        except (OSError, RuntimeError) as exc:
            raise HTTPException(status_code=403, detail=detail) from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(status_code=403, detail=detail) from exc


def _resolve_safe_path(workspace_root: Path, raw_path: str) -> Path:
    """Resolve raw_path within workspace_root, rejecting any traversal."""
    if "\x00" in raw_path or not raw_path.strip():
        raise HTTPException(
            status_code=400, detail="Invalid empty or null path."
        )
    root = workspace_root.resolve()
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = _resolve_no_loop(
        candidate,
        "Path traversal rejected: unresolvable path or symlink loop.",
    )
    if not resolved.is_relative_to(root):
        raise HTTPException(
            status_code=403,
            detail="Path traversal rejected: path escapes workspace root.",
        )
    return resolved


def _assert_no_escaping_symlinks(directory: Path, root: Path) -> None:
    """Reject any nested symlink resolving outside workspace root."""
    if not directory.is_dir():
        return
    resolved_root = root.resolve()
    msg = "Directory contains a symlink escaping workspace root."
    try:
        entries = list(directory.rglob("*"))
    except OSError as exc:
        raise HTTPException(status_code=403, detail=msg) from exc
    for entry in entries:
        resolved_entry = _resolve_no_loop(entry, msg)
        if not resolved_entry.is_relative_to(resolved_root):
            raise HTTPException(status_code=403, detail=msg)


def _load_corpus_records(
    workspace_root: Path,
    dataset_id: str | None,
    target_directory: str | None,
) -> tuple[list[dict[str, Any]], str]:
    """Load corpus records from a built-in dataset or safe local directory."""
    if dataset_id:
        try:
            return get_builtin_dataset(dataset_id), dataset_id
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if target_directory:
        safe_dir = _resolve_safe_path(workspace_root, target_directory)
        _assert_no_escaping_symlinks(safe_dir, workspace_root)
        try:
            ingested = ingest_and_redact_corpus(safe_dir)
        except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return ingested["records"], str(safe_dir)

    return get_builtin_dataset(_DEFAULT_DATASET), _DEFAULT_DATASET


def _collect_trajectory_rows(sim: dict[str, Any]) -> list[list[Any]]:
    """Collect CSV rows from baseline and counterfactual trajectories."""
    rows: list[list[Any]] = []
    for branch_key, label in (
        ("baseline_trajectory", "baseline"),
        ("counterfactual_trajectory", "counterfactual"),
    ):
        traj = sim.get(branch_key)
        if not isinstance(traj, list):
            continue
        for pt in traj:
            if not isinstance(pt, dict):
                continue
            rows.append(
                [
                    pt.get("tick", 0),
                    _safe_csv_cell(label),
                    pt.get("mean_opinion", 0.0),
                    pt.get("opinion_std", 0.0),
                    pt.get("polarization_index", 0.0),
                    pt.get("consensus_clusters", 0),
                    pt.get("active_edges", 0),
                ]
            )
    return rows


def _build_csv_export(artifacts: dict[str, Any]) -> str:
    """Export simulation trajectories or run metadata as a safe CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    sim = artifacts.get("simulation")
    if isinstance(sim, dict):
        rows = _collect_trajectory_rows(sim)
        if rows:
            writer.writerow(
                [
                    "tick",
                    "branch",
                    "mean_opinion",
                    "opinion_std",
                    "polarization_index",
                    "consensus_clusters",
                    "active_edges",
                ]
            )
            writer.writerows(rows)
            return buf.getvalue()

    writer.writerow(["run_id", "status", "topology", "seed", "goal"])
    writer.writerow(
        [
            _safe_csv_cell(artifacts.get("run_id", "")),
            _safe_csv_cell(artifacts.get("status", "")),
            _safe_csv_cell(artifacts.get("topology", "")),
            artifacts.get("seed", 42),
            _safe_csv_cell(artifacts.get("goal", "")),
        ]
    )
    return buf.getvalue()


def _build_markdown_export(artifacts: dict[str, Any]) -> str:
    """Build a fallback Markdown summary from SQLite run artifacts."""
    lines = [
        f"# AgoraIQ Run Export: `{artifacts.get('run_id', '')}`",
        "",
        f"- **Goal**: {artifacts.get('goal', '')}",
        f"- **Status**: `{artifacts.get('status', '')}`",
        f"- **Topology**: `{artifacts.get('topology', '')}`",
        f"- **Seed**: `{artifacts.get('seed', '')}`",
        f"- **Cohen's Kappa**: `{artifacts.get('cohens_kappa')}`",
        f"- **Delta Polarization**: `{artifacts.get('delta_polarization')}`",
        "",
    ]
    sim = artifacts.get("simulation")
    if isinstance(sim, dict):
        lines.append(f"- **Summary**: {sim.get('summary', '')}")
    return "\n".join(lines) + "\n"


def _resolve_artifact_file(
    candidate: Path, workspace_root: Path | None
) -> Path | None:
    """Resolve and validate an artifact file candidate inside workspace_root."""
    if not (candidate.exists() or candidate.is_symlink()):
        return None
    if workspace_root is None:
        return candidate if candidate.is_file() else None
    resolved = _resolve_no_loop(
        candidate, "Export artifact path could not be resolved safely."
    )
    if not resolved.is_relative_to(workspace_root):
        raise HTTPException(
            status_code=403,
            detail="Export artifact escapes workspace root.",
        )
    return resolved if resolved.is_file() else None


def _read_workspace_artifact(
    target_dir: str | None,
    filename: str,
    workspace_root: Path | None,
    *,
    raise_on_decode_error: bool = True,
) -> str | None:
    """Safely read an artifact under target_dir/agoraiq_output inside root."""
    if not target_dir:
        return None
    if workspace_root is not None:
        out_dir = _validate_run_output_dir(
            target_dir, workspace_root, require_in_workspace=False
        )
        if out_dir is None:
            return None
    else:
        out_dir = Path(str(target_dir)) / "agoraiq_output"
    if not out_dir.is_dir():
        return None

    candidate = _latest_matching_artifact(out_dir, filename)
    target_file = _resolve_artifact_file(candidate, workspace_root)
    if target_file is None:
        return None
    try:
        return target_file.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        if raise_on_decode_error:
            raise HTTPException(
                status_code=400,
                detail=f"Artifact '{filename}' contains invalid UTF-8.",
            ) from exc
        return None


def _check_path_within_workspace(
    path: Path,
    workspace_root: Path,
    *,
    unresolvable_detail: str,
    escape_detail: str,
    require_in_workspace: bool = True,
) -> Path | None:
    """Verify symlink and resolved path stay within workspace_root."""
    if path.is_symlink():
        link_resolved = _resolve_no_loop(path, unresolvable_detail)
        if not link_resolved.is_relative_to(workspace_root):
            raise HTTPException(status_code=403, detail=escape_detail)
    resolved = _resolve_no_loop(path, unresolvable_detail)
    if not resolved.is_relative_to(workspace_root):
        if require_in_workspace:
            raise HTTPException(status_code=403, detail=escape_detail)
        return None
    return resolved


def _validate_run_output_dir(
    target_dir: str | None,
    workspace_root: Path,
    *,
    require_in_workspace: bool = False,
) -> Path | None:
    """Validate target_dir/agoraiq_output stays inside workspace_root."""
    if not target_dir:
        if require_in_workspace:
            raise HTTPException(
                status_code=400, detail="Run has no target_directory."
            )
        return None
    target_resolved = _check_path_within_workspace(
        Path(str(target_dir)),
        workspace_root,
        unresolvable_detail="Run target directory could not be resolved.",
        escape_detail="Run target directory escapes workspace root.",
        require_in_workspace=require_in_workspace,
    )
    if target_resolved is None:
        return None
    return _check_path_within_workspace(
        target_resolved / "agoraiq_output",
        workspace_root,
        unresolvable_detail="Run output directory could not be resolved.",
        escape_detail="Run output directory escapes workspace root.",
        require_in_workspace=True,
    )


def _validate_adjudications_file(out_dir: Path, workspace_root: Path) -> Path:
    """Validate adjudications.json path inside out_dir against escapes."""
    if out_dir.exists() and not out_dir.is_dir():
        raise HTTPException(
            status_code=403, detail="Run output path is not a directory."
        )
    dest = out_dir / "adjudications.json"
    if dest.is_symlink():
        dest_resolved = _resolve_no_loop(
            dest, "Adjudications artifact path could not be resolved."
        )
        if not dest_resolved.is_relative_to(workspace_root):
            raise HTTPException(
                status_code=403,
                detail="Adjudications artifact escapes workspace root.",
            )
    if dest.exists() and dest.is_dir():
        raise HTTPException(
            status_code=400,
            detail="Adjudications artifact path is a directory.",
        )
    return dest


def _load_workspace_jsonl(
    target_dir: str | None,
    filename: str,
    workspace_root: Path,
) -> list[dict[str, Any]]:
    """Safely load a JSONL artifact inside workspace_root, else []."""
    raw = _read_workspace_artifact(
        target_dir, filename, workspace_root, raise_on_decode_error=False
    )
    if raw is None:
        return []
    records: list[dict[str, Any]] = []
    for line in raw.split("\n"):
        cleaned = line.strip()
        if not cleaned:
            continue
        try:
            item = json.loads(cleaned)
        except (json.JSONDecodeError, ValueError, TypeError):
            return []
        if isinstance(item, dict):
            records.append(item)
    return records


def _load_workspace_json(
    target_dir: str | None,
    filename: str,
    workspace_root: Path,
    default: Any,
) -> Any:
    """Safely load a JSON artifact inside workspace_root, else default."""
    raw = _read_workspace_artifact(
        target_dir, filename, workspace_root, raise_on_decode_error=False
    )
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError, TypeError):
        return default


def _build_html_export(
    artifacts: dict[str, Any], workspace_root: Path | None = None
) -> str:
    """Return existing explorer.html or render an air-gapped HTML fallback."""
    disk_html = _read_workspace_artifact(
        artifacts.get("target_directory"),
        "explorer.html",
        workspace_root,
        raise_on_decode_error=False,
    )
    if disk_html is not None:
        return disk_html

    irr_data = artifacts.get("irr")
    sim_data = artifacts.get("simulation")
    if isinstance(irr_data, dict) and isinstance(sim_data, dict):
        try:
            return render_observatory_html(
                corpus_records=[],
                annotations=[],
                irr=IRRReport.model_validate(irr_data),
                graph=DiscourseGraph(nodes=[], edges=[]),
                agents=[],
                sim=SimulationComparisonResult.model_validate(sim_data),
            )
        except Exception:
            pass
    safe_run_id = html.escape(str(artifacts.get("run_id", "")), quote=True)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>AgoraIQ Run {safe_run_id}</title></head>"
        f"<body><h1>AgoraIQ Run {safe_run_id}</h1></body></html>"
    )
