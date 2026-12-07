"""Generate AgoraIQ's colour roles (see DESIGN.md).

Source colours -> tonal palettes -> named roles, for light and dark and
three contrast levels. Writes frontend/src/theme/roles.css and roles.json.
The build fails if any role pair misses its contrast target or breaks the
text-on-fill rule, so a scheme that reads badly can never be emitted.

Usage:  python scripts/make_theme.py          # write files
        python scripts/make_theme.py --check  # fail if files are stale
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from materialyoucolor.hct import Hct
from materialyoucolor.palettes.tonal_palette import TonalPalette

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "frontend" / "src" / "theme"
LEVELS = ("standard", "medium", "high")

# Source colours. Violet and blue come from the owner's chosen poster
# palette; rust and teal are the existing brand pair (needs attention,
# saved); pink is the poster's ice pink.
SOURCES = {
    "P": "#4B2E83",  # deep violet: hero, text ink, navigation
    "B": "#4D7CFE",  # electric blue: the "up next" step, progress
    "K": "#FFE5EC",  # ice pink: done steps, hero action
    "R": "#9A3412",  # rust: needs attention
    "G": "#115E59",  # teal: saved, positive
}


def _argb(h: str) -> int:
    return 0xFF000000 | int(h.lstrip("#"), 16)


def _hex(a: int) -> str:
    return "#{:06x}".format(a & 0xFFFFFF)


PALETTES = {k: TonalPalette.from_int(_argb(v)) for k, v in SOURCES.items()}
# Neutrals carry a trace of the violet hue so greys never look dead.
PALETTES["N"] = TonalPalette.from_hue_and_chroma(
    Hct.from_int(_argb(SOURCES["P"])).hue, 6
)


def tone_hex(pal: str, tone: int) -> str:
    return _hex(PALETTES[pal].tone(tone))


def _r(light, dark):
    return {"light": light, "dark": dark}


# role -> {mode: (palette, (standard, medium, high) tones)}
ROLES = {
    "bg": _r(("N", (99, 99, 100)), ("N", (6, 5, 4))),
    "surface": _r(("N", (100, 100, 100)), ("N", (12, 10, 8))),
    "text": _r(("P", (5, 2, 0)), ("P", (95, 98, 100))),
    "text-muted": _r(("N", (30, 22, 15)), ("N", (80, 86, 92))),
    "outline": _r(("N", (55, 45, 35)), ("N", (65, 75, 85))),
    "outline-soft": _r(("N", (85, 80, 70)), ("N", (25, 35, 45))),
    "hero-a": _r(("P", (28, 24, 20)), ("P", (26, 22, 18))),
    "hero-b": _r(("P", (8, 6, 4)), ("P", (6, 5, 4))),
    "hero-glow": _r(("P", (31, 26, 20)), ("P", (30, 25, 19))),
    "on-hero": _r(("N", (100, 100, 100)), ("N", (100, 100, 100))),
    "on-hero-muted": _r(("K", (92, 95, 98)), ("K", (92, 95, 98))),
    "action": _r(("K", (93, 95, 98)), ("K", (93, 95, 98))),
    "on-action": _r(("P", (10, 5, 0)), ("P", (10, 5, 0))),
    "accent": _r(("B", (36, 30, 22)), ("B", (80, 85, 90))),
    "on-accent": _r(("B", (100, 100, 100)), ("B", (10, 6, 2))),
    "accent-graphic": _r(("B", (78, 80, 85)), ("B", (78, 80, 85))),
    "done": _r(("K", (92, 94, 96)), ("P", (25, 22, 18))),
    "on-done": _r(("P", (5, 2, 0)), ("P", (95, 98, 100))),
    "done-icon": _r(("P", (30, 25, 20)), ("P", (80, 85, 90))),
    "upcoming": _r(("N", (96, 97, 98)), ("N", (14, 12, 10))),
    "on-upcoming": _r(("P", (20, 12, 5)), ("N", (90, 94, 98))),
    "nav": _r(("P", (30, 25, 20)), ("P", (90, 92, 95))),
    "on-nav": _r(("N", (100, 100, 100)), ("P", (10, 6, 2))),
    "attention": _r(("R", (90, 92, 95)), ("R", (30, 25, 20))),
    "on-attention": _r(("R", (10, 5, 0)), ("R", (90, 95, 100))),
    "attention-solid": _r(("R", (35, 28, 18)), ("R", (80, 85, 90))),
    "on-attention-solid": _r(("N", (100, 100, 100)), ("R", (10, 6, 2))),
    "positive": _r(("G", (90, 92, 95)), ("G", (30, 25, 20))),
    "on-positive": _r(("G", (10, 5, 0)), ("G", (90, 95, 100))),
    "shadow": _r(("P", (10, 10, 10)), ("P", (0, 0, 0))),
}

# (foreground role, fill role, kind): "text" is body text; "edge" is an
# outline or icon that must stay visible.
PAIRS = [
    ("text", "bg", "text"), ("text", "surface", "text"),
    ("text-muted", "bg", "text"), ("text-muted", "surface", "text"),
    ("on-hero", "hero-a", "text"), ("on-hero", "hero-b", "text"),
    ("on-hero", "hero-glow", "text"),
    ("on-hero-muted", "hero-a", "text"),
    ("on-hero-muted", "hero-glow", "text"),
    ("on-action", "action", "text"), ("on-done", "done", "text"),
    ("on-upcoming", "upcoming", "text"), ("on-nav", "nav", "text"),
    ("on-accent", "accent", "text"), ("on-attention", "attention", "text"),
    ("on-attention-solid", "attention-solid", "text"),
    ("on-positive", "positive", "text"),
    ("outline", "bg", "edge"), ("outline", "upcoming", "edge"),
    ("outline", "surface", "edge"),
    ("accent-graphic", "hero-b", "edge"), ("done-icon", "done", "edge"),
]
TARGET = {  # minimum WCAG ratio per contrast level
    "text": {"standard": 7.0, "medium": 9.0, "high": 12.0},
    "edge": {"standard": 3.0, "medium": 4.5, "high": 7.0},
}
# Text on a mid-tone fill reads badly even when the ratio passes.
MID_TONE = (45, 65)


def _lum(h: str) -> float:
    ch = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
          for v in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def ratio(a: str, b: str) -> float:
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def hct_tone(h: str) -> float:
    return Hct.from_int(_argb(h)).tone


def build() -> tuple[dict, list[str]]:
    schemes: dict[str, dict[str, dict[str, str]]] = {}
    for mode in ("light", "dark"):
        schemes[mode] = {}
        for i, level in enumerate(LEVELS):
            schemes[mode][level] = {
                name: tone_hex(spec[mode][0], spec[mode][1][i])
                for name, spec in ROLES.items()
            }
    failures: list[str] = []
    for mode, levels in schemes.items():
        for level, roles in levels.items():
            for fg, bg, kind in PAIRS:
                need = TARGET[kind][level]
                r = ratio(roles[fg], roles[bg])
                if r < need:
                    failures.append(
                        f"{mode}/{level}: {fg} on {bg} is {r:.1f}:1, "
                        f"needs {need}:1"
                    )
                if kind != "text":
                    continue
                t = hct_tone(roles[bg])
                if MID_TONE[0] < t < MID_TONE[1]:
                    failures.append(
                        f"{mode}/{level}: text on {bg} (tone {t:.0f}) "
                        "sits on a mid-tone fill"
                    )
                light_text = hct_tone(roles[fg]) > 60
                if t < 50 and not light_text:
                    failures.append(
                        f"{mode}/{level}: dark text on deep fill {bg}"
                    )
                if t >= 50 and light_text:
                    failures.append(
                        f"{mode}/{level}: light text on light fill {bg}"
                    )
    return schemes, failures


def to_css(schemes: dict) -> str:
    def block(sel: str, roles: dict) -> str:
        body = "".join(f"  --ag-{k}: {v};\n" for k, v in roles.items())
        return f"{sel} {{\n{body}}}\n"

    selectors = {
        ("light", "standard"): ':root,\n[data-theme="light"]',
        ("light", "medium"): '[data-contrast="medium"]',
        ("light", "high"): '[data-contrast="high"]',
        ("dark", "standard"): '[data-theme="dark"]',
        ("dark", "medium"): '[data-theme="dark"][data-contrast="medium"]',
        ("dark", "high"): '[data-theme="dark"][data-contrast="high"]',
    }
    head = (
        "/* Generated by scripts/make_theme.py. Do not edit by hand.\n"
        "   Sources: " + ", ".join(f"{k} {v}" for k, v in SOURCES.items())
        + ". */\n"
    )
    return head + "".join(
        block(sel, schemes[mode][level])
        for (mode, level), sel in selectors.items()
    )


def main() -> int:
    schemes, failures = build()
    if failures:
        print("Theme rejected:")
        print("\n".join(failures))
        return 1
    css = to_css(schemes)
    data = json.dumps({"sources": SOURCES, "schemes": schemes}, indent=1)
    targets = {OUT_DIR / "roles.css": css, OUT_DIR / "roles.json": data + "\n"}
    if "--check" in sys.argv:
        stale = [p.name for p, text in targets.items()
                 if not p.exists()
                 or p.read_text(encoding="utf-8") != text]
        if stale:
            print("Out of date:", ", ".join(stale))
            return 1
        print("Theme files are current.")
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for path, text in targets.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print("Wrote", ", ".join(p.name for p in targets))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
