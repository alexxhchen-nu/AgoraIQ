"""Guards for the new interface, shared by CI and by tests.

Rules:
  * size: a bundle's gzip size stays under a budget in KB;
  * parity: English and Chinese locale files have the same keys, no empty
    values, and the same {placeholders};
  * external: built files never load anything from another origin.

Run: python scripts/check_ui_budgets.py
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEXT = ROOT / "src" / "agoraiq" / "web" / "static" / "next"
EXAMPLE = ROOT / "src" / "agoraiq" / "demo_assets" / "react"
LOCALES = ROOT / "frontend" / "src" / "app" / "locales"

WORKBENCH_BUDGET_KB = 400
EXAMPLE_BUDGET_KB = 250

_PLACEHOLDER = re.compile(r"\{[A-Za-z0-9_]+\}")

# A load from another origin. Namespace strings (w3.org) and error-doc
# links inside React are text, not loads, and are not matched.
_EXTERNAL = (
    re.compile(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//""", re.I),
    re.compile(r"""url\(\s*["']?(?:https?:)?//""", re.I),
    re.compile(r"""@import\s+(?:url\()?\s*["']?(?:https?:)?//""", re.I),
    re.compile(r"""\bimport\s*\(\s*["'](?:https?:)?//""", re.I),
    re.compile(r"""\bfetch\s*\(\s*["'](?:https?:)?//""", re.I),
    re.compile(r"""\bnew\s+WebSocket\s*\(\s*["']wss?://""", re.I),
)


def gzip_size(files: list[Path]) -> int:
    """Total gzip size in bytes of the given files, compressed separately."""
    return sum(len(gzip.compress(f.read_bytes(), 9)) for f in files)


def over_budget(files: list[Path], budget_kb: int) -> str | None:
    """Return a message when the files exceed the budget, else None."""
    size = gzip_size(files)
    if size <= budget_kb * 1000:
        return None
    return f"{size / 1000:.1f} KB gzip exceeds the {budget_kb} KB budget"


def locale_diff(en: dict[str, str], zh: dict[str, str]) -> dict[str, list[str]]:
    """Describe how the two locales differ. Empty dict means they match."""
    out: dict[str, list[str]] = {}
    miss_zh = sorted(set(en) - set(zh))
    miss_en = sorted(set(zh) - set(en))
    both = sorted(set(en) & set(zh))
    empty_zh = [k for k in both if not zh[k].strip()]
    empty_en = [k for k in both if not en[k].strip()]
    ph = [
        k
        for k in both
        if set(_PLACEHOLDER.findall(en[k]))
        != set(_PLACEHOLDER.findall(zh[k]))
    ]
    for name, items in (
        ("missing_in_zh", miss_zh),
        ("missing_in_en", miss_en),
        ("empty_in_zh", empty_zh),
        ("empty_in_en", empty_en),
        ("placeholder_mismatch", ph),
    ):
        if items:
            out[name] = items
    return out


def external_urls(text: str) -> list[str]:
    """Return snippets that load something from another origin."""
    hits: list[str] = []
    for pat in _EXTERNAL:
        hits += [m.group(0) for m in pat.finditer(text)]
    return hits


def main() -> int:
    problems: list[str] = []
    wb = [NEXT / "app.js", NEXT / "app.css"]
    ex = [EXAMPLE / "demo.js", EXAMPLE / "demo.css"]
    for label, files, budget in (
        ("Workbench", wb, WORKBENCH_BUDGET_KB),
        ("Example study", ex, EXAMPLE_BUDGET_KB),
    ):
        missing = [f.name for f in files if not f.exists()]
        if missing:
            problems.append(f"{label}: missing {missing}")
            continue
        msg = over_budget(files, budget)
        if msg:
            problems.append(f"{label}: {msg}")
    en = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    zh = json.loads((LOCALES / "zh.json").read_text(encoding="utf-8"))
    diff = locale_diff(en, zh)
    if diff:
        problems.append(f"locales differ: {diff}")
    for f in [*wb, NEXT / "index.html"]:
        if f.exists() and external_urls(f.read_text(encoding="utf-8")):
            problems.append(f"{f.name}: loads from another origin")
    for p in problems:
        print("FAIL", p)
    if not problems:
        print("ui guards ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
