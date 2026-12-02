"""Run creation and adjudicated re-simulation helpers for the Web API."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from agoraiq.codebook import load_codebook
from agoraiq.datasets import get_builtin_dataset, materialize_dataset
from agoraiq.models import (
    CodingAnnotation,
    DiscourseGraph,
    InterventionSpec,
    InterventionStrategy,
    IRRReport,
    SimulationComparisonResult,
    SocialAgentProfile,
)
from agoraiq.pii import ingest_and_redact_corpus, ingest_options_from_mapping
from agoraiq.report_html import render_observatory_html
from agoraiq.tools import (
    _escape_jsonl_line,
    _render_replication_markdown,
    build_intervention_from_params,
    resolve_collision_safe_path,
)
from agoraiq.web.artifacts import (
    _DEFAULT_DATASET,
    _assert_no_escaping_symlinks,
    _read_workspace_artifact,
    _resolve_safe_path,
    _safe_csv_cell,
    _validate_run_output_dir,
)
from agoraiq.web.schemas import (
    CompareBranchSpec,
    ResimulateRequest,
    RunRequest,
    SimulatePreviewRequest,
)

_RUN_OPTIONAL_KEYS = (
    "text_column",
    "speaker_column",
    "group_column",
    "id_column",
    "sanitize_html",
    "warn_names",
    "redact_names",
)


def _dump_explicit_intervention(
    req: (
        RunRequest
        | SimulatePreviewRequest
        | CompareBranchSpec
        | ResimulateRequest
    ),
    shock_tick: int | None,
) -> dict[str, Any]:
    """Serialize req.intervention with top-level fallback overrides."""
    assert req.intervention is not None
    dumped = req.intervention.model_dump(
        mode="json", exclude_none=True, exclude_unset=True
    )
    if "strategy" not in dumped:
        dumped["strategy"] = req.intervention.strategy.value
    fallbacks = (
        ("duration_ticks", req.duration_ticks),
        ("rewire_bridges", req.rewire_bridges),
        ("target_tick", shock_tick),
    )
    for key, val in fallbacks:
        if key not in dumped and val is not None:
            dumped[key] = val
    return dumped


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
        params["intervention"] = _dump_explicit_intervention(req, shock_tick)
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


def _prepare_run_target_dir(root: Path, raw_target_dir: str | None) -> Path:
    """Resolve or allocate a safe target directory for a new run."""
    if not raw_target_dir:
        target_dir = root / "web_runs" / f"run_{uuid4().hex[:8]}"
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir
    target_dir = _resolve_safe_path(root, raw_target_dir)
    _assert_no_escaping_symlinks(target_dir, root)
    if target_dir.exists() and not target_dir.is_dir():
        raise HTTPException(
            status_code=400,
            detail=f"Target path is not a directory: {target_dir}",
        )
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir


def _resolve_run_codebook(root: Path, codebook_path: str | None) -> str | None:
    """Validate optional custom codebook_path within workspace root."""
    if not codebook_path:
        return None
    cb_resolved = _resolve_safe_path(root, codebook_path)
    try:
        load_codebook(cb_resolved)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return str(cb_resolved)


def _prepare_run_corpus(req: RunRequest, target_dir: Path) -> None:
    """Materialize built-in dataset or validate local directory for a run."""
    dataset_id = req.dataset_id
    if dataset_id:
        try:
            get_builtin_dataset(dataset_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not (target_dir / f"{dataset_id}.jsonl").exists():
            materialize_dataset(dataset_id, target_dir)
        return
    if not req.target_directory:
        materialize_dataset(_DEFAULT_DATASET, target_dir)
        return
    try:
        ingest_opts = ingest_options_from_mapping(req.model_dump())
        ingest_and_redact_corpus(target_dir, options=ingest_opts)
    except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _build_run_extra_params(
    req: RunRequest, cb_str: str | None
) -> dict[str, Any]:
    """Assemble planner extra_params for a workflow run."""
    extra_params: dict[str, Any] = {
        "dynamics_model": req.dynamics_model.value,
        **_extract_intervention_params(req),
    }
    if req.dataset_id:
        extra_params["dataset_id"] = req.dataset_id
    if cb_str:
        extra_params["codebook_path"] = cb_str
    if req.inductive:
        extra_params["inductive"] = True
    for key in _RUN_OPTIONAL_KEYS:
        value = getattr(req, key, None)
        if value is not None:
            extra_params[key] = value
    return extra_params


def _validate_corpus_records(corpus_records: list[Any]) -> None:
    """Ensure parsed corpus records are non-empty dicts with valid doc_id."""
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


def _load_parent_resim_inputs(
    parent_target: str | None, root: Path
) -> tuple[list[dict[str, Any]], list[CodingAnnotation]]:
    """Validate and parse parent corpus and annotations for re-simulation."""
    _validate_run_output_dir(parent_target, root, require_in_workspace=True)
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

    _validate_corpus_records(corpus_records)
    return corpus_records, annotations


def _apply_resim_overrides_to_parent(
    parent_interv: dict[str, Any], req: ResimulateRequest
) -> dict[str, Any]:
    """Merge ResimulateRequest overrides onto a parent intervention dict."""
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
        for key, val in (
            ("duration_ticks", req.duration_ticks),
            ("rewire_bridges", req.rewire_bridges),
            ("target_tick", req.shock_tick),
        ):
            if key not in dumped and val is not None:
                merged[key] = val
        return merged

    if req.intervention_strategy is not None:
        if req.intervention_strategy.value != merged.get("strategy"):
            merged.pop("name", None)
        merged["strategy"] = req.intervention_strategy.value
    for key, val in (
        ("duration_ticks", req.duration_ticks),
        ("rewire_bridges", req.rewire_bridges),
        ("target_tick", req.shock_tick),
    ):
        if val is not None:
            merged[key] = val
    return merged


def _resolve_resim_intervention(
    req: ResimulateRequest, parent_sim: dict[str, Any], ticks: int
) -> InterventionSpec | None:
    """Resolve effective InterventionSpec for a re-simulation run."""
    has_override = any(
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
    if has_override and isinstance(parent_interv, dict):
        merged = _apply_resim_overrides_to_parent(parent_interv, req)
        return build_intervention_from_params({"intervention": merged}, ticks)
    if has_override:
        return build_intervention_from_params(
            _extract_intervention_params(req), ticks
        )
    if isinstance(parent_interv, dict):
        return build_intervention_from_params(
            {"intervention": parent_interv}, ticks
        )
    return None


def _resolve_parent_irr(
    parent_art: dict[str, Any], corpus_count: int
) -> IRRReport:
    """Parse parent IRR report or return a deterministic fallback."""
    fallback = IRRReport(
        total_documents=corpus_count,
        total_codes=0,
        percent_agreement=1.0,
        cohens_kappa=1.0,
        per_code_kappa={},
        adjudication_needed=[],
    )
    parent_irr = parent_art.get("irr")
    if not isinstance(parent_irr, dict):
        return fallback
    try:
        return IRRReport.model_validate(parent_irr)
    except Exception:
        return fallback


def _write_discourse_edges_csv(
    child_out: Path, graph: DiscourseGraph
) -> None:
    """Write discourse_edges.csv with formula-injection protection."""
    edges_dest = resolve_collision_safe_path(child_out / "discourse_edges.csv")
    with edges_dest.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["source", "target", "edge_type", "weight", "stance"])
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


def _write_resim_artifacts(
    child_out: Path,
    *,
    new_run_id: str,
    parent_run_id: str,
    corpus_records: list[dict[str, Any]],
    adjudicated_anns: list[CodingAnnotation],
    adjudications: list[dict[str, Any]],
    irr: IRRReport,
    graph: DiscourseGraph,
    agents: list[SocialAgentProfile],
    sim_result: SimulationComparisonResult,
) -> Path:
    """Persist all child re-simulation output files and return report path."""
    corpus_dest = resolve_collision_safe_path(
        child_out / "sanitized_corpus.jsonl"
    )
    corpus_lines = [
        _escape_jsonl_line(json.dumps(rec, ensure_ascii=False))
        for rec in corpus_records
    ]
    corpus_dest.write_text("\n".join(corpus_lines) + "\n", encoding="utf-8")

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
                "parent_run_id": parent_run_id,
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

    graph_dest = resolve_collision_safe_path(child_out / "discourse_graph.json")
    graph_dest.write_text(
        graph.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    _write_discourse_edges_csv(child_out, graph)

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
    return report_dest
