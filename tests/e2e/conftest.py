"""Shared pytest fixtures for AgoraIQ v0.3.0 E2E tests (Tiers 1-4).

All fixtures enforce offline determinism, ``tmp_path`` workspace isolation,
and isolated ``AGORAIQ_DB_PATH`` SQLite storage.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from tests.e2e.helpers import LLM_API_KEY_ENV_VARS, make_web_client


@pytest.fixture(autouse=True)
def offline_isolation_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    """Isolate every E2E test from ~/.agoraiq and live LLM API keys."""
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / "provenance.db"

    monkeypatch.setenv("AGORAIQ_DB_PATH", str(db_path))
    monkeypatch.setenv("CI", "true")
    for key in LLM_API_KEY_ENV_VARS:
        monkeypatch.delenv(key, raising=False)

    return {"workspace": workspace, "db_path": db_path}


@pytest.fixture
def workspace_dir(offline_isolation_env: dict[str, Path]) -> Path:
    """Return the isolated per-test workspace directory."""
    return offline_isolation_env["workspace"]


@pytest.fixture
def db_path(offline_isolation_env: dict[str, Path]) -> Path:
    """Return the isolated per-test SQLite provenance database path."""
    return offline_isolation_env["db_path"]


@pytest.fixture
def web_client_factory(
    workspace_dir: Path,
    db_path: Path,
) -> Callable[..., Any]:
    """Return a factory that builds a FastAPI TestClient bound to tmp_path."""

    def _factory(
        root: Path | None = None,
        db: Path | None = None,
    ) -> Any:
        return make_web_client(root or workspace_dir, db or db_path)

    return _factory
