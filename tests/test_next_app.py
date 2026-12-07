"""The new Study-centred app is served beside the old Workbench.

Ticket study-ui/01: the shell lives at its own address, loads only its own
files, and leaves the old Workbench untouched.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from agoraiq.storage import ProvenanceStorage
from agoraiq.web.api import create_app

_EXTERNAL = re.compile(
    r"""(?:src|href)\s*=\s*["']?(?:https?:)?//""", re.IGNORECASE
)


def _client(tmp_path: Path) -> TestClient:
    storage = ProvenanceStorage(tmp_path / "ledger.db")
    return TestClient(create_app(storage, tmp_path / "workspace"))


def test_next_page_loads_only_its_own_files(tmp_path: Path) -> None:
    res = _client(tmp_path).get("/next")
    assert res.status_code == 200
    html = res.text
    assert "<!doctype html>" in html.lower()
    assert "/static/next/app.js" in html
    assert "/static/next/app.css" in html
    assert _EXTERNAL.search(html) is None
    assert 'id="root"' in html


def test_next_assets_are_served_and_not_cached(tmp_path: Path) -> None:
    client = _client(tmp_path)
    js = client.get("/static/next/app.js")
    css = client.get("/static/next/app.css")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert "no-store" in js.headers["cache-control"]


def test_only_listed_next_assets_are_served(tmp_path: Path) -> None:
    client = _client(tmp_path)
    for name in ("index.html", "app.js.map", "secret.txt"):
        assert client.get(f"/static/next/{name}").status_code == 404


def test_old_workbench_is_untouched(tmp_path: Path) -> None:
    res = _client(tmp_path).get("/")
    assert res.status_code == 200
    assert "/static/app.js" in res.text
    assert "/static/next/" not in res.text
