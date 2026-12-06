"""Workbench controls for the opt-in web readers (ticket reader-providers/01).

The reader choice lives on the custom bundle form, defaults to local, and a
privacy note appears before a third-party reader is saved. Key names for
every reader are offered in the local key form.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agoraiq import readers
from agoraiq.web.sources_routes import register_source_routes

STATIC = Path(__file__).resolve().parents[1] / "src/agoraiq/web/static"
READERS = ["local", "firecrawl", "jina", "tinyfish"]


def _html() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


def _js() -> str:
    return (STATIC / "app.js").read_text(encoding="utf-8")


def test_reader_select_offers_every_reader_and_defaults_to_local() -> None:
    html = _html()
    select = re.search(
        r'<select id="bundle-reader"[^>]*>(.*?)</select>', html, re.S
    )
    assert select, "custom bundle form needs a #bundle-reader select"
    values = re.findall(r'<option value="([a-z]+)"', select.group(1))
    assert values == READERS
    # The first option is the default; it must be the local reader.
    assert 'selected' not in select.group(1).split("</option>", 1)[1]


def test_privacy_note_sits_next_to_the_reader_choice() -> None:
    html = _html()
    assert 'id="bundle-reader-note"' in html
    note = re.search(r'<[^>]+id="bundle-reader-note"[^>]*>', html)
    assert note and "hidden" in note.group(0)  # hidden while local
    assert 'aria-live="polite"' in note.group(0)


def test_saved_bundle_carries_the_reader_only_for_direct_urls() -> None:
    js = _js()
    assert 'getElementById("bundle-reader")' in js
    assert "src.reader = readerVal" in js
    assert "innerHTML" not in js


def test_every_reader_key_name_is_suggested_in_the_key_form() -> None:
    html = _html()
    assert 'list="secret-env-names"' in html
    datalist = re.search(
        r'<datalist id="secret-env-names">(.*?)</datalist>', html, re.S
    )
    assert datalist
    names = set(re.findall(r'<option value="([A-Z_]+)"', datalist.group(1)))
    expected = {*readers.KEY_NAMES.values(), *readers.BASE_URL_NAMES.values()}
    assert expected <= names
    assert "KEENABLE_API_KEY" not in names


def test_reader_strings_exist_in_both_languages() -> None:
    js = _js()
    en = js.split("var I18N_EN = {", 1)[1].split("};", 1)[0]
    zh = js.split("var I18N_ZH = {", 1)[1].split("};", 1)[0]
    for key in ("lbl_reader", "reader_note_third_party", "opt_reader_local"):
        assert re.search(rf"^\s*{key}\s*:", en, re.M), key
        assert re.search(rf"^\s*{key}\s*:", zh, re.M), key


def test_a_bundle_saved_with_a_reader_round_trips(tmp_path: Path) -> None:
    app = FastAPI()
    register_source_routes(app, tmp_path / "ws", config_root=tmp_path)
    client = TestClient(app)
    bundle = {
        "id": "jina-pack",
        "name": "Jina pack",
        "sources": [
            {
                "type": "direct_url",
                "label": "Minutes",
                "url": "https://city.example.org/minutes",
                "reader": "jina",
            }
        ],
    }
    assert client.post("/api/sources/bundles", json=bundle).status_code == 200
    listed = client.get("/api/sources/bundles").json()["bundles"]
    saved = next(b for b in listed if b["id"] == "jina-pack")
    assert saved["sources"][0]["reader"] == "jina"
