"""Guards for the new interface: size, language parity, no external URLs.

The rules live in scripts/check_ui_budgets.py so CI and a developer can run
the same code. These tests prove each rule fires on a bad input and that the
committed files pass.
"""

from __future__ import annotations

import importlib.util
import json
import random
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
NEXT = ROOT / "src" / "agoraiq" / "web" / "static" / "next"
LOCALES = ROOT / "frontend" / "src" / "app" / "locales"
EXAMPLE = ROOT / "src" / "agoraiq" / "demo_assets" / "react"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "check_ui_budgets", ROOT / "scripts" / "check_ui_budgets.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def guards() -> ModuleType:
    return _load()


# ── size budget ──────────────────────────────────────────────────────
def test_size_rule_rejects_an_oversized_bundle(
    guards: ModuleType, tmp_path: Path
) -> None:
    big = tmp_path / "big.js"
    big.write_bytes(random.Random(1).randbytes(120_000))
    assert guards.gzip_size([big]) > 100_000
    assert guards.over_budget([big], budget_kb=100) is not None


def test_size_rule_accepts_a_small_bundle(
    guards: ModuleType, tmp_path: Path
) -> None:
    small = tmp_path / "small.js"
    small.write_text("console.log(1);\n" * 50, encoding="utf-8")
    assert guards.over_budget([small], budget_kb=100) is None


def test_workbench_bundle_is_within_budget(guards: ModuleType) -> None:
    files = [NEXT / "app.js", NEXT / "app.css"]
    assert all(f.exists() for f in files)
    assert guards.over_budget(files, budget_kb=400) is None


def test_example_study_bundle_is_within_budget(guards: ModuleType) -> None:
    files = [EXAMPLE / "demo.js", EXAMPLE / "demo.css"]
    assert guards.over_budget(files, budget_kb=250) is None


# ── language parity ──────────────────────────────────────────────────
def test_parity_rule_reports_missing_and_extra_keys(
    guards: ModuleType,
) -> None:
    en = {"a": "A", "b": "B"}
    zh = {"a": "甲", "c": "丙"}
    diff = guards.locale_diff(en, zh)
    assert diff == {"missing_in_zh": ["b"], "missing_in_en": ["c"]}


def test_parity_rule_reports_empty_and_placeholder_mismatch(
    guards: ModuleType,
) -> None:
    en = {"a": "Hello {name}", "b": "B"}
    zh = {"a": "你好", "b": ""}
    diff = guards.locale_diff(en, zh)
    assert diff["empty_in_zh"] == ["b"]
    assert diff["placeholder_mismatch"] == ["a"]


def test_english_and_chinese_have_the_same_keys(guards: ModuleType) -> None:
    en = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    zh = json.loads((LOCALES / "zh.json").read_text(encoding="utf-8"))
    assert guards.locale_diff(en, zh) == {}


# ── no external URLs ─────────────────────────────────────────────────
def test_external_rule_flags_cdn_loads(guards: ModuleType) -> None:
    bad = (
        '<script src="https://cdn.example.com/x.js"></script>',
        '<link href="//fonts.example.com/a.css">',
        "a{background:url(https://x.example.com/i.png)}",
        '@import "https://x.example.com/a.css";',
        'import("https://esm.example.com/m.js")',
        'fetch("https://api.example.com/x")',
    )
    for text in bad:
        assert guards.external_urls(text), text


def test_external_rule_ignores_namespaces_and_error_docs(
    guards: ModuleType,
) -> None:
    ok = (
        'createElementNS("http://www.w3.org/2000/svg","svg")',
        "see https://react.dev/errors/418 for details",
        'xmlns="http://www.w3.org/1999/xhtml"',
    )
    for text in ok:
        assert guards.external_urls(text) == [], text


def test_next_bundle_loads_nothing_from_outside(guards: ModuleType) -> None:
    for name in ("app.js", "app.css", "index.html"):
        text = (NEXT / name).read_text(encoding="utf-8")
        assert guards.external_urls(text) == [], name
