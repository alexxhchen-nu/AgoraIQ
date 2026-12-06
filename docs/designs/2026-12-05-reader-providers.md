# Design: opt-in web reader providers with bring-your-own keys

- **Date**: 2026-12-05 (America/Chicago)
- **Status**: Implemented (`a458673` + review fixes), backend and CLI
- **Goal**: Let a Direct URL source optionally fetch a page through a web
  reader service (JavaScript rendering, clean Markdown) while AgoraIQ stays
  local-first by default.

## Decisions (owner, 2026-12-05)

- v1 providers: **Firecrawl** (cloud or self-hosted) and **Jina Reader**.
  TinyFish Fetch and Keenable fetch are a later step.
- Keys are optional: each provider works without a key within its free
  limits.
- Backend and CLI first; Workbench toggle and privacy notice later.

## Why these two

| | Firecrawl | Jina Reader |
|---|---|---|
| Runs on your own machine | Yes: official self-hosting ("Firecrawl Local", API-compatible) | Community self-host images only; Jina was acquired by Elastic (2025-10) |
| JavaScript-rendered pages | Yes | Yes (`X-Engine: browser`) |
| Without a key | Yes, limited; omit the `Authorization` header entirely (an empty token returns 401) | Yes, limited |
| Privacy controls | Zero-data-retention option (plan-dependent) | `DNT: 1` (do not cache or track); EU-only endpoint `eu.r.jina.ai` |

Firecrawl's self-hosting is the deciding factor: a researcher can render
JavaScript pages without the URL or content leaving their machine, which keeps
the "LOCAL AIR-GAPPED" promise.

## API contracts (verified 2026-12-05)

- **Firecrawl**: `POST {base}/v2/scrape`, body
  `{"url": <target>, "formats": ["markdown"]}`, `Authorization: Bearer <key>`
  only when a key exists. Content at `data.markdown`.
  Base `https://api.firecrawl.dev` by default.
- **Jina Reader**: `POST https://r.jina.ai/`, body `{"url": <target>}`,
  headers `Accept: application/json`, `X-Return-Format: markdown`, `DNT: 1`,
  and `Authorization: Bearer <key>` only when a key exists. Content at
  `data.content`.

## Design

1. `SourceItem.reader`: `"local"` (default) | `"firecrawl"` | `"jina"`.
   Only valid for `type = direct_url`; other types reject a non-local reader.
2. `local` is today's behaviour, unchanged.
3. For a provider reader:
   - The **target URL is still validated as public** before it is handed to
     the provider (no internal hostnames leak to a third party).
   - The **provider endpoint is a fixed constant**; it is never taken from a
     bundle (bundles can be imported from someone else).
   - Keys come from the existing local secrets (`FIRECRAWL_API_KEY`,
     `JINA_API_KEY`) via `resolve_api_key`, sent only as headers.
   - The request goes through the existing guarded fetcher (public-IP check,
     25 MB cap, POST never follows redirects).
   - Output is saved as a read-only `.md` snapshot and ingested as today.
4. **Self-hosted Firecrawl**: a `FIRECRAWL_BASE_URL` set **only in local
   config** (environment or `~/.agoraiq`), never in a bundle. When set, that
   one base URL may be `http://localhost` / `127.0.0.1`; every other request
   keeps the SSRF guard.
5. **Provenance**: each snapshot record gains `reader` (and the provider
   host), so the manifest shows which service produced the text.

## As built

- `SourceItem.reader` (`local` | `firecrawl` | `jina`), rejected on
  non-`direct_url` sources; `FetchedFileRecord.reader` / `reader_host`.
- CLI: `agora fetch-url <url> --reader local|firecrawl|jina --workspace <dir>`
  prints a third-party notice before fetching when the reader is not local.
- **Loopback exception scope (fixed in review)**: the trusted
  `FIRECRAWL_BASE_URL` origin is given only to the reader call's fetcher, and
  only for its first hop. Ordinary fetches, other source types and every
  redirect hop keep the full public-IP check. A non-loopback base URL gets no
  exception (normal checks apply); a LAN self-host is therefore blocked.
- `FIRECRAWL_BASE_URL` is read with the same lookup as keys (environment,
  then `~/.agoraiq/secrets.local.json`); it is configuration, not a secret.
- If `FIRECRAWL_BASE_URL` points at a public host, the Firecrawl key is sent
  there by design (local config is trusted).

## Out of scope

- Workbench UI toggle and privacy notice (next step).
- TinyFish Fetch, Keenable fetch (next step).
- Splitting generic transcripts into speaker turns ("COUNCILMEMBER SMITH:"):
  readers return text, not speakers. Separate ticket.

## Risks

- **Privacy**: a cloud reader sees the URL and the page. Mitigated by opt-in
  per source, provenance in the manifest, `DNT: 1` for Jina, and self-hosted
  Firecrawl.
- **Provider API drift**: contracts are pinned in tests with fakes; a live
  check is run manually before release.
- **Terms of use / robots**: the user is responsible for the URLs they choose;
  document this next to the option.
