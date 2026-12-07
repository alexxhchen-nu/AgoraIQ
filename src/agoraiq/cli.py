"""Typer CLI entrypoint (`agora`) for AgoraIQ CSS workflows."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Annotated, Any

import questionary
import typer

from agoraiq import __version__
from agoraiq.ablation import run_ablation_study, write_ablation_result
from agoraiq.codebook import (
    default_css_codebook,
    discover_inductive_codebook,
    load_codebook,
    run_dual_pass_coding,
)
from agoraiq.datasets import get_builtin_dataset, materialize_dataset
from agoraiq.demo_site import (
    DEFAULT_DATASET,
    DEFAULT_SEEDS,
    DEFAULT_STRATEGIES,
    DEMO_UIS,
    build_demo_payload,
    build_demo_payload_from_records,
    render_demo_html,
)
from agoraiq.evaluation import evaluate_coding, write_evaluation_report
from agoraiq.hearings import fetch_hearing_text, hearing_records
from agoraiq.models import (
    AblationExperimentSpec,
    ActionType,
    DynamicsModel,
    InterventionStrategy,
    IRRReport,
    NetworkTopology,
    RiskLevel,
    SimulationComparisonResult,
    StepStatus,
    WorkflowStep,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.pii import (
    ingest_and_redact_corpus,
    ingest_options_from_mapping,
    write_irb_name_candidates_jsonl,
)
from agoraiq.planner import WorkflowPlanner
from agoraiq.sources import (
    SourceBundle,
    SourceItem,
    SourceType,
    fetch_source_bundle,
    resolve_api_key,
    search_hearings,
)
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import (
    ParameterizedWorkflowPlanner,
    execute_step_action,
    resolve_collision_safe_path,
)
from agoraiq.ui import TerminalUI
from agoraiq.verifier import (
    verify_ablation_result,
    verify_evaluation_report,
    verify_step_execution,
)

app = typer.Typer(
    name="agora",
    help=(
        "AgoraIQ — Empirically grounded qualitative coding and multi-agent "
        "social simulation for Computational Social Science."
    ),
    add_completion=False,
)

_LOCALHOST_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

_DEMO_DOCUMENTS: dict[str, str] = {
    "01_ai_governance_hearing.txt": (
        "Testimony from Dr. Elena Vance (elena.vance@civicpolicy.org, "
        "202-555-0148): Public oversight and transparent algorithmic audits "
        "are essential to restore institutional trust in public-sector AI. "
        "Citizen assemblies and participatory deliberation empower communities "
        "to shape fair governance rules rather than unchecked mandates."
    ),
    "02_warehouse_labor_interview.txt": (
        "Fieldwork interview #14 (SSN 412-88-9021, @warehouse_united): "
        "Workers in regional fulfillment hubs face relentless automation "
        "layoffs, wage precarity, and algorithmic surveillance. Corporate "
        "monopolies capture regulatory boards while ordinary families absorb "
        "the economic loss and livelihood threat."
    ),
    "03_climate_transition_forum.txt": (
        "Municipal town hall transcript (contact: m.chen@greengrid.org, "
        "(312) 555-0182): Equitable climate transition policy must pair "
        "scientific innovation and grid efficiency with strong worker safety "
        "nets and distributive justice. Community dialogue can bridge rural "
        "and urban divides over clean energy deployment."
    ),
    "04_public_health_skeptic_post.txt": (
        "Archival forum thread (@liberty_watch_99): Top-down technocratic "
        "elites impose opaque mandates without accountability or local voice. "
        "People distrust corporate lobby capture and rigged institutional "
        "panels that ignore everyday economic precarity."
    ),
    "05_civic_assembly_facilitator.txt": (
        "Facilitator field note (sara.patel@deliberate.org, 415-555-0166): "
        "When polarized neighbors meet in structured citizen assemblies with "
        "transparent evidence and mutual solidarity, institutional trust "
        "recovers. Participatory democratic forums protect public health and "
        "shared technological opportunity."
    ),
}


def create_demo_corpus(target_dir: Path) -> Path:
    """Create 5 realistic CSS fieldwork transcripts in target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in _DEMO_DOCUMENTS.items():
        doc_path = target_dir / filename
        if not doc_path.exists():
            doc_path.write_text(content, encoding="utf-8")
    return target_dir


def _build_storage() -> ProvenanceStorage:
    """Instantiate ProvenanceStorage respecting AGORAIQ_DB_PATH override."""
    env_db = os.environ.get("AGORAIQ_DB_PATH")
    return ProvenanceStorage(db_path=env_db if env_db else None)


def _build_extra_params(
    *,
    dataset: str | None = None,
    codebook: Path | None = None,
    inductive: bool = False,
    dynamics: DynamicsModel = DynamicsModel.HEGSELMANN_KRAUSE,
    intervention: InterventionStrategy = InterventionStrategy.FRAMING_SHOCK,
    duration_ticks: int = 1,
    rewire_bridges: int = 3,
    text_column: str | None = None,
    speaker_column: str | None = None,
    group_column: str | None = None,
    id_column: str | None = None,
    warn_names: bool = False,
    redact_names: bool = False,
) -> dict[str, Any]:
    """Validate and assemble v0.3.0 step parameters for pipeline execution."""
    if dataset is not None:
        get_builtin_dataset(dataset)
    cb_str: str | None = None
    if codebook is not None:
        load_codebook(codebook)
        cb_str = str(codebook.expanduser().resolve())

    params: dict[str, Any] = {
        "dynamics_model": dynamics.value,
        "intervention_strategy": intervention.value,
        "duration_ticks": duration_ticks,
        "rewire_bridges": rewire_bridges,
    }
    if dataset is not None:
        params["dataset_id"] = dataset
    if cb_str is not None:
        params["codebook_path"] = cb_str
    if inductive:
        params["inductive"] = True
    if text_column is not None:
        params["text_column"] = text_column
    if speaker_column is not None:
        params["speaker_column"] = speaker_column
    if group_column is not None:
        params["group_column"] = group_column
    if id_column is not None:
        params["id_column"] = id_column
    if warn_names:
        params["warn_names"] = True
    if redact_names:
        params["redact_names"] = True
    return params


TextColumnOpt = Annotated[
    str | None,
    typer.Option(
        "--text-column",
        help="CSV/JSONL text field name override.",
    ),
]
SpeakerColumnOpt = Annotated[
    str | None,
    typer.Option(
        "--speaker-column",
        help="CSV/JSONL speaker field name override.",
    ),
]
GroupColumnOpt = Annotated[
    str | None,
    typer.Option(
        "--group-column",
        help="CSV/JSONL group field name override.",
    ),
]
IdColumnOpt = Annotated[
    str | None,
    typer.Option(
        "--id-column",
        help="CSV/JSONL document id field name override.",
    ),
]
WarnNamesOpt = Annotated[
    bool,
    typer.Option(
        "--warn-names",
        help=(
            "Opt-in IRB heuristic: count person-name-like spans "
            "without rewriting sanitized text."
        ),
    ),
]
RedactNamesOpt = Annotated[
    bool,
    typer.Option(
        "--redact-names",
        help=(
            "Opt-in: replace person-name-like spans with "
            "[REDACTED_NAME] after PII masking. Separate from "
            "--warn-names; default off (false-positive risk)."
        ),
    ),
]


def _print_irb_warnings(
    ui: TerminalUI,
    warnings: dict[str, Any],
    *,
    candidates_path: Path | None = None,
) -> None:
    """Print corpus-level IRB name warning counts and sample spans."""
    hits = int(warnings.get("person_name_like", 0))
    ui.console.print(
        "[bold yellow]IRB name-like warnings "
        f"(not redacted):[/bold yellow] {hits}"
    )
    samples = warnings.get("samples") or []
    if samples:
        preview = ", ".join(str(s) for s in samples[:8])
        ui.console.print(f"[yellow]Samples:[/yellow] {preview}")
    by_doc = warnings.get("by_doc") or []
    if by_doc:
        shown = min(3, len(by_doc))
        for entry in by_doc[:shown]:
            doc_id = entry.get("doc_id", "?")
            count = int(entry.get("count", 0))
            ui.console.print(
                f"[dim]  · {doc_id}: {count} hit(s)[/dim]"
            )
    if candidates_path is not None:
        ui.console.print(
            "[yellow]Candidates export:[/yellow] "
            f"{candidates_path}"
        )


def _export_irb_candidates(
    target_dir: Path, warnings: dict[str, Any]
) -> Path:
    """Write collision-safe ``irb_name_candidates.jsonl`` under output dir."""
    out_dir = target_dir / "agoraiq_output"
    dest = resolve_collision_safe_path(out_dir / "irb_name_candidates.jsonl")
    return write_irb_name_candidates_jsonl(dest, warnings)


def _parse_csv_tokens(raw: str) -> list[str]:
    """Split a comma-separated CLI option into non-empty stripped tokens."""
    return [tok.strip() for tok in raw.split(",") if tok.strip()]


def _tolerate_narrow_console_encoding() -> None:
    """Never crash on output a non-UTF-8 stream cannot encode.

    On Chinese-locale Windows, piped or redirected output is GBK, which has
    no emoji; Rich then raised UnicodeEncodeError. Keep the stream's
    encoding (so Chinese still reads correctly) and replace only the
    characters it cannot represent.
    """
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower()
        if encoding.replace("-", "").startswith("utf"):
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="replace")
        except (OSError, ValueError):  # pragma: no cover - exotic streams
            continue


def _version_callback(value: bool) -> None:
    """Print the installed AgoraIQ version and exit."""
    if value:
        typer.echo(f"AgoraIQ {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main_callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show AgoraIQ version and exit.",
        ),
    ] = False,
) -> None:
    """Show welcome banner when `agora` is invoked with no subcommand."""
    _ = version
    _tolerate_narrow_console_encoding()
    if ctx.invoked_subcommand is None:
        ui = TerminalUI()
        ui.show_welcome()


@app.command("run")
def run_cmd(
    goal: Annotated[
        str,
        typer.Argument(help="Plain-English CSS research goal."),
    ],
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Fieldwork corpus directory."),
    ] = Path("."),
    dataset: Annotated[
        str | None,
        typer.Option("--dataset", help="Built-in CSS dataset ID."),
    ] = None,
    codebook: Annotated[
        Path | None,
        typer.Option("--codebook", help="Custom JSON codebook path."),
    ] = None,
    inductive: Annotated[
        bool,
        typer.Option("--inductive", help="Discover inductive codebook."),
    ] = False,
    topology: Annotated[
        NetworkTopology,
        typer.Option("--topology", "-t", help="Social network topology."),
    ] = NetworkTopology.ECHO_CHAMBER,
    dynamics: Annotated[
        DynamicsModel,
        typer.Option("--dynamics", help="Opinion dynamics model."),
    ] = DynamicsModel.HEGSELMANN_KRAUSE,
    intervention: Annotated[
        InterventionStrategy,
        typer.Option("--intervention", help="Intervention strategy."),
    ] = InterventionStrategy.FRAMING_SHOCK,
    duration_ticks: Annotated[
        int,
        typer.Option("--duration-ticks", min=1, help="Intervention duration."),
    ] = 1,
    rewire_bridges: Annotated[
        int,
        typer.Option("--rewire-bridges", min=0, help="Bridge edges to add."),
    ] = 3,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
    ticks: Annotated[
        int,
        typer.Option("--ticks", min=1, help="Simulation ticks."),
    ] = 15,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Auto-approve WRITE_SAFE steps."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline engine."),
    ] = False,
    text_column: TextColumnOpt = None,
    speaker_column: SpeakerColumnOpt = None,
    group_column: GroupColumnOpt = None,
    id_column: IdColumnOpt = None,
    warn_names: WarnNamesOpt = False,
    redact_names: RedactNamesOpt = False,
) -> None:
    """Execute the full 5-stage empirical-to-simulation CSS workflow."""
    ui = TerminalUI()
    try:
        extra_params = _build_extra_params(
            dataset=dataset,
            codebook=codebook,
            inductive=inductive,
            dynamics=dynamics,
            intervention=intervention,
            duration_ticks=duration_ticks,
            rewire_bridges=rewire_bridges,
            text_column=text_column,
            speaker_column=speaker_column,
            group_column=group_column,
            id_column=id_column,
            warn_names=warn_names,
            redact_names=redact_names,
        )
    except Exception as exc:
        ui.console.print(f"[bold red]Invalid options:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    orchestrator = WorkflowOrchestrator(
        storage=_build_storage(),
        planner=ParameterizedWorkflowPlanner(
            force_offline=offline, extra_params=extra_params
        ),
        ui=ui,
    )
    status = orchestrator.execute_goal(
        goal=goal,
        target_directory=directory,
        auto_approve=yes,
        topology=topology.value,
        seed=seed,
        ticks=ticks,
    )
    if status != StepStatus.COMPLETED:
        raise typer.Exit(code=1)


@app.command("demo")
def demo_cmd(
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Directory for demo sandbox corpus."),
    ] = Path("./agoraiq_demo_sandbox"),
    dataset: Annotated[
        str | None,
        typer.Option("--dataset", help="Built-in CSS dataset ID."),
    ] = None,
    codebook: Annotated[
        Path | None,
        typer.Option("--codebook", help="Custom JSON codebook path."),
    ] = None,
    inductive: Annotated[
        bool,
        typer.Option("--inductive", help="Discover inductive codebook."),
    ] = False,
    topology: Annotated[
        NetworkTopology,
        typer.Option("--topology", "-t", help="Social network topology."),
    ] = NetworkTopology.ECHO_CHAMBER,
    dynamics: Annotated[
        DynamicsModel,
        typer.Option("--dynamics", help="Opinion dynamics model."),
    ] = DynamicsModel.HEGSELMANN_KRAUSE,
    intervention: Annotated[
        InterventionStrategy,
        typer.Option("--intervention", help="Intervention strategy."),
    ] = InterventionStrategy.FRAMING_SHOCK,
    duration_ticks: Annotated[
        int,
        typer.Option("--duration-ticks", min=1, help="Intervention duration."),
    ] = 1,
    rewire_bridges: Annotated[
        int,
        typer.Option("--rewire-bridges", min=0, help="Bridge edges to add."),
    ] = 3,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
    ticks: Annotated[
        int,
        typer.Option("--ticks", min=1, help="Simulation ticks."),
    ] = 15,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Auto-approve WRITE_SAFE steps."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline engine."),
    ] = True,
    text_column: TextColumnOpt = None,
    speaker_column: SpeakerColumnOpt = None,
    group_column: GroupColumnOpt = None,
    id_column: IdColumnOpt = None,
    warn_names: WarnNamesOpt = False,
    redact_names: RedactNamesOpt = False,
) -> None:
    """Provision 5 sample CSS transcripts and run the full pipeline."""
    ui = TerminalUI()
    ui.show_welcome()
    try:
        extra_params = _build_extra_params(
            dataset=dataset,
            codebook=codebook,
            inductive=inductive,
            dynamics=dynamics,
            intervention=intervention,
            duration_ticks=duration_ticks,
            rewire_bridges=rewire_bridges,
            text_column=text_column,
            speaker_column=speaker_column,
            group_column=group_column,
            id_column=id_column,
            warn_names=warn_names,
            redact_names=redact_names,
        )
    except Exception as exc:
        ui.console.print(f"[bold red]Invalid options:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    resolved_dir = directory.expanduser().resolve()
    if dataset is not None:
        resolved_dir.mkdir(parents=True, exist_ok=True)
        materialize_dataset(dataset, resolved_dir)
        sandbox_path = resolved_dir
    else:
        sandbox_path = create_demo_corpus(resolved_dir)

    orchestrator = WorkflowOrchestrator(
        storage=_build_storage(),
        planner=ParameterizedWorkflowPlanner(
            force_offline=offline, extra_params=extra_params
        ),
        ui=ui,
    )
    status = orchestrator.execute_goal(
        goal=(
            "Code AI governance, labor, and civic fieldwork transcripts, "
            "extract discourse graph, and test deliberative bridging shock"
        ),
        target_directory=sandbox_path,
        auto_approve=yes,
        topology=topology.value,
        seed=seed,
        ticks=ticks,
    )
    if status != StepStatus.COMPLETED:
        raise typer.Exit(code=1)


@app.command("code")
def code_cmd(
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Fieldwork corpus directory."),
    ] = Path("."),
    dataset: Annotated[
        str | None,
        typer.Option("--dataset", help="Built-in CSS dataset ID."),
    ] = None,
    codebook: Annotated[
        Path | None,
        typer.Option("--codebook", help="Custom JSON codebook path."),
    ] = None,
    inductive: Annotated[
        bool,
        typer.Option("--inductive", help="Discover inductive codebook."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline coder."),
    ] = False,
    text_column: TextColumnOpt = None,
    speaker_column: SpeakerColumnOpt = None,
    group_column: GroupColumnOpt = None,
    id_column: IdColumnOpt = None,
    warn_names: WarnNamesOpt = False,
    redact_names: RedactNamesOpt = False,
) -> None:
    """Run PII redaction + dual-pass qualitative coding and Cohen's kappa."""
    ui = TerminalUI()
    try:
        extra_params = _build_extra_params(
            dataset=dataset,
            codebook=codebook,
            inductive=inductive,
            text_column=text_column,
            speaker_column=speaker_column,
            group_column=group_column,
            id_column=id_column,
            warn_names=warn_names,
            redact_names=redact_names,
        )
    except Exception as exc:
        ui.console.print(f"[bold red]Invalid options:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    target_str = str(directory.expanduser().resolve())
    params: dict[str, Any] = {
        "target_dir": target_str,
        "force_offline": offline,
        **extra_params,
    }

    s1 = WorkflowStep(
        step_id=1,
        title="Ingest & Redact PII",
        description="Sanitize fieldwork corpus",
        action_type=ActionType.INGEST_AND_REDACT,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters=params,
    )
    s2 = WorkflowStep(
        step_id=2,
        title="Dual-Pass Qualitative Coding",
        description="Compute span-grounded annotations and Cohen's kappa",
        action_type=ActionType.QUALITATIVE_CODING,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters=params,
    )
    for step in (s1, s2):
        out = execute_step_action(step)
        ver = verify_step_execution(step, out)
        ui.show_verification(step, ver)
        if not ver.verified:
            raise typer.Exit(code=1)
        if "irb_warnings" in out:
            cand = out.get("irb_name_candidates_path")
            _print_irb_warnings(
                ui,
                out["irb_warnings"],
                candidates_path=Path(cand) if cand else None,
            )
        if "irr_report" in out:
            ui.show_irr_summary(IRRReport.model_validate(out["irr_report"]))


@app.command("simulate")
def simulate_cmd(
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Coded corpus directory."),
    ] = Path("."),
    topology: Annotated[
        NetworkTopology,
        typer.Option("--topology", "-t", help="Social network topology."),
    ] = NetworkTopology.ECHO_CHAMBER,
    dynamics: Annotated[
        DynamicsModel,
        typer.Option("--dynamics", help="Opinion dynamics model."),
    ] = DynamicsModel.HEGSELMANN_KRAUSE,
    intervention: Annotated[
        InterventionStrategy,
        typer.Option("--intervention", help="Intervention strategy."),
    ] = InterventionStrategy.FRAMING_SHOCK,
    duration_ticks: Annotated[
        int,
        typer.Option("--duration-ticks", min=1, help="Intervention duration."),
    ] = 1,
    rewire_bridges: Annotated[
        int,
        typer.Option("--rewire-bridges", min=0, help="Bridge edges to add."),
    ] = 3,
    ticks: Annotated[
        int,
        typer.Option("--ticks", min=1, help="Simulation ticks."),
    ] = 15,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
) -> None:
    """Compile grounded agents from a coded corpus and run twin-world ABSS."""
    ui = TerminalUI()
    target_str = str(directory.expanduser().resolve())
    params: dict[str, Any] = {
        "target_dir": target_str,
        "topology": topology.value,
        "dynamics_model": dynamics.value,
        "intervention_strategy": intervention.value,
        "duration_ticks": duration_ticks,
        "rewire_bridges": rewire_bridges,
        "ticks": ticks,
        "seed": seed,
    }
    s3 = WorkflowStep(
        step_id=1,
        title="Build Discourse Graph & Compile Agents",
        description="Compile empirical SocialAgentProfile instances",
        action_type=ActionType.BUILD_DISCOURSE_GRAPH,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters=params,
    )
    s4 = WorkflowStep(
        step_id=2,
        title="Run Seeded Twin-World Simulation",
        description="Compare Baseline vs. Counterfactual trajectories",
        action_type=ActionType.RUN_SOCIAL_SIMULATION,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters=params,
    )
    for step in (s3, s4):
        out = execute_step_action(step)
        ver = verify_step_execution(step, out)
        ui.show_verification(step, ver)
        if not ver.verified:
            raise typer.Exit(code=1)
        if "simulation_result" in out:
            ui.show_simulation_summary(
                SimulationComparisonResult.model_validate(
                    out["simulation_result"]
                )
            )


@app.command("eval")
def eval_cmd(
    dataset: Annotated[
        str | None,
        typer.Option("--dataset", help="Built-in CSS dataset ID."),
    ] = None,
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Corpus/output directory."),
    ] = Path("."),
    codebook: Annotated[
        Path | None,
        typer.Option("--codebook", help="Custom JSON codebook path."),
    ] = None,
    inductive: Annotated[
        bool,
        typer.Option("--inductive", help="Discover inductive codebook."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option(
            "--offline/--live", help="Run deterministic offline eval."
        ),
    ] = True,
    model: Annotated[
        str | None,
        typer.Option("--model", help="Optional LLM model override."),
    ] = None,
    text_column: TextColumnOpt = None,
    speaker_column: SpeakerColumnOpt = None,
    group_column: GroupColumnOpt = None,
    id_column: IdColumnOpt = None,
    warn_names: WarnNamesOpt = False,
    redact_names: RedactNamesOpt = False,
) -> None:
    """Evaluate qualitative coding quality against gold labels & spans."""
    ui = TerminalUI()
    resolved_dir = directory.expanduser().resolve()
    try:
        if dataset is not None:
            records = get_builtin_dataset(dataset)
        else:
            ingest_opts = ingest_options_from_mapping(
                {
                    "text_column": text_column,
                    "speaker_column": speaker_column,
                    "group_column": group_column,
                    "id_column": id_column,
                    "warn_names": warn_names,
                    "redact_names": redact_names,
                }
            )
            ingested = ingest_and_redact_corpus(
                resolved_dir, options=ingest_opts
            )
            records = ingested["records"]
            if "irb_warnings" in ingested:
                cand = _export_irb_candidates(
                    resolved_dir, ingested["irb_warnings"]
                )
                _print_irb_warnings(
                    ui, ingested["irb_warnings"], candidates_path=cand
                )

        if codebook is not None:
            cb = load_codebook(codebook)
        elif inductive:
            cb = discover_inductive_codebook(
                records, force_offline=offline, model=model
            )
        else:
            cb = default_css_codebook()
    except Exception as exc:
        ui.console.print(f"[bold red]Evaluation failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    report = evaluate_coding(
        records,
        codebook=cb,
        dataset_id=dataset,
        force_offline=offline,
        model=model,
    )
    out_dir = resolved_dir / "agoraiq_output"
    written = write_evaluation_report(
        report,
        out_dir,
        storage=_build_storage(),
        target_directory=str(resolved_dir),
    )
    ver = verify_evaluation_report(written)
    if not ver.verified:
        ui.console.print(f"  [bold red]{ver.message}[/bold red]")
        raise typer.Exit(code=1)
    ui.console.print(f"  [bold green]{ver.message}[/bold green]")
    ui.show_evaluation_summary(report)


@app.command("ablate")
def ablate_cmd(
    dataset: Annotated[
        str | None,
        typer.Option("--dataset", help="Built-in CSS dataset ID."),
    ] = None,
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Corpus/output directory."),
    ] = Path("."),
    seeds: Annotated[
        str,
        typer.Option("--seeds", help="Comma-separated random seeds."),
    ] = "42,43,44",
    topologies: Annotated[
        str,
        typer.Option(
            "--topologies", help="Comma-separated network topologies."
        ),
    ] = "echo_chamber,watts_strogatz",
    dynamics: Annotated[
        str,
        typer.Option("--dynamics", help="Comma-separated dynamics models."),
    ] = "hegselmann_krause",
    interventions: Annotated[
        str,
        typer.Option(
            "--interventions", help="Comma-separated intervention strategies."
        ),
    ] = "framing_shock",
    include_ungrounded: Annotated[
        bool,
        typer.Option(
            "--include-ungrounded/--no-ungrounded",
            help="Include ungrounded random-agent baseline.",
        ),
    ] = True,
    ticks: Annotated[
        int,
        typer.Option("--ticks", min=1, help="Simulation ticks per run."),
    ] = 15,
    offline: Annotated[
        bool,
        typer.Option("--offline/--live", help="Force offline coding/sim."),
    ] = True,
    text_column: TextColumnOpt = None,
    speaker_column: SpeakerColumnOpt = None,
    group_column: GroupColumnOpt = None,
    id_column: IdColumnOpt = None,
    warn_names: WarnNamesOpt = False,
    redact_names: RedactNamesOpt = False,
) -> None:
    """Run factorial multi-seed & grounded-vs-ungrounded ablation sweeps."""
    ui = TerminalUI()
    resolved_dir = directory.expanduser().resolve()
    try:
        seed_list = [int(tok) for tok in _parse_csv_tokens(seeds)]
        topo_list = [
            NetworkTopology(tok) for tok in _parse_csv_tokens(topologies)
        ]
        dyn_list = [DynamicsModel(tok) for tok in _parse_csv_tokens(dynamics)]
        int_list = [
            InterventionStrategy(tok)
            for tok in _parse_csv_tokens(interventions)
        ]
        spec = AblationExperimentSpec(
            seeds=seed_list,
            topologies=topo_list,
            dynamics_models=dyn_list,
            intervention_strategies=int_list,
            include_ungrounded_baseline=include_ungrounded,
            ticks=ticks,
        )
        if dataset is not None:
            records = get_builtin_dataset(dataset)
        else:
            ingest_opts = ingest_options_from_mapping(
                {
                    "text_column": text_column,
                    "speaker_column": speaker_column,
                    "group_column": group_column,
                    "id_column": id_column,
                    "warn_names": warn_names,
                    "redact_names": redact_names,
                }
            )
            ingested = ingest_and_redact_corpus(
                resolved_dir, options=ingest_opts
            )
            records = ingested["records"]
            if "irb_warnings" in ingested:
                cand = _export_irb_candidates(
                    resolved_dir, ingested["irb_warnings"]
                )
                _print_irb_warnings(
                    ui, ingested["irb_warnings"], candidates_path=cand
                )
    except Exception as exc:
        ui.console.print(f"[bold red]Ablation failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    annotations, _ = run_dual_pass_coding(records, force_offline=offline)
    result = run_ablation_study(
        records, annotations, spec, force_offline=offline
    )
    out_dir = resolved_dir / "agoraiq_output"
    written = write_ablation_result(
        result,
        out_dir,
        storage=_build_storage(),
        target_directory=str(resolved_dir),
    )
    ver = verify_ablation_result(written)
    if not ver.verified:
        ui.console.print(f"  [bold red]{ver.message}[/bold red]")
        raise typer.Exit(code=1)
    ui.console.print(f"  [bold green]{ver.message}[/bold green]")
    ui.show_ablation_summary(result)


@app.command("serve")
def serve_cmd(
    host: Annotated[
        str,
        typer.Option("--host", help="Bind host (localhost-only by default)."),
    ] = "127.0.0.1",
    port: Annotated[
        int,
        typer.Option("--port", min=1, max=65535, help="Bind TCP port."),
    ] = 8765,
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Workspace root directory."),
    ] = Path("."),
    allow_remote: Annotated[
        bool,
        typer.Option(
            "--allow-remote",
            help="Explicitly allow binding to a non-localhost interface.",
        ),
    ] = False,
) -> None:
    """Launch the local interactive FastAPI Web Workbench."""
    ui = TerminalUI()
    if host not in _LOCALHOST_HOSTS and not allow_remote:
        ui.console.print(
            f"[bold red]Refusing to bind to non-localhost host '{host}' "
            "without --allow-remote.[/bold red]\n"
            "Use --host 127.0.0.1 (default) or pass --allow-remote explicitly."
        )
        raise typer.Exit(code=1)

    try:
        import uvicorn

        from agoraiq.web.api import create_app
    except ImportError as exc:
        ui.console.print(
            "[bold red]Web Workbench dependencies are not installed.[/bold red]"
            '\nInstall them with: pip install "agoraiq[web]"'
        )
        raise typer.Exit(code=1) from exc

    workspace = directory.expanduser().resolve()
    web_app = create_app(storage=_build_storage(), workspace_root=workspace)
    ui.console.print(
        f"[bold medium_purple1]AgoraIQ Web Workbench[/bold medium_purple1] "
        f"serving [cyan]http://{host}:{port}[/cyan] (workspace: {workspace})"
    )
    uvicorn.run(web_app, host=host, port=port)


@app.command("wizard")
def wizard_cmd(
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Auto-approve WRITE_SAFE steps."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline mode."),
    ] = True,
) -> None:
    """Launch an interactive guided workflow wizard for researchers."""
    ui = TerminalUI()
    ui.show_welcome()
    mode = questionary.select(
        "Select your Computational Social Science task:",
        choices=[
            "Run interactive CSS sandbox demo",
            "Analyze an existing fieldwork corpus directory",
            "View provenance run history",
        ],
    ).ask()

    if mode is None:
        return

    if mode == "View provenance run history":
        ui.show_history(_build_storage().list_runs(limit=15))
        return

    topo_choice = questionary.select(
        "Choose social network topology:",
        choices=[t.value for t in NetworkTopology],
        default=NetworkTopology.ECHO_CHAMBER.value,
    ).ask() or NetworkTopology.ECHO_CHAMBER.value

    dir_str = questionary.text(
        "Target directory path:",
        default="./agoraiq_demo_sandbox",
    ).ask() or "./agoraiq_demo_sandbox"

    target_dir = Path(dir_str).expanduser().resolve()
    if mode == "Run interactive CSS sandbox demo":
        create_demo_corpus(target_dir)

    orchestrator = WorkflowOrchestrator(
        storage=_build_storage(),
        planner=WorkflowPlanner(force_offline=offline),
        ui=ui,
    )
    status = orchestrator.execute_goal(
        goal="Guided wizard CSS empirical-to-simulation study",
        target_directory=target_dir,
        auto_approve=yes,
        topology=str(topo_choice),
        seed=42,
    )
    if status != StepStatus.COMPLETED:
        raise typer.Exit(code=1)


@app.command("report")
def report_cmd(
    directory: Annotated[
        Path,
        typer.Option("--dir", "-d", help="Simulated corpus directory."),
    ] = Path("."),
) -> None:
    """Export Markdown replication report and interactive HTML observatory."""
    ui = TerminalUI()
    target_str = str(directory.expanduser().resolve())
    step = WorkflowStep(
        step_id=1,
        title="Export Replication Package & Observatory",
        description="Write replication_report.md and explorer.html",
        action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
        risk_level=RiskLevel.WRITE_SAFE,
        parameters={"target_dir": target_str},
    )
    out = execute_step_action(step)
    ver = verify_step_execution(step, out)
    ui.show_verification(step, ver)
    if not ver.verified:
        raise typer.Exit(code=1)


@app.command("demo-site")
def demo_site_cmd(
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Folder to write index.html into."),
    ] = Path("agoraiq_demo_site"),
    corpus: Annotated[
        Path | None,
        typer.Option(
            "--corpus", help="hearings.jsonl from `agora hearings`."
        ),
    ] = None,
    ui: Annotated[
        str,
        typer.Option(
            "--ui", help="vanilla (default) or react (optional React build)."
        ),
    ] = "vanilla",
) -> None:
    """Build the zero-install what-if demo page (example or hearing data)."""
    if ui not in DEMO_UIS:
        raise typer.BadParameter(f"--ui must be one of {', '.join(DEMO_UIS)}")
    if corpus is None:
        payload = build_demo_payload(
            DEFAULT_DATASET,
            seeds=DEFAULT_SEEDS,
            strategies=DEFAULT_STRATEGIES,
        )
    else:
        lines = corpus.read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in lines if line.strip()]
        payload = build_demo_payload_from_records(
            records,
            dataset={"id": corpus.stem, "kind": "public_hearing"},
            seeds=DEFAULT_SEEDS,
            strategies=DEFAULT_STRATEGIES,
        )
    out_dir = out.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    index = out_dir / "index.html"
    index.write_text(render_demo_html(payload, ui=ui), encoding="utf-8")
    # Plain ASCII output: some Windows consoles cannot print emoji.
    typer.echo(f"Demo written to {index}")


@app.command("hearings")
def hearings_cmd(
    query: Annotated[
        str, typer.Option("--query", "-q", help="GovInfo hearing topic.")
    ] = "artificial intelligence",
    count: Annotated[
        int,
        typer.Option("--count", "-n", min=1, max=20, help="Hearings."),
    ] = 5,
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Folder for hearings.jsonl."),
    ] = Path("agoraiq_hearings"),
) -> None:
    """Download congressional hearings (GovInfo) as a role-only corpus."""
    key = resolve_api_key("GOVINFO_API_KEY") or "DEMO_KEY"
    try:
        hits = search_hearings(query, limit=count, api_key=key)
    except ValueError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from exc
    rows: list[dict[str, Any]] = []
    for hit in hits:
        package_id = str(hit.get("packageId") or "")
        try:
            transcript = fetch_hearing_text(package_id, api_key=key)
        except Exception as exc:  # noqa: BLE001 - one bad hearing, not all
            typer.echo(f"Skipped {package_id}: {exc}")
            continue
        rows.extend(
            hearing_records(
                transcript,
                package_id=package_id,
                title=str(hit.get("title") or package_id),
            )
        )
    if not rows:
        typer.echo("No hearing text could be downloaded.")
        raise typer.Exit(code=1)
    out_dir = out.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "hearings.jsonl"
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    # Plain ASCII output: some Windows consoles cannot print emoji.
    typer.echo(f"{len(rows)} turns from {len(hits)} hearings -> {path}")


@app.command("fetch-url")
def fetch_url_cmd(
    url: Annotated[str, typer.Argument(help="Public page or file URL.")],
    reader: Annotated[
        str,
        typer.Option(
            "--reader",
            help=(
                "local (default, stays on this machine), firecrawl, "
                "jina, tinyfish."
            ),
        ),
    ] = "local",
    workspace: Annotated[
        Path,
        typer.Option("--workspace", "-w", help="Workspace for studies/."),
    ] = Path("."),
) -> None:
    """Snapshot one public URL into a read-only study folder."""
    try:
        item = SourceItem(
            type=SourceType.DIRECT_URL, label="Fetched URL", url=url,
            reader=reader,
        )
    except ValueError as exc:
        typer.echo(f"Invalid options: {exc}")
        raise typer.Exit(code=1) from exc
    if reader != "local":
        # Plain ASCII: some Windows consoles cannot print emoji.
        typer.echo(
            f"Note: '{reader}' is a third-party service. It receives this URL "
            "and the page content. You are responsible for the site's terms "
            "of use. Use --reader local to keep everything on this machine."
        )
    bundle = SourceBundle(id="fetch-url", name="Fetch URL", sources=[item])
    result = fetch_source_bundle(bundle, workspace.expanduser().resolve())
    for error in result.errors:
        typer.echo(f"Error: {error}")
    for record in result.files:
        typer.echo(f"Snapshot: {record.filename} (reader: {record.reader})")
    typer.echo(f"Study folder: {result.target_directory}")
    if result.errors and not result.files:
        raise typer.Exit(code=1)


@app.command("history")
def history_cmd(
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", min=1, help="Maximum runs to display."),
    ] = 20,
) -> None:
    """Display auditable run history from the SQLite provenance ledger."""
    ui = TerminalUI()
    storage = _build_storage()
    ui.show_history(storage.list_runs(limit=limit))
