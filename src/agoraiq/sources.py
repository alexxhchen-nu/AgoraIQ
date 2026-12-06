"""Customizable public source bundles and safe local snapshot fetching."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import socket
import stat
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Callable, Literal, NamedTuple, Protocol

from pydantic import BaseModel, Field, field_validator, model_validator

from agoraiq import readers  # leaf module: builds provider requests only

MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MB per fetched file
MAX_FILES_PER_FETCH = 20
DEFAULT_TIMEOUT_SECONDS = 15
MAX_REDIRECTS = 5

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")
_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")

_UNSAFE_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
)


class UnsafeUrlError(ValueError):
    """Raised when a URL fails scheme, host, or SSRF IP validation."""


class SourceType(StrEnum):
    """Supported external source adapter types."""

    DIRECT_URL = "direct_url"
    OPENALEX = "openalex"
    GOVINFO = "govinfo"
    CUSTOM_JSON = "custom_json"


class SourceItem(BaseModel):
    """Single source entry inside a reusable SourceBundle template."""

    type: SourceType = SourceType.DIRECT_URL
    label: str = Field(min_length=1, max_length=120)
    url: str | None = None
    query: str | None = None
    api_key_env: str | None = None
    max_items: int = Field(default=3, ge=1, le=MAX_FILES_PER_FETCH)
    # "local" keeps everything on this machine; a provider sends the URL
    # (and receives the page) through that third-party service.
    reader: Literal["local", "firecrawl", "jina", "tinyfish", "keenable"] = (
        "local"
    )

    @model_validator(mode="after")
    def _reader_needs_direct_url(self) -> SourceItem:
        if self.reader != "local" and self.type != SourceType.DIRECT_URL:
            raise ValueError("reader is only supported for direct_url sources.")
        return self

    @field_validator("api_key_env", mode="before")
    @classmethod
    def _validate_env_name(cls, value: Any) -> str | None:
        if value is None or str(value).strip() == "":
            return None
        cleaned = str(value).strip()
        if not _ENV_NAME_RE.match(cleaned):
            raise ValueError(
                "api_key_env must be an uppercase env var name (e.g. "
                "GOVINFO_API_KEY)."
            )
        return cleaned


class SourceBundle(BaseModel):
    """Reusable customizable template of public research sources."""

    id: str
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    builtin: bool = False
    sources: list[SourceItem] = Field(default_factory=list)

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, value: Any) -> str:
        slug = str(value).strip().lower()
        if not _SLUG_RE.match(slug):
            raise ValueError(
                "Bundle id must use lowercase letters, digits, '-' or '_'."
            )
        return slug


class FetchedFileRecord(BaseModel):
    """Provenance record for a single snapshot-fetched file."""

    filename: str
    adapter: SourceType
    label: str
    url: str
    content_type: str
    bytes: int = Field(ge=0)
    sha256: str
    fetched_at: str
    # Which reader produced the text, and the provider host if not local.
    reader: str = "local"
    reader_host: str | None = None


class BundleFetchResult(BaseModel):
    """Result returned after snapshot-fetching a source bundle."""

    bundle_id: str
    bundle_name: str
    target_directory: str
    manifest_path: str
    files: list[FetchedFileRecord] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class FetchResponse:
    """Normalized HTTP response returned by a fetcher callable."""

    url: str
    content: bytes
    content_type: str = "application/octet-stream"


DnsResolver = Callable[[str], list[str]]
class HttpFetcher(Protocol):
    """GET ``url``, or POST ``body`` when given; returns a bounded response."""

    def __call__(
        self,
        url: str,
        headers: dict[str, str],
        max_bytes: int,
        body: bytes | None = None,
    ) -> FetchResponse: ...


def default_config_root() -> Path:
    """Return default per-user AgoraIQ local config directory."""
    return Path.home() / ".agoraiq"


def _bundles_dir(config_root: Path | None) -> Path:
    root = config_root or default_config_root()
    return root / "source_bundles"


def _secrets_file(config_root: Path | None) -> Path:
    root = config_root or default_config_root()
    return root / "secrets.local.json"


def builtin_source_bundles() -> list[SourceBundle]:
    """Return the three built-in default CSS source bundle templates."""
    return [
        SourceBundle(
            id="municipal-ai-governance",
            name="Municipal AI Governance Starter",
            description=(
                "Zero-key starter pairing OpenAlex municipal AI governance "
                "literature with customizable public hearing URLs."
            ),
            builtin=True,
            sources=[
                SourceItem(
                    type=SourceType.OPENALEX,
                    label="Municipal AI Oversight Literature",
                    query="municipal artificial intelligence algorithmic audit",
                    max_items=3,
                )
            ],
        ),
        SourceBundle(
            id="us-federal-hearings",
            name="US Federal Hearings (GovInfo)",
            description=(
                "Congressional hearing summaries via GovInfo API. Works with "
                "DEMO_KEY or your own free GOVINFO_API_KEY."
            ),
            builtin=True,
            sources=[
                SourceItem(
                    type=SourceType.GOVINFO,
                    label="Congressional AI & Tech Hearings",
                    query="artificial intelligence governance",
                    api_key_env="GOVINFO_API_KEY",
                    max_items=3,
                )
            ],
        ),
        SourceBundle(
            id="open-literature-starter",
            name="OpenAlex Literature Starter",
            description=(
                "Zero-key open scholarly works bundle for codebook "
                "background and framing references."
            ),
            builtin=True,
            sources=[
                SourceItem(
                    type=SourceType.OPENALEX,
                    label="Deliberative Democracy & Polarization",
                    query="deliberative democracy polarization framing",
                    max_items=3,
                )
            ],
        ),
    ]


def _builtin_ids() -> set[str]:
    return {b.id for b in builtin_source_bundles()}


def list_source_bundles(
    config_root: Path | None = None,
) -> list[SourceBundle]:
    """List built-in templates plus user-defined custom bundles."""
    bundles = list(builtin_source_bundles())
    bdir = _bundles_dir(config_root)
    if bdir.exists():
        for path in sorted(bdir.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                bundle = SourceBundle.model_validate(raw)
                bundle.builtin = False
                bundles.append(bundle)
            except (OSError, ValueError):
                continue
    return bundles


def get_source_bundle(
    bundle_id: str, config_root: Path | None = None
) -> SourceBundle | None:
    """Return a bundle by id, checking custom bundles then built-ins."""
    for bundle in list_source_bundles(config_root=config_root):
        if bundle.id == bundle_id:
            return bundle
    return None


def save_source_bundle(
    bundle: SourceBundle, config_root: Path | None = None
) -> SourceBundle:
    """Save a custom user-defined bundle JSON under config_root."""
    if bundle.id in _builtin_ids():
        raise ValueError(
            f"Cannot overwrite built-in bundle '{bundle.id}'. "
            "Clone it with a new id instead."
        )
    bdir = _bundles_dir(config_root)
    bdir.mkdir(parents=True, exist_ok=True)
    to_save = bundle.model_copy(update={"builtin": False})
    target = bdir / f"{to_save.id}.json"
    target.write_text(
        json.dumps(to_save.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )
    return to_save


def delete_source_bundle(
    bundle_id: str, config_root: Path | None = None
) -> bool:
    """Delete a custom bundle by id (refuses built-in bundles)."""
    if bundle_id in _builtin_ids():
        raise ValueError(f"Cannot delete built-in bundle '{bundle_id}'.")
    target = _bundles_dir(config_root) / f"{bundle_id}.json"
    if not target.exists():
        return False
    target.unlink()
    return True


def _read_local_secrets(config_root: Path | None) -> dict[str, str]:
    spath = _secrets_file(config_root)
    if not spath.exists():
        return {}
    try:
        raw = json.loads(spath.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        str(k): str(v)
        for k, v in raw.items()
        if isinstance(k, str) and isinstance(v, str) and v.strip()
    }


def save_local_secret(
    env_name: str, secret_value: str, config_root: Path | None = None
) -> bool:
    """Store or clear a named local API key in secrets.local.json."""
    name = env_name.strip()
    if not _ENV_NAME_RE.match(name):
        raise ValueError("Invalid API key env name.")
    secrets = _read_local_secrets(config_root)
    cleaned = secret_value.strip()
    if cleaned:
        secrets[name] = cleaned
    else:
        secrets.pop(name, None)
    spath = _secrets_file(config_root)
    spath.parent.mkdir(parents=True, exist_ok=True)
    spath.write_text(json.dumps(secrets, indent=2), encoding="utf-8")
    try:
        os.chmod(spath, 0o600)
    except OSError:
        pass
    return bool(cleaned)


def list_configured_secret_names(
    config_root: Path | None = None,
) -> list[str]:
    """Return sorted names of configured local or env API keys (no values)."""
    names = set(_read_local_secrets(config_root).keys())
    for known in (
        "GOVINFO_API_KEY",
        "OPENALEX_API_KEY",
        "REGULATIONS_API_KEY",
        *readers.KEY_NAMES.values(),
    ):
        if os.environ.get(known, "").strip():
            names.add(known)
    return sorted(names)


def resolve_api_key(
    env_name: str | None, config_root: Path | None = None
) -> str | None:
    """Resolve an API key from process env first, then local secrets file."""
    if not env_name:
        return None
    env_val = os.environ.get(env_name, "").strip()
    if env_val:
        return env_val
    return _read_local_secrets(config_root).get(env_name)


def _default_dns_resolver(hostname: str) -> list[str]:
    infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    return list({str(info[4][0]) for info in infos})


def _is_unsafe_ip(ip_str: str) -> bool:
    ip_obj = ipaddress.ip_address(ip_str)
    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
        return True
    return any(ip_obj in net for net in _UNSAFE_NETWORKS)


def resolve_local_setting(
    name: str, config_root: Path | None = None
) -> str | None:
    """A local configuration value (not a secret), same lookup as keys.

    Environment first, then ``~/.agoraiq/secrets.local.json``. Used for
    machine-local settings such as ``FIRECRAWL_BASE_URL``, which must
    never come from a bundle.
    """
    return resolve_api_key(name, config_root=config_root)


def validate_public_url(
    url: str, dns_resolver: DnsResolver = _default_dns_resolver
) -> str:
    """Validate that a URL is public HTTP/HTTPS and resolves to public IPs."""
    cleaned = url.strip()
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeUrlError(f"Unsupported URL scheme: {parsed.scheme!r}")
    host = (parsed.hostname or "").strip().lower()
    if not host or host == "localhost" or host.endswith(".local"):
        raise UnsafeUrlError(f"Blocked internal hostname: {host!r}")
    try:
        ips = dns_resolver(host)
    except OSError as exc:
        raise UnsafeUrlError(f"DNS resolution failed for {host!r}") from exc
    if not ips:
        raise UnsafeUrlError(f"No IP addresses resolved for {host!r}")
    for ip_str in ips:
        if _is_unsafe_ip(ip_str):
            raise UnsafeUrlError(
                f"Blocked private or reserved IP address for {host!r}."
            )
    return cleaned


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        del req, fp, code, msg, headers, newurl
        return None


_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class _Origin(NamedTuple):
    scheme: str
    host: str
    port: int


def _origin(url: str) -> _Origin | None:
    """(scheme, host, port) of an http(s) URL, else None.

    A malformed port ("localhost:3002.evil.com") is not an origin, so it can
    never match the trusted one and falls through to the normal checks.
    """
    parts = urllib.parse.urlsplit(url.strip())
    try:
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return None
    port = port or (443 if parts.scheme == "https" else 80)
    return _Origin(parts.scheme, parts.hostname.lower(), port)


def _trusted_local_origin(base: str | None) -> _Origin | None:
    """The one loopback origin a self-hosted service may use, if any."""
    origin = _origin(base) if base else None
    if origin is None or origin.host not in _LOOPBACK_HOSTS:
        return None
    return origin


def _default_http_fetcher(
    url: str,
    headers: dict[str, str],
    max_bytes: int,
    dns_resolver: DnsResolver = _default_dns_resolver,
    *,
    body: bytes | None = None,
    trusted_local_base: str | None = None,
) -> FetchResponse:
    """GET ``url`` (or POST ``body``) with public-IP checks and a size cap.

    GET follows up to MAX_REDIRECTS redirects, re-validating each hop. POST
    never follows a redirect: that would resend the body and any API key
    header to a host the caller did not choose.
    """
    opener = urllib.request.build_opener(_NoRedirectHandler())
    trusted = _trusted_local_origin(trusted_local_base)
    current = url
    for hop in range(MAX_REDIRECTS + 1):
        # Only the first request may use the exact locally configured
        # loopback origin (a self-hosted reader); a redirect hop never does.
        if hop > 0 or trusted is None or _origin(current) != trusted:
            validate_public_url(current, dns_resolver=dns_resolver)
        req = urllib.request.Request(
            current,
            data=body,
            method="POST" if body is not None else "GET",
            headers={
                "User-Agent": "AgoraIQ/0.6.1 (local-research-lab)",
                **headers,
            },
        )
        try:
            with opener.open(req, timeout=DEFAULT_TIMEOUT_SECONDS) as resp:
                return _read_bounded_response(resp, current, max_bytes)
        except urllib.error.HTTPError as exc:
            if exc.code in {301, 302, 303, 307, 308}:
                if body is not None:
                    raise UnsafeUrlError(
                        "Refusing to follow a redirect for a POST request."
                    ) from exc
                loc = exc.headers.get("Location")
                if not loc:
                    raise
                current = urllib.parse.urljoin(current, loc)
                continue
            raise
    raise UnsafeUrlError("Too many redirects while fetching URL.")


def _read_bounded_response(
    resp: Any, url: str, max_bytes: int
) -> FetchResponse:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = resp.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(
                f"Remote file exceeds {max_bytes // (1024 * 1024)} MB cap."
            )
        chunks.append(chunk)
    ctype = resp.headers.get("Content-Type", "application/octet-stream")
    return FetchResponse(url=url, content=b"".join(chunks), content_type=ctype)


def _reconstruct_openalex_abstract(inv_index: Any) -> str:
    if not isinstance(inv_index, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inv_index.items():
        if isinstance(idxs, list):
            for pos in idxs:
                if isinstance(pos, int):
                    positions.append((pos, str(word)))
    positions.sort(key=lambda pair: pair[0])
    return " ".join(word for _, word in positions)


def _guess_extension(url: str, content_type: str) -> str:
    ctype = content_type.lower()
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        return ".pdf"
    if "html" in ctype or url.lower().endswith((".html", ".htm")):
        return ".html"
    if "json" in ctype or url.lower().endswith(".json"):
        return ".json"
    if "csv" in ctype or url.lower().endswith(".csv"):
        return ".csv"
    if "markdown" in ctype or url.lower().endswith(".md"):
        return ".md"
    return ".txt"


def _safe_filename(base: str, ext: str, study_dir: Path) -> Path:
    stem = _SAFE_NAME_RE.sub("_", base.strip()).strip("._") or "document"
    stem = stem[:64]
    candidate = study_dir / f"{stem}{ext}"
    counter = 1
    while candidate.exists():
        candidate = study_dir / f"{stem}_{counter}{ext}"
        counter += 1
    return candidate


def _write_readonly_file(
    study_dir: Path,
    base_name: str,
    ext: str,
    content: bytes,
    adapter: SourceType,
    label: str,
    url: str,
    content_type: str,
    *,
    reader: str = "local",
    reader_host: str | None = None,
) -> FetchedFileRecord:
    target = _safe_filename(base_name, ext, study_dir)
    target.write_bytes(content)
    try:
        os.chmod(target, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
    except OSError:
        pass
    return FetchedFileRecord(
        filename=target.name,
        adapter=adapter,
        label=label,
        url=url,
        content_type=content_type,
        bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        fetched_at=datetime.now(timezone.utc).isoformat(),
        reader=reader,
        reader_host=reader_host,
    )


def _fetch_item(
    item: SourceItem,
    study_dir: Path,
    config_root: Path | None,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
    remaining_slots: int,
    *,
    reader_fetch: HttpFetcher | None = None,
) -> list[FetchedFileRecord]:
    api_key = resolve_api_key(item.api_key_env, config_root=config_root)
    limit = min(item.max_items, remaining_slots)
    if item.type == SourceType.DIRECT_URL and item.reader != "local":
        return _fetch_via_reader(
            item, study_dir, config_root, reader_fetch or fetcher, dns_resolver
        )
    if item.type == SourceType.DIRECT_URL:
        return _fetch_direct_url(item, study_dir, fetcher, dns_resolver)
    if item.type == SourceType.OPENALEX:
        return _fetch_openalex(
            item, study_dir, api_key, fetcher, dns_resolver, limit
        )
    if item.type == SourceType.GOVINFO:
        return _fetch_govinfo(
            item, study_dir, api_key, fetcher, dns_resolver, limit
        )
    return _fetch_custom_json(item, study_dir, api_key, fetcher, dns_resolver)


def _validated_direct_url(item: SourceItem, dns_resolver: DnsResolver) -> str:
    """The item's URL, required and checked as public."""
    if not item.url:
        raise ValueError(f"Direct URL source '{item.label}' requires a url.")
    return validate_public_url(item.url, dns_resolver=dns_resolver)


def _fetch_via_reader(
    item: SourceItem,
    study_dir: Path,
    config_root: Path | None,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
) -> list[FetchedFileRecord]:
    """Fetch a Direct URL through an opt-in third-party reader.

    The target is validated as public first, so no internal hostname is ever
    handed to a third party. The provider endpoint is fixed in code; only a
    self-hosted Firecrawl base URL may come from local config, never from a
    bundle.
    """
    target = _validated_direct_url(item, dns_resolver)
    api_key = resolve_api_key(
        readers.KEY_NAMES[item.reader], config_root=config_root
    )
    base_name = readers.BASE_URL_NAMES.get(item.reader)
    base_url = (
        resolve_local_setting(base_name, config_root=config_root)
        if base_name
        else None
    )
    request = readers.provider_request(item.reader, target, api_key, base_url)
    resp = fetcher(
        request.url, request.headers, MAX_FILE_BYTES, body=request.body
    )
    markdown = request.parse(resp.content)
    record = _write_readonly_file(
        study_dir,
        item.label,
        ".md",
        markdown.encode("utf-8"),
        item.type,
        item.label,
        target,
        "text/markdown; charset=utf-8",
        reader=item.reader,
        reader_host=urllib.parse.urlsplit(request.url).hostname,
    )
    return [record]


def _fetch_direct_url(
    item: SourceItem,
    study_dir: Path,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
) -> list[FetchedFileRecord]:
    safe_url = _validated_direct_url(item, dns_resolver)
    resp = fetcher(safe_url, {}, MAX_FILE_BYTES)
    ext = _guess_extension(resp.url, resp.content_type)
    rec = _write_readonly_file(
        study_dir,
        item.label,
        ext,
        resp.content,
        item.type,
        item.label,
        resp.url,
        resp.content_type,
    )
    return [rec]


def _fetch_openalex(
    item: SourceItem,
    study_dir: Path,
    api_key: str | None,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
    limit: int,
) -> list[FetchedFileRecord]:
    query = (item.query or item.label).strip()
    params = urllib.parse.urlencode(
        {"search": query, "per-page": str(limit)}
    )
    url = f"https://api.openalex.org/works?{params}"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    validate_public_url(url, dns_resolver=dns_resolver)
    resp = fetcher(url, headers, MAX_FILE_BYTES)
    data = json.loads(resp.content.decode("utf-8"))
    records: list[FetchedFileRecord] = []
    for idx, work in enumerate(data.get("results", [])[:limit], start=1):
        title = str(work.get("title") or f"OpenAlex Work {idx}")
        year = work.get("publication_year", "")
        work_id = str(work.get("id") or url)
        abstract = _reconstruct_openalex_abstract(
            work.get("abstract_inverted_index")
        )
        md = (
            f"# {title}\n\n"
            f"- Source: OpenAlex ({work_id})\n"
            f"- Year: {year}\n\n"
            f"{abstract or 'No abstract text available.'}\n"
        )
        records.append(
            _write_readonly_file(
                study_dir,
                f"openalex_{idx}_{title[:32]}",
                ".md",
                md.encode("utf-8"),
                item.type,
                item.label,
                work_id,
                "text/markdown; charset=utf-8",
            )
        )
    return records


GOVINFO_SEARCH_URL = "https://api.govinfo.gov/search"


def default_fetcher(
    dns_resolver: DnsResolver = _default_dns_resolver,
    *,
    trusted_local_base: str | None = None,
) -> HttpFetcher:
    """The guarded network fetcher (public-IP checks, size cap, POST rule).

    ``trusted_local_base`` lets exactly one loopback origin (a self-hosted
    reader set in local config) through; it must never come from a bundle.
    """
    return lambda u, h, m, body=None: _default_http_fetcher(
        u,
        h,
        m,
        dns_resolver,
        body=body,
        trusted_local_base=trusted_local_base,
    )


def search_hearings(
    query: str,
    *,
    limit: int,
    api_key: str | None = None,
    fetcher: HttpFetcher | None = None,
    dns_resolver: DnsResolver = _default_dns_resolver,
) -> list[dict[str, Any]]:
    """Search congressional hearings (CHRG) by topic, most relevant first.

    Returns GovInfo search results (``packageId``, ``title``, ...).
    Raises ValueError when nothing matches.
    """
    # The key travels only in a header; the request body names no secret.
    headers = {
        "X-Api-Key": api_key or "DEMO_KEY",
        "Content-Type": "application/json",
    }
    request = {
        "query": f"collection:(CHRG) AND ({query})",
        "pageSize": limit,
        "offsetMark": "*",
        "sorts": [{"field": "relevancy", "sortOrder": "DESC"}],
    }
    validate_public_url(GOVINFO_SEARCH_URL, dns_resolver=dns_resolver)
    fetch = fetcher or default_fetcher(dns_resolver)
    resp = fetch(
        GOVINFO_SEARCH_URL,
        headers,
        MAX_FILE_BYTES,
        body=json.dumps(request).encode("utf-8"),
    )
    data = json.loads(resp.content.decode("utf-8"))
    results = list(data.get("results", []))[:limit]
    if not results:
        raise ValueError(f"GovInfo found no hearings for '{query}'.")
    return results


def _fetch_govinfo(
    item: SourceItem,
    study_dir: Path,
    api_key: str | None,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
    limit: int,
) -> list[FetchedFileRecord]:
    """Write the top GovInfo hearing search results as markdown stubs."""
    query = (item.query or item.label).strip()
    results = search_hearings(
        query,
        limit=limit,
        api_key=api_key,
        fetcher=fetcher,
        dns_resolver=dns_resolver,
    )
    records: list[FetchedFileRecord] = []
    for idx, pkg in enumerate(results, start=1):
        pkg_id = str(pkg.get("packageId") or f"pkg_{idx}")
        title = str(pkg.get("title") or pkg_id)
        issued = str(pkg.get("dateIssued") or "")
        md = (
            f"# {title}\n\n"
            f"- Source: GovInfo ({pkg_id})\n"
            f"- Date Issued: {issued}\n"
        )
        records.append(
            _write_readonly_file(
                study_dir,
                f"govinfo_{pkg_id}",
                ".md",
                md.encode("utf-8"),
                item.type,
                item.label,
                f"https://www.govinfo.gov/app/details/{pkg_id}",
                "text/markdown; charset=utf-8",
            )
        )
    return records


def _fetch_custom_json(
    item: SourceItem,
    study_dir: Path,
    api_key: str | None,
    fetcher: HttpFetcher,
    dns_resolver: DnsResolver,
) -> list[FetchedFileRecord]:
    if not item.url:
        raise ValueError(f"Custom JSON source '{item.label}' requires a url.")
    safe_url = validate_public_url(item.url, dns_resolver=dns_resolver)
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    resp = fetcher(safe_url, headers, MAX_FILE_BYTES)
    ext = _guess_extension(resp.url, resp.content_type)
    rec = _write_readonly_file(
        study_dir,
        item.label,
        ext,
        resp.content,
        item.type,
        item.label,
        resp.url,
        resp.content_type,
    )
    return [rec]


def fetch_source_bundle(
    bundle: SourceBundle,
    workspace: Path,
    config_root: Path | None = None,
    fetcher: HttpFetcher | None = None,
    dns_resolver: DnsResolver = _default_dns_resolver,
    max_files: int = MAX_FILES_PER_FETCH,
) -> BundleFetchResult:
    """Snapshot-fetch a source bundle into a read-only study directory."""
    studies_root = workspace.resolve() / "studies"
    studies_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    study_dir = studies_root / f"{bundle.id}_{stamp}"
    suffix = 1
    while study_dir.exists():
        study_dir = studies_root / f"{bundle.id}_{stamp}_{suffix}"
        suffix += 1
    study_dir.mkdir(parents=True, exist_ok=False)

    # Ordinary fetches never get the loopback exception. Only the reader
    # call may reach a self-hosted Firecrawl set in local config (never in a
    # bundle), and only on its first hop.
    http_fetch: HttpFetcher = fetcher or default_fetcher(dns_resolver)
    reader_fetch: HttpFetcher = fetcher or default_fetcher(
        dns_resolver,
        trusted_local_base=resolve_local_setting(
            readers.FIRECRAWL_BASE_URL_NAME, config_root=config_root
        ),
    )

    files: list[FetchedFileRecord] = []
    errors: list[str] = []
    for item in bundle.sources:
        remaining = max_files - len(files)
        if remaining <= 0:
            break
        try:
            files.extend(
                _fetch_item(
                    item,
                    study_dir,
                    config_root,
                    http_fetch,
                    dns_resolver,
                    remaining,
                    reader_fetch=reader_fetch,
                )
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{item.label}: {exc}")

    manifest_path = study_dir / "source_manifest.json"
    result = BundleFetchResult(
        bundle_id=bundle.id,
        bundle_name=bundle.name,
        target_directory=str(study_dir),
        manifest_path=str(manifest_path),
        files=files,
        errors=errors,
    )
    manifest_path.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )
    return result
