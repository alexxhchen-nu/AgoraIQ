"""Optional React demo (branch feat/react-ui): same data, same page text.

The React build in src/agoraiq/demo_assets/react/ is committed, so users
never run Node; Python inlines it into one offline HTML file. CI rebuilds
frontend/ and fails if the committed bundle differs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from agoraiq.cli import app as cli_app
from agoraiq.demo_site import build_demo_payload, render_demo_html

ROOT = Path(__file__).resolve().parents[1]
DATASET = "municipal_ai_hearings"
SEEDS = (42, 7, 123)
STRATEGIES = ("framing_shock", "bridge_tie_injection", "norm_broadcast")


@pytest.fixture(scope="module")
def payload() -> dict[str, Any]:
    return build_demo_payload(DATASET, seeds=SEEDS, strategies=STRATEGIES)


def test_react_page_is_one_self_contained_file(
    payload: dict[str, Any],
) -> None:
    html = render_demo_html(payload, ui="react")
    # Nothing is loaded from elsewhere: no linked script, sheet or import.
    assert not re.search(r"<script[^>]+src=", html)
    assert "<link" not in html
    assert "@import" not in html
    # Two script elements: the embedded data and the inlined bundle.
    assert html.count("\n<script") == 2
    assert 'id="demo-data"' in html
    assert '<script data-ui="react">' in html


def test_unknown_ui_is_rejected(payload: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        render_demo_html(payload, ui="svelte")


def test_our_react_source_never_writes_html_strings() -> None:
    # Library internals (react-dom) may use innerHTML; our code must not.
    banned = re.compile(
        r"innerHTML|outerHTML|insertAdjacentHTML|dangerouslySetInnerHTML"
    )
    src = ROOT / "frontend" / "src"
    files = list(src.rglob("*.ts")) + list(src.rglob("*.tsx"))
    assert files
    for path in files:
        assert not banned.search(path.read_text(encoding="utf-8")), path


def test_cli_demo_site_can_build_the_react_page(tmp_path: Path) -> None:
    res = CliRunner().invoke(
        cli_app, ["demo-site", "--ui", "react", "--out", str(tmp_path)]
    )
    assert res.exit_code == 0, res.stdout
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert '<script data-ui="react">' in html


def _page_text(page: Any) -> str:
    # The content both UIs must agree on; header and buttons are free to
    # differ (the React UI uses Glisse controls there).
    parts = ["h1", ".hero .lead", "#said", ".whatif"]
    text = " ".join(page.locator(s).first.inner_text() for s in parts)
    # Inline buttons vs. flex tabs break lines differently; words must match.
    return " ".join(text.split())


@pytest.mark.parametrize("locale", ["en-US", "zh-CN"])
def test_react_page_shows_the_same_text_as_the_vanilla_page(
    tmp_path: Path, payload: dict[str, Any], locale: str
) -> None:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    pages = {}
    for ui in ("vanilla", "react"):
        path = tmp_path / f"{ui}.html"
        path.write_text(render_demo_html(payload, ui=ui), encoding="utf-8")
        pages[ui] = path.as_uri()

    seen: dict[str, list[str]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for ui, url in pages.items():
                ctx = browser.new_context(locale=locale)
                page = ctx.new_page()
                requests: list[str] = []
                errors: list[str] = []
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url)
                # Compare what assistive tech reads: aria-hidden copies (beUI
                # tab label overlays, the decorative rolling figure) drop out.
                page.add_style_tag(
                    content='#app [aria-hidden="true"],[data-ui-extra]'
                    "{display:none!important}"
                )
                texts = [_page_text(page)]
                # Same interaction on both: second group, last strategy.
                # Vanilla uses .choice buttons; React uses beUI tabs.
                pick = ".choice, [role=tab]"
                page.locator(f".said :is({pick})").nth(1).click()
                page.locator(f".whatif :is({pick})").last.click()
                texts.append(_page_text(page))
                switch = "中文" if locale.startswith("en") else "EN"
                page.get_by_text(switch, exact=True).first.click()
                texts.append(_page_text(page))
                seen[ui] = texts
                assert errors == [], (ui, errors)
                # Only the page itself: no network at all.
                assert requests == [url], (ui, requests)
                ctx.close()
        finally:
            browser.close()
    assert seen["react"] == seen["vanilla"]
