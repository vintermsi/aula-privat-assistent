import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Hver test får sin egen programmappe og sin egen Claude-opsætning."""
    home = tmp_path / "home"
    monkeypatch.setenv("AULA_PRIVAT_HOME", str(home))
    monkeypatch.setenv("AULA_PRIVAT_CLAUDE_CONFIG", str(tmp_path / "claude" / "claude_desktop_config.json"))
    monkeypatch.setenv("HOME", str(tmp_path / "userhome"))
    return home
