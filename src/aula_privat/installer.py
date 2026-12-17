"""Installation, frakobling og status."""

import asyncio
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, claude_config
from .login import ask_yes_no
from .paths import (
    app_home,
    claude_config_files,
    data_dir,
    legacy_session_dir,
    settings_file,
    token_file,
    venv_python,
)
from .settings import load_settings, save_settings
from .storage import ProtectedFileTokenStorage

SKIP_DIRS = {".venv", ".git", ".github", "data", "tests", "__pycache__", ".pytest_cache", ".ruff_cache"}
COPY_IGNORE = shutil.ignore_patterns(*SKIP_DIRS, "*.pyc", "*.tmp")
IS_WINDOWS = sys.platform == "win32"
REPO_URL = "https://github.com/vintermsi/aula-privat-assistent"
SCRIPT_EXT = ".cmd" if IS_WINDOWS else ".command"


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _line() -> None:
    print("-" * 70)


def _step(text: str) -> None:
    print()
    _line()
    print(text)
    _line()


def find_uv() -> str | None:
    candidates = [os.environ.get("UV"), shutil.which("uv")]
    home_bin = Path.home() / ".local" / "bin" / ("uv.exe" if IS_WINDOWS else "uv")
    candidates.append(str(home_bin) if home_bin.exists() else None)
    return next((c for c in candidates if c and Path(c).exists()), None)


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "PYTHONHOME", "PYTHONPATH"):
        env.pop(key, None)
    return env


def copy_program(source: Path, home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.name in SKIP_DIRS:
            continue
        target = home / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True, ignore=COPY_IGNORE)
        else:
            shutil.copy2(item, target)


def _ok(text: str) -> None:
    print(f"  [OK] {text}")


def _say(text: str = "") -> None:
    print(f"  {text}" if text else "")


def _header(text: str) -> None:
    print()
    print("  " + "-" * 66)
    print(f"  {text}")
    print("  " + "-" * 66)


def _pause(prompt: str) -> None:
    try:
        input(f"  {prompt} ")
    except EOFError:
        pass


def start_menu_dir() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Aula Privat Assistent"


def create_shortcuts(home: Path) -> bool:
    """Læg genveje i Windows' Start-menu, så man let kan logge ind eller fjerne det hele."""
    if not IS_WINDOWS:
        return False
    from .restart import _powershell

    folder = start_menu_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        url_file = folder / "Vejledning.url"
        url_file.write_text(f"[InternetShortcut]\nURL={REPO_URL}#readme\n", encoding="utf-8")
    except OSError:
        return False

    def q(value: Path | str) -> str:
        return "'" + str(value).replace("'", "''") + "'"

    links = [
        ("Log ind på Aula", home / "log-ind.cmd"),
        ("Fjern Aula Privat Assistent", home / "frakobl.cmd"),
    ]
    script = "$s = New-Object -ComObject WScript.Shell; " + "; ".join(
        f"$l = $s.CreateShortcut({q(folder / (name + '.lnk'))}); $l.TargetPath = {q(target)}; "
        f"$l.WorkingDirectory = {q(home)}; $l.Save()"
        for name, target in links
    )
    _powershell(script)
    return all((folder / f"{name}.lnk").exists() for name, _ in links)


def remove_shortcuts() -> None:
    if IS_WINDOWS:
        shutil.rmtree(start_menu_dir(), ignore_errors=True)


def run_install(
    source: Path | None = None,
    *,
    yes: bool = False,
    skip_login: bool = False,
    beskeder: bool | None = None,
    username: str | None = None,
    open_browser: bool = True,
) -> int:
    from . import restart
    from .weblogin import run_page

    home = app_home()
    source = (source or project_root()).resolve()
    updating = venv_python(home).exists()

    print()
    print("  " + "=" * 66)
    print(f"  Aula Privat Assistent {__version__} - installation")
    print("  " + "=" * 66)
    _say()
    _say("Det her sker nu:")
    _say(" 1. Programmet installeres på din computer (1-3 minutter).")
    _say(" 2. Din browser åbner en guide, der tager dig gennem resten:")
    _say("    hvad Claude må se, login med MitID og start af Claude.")
    _say()
    _say("Du skal bruge: Claude-appen på computeren og MitID-appen på telefonen")
    _say("(eller en MitID-kodeviser).")
    _say()
    claude_installed = restart.is_installed() if restart.supported() else True
    if not claude_installed:
        _say("Bemærk: Claude-appen ser ikke ud til at være installeret endnu.")
        _say("Det er helt i orden. Guiden hjælper dig med at hente den.")
        _say()
    if not yes:
        _pause("Tryk Enter for at starte (eller luk vinduet for at stoppe).")

    # --- Trin 1 -----------------------------------------------------------------------
    _header("Trin 1 af 2: Programmet installeres")
    claude_stopped = False
    if updating and restart.is_running():
        _say("Claude-appen lukkes et øjeblik, mens programmet opdateres ...")
        restart.stop()
        claude_stopped = True

    if source != home.resolve():
        copy_program(source, home)
    _ok(f"Programmet ligger i {home}")

    uv = find_uv()
    if not uv:
        _say("Programmet 'uv' blev ikke fundet. Se vejledningen på GitHub, og prøv igen.")
        return 1
    _say("Henter Python og de nødvendige pakker. Første gang kan det tage et par minutter ...")
    result = subprocess.run(
        [uv, "sync", "--frozen", "--no-dev", "--quiet"], cwd=home, env=_clean_env(), check=False
    )
    python = venv_python(home)
    if result.returncode != 0 or not python.exists():
        _say()
        _say("Det lykkedes ikke at hente pakkerne. Tjek din internetforbindelse, og prøv igen.")
        _say("Hvis det bliver ved, så opret en issue på GitHub med teksten herover.")
        if claude_stopped:
            restart.start()
        return 1
    _ok("Python og pakker er klar")

    settings = load_settings()
    if username:
        settings.mitid_username = username
    if beskeder is not None:
        settings.beskeder = beskeder
    save_settings(settings)

    entry = claude_config.server_entry(python, home)
    try:
        for path in claude_config_files():
            info = claude_config.install(path, entry, remove_legacy=True)
            if info["removed"] and any(k != info["key"] for k in info["removed"]):
                _ok("Den gamle Aula-opsætning (@ilenhart/aula-mcp-server) er fjernet")
    except claude_config.ClaudeConfigError as e:
        _say()
        for line in str(e).splitlines():
            _say(line)
        if claude_stopped:
            restart.start()
        return 1
    _ok("Aula er tilføjet til Claude-appen (en sikkerhedskopi af opsætningen er gemt)")
    if create_shortcuts(home):
        _ok("Genveje er lagt i Start-menuen under 'Aula Privat Assistent'")

    # --- Trin 2 -----------------------------------------------------------------------
    if skip_login:
        if claude_stopped:
            restart.start()
        _header("Færdig")
        _say("Guiden er sprunget over. Start Claude-appen igen, og skriv")
        _say("'log mig ind på Aula', når du vil logge ind.")
        return 0

    _header("Trin 2 af 2: Guiden i din browser")
    try:
        done = asyncio.run(
            run_page(
                "guide",
                restart_claude=restart.restart if restart.supported() else None,
                claude_installed=restart.is_installed if restart.supported() else None,
                open_browser=open_browser,
            )
        )
    except KeyboardInterrupt:
        done = False
    if claude_stopped and not restart.is_running():
        restart.start()

    _header("Færdig" if done else "Næsten færdig")
    if done:
        _say("Alt er klar. Du kan lukke dette vindue.")
        _say("Spørg Claude om fx: 'Hvad skal børnene huske i morgen?'")
    else:
        _say("Guiden blev ikke gjort helt færdig. Det er helt i orden:")
        _say(" - Mangler du at logge ind, så skriv 'log mig ind på Aula' i Claude.")
        _say(" - Du kan også bare køre installationen igen.")
    return 0


def _running_inside(home: Path) -> bool:
    try:
        Path(sys.prefix).resolve().relative_to(home.resolve())
        return True
    except ValueError:
        return False


def _schedule_windows_delete(home: Path) -> bool:
    path = str(home)
    if '"' in path or "%" in path:
        return False
    command = f'cmd.exe /d /c ping 127.0.0.1 -n 4 >nul & rmdir /s /q "{path}"'
    flags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    subprocess.Popen(command, creationflags=flags, close_fds=True)  # noqa: S602
    return True


def run_uninstall(*, yes: bool = False) -> int:
    from . import restart

    home = app_home()
    legacy = legacy_session_dir()

    print()
    print("  " + "=" * 66)
    print("  Frakobl Aula Privat Assistent")
    print("  " + "=" * 66)
    _say()
    _say("Det her bliver fjernet:")
    _say(" - Aula i Claude-appen (der gemmes en sikkerhedskopi af opsætningen)")
    _say(" - Dit gemte Aula-login og dine indstillinger")
    _say(f" - Programmappen {home}")
    if legacy.exists():
        _say(f" - Login fra den gamle opsætning i {legacy}")
    _say()
    _say("Claude-appen lukkes et øjeblik og åbnes igen bagefter.")
    _say()
    if not yes and not ask_yes_no("  Vil du fjerne det hele?", False):
        _say("Intet er fjernet.")
        return 1

    claude_was_running = restart.is_running()
    if claude_was_running:
        _say("Lukker Claude-appen ...")
        restart.stop()

    for path in claude_config_files():
        try:
            info = claude_config.uninstall(path)
        except claude_config.ClaudeConfigError as e:
            _say(str(e))
            continue
        if info["removed"]:
            _ok("Aula er fjernet fra Claude-appen")

    ProtectedFileTokenStorage(token_file()).clear_sync()
    settings_file().unlink(missing_ok=True)
    _ok("Dit gemte Aula-login og dine indstillinger er slettet")
    if IS_WINDOWS and start_menu_dir().exists():
        remove_shortcuts()
        _ok("Genvejene i Start-menuen er fjernet")

    if legacy.exists():
        shutil.rmtree(legacy, ignore_errors=True)
        _ok(f"Slettet {legacy}")

    deferred = False
    if home.exists():
        if IS_WINDOWS and _running_inside(home):
            deferred = True
        else:
            errors: list[str] = []
            shutil.rmtree(home, onexc=lambda _f, p, _e: errors.append(p))
            if errors:
                _say("Nogle filer kunne ikke slettes. Genstart computeren, og slet mappen selv:")
                _say(f"  {home}")
            else:
                _ok(f"Slettet {home}")

    if claude_was_running:
        restart.start()
        _ok("Claude-appen er startet igen uden Aula")

    _say()
    _say("Færdig. Aula Privat Assistent er fjernet.")
    if deferred:
        if not yes:
            _pause("Tryk Enter for at lukke vinduet.")
        if not _schedule_windows_delete(home):
            _say(f"Slet selv mappen {home}.")
    return 0


def run_status() -> int:
    home = app_home()
    settings = load_settings()
    print(f"Aula Privat Assistent {__version__}")
    print(f"Programmappe:  {home} ({'findes' if home.exists() else 'findes ikke'})")
    print(f"Python:        {'klar' if venv_python(home).exists() else 'ikke installeret'}")
    print(f"MitID-bruger:  {settings.mitid_username or '(ikke sat)'}")
    print(f"Logget ind:    {'ja' if ProtectedFileTokenStorage(token_file()).exists() else 'nej'}")
    print(f"Beskeder:      {'slået til' if settings.beskeder else 'slået fra'}")
    for path in claude_config_files():
        keys = claude_config.status(path)
        print(f"Claude-appen:  {', '.join(keys) if keys else 'ikke tilføjet'} ({path})")
    print(f"Data:          {data_dir(home)}")
    return 0


def set_messages(enabled: bool) -> int:
    settings = load_settings()
    settings.beskeder = enabled
    save_settings(settings)
    print(f"Beskeder er nu {'slået til' if enabled else 'slået fra'}.")
    print("Genstart Claude-appen helt, før ændringen virker.")
    return 0
