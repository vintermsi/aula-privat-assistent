"""Luk og start Claude-appen, så den opdager Aula."""

import subprocess
import sys
import time
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def _run(command: list[str], timeout: float = 30) -> subprocess.CompletedProcess:
    kwargs = {}
    if IS_WINDOWS:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        command, capture_output=True, text=True, timeout=timeout, check=False, **kwargs
    )


def _powershell(script: str) -> str:
    try:
        result = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
    except (OSError, subprocess.SubprocessError):
        return ""
    return (result.stdout or "").strip()


def supported() -> bool:
    return IS_WINDOWS or IS_MAC


def is_running() -> bool:
    try:
        if IS_WINDOWS:
            out = _run(["tasklist", "/FI", "IMAGENAME eq Claude.exe", "/NH"]).stdout or ""
            return "claude.exe" in out.lower()
        if IS_MAC:
            return _run(["pgrep", "-x", "Claude"]).returncode == 0
    except (OSError, subprocess.SubprocessError):
        pass
    return False


def is_installed() -> bool:
    """Er Claude-appen installeret på computeren? (Bedste gæt.)"""
    if is_running():
        return True
    if IS_MAC:
        apps = (Path("/Applications/Claude.app"), Path.home() / "Applications" / "Claude.app")
        return any(p.exists() for p in apps)
    if IS_WINDOWS:
        import os

        local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        if (local / "AnthropicClaude").is_dir():
            return True
        found = _powershell(
            "if (Get-StartApps | Where-Object { $_.Name -eq 'Claude' }) { 'ja' } "
            "elseif (Get-AppxPackage -Name '*Claude*' -ErrorAction SilentlyContinue) { 'ja' }"
        )
        return found.strip() == "ja"
    return False


def _windows_exe() -> str:
    return _powershell(
        "(Get-Process -Name Claude -ErrorAction SilentlyContinue | "
        "Where-Object Path | Select-Object -First 1).Path"
    )


def stop() -> None:
    try:
        if IS_WINDOWS:
            _run(["taskkill", "/IM", "Claude.exe", "/F", "/T"])
        elif IS_MAC:
            _run(["osascript", "-e", 'tell application "Claude" to quit'])
            for _ in range(30):
                if not is_running():
                    break
                time.sleep(0.5)
            else:
                _run(["pkill", "-x", "Claude"])
    except (OSError, subprocess.SubprocessError):
        pass
    for _ in range(20):
        if not is_running():
            break
        time.sleep(0.5)


def start(exe_hint: str = "") -> bool:
    try:
        if IS_MAC:
            return _run(["open", "-a", "Claude"]).returncode == 0
        if not IS_WINDOWS:
            return False
        app_id = _powershell(
            "(Get-StartApps | Where-Object { $_.Name -eq 'Claude' } | Select-Object -First 1).AppID"
        )
        if app_id:
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"])  # noqa: S607
            return True
        if exe_hint and "windowsapps" not in exe_hint.lower():
            exe = Path(exe_hint)
            stub = exe.parent.parent / exe.name
            if exe.parent.name.lower().startswith("app-") and stub.exists():
                exe = stub
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
                subprocess, "CREATE_NEW_PROCESS_GROUP", 0
            )
            subprocess.Popen([str(exe)], creationflags=flags, close_fds=True)
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    return False


def restart() -> tuple[bool, str]:
    """Genstart (eller start) Claude-appen. Returnerer (lykkedes, besked)."""
    if not supported():
        return False, "Start Claude-appen igen selv."
    was_running = is_running()
    exe = _windows_exe() if (IS_WINDOWS and was_running) else ""
    if was_running:
        stop()
        time.sleep(1.5)
    if start(exe):
        verb = "genstartet" if was_running else "startet"
        return True, f"Claude-appen er {verb}. Det kan tage et øjeblik, før den er klar."
    if was_running:
        return False, "Claude-appen er lukket. Åbn den igen fra Start-menuen eller Dock."
    return False, "Åbn Claude-appen fra Start-menuen eller Dock."
