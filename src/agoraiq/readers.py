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
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

FIRECRAWL_CLOUD_BASE = "https://api.firecrawl.dev"
JINA_READER_URL = "https://r.jina.ai/"

# Local secret / environment names, resolved by agoraiq.sources.
KEY_NAMES = {"firecrawl": "FIRECRAWL_API_KEY", "jina": "JINA_API_KEY"}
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


_BUILDERS: dict[
    str, Callable[[str, str | None, str | None], ReaderRequest]
] = {
    "firecrawl": firecrawl_request,
    "jina": lambda target, key, _base: jina_request(target, key),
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
