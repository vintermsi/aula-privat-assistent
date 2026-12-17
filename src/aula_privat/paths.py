"""Hvor programmet, dit login og Claude-appens opsætning ligger."""

import os
import sys
from pathlib import Path

APP_DIR_NAME = "AulaPrivatAssistent"


def app_home() -> Path:
    """Mappen, hvor assistenten installeres. Kan ændres med AULA_PRIVAT_HOME."""
    override = os.environ.get("AULA_PRIVAT_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def data_dir(home: Path | None = None) -> Path:
    return (home or app_home()) / "data"


def token_file(home: Path | None = None) -> Path:
    return data_dir(home) / "login.bin"


def settings_file(home: Path | None = None) -> Path:
    return data_dir(home) / "indstillinger.json"


def venv_python(home: Path | None = None) -> Path:
    root = (home or app_home()) / ".venv"
    if sys.platform == "win32":
        return root / "Scripts" / "python.exe"
    return root / "bin" / "python"


def legacy_session_dir() -> Path:
    """Mappen, som den tidligere opsætning (@ilenhart/aula-mcp-server) brugte."""
    return Path.home() / ".aula-mcp"


def claude_config_files() -> list[Path]:
    """Claude-appens opsætningsfil(er). Kan ændres med AULA_PRIVAT_CLAUDE_CONFIG.

    På Windows kan Claude-appen ligge to steder: den almindelige installation
    bruger %APPDATA%\\Claude, mens en installation fra Microsoft Store kan bruge
    en mappe under %LOCALAPPDATA%\\Packages. Vi skriver til dem, der findes.
    """
    override = os.environ.get("AULA_PRIVAT_CLAUDE_CONFIG")
    if override:
        return [Path(override)]

    name = "claude_desktop_config.json"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        candidates = [Path(appdata) / "Claude" / name]
        packages = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        packages = packages / "Packages"
        if packages.is_dir():
            for pkg in sorted(packages.glob("Claude_*")):
                candidates.append(pkg / "LocalCache" / "Roaming" / "Claude" / name)
        existing = [c for c in candidates if c.parent.is_dir()]
        return existing or candidates[:1]
    if sys.platform == "darwin":
        return [Path.home() / "Library" / "Application Support" / "Claude" / name]
    return [Path.home() / ".config" / "Claude" / name]
