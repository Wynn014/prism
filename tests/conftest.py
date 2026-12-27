import os
from pathlib import Path

import pytest


@pytest.fixture
def xdg_home(tmp_path, monkeypatch):
    config = tmp_path / "config"
    data = tmp_path / "data"
    state = tmp_path / "state"
    config.mkdir()
    data.mkdir()
    state.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    return {"config": config, "data": data, "state": state, "root": tmp_path}


@pytest.fixture
def caelestia_scheme(xdg_home):
    path = Path(xdg_home["state"]) / "caelestia" / "scheme.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        """{
  "name": "dynamic",
  "flavour": "default",
  "mode": "dark",
  "variant": "tonalspot",
  "colours": {
    "primary": "fbb1d8",
    "secondary": "dfbecd",
    "tertiary": "f3ba9c",
    "error": "ffb4ab",
    "success": "b5ccba",
    "outline": "9c8d93",
    "term1": "fe45a7",
    "term2": "ffbac0",
    "term3": "ffdee3",
    "term4": "b3a2d5",
    "term5": "e491bd",
    "term6": "ffba93"
  }
}
""",
        encoding="utf-8",
    )
    return path
