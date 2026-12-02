# Pick 4 Design: Customizable Source Bundles & Safe Local Fetch

- **Date**: 2026-12-02
- **Status**: Approved
- **Scope**: Two-step implementation (Step 1: `src/agoraiq/sources.py` + TDD unit tests; Step 2: Workbench REST API + bilingual Studio UI).

## 1. Goal & Reproducibility Invariant

Allow computational social science researchers to define reusable **Source Bundles** (templates of public URLs and open research/government APIs), optionally attach local BYO API keys, and snapshot-fetch them into a new **read-only local study folder** inside `<workspace>/studies/<bundle_id>_<YYYYMMDD_HHMMSS>/` with a `source_manifest.json` provenance ledger (`url`, `fetched_at`, `sha256`, `content_type`, `bytes`, `adapter`, `bundle_id`).

- **Snapshot-on-Activate (Option A)**: Fetching freezes a reproducible local corpus once. Re-running studies never silently re-fetches mutable remote pages.
- **Zero Secret Leakage**: Bundle JSON files reference only `api_key_env` names (e.g., `GOVINFO_API_KEY`). Optional user-entered keys live strictly in `<config_root>/secrets.local.json` (`0600` permissions where supported) and are never written into study folders, manifests, or `explorer.html`.

## 2. Source Adapter Types & Built-In Defaults

Four composable source item types:
1. `direct_url` — public `.pdf`, `.html`, `.md`, `.txt`, `.csv`, `.jsonl` document URLs (no API key).
2. `openalex` — OpenAlex works search (`https://api.openalex.org/works`) extracting OA metadata/abstracts as Markdown and optional OA PDFs (no API key required; optional `OPENALEX_API_KEY` / polite email).
3. `govinfo` — GovInfo search/collections API (`https://api.govinfo.gov/...`) fetching hearing metadata/PDFs (optional `GOVINFO_API_KEY`, free from `api.data.gov`; `DEMO_KEY` fallback).
4. `custom_json` — user-defined REST/JSON or RSS/Atom endpoint with optional `api_key_env` header (`Authorization: Bearer ...` or query param).

Three built-in default bundles (always available, read-only defaults that users can clone/customize):
- `municipal-ai-governance`: Direct municipal hearing/policy URL slot + OpenAlex AI governance literature query (zero key).
- `us-federal-hearings`: GovInfo congressional hearing query (optional `GOVINFO_API_KEY`).
- `open-literature-starter`: OpenAlex OA research works starter (zero key).

## 3. Security Guardrails (FastAPI Localhost)

- **SSRF & DNS Rebinding Guard**: Allow `http`/`https` only; resolve hostnames via `socket.getaddrinfo` before every connection and every redirect hop (`max_redirects = 5`); reject loopback (`127.0.0.0/8`, `::1`), RFC 1918 private LANs (`10/8`, `172.16/12`, `192.168/16`), link-local / cloud metadata (`169.254/16`, `fe80::/10`), and unspecified/multicast ranges.
- **Resource Limits**: Streaming download capped at `25 MB` per file (`MAX_FILE_BYTES`) and `20` files per bundle activation (`MAX_FILES_PER_FETCH`), bounded timeout (`15s`).
- **Workspace & Collision Safety**: Output directories stay strictly inside `<workspace>/studies/`; filenames are sanitized and collision-safe (`_1`, `_2`), with fetched primary files marked read-only (`0444`).

## 4. API & Workbench Integration (Step 2)

- `GET /api/sources/bundles` — list built-in + custom bundles and configured API key presence flags (booleans only, never secret values).
- `POST /api/sources/bundles` — create or update a custom bundle JSON under `<config_root>/source_bundles/`.
- `DELETE /api/sources/bundles/{bundle_id}` — delete a custom bundle (built-in bundles cannot be deleted).
- `POST /api/sources/secrets` — store/clear a named local API key in `<config_root>/secrets.local.json` (returns presence boolean only).
- `POST /api/sources/fetch` — validate & snapshot-fetch a bundle (or ad-hoc URL list) into `<workspace>/studies/<slug>_<timestamp>/`, returning `target_directory` and manifest summary so Studio auto-selects it for running the pipeline.
