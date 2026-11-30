"""Rich purple terminal UI, risk badges, CSS tables, and error translation."""

from __future__ import annotations

import os
import sys

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agoraiq import __version__
from agoraiq.models import (
    AblationResult,
    EvaluationReport,
    IRRReport,
    RiskLevel,
    SimulationComparisonResult,
    StepStatus,
    VerificationResult,
    WorkflowPlan,
    WorkflowRunRecord,
    WorkflowStep,
)


def format_risk_badge(risk_level: RiskLevel) -> str:
    """Format a color-coded Rich badge for a workflow step's RiskLevel."""
    if risk_level == RiskLevel.READ_ONLY:
        return "[bold green][READ_ONLY][/bold green]"
    if risk_level == RiskLevel.WRITE_SAFE:
        return "[bold yellow][WRITE_SAFE][/bold yellow]"
    return "[bold red][DESTRUCTIVE][/bold red]"


def translate_error_to_plain_english(error: Exception) -> str:
    """Translate technical Python exceptions into actionable plain English."""
    if isinstance(error, FileNotFoundError):
        return (
            f"AgoraIQ could not find the requested folder or file ({error}). "
            "Please check the directory path and try again."
        )
    if isinstance(error, NotADirectoryError):
        return (
            f"Expected a corpus folder path, but received a file ({error}). "
            "Please point '--dir' to a directory containing text documents."
        )
    if isinstance(error, PermissionError):
        return (
            f"Permission denied while accessing files ({error}). "
            "Please verify read/write permissions for this directory."
        )
    if isinstance(error, ValueError):
        return (
            f"Invalid input or corpus value detected ({error}). "
            "Ensure the directory contains '.txt', '.md', or '.jsonl' files."
        )
    return (
        f"An unexpected error occurred during execution: {error}. "
        "You can Retry the step, Skip it, or Cancel the workflow safely."
    )


def _is_interactive_tty() -> bool:
    """Check whether terminal prompts can be answered interactively."""
    if os.environ.get("CI", "").lower() in {"1", "true", "yes"}:
        return False
    return sys.stdin.isatty() and sys.stdout.isatty()


class TerminalUI:
    """Rich purple-themed terminal interface for CSS workflows."""

    def __init__(self, console: Console | None = None) -> None:
        """Initialize UI with optional custom Rich console."""
        self.console = console or Console()

    def show_welcome(self) -> None:
        """Render the AgoraIQ banner and quickstart overview."""
        body = (
            f"[bold medium_purple1]AgoraIQ v{__version__}"
            "[/bold medium_purple1] — "
            "Empirically Grounded Qualitative Coding & "
            "Twin-World Social Simulation\n\n"
            "• [cyan]agora demo --yes[/cyan]      "
            "Run full 5-stage CSS sandbox study\n"
            "• [cyan]agora run \"<goal>\"[/cyan]    "
            "Execute empirical-to-simulation pipeline\n"
            "• [cyan]agora code --dir ...[/cyan]  "
            "Dual-pass coding + Cohen's κ IRR\n"
            "• [cyan]agora simulate[/cyan]        "
            "Seeded twin-world deliberation lab\n"
            "• [cyan]agora eval[/cyan]            "
            "Evaluate coding F1, κ, α & span fidelity\n"
            "• [cyan]agora ablate[/cyan]          "
            "Multi-seed & grounded-vs-ungrounded ablation\n"
            "• [cyan]agora report --dir ...[/cyan]"
            "Export interactive HTML observatory\n"
            "• [cyan]agora serve[/cyan]           "
            "Launch local interactive Web Workbench\n"
            "• [cyan]agora wizard[/cyan]          "
            "Guided interactive researcher menu\n"
            "• [cyan]agora history[/cyan]         "
            "Inspect SQLite provenance ledger"
        )
        self.console.print(
            Panel(
                body,
                title="[bold magenta]🏛️  AgoraIQ CSS Platform[/bold magenta]",
                border_style="medium_purple1",
            )
        )

    def show_plan(self, plan: WorkflowPlan) -> None:
        """Display the multi-step workflow plan table with risk badges."""
        table = Table(
            title=f"Workflow Plan: {plan.goal}",
            border_style="medium_purple1",
            show_lines=True,
        )
        table.add_column("#", justify="right", style="cyan", width=4)
        table.add_column("Stage", style="bold white")
        table.add_column("Action", style="magenta")
        table.add_column("Safety Tier", justify="center")
        for step in plan.steps:
            table.add_row(
                str(step.step_id),
                f"{step.title}\n[dim]{step.description}[/dim]",
                step.action_type.value,
                format_risk_badge(step.risk_level),
            )
        self.console.print(table)

    def show_dry_run_preview(
        self, step: WorkflowStep, preview_lines: list[str]
    ) -> None:
        """Render a dry-run preview panel before mutating or exporting data."""
        bullet_text = "\n".join(f"  • {line}" for line in preview_lines)
        title = (
            f"Step {step.step_id}: {step.title} "
            f"{format_risk_badge(step.risk_level)}"
        )
        self.console.print(
            Panel(
                bullet_text,
                title=title,
                subtitle="Dry-Run Safety Preview",
                border_style="purple",
            )
        )

    def confirm_step(self, step: WorkflowStep) -> bool:
        """Prompt user approval for WRITE_SAFE or DESTRUCTIVE steps."""
        if not _is_interactive_tty():
            return step.risk_level != RiskLevel.DESTRUCTIVE
        prompt_msg = (
            f"Proceed with Step {step.step_id} ({step.title}) "
            f"[{step.risk_level.value}]?"
        )
        answer = questionary.confirm(prompt_msg, default=True).ask()
        return bool(answer)

    def show_verification(
        self, step: WorkflowStep, result: VerificationResult
    ) -> None:
        """Print post-step disk and scientific verification status."""
        style = "bold green" if result.verified else "bold red"
        self.console.print(
            f"  [{style}]Step {step.step_id}: {result.message}[/{style}]"
        )

    def show_irr_summary(self, report: IRRReport) -> None:
        """Render Inter-Coder Reliability Cohen's kappa summary table."""
        table = Table(
            title=(
                f"Inter-Coder Reliability (Macro Cohen's κ = "
                f"{report.cohens_kappa:.4f} | Agreement = "
                f"{report.percent_agreement:.1%})"
            ),
            border_style="medium_purple1",
        )
        table.add_column("Construct ID", style="cyan")
        table.add_column("Cohen's κ", justify="right", style="bold white")
        for code_id, kappa in sorted(report.per_code_kappa.items()):
            table.add_row(code_id, f"{kappa:.4f}")
        self.console.print(table)

    def show_simulation_summary(
        self, sim: SimulationComparisonResult
    ) -> None:
        """Render Baseline vs. Counterfactual twin-world simulation table."""
        b0 = sim.baseline_trajectory[0]
        bf = sim.baseline_trajectory[-1]
        cf = sim.counterfactual_trajectory[-1]

        table = Table(
            title=(
                f"Twin-World Social Simulation ({sim.topology.value}, "
                f"{sim.dynamics_model.value}, "
                f"N={sim.agent_count}, seed={sim.seed})"
            ),
            border_style="medium_purple1",
        )
        table.add_column("World Branch", style="bold magenta")
        table.add_column("Tick 0 Pol.", justify="right")
        table.add_column("Final Pol.", justify="right")
        table.add_column("Final Mean Op.", justify="right")
        table.add_column("Clusters", justify="right")

        table.add_row(
            "Baseline World",
            f"{b0.polarization_index:.4f}",
            f"{bf.polarization_index:.4f}",
            f"{bf.mean_opinion:+.4f}",
            str(bf.consensus_clusters),
        )
        table.add_row(
            f"Counterfactual ({sim.intervention.strategy.value})",
            f"{b0.polarization_index:.4f}",
            f"{cf.polarization_index:.4f}",
            f"{cf.mean_opinion:+.4f}",
            str(cf.consensus_clusters),
        )
        self.console.print(table)
        self.console.print(
            f"  [bold cyan]Treatment Effect (Δ Polarization):[/bold cyan] "
            f"{sim.delta_polarization:+.4f}  |  "
            f"[bold cyan]Δ Mean Opinion:[/bold cyan] "
            f"{sim.delta_mean_opinion:+.4f}"
        )

    def show_evaluation_summary(self, report: EvaluationReport) -> None:
        """Render qualitative coding evaluation metrics table."""
        table = Table(
            title=(
                f"Coding Evaluation ({report.mode}, "
                f"docs={report.num_docs}, anns={report.num_annotations})"
            ),
            border_style="medium_purple1",
        )
        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right", style="bold white")
        table.add_row("Macro F1", f"{report.macro_f1:.4f}")
        table.add_row("Micro F1", f"{report.micro_f1:.4f}")
        table.add_row("Cohen's κ", f"{report.cohens_kappa:.4f}")
        table.add_row("Krippendorff's α", f"{report.krippendorffs_alpha:.4f}")
        table.add_row(
            "Span Grounding Fidelity", f"{report.span_grounding_fidelity:.2%}"
        )
        if report.stance_mae is not None:
            table.add_row("Stance MAE", f"{report.stance_mae:.4f}")
        self.console.print(table)

    def show_ablation_summary(self, result: AblationResult) -> None:
        """Render factorial ablation study summary table."""
        table = Table(
            title=(
                f"Factorial Ablation Study ({len(result.cells)} cells, "
                f"{result.total_runs} runs, ticks={result.spec.ticks})"
            ),
            border_style="medium_purple1",
        )
        table.add_column("Condition", style="cyan")
        table.add_column("Grounded", justify="center")
        table.add_column("Topology", style="magenta")
        table.add_column("Dynamics")
        table.add_column("Intervention")
        table.add_column("Δ Pol (mean ± CI95)", justify="right")
        for cell in result.cells:
            table.add_row(
                cell.condition_id,
                "yes" if cell.grounded else "no",
                cell.topology.value,
                cell.dynamics_model.value,
                cell.intervention_strategy.value,
                (
                    f"{cell.mean_delta_polarization:+.4f} "
                    f"± {cell.ci95_delta_polarization:.4f}"
                ),
            )
        self.console.print(table)

    def prompt_error_recovery(
        self, step: WorkflowStep, error: Exception
    ) -> str:
        """Present plain-English error diagnosis and Retry/Skip/Cancel menu."""
        friendly = translate_error_to_plain_english(error)
        self.console.print(
            Panel(
                friendly,
                title=f"[bold red]Step {step.step_id} Error[/bold red]",
                border_style="red",
            )
        )
        if not _is_interactive_tty():
            return "Cancel"
        choice = questionary.select(
            "How would you like to recover?",
            choices=["Retry", "Skip", "Cancel"],
            default="Cancel",
        ).ask()
        return str(choice or "Cancel")

    def show_history(self, runs: list[WorkflowRunRecord]) -> None:
        """Render recent provenance ledger runs from SQLite."""
        if not runs:
            self.console.print(
                "[dim]No workflow runs recorded in provenance ledger yet.[/dim]"
            )
            return
        table = Table(
            title="AgoraIQ Provenance Ledger",
            border_style="medium_purple1",
        )
        table.add_column("Run ID", style="cyan", no_wrap=True)
        table.add_column("Status", no_wrap=True)
        table.add_column("Topology", style="magenta", no_wrap=True)
        table.add_column("Seed", justify="right", no_wrap=True)
        table.add_column("Cohen's κ", justify="right", no_wrap=True)
        table.add_column("Δ Pol.", justify="right", no_wrap=True)
        table.add_column("Goal")
        for r in runs:
            kappa_str = (
                f"{r.cohens_kappa:.3f}" if r.cohens_kappa is not None else "—"
            )
            dpol_str = (
                f"{r.delta_polarization:+.3f}"
                if r.delta_polarization is not None
                else "—"
            )
            status_color = (
                "green" if r.status == StepStatus.COMPLETED else "yellow"
            )
            table.add_row(
                r.run_id,
                f"[{status_color}]{r.status.value}[/{status_color}]",
                r.topology,
                str(r.seed),
                kappa_str,
                dpol_str,
                r.goal[:42],
            )
        self.console.print(table)
