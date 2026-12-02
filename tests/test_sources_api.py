"""API integration tests for Workbench source bundle routes."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agoraiq.sources import FetchResponse
from agoraiq.web.sources_routes import register_source_routes


def _make_client(tmp_path: Path) -> TestClient:
    app = FastAPI()
    workspace = tmp_path / "ws"
    workspace.mkdir()
    cfg = tmp_path / "cfg"

    def fake_dns(host: str) -> list[str]:
        return ["93.184.216.34"] if host == "example.org" else ["127.0.0.1"]

    def fake_fetch(
        url: str, headers: dict[str, str], max_bytes: int
    ) -> FetchResponse:
        del headers, max_bytes
        return FetchResponse(
            url=url,
            content=b"Public hearing note on civic AI transparency.",
            content_type="text/plain; charset=utf-8",
        )

    register_source_routes(
        app,
        workspace_root=workspace,
        config_root=cfg,
        fetcher=fake_fetch,
        dns_resolver=fake_dns,
    )
    return TestClient(app)


def test_source_bundle_crud_secret_and_fetch_endpoints(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    resp = client.get("/api/sources/bundles")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["bundles"]) >= 3

    save_resp = client.post(
        "/api/sources/bundles",
        json={
            "id": "my-hearing-pack",
            "name": "My Hearing Pack",
            "description": "Custom template",
            "sources": [
                {
                    "type": "direct_url",
                    "label": "Council Note",
                    "url": "https://example.org/council.txt",
                }
            ],
        },
    )
    assert save_resp.status_code == 200
    assert save_resp.json()["id"] == "my-hearing-pack"

    sec_resp = client.post(
        "/api/sources/secrets",
        json={"env_name": "GOVINFO_API_KEY", "secret_value": "top-secret-key"},
    )
    assert sec_resp.status_code == 200
    sec_body = sec_resp.json()
    assert sec_body["configured"] is True
    assert "GOVINFO_API_KEY" in sec_body["configured_secrets"]
    assert "top-secret-key" not in sec_resp.text

    fetch_resp = client.post(
        "/api/sources/fetch", json={"bundle_id": "my-hearing-pack"}
    )
    assert fetch_resp.status_code == 200
    fetched = fetch_resp.json()
    assert len(fetched["files"]) == 1
    study_dir = Path(fetched["target_directory"])
    assert (study_dir / "source_manifest.json").exists()

    for f in fetched["files"]:
        os.chmod(study_dir / f["filename"], stat.S_IWRITE | stat.S_IREAD)

    del_resp = client.delete("/api/sources/bundles/my-hearing-pack")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


def test_source_fetch_rejects_empty_and_missing_bundle(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/sources/fetch", json={}).status_code == 400
    assert (
        client.post(
            "/api/sources/fetch", json={"bundle_id": "does-not-exist"}
        ).status_code
        == 404
    )
    assert (
        client.delete("/api/sources/bundles/open-literature-starter").status_code
        == 400
    )
