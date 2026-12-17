"""Tilføjer og fjerner assistenten i Claude-appens opsætningsfil."""

import datetime
import json
import os
import shutil
from pathlib import Path
from typing import Any

SERVER_KEY = "aula-privat"
MARKER_ENV = "AULA_PRIVAT_ASSISTENT"
LEGACY_PACKAGE = "@ilenhart/aula-mcp-server"


class ClaudeConfigError(Exception):
    pass


def server_entry(python: Path, home: Path) -> dict[str, Any]:
    return {
        "command": str(python),
        "args": ["-m", "aula_privat.server"],
        "env": {
            "AULA_PRIVAT_HOME": str(home),
            "PYTHONUTF8": "1",
            MARKER_ENV: "1",
        },
    }


def is_ours(entry: Any) -> bool:
    return isinstance(entry, dict) and (entry.get("env") or {}).get(MARKER_ENV) == "1"


def is_legacy(entry: Any) -> bool:
    """Den manuelle opsætning med @ilenhart/aula-mcp-server fra før."""
    return isinstance(entry, dict) and LEGACY_PACKAGE in json.dumps(entry.get("args") or [])


def load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ClaudeConfigError(
            f"Claude-appens opsætningsfil kan ikke læses (linje {e.lineno}): {path}\n"
            "Ret eller slet filen, og kør installationen igen."
        ) from e
    if not isinstance(data, dict):
        raise ClaudeConfigError(f"Claude-appens opsætningsfil har et uventet format: {path}")
    return data


def backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def find_legacy(path: Path) -> list[str]:
    servers = load(path).get("mcpServers") or {}
    return [k for k, v in servers.items() if is_legacy(v)] if isinstance(servers, dict) else []


def install(path: Path, entry: dict[str, Any], *, remove_legacy: bool) -> dict[str, Any]:
    data = load(path)
    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise ClaudeConfigError(f"'mcpServers' i {path} har et uventet format.")

    removed = []
    for key in list(servers):
        if is_ours(servers[key]) or (remove_legacy and is_legacy(servers[key])):
            removed.append(key)
            del servers[key]

    key = SERVER_KEY
    n = 2
    while key in servers:  # en anden server hedder tilfældigvis det samme
        key = f"{SERVER_KEY}-{n}"
        n += 1
    servers[key] = entry
    data["mcpServers"] = servers

    saved = backup(path)
    _write(path, data)
    return {"key": key, "removed": removed, "backup": saved}


def uninstall(path: Path, *, include_legacy: bool = True) -> dict[str, Any]:
    if not path.exists():
        return {"removed": [], "backup": None}
    data = load(path)
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        return {"removed": [], "backup": None}
    removed = [
        k for k, v in servers.items() if is_ours(v) or (include_legacy and is_legacy(v))
    ]
    if not removed:
        return {"removed": [], "backup": None}
    for key in removed:
        del servers[key]
    saved = backup(path)
    _write(path, data)
    return {"removed": removed, "backup": saved}


def status(path: Path) -> list[str]:
    try:
        servers = load(path).get("mcpServers") or {}
    except ClaudeConfigError:
        return []
    return [k for k, v in servers.items() if is_ours(v)] if isinstance(servers, dict) else []
