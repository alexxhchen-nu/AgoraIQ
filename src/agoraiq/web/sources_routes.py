"""FastAPI routes for customizable source bundles and safe local fetch."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agoraiq.sources import (
    BundleFetchResult,
    DnsResolver,
    HttpFetcher,
    SourceBundle,
    SourceItem,
    SourceType,
    UnsafeUrlError,
    delete_source_bundle,
    fetch_source_bundle,
    get_source_bundle,
    list_configured_secret_names,
    list_source_bundles,
    save_local_secret,
    save_source_bundle,
)


class SourceBundlesListResponse(BaseModel):
    """Response payload for GET /api/sources/bundles."""

    bundles: list[SourceBundle] = Field(default_factory=list)
    configured_secrets: list[str] = Field(default_factory=list)


class SaveSecretRequest(BaseModel):
    """Request payload for POST /api/sources/secrets."""

    env_name: str = Field(min_length=2, max_length=64)
    secret_value: str = ""


class SaveSecretResponse(BaseModel):
    """Response payload for POST /api/sources/secrets (never returns values)."""

    env_name: str
    configured: bool
    configured_secrets: list[str] = Field(default_factory=list)


class FetchBundleRequest(BaseModel):
    """Request payload for POST /api/sources/fetch."""

    bundle_id: str | None = None
    ad_hoc_urls: list[str] = Field(default_factory=list)
    label: str = "Quick URL Fetch"


def register_source_routes(
    app: FastAPI,
    workspace_root: Path,
    config_root: Path | None = None,
    fetcher: HttpFetcher | None = None,
    dns_resolver: DnsResolver | None = None,
) -> None:
    """Attach source bundle management and snapshot-fetch endpoints."""

    @app.get(
        "/api/sources/bundles", response_model=SourceBundlesListResponse
    )
    def api_list_source_bundles() -> SourceBundlesListResponse:
        return SourceBundlesListResponse(
            bundles=list_source_bundles(config_root=config_root),
            configured_secrets=list_configured_secret_names(
                config_root=config_root
            ),
        )

    @app.post("/api/sources/bundles", response_model=SourceBundle)
    def api_save_source_bundle(bundle: SourceBundle) -> SourceBundle:
        try:
            return save_source_bundle(bundle, config_root=config_root)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/sources/bundles/{bundle_id}")
    def api_delete_source_bundle(bundle_id: str) -> dict[str, bool]:
        try:
            deleted = delete_source_bundle(bundle_id, config_root=config_root)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not deleted:
            raise HTTPException(
                status_code=404, detail=f"Bundle not found: {bundle_id}"
            )
        return {"deleted": True}

    @app.post("/api/sources/secrets", response_model=SaveSecretResponse)
    def api_save_source_secret(
        req: SaveSecretRequest,
    ) -> SaveSecretResponse:
        try:
            configured = save_local_secret(
                req.env_name, req.secret_value, config_root=config_root
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return SaveSecretResponse(
            env_name=req.env_name.strip(),
            configured=configured,
            configured_secrets=list_configured_secret_names(
                config_root=config_root
            ),
        )

    @app.post("/api/sources/fetch", response_model=BundleFetchResult)
    def api_fetch_source_bundle(req: FetchBundleRequest) -> BundleFetchResult:
        bundle = _resolve_fetch_bundle(req, config_root)
        kwargs: dict[str, object] = {
            "workspace": workspace_root,
            "config_root": config_root,
        }
        if fetcher is not None:
            kwargs["fetcher"] = fetcher
        if dns_resolver is not None:
            kwargs["dns_resolver"] = dns_resolver
        try:
            return fetch_source_bundle(bundle, **kwargs)  # type: ignore[arg-type]
        except UnsafeUrlError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc


def _resolve_fetch_bundle(
    req: FetchBundleRequest, config_root: Path | None
) -> SourceBundle:
    if req.bundle_id:
        found = get_source_bundle(req.bundle_id, config_root=config_root)
        if found is None:
            raise HTTPException(
                status_code=404, detail=f"Bundle not found: {req.bundle_id}"
            )
        return found
    cleaned = [u.strip() for u in req.ad_hoc_urls if u.strip()]
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Provide either bundle_id or at least one public URL.",
        )
    return SourceBundle(
        id="quick-urls",
        name=req.label or "Quick URL Fetch",
        sources=[
            SourceItem(
                type=SourceType.DIRECT_URL,
                label=f"{req.label}_{idx}",
                url=url,
            )
            for idx, url in enumerate(cleaned, start=1)
        ],
    )
