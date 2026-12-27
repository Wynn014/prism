"""XDG Base Directory helpers for Prism."""
from __future__ import annotations

import os
from pathlib import Path


def _home() -> Path:
    return Path.home()


def xdg_config_home() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME")
    return Path(raw).expanduser() if raw else _home() / ".config"


def xdg_data_home() -> Path:
    raw = os.environ.get("XDG_DATA_HOME")
    return Path(raw).expanduser() if raw else _home() / ".local" / "share"


def xdg_state_home() -> Path:
    raw = os.environ.get("XDG_STATE_HOME")
    return Path(raw).expanduser() if raw else _home() / ".local" / "state"


def config_dir() -> Path:
    return xdg_config_home() / "prism"


def config_file() -> Path:
    return config_dir() / "config.toml"


def default_reports_dir() -> Path:
    return xdg_data_home() / "prism" / "reports"


def caelestia_scheme_candidates() -> list[Path]:
    """Known locations of Caelestia's Material You scheme.json."""
    return [
        xdg_state_home() / "caelestia" / "scheme.json",
        xdg_config_home() / "caelestia" / "scheme.json",
    ]
