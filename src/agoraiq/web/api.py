"""FastAPI application factory for the local AgoraIQ Web Workbench."""

from __future__ import annotations

import csv
import html
import io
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
from agoraiq.evaluation import evaluate_coding
from agoraiq.llm import detect_live_model
from agoraiq.models import (
    AblationExperimentSpec,
    DiscourseGraph,
    DynamicsModel,
    InterventionStrategy,
    IRRReport,
    SimulationComparisonResult,
    StepStatus,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.pii import ingest_and_redact_corpus
from agoraiq.report_html import render_observatory_html
from agoraiq.simulator import compile_grounded_agents, run_social_simulation
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import (
    ParameterizedWorkflowPlanner,
    _latest_matching_artifact,
    build_intervention_from_params,
)
from agoraiq.ui import TerminalUI
from agoraiq.web.schemas import (
    AblationRequest,
    CompareBranchSpec,
    CompareRequest,
    EvalRequest,
    HealthResponse,
    IngestDatasetRequest,
    IngestDatasetResponse,
    RunRequest,
    SimulatePreviewRequest,
)

_DEFAULT_DATASET = "municipal_ai_hearings"
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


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
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        try:
            resolved = candidate.resolve(strict=False)
        except (OSError, RuntimeError) as exc:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Path traversal rejected: "
                    "unresolvable path or symlink loop."
                ),
            ) from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(
            status_code=403,
            detail=(
                "Path traversal rejected: unresolvable path or symlink loop."
            ),
        ) from exc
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
        try:
            resolved_entry = entry.resolve(strict=True)
        except FileNotFoundError:
            try:
                resolved_entry = entry.resolve(strict=False)
            except (OSError, RuntimeError) as exc:
                raise HTTPException(status_code=403, detail=msg) from exc
        except (OSError, RuntimeError) as exc:
            raise HTTPException(status_code=403, detail=msg) from exc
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
    req: RunRequest | SimulatePreviewRequest | CompareBranchSpec,
) -> dict[str, Any]:
    """Extract intervention parameter dict compatible with tools.py helper."""
    params: dict[str, Any] = {
        "duration_ticks": req.duration_ticks,
        "rewire_bridges": req.rewire_bridges,
    }
    if req.intervention is not None:
        params["intervention"] = req.intervention.model_dump(exclude_none=True)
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
) -> str | None:
    """Safely read an artifact under target_dir/agoraiq_output inside root."""
    if not target_dir:
        return None
    out_dir = Path(str(target_dir)) / "agoraiq_output"
    if workspace_root is not None:
        if out_dir.is_symlink():
            try:
                out_link_resolved = out_dir.resolve()
            except (OSError, RuntimeError) as exc:
                raise HTTPException(
                    status_code=403,
                    detail="Export output directory could not be resolved.",
                ) from exc
            if not out_link_resolved.is_relative_to(workspace_root):
                raise HTTPException(
                    status_code=403,
                    detail="Export output directory escapes workspace root.",
                )
        try:
            out_dir_resolved = out_dir.resolve()
        except (OSError, RuntimeError) as exc:
            raise HTTPException(
                status_code=403,
                detail="Export output directory could not be resolved.",
            ) from exc
        if not out_dir_resolved.is_relative_to(workspace_root):
            return None
    if not out_dir.is_dir():
        return None

    candidate = _latest_matching_artifact(out_dir, filename)
    if not (candidate.exists() or candidate.is_symlink()):
        return None
    if workspace_root is not None:
        try:
            resolved = candidate.resolve()
        except (OSError, RuntimeError) as exc:
            raise HTTPException(
                status_code=403,
                detail="Export artifact path could not be resolved safely.",
            ) from exc
        if not resolved.is_relative_to(workspace_root):
            raise HTTPException(
                status_code=403,
                detail="Export artifact escapes workspace root.",
            )
        if not resolved.is_file():
            return None
        return resolved.read_text(encoding="utf-8")
    if candidate.is_file():
        return candidate.read_text(encoding="utf-8")
    return None


def _build_html_export(
    artifacts: dict[str, Any], workspace_root: Path | None = None
) -> str:
    """Return existing explorer.html or render an air-gapped HTML fallback."""
    disk_html = _read_workspace_artifact(
        artifacts.get("target_directory"),
        "explorer.html",
        workspace_root,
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
        return HTMLResponse(content=_read_static_asset("index.html"))

    @app.get("/static/styles.css")
    def static_styles() -> Response:
        return Response(
            content=_read_static_asset("styles.css"),
            media_type="text/css; charset=utf-8",
        )

    @app.get("/static/app.js")
    def static_script() -> Response:
        return Response(
            content=_read_static_asset("app.js"),
            media_type="application/javascript; charset=utf-8",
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
            ingested = ingest_and_redact_corpus(
                dest_dir, structured=req.structured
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
            )

        if not req.target_directory:
            raise HTTPException(
                status_code=400,
                detail="Provide either dataset_id or target_directory.",
            )
        safe_dir = _resolve_safe_path(root, req.target_directory)
        _assert_no_escaping_symlinks(safe_dir, root)
        try:
            ingested = ingest_and_redact_corpus(
                safe_dir, structured=req.structured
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
        )

    @app.get("/api/runs")
    def api_list_runs(limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 200))
        return [
            r.model_dump(mode="json")
            for r in storage.list_runs(limit=safe_limit)
        ]

    @app.get("/api/runs/{run_id}")
    def api_get_run(run_id: str) -> dict[str, Any]:
        artifacts = storage.get_run_artifacts(run_id)
        if not artifacts:
            raise HTTPException(
                status_code=404, detail=f"Run not found: {run_id}"
            )
        return artifacts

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
                ingest_and_redact_corpus(target_dir)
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
