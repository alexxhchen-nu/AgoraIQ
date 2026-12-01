"""Pydantic v2 request/response DTOs for the AgoraIQ Web Workbench API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from agoraiq.models import (
    AdjudicationDecision,
    DynamicsModel,
    InterventionStrategy,
    NetworkTopology,
)


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    version: str
    offline_default: bool = True
    has_llm_key: bool
    workspace: str


class IngestDatasetRequest(BaseModel):
    """Request payload for POST /api/datasets/ingest."""

    dataset_id: str | None = None
    target_directory: str | None = None
    structured: bool = True
    text_column: str | None = None
    speaker_column: str | None = None
    group_column: str | None = None
    id_column: str | None = None
    sanitize_html: bool = True
    warn_names: bool = False
    redact_names: bool = False


class IrbDocNameWarning(BaseModel):
    """Per-document person-name-like warning samples (warn-only)."""

    doc_id: str
    count: int = Field(ge=0)
    samples: list[str] = Field(default_factory=list)


class IrbWarningsPayload(BaseModel):
    """Corpus-level IRB heuristic name warnings (opt-in ``warn_names``)."""

    person_name_like: int = Field(ge=0)
    samples: list[str] = Field(default_factory=list)
    by_doc: list[IrbDocNameWarning] = Field(default_factory=list)


class OcrFallbackPayload(BaseModel):
    """Documents whose PDF text came from Indra OCR fallback."""

    document_count: int = Field(ge=0, default=0)
    doc_ids: list[str] = Field(default_factory=list)


class CorpusQualityPayload(BaseModel):
    """Warn-only dirty-corpus quality rollup from ingest."""

    document_count_flagged: int = Field(ge=0, default=0)
    by_code: dict[str, int] = Field(default_factory=dict)
    by_doc: list[dict[str, Any]] = Field(default_factory=list)


class IngestDatasetResponse(BaseModel):
    """Summary returned after ingesting a dataset or local corpus."""

    dataset_id: str | None = None
    target_directory: str
    doc_count: int = Field(ge=0)
    total_redactions: int = Field(ge=0)
    redaction_counts: dict[str, int] = Field(default_factory=dict)
    sample_doc_ids: list[str] = Field(default_factory=list)
    irb_warnings: IrbWarningsPayload | None = None
    ocr_fallback: OcrFallbackPayload | None = None
    corpus_quality: CorpusQualityPayload | None = None


class InterventionPayload(BaseModel):
    """Optional nested intervention parameters for simulation/run APIs."""

    name: str | None = Field(default=None, min_length=1)
    strategy: InterventionStrategy = InterventionStrategy.FRAMING_SHOCK
    target_tick: int | None = Field(default=None, ge=1)
    opinion_shift: float | None = Field(default=None, ge=-1.0, le=1.0)
    confidence_boost: float | None = Field(default=None, ge=0.0, le=0.5)
    target_fraction: float | None = Field(default=None, ge=0.0, le=1.0)
    duration_ticks: int = Field(default=1, ge=1)
    rewire_bridges: int = Field(default=3, ge=0)
    description: str | None = Field(default=None, min_length=1)

    @field_validator("name", "description", mode="before")
    @classmethod
    def _reject_blank_optional_text(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Field must not be empty or whitespace.")
            return stripped
        return value


class RunRequest(BaseModel):
    """Request payload for POST /api/runs."""

    goal: str = Field(
        default="Web Workbench CSS empirical-to-simulation study",
        min_length=1,
    )
    dataset_id: str | None = None
    target_directory: str | None = None
    codebook_path: str | None = None
    inductive: bool = False
    topology: NetworkTopology = NetworkTopology.ECHO_CHAMBER
    dynamics_model: DynamicsModel = DynamicsModel.HEGSELMANN_KRAUSE
    intervention_strategy: InterventionStrategy | None = None
    intervention: InterventionPayload | None = None
    duration_ticks: int = Field(default=1, ge=1)
    rewire_bridges: int = Field(default=3, ge=0)
    ticks: int = Field(default=15, ge=1)
    seed: int = 42
    offline: bool = True
    text_column: str | None = None
    speaker_column: str | None = None
    group_column: str | None = None
    id_column: str | None = None
    sanitize_html: bool = True
    warn_names: bool = False
    redact_names: bool = False


class SimulatePreviewRequest(BaseModel):
    """Request payload for POST /api/simulate/preview."""

    dataset_id: str | None = None
    target_directory: str | None = None
    topology: NetworkTopology = NetworkTopology.ECHO_CHAMBER
    dynamics_model: DynamicsModel = DynamicsModel.HEGSELMANN_KRAUSE
    intervention_strategy: InterventionStrategy | None = None
    intervention: InterventionPayload | None = None
    duration_ticks: int = Field(default=1, ge=1)
    rewire_bridges: int = Field(default=3, ge=0)
    shock_tick: int | None = Field(default=None, ge=1)
    ticks: int = Field(default=15, ge=1)
    seed: int = 42
    offline: bool = True


class CompareBranchSpec(BaseModel):
    """Branch configuration for side-by-side simulation comparison."""

    label: str | None = None
    topology: NetworkTopology | None = None
    dynamics_model: DynamicsModel | None = None
    intervention_strategy: InterventionStrategy | None = None
    intervention: InterventionPayload | None = None
    duration_ticks: int = Field(default=1, ge=1)
    rewire_bridges: int = Field(default=3, ge=0)


class CompareRequest(BaseModel):
    """Request payload for POST /api/compare (supports run_ids OR branches)."""

    run_ids: list[str] | None = None
    dataset_id: str | None = None
    target_directory: str | None = None
    topology: NetworkTopology = NetworkTopology.ECHO_CHAMBER
    ticks: int = Field(default=15, ge=1)
    seed: int = 42
    left: CompareBranchSpec | None = None
    right: CompareBranchSpec | None = None


class AblationRequest(BaseModel):
    """Request payload for POST /api/ablation."""

    dataset_id: str | None = None
    target_directory: str | None = None
    seeds: list[int] = Field(
        default_factory=lambda: [42, 43], min_length=1
    )
    topologies: list[NetworkTopology] = Field(
        default_factory=lambda: [NetworkTopology.ECHO_CHAMBER],
        min_length=1,
    )
    dynamics_models: list[DynamicsModel] = Field(
        default_factory=lambda: [DynamicsModel.HEGSELMANN_KRAUSE],
        min_length=1,
    )
    intervention_strategies: list[InterventionStrategy] = Field(
        default_factory=lambda: [InterventionStrategy.FRAMING_SHOCK],
        min_length=1,
    )
    include_ungrounded_baseline: bool = True
    ticks: int = Field(default=10, ge=1)
    offline: bool = True


class EvalRequest(BaseModel):
    """Request payload for POST /api/eval."""

    dataset_id: str | None = None
    target_directory: str | None = None
    codebook_path: str | None = None
    inductive: bool = False
    offline: bool = True
    model: str | None = None


class CompareRunsSummary(BaseModel):
    """Response payload for stored-run comparison mode."""

    mode: str = "runs"
    runs: list[dict[str, Any]]
    delta_polarization_spread: float | None = None


class AdjudicationBatchRequest(BaseModel):
    """Request payload for POST /api/runs/{run_id}/adjudications."""

    adjudications: list[AdjudicationDecision] = Field(default_factory=list)


class AdjudicationBatchResponse(BaseModel):
    """Response payload for GET/POST /api/runs/{run_id}/adjudications."""

    run_id: str
    adjudications: list[AdjudicationDecision] = Field(default_factory=list)
    adjudications_path: str | None = None


class ResimulateRequest(BaseModel):
    """Request payload for POST /api/runs/{run_id}/resimulate."""

    dynamics_model: DynamicsModel | None = None
    intervention_strategy: InterventionStrategy | None = None
    intervention: InterventionPayload | None = None
    topology: NetworkTopology | None = None
    ticks: int | None = Field(default=None, ge=1)
    seed: int | None = None
    duration_ticks: int | None = Field(default=None, ge=1)
    rewire_bridges: int | None = Field(default=None, ge=0)
    shock_tick: int | None = Field(default=None, ge=1)
    offline: bool = True


class ResimulateResponse(BaseModel):
    """Response payload for POST /api/runs/{run_id}/resimulate."""

    parent_run_id: str
    new_run_id: str
    applied_adjudications: int = Field(ge=0)
    simulation: dict[str, Any]
    report_path: str | None = None
