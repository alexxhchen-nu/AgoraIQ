"""Workbench layout CSS is served as an ordered, allowlisted set of sheets."""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app

# Expected order from docs/designs/2026-12-03-styles-css-split.md.
EXPECTED_SHEETS = (
    "shell.css",
    "studio.css",
    "views-observatory-network.css",
    "views-adjudication-lab.css",
    "surfaces.css",
    "icons.css",
)


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    storage = ProvenanceStorage(tmp_path / "provenance.db")
    return TestClient(create_app(storage=storage, workspace_root=tmp_path))


@pytest.mark.parametrize("sheet", EXPECTED_SHEETS)
def test_each_workbench_sheet_is_served_as_css_without_caching(
    client: TestClient, sheet: str
) -> None:
    resp = client.get(f"/static/css/{sheet}")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/css")
    assert "no-store" in resp.headers.get("cache-control", "").lower()
    assert resp.text.strip()


def test_page_links_tokens_then_every_sheet_in_cascade_order(
    client: TestClient,
) -> None:
    html = client.get("/").text
    hrefs = re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert hrefs == ["/static/tokens.css"] + [
        f"/static/css/{sheet}" for sheet in EXPECTED_SHEETS
    ]


@pytest.mark.parametrize("sheet", EXPECTED_SHEETS)
def test_each_sheet_loads_from_the_installed_package(sheet: str) -> None:
    pkg_sheet = resources.files("agoraiq.web").joinpath("static", "css", sheet)
    assert pkg_sheet.read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("name", ["evil.css", "styles.css", "tokens.css"])
def test_sheets_outside_the_allowlist_are_not_found(
    client: TestClient, name: str
) -> None:
    assert client.get(f"/static/css/{name}").status_code == 404
