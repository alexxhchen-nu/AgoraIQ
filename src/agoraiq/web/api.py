"""FastAPI application factory for the local AgoraIQ Web Workbench."""

from __future__ import annotations

import csv
import html
import io
import json
from importlib import resources
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    Response,
)
from rich.console import Console

from agoraiq import __version__
from agoraiq.ablation import run_ablation_study
from agoraiq.codebook import (
    apply_adjudications,
    default_css_codebook,
    discover_inductive_codebook,
    load_codebook,
    run_dual_pass_coding,
)
from agoraiq.datasets import (
    get_builtin_dataset,
    list_builtin_datasets,
    materialize_dataset,
)
from agoraiq.discourse import build_discourse_graph
from agoraiq.evaluation import evaluate_coding
from agoraiq.llm import detect_live_model
from agoraiq.models import (
    AblationExperimentSpec,
    AdjudicationDecision,
    CodingAnnotation,
    DiscourseGraph,
    DynamicsModel,
    InterventionStrategy,
    IRRReport,
    NetworkTopology,
    SimulationComparisonResult,
    StepStatus,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.pii import ingest_and_redact_corpus, ingest_options_from_mapping
from agoraiq.report_html import render_observatory_html
from agoraiq.simulator import compile_grounded_agents, run_social_simulation
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import (
    ParameterizedWorkflowPlanner,
    _escape_jsonl_line,
    _latest_matching_artifact,
    _render_replication_markdown,
    build_intervention_from_params,
    resolve_collision_safe_path,
)
from agoraiq.ui import TerminalUI
from agoraiq.web.schemas import (
    AblationRequest,
    AdjudicationBatchRequest,
    AdjudicationBatchResponse,
    CompareBranchSpec,
    CompareRequest,
    CorpusQualityPayload,
    EvalRequest,
    HealthResponse,
    IngestDatasetRequest,
    IngestDatasetResponse,
    IrbWarningsPayload,
    OcrFallbackPayload,
    ResimulateRequest,
    ResimulateResponse,
    RunRequest,
    SimulatePreviewRequest,
)

_DEFAULT_DATASET = "municipal_ai_hearings"
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_NO_STORE_HEADERS = {"Cache-Control": "no-store"}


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
    name_hits = 0
    if isinstance(warnings, dict):
        name_hits = int(warnings.get("person_name_like", 0) or 0)
    ocr = meta.get("ocr_fallback") or {}
    ocr_count = int(ocr.get("document_count", 0) or 0) if isinstance(
        ocr, dict
    ) else 0
    quality = meta.get("corpus_quality") or {}
    quality_flagged = 0
    if isinstance(quality, dict):
        quality_flagged = int(
            quality.get("document_count_flagged", 0) or 0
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
        if meta.get("irb_warnings") is not None:
            artifacts["irb_warnings"] = meta.get("irb_warnings")
        if meta.get("corpus_quality") is not None:
            artifacts["corpus_quality"] = meta.get("corpus_quality")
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


def _read_static_asset(filename: str) -> str:
    """Load a static SPA asset via importlib.resources with local fallback."""
    try:
        pkg_static = resources.files("agoraiq.web").joinpath("static", filename)
        return pkg_static.read_text(encoding="utf-8")
    except Exception:
        fallback = Path(__file__).resolve().parent / "static" / filename
        return fallback.read_text(encoding="utf-8")


def _static_asset_response(filename: str, media_type: str) -> Response:
    """Return a static SPA asset with Cache-Control: no-store."""
    try:
        content = _read_static_asset(filename)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"Static asset not found: {filename}",
        ) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers=_NO_STORE_HEADERS,
    )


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


def _extract_intervention_params(
    req: (
        RunRequest
        | SimulatePreviewRequest
        | CompareBranchSpec
        | ResimulateRequest
    ),
) -> dict[str, Any]:
    """Extract intervention parameter dict compatible with tools.py helper."""
    duration = req.duration_ticks if req.duration_ticks is not None else 1
    bridges = req.rewire_bridges if req.rewire_bridges is not None else 3
    shock_tick = getattr(req, "shock_tick", None)
    params: dict[str, Any] = {
        "duration_ticks": duration,
        "rewire_bridges": bridges,
    }
    if req.intervention is not None:
        dumped = req.intervention.model_dump(
            mode="json", exclude_none=True, exclude_unset=True
        )
        if "strategy" not in dumped:
            dumped["strategy"] = req.intervention.strategy.value
        if "duration_ticks" not in dumped and req.duration_ticks is not None:
            dumped["duration_ticks"] = req.duration_ticks
        if "rewire_bridges" not in dumped and req.rewire_bridges is not None:
            dumped["rewire_bridges"] = req.rewire_bridges
        if "target_tick" not in dumped and shock_tick is not None:
            dumped["target_tick"] = shock_tick
        params["intervention"] = dumped
    elif shock_tick is not None:
        strat = req.intervention_strategy or InterventionStrategy.FRAMING_SHOCK
        params["intervention"] = {
            "strategy": strat.value,
            "target_tick": shock_tick,
            "duration_ticks": duration,
            "rewire_bridges": bridges,
        }
    elif req.intervention_strategy is not None:
        params["intervention_strategy"] = req.intervention_strategy.value
    return params


def _build_csv_export(artifacts: dict[str, Any]) -> str:
    """Export simulation trajectories or run metadata as a safe CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    sim = artifacts.get("simulation")
    if isinstance(sim, dict):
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
    if not (candidate.exists() or candidate.is_symlink()):
        return None
    target_file: Path
    if workspace_root is not None:
        resolved = _resolve_no_loop(
            candidate, "Export artifact path could not be resolved safely."
        )
        if not resolved.is_relative_to(workspace_root):
            raise HTTPException(
                status_code=403,
                detail="Export artifact escapes workspace root.",
            )
        if not resolved.is_file():
            return None
        target_file = resolved
    elif candidate.is_file():
        target_file = candidate
    else:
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
    target_path = Path(str(target_dir))
    if target_path.is_symlink():
        target_link = _resolve_no_loop(
            target_path, "Run target directory could not be resolved."
        )
        if not target_link.is_relative_to(workspace_root):
            raise HTTPException(
                status_code=403,
                detail="Run target directory escapes workspace root.",
            )
    target_resolved = _resolve_no_loop(
        target_path, "Run target directory could not be resolved."
    )
    if not target_resolved.is_relative_to(workspace_root):
        if require_in_workspace:
            raise HTTPException(
                status_code=403,
                detail="Run target directory escapes workspace root.",
            )
        return None

    out_dir = target_resolved / "agoraiq_output"
    if out_dir.is_symlink():
        out_link = _resolve_no_loop(
            out_dir, "Run output directory could not be resolved."
        )
        if not out_link.is_relative_to(workspace_root):
            raise HTTPException(
                status_code=403,
                detail="Run output directory escapes workspace root.",
            )
    out_resolved = _resolve_no_loop(
        out_dir, "Run output directory could not be resolved."
    )
    if not out_resolved.is_relative_to(workspace_root):
        raise HTTPException(
            status_code=403,
            detail="Run output directory escapes workspace root.",
        )
    return out_resolved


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


def create_app(
    storage: ProvenanceStorage,
    workspace_root: Path | str,
) -> FastAPI:
    """Create and configure the local AgoraIQ FastAPI Web Workbench app."""
    root = Path(workspace_root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="AgoraIQ Web Workbench",
        version=__version__,
        description=(
            "Local interactive Computational Social Science workbench for "
            "qualitative coding, twin-world simulation, evaluation, and "
            "ablation studies."
        ),
    )

    @app.get("/", response_class=HTMLResponse)
    def root_spa() -> HTMLResponse:
        return HTMLResponse(
            content=_read_static_asset("index.html"),
            headers=_NO_STORE_HEADERS,
        )

    @app.get("/static/tokens.css")
    def static_tokens() -> Response:
        return _static_asset_response("tokens.css", "text/css; charset=utf-8")

    @app.get("/static/charts.js")
    def static_charts() -> Response:
        return _static_asset_response(
            "charts.js", "application/javascript; charset=utf-8"
        )

    @app.get("/static/styles.css")
    def static_styles() -> Response:
        return _static_asset_response("styles.css", "text/css; charset=utf-8")

    @app.get("/static/app.js")
    def static_script() -> Response:
        return _static_asset_response(
            "app.js", "application/javascript; charset=utf-8"
        )

    @app.get("/api/health", response_model=HealthResponse)
    def api_health() -> HealthResponse:
        has_key, _ = detect_live_model()
        return HealthResponse(
            version=__version__,
            offline_default=True,
            has_llm_key=has_key,
            workspace=str(root),
        )

    @app.get("/api/datasets")
    def api_datasets() -> list[dict[str, Any]]:
        return [ds.model_dump(mode="json") for ds in list_builtin_datasets()]

    @app.post("/api/datasets/ingest", response_model=IngestDatasetResponse)
    def api_ingest_dataset(req: IngestDatasetRequest) -> IngestDatasetResponse:
        if req.dataset_id:
            try:
                get_builtin_dataset(req.dataset_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            dest_dir = (
                _resolve_safe_path(root, req.target_directory)
                if req.target_directory
                else (root / "datasets" / req.dataset_id)
            )
            _assert_no_escaping_symlinks(dest_dir, root)
            if dest_dir.exists() and not dest_dir.is_dir():
                raise HTTPException(
                    status_code=400,
                    detail=f"Target path is not a directory: {dest_dir}",
                )
            dest_dir.mkdir(parents=True, exist_ok=True)
            materialize_dataset(req.dataset_id, dest_dir)
            ingest_opts = ingest_options_from_mapping(
                req.model_dump(), structured=req.structured
            )
            ingested = ingest_and_redact_corpus(
                dest_dir, options=ingest_opts
            )
            return IngestDatasetResponse(
                dataset_id=req.dataset_id,
                target_directory=str(dest_dir),
                doc_count=ingested["document_count"],
                total_redactions=ingested["total_redactions"],
                redaction_counts=ingested["redaction_breakdown"],
                sample_doc_ids=[
                    str(r["doc_id"]) for r in ingested["records"][:5]
                ],
                irb_warnings=(
                    IrbWarningsPayload.model_validate(
                        ingested["irb_warnings"]
                    )
                    if ingested.get("irb_warnings") is not None
                    else None
                ),
                ocr_fallback=_ocr_fallback_from_ingested(ingested),
                corpus_quality=_corpus_quality_from_ingested(ingested),
            )

        if not req.target_directory:
            raise HTTPException(
                status_code=400,
                detail="Provide either dataset_id or target_directory.",
            )
        safe_dir = _resolve_safe_path(root, req.target_directory)
        _assert_no_escaping_symlinks(safe_dir, root)
        try:
            ingest_opts = ingest_options_from_mapping(
                req.model_dump(), structured=req.structured
            )
            ingested = ingest_and_redact_corpus(
                safe_dir, options=ingest_opts
            )
        except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return IngestDatasetResponse(
            dataset_id=None,
            target_directory=str(safe_dir),
            doc_count=ingested["document_count"],
            total_redactions=ingested["total_redactions"],
            redaction_counts=ingested["redaction_breakdown"],
            sample_doc_ids=[str(r["doc_id"]) for r in ingested["records"][:5]],
            irb_warnings=(
                IrbWarningsPayload.model_validate(ingested["irb_warnings"])
                if ingested.get("irb_warnings") is not None
                else None
            ),
            ocr_fallback=_ocr_fallback_from_ingested(ingested),
            corpus_quality=_corpus_quality_from_ingested(ingested),
        )

    @app.get("/api/runs")
    def api_list_runs(limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 200))
        rows: list[dict[str, Any]] = []
        for run in storage.list_runs(limit=safe_limit):
            payload = run.model_dump(mode="json")
            meta = _load_irb_ingest_meta(run.target_directory, root)
            payload["irb_flags"] = _irb_flags_from_meta(meta)
            rows.append(payload)
        return rows

    @app.get("/api/runs/{run_id}")
    def api_get_run(run_id: str) -> dict[str, Any]:
        artifacts = storage.get_run_artifacts(run_id)
        if not artifacts:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        target_dir = artifacts.get("target_directory")
        artifacts.setdefault("parent_run_id", None)
        artifacts["corpus"] = _load_workspace_jsonl(
            target_dir, "sanitized_corpus.jsonl", root
        )
        corpus_list = (
            artifacts["corpus"]
            if isinstance(artifacts.get("corpus"), list)
            else None
        )
        _attach_irb_fields(
            artifacts, workspace_root=root, corpus=corpus_list
        )
        artifacts["annotations"] = _load_workspace_jsonl(
            target_dir, "qualitative_annotations.jsonl", root
        )
        graph_data = _load_workspace_json(
            target_dir, "discourse_graph.json", root, default=None
        )
        artifacts["graph"] = (
            graph_data if isinstance(graph_data, dict) else None
        )
        agents_data = _load_workspace_json(
            target_dir, "grounded_agents.json", root, default=[]
        )
        artifacts["agents"] = (
            agents_data if isinstance(agents_data, list) else []
        )
        artifacts["adjudications"] = storage.list_adjudications(run_id)
        return artifacts

    @app.get(
        "/api/runs/{run_id}/adjudications",
        response_model=AdjudicationBatchResponse,
    )
    def api_get_adjudications(run_id: str) -> AdjudicationBatchResponse:
        run = storage.get_run(run_id)
        if run is None:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        out_dir = _validate_run_output_dir(
            run.target_directory, root, require_in_workspace=False
        )
        adj_path: str | None = None
        if out_dir is not None:
            dest = _validate_adjudications_file(out_dir, root)
            if dest.is_file():
                adj_path = str(dest)
        rows = storage.list_adjudications(run_id)
        return AdjudicationBatchResponse(
            run_id=run_id,
            adjudications=[
                AdjudicationDecision.model_validate(row) for row in rows
            ],
            adjudications_path=adj_path,
        )

    @app.post(
        "/api/runs/{run_id}/adjudications",
        response_model=AdjudicationBatchResponse,
    )
    def api_save_adjudications(
        run_id: str, req: AdjudicationBatchRequest
    ) -> AdjudicationBatchResponse:
        run = storage.get_run(run_id)
        if run is None:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        out_dir = _validate_run_output_dir(
            run.target_directory, root, require_in_workspace=False
        )
        dest: Path | None = None
        if out_dir is not None:
            dest = _validate_adjudications_file(out_dir, root)

        persisted = storage.upsert_adjudications(run_id, req.adjudications)
        clean_models = [
            AdjudicationDecision.model_validate(row) for row in persisted
        ]
        adj_path: str | None = None
        if dest is not None and out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            payload = {
                "run_id": run_id,
                "adjudications": [
                    item.model_dump(mode="json") for item in clean_models
                ],
            }
            dest.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            adj_path = str(dest)
        return AdjudicationBatchResponse(
            run_id=run_id,
            adjudications=clean_models,
            adjudications_path=adj_path,
        )

    @app.post(
        "/api/runs/{run_id}/resimulate",
        response_model=ResimulateResponse,
    )
    def api_resimulate_run(
        run_id: str, req: ResimulateRequest
    ) -> ResimulateResponse:
        parent_art = storage.get_run_artifacts(run_id)
        if not parent_art:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        parent_target = parent_art.get("target_directory")
        _validate_run_output_dir(
            parent_target, root, require_in_workspace=True
        )
        corpus_raw = _read_workspace_artifact(
            parent_target, "sanitized_corpus.jsonl", root
        )
        ann_raw = _read_workspace_artifact(
            parent_target, "qualitative_annotations.jsonl", root
        )
        if corpus_raw is None or ann_raw is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Parent run is missing sanitized corpus or "
                    "qualitative annotations."
                ),
            )
        try:
            corpus_records = [
                json.loads(line.strip())
                for line in corpus_raw.split("\n")
                if line.strip()
            ]
            raw_anns = [
                json.loads(line.strip())
                for line in ann_raw.split("\n")
                if line.strip()
            ]
            annotations = [
                CodingAnnotation.model_validate(item) for item in raw_anns
            ]
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to parse parent run artifacts: {exc}",
            ) from exc

        if not corpus_records:
            raise HTTPException(
                status_code=400,
                detail="Parent run sanitized corpus is empty.",
            )
        for idx, rec in enumerate(corpus_records):
            if (
                not isinstance(rec, dict)
                or not isinstance(rec.get("doc_id"), str)
                or not rec["doc_id"].strip()
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Invalid corpus record at line {idx + 1}: "
                        "expected JSON object with non-empty 'doc_id'."
                    ),
                )

        adjudications = storage.list_adjudications(run_id)
        adjudicated_anns = apply_adjudications(annotations, adjudications)

        parent_sim = (
            parent_art.get("simulation")
            if isinstance(parent_art.get("simulation"), dict)
            else {}
        )
        topology = req.topology or NetworkTopology(
            parent_art.get("topology", NetworkTopology.ECHO_CHAMBER.value)
        )
        seed = (
            req.seed
            if req.seed is not None
            else int(parent_art.get("seed", 42))
        )
        ticks = (
            req.ticks
            if req.ticks is not None
            else int(parent_sim.get("ticks", 15))
        )
        dynamics_model = req.dynamics_model or DynamicsModel(
            parent_sim.get(
                "dynamics_model", DynamicsModel.HEGSELMANN_KRAUSE.value
            )
        )

        has_interv_override = any(
            v is not None
            for v in (
                req.intervention,
                req.intervention_strategy,
                req.duration_ticks,
                req.rewire_bridges,
                req.shock_tick,
            )
        )
        parent_interv = parent_sim.get("intervention")
        if has_interv_override and isinstance(parent_interv, dict):
            merged: dict[str, Any] = dict(parent_interv)
            if req.intervention is not None:
                dumped = req.intervention.model_dump(
                    mode="json", exclude_none=True, exclude_unset=True
                )
                if (
                    "strategy" in dumped
                    and "name" not in dumped
                    and dumped["strategy"] != merged.get("strategy")
                ):
                    merged.pop("name", None)
                merged.update(dumped)
                if (
                    "duration_ticks" not in dumped
                    and req.duration_ticks is not None
                ):
                    merged["duration_ticks"] = req.duration_ticks
                if (
                    "rewire_bridges" not in dumped
                    and req.rewire_bridges is not None
                ):
                    merged["rewire_bridges"] = req.rewire_bridges
                if "target_tick" not in dumped and req.shock_tick is not None:
                    merged["target_tick"] = req.shock_tick
            else:
                if req.intervention_strategy is not None:
                    if req.intervention_strategy.value != merged.get(
                        "strategy"
                    ):
                        merged.pop("name", None)
                    merged["strategy"] = req.intervention_strategy.value
                if req.duration_ticks is not None:
                    merged["duration_ticks"] = req.duration_ticks
                if req.rewire_bridges is not None:
                    merged["rewire_bridges"] = req.rewire_bridges
                if req.shock_tick is not None:
                    merged["target_tick"] = req.shock_tick
            intervention = build_intervention_from_params(
                {"intervention": merged}, ticks
            )
        elif has_interv_override:
            intervention = build_intervention_from_params(
                _extract_intervention_params(req), ticks
            )
        elif isinstance(parent_interv, dict):
            intervention = build_intervention_from_params(
                {"intervention": parent_interv}, ticks
            )
        else:
            intervention = None

        graph = build_discourse_graph(adjudicated_anns)
        agents = compile_grounded_agents(
            corpus_records, adjudicated_anns, seed=seed
        )
        sim_result = run_social_simulation(
            agents=agents,
            topology=topology,
            ticks=ticks,
            seed=seed,
            intervention=intervention,
            force_offline=req.offline,
            dynamics_model=dynamics_model,
        )

        new_run_id = uuid4().hex[:12]
        child_dir = resolve_collision_safe_path(
            root / "web_runs" / f"resim_{new_run_id}"
        )
        child_out = child_dir / "agoraiq_output"
        child_out.mkdir(parents=True, exist_ok=True)

        parent_irr = parent_art.get("irr")
        try:
            irr = (
                IRRReport.model_validate(parent_irr)
                if isinstance(parent_irr, dict)
                else IRRReport(
                    total_documents=len(corpus_records),
                    total_codes=0,
                    percent_agreement=1.0,
                    cohens_kappa=1.0,
                    per_code_kappa={},
                    adjudication_needed=[],
                )
            )
        except Exception:
            irr = IRRReport(
                total_documents=len(corpus_records),
                total_codes=0,
                percent_agreement=1.0,
                cohens_kappa=1.0,
                per_code_kappa={},
                adjudication_needed=[],
            )

        corpus_dest = resolve_collision_safe_path(
            child_out / "sanitized_corpus.jsonl"
        )
        corpus_lines = [
            _escape_jsonl_line(json.dumps(rec, ensure_ascii=False))
            for rec in corpus_records
        ]
        corpus_dest.write_text(
            "\n".join(corpus_lines) + "\n", encoding="utf-8"
        )

        ann_dest = resolve_collision_safe_path(
            child_out / "qualitative_annotations.jsonl"
        )
        ann_lines = [
            _escape_jsonl_line(a.model_dump_json()) for a in adjudicated_anns
        ]
        ann_dest.write_text(
            ("\n".join(ann_lines) + "\n") if ann_lines else "",
            encoding="utf-8",
        )

        adj_dest = resolve_collision_safe_path(child_out / "adjudications.json")
        adj_dest.write_text(
            json.dumps(
                {
                    "run_id": new_run_id,
                    "parent_run_id": run_id,
                    "adjudications": adjudications,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

        irr_dest = resolve_collision_safe_path(child_out / "irr_report.json")
        irr_dest.write_text(
            irr.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

        graph_dest = resolve_collision_safe_path(
            child_out / "discourse_graph.json"
        )
        graph_dest.write_text(
            graph.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

        edges_dest = resolve_collision_safe_path(
            child_out / "discourse_edges.csv"
        )
        with edges_dest.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                ["source", "target", "edge_type", "weight", "stance"]
            )
            for edge in graph.edges:
                writer.writerow(
                    [
                        _safe_csv_cell(edge.source),
                        _safe_csv_cell(edge.target),
                        _safe_csv_cell(edge.edge_type),
                        edge.weight,
                        edge.stance,
                    ]
                )

        agents_dest = resolve_collision_safe_path(
            child_out / "grounded_agents.json"
        )
        agents_dest.write_text(
            json.dumps(
                [a.model_dump(mode="json") for a in agents],
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

        sim_dest = resolve_collision_safe_path(
            child_out / "simulation_results.json"
        )
        sim_dest.write_text(
            sim_result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )

        report_dest = resolve_collision_safe_path(
            child_out / "replication_report.md"
        )
        report_dest.write_text(
            _render_replication_markdown(irr, graph, agents, sim_result),
            encoding="utf-8",
        )

        html_dest = resolve_collision_safe_path(child_out / "explorer.html")
        html_dest.write_text(
            render_observatory_html(
                corpus_records=corpus_records,
                annotations=adjudicated_anns,
                irr=irr,
                graph=graph,
                agents=agents,
                sim=sim_result,
            ),
            encoding="utf-8",
        )

        storage.create_run(
            goal=f"{parent_art['goal']} [adjudicated re-sim]",
            target_directory=str(child_dir),
            topology=topology.value,
            seed=seed,
            parent_run_id=run_id,
            run_id=new_run_id,
        )
        storage.save_irr_report(new_run_id, irr)
        storage.save_simulation_result(new_run_id, sim_result)
        storage.update_run_status(new_run_id, StepStatus.COMPLETED)

        return ResimulateResponse(
            parent_run_id=run_id,
            new_run_id=new_run_id,
            applied_adjudications=len(adjudications),
            simulation=sim_result.model_dump(mode="json"),
            report_path=str(report_dest),
        )

    @app.post("/api/runs")
    def api_create_run(req: RunRequest) -> dict[str, Any]:
        if req.target_directory:
            target_dir = _resolve_safe_path(root, req.target_directory)
            _assert_no_escaping_symlinks(target_dir, root)
            if target_dir.exists() and not target_dir.is_dir():
                raise HTTPException(
                    status_code=400,
                    detail=f"Target path is not a directory: {target_dir}",
                )
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = root / "web_runs" / f"run_{uuid4().hex[:8]}"
            target_dir.mkdir(parents=True, exist_ok=True)

        cb_str: str | None = None
        if req.codebook_path:
            cb_resolved = _resolve_safe_path(root, req.codebook_path)
            try:
                load_codebook(cb_resolved)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            cb_str = str(cb_resolved)

        dataset_id = req.dataset_id
        if dataset_id:
            try:
                get_builtin_dataset(dataset_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if not (target_dir / f"{dataset_id}.jsonl").exists():
                materialize_dataset(dataset_id, target_dir)
        elif not req.target_directory:
            materialize_dataset(_DEFAULT_DATASET, target_dir)
        else:
            try:
                ingest_opts = ingest_options_from_mapping(req.model_dump())
                ingest_and_redact_corpus(target_dir, options=ingest_opts)
            except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        extra_params: dict[str, Any] = {
            "dynamics_model": req.dynamics_model.value,
            **_extract_intervention_params(req),
        }
        if dataset_id:
            extra_params["dataset_id"] = dataset_id
        if cb_str:
            extra_params["codebook_path"] = cb_str
        if req.inductive:
            extra_params["inductive"] = True
        for key in (
            "text_column",
            "speaker_column",
            "group_column",
            "id_column",
            "sanitize_html",
            "warn_names",
            "redact_names",
        ):
            value = getattr(req, key, None)
            if value is not None:
                extra_params[key] = value

        orchestrator = WorkflowOrchestrator(
            storage=storage,
            planner=ParameterizedWorkflowPlanner(
                force_offline=req.offline, extra_params=extra_params
            ),
            ui=TerminalUI(console=Console(quiet=True)),
        )
        status = orchestrator.execute_goal(
            goal=req.goal,
            target_directory=target_dir,
            auto_approve=True,
            topology=req.topology.value,
            seed=req.seed,
            ticks=req.ticks,
        )
        if status != StepStatus.COMPLETED:
            raise HTTPException(
                status_code=500,
                detail=f"Workflow run finished with status: {status.value}",
            )
        run_id = orchestrator.last_run_id
        if not run_id:
            raise HTTPException(
                status_code=500,
                detail="Run completed but run_id was not recorded.",
            )
        run_artifacts = storage.get_run_artifacts(run_id)
        if not run_artifacts:
            raise HTTPException(
                status_code=500, detail="Run completed but not found in DB."
            )
        target_dir = run_artifacts.get("target_directory")
        corpus = _load_workspace_jsonl(
            target_dir, "sanitized_corpus.jsonl", root
        )
        _attach_irb_fields(
            run_artifacts,
            workspace_root=root,
            corpus=corpus if isinstance(corpus, list) else None,
        )
        return run_artifacts

    @app.post("/api/simulate/preview")
    def api_simulate_preview(req: SimulatePreviewRequest) -> dict[str, Any]:
        records, _ = _load_corpus_records(
            root, req.dataset_id, req.target_directory
        )
        annotations, _ = run_dual_pass_coding(
            records, force_offline=req.offline
        )
        agents = compile_grounded_agents(records, annotations, seed=req.seed)
        intervention = build_intervention_from_params(
            _extract_intervention_params(req), req.ticks
        )
        sim = run_social_simulation(
            agents=agents,
            topology=req.topology,
            ticks=req.ticks,
            seed=req.seed,
            intervention=intervention,
            force_offline=req.offline,
            dynamics_model=req.dynamics_model,
        )
        return sim.model_dump(mode="json")

    @app.post("/api/compare")
    def api_compare(req: CompareRequest) -> dict[str, Any]:
        if req.run_ids is not None:
            if len(req.run_ids) < 2:
                raise HTTPException(
                    status_code=422,
                    detail="At least 2 run_ids are required for comparison.",
                )
            runs_data: list[dict[str, Any]] = []
            deltas: list[float] = []
            for rid in req.run_ids:
                art = storage.get_run_artifacts(rid)
                if not art:
                    raise HTTPException(
                        status_code=404, detail=f"Run not found: {rid}"
                    )
                runs_data.append(art)
                if isinstance(art.get("delta_polarization"), (int, float)):
                    deltas.append(float(art["delta_polarization"]))
            spread = (
                round(max(deltas) - min(deltas), 6)
                if len(deltas) >= 2
                else None
            )
            return {
                "mode": "runs",
                "runs": runs_data,
                "delta_polarization_spread": spread,
            }

        records, source_label = _load_corpus_records(
            root, req.dataset_id, req.target_directory
        )
        annotations, _ = run_dual_pass_coding(records, force_offline=True)
        agents = compile_grounded_agents(records, annotations, seed=req.seed)

        left_spec = req.left or CompareBranchSpec(
            dynamics_model=DynamicsModel.HEGSELMANN_KRAUSE,
            intervention_strategy=InterventionStrategy.FRAMING_SHOCK,
        )
        right_spec = req.right or CompareBranchSpec(
            dynamics_model=DynamicsModel.DEFFUANT_WEISBUCH,
            intervention_strategy=InterventionStrategy.BRIDGE_TIE_INJECTION,
        )

        def _run_branch(
            branch: CompareBranchSpec,
        ) -> SimulationComparisonResult:
            topo = branch.topology or req.topology
            dyn = branch.dynamics_model or DynamicsModel.HEGSELMANN_KRAUSE
            interv = build_intervention_from_params(
                _extract_intervention_params(branch), req.ticks
            )
            return run_social_simulation(
                agents=agents,
                topology=topo,
                ticks=req.ticks,
                seed=req.seed,
                intervention=interv,
                force_offline=True,
                dynamics_model=dyn,
            )

        left_sim = _run_branch(left_spec)
        right_sim = _run_branch(right_spec)
        return {
            "mode": "branches",
            "source": source_label,
            "seed": req.seed,
            "ticks": req.ticks,
            "left": left_sim.model_dump(mode="json"),
            "right": right_sim.model_dump(mode="json"),
            "delta_polarization_diff": round(
                right_sim.delta_polarization - left_sim.delta_polarization, 6
            ),
        }

    @app.post("/api/ablation")
    def api_ablation(req: AblationRequest) -> dict[str, Any]:
        records, source_label = _load_corpus_records(
            root, req.dataset_id, req.target_directory
        )
        annotations, _ = run_dual_pass_coding(
            records, force_offline=req.offline
        )
        spec = AblationExperimentSpec(
            seeds=req.seeds,
            topologies=req.topologies,
            dynamics_models=req.dynamics_models,
            intervention_strategies=req.intervention_strategies,
            include_ungrounded_baseline=req.include_ungrounded_baseline,
            ticks=req.ticks,
        )
        result = run_ablation_study(
            records, annotations, spec, force_offline=req.offline
        )
        storage.record_experiment(
            kind="ablation",
            target_directory=source_label,
            summary=result,
        )
        return result.model_dump(mode="json")

    @app.post("/api/eval")
    def api_eval(req: EvalRequest) -> dict[str, Any]:
        records, source_label = _load_corpus_records(
            root, req.dataset_id, req.target_directory
        )
        if req.codebook_path:
            cb_resolved = _resolve_safe_path(root, req.codebook_path)
            try:
                cb = load_codebook(cb_resolved)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        elif req.inductive:
            cb = discover_inductive_codebook(
                records, force_offline=req.offline, model=req.model
            )
        else:
            cb = default_css_codebook()

        report = evaluate_coding(
            records,
            codebook=cb,
            dataset_id=req.dataset_id,
            force_offline=req.offline,
            model=req.model,
        )
        storage.record_experiment(
            kind="evaluation",
            target_directory=source_label,
            summary=report,
        )
        return report.model_dump(mode="json")

    @app.get("/api/runs/{run_id}/artifacts/irb_name_candidates")
    def api_download_irb_name_candidates(run_id: str) -> Response:
        """Download ``irb_name_candidates.jsonl`` for offline adjudication."""
        run = storage.get_run(run_id)
        if run is None:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        raw = _read_workspace_artifact(
            run.target_directory,
            "irb_name_candidates.jsonl",
            root,
            raise_on_decode_error=True,
        )
        if raw is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "No IRB name candidates artifact for this run. "
                    "Enable warn_names on ingest/run first."
                ),
            )
        return Response(
            content=raw,
            media_type="application/x-ndjson; charset=utf-8",
            headers={
                "Content-Disposition": (
                    'attachment; filename="irb_name_candidates.jsonl"'
                )
            },
        )

    @app.get("/api/runs/{run_id}/export/{fmt}")
    def api_export_run(run_id: str, fmt: str) -> Response:
        artifacts = storage.get_run_artifacts(run_id)
        if not artifacts:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        fmt_norm = fmt.lower().strip()
        if fmt_norm not in {"json", "csv", "html", "markdown", "md"}:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported export format '{fmt}'. "
                    "Use one of: json, csv, html, markdown."
                ),
            )
        if fmt_norm == "json":
            return JSONResponse(content=artifacts)
        if fmt_norm == "csv":
            return PlainTextResponse(
                content=_build_csv_export(artifacts),
                media_type="text/csv; charset=utf-8",
            )
        if fmt_norm == "html":
            return HTMLResponse(
                content=_build_html_export(artifacts, workspace_root=root)
            )

        disk_md = _read_workspace_artifact(
            artifacts.get("target_directory"),
            "replication_report.md",
            root,
            raise_on_decode_error=False,
        )
        if disk_md is not None:
            return PlainTextResponse(
                content=disk_md,
                media_type="text/markdown; charset=utf-8",
            )
        return PlainTextResponse(
            content=_build_markdown_export(artifacts),
            media_type="text/markdown; charset=utf-8",
        )

    return app
