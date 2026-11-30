"""Tests for v0.2.0 milestone Symbolic-LLM deliberation and re-coding."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from agoraiq.deliberation import generate_milestone_deliberation
from agoraiq.models import (
    DeliberationSummary,
    InterventionSpec,
    NetworkTopology,
    SimulationComparisonResult,
    SocialAgentProfile,
)
from agoraiq.simulator import run_social_simulation


def _make_sample_agents() -> list[SocialAgentProfile]:
    """Build heterogeneous empirical agents including empty-quote case."""
    return [
        SocialAgentProfile(
            agent_id="agent_01",
            source_doc_id="doc_01",
            persona_label="Reformist Actor (doc_01)",
            initial_opinion=0.82,
            bounded_confidence=0.36,
            conviction=0.75,
            primary_frames=["INST_TRUST", "CIVIC_DELIBERATION"],
            empirical_quotes=[
                "Public oversight and citizen assemblies restore trust."
            ],
        ),
        SocialAgentProfile(
            agent_id="agent_02",
            source_doc_id="doc_02",
            persona_label="Skeptic Actor (doc_02)",
            initial_opinion=-0.85,
            bounded_confidence=0.35,
            conviction=0.80,
            primary_frames=["ECON_PRECARITY", "ELITE_SKEPTICISM"],
            empirical_quotes=[
                "Workers face automation layoffs while monopolies profit."
            ],
        ),
        SocialAgentProfile(
            agent_id="agent_03",
            source_doc_id="doc_03",
            persona_label="Ambivalent Actor (doc_03)",
            initial_opinion=0.12,
            bounded_confidence=0.61,
            conviction=0.45,
            primary_frames=["COLLECTIVE_EQUITY"],
            empirical_quotes=[],  # Edge case: empty quotes list
        ),
        SocialAgentProfile(
            agent_id="agent_04",
            source_doc_id="doc_04",
            persona_label="Skeptic Actor (doc_04)",
            initial_opinion=-0.45,
            bounded_confidence=0.49,
            conviction=0.55,
            primary_frames=["ELITE_SKEPTICISM"],
            empirical_quotes=[
                "Opaque technocratic mandates ignore local voice."
            ],
        ),
    ]


def test_run_social_simulation_populates_deterministic_deliberation() -> None:
    """run_social_simulation attaches reproducible milestone deliberation."""
    agents = _make_sample_agents()
    intervention = InterventionSpec(
        name="Participatory Deliberation Forum",
        target_tick=3,
        opinion_shift=0.10,
        confidence_boost=0.30,
        target_fraction=0.75,
        description="Bridging citizen assembly at tick 3.",
    )
    sim_a = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=intervention,
    )
    sim_b = run_social_simulation(
        agents,
        topology=NetworkTopology.ECHO_CHAMBER,
        ticks=8,
        seed=42,
        intervention=intervention,
    )

    assert sim_a.deliberation is not None
    assert isinstance(sim_a.deliberation, DeliberationSummary)
    assert sim_a.deliberation.model_dump() == sim_b.deliberation.model_dump()
    assert sim_a.deliberation.milestone_ticks == [0, 3, 8]

    worlds = {t.world for t in sim_a.deliberation.turns}
    assert worlds == {"baseline", "counterfactual"}
    # Empty quote agent gracefully gets non-empty fallback anchor
    assert all(len(t.anchored_quote) > 0 for t in sim_a.deliberation.turns)
    assert all(len(t.utterance) > 15 for t in sim_a.deliberation.turns)
    assert isinstance(sim_a.deliberation.delta_frame_salience, dict)


def test_small_tick_deduplication_and_v010_backward_compat() -> None:
    """Milestone ticks deduplicate cleanly when target_tick == ticks == 1."""
    agents = _make_sample_agents()
    intervention = InterventionSpec(
        name="Immediate Shock",
        target_tick=1,
        opinion_shift=0.05,
        confidence_boost=0.20,
        target_fraction=0.5,
        description="Tick 1 shock.",
    )
    sim = run_social_simulation(
        agents,
        topology=NetworkTopology.COMPLETE,
        ticks=1,
        seed=42,
        intervention=intervention,
    )
    assert sim.deliberation is not None
    assert sim.deliberation.milestone_ticks == [0, 1]

    # Backward compatibility: v0.1.0 JSON without 'deliberation' key validates
    raw = sim.model_dump(mode="json")
    raw.pop("deliberation", None)
    restored = SimulationComparisonResult.model_validate(raw)
    assert restored.deliberation is None


def test_deliberation_live_llm_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live LiteLLM utterance synthesis works and falls back on error."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    agents = _make_sample_agents()[:2]
    states = {
        0: (
            [a.initial_opinion for a in agents],
            [a.bounded_confidence for a in agents],
        ),
        2: ([0.5, -0.4], [0.65, 0.65]),
    }
    intervention = InterventionSpec(
        name="Civic Assembly",
        target_tick=2,
        opinion_shift=0.1,
        confidence_boost=0.3,
        target_fraction=1.0,
        description="Assembly",
    )

    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(
        {
            "utterance": (
                "Grounded in citizen assemblies and transparent oversight, "
                "we can build equitable institutional trust together."
            )
        }
    )
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch(
        "agoraiq.deliberation.litellm.completion", return_value=mock_resp
    ):
        summary = generate_milestone_deliberation(
            agents=agents,
            baseline_states=states,
            counterfactual_states=states,
            intervention=intervention,
            ticks=2,
            seed=42,
            force_offline=False,
        )
        assert any("citizen assemblies" in t.utterance for t in summary.turns)

    with patch(
        "agoraiq.deliberation.litellm.completion",
        side_effect=RuntimeError("API timeout"),
    ):
        fb_summary = generate_milestone_deliberation(
            agents=agents,
            baseline_states=states,
            counterfactual_states=states,
            intervention=intervention,
            ticks=2,
            seed=42,
            force_offline=False,
        )
        assert len(fb_summary.turns) > 0


def test_deliberation_live_llm_records_telemetry_sink(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deliberation wires through LLMClient and populates telemetry_sink."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    agents = _make_sample_agents()[:2]
    states = {
        0: (
            [a.initial_opinion for a in agents],
            [a.bounded_confidence for a in agents],
        ),
        2: ([0.5, -0.4], [0.65, 0.65]),
    }
    intervention = InterventionSpec(
        name="Civic Assembly",
        target_tick=2,
        opinion_shift=0.1,
        confidence_boost=0.3,
        target_fraction=1.0,
        description="Assembly",
    )
    mock_choice = MagicMock()
    mock_choice.message.content = json.dumps(
        {"utterance": "Transparent oversight strengthens civic trust."}
    )
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]
    mock_resp.usage.prompt_tokens = 40
    mock_resp.usage.completion_tokens = 12

    telemetry: list = []
    with patch(
        "agoraiq.deliberation.litellm.completion", return_value=mock_resp
    ):
        summary = generate_milestone_deliberation(
            agents=agents,
            baseline_states=states,
            counterfactual_states=states,
            intervention=intervention,
            ticks=2,
            seed=42,
            force_offline=False,
            telemetry_sink=telemetry,
        )
    assert len(summary.turns) > 0
    assert len(telemetry) == len(summary.turns)
    assert all(t.used_fallback is False for t in telemetry)
    assert all(t.prompt_tokens == 40 for t in telemetry)


@pytest.mark.parametrize(
    "bad_payload",
    [
        '{"utterance": null}',
        '{"utterance": 123}',
        '{"utterance": "   "}',
    ],
)
def test_deliberation_null_or_non_string_utterance_falls_back_offline(
    monkeypatch: pytest.MonkeyPatch,
    bad_payload: str,
) -> None:
    """Null or non-string LLM utterances fall back and never emit 'None'."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    agents = _make_sample_agents()[:1]
    states = {
        0: ([agents[0].initial_opinion], [agents[0].bounded_confidence]),
        2: ([0.5], [0.65]),
    }
    intervention = InterventionSpec(
        name="Civic Assembly",
        target_tick=2,
        opinion_shift=0.1,
        confidence_boost=0.3,
        target_fraction=1.0,
        description="Assembly",
    )
    mock_choice = MagicMock()
    mock_choice.message.content = bad_payload
    mock_resp = MagicMock()
    mock_resp.choices = [mock_choice]

    with patch(
        "agoraiq.deliberation.litellm.completion", return_value=mock_resp
    ):
        summary = generate_milestone_deliberation(
            agents=agents,
            baseline_states=states,
            counterfactual_states=states,
            intervention=intervention,
            ticks=2,
            seed=42,
            force_offline=False,
        )

    assert len(summary.turns) > 0
    assert all(t.utterance != "None" for t in summary.turns)
    assert all(len(t.utterance) > 15 for t in summary.turns)


