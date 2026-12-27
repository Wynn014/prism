from prism.theme import ansi_theme, resolve_theme


def test_ansi_fallback_when_caelestia_missing(xdg_home, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    theme = resolve_theme("auto")
    assert theme.source == "ansi"
    assert theme.members == ansi_theme().members
    assert theme.title == "blue"


def test_caelestia_scheme_is_used_when_present(xdg_home, caelestia_scheme, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    theme = resolve_theme("auto")
    assert theme.source == "caelestia"
    assert theme.members[0] == "#fbb1d8"
    assert theme.error == "#ffb4ab"
    assert theme.title == "#fbb1d8"


def test_caelestia_mode_falls_back_to_ansi(xdg_home, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    theme = resolve_theme("caelestia")
    assert theme.source == "ansi"


def test_ansi_mode_ignores_caelestia(xdg_home, caelestia_scheme, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    theme = resolve_theme("ansi")
    assert theme.source == "ansi"
    assert theme.members[0] == "magenta"


def test_no_color_disables_theme(xdg_home, caelestia_scheme, monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    theme = resolve_theme("auto")
    assert theme.no_color is True
    assert theme.source == "none"


def test_broken_caelestia_scheme_falls_back(xdg_home, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    path = xdg_home["state"] / "caelestia" / "scheme.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    theme = resolve_theme("auto")
    assert theme.source == "ansi"
