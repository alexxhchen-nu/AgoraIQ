"""Typer CLI entrypoint (`agora`) for AgoraIQ CSS workflows."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

import questionary
import typer

from agoraiq.models import (
    ActionType,
    IRRReport,
    NetworkTopology,
    RiskLevel,
    SimulationComparisonResult,
    StepStatus,
    WorkflowStep,
)
from agoraiq.orchestrator import WorkflowOrchestrator
from agoraiq.planner import WorkflowPlanner
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import execute_step_action
from agoraiq.ui import TerminalUI
from agoraiq.verifier import verify_step_execution

app = typer.Typer(
    name="agora",
    help=(
        "AgoraIQ — Empirically grounded qualitative coding and multi-agent "
        "social simulation for Computational Social Science."
    ),
    add_completion=False,
)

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


@app.callback(invoke_without_command=True)
def main_callback(ctx: typer.Context) -> None:
    """Show welcome banner when `agora` is invoked with no subcommand."""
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
    topology: Annotated[
        NetworkTopology,
        typer.Option("--topology", "-t", help="Social network topology."),
    ] = NetworkTopology.ECHO_CHAMBER,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
    ticks: Annotated[
        int,
        typer.Option("--ticks", help="Simulation ticks."),
    ] = 15,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Auto-approve WRITE_SAFE steps."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline engine."),
    ] = False,
) -> None:
    """Execute the full 5-stage empirical-to-simulation CSS workflow."""
    ui = TerminalUI()
    orchestrator = WorkflowOrchestrator(
        storage=_build_storage(),
        planner=WorkflowPlanner(force_offline=offline),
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
    topology: Annotated[
        NetworkTopology,
        typer.Option("--topology", "-t", help="Social network topology."),
    ] = NetworkTopology.ECHO_CHAMBER,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
    ticks: Annotated[
        int,
        typer.Option("--ticks", help="Simulation ticks."),
    ] = 15,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Auto-approve WRITE_SAFE steps."),
    ] = False,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline engine."),
    ] = True,
) -> None:
    """Provision 5 sample CSS transcripts and run the full pipeline."""
    ui = TerminalUI()
    ui.show_welcome()
    sandbox_path = create_demo_corpus(directory.expanduser().resolve())
    orchestrator = WorkflowOrchestrator(
        storage=_build_storage(),
        planner=WorkflowPlanner(force_offline=offline),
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
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Force deterministic offline coder."),
    ] = False,
) -> None:
    """Run PII redaction + dual-pass qualitative coding and Cohen's kappa."""
    ui = TerminalUI()
    target_str = str(directory.expanduser().resolve())
    params = {"target_dir": target_str, "force_offline": offline}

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
    ticks: Annotated[
        int,
        typer.Option("--ticks", help="Simulation ticks."),
    ] = 15,
    seed: Annotated[
        int,
        typer.Option("--seed", "-s", help="Deterministic random seed."),
    ] = 42,
) -> None:
    """Compile grounded agents from a coded corpus and run twin-world ABSS."""
    ui = TerminalUI()
    target_str = str(directory.expanduser().resolve())
    params = {
        "target_dir": target_str,
        "topology": topology.value,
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
        if "simulation_result" in out:
            ui.show_simulation_summary(
                SimulationComparisonResult.model_validate(
                    out["simulation_result"]
                )
            )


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


@app.command("history")
def history_cmd(
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", help="Maximum runs to display."),
    ] = 20,
) -> None:
    """Display auditable run history from the SQLite provenance ledger."""
    ui = TerminalUI()
    storage = _build_storage()
    ui.show_history(storage.list_runs(limit=limit))
