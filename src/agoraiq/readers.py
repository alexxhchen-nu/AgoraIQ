"""Opt-in third-party web readers for Direct URL sources.

This module only builds provider requests and parses their replies. It never
opens a connection: `agoraiq.sources` validates the target URL, resolves keys
and sends the request through its guarded fetcher.

Design: docs/designs/2026-12-05-reader-providers.md. API contracts verified
2026-12-05:

- Firecrawl: POST {base}/v2/scrape {"url", "formats": ["markdown"]}; content
  at data.markdown. Send Authorization only with a key (an empty token is a
  401).
- Jina Reader: POST https://r.jina.ai/ {"url"}; Accept: application/json,
  X-Return-Format: markdown, DNT: 1 (do not cache or track); content at
  data.content.

Verified 2026-12-06:

- TinyFish Fetch: POST https://api.fetch.tinyfish.ai
  {"urls": [url], "format": "markdown"}; X-API-Key is required;
  content at results[0].text, per-URL failures in errors[] with a 200.
- Keenable: POST https://api.keenable.ai/v1/fetch with X-API-Key, or
  keyless POST /v1/fetch/public with X-Keenable-Title; body
  {"urls": [url]}; results[0] holds content, or error.message with a
  200. Content is capped (default 50,000 chars) and flagged truncated.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

FIRECRAWL_CLOUD_BASE = "https://api.firecrawl.dev"
JINA_READER_URL = "https://r.jina.ai/"
TINYFISH_FETCH_URL = "https://api.fetch.tinyfish.ai"
KEENABLE_FETCH_URL = "https://api.keenable.ai/v1/fetch"
KEENABLE_APP_TITLE = "AgoraIQ"

# Local secret / environment names, resolved by agoraiq.sources.
KEY_NAMES = {
    "firecrawl": "FIRECRAWL_API_KEY",
    "jina": "JINA_API_KEY",
    "tinyfish": "TINYFISH_API_KEY",
    "keenable": "KEENABLE_API_KEY",
}
FIRECRAWL_BASE_URL_NAME = "FIRECRAWL_BASE_URL"
# Readers that accept a self-hosted base URL from local config.
BASE_URL_NAMES = {"firecrawl": FIRECRAWL_BASE_URL_NAME}


@dataclass(frozen=True)
class ReaderRequest:
    """One provider call: where to POST, what to send, how to read it."""

    url: str
    headers: dict[str, str]
    body: bytes
    parse: Callable[[bytes], str]


def _auth(api_key: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


def _content_at(reply: bytes, field: str, provider: str) -> str:
    data: Any = json.loads(reply.decode("utf-8"))
    inner = data.get("data") if isinstance(data, dict) else None
    text = inner.get(field) if isinstance(inner, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{provider} returned no page content.")
    return text


def firecrawl_request(
    target_url: str, api_key: str | None, base_url: str | None = None
) -> ReaderRequest:
    base = (base_url or FIRECRAWL_CLOUD_BASE).rstrip("/")
    return ReaderRequest(
        url=f"{base}/v2/scrape",
        headers={"Content-Type": "application/json", **_auth(api_key)},
        body=json.dumps(
            {"url": target_url, "formats": ["markdown"]}
        ).encode("utf-8"),
        parse=lambda reply: _content_at(reply, "markdown", "Firecrawl"),
    )


def jina_request(target_url: str, api_key: str | None) -> ReaderRequest:
    return ReaderRequest(
        url=JINA_READER_URL,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Return-Format": "markdown",
            "DNT": "1",
            **_auth(api_key),
        },
        body=json.dumps({"url": target_url}).encode("utf-8"),
        parse=lambda reply: _content_at(reply, "content", "Jina Reader"),
    )


def _reason(value: Any) -> str:
    """Provider error text, made printable and bounded for the UI."""
    return str(value or "unknown error")[:200]


def _first_result(reply: bytes, provider: str) -> dict[str, Any]:
    """The single page entry of a batch reply (TinyFish, Keenable)."""
    data: Any = json.loads(reply.decode("utf-8"))
    results = data.get("results") if isinstance(data, dict) else None
    if isinstance(results, list) and results:
        first = results[0]
        if isinstance(first, dict):
            return first
    errors = data.get("errors") if isinstance(data, dict) else None
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        reason = errors[0].get("error") or errors[0].get("message")
        raise ValueError(
            f"{provider} could not read the page: {_reason(reason)}"
        )
    raise ValueError(f"{provider} returned no page content.")


def _page_text(text: Any, provider: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{provider} returned no page content.")
    return text


def _parse_tinyfish(reply: bytes) -> str:
    page = _first_result(reply, "TinyFish")
    return _page_text(page.get("text"), "TinyFish")


def _parse_keenable(reply: bytes) -> str:
    page = _first_result(reply, "Keenable")
    error = page.get("error")
    if error:
        reason = error.get("message") if isinstance(error, dict) else error
        raise ValueError(
            f"Keenable could not read the page: {_reason(reason)}"
        )
    if page.get("truncated"):
        # A partial transcript must not be stored as if it were whole.
        raise ValueError(
            "Keenable cut off the page at its size limit; use another "
            "reader for this page."
        )
    return _page_text(page.get("content"), "Keenable")


def tinyfish_request(target_url: str, api_key: str | None) -> ReaderRequest:
    if not api_key:
        raise ValueError(
            "TinyFish needs an API key. Save TINYFISH_API_KEY in Settings "
            "or the environment."
        )
    return ReaderRequest(
        url=TINYFISH_FETCH_URL,
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        body=json.dumps(
            {"urls": [target_url], "format": "markdown"}
        ).encode("utf-8"),
        parse=_parse_tinyfish,
    )


def keenable_request(target_url: str, api_key: str | None) -> ReaderRequest:
    if api_key:
        url, auth = KEENABLE_FETCH_URL, {"X-API-Key": api_key}
    else:
        url = f"{KEENABLE_FETCH_URL}/public"
        auth = {"X-Keenable-Title": KEENABLE_APP_TITLE}
    return ReaderRequest(
        url=url,
        headers={"Content-Type": "application/json", **auth},
        body=json.dumps({"urls": [target_url]}).encode("utf-8"),
        parse=_parse_keenable,
    )


_BUILDERS: dict[
    str, Callable[[str, str | None, str | None], ReaderRequest]
] = {
    "firecrawl": firecrawl_request,
    "jina": lambda target, key, _base: jina_request(target, key),
    "tinyfish": lambda target, key, _base: tinyfish_request(target, key),
    "keenable": lambda target, key, _base: keenable_request(target, key),
}


def provider_request(
    reader: str,
    target_url: str,
    api_key: str | None,
    base_url: str | None = None,
) -> ReaderRequest:
    """Build the request for ``reader`` (a key of ``KEY_NAMES``)."""
    builder = _BUILDERS.get(reader)
    if builder is None:
        raise ValueError(f"Unknown reader: {reader!r}")
    return builder(target_url, api_key, base_url)
