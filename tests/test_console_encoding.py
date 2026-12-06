"""The CLI must not crash when stdout cannot encode emoji (GBK Windows).

Ticket windows-console-utf8/01: on Chinese-locale Windows, redirected
output is encoded as GBK and Rich raised UnicodeEncodeError on the banner.
"""

from __future__ import annotations

import os
import subprocess
import sys


def _run_agora(*args: str) -> subprocess.CompletedProcess[bytes]:
    env = {**os.environ, "PYTHONIOENCODING": "gbk", "PYTHONUTF8": "0"}
    return subprocess.run(
        [sys.executable, "-c", "from agoraiq.cli import app; app()", *args],
        capture_output=True,
        env=env,
        timeout=120,
    )


def test_banner_survives_a_gbk_pipe() -> None:
    proc = _run_agora()
    assert proc.returncode == 0, proc.stderr.decode("gbk", "replace")
    out = proc.stdout.decode("gbk")
    assert "AgoraIQ" in out
    assert "agora demo --yes" in out
