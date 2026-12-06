"""No real credential reaches a test (see conftest.isolate_credentials)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_no_credential_variables_inside_a_test() -> None:
    leaked = [
        name
        for name in os.environ
        if name.upper().endswith(("_API_KEY", "_TOKEN"))
    ]
    assert leaked == []


def test_a_real_key_in_the_shell_does_not_change_test_results() -> None:
    # The exact Colab failure: GOVINFO_API_KEY set for the whole process.
    env = {**os.environ, "GOVINFO_API_KEY": "SHELL-KEY-MUST-NOT-LEAK"}
    proc = subprocess.run(
        [
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "tests/test_sources.py", "-k", "govinfo",
        ],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert "SHELL-KEY-MUST-NOT-LEAK" not in proc.stdout + proc.stderr
