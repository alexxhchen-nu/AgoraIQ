"""Deterministic zero-config and LiteLLM CSS workflow planner."""

from __future__ import annotations

import json
import os
from pathlib import Path

import litellm

from agoraiq.models import (
    ActionType,
    RiskLevel,
    WorkflowPlan,
    WorkflowStep,
)


def build_fallback_plan(
    goal: str,
    target_directory: Path | str,
    topology: str = "echo_chamber",
    seed: int = 42,
    ticks: int = 15,
    force_offline: bool = False,
) -> WorkflowPlan:
    """Build the canonical 5-stage Computational Social Science plan."""
    target_str = str(Path(target_directory).expanduser().resolve())
    common_params = {
        "target_dir": target_str,
        "topology": topology,
        "seed": seed,
        "ticks": ticks,
        "force_offline": force_offline,
    }

    steps = [
        WorkflowStep(
            step_id=1,
            title="Corpus Ingestion & Non-Destructive PII Redaction",
            description=(
                "Scan fieldwork documents, compute SHA-256 hashes, and write "
                "PII-redacted copies without mutating primary files."
            ),
            action_type=ActionType.INGEST_AND_REDACT,
            risk_level=RiskLevel.WRITE_SAFE,
            parameters=dict(common_params),
        ),
        WorkflowStep(
            step_id=2,
            title="Dual-Pass Qualitative Coding & Cohen's Kappa IRR",
            description=(
                "Run independent Coder A and Coder B passes with exact "
                "character-span grounding and calculate Cohen's kappa."
            ),
            action_type=ActionType.QUALITATIVE_CODING,
            risk_level=RiskLevel.WRITE_SAFE,
            parameters=dict(common_params),
        ),
        WorkflowStep(
            step_id=3,
            title="Discourse Network & Grounded Agent Compilation",
            description=(
                "Extract Actor-Frame belief networks and compile empirically "
                "calibrated SocialAgentProfile instances."
            ),
            action_type=ActionType.BUILD_DISCOURSE_GRAPH,
            risk_level=RiskLevel.WRITE_SAFE,
            parameters=dict(common_params),
        ),
        WorkflowStep(
            step_id=4,
            title="Seeded Baseline vs. Counterfactual Social Simulation",
            description=(
                f"Simulate bounded-confidence opinion dynamics on '{topology}' "
                f"(seed={seed}) comparing baseline vs. bridging intervention."
            ),
            action_type=ActionType.RUN_SOCIAL_SIMULATION,
            risk_level=RiskLevel.WRITE_SAFE,
            parameters=dict(common_params),
        ),
        WorkflowStep(
            step_id=5,
            title="Replication Package & Appendix Export",
            description=(
                "Generate publication-ready Markdown replication report "
                "summarizing IRR, discourse centrality, and ΔPolarization."
            ),
            action_type=ActionType.EXPORT_REPLICATION_PACKAGE,
            risk_level=RiskLevel.WRITE_SAFE,
            parameters=dict(common_params),
        ),
    ]
    return WorkflowPlan(
        goal=goal,
        target_directory=target_str,
        steps=steps,
    )


class WorkflowPlanner:
    """Hybrid CSS workflow planner with offline deterministic fallback."""

    def __init__(
        self,
        model: str = "gemini/gemini-2.5-flash",
        force_offline: bool = False,
    ) -> None:
        """Configure planner model and offline execution preference."""
        self.model = model
        self.force_offline = force_offline

    def _has_api_key(self) -> bool:
        """Return True if any supported LLM API key is configured."""
        return any(
            bool(os.environ.get(k))
            for k in (
                "GEMINI_API_KEY",
                "GOOGLE_API_KEY",
                "OPENAI_API_KEY",
                "ANTHROPIC_API_KEY",
            )
        )

    def create_plan(
        self,
        goal: str,
        target_directory: Path | str,
        topology: str = "echo_chamber",
        seed: int = 42,
        ticks: int = 15,
    ) -> WorkflowPlan:
        """Create a validated WorkflowPlan via LiteLLM or offline fallback."""
        fallback = build_fallback_plan(
            goal=goal,
            target_directory=target_directory,
            topology=topology,
            seed=seed,
            ticks=ticks,
            force_offline=self.force_offline,
        )
        if self.force_offline or not self._has_api_key():
            return fallback

        target_str = str(Path(target_directory).expanduser().resolve())
        prompt = (
            "Create a JSON WorkflowPlan for AgoraIQ CSS analysis.\n"
            f"Goal: {goal}\nTarget directory: {target_str}\n"
            f"Topology: {topology}, Seed: {seed}, Ticks: {ticks}\n"
            "Schema requires keys: goal, target_directory, steps (list of "
            "step_id, title, description, action_type, risk_level, parameters)."
        )
        try:
            response = litellm.completion(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
            data = json.loads(content)
            plan = WorkflowPlan.model_validate(data)
            for step in plan.steps:
                step.parameters.setdefault("target_dir", target_str)
                step.parameters.setdefault("topology", topology)
                step.parameters.setdefault("seed", seed)
                step.parameters.setdefault("ticks", ticks)
            return plan
        except Exception:
            return fallback
