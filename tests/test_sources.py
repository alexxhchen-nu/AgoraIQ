"""TDD tests for customizable source bundles and safe local fetch."""

from __future__ import annotations

import json
import os
import stat
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from agoraiq import sources
from agoraiq.sources import (
    FetchResponse,
    SourceBundle,
    SourceItem,
    SourceType,
    UnsafeUrlError,
    delete_source_bundle,
    fetch_source_bundle,
    get_source_bundle,
    list_configured_secret_names,
    list_source_bundles,
    resolve_api_key,
    save_local_secret,
    save_source_bundle,
    validate_public_url,
)


def _public_resolver(hostname: str) -> list[str]:
    if hostname in {"example.org", "api.openalex.org", "api.govinfo.gov"}:
        return ["93.184.216.34"]
    if hostname == "internal.local":
        return ["10.0.0.5"]
    if hostname == "metadata.google.internal":
        return ["169.254.169.254"]
    return ["127.0.0.1"]


def test_builtin_source_bundles_are_present(tmp_path: Path) -> None:
    bundles = list_source_bundles(config_root=tmp_path)
    ids = {b.id for b in bundles}
    assert {
        "municipal-ai-governance",
        "us-federal-hearings",
        "open-literature-starter",
    }.issubset(ids)
    assert all(b.builtin for b in bundles)


def test_custom_bundle_crud_and_builtin_protection(tmp_path: Path) -> None:
    custom = SourceBundle(
        id="city-housing-pack",
        name="City Housing Pack",
        description="Custom public links for local housing hearings.",
        sources=[
            SourceItem(
                type=SourceType.DIRECT_URL,
                label="Housing Hearing Notes",
                url="https://example.org/housing.md",
            )
        ],
    )
    saved = save_source_bundle(custom, config_root=tmp_path)
    assert saved.builtin is False

    loaded = get_source_bundle("city-housing-pack", config_root=tmp_path)
    assert loaded is not None
    assert loaded.name == "City Housing Pack"
    assert len(loaded.sources) == 1

    all_ids = [b.id for b in list_source_bundles(config_root=tmp_path)]
    assert "city-housing-pack" in all_ids

    with pytest.raises(ValueError, match="built-in"):
        delete_source_bundle("open-literature-starter", config_root=tmp_path)

    assert delete_source_bundle("city-housing-pack", config_root=tmp_path)
    assert get_source_bundle("city-housing-pack", config_root=tmp_path) is None


def test_local_secret_storage_and_env_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GOVINFO_API_KEY", raising=False)
    save_local_secret(
        "GOVINFO_API_KEY", "secret-local-123", config_root=tmp_path
    )
    assert "GOVINFO_API_KEY" in list_configured_secret_names(
        config_root=tmp_path
    )
    assert (
        resolve_api_key("GOVINFO_API_KEY", config_root=tmp_path)
        == "secret-local-123"
    )

    monkeypatch.setenv("GOVINFO_API_KEY", "secret-env-999")
    assert (
        resolve_api_key("GOVINFO_API_KEY", config_root=tmp_path)
        == "secret-env-999"
    )

    save_local_secret("GOVINFO_API_KEY", "", config_root=tmp_path)
    monkeypatch.delenv("GOVINFO_API_KEY", raising=False)
    assert resolve_api_key("GOVINFO_API_KEY", config_root=tmp_path) is None


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.org/file.txt",
        "http://127.0.0.1:8765/api/health",
        "http://localhost/secret",
        "http://internal.local/admin",
        "http://metadata.google.internal/latest",
        "http://[::1]/secret",
    ],
)
def test_validate_public_url_blocks_ssrf(bad_url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        validate_public_url(bad_url, dns_resolver=_public_resolver)


def test_validate_public_url_allows_public_https() -> None:
    parsed = validate_public_url(
        "https://example.org/hearing.pdf", dns_resolver=_public_resolver
    )
    assert parsed == "https://example.org/hearing.pdf"


def test_fetch_direct_url_writes_readonly_files_and_manifest(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    config_root = tmp_path / "cfg"

    bundle = SourceBundle(
        id="custom-direct",
        name="Direct Test",
        sources=[
            SourceItem(
                type=SourceType.DIRECT_URL,
                label="Hearing Transcript",
                url="https://example.org/hearing.txt",
            ),
            SourceItem(
                type=SourceType.DIRECT_URL,
                label="Hearing Transcript",
                url="https://example.org/hearing-2.txt",
            ),
        ],
    )

    def fake_fetcher(
        url: str,
        headers: dict[str, str],
        max_bytes: int,
    ) -> FetchResponse:
        del headers, max_bytes
        return FetchResponse(
            url=url,
            content=f"Transcript body from {url}".encode("utf-8"),
            content_type="text/plain; charset=utf-8",
        )

    result = fetch_source_bundle(
        bundle,
        workspace=workspace,
        config_root=config_root,
        fetcher=fake_fetcher,
        dns_resolver=_public_resolver,
    )

    study_dir = Path(result.target_directory)
    assert study_dir.exists()
    assert study_dir.parent == workspace / "studies"
    assert len(result.files) == 2
    assert result.files[0].filename != result.files[1].filename

    for entry in result.files:
        fpath = study_dir / entry.filename
        assert fpath.exists()
        assert len(entry.sha256) == 64
        mode = stat.S_IMODE(fpath.stat().st_mode)
        assert (mode & stat.S_IWUSR) == 0

    manifest_path = study_dir / "source_manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["bundle_id"] == "custom-direct"
    assert len(manifest["files"]) == 2

    # Clean up read-only permissions so pytest tmp_path teardown succeeds on Win
    for entry in result.files:
        os.chmod(study_dir / entry.filename, stat.S_IWRITE | stat.S_IREAD)


def test_fetch_openalex_govinfo_and_custom_json_without_secret_leak(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    config_root = tmp_path / "cfg"
    save_local_secret(
        "GOVINFO_API_KEY", "SUPER_SECRET_KEY", config_root=config_root
    )

    bundle = SourceBundle(
        id="multi-adapter",
        name="Multi Adapter Pack",
        sources=[
            SourceItem(
                type=SourceType.OPENALEX,
                label="AI Governance Papers",
                query="municipal ai governance",
                max_items=1,
            ),
            SourceItem(
                type=SourceType.GOVINFO,
                label="Senate AI Hearing",
                query="artificial intelligence oversight",
                api_key_env="GOVINFO_API_KEY",
                max_items=1,
            ),
            SourceItem(
                type=SourceType.CUSTOM_JSON,
                label="City API Feed",
                url="https://example.org/council.json",
                api_key_env="GOVINFO_API_KEY",
            ),
        ],
    )

    seen_headers: list[dict[str, str]] = []

    def fake_fetcher(
        url: str,
        headers: dict[str, str],
        max_bytes: int,
        body: bytes | None = None,
    ) -> FetchResponse:
        del max_bytes, body
        seen_headers.append(dict(headers))
        if "api.openalex.org" in url:
            payload: dict[str, Any] = {
                "results": [
                    {
                        "id": "https://openalex.org/W123",
                        "title": "Public Audits of Municipal AI",
                        "publication_year": 2025,
                        "abstract_inverted_index": {
                            "Transparent": [0],
                            "audits": [1],
                            "improve": [2],
                            "trust.": [3],
                        },
                    }
                ]
            }
            return FetchResponse(
                url=url,
                content=json.dumps(payload).encode("utf-8"),
                content_type="application/json",
            )
        if "api.govinfo.gov" in url:
            payload = {
                "results": [
                    {
                        "packageId": "CHRG-118shrg123",
                        "title": "Artificial Intelligence Oversight Hearing",
                        "dateIssued": "2025-04-10",
                    }
                ]
            }
            return FetchResponse(
                url=url,
                content=json.dumps(payload).encode("utf-8"),
                content_type="application/json",
            )
        return FetchResponse(
            url=url,
            content=json.dumps({"items": [{"title": "Council Vote"}]}).encode(
                "utf-8"
            ),
            content_type="application/json",
        )

    result = fetch_source_bundle(
        bundle,
        workspace=workspace,
        config_root=config_root,
        fetcher=fake_fetcher,
        dns_resolver=_public_resolver,
    )

    study_dir = Path(result.target_directory)
    assert len(result.files) == 3
    manifest_raw = (study_dir / "source_manifest.json").read_text(
        encoding="utf-8"
    )
    assert "SUPER_SECRET_KEY" not in manifest_raw
    assert any(
        h.get("Authorization") == "Bearer SUPER_SECRET_KEY"
        for h in seen_headers
    )

    oa_text = (study_dir / result.files[0].filename).read_text(encoding="utf-8")
    assert "Public Audits of Municipal AI" in oa_text
    assert "Transparent audits improve trust." in oa_text

    for entry in result.files:
        os.chmod(study_dir / entry.filename, stat.S_IWRITE | stat.S_IREAD)


# --- GovInfo hearings adapter -------------------------------------------


def _govinfo_bundle(query: str, max_items: int = 1) -> SourceBundle:
    return SourceBundle(
        id="govinfo-only",
        name="GovInfo Only",
        sources=[
            SourceItem(
                type=SourceType.GOVINFO,
                label="Hearings",
                query=query,
                api_key_env="GOVINFO_API_KEY",
                max_items=max_items,
            )
        ],
    )


def _govinfo_search(
    results: list[dict[str, str]], calls: list[dict[str, Any]]
) -> Any:
    """Fake GovInfo /search: like the real API, POST with offsetMark only."""

    def fetch(
        url: str,
        headers: dict[str, str],
        max_bytes: int,
        body: bytes | None = None,
    ) -> FetchResponse:
        del max_bytes
        calls.append({"url": url, "headers": dict(headers), "body": body})
        request = json.loads(body) if body else {}
        if not url.endswith("/search") or "offsetMark" not in request:
            raise RuntimeError("HTTP Error 400: Bad Request")
        return FetchResponse(
            url=url,
            content=json.dumps({"results": results}).encode("utf-8"),
            content_type="application/json",
        )

    return fetch


def _fetch_govinfo_bundle(
    tmp_path: Path, query: str, max_items: int, fetcher: Any
) -> Any:
    config_root = tmp_path / "cfg"
    save_local_secret("GOVINFO_API_KEY", "KEY-123", config_root=config_root)
    return fetch_source_bundle(
        _govinfo_bundle(query, max_items=max_items),
        workspace=tmp_path,
        config_root=config_root,
        fetcher=fetcher,
        dns_resolver=_public_resolver,
    )


def test_govinfo_searches_hearings_by_post_with_the_key_in_a_header(
    tmp_path: Path,
) -> None:
    calls: list[dict[str, Any]] = []
    hit = {"packageId": "CHRG-1", "title": "AI in Government"}
    result = _fetch_govinfo_bundle(
        tmp_path, "artificial intelligence", 3, _govinfo_search([hit], calls)
    )
    assert result.errors == []
    (call,) = calls
    assert call["url"] == "https://api.govinfo.gov/search"
    assert call["headers"]["X-Api-Key"] == "KEY-123"
    assert "KEY-123" not in call["url"]
    request = json.loads(call["body"])
    assert request["offsetMark"] == "*"
    assert request["pageSize"] == 3
    assert "collection:(CHRG)" in request["query"]
    assert "artificial intelligence" in request["query"]


def test_govinfo_writes_search_results_in_order_up_to_max_items(
    tmp_path: Path,
) -> None:
    results = [
        {"packageId": "CHRG-1", "title": "AI in Government",
         "dateIssued": "2024-05-01"},
        {"packageId": "CHRG-2", "title": "AI and Human Rights",
         "dateIssued": "2024-06-01"},
        {"packageId": "CHRG-3", "title": "AI Cyber Capabilities",
         "dateIssued": "2025-02-01"},
    ]
    result = _fetch_govinfo_bundle(
        tmp_path, "artificial intelligence", 2, _govinfo_search(results, [])
    )
    assert result.errors == []
    written = [
        (Path(result.target_directory) / f.filename).read_text(
            encoding="utf-8"
        )
        for f in result.files
    ]
    assert len(written) == 2
    assert written[0].startswith("# AI in Government")
    assert written[1].startswith("# AI and Human Rights")
    assert [f.url for f in result.files] == [
        "https://www.govinfo.gov/app/details/CHRG-1",
        "https://www.govinfo.gov/app/details/CHRG-2",
    ]


def test_govinfo_with_no_search_results_reports_why_instead_of_silence(
    tmp_path: Path,
) -> None:
    result = _fetch_govinfo_bundle(
        tmp_path, "artificial intelligence", 1, _govinfo_search([], [])
    )
    assert result.files == []
    assert len(result.errors) == 1
    assert "artificial intelligence" in result.errors[0]


# --- Default fetcher: POST support -------------------------------------


class _FakeResponse:
    def __init__(self, content: bytes) -> None:
        self._chunks = [content, b""]
        self.headers = {"Content-Type": "application/json"}

    def read(self, size: int) -> bytes:
        del size
        return self._chunks.pop(0)

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class _FakeOpener:
    """Records requests; optionally answers the first one with a redirect."""

    def __init__(self, redirect_to: str | None = None) -> None:
        self.requests: list[urllib.request.Request] = []
        self.redirect_to = redirect_to

    def open(self, req: urllib.request.Request, timeout: float) -> Any:
        del timeout
        self.requests.append(req)
        if self.redirect_to and len(self.requests) == 1:
            raise urllib.error.HTTPError(
                req.full_url,
                302,
                "Found",
                {"Location": self.redirect_to},  # type: ignore[arg-type]
                None,
            )
        return _FakeResponse(b'{"ok": true}')


def _install_opener(
    monkeypatch: pytest.MonkeyPatch, opener: _FakeOpener
) -> None:
    monkeypatch.setattr(
        sources.urllib.request, "build_opener", lambda *a: opener
    )


def test_default_fetcher_sends_a_post_body_when_given_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = _FakeOpener()
    _install_opener(monkeypatch, opener)
    resp = sources._default_http_fetcher(
        "https://api.govinfo.gov/search",
        {"X-Api-Key": "k"},
        1024,
        _public_resolver,
        body=b'{"query": "x"}',
    )
    assert resp.content == b'{"ok": true}'
    (req,) = opener.requests
    assert req.get_method() == "POST"
    assert req.data == b'{"query": "x"}'


def test_default_fetcher_never_follows_a_redirect_for_post(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A followed POST would resend the body and API key to another host.
    opener = _FakeOpener(redirect_to="https://example.org/elsewhere")
    _install_opener(monkeypatch, opener)
    with pytest.raises(UnsafeUrlError):
        sources._default_http_fetcher(
            "https://api.govinfo.gov/search",
            {"X-Api-Key": "k"},
            1024,
            _public_resolver,
            body=b"{}",
        )
    assert len(opener.requests) == 1


def test_default_fetcher_post_still_blocks_private_hosts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opener = _FakeOpener()
    _install_opener(monkeypatch, opener)
    with pytest.raises(UnsafeUrlError):
        sources._default_http_fetcher(
            "https://internal.local/search",
            {},
            1024,
            _public_resolver,
            body=b"{}",
        )
    assert opener.requests == []
