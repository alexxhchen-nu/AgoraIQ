"""Read the Workbench layout CSS the way a browser does: from the page links."""

from __future__ import annotations

import re
from typing import Any

_SHEET_LINK_RE = re.compile(
    r'<link rel="stylesheet" href="(/static/css/[a-z0-9-]+\.css)"'
)


def workbench_sheet_paths(client: Any) -> list[str]:
    """Return the layout sheet URLs linked from ``/``, in cascade order."""
    paths = _SHEET_LINK_RE.findall(client.get("/").text)
    assert paths, "expected /static/css/*.css links in index.html"
    return paths


def workbench_css(client: Any) -> str:
    """Return all layout sheets joined in cascade order."""
    texts = []
    for path in workbench_sheet_paths(client):
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed GET {path}"
        texts.append(resp.text)
    return "".join(texts)
