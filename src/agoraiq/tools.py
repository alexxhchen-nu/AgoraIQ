"""Risk-tiered pipeline tools, dry-run previews, and replication export."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from agoraiq.codebook import (
    default_css_codebook,
    discover_inductive_codebook,
    load_codebook,
    run_dual_pass_coding,
)
from agoraiq.datasets import materialize_dataset
from agoraiq.discourse import build_discourse_graph
from agoraiq.models import (
    ActionType,
    CodingAnnotation,
    DiscourseGraph,
    DynamicsModel,
    InterventionSpec,
    InterventionStrategy,
    IRRReport,
    NetworkTopology,
    SimulationComparisonResult,
    SocialAgentProfile,
    WorkflowPlan,
    WorkflowStep,
)
from agoraiq.pii import (
    ingest_and_redact_corpus,
    ingest_options_from_mapping,
    write_irb_name_candidates_jsonl,
    write_irb_name_span_map_jsonl,
)
from agoraiq.planner import WorkflowPlanner
from agoraiq.report_html import render_observatory_html
from agoraiq.simulator import (
    compile_grounded_agents,
    default_intervention,
    run_social_simulation,
)


class ParameterizedWorkflowPlanner(WorkflowPlanner):
    """WorkflowPlanner subclass that propagates v0.3.0 step parameters."""

    def __init__(
        self,
        force_offline: bool = False,
        extra_params: dict[str, Any] | None = None,
    ) -> None:
        """Initialize planner with optional v0.3.0 parameter overrides."""
        super().__init__(force_offline=force_offline)
        self.extra_params: dict[str, Any] = {
            k: v for k, v in (extra_params or {}).items() if v is not None
        }

    def create_plan(
        self,
        goal: str,
        target_directory: Path | str,
        topology: str = "echo_chamber",
        seed: int = 42,
        ticks: int = 15,
    ) -> WorkflowPlan:
        """Create a 5-stage plan and inject v0.3.0 parameters on each step."""
        plan = super().create_plan(
            goal=goal,
            target_directory=target_directory,
            topology=topology,
            seed=seed,
            ticks=ticks,
        )
        if self.extra_params:
            for step in plan.steps:
                step.parameters.update(self.extra_params)
        return plan


def _intervention_from_dict(
    base: InterventionSpec,
    raw_int: dict[str, Any],
) -> InterventionSpec:
    """Merge non-None dict overrides onto a default InterventionSpec."""
    merged = base.model_dump()
    merged.update({k: v for k, v in raw_int.items() if v is not None})
    if "strategy" in raw_int and "name" not in raw_int:
        strat = InterventionStrategy(str(raw_int["strategy"]))
        merged["name"] = strat.value.replace("_", " ").title()
    return InterventionSpec.model_validate(merged)


def _has_custom_intervention_flags(
    strat_raw: Any,
    dur_raw: Any,
    bridges_raw: Any,
) -> bool:
    """Return True when flat intervention overrides differ from defaults."""
    if strat_raw is not None:
        return True
    if dur_raw is not None and int(dur_raw) != 1:
        return True
    return bridges_raw is not None and int(bridges_raw) != 3


def build_intervention_from_params(
    params: dict[str, Any],
    ticks: int,
) -> InterventionSpec | None:
    """Build an InterventionSpec from step or API parameters, or None."""
    raw_int = params.get("intervention")
    base = default_intervention(ticks=ticks)
    if isinstance(raw_int, dict):
        return _intervention_from_dict(base, raw_int)

    strat_raw = params.get("intervention_strategy")
    if strat_raw is None and isinstance(raw_int, str):
        strat_raw = raw_int
    dur_raw = params.get("duration_ticks")
    bridges_raw = params.get("rewire_bridges")

    if not _has_custom_intervention_flags(strat_raw, dur_raw, bridges_raw):
        return None

    strategy = (
        InterventionStrategy(str(strat_raw))
        if strat_raw is not None
        else InterventionStrategy.FRAMING_SHOCK
    )
    duration = int(dur_raw) if dur_raw is not None else base.duration_ticks
    bridges = (
        int(bridges_raw) if bridges_raw is not None else base.rewire_bridges
    )
    updates: dict[str, Any] = {
        "strategy": strategy,
        "duration_ticks": duration,
        "rewire_bridges": bridges,
    }
    if strategy != InterventionStrategy.FRAMING_SHOCK:
        updates["name"] = strategy.value.replace("_", " ").title()
    return base.model_copy(update=updates)


def resolve_collision_safe_path(path: Path) -> Path:
    """Return path if unused, otherwise append _1, _2, ... before suffix."""
    if not (path.exists() or path.is_symlink()):
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not (candidate.exists() or candidate.is_symlink()):
            return candidate
        counter += 1


def _artifact_suffix_index(path: Path, stem: str) -> int:
    """Return numeric _N suffix index for deterministic tie-breaking."""
    if path.stem == stem:
        return 0
    return int(path.stem.removeprefix(f"{stem}_"))


def _artifact_mtime_ns(path: Path) -> int:
    """Return artifact mtime in ns without failing on dangling symlinks."""
    try:
        return path.lstat().st_mtime_ns
    except OSError:
        return -1


def _latest_matching_artifact(output_dir: Path, base_filename: str) -> Path:
    """Locate the most recent artifact matching base_filename or _N variants."""
    exact = output_dir / base_filename
    stem = exact.stem
    suffix = exact.suffix
    valid = [
        p
        for p in output_dir.glob(f"{stem}*{suffix}")
        if p.name == base_filename
        or (
            p.stem.startswith(f"{stem}_")
            and p.stem.removeprefix(f"{stem}_").isdigit()
        )
    ]
    if valid:
        valid.sort(
            key=lambda p: (
                _artifact_mtime_ns(p),
                _artifact_suffix_index(p, stem),
            )
        )
        return valid[-1]
    return exact


def _output_dir_for_step(step: WorkflowStep) -> Path:
    """Compute <target_dir>/agoraiq_output directory for a step."""
    target = Path(str(step.parameters.get("target_dir", "."))).expanduser()
    return target.resolve() / "agoraiq_output"


def preview_step_action(step: WorkflowStep) -> list[str]:
    """Generate human-readable dry-run preview lines before step execution."""
    out_dir = _output_dir_for_step(step)
    target_dir = out_dir.parent

    if step.action_type == ActionType.INGEST_AND_REDACT:
        dest = resolve_collision_safe_path(out_dir / "sanitized_corpus.jsonl")
        ds_id = step.parameters.get("dataset_id")
        lines = [f"Read fieldwork text documents from: {target_dir}"]
        if ds_id:
            lines.append(
                f"Materialize built-in CSS dataset '{ds_id}' if absent"
            )
        lines.extend(
            [
                "Preserve raw primary files untouched (non-destructive)",
                "Redact emails, phones, personal IDs, and social handles",
                f"Write sanitized JSONL + SHA-256 hashes to: {dest.name}",
            ]
        )
        return lines

    if step.action_type == ActionType.QUALITATIVE_CODING:
        ann_dest = resolve_collision_safe_path(
            out_dir / "qualitative_annotations.jsonl"
        )
        irr_dest = resolve_collision_safe_path(out_dir / "irr_report.json")
        mode_line = "Run independent dual-pass coding (Coder A & Coder B)"
        if step.parameters.get("codebook_path"):
            cb_name = Path(str(step.parameters["codebook_path"])).name
            mode_line = f"Run dual-pass coding with custom codebook: {cb_name}"
        elif step.parameters.get("inductive"):
            mode_line = (
                "Discover inductive codebook & run dual-pass qualitative coding"
            )
        return [
            mode_line,
            "Enforce exact character-span offsets and verbatim quote checks",
            "Compute macro and per-code Cohen's kappa + adjudication flags",
            f"Write {ann_dest.name} and {irr_dest.name} in {out_dir.name}/",
        ]

    if step.action_type == ActionType.BUILD_DISCOURSE_GRAPH:
        g_dest = resolve_collision_safe_path(out_dir / "discourse_graph.json")
        c_dest = resolve_collision_safe_path(out_dir / "discourse_edges.csv")
        a_dest = resolve_collision_safe_path(out_dir / "grounded_agents.json")
        return [
            "Extract Actor <-> Frame endorsement & Frame <-> Frame networks",
            "Compute node degree centrality and stance polarity weights",
            "Compile empirically grounded SocialAgentProfile instances",
            f"Write {g_dest.name}, {c_dest.name}, and {a_dest.name}",
        ]

    if step.action_type == ActionType.RUN_SOCIAL_SIMULATION:
        topo = step.parameters.get("topology", "echo_chamber")
        seed = step.parameters.get("seed", 42)
        ticks = step.parameters.get("ticks", 15)
        dyn = step.parameters.get(
            "dynamics_model", DynamicsModel.HEGSELMANN_KRAUSE.value
        )
        strat = step.parameters.get(
            "intervention_strategy", InterventionStrategy.FRAMING_SHOCK.value
        )
        s_dest = resolve_collision_safe_path(
            out_dir / "simulation_results.json"
        )
        return [
            f"Construct '{topo}' social network topology (seed={seed})",
            f"Run {ticks}-tick twin-world simulation ({dyn} / {strat})",
            "Measure polarization index, opinion std, and ΔPolarization",
            f"Write twin-world trajectories to: {s_dest.name}",
        ]

    r_dest = resolve_collision_safe_path(out_dir / "replication_report.md")
    return [
        "Synthesize IRR metrics, discourse centrality, and simulation tables",
        f"Export publication-ready replication appendix to: {r_dest.name}",
    ]


def _escape_jsonl_line(line: str) -> str:
    """Escape Unicode line/paragraph separators so JSONL stays single-line."""
    return line.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read newline-delimited JSON objects from disk."""
    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]
    return [json.loads(line) for line in lines]


def _render_replication_markdown(
    irr: IRRReport,
    graph: DiscourseGraph,
    agents: list[SocialAgentProfile],
    sim: SimulationComparisonResult,
) -> str:
    """Format a comprehensive Markdown CSS replication report."""
    lines = [
        "# AgoraIQ — Computational Social Science Replication Report",
        "",
        "## 1. Inter-Coder Reliability (Dual-Pass Qualitative Coding)",
        "",
        f"- **Documents Coded**: {irr.total_documents}",
        f"- **Theoretical Constructs**: {irr.total_codes}",
        f"- **Percent Agreement**: {irr.percent_agreement:.2%}",
        f"- **Macro Cohen's Kappa (κ)**: `{irr.cohens_kappa:.4f}`",
        f"- **Adjudication Items Flagged**: {len(irr.adjudication_needed)}",
        "",
        "| Code ID | Cohen's κ |",
        "| :--- | ---: |",
    ]
    for cid, kappa in sorted(irr.per_code_kappa.items()):
        lines.append(f"| `{cid}` | {kappa:.4f} |")

    lines.extend(
        [
            "",
            "## 2. Discourse & Belief Network Summary",
            "",
            f"- **Total Nodes**: {len(graph.nodes)}",
            f"- **Total Edges**: {len(graph.edges)}",
            "",
            "| Node ID | Type | Mean Stance | Degree Centrality |",
            "| :--- | :--- | ---: | ---: |",
        ]
    )
    for node in graph.nodes[:12]:
        lines.append(
            f"| `{node.node_id}` | {node.node_type} | "
            f"{node.mean_stance:+.3f} | {node.degree_centrality:.3f} |"
        )

    lines.extend(
        [
            "",
            "## 3. Empirically Grounded Agent Population",
            "",
            f"- **Compiled Agents**: {len(agents)}",
            "",
            "| Agent ID | Source Doc | Initial Opinion | Openness (ε) | "
            "Conviction |",
            "| :--- | :--- | ---: | ---: | ---: |",
        ]
    )
    for ag in agents[:12]:
        lines.append(
            f"| `{ag.agent_id}` | `{ag.source_doc_id}` | "
            f"{ag.initial_opinion:+.3f} | {ag.bounded_confidence:.3f} | "
            f"{ag.conviction:.3f} |"
        )

    base_0 = sim.baseline_trajectory[0]
    base_end = sim.baseline_trajectory[-1]
    cf_end = sim.counterfactual_trajectory[-1]
    lines.extend(
        [
            "",
            "## 4. Seeded Twin-World Social Simulation",
            "",
            f"- **Topology**: `{sim.topology.value}`",
            f"- **Dynamics Model**: `{sim.dynamics_model.value}`",
            f"- **Random Seed**: `{sim.seed}`",
            f"- **Ticks**: `{sim.ticks}`",
            f"- **Intervention**: *{sim.intervention.name}* "
            f"(strategy=`{sim.intervention.strategy.value}`, "
            f"tick={sim.intervention.target_tick}, "
            f"duration={sim.intervention.duration_ticks})",
            f"- **Summary**: {sim.summary}",
            "",
            "| Condition | Tick 0 Pol. | Final Pol. | Final Mean Opinion | "
            "Clusters |",
            "| :--- | ---: | ---: | ---: | ---: |",
            f"| Baseline World | {base_0.polarization_index:.4f} | "
            f"{base_end.polarization_index:.4f} | "
            f"{base_end.mean_opinion:+.4f} | {base_end.consensus_clusters} |",
            f"| Counterfactual World | {base_0.polarization_index:.4f} | "
            f"{cf_end.polarization_index:.4f} | "
            f"{cf_end.mean_opinion:+.4f} | {cf_end.consensus_clusters} |",
            "",
            f"**Treatment Effect (Δ Polarization)**: "
            f"`{sim.delta_polarization:+.4f}`",
            "",
        ]
    )
    return "\n".join(lines)


def _ensure_materialized_dataset(step: WorkflowStep, target_dir: Path) -> None:
    """Materialize a built-in dataset into target_dir when configured."""
    ds_id = step.parameters.get("dataset_id")
    if not ds_id:
        return
    target_dir.mkdir(parents=True, exist_ok=True)
    if not (target_dir / f"{ds_id}.jsonl").exists():
        materialize_dataset(str(ds_id), target_dir)


def _load_optional_json(path: Path) -> Any:
    """Load optional JSON artifact, returning None if missing or corrupt."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _write_irb_warning_sidecar(
    out_dir: Path,
    irb_warnings: dict[str, Any] | None,
) -> tuple[Path | None, str]:
    """Write IRB name-candidate JSONL when warnings exist and return summary."""
    if not irb_warnings:
        return None, ""
    name_hits = int(irb_warnings.get("person_name_like", 0))
    suffix = f"; IRB name-like warnings (not redacted): {name_hits}"
    samples = irb_warnings.get("samples") or []
    if samples:
        preview = ", ".join(str(s) for s in samples[:6])
        suffix += f"; samples: {preview}"
    candidates_path = resolve_collision_safe_path(
        out_dir / "irb_name_candidates.jsonl"
    )
    write_irb_name_candidates_jsonl(candidates_path, irb_warnings)
    suffix += f"; candidates -> {candidates_path.name}"
    return candidates_path, suffix


def _write_irb_span_map_sidecar(
    out_dir: Path,
    span_maps: list[dict[str, Any]],
) -> tuple[Path | None, str]:
    """Write IRB name-span map JSONL when span maps exist and return summary."""
    if not span_maps:
        return None, ""
    span_map_path = resolve_collision_safe_path(
        out_dir / "irb_name_span_map.jsonl"
    )
    write_irb_name_span_map_jsonl(span_map_path, span_maps)
    n_spans = sum(len(e.get("spans") or []) for e in span_maps)
    return span_map_path, f"; name span map ({n_spans}) -> {span_map_path.name}"


def _format_corpus_quality_summary(corpus_quality: Any) -> str:
    """Format corpus quality flag summary fragment, or empty string."""
    if not isinstance(corpus_quality, dict):
        return ""
    flagged = int(corpus_quality.get("document_count_flagged", 0) or 0)
    if not flagged:
        return ""
    by_code = corpus_quality.get("by_code") or {}
    code_preview = ", ".join(f"{k}={v}" for k, v in list(by_code.items())[:6])
    suffix = f"; quality flags: {flagged} doc(s)"
    if code_preview:
        suffix += f" ({code_preview})"
    return suffix


def _build_irb_ingest_payload(
    *,
    ingested: dict[str, Any],
    corpus_path: Path,
    meta_path: Path,
    summary: str,
    ocr_fallback: dict[str, Any],
    irb_warnings: Any,
    candidates_path: Path | None,
    span_map_path: Path | None,
    span_maps: list[dict[str, Any]],
    corpus_quality: Any,
) -> dict[str, Any]:
    """Assemble the stage-1 ingestion step output payload."""
    payload: dict[str, Any] = {
        "sanitized_corpus_path": str(corpus_path),
        "document_count": ingested["document_count"],
        "total_redactions": ingested["total_redactions"],
        "summary": summary,
        "ocr_fallback": ocr_fallback,
        "irb_ingest_meta_path": str(meta_path),
    }
    if irb_warnings is not None:
        payload["irb_warnings"] = irb_warnings
    if candidates_path is not None:
        payload["irb_name_candidates_path"] = str(candidates_path)
    if span_map_path is not None:
        payload["irb_name_span_map_path"] = str(span_map_path)
        payload["irb_name_span_map"] = span_maps
    if isinstance(corpus_quality, dict):
        payload["corpus_quality"] = corpus_quality
    return payload


def _write_irb_ingest_sidecars(
    step: WorkflowStep,
    out_dir: Path,
    ingested: dict[str, Any],
    corpus_path: Path,
) -> dict[str, Any]:
    """Write IRB warning/span-map/meta sidecars and build step payload."""
    summary = (
        f"Ingested {ingested['document_count']} documents with "
        f"{ingested['total_redactions']} PII redactions -> "
        f"{corpus_path.name}"
    )
    ocr_fallback = ingested.get("ocr_fallback") or {
        "document_count": 0,
        "doc_ids": [],
    }
    ocr_count = int(ocr_fallback.get("document_count", 0))
    if ocr_count:
        summary += f"; OCR fallback (Indra): {ocr_count} PDF(s)"

    irb_warnings = ingested.get("irb_warnings")
    candidates_path, warning_summary = _write_irb_warning_sidecar(
        out_dir, irb_warnings
    )
    summary += warning_summary

    span_maps = ingested.get("irb_name_span_map") or []
    span_map_path, span_summary = _write_irb_span_map_sidecar(
        out_dir, span_maps
    )
    summary += span_summary

    corpus_quality = ingested.get("corpus_quality")
    summary += _format_corpus_quality_summary(corpus_quality)

    meta = {
        "warn_names": bool(step.parameters.get("warn_names", False)),
        "redact_names": bool(step.parameters.get("redact_names", False)),
        "ocr_fallback": ocr_fallback,
        "irb_warnings": irb_warnings,
        "irb_name_candidates_path": (
            str(candidates_path) if candidates_path is not None else None
        ),
        "irb_name_span_map_path": (
            str(span_map_path) if span_map_path is not None else None
        ),
        "corpus_quality": corpus_quality,
        "document_count": ingested["document_count"],
        "total_redactions": ingested["total_redactions"],
    }
    meta_path = resolve_collision_safe_path(out_dir / "irb_ingest_meta.json")
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return _build_irb_ingest_payload(
        ingested=ingested,
        corpus_path=corpus_path,
        meta_path=meta_path,
        summary=summary,
        ocr_fallback=ocr_fallback,
        irb_warnings=irb_warnings,
        candidates_path=candidates_path,
        span_map_path=span_map_path,
        span_maps=span_maps,
        corpus_quality=corpus_quality,
    )


def _exec_ingest_and_redact(
    step: WorkflowStep, out_dir: Path, target_dir: Path
) -> dict[str, Any]:
    """Execute stage 1 non-destructive corpus ingestion and PII redaction."""
    _ensure_materialized_dataset(step, target_dir)
    ingest_opts = ingest_options_from_mapping(step.parameters)
    ingested = ingest_and_redact_corpus(target_dir, options=ingest_opts)
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = resolve_collision_safe_path(
        out_dir / "sanitized_corpus.jsonl"
    )
    jsonl_body = "\n".join(
        _escape_jsonl_line(json.dumps(rec, ensure_ascii=False))
        for rec in ingested["records"]
    )
    corpus_path.write_text(jsonl_body + "\n", encoding="utf-8")
    return _write_irb_ingest_sidecars(step, out_dir, ingested, corpus_path)


def _exec_qualitative_coding(
    step: WorkflowStep, out_dir: Path, target_dir: Path
) -> dict[str, Any]:
    """Execute stage 2 dual-pass qualitative coding and IRR calculation."""
    force_offline = bool(step.parameters.get("force_offline", False))
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = _latest_matching_artifact(out_dir, "sanitized_corpus.jsonl")
    if not corpus_path.exists():
        _ensure_materialized_dataset(step, target_dir)
        ingest_opts = ingest_options_from_mapping(step.parameters)
        ingested = ingest_and_redact_corpus(target_dir, options=ingest_opts)
        corpus_path.write_text(
            "\n".join(
                _escape_jsonl_line(json.dumps(r, ensure_ascii=False))
                for r in ingested["records"]
            )
            + "\n",
            encoding="utf-8",
        )
    records = _load_jsonl(corpus_path)
    cb_path = step.parameters.get("codebook_path")
    inductive = bool(step.parameters.get("inductive", False))
    if cb_path:
        codebook = load_codebook(Path(str(cb_path)))
    elif inductive:
        codebook = discover_inductive_codebook(
            records, force_offline=force_offline
        )
        ind_path = resolve_collision_safe_path(
            out_dir / "inductive_codebook.json"
        )
        ind_path.write_text(
            codebook.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
    else:
        codebook = default_css_codebook()
    annotations, irr_report = run_dual_pass_coding(
        records, codebook=codebook, force_offline=force_offline
    )

    ann_path = resolve_collision_safe_path(
        out_dir / "qualitative_annotations.jsonl"
    )
    ann_lines = "\n".join(
        _escape_jsonl_line(a.model_dump_json()) for a in annotations
    )
    ann_path.write_text(
        (ann_lines + "\n") if ann_lines else "", encoding="utf-8"
    )

    irr_path = resolve_collision_safe_path(out_dir / "irr_report.json")
    irr_path.write_text(
        irr_report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return {
        "sanitized_corpus_path": str(corpus_path),
        "annotations_path": str(ann_path),
        "irr_report_path": str(irr_path),
        "irr_report": irr_report.model_dump(),
        "annotation_count": len(annotations),
        "summary": (
            f"Coded {len(annotations)} spans across "
            f"{irr_report.total_documents} docs "
            f"(Cohen's κ={irr_report.cohens_kappa:.3f}, "
            f"agreement={irr_report.percent_agreement:.1%})"
        ),
    }


def _exec_build_discourse_graph(
    step: WorkflowStep, out_dir: Path, _target_dir: Path
) -> dict[str, Any]:
    """Execute stage 3 discourse graph extraction and agent compilation."""
    seed = int(step.parameters.get("seed", 42))
    corpus_path = _latest_matching_artifact(out_dir, "sanitized_corpus.jsonl")
    ann_path = _latest_matching_artifact(
        out_dir, "qualitative_annotations.jsonl"
    )
    records = _load_jsonl(corpus_path)
    annotations = [
        CodingAnnotation.model_validate(a) for a in _load_jsonl(ann_path)
    ]

    graph = build_discourse_graph(annotations)
    min_agents = int(step.parameters.get("min_agents", 12))
    agents = compile_grounded_agents(
        records, annotations, min_agents=min_agents, seed=seed
    )

    graph_path = resolve_collision_safe_path(out_dir / "discourse_graph.json")
    graph_path.write_text(
        graph.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    edges_csv_path = resolve_collision_safe_path(
        out_dir / "discourse_edges.csv"
    )
    with edges_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["source", "target", "edge_type", "weight", "stance"])
        for edge in graph.edges:
            writer.writerow(
                [
                    edge.source,
                    edge.target,
                    edge.edge_type,
                    edge.weight,
                    edge.stance,
                ]
            )

    agents_path = resolve_collision_safe_path(out_dir / "grounded_agents.json")
    agents_path.write_text(
        json.dumps([a.model_dump() for a in agents], indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "discourse_graph_path": str(graph_path),
        "discourse_edges_csv_path": str(edges_csv_path),
        "grounded_agents_path": str(agents_path),
        "node_count": len(graph.nodes),
        "edge_count": len(graph.edges),
        "agent_count": len(agents),
        "summary": (
            f"Built discourse graph ({len(graph.nodes)} nodes, "
            f"{len(graph.edges)} edges) and compiled {len(agents)} "
            "grounded agents"
        ),
    }


def _exec_run_social_simulation(
    step: WorkflowStep, out_dir: Path, _target_dir: Path
) -> dict[str, Any]:
    """Execute stage 4 twin-world social simulation."""
    force_offline = bool(step.parameters.get("force_offline", False))
    seed = int(step.parameters.get("seed", 42))
    agents_path = _latest_matching_artifact(out_dir, "grounded_agents.json")
    raw_agents = json.loads(agents_path.read_text(encoding="utf-8"))
    agents = [SocialAgentProfile.model_validate(a) for a in raw_agents]

    topology = NetworkTopology(
        str(step.parameters.get("topology", "echo_chamber"))
    )
    ticks = int(step.parameters.get("ticks", 15))
    dyn_str = str(
        step.parameters.get(
            "dynamics_model", DynamicsModel.HEGSELMANN_KRAUSE.value
        )
    )
    dynamics_model = DynamicsModel(dyn_str)
    intervention = build_intervention_from_params(step.parameters, ticks)

    sim_result = run_social_simulation(
        agents=agents,
        topology=topology,
        ticks=ticks,
        seed=seed,
        intervention=intervention,
        force_offline=force_offline,
        dynamics_model=dynamics_model,
    )
    sim_path = resolve_collision_safe_path(out_dir / "simulation_results.json")
    sim_path.write_text(
        sim_result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return {
        "simulation_results_path": str(sim_path),
        "simulation_result": sim_result.model_dump(mode="json"),
        "summary": sim_result.summary,
    }


def _exec_export_replication_package(
    _step: WorkflowStep, out_dir: Path, _target_dir: Path
) -> dict[str, Any]:
    """Execute stage 5 replication report and air-gapped observatory export."""
    corpus_path = _latest_matching_artifact(out_dir, "sanitized_corpus.jsonl")
    ann_path = _latest_matching_artifact(
        out_dir, "qualitative_annotations.jsonl"
    )
    irr_path = _latest_matching_artifact(out_dir, "irr_report.json")
    graph_path = _latest_matching_artifact(out_dir, "discourse_graph.json")
    agents_path = _latest_matching_artifact(out_dir, "grounded_agents.json")
    sim_path = _latest_matching_artifact(out_dir, "simulation_results.json")

    corpus_records = _load_jsonl(corpus_path) if corpus_path.exists() else []
    annotations = (
        [CodingAnnotation.model_validate(a) for a in _load_jsonl(ann_path)]
        if ann_path.exists()
        else []
    )
    irr = IRRReport.model_validate_json(irr_path.read_text(encoding="utf-8"))
    graph = DiscourseGraph.model_validate_json(
        graph_path.read_text(encoding="utf-8")
    )
    agents = [
        SocialAgentProfile.model_validate(a)
        for a in json.loads(agents_path.read_text(encoding="utf-8"))
    ]
    sim = SimulationComparisonResult.model_validate_json(
        sim_path.read_text(encoding="utf-8")
    )

    report_md = _render_replication_markdown(irr, graph, agents, sim)
    report_path = resolve_collision_safe_path(
        out_dir / "replication_report.md"
    )
    report_path.write_text(report_md, encoding="utf-8")

    ablation_data = _load_optional_json(
        _latest_matching_artifact(out_dir, "ablation_results.json")
    )
    eval_data = _load_optional_json(
        _latest_matching_artifact(out_dir, "evaluation_report.json")
    )

    obs_html = render_observatory_html(
        corpus_records=corpus_records,
        annotations=annotations,
        irr=irr,
        graph=graph,
        agents=agents,
        sim=sim,
        ablation=ablation_data,
        evaluation=eval_data,
    )
    explorer_path = resolve_collision_safe_path(out_dir / "explorer.html")
    explorer_path.write_text(obs_html, encoding="utf-8")

    return {
        "replication_report_path": str(report_path),
        "explorer_html_path": str(explorer_path),
        "output_directory": str(out_dir),
        "summary": (
            f"Exported verified replication package ({report_path.name} & "
            f"{explorer_path.name})"
        ),
    }


_STEP_EXECUTORS = {
    ActionType.INGEST_AND_REDACT: _exec_ingest_and_redact,
    ActionType.QUALITATIVE_CODING: _exec_qualitative_coding,
    ActionType.BUILD_DISCOURSE_GRAPH: _exec_build_discourse_graph,
    ActionType.RUN_SOCIAL_SIMULATION: _exec_run_social_simulation,
    ActionType.EXPORT_REPLICATION_PACKAGE: _exec_export_replication_package,
}


def execute_step_action(step: WorkflowStep) -> dict[str, Any]:
    """Execute a single workflow step and write collision-safe artifacts."""
    out_dir = _output_dir_for_step(step)
    handler = _STEP_EXECUTORS.get(
        step.action_type, _exec_export_replication_package
    )
    return handler(step, out_dir, out_dir.parent)
