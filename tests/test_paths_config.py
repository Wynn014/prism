from pathlib import Path

from prism.config import DEFAULT_JUDGE, DEFAULT_MEMBERS, FREE_JUDGE, load_settings, resolve_run_models
from prism.paths import config_file, default_reports_dir


def test_xdg_defaults(xdg_home):
    assert config_file() == xdg_home["config"] / "prism" / "config.toml"
    assert default_reports_dir() == xdg_home["data"] / "prism" / "reports"


def test_config_file_sets_models_and_output(xdg_home):
    cfg = config_file()
    cfg.parent.mkdir(parents=True)
    cfg.write_text(
        """
[models]
members = ["alpha/one", "beta/two", "gamma/three"]
judge = "judge/model"
free = false

[output]
reports_dir = "~/custom-reports"
copy = true
notify = true

[theme]
source = "ansi"
""",
        encoding="utf-8",
    )
    settings = load_settings()
    assert settings.members == ["alpha/one", "beta/two", "gamma/three"]
    assert settings.judge == "judge/model"
    assert settings.copy is True
    assert settings.notify is True
    assert settings.theme == "ansi"
    assert settings.reports_dir == Path("~/custom-reports").expanduser()


def test_cli_flags_override_config(xdg_home, tmp_path):
    cfg = config_file()
    cfg.parent.mkdir(parents=True)
    cfg.write_text(
        """
[models]
members = ["cfg/a", "cfg/b", "cfg/c"]
judge = "cfg/judge"

[output]
reports_dir = "/tmp/from-config"
copy = false
notify = false

[theme]
source = "ansi"
""",
        encoding="utf-8",
    )
    override_dir = tmp_path / "cli-reports"
    settings = load_settings(cli={
        "models": "cli/a,cli/b,cli/c",
        "judge": "cli/judge",
        "reports_dir": str(override_dir),
        "copy": True,
        "notify": True,
        "theme": "caelestia",
        "mock": True,
    })
    members, judge = resolve_run_models(
        settings, cli_models="cli/a,cli/b,cli/c", cli_judge="cli/judge"
    )
    assert members == ["cli/a", "cli/b", "cli/c"]
    assert judge == "cli/judge"
    assert settings.reports_dir == override_dir
    assert settings.copy is True
    assert settings.notify is True
    assert settings.theme == "caelestia"
    assert settings.mock is True


def test_free_flag_keeps_original_precedence(xdg_home):
    settings = load_settings(cli={"free": True, "models": "x/a,x/b,x/c"})
    members, judge = resolve_run_models(
        settings, cli_models="x/a,x/b,x/c", cli_free=True
    )
    assert members == ["x/a", "x/b", "x/c"]
    assert judge == FREE_JUDGE

    settings = load_settings(cli={"free": True})
    members, judge = resolve_run_models(settings, cli_free=True)
    assert members[0].endswith(":free")
    assert judge == FREE_JUDGE


def test_missing_config_uses_builtin_defaults(xdg_home):
    settings = load_settings()
    assert settings.members == DEFAULT_MEMBERS
    assert settings.judge == DEFAULT_JUDGE
    assert settings.reports_dir == default_reports_dir()
    assert settings.theme == "auto"
