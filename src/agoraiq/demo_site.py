"""Zero-install demo site built from AgoraIQ's own offline pipeline.

Design: docs/designs/2026-12-03-zero-install-what-if-demo.md. The demo uses
public built-in datasets only and shows speakers by role, never by name.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from importlib import resources
from typing import Any

from agoraiq.codebook import run_dual_pass_coding
from agoraiq.datasets import get_builtin_dataset
from agoraiq.models import DeliberationTurn, SimulationComparisonResult
from agoraiq.report_html import _read_shared_asset, _safe_json_embed
from agoraiq.simulator import compile_grounded_agents, run_social_simulation
from agoraiq.tools import build_intervention_from_params

# The coder whose quotes the demo shows; the other coder only feeds agreement.
_SHOWN_CODER = "coder_a"
_TICKS = 15
_MAX_WHY_QUOTES = 3

# v1 demo: public CC0 corpus, three strategies, five seeds (owner-approved).
DEFAULT_DATASET = "municipal_ai_hearings"
DEFAULT_SEEDS = (42, 7, 123, 2024, 99)
DEFAULT_STRATEGIES = ("framing_shock", "bridge_tie_injection", "norm_broadcast")


# Plain-language copy deck. EN and ZH keys must match 1:1. Strategy details
# describe what agoraiq.dynamics actually does to the treatment world.
COPY: dict[str, dict[str, str]] = {
    "en": {
        "ui.lang_switch": "中文",
        "ui.hero_title": "Messy hearing records, made clear.",
        "ui.hero_body": (
            "See what people said, where they disagree, and test "
            "\u201cwhat if\u201d. Every claim links back to the exact words."
        ),
        "ui.study_title": "Example: municipal AI governance hearings",
        "ui.study_meta": (
            "{count} short curated statements \u00b7 example corpus (CC0)"
        ),
        "ui.study_title_public": "Public record: U.S. congressional hearings",
        "ui.study_meta_public": (
            "{count} speaker turns from GovInfo hearing transcripts \u00b7 "
            "official public record"
        ),
        "ui.trust_note_public": (
            "This demo uses public congressional hearing transcripts. "
            "Speakers are shown by role; quotes are verbatim, so any names "
            "people mention stay as spoken. Your own interviews never leave "
            "your computer when you run AgoraIQ yourself."
        ),
        "ui.explore": "Explore this study",
        "ui.trust_note": (
            "This demo runs on a small curated example corpus to show how "
            "AgoraIQ works. Your own interviews never leave your computer "
            "when you run AgoraIQ yourself."
        ),
        "ui.said_title": "What people care about",
        "ui.said_body": "Pick a concern to read the words behind it.",
        "ui.speakers": "{count} quotes",
        "ui.source": "Source: document {doc}, characters {start}\u2013{end}",
        "ui.whatif_title": "What if\u2026?",
        "ui.whatif_body": (
            "Each scenario runs two copies of the same group of people "
            "side by side: one unchanged, one with the change. Same random "
            "start in both, so the difference comes from the change."
        ),
        "ui.result_closer": (
            "The groups end up {low}\u2013{high}% closer together "
            "across {runs} runs."
        ),
        "ui.result_apart": (
            "The groups end up {low}\u2013{high}% further apart "
            "across {runs} runs."
        ),
        "ui.result_mixed": (
            "The effect is mixed across {runs} runs: from {low}% closer "
            "to {high}% further apart."
        ),
        "ui.place_district": "District {n}",
        "ui.place_session": "Hearing {n}",
        "ui.today": "Without the change",
        "ui.with_change": "With the change",
        "ui.why": (
            "Why? Of the people the simulation follows closely, the change "
            "moved these the most across all runs. They argue from these "
            "words:"
        ),
        "note.predictions": (
            "Simulations explore possibilities; they are not predictions."
        ),
        "ui.agreement": (
            "Two automated coders labelled every passage and agreed on "
            "{pct}% of labels."
        ),
        "ui.how_checked": "How we checked",
        "note.coders": (
            "In this offline demo both coders follow written rules, so "
            "agreement shows how consistently those rules read the text, "
            "not whether people would agree. Agreement beyond chance "
            "(Cohen's kappa): {kappa}."
        ),
        "code.INST_TRUST": "Trust in public institutions",
        "code.ECON_PRECARITY": "Worried about jobs and income",
        "code.CIVIC_DELIBERATION": "Wants residents to have a say",
        "code.TECH_OPTIMISM": "Sees gains from technology",
        "code.ELITE_SKEPTICISM": "Distrusts corporate influence",
        "code.COLLECTIVE_EQUITY": "Wants benefits shared fairly",
        "strategy.framing_shock": "Reframe the debate",
        "strategy.bridge_tie_injection": "Connect people across the divide",
        "strategy.norm_broadcast": "Promote a shared norm publicly",
        "strategy_detail.framing_shock": (
            "About two in three people, chosen at random, hear a framing "
            "that cuts across sides; they soften their views and listen more."
        ),
        "strategy_detail.bridge_tie_injection": (
            "New conversations start between people on opposite sides, "
            "and those people listen more."
        ),
        "strategy_detail.norm_broadcast": (
            "Everyone hears the same public message, moves a little toward "
            "it, and listens more."
        ),
        "group.city_council": "City council member",
        "group.civic_advocacy": "Civic advocate",
        "group.labor_union": "Union representative",
        "group.resident": "Resident",
        "group.tech_industry": "Technology industry",
        "group.chair": "Committee chair",
        "group.committee_member": "Committee member",
        "group.witness": "Invited witness",
    },
    "zh": {
        "ui.lang_switch": "EN",
        "ui.hero_title": "杂乱的听证记录，一目了然。",
        "ui.hero_body": (
            "看看大家说了什么、在哪里有分歧，再试试\u201c如果……会怎样\u201d。"
            "每个结论都能点回原话。"
        ),
        "ui.study_title": "示例：城市人工智能治理听证会",
        "ui.study_meta": "{count} 条整理过的简短发言 \u00b7 示例语料（CC0）",
        "ui.study_title_public": "公开记录：美国国会听证会",
        "ui.study_meta_public": (
            "来自 GovInfo 听证会文字记录的 {count} 段发言"
            " \u00b7 官方公开记录"
        ),
        "ui.trust_note_public": (
            "本演示使用公开的国会听证会文字记录。发言人只显示角色；"
            "引用为逐字原文，所以发言中提到的人名会照原样保留。"
            "你自己运行 AgoraIQ 时，你的访谈资料不会离开你的电脑。"
        ),
        "ui.explore": "查看这项研究",
        "ui.trust_note": (
            "本演示使用一份整理过的小型示例语料，用来展示 AgoraIQ 的工作方式。"
            "你自己运行 AgoraIQ 时，你的访谈资料不会离开你的电脑。"
        ),
        "ui.said_title": "大家关心什么",
        "ui.said_body": "选择一个关注点，阅读背后的原话。",
        "ui.speakers": "{count} 条引用",
        "ui.source": "出处：文件 {doc}，第 {start}\u2013{end} 个字符",
        "ui.whatif_title": "如果……会怎样？",
        "ui.whatif_body": (
            "每个情景都把同一群人复制成两份并排模拟：一份保持不变，"
            "一份加入改变。两份的随机起点相同，所以差别来自这项改变。"
        ),
        "ui.result_closer": (
            "在 {runs} 次模拟中，各群体之间的距离缩小了 {low}%\u2013{high}%。"
        ),
        "ui.result_apart": (
            "在 {runs} 次模拟中，各群体之间的距离扩大了 {low}%\u2013{high}%。"
        ),
        "ui.result_mixed": (
            "效果不一：在 {runs} 次模拟中，从缩小 {low}% 到扩大 {high}% 都有。"
        ),
        "ui.place_district": "第 {n} 区",
        "ui.place_session": "第 {n} 场听证",
        "ui.today": "不做改变",
        "ui.with_change": "做出改变",
        "ui.why": (
            "为什么？在模拟重点记录的几个人中，综合所有模拟，这项改变让下面"
            "这些人的看法变化最大。他们依据的原话是："
        ),
        "note.predictions": "模拟用来探索可能性，不是预测。",
        "ui.agreement": (
            "两个自动编码器分别为每段文字打标签，{pct}% 的标签一致。"
        ),
        "ui.how_checked": "我们如何核对",
        "note.coders": (
            "在这个离线演示里，两个编码器都遵循书面规则，"
            "所以一致率反映的是这些规则读取文本时有多稳定，"
            "不代表人们会达成一致。排除偶然因素后的一致性"
            "（Cohen's kappa）：{kappa}。"
        ),
        "code.INST_TRUST": "信任公共机构",
        "code.ECON_PRECARITY": "担心工作和收入",
        "code.CIVIC_DELIBERATION": "希望居民有发言权",
        "code.TECH_OPTIMISM": "看好技术带来的好处",
        "code.ELITE_SKEPTICISM": "不信任企业的影响",
        "code.COLLECTIVE_EQUITY": "希望利益公平分配",
        "strategy.framing_shock": "换个角度讨论议题",
        "strategy.bridge_tie_injection": "让对立双方建立联系",
        "strategy.norm_broadcast": "公开倡导一条共同准则",
        "strategy_detail.framing_shock": (
            "随机约三分之二的人听到一种跨越立场的说法，"
            "他们的看法变得温和，也更愿意倾听。"
        ),
        "strategy_detail.bridge_tie_injection": (
            "立场相反的人之间开始新的对话，这些人也更愿意倾听。"
        ),
        "strategy_detail.norm_broadcast": (
            "所有人都听到同一条公开信息，向它稍稍靠拢，也更愿意倾听。"
        ),
        "group.city_council": "市议员",
        "group.civic_advocacy": "公民倡导者",
        "group.labor_union": "工会代表",
        "group.resident": "居民",
        "group.tech_industry": "科技行业人士",
        "group.chair": "委员会主席",
        "group.committee_member": "委员会成员",
        "group.witness": "受邀证人",
    },
}


def _role(record: dict[str, Any]) -> dict[str, str]:
    """Describe a speaker by group and place, never by personal name."""
    meta = record.get("metadata") or {}
    role = {"group": str(record.get("group") or "unknown")}
    if meta.get("district"):
        role["district"] = str(meta["district"])
    if meta.get("hearing_session"):
        role["session"] = str(meta["hearing_session"])
    return role


def _quote_at_source(
    text: str, doc_id: str, by_doc: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    """Locate a quote in its source document; None if it is not verbatim."""
    record = by_doc.get(doc_id)
    if record is None:
        return None
    start = str(record.get("sanitized_text") or "").find(text)
    if start < 0:
        return None
    return _quote(text, doc_id, start, start + len(text), record)


def _quote(
    text: str, doc_id: str, start: int, end: int, record: dict[str, Any]
) -> dict[str, Any]:
    """One quote as the page shows it: verbatim text, span and role."""
    return {
        "text": text,
        "doc_id": doc_id,
        "start": start,
        "end": end,
        "role": _role(record),
    }


def _final_shifts(
    sim: SimulationComparisonResult,
) -> dict[str, tuple[float, DeliberationTurn]]:
    """Per agent: how far apart its opinion ends up in the two worlds.

    Measured at the final deliberation milestone under one seed, so the gap
    is the change's effect. Only agents recorded in both worlds count.
    """
    if sim.deliberation is None or not sim.deliberation.turns:
        return {}
    turns = sim.deliberation.turns
    last_tick = max(t.tick for t in turns)
    baseline = {
        t.agent_id: t.opinion
        for t in turns
        if t.world == "baseline" and t.tick == last_tick
    }
    return {
        t.agent_id: (abs(t.opinion - baseline[t.agent_id]), t)
        for t in turns
        if t.world == "counterfactual"
        and t.tick == last_tick
        and t.agent_id in baseline
    }


def _why_quotes(
    shifts_per_seed: list[dict[str, tuple[float, DeliberationTurn]]],
    by_doc: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Quotes of the people the change moved most on average over seeds."""
    totals: dict[str, float] = defaultdict(float)
    turn_of: dict[str, DeliberationTurn] = {}
    for shifts in shifts_per_seed:
        for agent_id, (shift, turn) in shifts.items():
            totals[agent_id] += shift
            turn_of.setdefault(agent_id, turn)
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    quotes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for agent_id, total in ranked:
        turn = turn_of[agent_id]
        if total <= 0.0 or turn.anchored_quote in seen:
            continue
        quote = _quote_at_source(
            turn.anchored_quote, turn.source_doc_id, by_doc
        )
        if quote is not None:
            seen.add(turn.anchored_quote)
            quotes.append(quote)
        if len(quotes) == _MAX_WHY_QUOTES:
            break
    return quotes


def _scenario(
    strategy: str,
    agents: list[Any],
    seeds: Sequence[int],
    by_doc: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Run one what-if strategy on every seed (paired twin worlds)."""
    intervention = build_intervention_from_params(
        {"intervention_strategy": strategy}, _TICKS
    )
    runs: list[dict[str, Any]] = []
    shifts_per_seed: list[dict[str, tuple[float, DeliberationTurn]]] = []
    for seed in seeds:
        sim = run_social_simulation(
            agents=agents,
            ticks=_TICKS,
            seed=seed,
            intervention=intervention,
            force_offline=True,
        )
        runs.append(
            {
                "seed": seed,
                "baseline": sim.baseline_trajectory[-1].polarization_index,
                "treatment": (
                    sim.counterfactual_trajectory[-1].polarization_index
                ),
            }
        )
        shifts_per_seed.append(_final_shifts(sim))
    deltas = [r["treatment"] - r["baseline"] for r in runs]
    return {
        "strategy": strategy,
        "runs": runs,
        "delta_spread": {"min": min(deltas), "max": max(deltas)},
        "why": _why_quotes(shifts_per_seed, by_doc),
    }


def build_demo_payload(
    dataset_id: str,
    *,
    seeds: Sequence[int],
    strategies: Sequence[str],
) -> dict[str, Any]:
    """Build the demo payload for a built-in (curated example) dataset."""
    return build_demo_payload_from_records(
        get_builtin_dataset(dataset_id),
        dataset={"id": dataset_id, "kind": "curated_example"},
        seeds=seeds,
        strategies=strategies,
    )


def build_demo_payload_from_records(
    records: list[dict[str, Any]],
    *,
    dataset: dict[str, str],
    seeds: Sequence[int],
    strategies: Sequence[str],
) -> dict[str, Any]:
    """Build the JSON payload the demo page renders from corpus records."""
    by_doc = {r["doc_id"]: r for r in records}
    annotations, irr = run_dual_pass_coding(records, force_offline=True)

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ann in annotations:
        if ann.coder_id != _SHOWN_CODER:
            continue
        groups[ann.code_id].append(
            _quote(
                ann.quote,
                ann.doc_id,
                ann.start_char,
                ann.end_char,
                by_doc[ann.doc_id],
            )
        )
    agents = compile_grounded_agents(records, annotations, seed=seeds[0])
    return {
        "dataset": {**dataset, "document_count": len(records)},
        "seeds": list(seeds),
        "agreement": {
            # Offline coders are deterministic rules; the page says so.
            "coder_method": "offline_rule_based",
            "percent_agreement": round(irr.percent_agreement * 100, 1),
            "cohens_kappa": irr.cohens_kappa,
        },
        "groups": [
            {"code_id": code_id, "quotes": quotes}
            for code_id, quotes in sorted(groups.items())
        ],
        "scenarios": [
            _scenario(strategy, agents, seeds, by_doc)
            for strategy in strategies
        ],
    }


def _read_demo_asset(filename: str) -> str:
    """Load a demo page asset shipped inside the package."""
    asset = resources.files("agoraiq").joinpath("demo_assets", filename)
    return asset.read_text(encoding="utf-8")


# Front ends for the same payload: the zero-dependency original, and the
# optional React build (frontend/, output committed in demo_assets/react/).
_UI_ASSETS = {
    "vanilla": ("demo.css", "demo.js"),
    "react": ("react/demo.css", "react/demo.js"),
}
DEMO_UIS = tuple(_UI_ASSETS)


def _inline_script(source: str) -> str:
    """Keep inlined JS from closing its own <script> element early."""
    return source.replace("</script", "<\\/script")


def render_demo_html(payload: dict[str, Any], ui: str = "vanilla") -> str:
    """Render the payload and copy deck into one self-contained HTML page."""
    if ui not in _UI_ASSETS:
        raise ValueError(f"Unknown demo UI {ui!r}; use one of {DEMO_UIS}.")
    css_file, js_file = _UI_ASSETS[ui]
    embedded = _safe_json_embed({"payload": payload, "copy": COPY})
    tokens = _read_shared_asset("tokens.css")
    if ui == "react":
        # tokens.css resets padding on `*`; unlayered, that would beat
        # every Tailwind utility the React build uses. Lowest layer.
        tokens = f"@layer agoraiq-tokens {{\n{tokens}\n}}\n"
    styles = tokens + _read_demo_asset(css_file)
    script = _inline_script(_read_demo_asset(js_file))
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en" data-theme="light">\n<head>\n'
        '<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, '
        'initial-scale=1" />\n'
        "<title>AgoraIQ</title>\n"
        f"<style>\n{styles}\n</style>\n</head>\n<body>\n"
        '<main id="app"></main>\n'
        "<noscript>This demo needs JavaScript.</noscript>\n"
        '<script type="application/json" id="demo-data">'
        f"{embedded}</script>\n"
        f'<script data-ui="{ui}">\n{script}\n</script>\n'
        "</body>\n</html>\n"
    )
