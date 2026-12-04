"""Zero-install demo site: payload, copy deck, page and CLI seams."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from agoraiq.cli import app as cli_app
from agoraiq.datasets import get_builtin_dataset
from agoraiq.demo_site import COPY, build_demo_payload, render_demo_html

DATASET = "municipal_ai_hearings"
SEEDS = (42, 7, 123, 2024, 99)
STRATEGIES = ("framing_shock", "bridge_tie_injection", "norm_broadcast")


@pytest.fixture(scope="module")
def payload() -> dict[str, Any]:
    return build_demo_payload(DATASET, seeds=SEEDS, strategies=STRATEGIES)


@pytest.fixture(scope="module")
def corpus() -> dict[str, dict[str, Any]]:
    return {r["doc_id"]: r for r in get_builtin_dataset(DATASET)}


def test_payload_never_names_a_speaker(
    payload: dict[str, Any], corpus: dict[str, dict[str, Any]]
) -> None:
    dumped = json.dumps(payload, ensure_ascii=False)
    for record in corpus.values():
        full_name = record["speaker"]
        assert full_name not in dumped
        # "Councilmember Alvarez" -> the surname alone must not leak either.
        assert full_name.split()[-1] not in dumped


def _all_quotes(node: Any) -> list[dict[str, Any]]:
    """Every quote object anywhere in the payload."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if {"text", "doc_id", "start", "end"} <= node.keys():
            found.append(node)
        for value in node.values():
            found.extend(_all_quotes(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_all_quotes(item))
    return found


def test_every_quote_is_verbatim_at_its_source_span(
    payload: dict[str, Any], corpus: dict[str, dict[str, Any]]
) -> None:
    quotes = _all_quotes(payload)
    assert quotes
    for quote in quotes:
        source = corpus[quote["doc_id"]]["sanitized_text"]
        assert source[quote["start"] : quote["end"]] == quote["text"]


def test_each_scenario_runs_every_seed_and_reports_its_spread(
    payload: dict[str, Any],
) -> None:
    scenarios = payload["scenarios"]
    assert [s["strategy"] for s in scenarios] == list(STRATEGIES)
    for scenario in scenarios:
        runs = scenario["runs"]
        assert [r["seed"] for r in runs] == list(SEEDS)
        deltas = [r["treatment"] - r["baseline"] for r in runs]
        assert scenario["delta_spread"]["min"] == pytest.approx(min(deltas))
        assert scenario["delta_spread"]["max"] == pytest.approx(max(deltas))
        assert scenario["why"], "each scenario cites the quotes behind it"


def test_why_quotes_depend_on_the_scenario(payload: dict[str, Any]) -> None:
    # "Why?" must reflect who the change moved, so different strategies
    # cannot all cite the same quotes in the same order.
    cited = {
        tuple(q["doc_id"] for q in s["why"]) for s in payload["scenarios"]
    }
    assert len(cited) > 1, cited


def test_why_quotes_explain_all_seeds_not_just_the_first(
    payload: dict[str, Any],
) -> None:
    # The page presents "Why?" as the reason for the whole range of runs,
    # so the seed order must not change which quotes are cited.
    reordered = build_demo_payload(
        DATASET, seeds=tuple(reversed(SEEDS)), strategies=STRATEGIES
    )
    for a, b in zip(payload["scenarios"], reordered["scenarios"]):
        assert [q["doc_id"] for q in a["why"]] == [
            q["doc_id"] for q in b["why"]
        ], a["strategy"]


def test_baseline_world_is_identical_across_scenarios_for_a_seed(
    payload: dict[str, Any],
) -> None:
    # Twin-world invariant: the intervention only touches the treatment
    # world, so the same seed gives the same baseline in every scenario.
    for i, seed in enumerate(SEEDS):
        baselines = {s["runs"][i]["baseline"] for s in payload["scenarios"]}
        assert len(baselines) == 1, f"seed {seed}: {baselines}"


def test_agreement_says_how_the_coders_ran(payload: dict[str, Any]) -> None:
    agreement = payload["agreement"]
    # Offline coders are deterministic rules, so perfect agreement is
    # expected; the page must say so instead of presenting it as evidence.
    assert agreement["coder_method"] == "offline_rule_based"
    assert 0.0 <= agreement["percent_agreement"] <= 100.0
    assert -1.0 <= agreement["cohens_kappa"] <= 1.0


def test_copy_deck_has_identical_english_and_chinese_keys() -> None:
    assert set(COPY) == {"en", "zh"}
    assert COPY["en"].keys() == COPY["zh"].keys()
    for lang in ("en", "zh"):
        assert all(str(v).strip() for v in COPY[lang].values()), lang


def test_copy_deck_labels_everything_the_payload_shows(
    payload: dict[str, Any],
) -> None:
    needed = {f"code.{g['code_id']}" for g in payload["groups"]}
    needed |= {f"strategy.{s['strategy']}" for s in payload["scenarios"]}
    needed |= {
        f"group.{q['role']['group']}" for q in _all_quotes(payload)
    }
    missing = needed - COPY["en"].keys()
    assert not missing, sorted(missing)


def test_page_is_self_contained_and_never_uses_innerhtml(
    payload: dict[str, Any],
) -> None:
    html = render_demo_html(payload)
    lowered = html.lower()
    assert lowered.startswith("<!doctype html>")
    assert "http://" not in lowered
    assert "https://" not in lowered
    assert "innerhtml" not in lowered
    assert "<link" not in lowered  # styles are inlined
    assert "<script src" not in lowered


def test_page_carries_every_scenario_label(payload: dict[str, Any]) -> None:
    html = render_demo_html(payload)
    for scenario in payload["scenarios"]:
        for lang in ("en", "zh"):
            assert COPY[lang][f"strategy.{scenario['strategy']}"] in html


def test_embedded_quotes_cannot_break_out_of_the_script(
    payload: dict[str, Any],
) -> None:
    hostile = json.loads(json.dumps(payload))
    hostile["groups"][0]["quotes"][0]["text"] = (
        "</script><script>alert(1)</script>"
    )
    html = render_demo_html(hostile)
    assert "</script><script>alert(1)" not in html


def test_payload_identifies_speakers_by_role(payload: dict[str, Any]) -> None:
    roles = [
        quote["role"]
        for group in payload["groups"]
        for quote in group["quotes"]
    ]
    assert roles
    for role in roles:
        assert role["group"]
        assert role.get("district") or role.get("session")


def test_cli_demo_site_writes_index_html(tmp_path: Path) -> None:
    out_dir = tmp_path / "site"
    res = CliRunner().invoke(cli_app, ["demo-site", "--out", str(out_dir)])
    assert res.exit_code == 0, res.stdout
    index = out_dir / "index.html"
    assert index.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
