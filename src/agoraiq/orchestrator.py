"""Risk-tiered workflow orchestrator with verification and error recovery."""

from __future__ import annotations

from pathlib import Path

from agoraiq.models import (
    IRRReport,
    RiskLevel,
    SimulationComparisonResult,
    StepExecutionRecord,
    StepStatus,
    WorkflowStep,
)
from agoraiq.planner import WorkflowPlanner
from agoraiq.storage import ProvenanceStorage
from agoraiq.tools import execute_step_action, preview_step_action
from agoraiq.ui import TerminalUI
from agoraiq.verifier import verify_step_execution


class WorkflowOrchestrator:
    """Drives the 5-stage CSS pipeline under 3-tier safety guardrails."""

    def __init__(
        self,
        storage: ProvenanceStorage | None = None,
        planner: WorkflowPlanner | None = None,
        ui: TerminalUI | None = None,
    ) -> None:
        """Initialize orchestrator with storage, planner, and UI components."""
        self.storage = storage or ProvenanceStorage()
        self.planner = planner or WorkflowPlanner()
        self.ui = ui or TerminalUI()
        self.last_run_id: str | None = None

    @staticmethod
    def _should_confirm_step(step: WorkflowStep, auto_approve: bool) -> bool:
        """Determine whether human approval is required for this step.

        DESTRUCTIVE steps ALWAYS require explicit confirmation even when
        ``auto_approve=True`` (--yes).
        """
        if step.risk_level == RiskLevel.DESTRUCTIVE:
            return True
        if step.risk_level == RiskLevel.READ_ONLY:
            return False
        return not auto_approve

    def execute_goal(
        self,
        goal: str,
        target_directory: Path | str,
        auto_approve: bool = False,
        topology: str = "echo_chamber",
        seed: int = 42,
        ticks: int = 15,
    ) -> StepStatus:
        """Plan, preview, execute, verify, and log a complete CSS workflow."""
        target_path = Path(target_directory).expanduser().resolve()
        plan = self.planner.create_plan(
            goal=goal,
            target_directory=target_path,
            topology=topology,
            seed=seed,
            ticks=ticks,
        )
        run_record = self.storage.create_run(
            goal=goal,
            target_directory=str(target_path),
            topology=topology,
            seed=seed,
        )
        self.last_run_id = run_record.run_id
        self.ui.show_plan(plan)

        for step in plan.steps:
            preview_lines = preview_step_action(step)
            self.ui.show_dry_run_preview(step, preview_lines)

            if self._should_confirm_step(step, auto_approve):
                if not self.ui.confirm_step(step):
                    self.storage.record_step(
                        StepExecutionRecord(
                            run_id=run_record.run_id,
                            step_id=step.step_id,
                            title=step.title,
                            action_type=step.action_type,
                            risk_level=step.risk_level,
                            status=StepStatus.CANCELLED,
                            verified=False,
                            verification_message="Cancelled by user.",
                        )
                    )
                    self.storage.update_run_status(
                        run_record.run_id, StepStatus.CANCELLED
                    )
                    return StepStatus.CANCELLED

            while True:
                try:
                    output = execute_step_action(step)
                    verification = verify_step_execution(step, output)
                    if not verification.verified:
                        raise RuntimeError(verification.message)

                    self.ui.show_verification(step, verification)

                    if "irr_report" in output:
                        irr = IRRReport.model_validate(output["irr_report"])
                        self.storage.save_irr_report(run_record.run_id, irr)
                        self.ui.show_irr_summary(irr)

                    if "simulation_result" in output:
                        sim = SimulationComparisonResult.model_validate(
                            output["simulation_result"]
                        )
                        self.storage.save_simulation_result(
                            run_record.run_id, sim
                        )
                        self.ui.show_simulation_summary(sim)

                    self.storage.record_step(
                        StepExecutionRecord(
                            run_id=run_record.run_id,
                            step_id=step.step_id,
                            title=step.title,
                            action_type=step.action_type,
                            risk_level=step.risk_level,
                            status=StepStatus.COMPLETED,
                            verified=True,
                            verification_message=verification.message,
                            output_summary=str(output.get("summary", "")),
                        )
                    )
                    break
                except Exception as exc:
                    decision = self.ui.prompt_error_recovery(step, exc)
                    if decision == "Retry":
                        continue
                    if decision == "Skip":
                        self.storage.record_step(
                            StepExecutionRecord(
                                run_id=run_record.run_id,
                                step_id=step.step_id,
                                title=step.title,
                                action_type=step.action_type,
                                risk_level=step.risk_level,
                                status=StepStatus.SKIPPED,
                                verified=False,
                                verification_message=f"Skipped after: {exc}",
                            )
                        )
                        break
                    self.storage.record_step(
                        StepExecutionRecord(
                            run_id=run_record.run_id,
                            step_id=step.step_id,
                            title=step.title,
                            action_type=step.action_type,
                            risk_level=step.risk_level,
                            status=StepStatus.FAILED,
                            verified=False,
                            verification_message=str(exc),
                        )
                    )
                    self.storage.update_run_status(
                        run_record.run_id, StepStatus.CANCELLED
                    )
                    return StepStatus.CANCELLED

        self.storage.update_run_status(run_record.run_id, StepStatus.COMPLETED)
        return StepStatus.COMPLETED
