"""Terminal theming: ANSI palette by default, optional Caelestia Material You."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from prism.paths import caelestia_scheme_candidates

ANSI_MEMBERS = ["magenta", "cyan", "green", "yellow"]
HEX_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")


@dataclass
class Theme:
    """Resolved colors used by the Rich UI."""

    source: str
    members: list[str] = field(default_factory=lambda: list(ANSI_MEMBERS))
    title: str = "blue"
    error: str = "red"
    winner: str = "bold yellow"
    final: str = "green"
    prompt: str = "bold cyan"
    muted: str = "dim"
    ok: str = "green"
    no_color: bool = False

    def member(self, index: int) -> str:
        return self.members[index % len(self.members)]


def no_color_requested(env: dict | None = None) -> bool:
    env = os.environ if env is None else env
    value = env.get("NO_COLOR")
    return value is not None and value != ""


def ansi_theme(*, no_color: bool = False) -> Theme:
    return Theme(source="none" if no_color else "ansi", no_color=no_color)


def _hex(value: str | None) -> str | None:
    if not value or not isinstance(value, str):
        return None
    value = value.strip()
    if not HEX_RE.match(value):
        return None
    return value if value.startswith("#") else f"#{value}"


def find_caelestia_scheme(candidates: Iterable[Path] | None = None) -> Path | None:
    for path in candidates if candidates is not None else caelestia_scheme_candidates():
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def load_caelestia_colours(path: Path) -> dict[str, str] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return None
    colours = data.get("colours") if isinstance(data, dict) else None
    if not isinstance(colours, dict) or not colours:
        return None
    parsed = {}
    for key, value in colours.items():
        hex_value = _hex(value if isinstance(value, str) else None)
        if hex_value:
            parsed[str(key)] = hex_value
    return parsed or None


def caelestia_theme(colours: dict[str, str], *, no_color: bool = False) -> Theme:
    """Map Material You / terminal tokens onto Prism's semantic roles."""
    fallback = ansi_theme(no_color=no_color)

    def pick(*keys: str, default: str) -> str:
        for key in keys:
            if key in colours:
                return colours[key]
        return default

    members = [
        pick("primary", "term5", "term1", default=fallback.members[0]),
        pick("secondary", "term4", "term6", default=fallback.members[1]),
        pick("tertiary", "term3", "term2", default=fallback.members[2]),
        pick("term9", "term13", "primaryContainer", default=fallback.members[3]),
    ]
    return Theme(
        source="none" if no_color else "caelestia",
        members=members,
        title=pick("primary", "term4", default=fallback.title),
        error=pick("error", "term1", default=fallback.error),
        winner=f"bold {pick('tertiary', 'term3', 'success', default='yellow')}",
        final=pick("primary", "term2", default=fallback.final),
        prompt=f"bold {pick('primary', 'term6', default='cyan')}",
        muted=pick("outline", "term8", default=fallback.muted),
        ok=pick("success", "term2", default=fallback.ok),
        no_color=no_color,
    )


def resolve_theme(mode: str = "auto", *, scheme_path: Path | None = None) -> Theme:
    """Pick a theme.

    * ``NO_COLOR`` always wins and disables color.
    * ``ansi`` uses the terminal's semantic 16-color palette.
    * ``caelestia`` reads Caelestia's scheme.json, falling back to ANSI.
    * ``auto`` (default) uses Caelestia when a scheme file is present, else ANSI.
    """
    colorless = no_color_requested()
    mode = (mode or "auto").strip().lower()
    if colorless or mode in {"none", "off", "no-color"}:
        return ansi_theme(no_color=True)
    if mode == "ansi":
        return ansi_theme()

    path = scheme_path if scheme_path is not None else find_caelestia_scheme()
    colours = load_caelestia_colours(path) if path is not None else None
    if colours and mode in {"auto", "caelestia"}:
        return caelestia_theme(colours)
    return ansi_theme()
