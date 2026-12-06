"""Suite-wide fixtures: keep every test out of the real ~/.agoraiq ledger.

Mirrors ``tests/e2e/conftest.py``. Tests that need a specific database still
call ``monkeypatch.setenv("AGORAIQ_DB_PATH", ...)``, which overrides this.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

import agoraiq.storage


def _is_credential(name: str) -> bool:
    upper = name.upper()
    return upper.endswith(("_API_KEY", "_TOKEN")) or upper in {
        "FIRECRAWL_BASE_URL",
    }


@pytest.fixture(autouse=True)
def isolate_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide real keys from tests (Colab Secrets, a developer's shell).

    A test that read a real GOVINFO_API_KEY failed and pytest printed part
    of the key in its assertion diff. Tests set any key they need.
    """
    for name in list(os.environ):
        if _is_credential(name):
            monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def isolate_provenance_ledger(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Point CLI and default storage at a per-test SQLite database."""
    db_path = tmp_path / "isolated-provenance.db"
    monkeypatch.setenv("AGORAIQ_DB_PATH", str(db_path))
    monkeypatch.setattr(agoraiq.storage, "_default_db_path", lambda: db_path)
    return db_path
