import json
from pathlib import Path

import pytest

from aula_privat import claude_config

ENTRY = claude_config.server_entry(Path("/x/python"), Path("/x/home"))
LEGACY = {
    "command": "npx",
    "args": ["-y", "@ilenhart/aula-mcp-server@1.0.2"],
    "env": {"AULA_CHILD_NAME": "Emma"},
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_install_into_missing_file(tmp_path):
    path = tmp_path / "Claude" / "claude_desktop_config.json"
    info = claude_config.install(path, ENTRY, remove_legacy=False)
    assert info["key"] == "aula-privat"
    assert info["backup"] is None
    assert _read(path) == {"mcpServers": {"aula-privat": ENTRY}}


def test_install_keeps_other_settings_and_makes_backup(tmp_path):
    path = tmp_path / "claude_desktop_config.json"
    original = {"mcpServers": {"filer": {"command": "x"}}, "preferences": {"a": 1}}
    path.write_text(json.dumps(original), encoding="utf-8")
    info = claude_config.install(path, ENTRY, remove_legacy=False)
    data = _read(path)
    assert data["preferences"] == {"a": 1}
    assert data["mcpServers"]["filer"] == {"command": "x"}
    assert data["mcpServers"]["aula-privat"] == ENTRY
    assert json.loads(info["backup"].read_text()) == original


def test_reinstall_replaces_own_entry(tmp_path):
    path = tmp_path / "c.json"
    claude_config.install(path, ENTRY, remove_legacy=False)
    claude_config.install(path, ENTRY, remove_legacy=False)
    assert list(_read(path)["mcpServers"]) == ["aula-privat"]


def test_legacy_entry_removed_only_when_asked(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"mcpServers": {"aula": LEGACY}}), encoding="utf-8")
    assert claude_config.find_legacy(path) == ["aula"]
    claude_config.install(path, ENTRY, remove_legacy=False)
    assert set(_read(path)["mcpServers"]) == {"aula", "aula-privat"}
    info = claude_config.install(path, ENTRY, remove_legacy=True)
    assert sorted(info["removed"]) == ["aula", "aula-privat"]
    assert set(_read(path)["mcpServers"]) == {"aula-privat"}


def test_name_clash_with_someone_elses_server(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"mcpServers": {"aula-privat": {"command": "andet"}}}))
    info = claude_config.install(path, ENTRY, remove_legacy=False)
    assert info["key"] == "aula-privat-2"
    assert _read(path)["mcpServers"]["aula-privat"] == {"command": "andet"}


def test_file_saved_by_notepad_with_bom(tmp_path):
    path = tmp_path / "c.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"mcpServers": {}}).encode())
    claude_config.install(path, ENTRY, remove_legacy=False)
    assert "aula-privat" in _read(path)["mcpServers"]


def test_broken_file_is_not_overwritten(tmp_path):
    path = tmp_path / "c.json"
    path.write_text('{"mcpServers": {', encoding="utf-8")
    with pytest.raises(claude_config.ClaudeConfigError):
        claude_config.install(path, ENTRY, remove_legacy=False)
    assert path.read_text(encoding="utf-8") == '{"mcpServers": {'


def test_uninstall_removes_ours_and_legacy_only(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(
        json.dumps({"mcpServers": {"aula": LEGACY, "aula-privat": ENTRY, "filer": {"command": "x"}}})
    )
    info = claude_config.uninstall(path)
    assert sorted(info["removed"]) == ["aula", "aula-privat"]
    assert _read(path)["mcpServers"] == {"filer": {"command": "x"}}
    assert claude_config.uninstall(path)["removed"] == []


def test_uninstall_without_file(tmp_path):
    assert claude_config.uninstall(tmp_path / "nej.json")["removed"] == []
