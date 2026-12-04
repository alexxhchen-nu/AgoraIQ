"""Suite-wide fixtures: keep every test out of the real ~/.agoraiq ledger.

Mirrors ``tests/e2e/conftest.py``. Tests that need a specific database still
call ``monkeypatch.setenv("AGORAIQ_DB_PATH", ...)``, which overrides this.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import agoraiq.storage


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
