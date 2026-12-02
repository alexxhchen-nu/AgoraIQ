"""Hybrid Symbolic-LLM milestone deliberation and post-simulation re-coding."""

from __future__ import annotations

from collections import Counter
from typing import Literal

import litellm

from agoraiq.codebook import default_css_codebook, run_dual_pass_coding
from agoraiq.llm import LLMClient, detect_live_model
from agoraiq.models import (
    DeliberationSummary,
    DeliberationTurn,
    InterventionSpec,
    LLMCallTelemetry,
    SocialAgentProfile,
)


def _detect_live_model() -> tuple[bool, str]:
    """Return (True, model_name) if a supported LLM API key is configured."""
    return detect_live_model()


def _select_focal_indices(agents: list[SocialAgentProfile]) -> list[int]:
    """Select up to 4 representative indices spanning the empirical spectrum."""
    n = len(agents)
    if n <= 4:
        return list(range(n))
    ranked = sorted(range(n), key=lambda idx: agents[idx].initial_opinion)
    picks = [
        ranked[0],
        ranked[max(1, n // 3)],
        ranked[min(n - 2, (2 * n) // 3)],
        ranked[-1],
    ]
    deduped: list[int] = []
    for idx in picks:
        if idx not in deduped:
            deduped.append(idx)
    return deduped


def _safe_anchor_quote(agent: SocialAgentProfile) -> str:
    """Return verbatim empirical quote or a non-empty stance fallback."""
    for quote in agent.empirical_quotes:
        cleaned = quote.strip()
        if cleaned:
            return cleaned
    return (
        f"Empirical fieldwork baseline ({agent.source_doc_id}): "
        f"initial stance {agent.initial_opinion:+.2f}."
    )


def _synthesize_offline_utterance(
    agent: SocialAgentProfile,
    world: Literal["baseline", "counterfactual"],
    tick: int,
    opinion: float,
    epsilon: float,
    anchored_quote: str,
    intervention: InterventionSpec,
) -> str:
    """Deterministically compose a quote-grounded, stance-bounded utterance."""
    snippet = (
        anchored_quote[:96].rstrip(".,; ") + "..."
        if len(anchored_quote) > 99
        else anchored_quote
    )
    delta_op = opinion - agent.initial_opinion

    if tick == 0:
        if opinion >= 0.25:
            return (
                f'Grounded in "{snippet}", transparent public oversight and '
                "participatory citizen assemblies are essential for trust."
            )
        if opinion <= -0.25:
            return (
                f'Reflecting "{snippet}", unchecked corporate monopolies and '
                "automation layoffs deepen everyday economic precarity."
            )
        return (
            f'Weighing "{snippet}", communities need both scientific '
            "innovation and equitable worker protection."
        )

    if world == "counterfactual" and tick >= intervention.target_tick:
        if opinion < -0.15:
            return (
                f"After the {intervention.name} forum (openness ε={epsilon:.2f}"
                f", Δx={delta_op:+.2f}), worker precarity from "
                f'"{snippet}" remains urgent, yet transparent citizen '
                "assemblies offer a credible accountability bridge."
            )
        if opinion > 0.15:
            return (
                f"Through {intervention.name} deliberation (openness "
                f"ε={epsilon:.2f}), pairing public oversight from "
                f'"{snippet}" with equitable safety nets addresses '
                "skepticism against corporate capture."
            )
        return (
            f"Under {intervention.name} (ε={epsilon:.2f}), participatory "
            f'dialogue bridges "{snippet}" toward shared civic trust.'
        )

    # Baseline world at t > 0: homophilous echo-chamber persistence
    if opinion <= -0.20:
        return (
            f"Inside isolated networks (ε={epsilon:.2f}), peers reinforce our "
            f'warning from "{snippet}": opaque elite mandates and automation '
            "layoffs remain unaddressed."
        )
    if opinion >= 0.20:
        return (
            f"Within like-minded ties (ε={epsilon:.2f}), we reiterate "
            f'"{snippet}": institutional governance and innovation cannot '
            "advance without cross-community dialogue."
        )
    return (
        f'At tick {tick} (ε={epsilon:.2f}), "{snippet}" underscores persistent '
        "divide between efficiency goals and distributive justice."
    )


def _synthesize_llm_utterance(
    agent: SocialAgentProfile,
    world: str,
    tick: int,
    opinion: float,
    epsilon: float,
    anchored_quote: str,
    intervention: InterventionSpec,
    model: str,
    *,
    llm_client: LLMClient | None = None,
) -> str:
    """Generate a single stance-calibrated utterance via LiteLLM."""
    prompt = (
        "Generate a 1-2 sentence social deliberation statement as JSON "
        "{'utterance': '...'}.\n"
        f"Persona: {agent.persona_label}\n"
        f"World: {world} at tick {tick} (intervention: {intervention.name})\n"
        f"Numerical stance x={opinion:+.2f}, openness epsilon={epsilon:.2f}\n"
        f"Primary frames: {agent.primary_frames}\n"
        f"MUST stay faithful to verbatim fieldwork quote: {anchored_quote}"
    )
    client = llm_client or LLMClient(max_retries=1, backoff_seconds=0.0)
    parsed, _ = client.complete_json(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.1,
        completion_fn=litellm.completion,
    )
    if parsed is None:
        raise ValueError("LLM deliberation returned no valid JSON object.")
    raw_utt = parsed.get("utterance")
    if not isinstance(raw_utt, str) or not raw_utt.strip():
        raise ValueError("Empty or non-string utterance returned by LLM.")
    return raw_utt.strip()


def _recode_world_turns(turns: list[DeliberationTurn]) -> dict[str, int]:
    """Run qualitative coder_a pass over generated turns to count frames."""
    if not turns:
        return {}
    pseudo_records = [
        {
            "doc_id": f"{t.world}_{t.tick}_{t.agent_id}",
            "sanitized_text": t.utterance,
        }
        for t in turns
    ]
    cb = default_css_codebook()
    anns, _ = run_dual_pass_coding(
        pseudo_records, codebook=cb, force_offline=True
    )
    counts: Counter[str] = Counter(
        a.code_id for a in anns if a.coder_id == "coder_a"
    )
    return {c.code_id: counts.get(c.code_id, 0) for c in cb.codes}


def _resolve_milestone_ticks(
    ticks: int,
    target_tick: int,
    baseline_states: dict[int, tuple[list[float], list[float]]],
) -> list[int]:
    """Return deduplicated milestone ticks present in baseline states."""
    raw_milestones = [0, min(ticks, target_tick), ticks]
    milestone_ticks: list[int] = []
    for tick in raw_milestones:
        if tick not in milestone_ticks and tick in baseline_states:
            milestone_ticks.append(tick)
    return milestone_ticks


def _mark_fallback_telemetry(
    active_client: LLMClient | None,
    pre_count: int,
    exc: Exception,
) -> None:
    """Flag telemetry records emitted during a failed live LLM call."""
    if active_client is None:
        return
    for tel in active_client.telemetry_history[pre_count:]:
        tel.used_fallback = True
        if tel.error is None:
            tel.error = str(exc)


def _synthesize_turn_utterance(
    agent: SocialAgentProfile,
    world: Literal["baseline", "counterfactual"],
    tick: int,
    opinion: float,
    epsilon: float,
    anchor: str,
    intervention: InterventionSpec,
    *,
    use_live: bool,
    model_name: str,
    active_client: LLMClient | None,
) -> str:
    """Synthesize a deliberation utterance with live LLM or offline fallback."""
    if not use_live:
        return _synthesize_offline_utterance(
            agent, world, tick, opinion, epsilon, anchor, intervention
        )
    pre_count = (
        len(active_client.telemetry_history)
        if active_client is not None
        else 0
    )
    try:
        return _synthesize_llm_utterance(
            agent,
            world,
            tick,
            opinion,
            epsilon,
            anchor,
            intervention,
            model_name,
            llm_client=active_client,
        )
    except Exception as exc:
        _mark_fallback_telemetry(active_client, pre_count, exc)
        return _synthesize_offline_utterance(
            agent, world, tick, opinion, epsilon, anchor, intervention
        )


def _build_world_tick_turns(
    agents: list[SocialAgentProfile],
    focal_indices: list[int],
    world: Literal["baseline", "counterfactual"],
    tick: int,
    opinions: list[float],
    epsilons: list[float],
    intervention: InterventionSpec,
    *,
    use_live: bool,
    model_name: str,
    active_client: LLMClient | None,
) -> list[DeliberationTurn]:
    """Generate deliberation turns for all focal agents in one world/tick."""
    turns: list[DeliberationTurn] = []
    for idx in focal_indices:
        ag = agents[idx]
        op_val = round(max(-1.0, min(1.0, opinions[idx])), 4)
        eps_val = round(max(0.1, min(1.0, epsilons[idx])), 4)
        anchor = _safe_anchor_quote(ag)
        p_frame = ag.primary_frames[0] if ag.primary_frames else "UNANCHORED"
        utt = _synthesize_turn_utterance(
            ag,
            world,
            tick,
            op_val,
            eps_val,
            anchor,
            intervention,
            use_live=use_live,
            model_name=model_name,
            active_client=active_client,
        )
        turns.append(
            DeliberationTurn(
                tick=tick,
                world=world,
                agent_id=ag.agent_id,
                source_doc_id=ag.source_doc_id,
                persona_label=ag.persona_label,
                opinion=op_val,
                bounded_confidence=eps_val,
                primary_frame=p_frame,
                anchored_quote=anchor,
                utterance=utt,
            )
        )
    return turns


def _resolve_live_deliberation_client(
    force_offline: bool,
    llm_client: LLMClient | None,
) -> tuple[bool, str, LLMClient | None, int]:
    """Resolve live model availability, LLMClient instance, and history mark."""
    if force_offline:
        return False, "", None, 0
    use_live, model_name = _detect_live_model()
    if not use_live:
        return False, model_name, None, 0
    active_client = llm_client or LLMClient(
        max_retries=1, backoff_seconds=0.0
    )
    return True, model_name, active_client, len(active_client.telemetry_history)


def _summarize_frame_shifts(
    turns: list[DeliberationTurn],
) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    """Recode post-t0 turns per world and compute frame salience deltas."""
    post_base = [t for t in turns if t.world == "baseline" and t.tick > 0]
    post_cf = [t for t in turns if t.world == "counterfactual" and t.tick > 0]
    base_counts = _recode_world_turns(post_base)
    cf_counts = _recode_world_turns(post_cf)
    all_keys = sorted(set(base_counts) | set(cf_counts))
    delta_salience = {
        k: cf_counts.get(k, 0) - base_counts.get(k, 0) for k in all_keys
    }
    return base_counts, cf_counts, delta_salience


def generate_milestone_deliberation(
    agents: list[SocialAgentProfile],
    baseline_states: dict[int, tuple[list[float], list[float]]],
    counterfactual_states: dict[int, tuple[list[float], list[float]]],
    intervention: InterventionSpec,
    ticks: int,
    seed: int = 42,
    force_offline: bool = True,
    *,
    llm_client: LLMClient | None = None,
    telemetry_sink: list[LLMCallTelemetry] | None = None,
) -> DeliberationSummary:
    """Build milestone twin-world utterances and post-simulation frame shift."""
    _ = seed  # Reserved for deterministic ordering parity
    milestone_ticks = _resolve_milestone_ticks(
        ticks, intervention.target_tick, baseline_states
    )
    focal_indices = _select_focal_indices(agents)
    use_live, model_name, active_client, history_start = (
        _resolve_live_deliberation_client(force_offline, llm_client)
    )

    world_maps: tuple[
        tuple[
            Literal["baseline", "counterfactual"],
            dict[int, tuple[list[float], list[float]]],
        ],
        ...,
    ] = (
        ("baseline", baseline_states),
        ("counterfactual", counterfactual_states),
    )

    turns: list[DeliberationTurn] = []
    for m_tick in milestone_ticks:
        for world_lit, state_map in world_maps:
            ops, eps_list = state_map[m_tick]
            turns.extend(
                _build_world_tick_turns(
                    agents,
                    focal_indices,
                    world_lit,
                    m_tick,
                    ops,
                    eps_list,
                    intervention,
                    use_live=use_live,
                    model_name=model_name,
                    active_client=active_client,
                )
            )

    if telemetry_sink is not None and active_client is not None:
        telemetry_sink.extend(active_client.telemetry_history[history_start:])

    base_counts, cf_counts, delta_salience = _summarize_frame_shifts(turns)
    return DeliberationSummary(
        milestone_ticks=milestone_ticks,
        turns=turns,
        baseline_frame_counts=base_counts,
        counterfactual_frame_counts=cf_counts,
        delta_frame_salience=delta_salience,
    )
