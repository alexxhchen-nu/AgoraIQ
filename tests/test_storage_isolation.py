"""Guard: the test suite must never write to the real ~/.agoraiq ledger."""

from __future__ import annotations

from pathlib import Path

from agoraiq.cli import _build_storage
from agoraiq.storage import ProvenanceStorage


def _real_ledger_dir() -> Path:
    return (Path.home() / ".agoraiq").resolve()


def test_cli_storage_is_isolated_from_home_ledger() -> None:
    """`agora` commands built under pytest use a per-test database."""
    db_path = _build_storage().db_path
    assert _real_ledger_dir() not in db_path.parents


def test_default_storage_is_isolated_from_home_ledger() -> None:
    """A bare ProvenanceStorage() under pytest also stays out of ~/.agoraiq."""
    db_path = ProvenanceStorage().db_path
    assert _real_ledger_dir() not in db_path.parents
