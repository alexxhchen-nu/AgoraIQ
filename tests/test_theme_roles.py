"""Colour roles: every scheme passes the contrast and text-on-fill rules.

The generator lives in scripts/make_theme.py (build-time tooling). These
tests keep the committed frontend/src/theme files in step with it and prove
the rule engine rejects a scheme that would read badly.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

pytest.importorskip("materialyoucolor")

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "frontend" / "src" / "theme"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "make_theme", ROOT / "scripts" / "make_theme.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_scheme_passes_every_rule() -> None:
    schemes, failures = _load().build()
    assert failures == []
    assert set(schemes) == {"light", "dark"}
    for levels in schemes.values():
        assert set(levels) == {"standard", "medium", "high"}


def test_committed_files_match_the_generator() -> None:
    mod = _load()
    schemes, _ = mod.build()
    assert (THEME / "roles.css").read_text(encoding="utf-8") == mod.to_css(
        schemes
    )
    data = json.loads((THEME / "roles.json").read_text(encoding="utf-8"))
    assert data["schemes"] == schemes


def test_dark_text_on_a_deep_fill_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod = _load()
    # The owner's complaint: near-black text on a deep or mid-tone blue.
    broken = dict(mod.ROLES)
    broken["on-accent"] = mod._r(("P", (5, 5, 5)), ("P", (5, 5, 5)))
    monkeypatch.setattr(mod, "ROLES", broken)
    _, failures = mod.build()
    assert any("dark text on deep fill accent" in f for f in failures)


def test_text_on_a_mid_tone_fill_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod = _load()
    broken = dict(mod.ROLES)
    broken["accent"] = mod._r(("B", (55, 55, 55)), ("B", (55, 55, 55)))
    monkeypatch.setattr(mod, "ROLES", broken)
    _, failures = mod.build()
    assert any("mid-tone fill" in f for f in failures)


def test_low_contrast_text_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod = _load()
    broken = dict(mod.ROLES)
    broken["text-muted"] = mod._r(("N", (60, 60, 60)), ("N", (50, 50, 50)))
    monkeypatch.setattr(mod, "ROLES", broken)
    _, failures = mod.build()
    assert any("text-muted on bg" in f and "needs 7.0" in f for f in failures)


def test_css_defines_each_scheme_under_its_own_selector() -> None:
    css = (THEME / "roles.css").read_text(encoding="utf-8")
    for selector in (
        '[data-theme="light"]',
        '[data-theme="dark"]',
        '[data-contrast="medium"]',
        '[data-contrast="high"]',
        '[data-theme="dark"][data-contrast="high"]',
    ):
        assert selector in css
    # No stray hard-coded role: every line is a custom property.
    body = [ln for ln in css.splitlines() if ln.startswith("  --")]
    assert body and all(ln.startswith("  --ag-") for ln in body)
