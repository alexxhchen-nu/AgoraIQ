"""Opt-in web reader providers (Firecrawl, Jina Reader) for Direct URLs.

Design: docs/designs/2026-12-05-reader-providers.md. No test touches the
network or the user's real config.
"""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from agoraiq import sources
from agoraiq.sources import (
    FetchResponse,
    SourceBundle,
    SourceItem,
    SourceType,
    fetch_source_bundle,
    save_local_secret,
)

TARGET = "https://city.example.org/minutes/2024-03-14"


def _public(hostname: str) -> list[str]:
    """Fake DNS: like a real resolver, an IP literal resolves to itself."""
    try:
        return [str(ipaddress.ip_address(hostname))]
    except ValueError:
        pass
    if hostname in {"internal.local", "metadata.google.internal"}:
        return ["10.0.0.5"]
    return ["93.184.216.34"]


class FakeWeb:
    """Records every request; answers like the page or the provider."""

    def __init__(self, reply: dict[str, Any] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.reply = reply

    def __call__(
        self,
        url: str,
        headers: dict[str, str],
        max_bytes: int,
        body: bytes | None = None,
    ) -> FetchResponse:
        del max_bytes
        self.calls.append(
            {
                "url": url,
                "headers": dict(headers),
                "body": json.loads(body) if body else None,
            }
        )
        if self.reply is None:
            return FetchResponse(
                url=url,
                content=b"<html><body>Minutes</body></html>",
                content_type="text/html",
            )
        return FetchResponse(
            url=url,
            content=json.dumps(self.reply).encode("utf-8"),
            content_type="application/json",
        )


def _bundle(reader: str = "local", url: str = TARGET) -> SourceBundle:
    return SourceBundle(
        id="minutes",
        name="Minutes",
        sources=[
            SourceItem(
                type=SourceType.DIRECT_URL,
                label="Council minutes",
                url=url,
                reader=reader,
            )
        ],
    )


def _fetch(tmp_path: Path, bundle: SourceBundle, web: FakeWeb) -> Any:
    return fetch_source_bundle(
        bundle,
        workspace=tmp_path / "ws",
        config_root=tmp_path / "cfg",
        fetcher=web,
        dns_resolver=_public,
    )


# --- Seam 1: the default stays local -------------------------------------


def test_default_reader_is_local_and_only_contacts_the_target(
    tmp_path: Path,
) -> None:
    web = FakeWeb()
    result = _fetch(tmp_path, _bundle(), web)
    assert result.errors == []
    assert [c["url"] for c in web.calls] == [TARGET]
    (record,) = result.files
    assert record.reader == "local"


# --- Seam 6: provenance and invalid configuration ------------------------


def test_reader_is_only_allowed_on_direct_url_sources() -> None:
    with pytest.raises(ValidationError):
        SourceItem(
            type=SourceType.OPENALEX,
            label="Papers",
            query="x",
            reader="jina",
        )


def test_unknown_reader_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceItem(type=SourceType.DIRECT_URL, label="x", url=TARGET,
                   reader="tinyfish")


# --- Seam 2: Firecrawl ---------------------------------------------------

FIRECRAWL_REPLY = {
    "success": True,
    "data": {"markdown": "# Minutes\n\nChair Lee: Order."},
}


def test_firecrawl_without_a_key_sends_no_authorization_header(
    tmp_path: Path,
) -> None:
    web = FakeWeb(FIRECRAWL_REPLY)
    result = _fetch(tmp_path, _bundle("firecrawl"), web)
    assert result.errors == []
    (call,) = web.calls
    assert call["url"] == "https://api.firecrawl.dev/v2/scrape"
    assert call["body"] == {"url": TARGET, "formats": ["markdown"]}
    # Firecrawl answers 401 to an empty token, so no header at all.
    assert "Authorization" not in call["headers"]
    (record,) = result.files
    text = (Path(result.target_directory) / record.filename).read_text(
        encoding="utf-8"
    )
    assert text == "# Minutes\n\nChair Lee: Order."
    assert record.filename.endswith(".md")
    assert record.url == TARGET  # provenance keeps the original page
    assert (record.reader, record.reader_host) == (
        "firecrawl",
        "api.firecrawl.dev",
    )


def test_firecrawl_sends_a_saved_key_as_a_bearer_header(
    tmp_path: Path,
) -> None:
    save_local_secret(
        "FIRECRAWL_API_KEY", "fc-123", config_root=tmp_path / "cfg"
    )
    web = FakeWeb(FIRECRAWL_REPLY)
    _fetch(tmp_path, _bundle("firecrawl"), web)
    (call,) = web.calls
    assert call["headers"]["Authorization"] == "Bearer fc-123"
    assert "fc-123" not in call["url"]


# --- Seam 3: Jina Reader -------------------------------------------------

JINA_REPLY = {"code": 200, "data": {"content": "Minutes of the council."}}


def test_jina_asks_not_to_be_cached_or_tracked(tmp_path: Path) -> None:
    web = FakeWeb(JINA_REPLY)
    result = _fetch(tmp_path, _bundle("jina"), web)
    assert result.errors == []
    (call,) = web.calls
    assert call["url"] == "https://r.jina.ai/"
    assert call["body"] == {"url": TARGET}
    assert call["headers"]["X-Return-Format"] == "markdown"
    assert call["headers"]["DNT"] == "1"
    assert call["headers"]["Accept"] == "application/json"
    assert "Authorization" not in call["headers"]
    (record,) = result.files
    text = (Path(result.target_directory) / record.filename).read_text(
        encoding="utf-8"
    )
    assert text == "Minutes of the council."
    assert (record.reader, record.reader_host) == ("jina", "r.jina.ai")


def test_jina_sends_a_saved_key_as_a_bearer_header(tmp_path: Path) -> None:
    save_local_secret("JINA_API_KEY", "jina-9", config_root=tmp_path / "cfg")
    web = FakeWeb(JINA_REPLY)
    _fetch(tmp_path, _bundle("jina"), web)
    assert web.calls[0]["headers"]["Authorization"] == "Bearer jina-9"


def test_a_reply_without_content_is_an_error_not_an_empty_file(
    tmp_path: Path,
) -> None:
    web = FakeWeb({"code": 200, "data": {}})
    result = _fetch(tmp_path, _bundle("jina"), web)
    assert result.files == []
    assert "no page content" in result.errors[0]


# --- Seam 4: nothing internal reaches a provider -------------------------


@pytest.mark.parametrize("reader", ["firecrawl", "jina"])
def test_an_internal_target_is_never_sent_to_a_provider(
    tmp_path: Path, reader: str
) -> None:
    web = FakeWeb(JINA_REPLY)
    result = _fetch(tmp_path, _bundle(reader, "http://internal.local/x"), web)
    assert web.calls == []
    assert result.files == []
    assert result.errors


def test_an_imported_bundle_cannot_redirect_the_provider(
    tmp_path: Path,
) -> None:
    # A bundle shared by someone else tries to point Firecrawl elsewhere.
    item = SourceItem.model_validate(
        {
            "type": "direct_url",
            "label": "x",
            "url": TARGET,
            "reader": "firecrawl",
            "base_url": "http://169.254.169.254/",
            "firecrawl_base_url": "http://169.254.169.254/",
        }
    )
    bundle = SourceBundle(id="shared", name="Shared", sources=[item])
    web = FakeWeb(FIRECRAWL_REPLY)
    _fetch(tmp_path, bundle, web)
    assert web.calls[0]["url"] == "https://api.firecrawl.dev/v2/scrape"


# --- Seam 5: self-hosted Firecrawl from local config only ----------------


class _Opener:
    """Stands in for urllib's opener; records requests, answers Firecrawl."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def open(self, req: Any, timeout: float) -> Any:
        del timeout
        self.urls.append(req.full_url)
        return _Reply(json.dumps(FIRECRAWL_REPLY).encode("utf-8"))


class _Reply:
    def __init__(self, content: bytes) -> None:
        self._chunks = [content, b""]
        self.headers = {"Content-Type": "application/json"}

    def read(self, size: int) -> bytes:
        del size
        return self._chunks.pop(0)

    def __enter__(self) -> _Reply:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


@pytest.fixture
def opener(monkeypatch: pytest.MonkeyPatch) -> _Opener:
    fake = _Opener()
    monkeypatch.setattr(
        sources.urllib.request, "build_opener", lambda *a: fake
    )
    return fake


def test_a_locally_configured_firecrawl_on_localhost_is_reachable(
    tmp_path: Path, opener: _Opener
) -> None:
    save_local_secret(
        "FIRECRAWL_BASE_URL",
        "http://localhost:3002",
        config_root=tmp_path / "cfg",
    )
    result = fetch_source_bundle(
        _bundle("firecrawl"),
        workspace=tmp_path / "ws",
        config_root=tmp_path / "cfg",
        dns_resolver=_public,
    )
    assert result.errors == []
    assert opener.urls == ["http://localhost:3002/v2/scrape"]
    assert result.files[0].reader_host == "localhost"


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8766/api/runs",  # same host, other port
        "http://localhost:3002.evil.com/v2/scrape",  # look-alike host
        "http://127.0.0.1:3002/v2/scrape",  # not the configured host
    ],
)
def test_only_the_configured_local_base_is_trusted(
    opener: _Opener, url: str
) -> None:
    fetch = sources.default_fetcher(
        _public, trusted_local_base="http://localhost:3002"
    )
    with pytest.raises(sources.UnsafeUrlError):
        fetch(url, {}, 1024, body=b"{}")
    assert opener.urls == []
