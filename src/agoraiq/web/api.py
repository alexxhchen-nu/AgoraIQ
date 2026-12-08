"""FastAPI application factory for the local AgoraIQ Web Workbench."""

from __future__ import annotations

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
from agoraiq.jobs import JobHooks
from agoraiq.llm import detect_live_model
from agoraiq.models import (
    AblationExperimentSpec,
    AdjudicationDecision,
    DynamicsModel,
    InterventionStrategy,
    NetworkTopology,
    SimulationComparisonResult,
    StepStatus,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.pii import ingest_and_redact_corpus, ingest_options_from_mapping
from agoraiq.simulator import compile_grounded_agents, run_social_simulation
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import (
    ParameterizedWorkflowPlanner,
    build_intervention_from_params,
    resolve_collision_safe_path,
)
from agoraiq.ui import TerminalUI
from agoraiq.web.artifacts import (
    _assert_no_escaping_symlinks,
    _attach_irb_fields,
    _build_csv_export,
    _build_html_export,
    _build_markdown_export,
    _corpus_quality_from_ingested,
    _irb_flags_from_meta,
    _load_corpus_records,
    _load_irb_ingest_meta,
    _load_workspace_json,
    _load_workspace_jsonl,
    _ocr_fallback_from_ingested,
    _read_workspace_artifact,
    _resolve_safe_path,
    _safe_csv_cell,
    _validate_adjudications_file,
    _validate_run_output_dir,
)
from agoraiq.web.jobs_routes import register_job_routes
from agoraiq.web.runs import (
    _build_run_extra_params,
    _extract_intervention_params,
    _load_parent_resim_inputs,
    _prepare_run_corpus,
    _prepare_run_target_dir,
    _resolve_parent_irr,
    _resolve_resim_intervention,
    _resolve_run_codebook,
    _write_resim_artifacts,
)
from agoraiq.web.schemas import (
    AblationRequest,
    AdjudicationBatchRequest,
    AdjudicationBatchResponse,
    CompareBranchSpec,
    CompareRequest,
    EvalRequest,
    HealthResponse,
    IngestDatasetRequest,
    IngestDatasetResponse,
    IrbWarningsPayload,
    ResimulateRequest,
    ResimulateResponse,
    RunRequest,
    SimulatePreviewRequest,
)
from agoraiq.web.sources_routes import register_source_routes
from agoraiq.web.studies_routes import register_study_routes
from agoraiq.web.study_sources_routes import register_study_sources_routes

__all__ = ["_safe_csv_cell", "create_app"]

_NO_STORE_HEADERS = {"Cache-Control": "no-store"}


# Built files of the Study-centred interface (frontend/, `npm run build`).
_NEXT_ASSETS = {
    "app.js": "application/javascript; charset=utf-8",
    "app.css": "text/css; charset=utf-8",
}

_ALLOWED_FONTS = {
    "instrument-serif-400.woff2",
    "instrument-serif-400-italic.woff2",
    "inter-tight-400.woff2",
    "inter-tight-600.woff2",
    "inter-tight-700.woff2",
}


# Workbench layout sheets in cascade order; index.html links them in this
# order after tokens.css. Anything not listed is a 404.
_WORKBENCH_STYLES = (
    "shell.css",
    "studio.css",
    "views-observatory-network.css",
    "views-adjudication-lab.css",
    "surfaces.css",
    "icons.css",
)


def _read_static_font(filename: str) -> bytes:
    """Load an allowlisted self-hosted woff2 font file."""
    if filename not in _ALLOWED_FONTS:
        raise FileNotFoundError(filename)
    try:
        pkg_font = resources.files("agoraiq.web").joinpath(
            "static", "fonts", filename
        )
        return pkg_font.read_bytes()
    except Exception:
        fallback = (
            Path(__file__).resolve().parent / "static" / "fonts" / filename
        )
        return fallback.read_bytes()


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


def _ingest_response_from_result(
    dataset_id: str | None,
    target_dir: Path,
    ingested: dict[str, Any],
) -> IngestDatasetResponse:
    """Build IngestDatasetResponse from an ingest_and_redact_corpus result."""
    return IngestDatasetResponse(
        dataset_id=dataset_id,
        target_directory=str(target_dir),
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


def create_app(
    storage: ProvenanceStorage,
    workspace_root: Path | str,
    studies_root: Path | None = None,
    job_hooks: JobHooks | None = None,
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

    @app.get("/next", response_class=HTMLResponse)
    def next_spa() -> HTMLResponse:
        """The Study-centred interface, served beside the old Workbench."""
        return HTMLResponse(
            content=_read_static_asset("next/index.html"),
            headers=_NO_STORE_HEADERS,
        )

    @app.get("/static/next/{filename}")
    def static_next_asset(filename: str) -> Response:
        media_type = _NEXT_ASSETS.get(filename)
        if media_type is None:
            raise HTTPException(
                status_code=404,
                detail=f"Static asset not found: {filename}",
            )
        return _static_asset_response(f"next/{filename}", media_type)

    @app.get("/static/tokens.css")
    def static_tokens() -> Response:
        return _static_asset_response("tokens.css", "text/css; charset=utf-8")

    @app.get("/static/charts.js")
    def static_charts() -> Response:
        return _static_asset_response(
            "charts.js", "application/javascript; charset=utf-8"
        )

    @app.get("/static/css/{filename}")
    def static_workbench_sheet(filename: str) -> Response:
        if filename not in _WORKBENCH_STYLES:
            raise HTTPException(
                status_code=404,
                detail=f"Static asset not found: {filename}",
            )
        return _static_asset_response(
            f"css/{filename}", "text/css; charset=utf-8"
        )

    @app.get("/static/app.js")
    def static_script() -> Response:
        return _static_asset_response(
            "app.js", "application/javascript; charset=utf-8"
        )

    @app.get("/static/fonts/{filename}")
    def static_font(filename: str) -> Response:
        try:
            data = _read_static_font(filename)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=404, detail=f"Font not found: {filename}"
            ) from exc
        return Response(
            content=data,
            media_type="font/woff2",
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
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
        ingest_opts = ingest_options_from_mapping(
            req.model_dump(), structured=req.structured
        )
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
            ingested = ingest_and_redact_corpus(dest_dir, options=ingest_opts)
            return _ingest_response_from_result(
                req.dataset_id, dest_dir, ingested
            )

        if not req.target_directory:
            raise HTTPException(
                status_code=400,
                detail="Provide either dataset_id or target_directory.",
            )
        safe_dir = _resolve_safe_path(root, req.target_directory)
        _assert_no_escaping_symlinks(safe_dir, root)
        try:
            ingested = ingest_and_redact_corpus(safe_dir, options=ingest_opts)
        except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return _ingest_response_from_result(None, safe_dir, ingested)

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
        corpus_records, annotations = _load_parent_resim_inputs(
            parent_art.get("target_directory"), root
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
        intervention = _resolve_resim_intervention(req, parent_sim, ticks)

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
        irr = _resolve_parent_irr(parent_art, len(corpus_records))
        report_dest = _write_resim_artifacts(
            child_out,
            new_run_id=new_run_id,
            parent_run_id=run_id,
            corpus_records=corpus_records,
            adjudicated_anns=adjudicated_anns,
            adjudications=adjudications,
            irr=irr,
            graph=graph,
            agents=agents,
            sim_result=sim_result,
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
        target_dir = _prepare_run_target_dir(root, req.target_directory)
        cb_str = _resolve_run_codebook(root, req.codebook_path)
        _prepare_run_corpus(req, target_dir)
        extra_params = _build_run_extra_params(req, cb_str)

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
        run_target = run_artifacts.get("target_directory")
        corpus = _load_workspace_jsonl(
            run_target, "sanitized_corpus.jsonl", root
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

    register_source_routes(app, root)
    register_study_routes(app, storage, studies_root)
    register_study_sources_routes(app, storage, studies_root)
    register_job_routes(app, storage, studies_root, job_hooks)

    return app
