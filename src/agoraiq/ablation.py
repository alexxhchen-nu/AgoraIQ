"""Multi-seed, multi-topology & grounded-vs-ungrounded ablation runner (F8)."""

from __future__ import annotations

import math
import random
import statistics
from pathlib import Path
from typing import Any

from agoraiq.models import (
    AblationCellSummary,
    AblationExperimentSpec,
    AblationResult,
    CodingAnnotation,
    InterventionSpec,
    InterventionStrategy,
    SocialAgentProfile,
)
from agoraiq.simulator import (
    compile_grounded_agents,
    default_intervention,
    run_social_simulation,
)
from agoraiq.storage import ProvenanceStorage


def _resolve_collision_safe_path(path: Path) -> Path:
    """Return path if unused, else append _1, _2, ... before suffix."""
    if not (path.exists() or path.is_symlink()):
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not (candidate.exists() or candidate.is_symlink()):
            return candidate
        counter += 1


def compile_ungrounded_agents(
    num_agents: int, *, seed: int
) -> list[SocialAgentProfile]:
    """Generate deterministic synthetic ungrounded baseline agents."""
    if num_agents < 1:
        raise ValueError("num_agents must be at least 1.")

    rng = random.Random(seed)
    agents: list[SocialAgentProfile] = []
    for idx in range(num_agents):
        agents.append(
            SocialAgentProfile(
                agent_id=f"ungrounded_{idx:03d}",
                source_doc_id=f"ungrounded_{idx:03d}",
                persona_label=f"Ungrounded Baseline Agent {idx + 1}",
                initial_opinion=round(rng.uniform(-1.0, 1.0), 4),
                bounded_confidence=round(rng.uniform(0.2, 0.8), 4),
                conviction=round(rng.uniform(0.15, 0.85), 4),
                primary_frames=["UNGROUNDED"],
                empirical_quotes=[],
            )
        )
    return agents


def _build_cell_intervention(
    strategy: InterventionStrategy,
    ticks: int,
    template: InterventionSpec | None,
) -> InterventionSpec:
    """Construct a valid cell-level InterventionSpec for the given strategy."""
    safe_target_tick = max(1, min(ticks, max(2, ticks // 3)))
    if template is not None:
        clamped_tick = max(1, min(ticks, template.target_tick))
        return template.model_copy(
            update={
                "strategy": strategy,
                "target_tick": clamped_tick,
            }
        )
    base = default_intervention(ticks=ticks)
    label = strategy.value.replace("_", " ").title()
    return base.model_copy(
        update={
            "name": f"Ablation {label}",
            "strategy": strategy,
            "target_tick": safe_target_tick,
            "description": (
                f"Ablation counterfactual intervention using {label} "
                f"starting at tick {safe_target_tick}."
            ),
        }
    )


def run_ablation(
    agents: list[SocialAgentProfile],
    spec: AblationExperimentSpec,
    *,
    force_offline: bool = True,
    intervention_template: InterventionSpec | None = None,
) -> AblationResult:
    """Execute factorial ablation sweep across grounded/topology/dynamics.

    Sweeps ``grounded_flags x topologies x dynamics_models x strategies`` over
    all configured ``spec.seeds`` and aggregates mean, sample std, and 95% CI.
    """
    if not agents:
        raise ValueError("Cannot run ablation with an empty agent list.")

    grounded_flags = (
        [True, False] if spec.include_ungrounded_baseline else [True]
    )
    cells: list[AblationCellSummary] = []

    for grounded in grounded_flags:
        ground_tag = "grounded" if grounded else "ungrounded"
        for topology in spec.topologies:
            for dynamics_model in spec.dynamics_models:
                for strategy in spec.intervention_strategies:
                    cell_intervention = _build_cell_intervention(
                        strategy=strategy,
                        ticks=spec.ticks,
                        template=intervention_template,
                    )
                    deltas: list[float] = []
                    base_finals: list[float] = []
                    cf_finals: list[float] = []

                    for seed in spec.seeds:
                        cell_agents = (
                            agents
                            if grounded
                            else compile_ungrounded_agents(
                                len(agents), seed=seed
                            )
                        )
                        sim = run_social_simulation(
                            cell_agents,
                            topology=topology,
                            ticks=spec.ticks,
                            seed=seed,
                            intervention=cell_intervention,
                            force_offline=force_offline,
                            dynamics_model=dynamics_model,
                        )
                        deltas.append(sim.delta_polarization)
                        base_finals.append(
                            sim.baseline_trajectory[-1].polarization_index
                        )
                        cf_finals.append(
                            sim.counterfactual_trajectory[-1].polarization_index
                        )

                    n = len(deltas)
                    mean_delta = round(statistics.fmean(deltas), 6)
                    std_delta = (
                        round(statistics.stdev(deltas), 6) if n > 1 else 0.0
                    )
                    ci95 = (
                        round(1.96 * std_delta / math.sqrt(n), 6)
                        if n > 1
                        else 0.0
                    )
                    mean_base = round(
                        max(0.0, min(1.0, statistics.fmean(base_finals))), 6
                    )
                    mean_cf = round(
                        max(0.0, min(1.0, statistics.fmean(cf_finals))), 6
                    )
                    condition_id = (
                        f"{ground_tag}__{topology.value}"
                        f"__{dynamics_model.value}__{strategy.value}"
                    )
                    cells.append(
                        AblationCellSummary(
                            condition_id=condition_id,
                            grounded=grounded,
                            topology=topology,
                            dynamics_model=dynamics_model,
                            intervention_strategy=strategy,
                            num_seeds=n,
                            mean_delta_polarization=mean_delta,
                            std_delta_polarization=max(0.0, std_delta),
                            ci95_delta_polarization=max(0.0, ci95),
                            mean_final_counterfactual_polarization=mean_cf,
                            mean_final_baseline_polarization=mean_base,
                        )
                    )

    total_runs = len(cells) * len(spec.seeds)
    return AblationResult(
        spec=spec,
        cells=cells,
        total_runs=total_runs,
    )


def run_ablation_study(
    corpus_records: list[dict[str, Any]],
    annotations: list[CodingAnnotation],
    spec: AblationExperimentSpec,
    *,
    min_agents: int = 12,
    force_offline: bool = True,
    intervention_template: InterventionSpec | None = None,
) -> AblationResult:
    """Compile grounded agents from corpus + annotations and run ablation."""
    grounded_agents = compile_grounded_agents(
        corpus_records,
        annotations,
        min_agents=min_agents,
        seed=spec.seeds[0],
    )
    return run_ablation(
        grounded_agents,
        spec,
        force_offline=force_offline,
        intervention_template=intervention_template,
    )


def write_ablation_result(
    result: AblationResult,
    output_dir: Path | str,
    *,
    storage: ProvenanceStorage | None = None,
    target_directory: str | None = None,
) -> Path:
    """Write collision-safe ablation_results.json and optionally record run."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = _resolve_collision_safe_path(out_dir / "ablation_results.json")
    out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    if storage is not None:
        storage.record_experiment(
            "ablation",
            target_directory or str(out_dir.resolve()),
            result,
        )
    return out_path
