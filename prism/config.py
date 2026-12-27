"""Load Prism config from XDG and merge CLI overrides."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from prism.paths import config_file, default_reports_dir

try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib  # type: ignore


DEFAULT_MEMBERS = [
    "anthropic/claude-sonnet-5.5",
    "deepseek/deepseek-v4.1-flash",
    "x-ai/grok-4.7",
]
DEFAULT_JUDGE = "google/gemini-4-neon"
FREE_MEMBERS = [
    "z-ai/glm-5.3:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
]
FREE_JUDGE = "nvidia/nemotron-3.5-super-vl:free"


def _as_list(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",") if part.strip()]
        return items or None
    if isinstance(value, (list, tuple)):
        items = [str(part).strip() for part in value if str(part).strip()]
        return items or None
    return None


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _expand_path(value: str | Path | None) -> Path | None:
    if value is None or value == "":
        return None
    return Path(str(value)).expanduser()


@dataclass
class Settings:
    members: list[str] = field(default_factory=lambda: list(DEFAULT_MEMBERS))
    judge: str = DEFAULT_JUDGE
    free_members: list[str] = field(default_factory=lambda: list(FREE_MEMBERS))
    free_judge: str = FREE_JUDGE
    free: bool = False
    reports_dir: Path = field(default_factory=default_reports_dir)
    copy: bool = False
    notify: bool = False
    theme: str = "auto"
    config_path: Path | None = None
    mock: bool = False


def read_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    return data if isinstance(data, dict) else {}


def load_settings(
    *,
    config_path: Path | None = None,
    cli: dict[str, Any] | None = None,
) -> Settings:
    """Merge order: built-in defaults, then config.toml, then CLI flags."""
    cli = cli or {}
    settings = Settings()
    path = config_path or _expand_path(cli.get("config")) or config_file()
    settings.config_path = path

    data: dict[str, Any] = {}
    if path.is_file():
        data = read_toml(path)

    models = data.get("models") if isinstance(data.get("models"), dict) else {}
    output = data.get("output") if isinstance(data.get("output"), dict) else {}
    theme = data.get("theme") if isinstance(data.get("theme"), dict) else {}

    members = _as_list(models.get("members") or data.get("members"))
    if members:
        settings.members = members
    judge = models.get("judge") or data.get("judge")
    if isinstance(judge, str) and judge.strip():
        settings.judge = judge.strip()
    free_members = _as_list(models.get("free_members") or data.get("free_members"))
    if free_members:
        settings.free_members = free_members
    free_judge = models.get("free_judge") or data.get("free_judge")
    if isinstance(free_judge, str) and free_judge.strip():
        settings.free_judge = free_judge.strip()
    settings.free = _as_bool(models.get("free", data.get("free")), False)

    reports = output.get("reports_dir") or output.get("output") or data.get("reports_dir")
    expanded = _expand_path(reports) if isinstance(reports, (str, Path)) else None
    if expanded:
        settings.reports_dir = expanded
    settings.copy = _as_bool(output.get("copy", data.get("copy")), False)
    settings.notify = _as_bool(output.get("notify", data.get("notify")), False)

    theme_source = theme.get("source") or theme.get("mode") or data.get("theme")
    if isinstance(theme_source, str) and theme_source.strip():
        settings.theme = theme_source.strip().lower()

    if cli.get("models"):
        parsed = _as_list(cli["models"])
        if parsed:
            settings.members = parsed
    if cli.get("judge"):
        settings.judge = str(cli["judge"]).strip()
    if cli.get("free"):
        settings.free = True
    reports_override = cli.get("reports_dir") or cli.get("output")
    if reports_override:
        settings.reports_dir = Path(str(reports_override)).expanduser()
    if cli.get("copy"):
        settings.copy = True
    if cli.get("notify"):
        settings.notify = True
    if cli.get("theme"):
        settings.theme = str(cli["theme"]).strip().lower()
    if cli.get("mock"):
        settings.mock = True
    return settings


def resolve_run_models(
    settings: Settings,
    *,
    cli_models: str | None = None,
    cli_judge: str | None = None,
    cli_free: bool = False,
) -> tuple[list[str], str]:
    """Keep original flag precedence: --models, then --free, then config/defaults.

    `--free --models a,b,c` still uses the custom members and the free judge,
    matching the original CLI.
    """
    parsed_cli_models = _as_list(cli_models)
    use_free_members = (cli_free or settings.free) and not parsed_cli_models
    if parsed_cli_models:
        members = parsed_cli_models
    elif use_free_members:
        members = list(settings.free_members)
    else:
        members = list(settings.members)

    if cli_judge:
        judge = cli_judge.strip()
    elif cli_free or (settings.free and not parsed_cli_models):
        judge = settings.free_judge
    else:
        judge = settings.judge
    return members, judge
