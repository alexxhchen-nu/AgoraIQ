"""Pydantic v2 domain schemas for AgoraIQ CSS workflows and simulations."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class RiskLevel(StrEnum):
    """Safety tier governing confirmation and execution guardrails."""

    READ_ONLY = "READ_ONLY"
    WRITE_SAFE = "WRITE_SAFE"
    DESTRUCTIVE = "DESTRUCTIVE"


class ActionType(StrEnum):
    """Supported pipeline operations in AgoraIQ."""

    INGEST_AND_REDACT = "INGEST_AND_REDACT"
    QUALITATIVE_CODING = "QUALITATIVE_CODING"
    BUILD_DISCOURSE_GRAPH = "BUILD_DISCOURSE_GRAPH"
    RUN_SOCIAL_SIMULATION = "RUN_SOCIAL_SIMULATION"
    EXPORT_REPLICATION_PACKAGE = "EXPORT_REPLICATION_PACKAGE"


class StepStatus(StrEnum):
    """Execution lifecycle state for workflow runs and steps."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class NetworkTopology(StrEnum):
    """Canonical social network topologies for multi-agent simulation."""

    COMPLETE = "complete"
    WATTS_STROGATZ = "watts_strogatz"
    BARABASI_ALBERT = "barabasi_albert"
    ECHO_CHAMBER = "echo_chamber"


class WorkflowStep(BaseModel):
    """A single auditable step in an AgoraIQ workflow plan."""

    step_id: int = Field(ge=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    action_type: ActionType
    risk_level: RiskLevel
    parameters: dict[str, Any] = Field(default_factory=dict)


class WorkflowPlan(BaseModel):
    """Structured multi-step CSS workflow plan."""

    goal: str = Field(min_length=1)
    target_directory: str = Field(min_length=1)
    steps: list[WorkflowStep] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_sequential_steps(self) -> WorkflowPlan:
        """Ensure step_id values are strictly sequential starting at 1."""
        expected = list(range(1, len(self.steps) + 1))
        actual = [step.step_id for step in self.steps]
        if actual != expected:
            msg = f"Workflow steps must have sequential IDs {expected}"
            raise ValueError(msg)
        return self


class CodeDefinition(BaseModel):
    """Theoretical construct definition inside a qualitative codebook."""

    code_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    keywords: list[str] = Field(default_factory=list)
    polarity_weight: float = Field(ge=-1.0, le=1.0, default=0.0)


class Codebook(BaseModel):
    """Qualitative codebook containing unique theoretical codes."""

    name: str = Field(min_length=1)
    domain: str = Field(min_length=1)
    codes: list[CodeDefinition] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_codes(self) -> Codebook:
        """Reject duplicate code_id entries."""
        seen: set[str] = set()
        for code in self.codes:
            if code.code_id in seen:
                msg = f"Duplicate code_id found in codebook: {code.code_id}"
                raise ValueError(msg)
            seen.add(code.code_id)
        return self


class CodingAnnotation(BaseModel):
    """Character-span grounded qualitative annotation from a coder pass."""

    doc_id: str = Field(min_length=1)
    coder_id: str = Field(min_length=1)
    code_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    stance: float = Field(ge=-1.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1)

    @field_validator("quote")
    @classmethod
    def reject_blank_quote(cls, value: str) -> str:
        """Ensure verbatim quote is not whitespace-only."""
        if not value.strip():
            raise ValueError("Annotation quote must not be empty or blank.")
        return value

    @model_validator(mode="after")
    def validate_char_span(self) -> CodingAnnotation:
        """Ensure end_char is strictly greater than start_char."""
        if self.end_char <= self.start_char:
            msg = "end_char must be strictly greater than start_char."
            raise ValueError(msg)
        return self


class IRRReport(BaseModel):
    """Inter-Coder Reliability summary across coder_a and coder_b."""

    total_documents: int = Field(ge=0)
    total_codes: int = Field(ge=0)
    percent_agreement: float = Field(ge=0.0, le=1.0)
    cohens_kappa: float = Field(ge=-1.0, le=1.0)
    per_code_kappa: dict[str, float] = Field(default_factory=dict)
    adjudication_needed: list[str] = Field(default_factory=list)


class DiscourseNode(BaseModel):
    """Actor or discourse frame node in the extracted belief network."""

    node_id: str = Field(min_length=1)
    node_type: Literal["actor", "frame"]
    label: str = Field(min_length=1)
    weight: float = Field(ge=0.0)
    mean_stance: float = Field(ge=-1.0, le=1.0)
    degree_centrality: float = Field(ge=0.0, le=1.0)


class DiscourseEdge(BaseModel):
    """Weighted endorsement or frame co-occurrence edge."""

    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    edge_type: Literal["endorsement", "co_occurrence"]
    weight: float = Field(ge=0.0)
    stance: float = Field(ge=-1.0, le=1.0)


class DiscourseGraph(BaseModel):
    """Complete discourse and belief network."""

    nodes: list[DiscourseNode] = Field(default_factory=list)
    edges: list[DiscourseEdge] = Field(default_factory=list)


class SocialAgentProfile(BaseModel):
    """Empirically grounded social simulation agent compiled from fieldwork."""

    agent_id: str = Field(min_length=1)
    source_doc_id: str = Field(min_length=1)
    persona_label: str = Field(min_length=1)
    initial_opinion: float = Field(ge=-1.0, le=1.0)
    bounded_confidence: float = Field(ge=0.1, le=1.0)
    conviction: float = Field(ge=0.0, le=1.0)
    primary_frames: list[str] = Field(default_factory=list)
    empirical_quotes: list[str] = Field(default_factory=list)


class InterventionSpec(BaseModel):
    """Counterfactual framing or deliberation intervention specification."""

    name: str = Field(min_length=1)
    target_tick: int = Field(ge=1)
    opinion_shift: float = Field(ge=-1.0, le=1.0, default=0.0)
    confidence_boost: float = Field(ge=0.0, le=0.5, default=0.2)
    target_fraction: float = Field(ge=0.0, le=1.0, default=0.5)
    description: str = Field(min_length=1)


class SimulationTickMetrics(BaseModel):
    """Macro-level opinion dynamics metrics recorded at a simulation tick."""

    tick: int = Field(ge=0)
    mean_opinion: float = Field(ge=-1.0, le=1.0)
    opinion_std: float = Field(ge=0.0)
    polarization_index: float = Field(ge=0.0, le=1.0)
    consensus_clusters: int = Field(ge=1)
    active_edges: int = Field(ge=0)


class DeliberationTurn(BaseModel):
    """Single stance-bounded, quote-anchored agent deliberation utterance."""

    tick: int = Field(ge=0)
    world: Literal["baseline", "counterfactual"]
    agent_id: str = Field(min_length=1)
    source_doc_id: str = Field(min_length=1)
    persona_label: str = Field(min_length=1)
    opinion: float = Field(ge=-1.0, le=1.0)
    bounded_confidence: float = Field(ge=0.1, le=1.0)
    primary_frame: str = Field(min_length=1)
    anchored_quote: str = Field(min_length=1)
    utterance: str = Field(min_length=1)


class DeliberationSummary(BaseModel):
    """Milestone twin-world deliberation transcripts and re-coded frames."""

    milestone_ticks: list[int] = Field(default_factory=list)
    turns: list[DeliberationTurn] = Field(default_factory=list)
    baseline_frame_counts: dict[str, int] = Field(default_factory=dict)
    counterfactual_frame_counts: dict[str, int] = Field(default_factory=dict)
    delta_frame_salience: dict[str, int] = Field(default_factory=dict)


class SimulationComparisonResult(BaseModel):
    """Paired Baseline vs. Counterfactual twin-world simulation result."""

    seed: int
    topology: NetworkTopology
    agent_count: int = Field(ge=1)
    ticks: int = Field(ge=1)
    intervention: InterventionSpec
    baseline_trajectory: list[SimulationTickMetrics]
    counterfactual_trajectory: list[SimulationTickMetrics]
    delta_polarization: float
    delta_mean_opinion: float
    summary: str = Field(min_length=1)
    deliberation: DeliberationSummary | None = None


class VerificationResult(BaseModel):
    """Independent post-step disk and invariant verification outcome."""

    verified: bool
    message: str = Field(min_length=1)
    checked_paths: list[str] = Field(default_factory=list)


class WorkflowRunRecord(BaseModel):
    """Provenance record for a top-level AgoraIQ workflow run."""

    run_id: str
    goal: str
    target_directory: str
    topology: str
    seed: int
    status: StepStatus
    cohens_kappa: float | None = None
    delta_polarization: float | None = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )


class StepExecutionRecord(BaseModel):
    """Provenance record for an executed workflow step."""

    run_id: str
    step_id: int
    title: str
    action_type: ActionType
    risk_level: RiskLevel
    status: StepStatus
    verified: bool = False
    verification_message: str = ""
    output_summary: str = ""
    executed_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
