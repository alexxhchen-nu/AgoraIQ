"""The Colab heavy-jobs notebook: valid, keyless in the repo, sandboxed."""

from __future__ import annotations

import ast
import json
from pathlib import Path

NB = (
    Path(__file__).resolve().parents[1]
    / "notebooks"
    / "agoraiq_heavy_jobs_colab.ipynb"
)


def _cells() -> list[dict]:
    return json.loads(NB.read_text(encoding="utf-8"))["cells"]


def _code() -> str:
    return "\n".join(
        "".join(c["source"]) for c in _cells() if c["cell_type"] == "code"
    )


def test_every_code_cell_is_valid_python() -> None:
    for cell in _cells():
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))


def test_notebook_ships_without_outputs() -> None:
    assert all(not c.get("outputs") for c in _cells())


def test_keys_come_from_colab_secrets_and_are_never_printed() -> None:
    code = _code()
    assert "userdata.get(name)" in code
    for line in code.splitlines():
        if "print(" in line:
            assert "value" not in line and "environ[" not in line


def test_runs_use_a_throwaway_ledger() -> None:
    assert 'os.environ["AGORAIQ_DB_PATH"]' in _code()


def test_test_job_matches_the_ci_gate() -> None:
    code = _code()
    assert '"--cov-fail-under=90"' in code
    assert 'env["CI"] = "true"' in code
    # Real keys from Colab Secrets must not reach the test run.
    assert "if k not in KEY_NAMES" in code
