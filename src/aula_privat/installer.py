"""Installation, frakobling og status."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, claude_config
from .login import ask_yes_no, run_login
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

COPY_IGNORE = shutil.ignore_patterns(
    ".venv", ".git", ".github", "__pycache__", "*.pyc", ".pytest_cache", "data", "tests", "*.tmp"
)
IS_WINDOWS = sys.platform == "win32"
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
        if item.name in {".venv", ".git", ".github", "data", "tests", "__pycache__"}:
            continue
        target = home / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True, ignore=COPY_IGNORE)
        else:
            shutil.copy2(item, target)


def run_install(
    source: Path | None = None,
    *,
    yes: bool = False,
    skip_login: bool = False,
    beskeder: bool | None = None,
    username: str | None = None,
) -> int:
    home = app_home()
    source = (source or project_root()).resolve()

    print()
    print(f"Aula Privat Assistent {__version__}")
    print("Din egen Aula-assistent i Claude-appen. Alt kører på din egen computer.")
    print()
    print(f"Programmet installeres i: {home}")
    print("Claude-appens opsætning opdateres (der gemmes en sikkerhedskopi først).")
    if not yes and not ask_yes_no("Vil du fortsætte?", True):
        print("Installationen er afbrudt.")
        return 1

    # 1. Programfiler
    _step("1/4  Kopierer programmet")
    if source != home.resolve():
        copy_program(source, home)
        print(f"Kopieret til {home}")
    else:
        print("Programmet ligger allerede det rigtige sted.")

    # 2. Python og pakker
    _step("2/4  Henter Python og de nødvendige pakker (første gang kan tage et par minutter)")
    uv = find_uv()
    if not uv:
        print("Programmet 'uv' blev ikke fundet. Se README.md for, hvordan du installerer det.")
        return 1
    result = subprocess.run(
        [uv, "sync", "--frozen", "--no-dev"], cwd=home, env=_clean_env(), check=False
    )
    python = venv_python(home)
    if result.returncode != 0 or not python.exists():
        print("Kunne ikke installere pakkerne. Tjek internetforbindelsen, og prøv igen.")
        return 1
    print("Python og pakker er klar.")

    # 3. Indstillinger og Claude-appen
    _step("3/4  Indstillinger og Claude-appen")
    settings = load_settings()
    if username:
        settings.mitid_username = username
    if beskeder is None:
        if yes:
            beskeder = settings.beskeder
        else:
            print("Assistenten kan også læse dine Aula-beskeder.")
            print("Beskeder handler ofte om andre børn end dine egne, og det, assistenten")
            print("læser, sendes videre til Claude. Tråde, som Aula har markeret som følsomme,")
            print("bliver aldrig læst.")
            beskeder = ask_yes_no("Må assistenten læse beskeder?", settings.beskeder)
    settings.beskeder = beskeder
    save_settings(settings)
    print(f"Beskeder: {'slået til' if settings.beskeder else 'slået fra'}")

    entry = claude_config.server_entry(python, home)
    try:
        for path in claude_config_files():
            legacy = claude_config.find_legacy(path)
            remove_legacy = False
            if legacy:
                print()
                print("Jeg fandt den tidligere opsætning med @ilenhart/aula-mcp-server.")
                remove_legacy = yes or ask_yes_no("Skal den fjernes, så du ikke har to?", True)
            info = claude_config.install(path, entry, remove_legacy=remove_legacy)
            print(f"Tilføjet til Claude-appen: {path}")
            if info["removed"]:
                print(f"  Fjernet gammel opsætning: {', '.join(info['removed'])}")
            if info["backup"]:
                print(f"  Sikkerhedskopi: {info['backup']}")
    except claude_config.ClaudeConfigError as e:
        print(str(e))
        return 1

    # 4. MitID-login
    _step("4/4  Log ind på Aula med MitID")
    logged_in = ProtectedFileTokenStorage(token_file()).exists()
    if skip_login:
        print("Login springes over. Kør log-ind" + SCRIPT_EXT + " senere.")
    elif logged_in and not ask_yes_no("Du er allerede logget ind. Vil du logge ind igen?", False):
        print("Du forbliver logget ind.")
    else:
        if not run_login():
            print(f"Du kan prøve igen senere med log-ind{SCRIPT_EXT} i {home}")

    _step("Færdig!")
    print("Sådan kommer du i gang:")
    print("  1. Luk Claude-appen helt (på Windows også ved uret nederst til højre),")
    print("     og åbn den igen.")
    print("  2. I Claude: Indstillinger > Privatliv > slå 'Help improve Claude' fra,")
    print("     hvis du ikke vil have, at dine samtaler bruges til træning.")
    print("  3. Skriv fx: 'Hvad skal børnene huske i morgen?'")
    print("     Eller tryk på + i chatfeltet og vælg en af Aula-genvejene.")
    print()
    print(f"Log ind igen:        log-ind{SCRIPT_EXT} i {home}")
    print(f"Fjern det hele:      frakobl{SCRIPT_EXT} i {home}")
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
    home = app_home()
    legacy = legacy_session_dir()

    print()
    print("Frakobl Aula Privat Assistent")
    print()
    print("Det her bliver fjernet:")
    print("  - Aula-assistenten i Claude-appens opsætning (der gemmes en sikkerhedskopi)")
    print("  - Dit gemte Aula-login og dine indstillinger")
    print(f"  - Programmappen {home}")
    if legacy.exists():
        print(f"  - Den gamle opsætnings login i {legacy}")
    print()
    print("Luk Claude-appen helt først (på Windows også ved uret nederst til højre).")
    if not yes and not ask_yes_no("Vil du fortsætte?", False):
        print("Intet er fjernet.")
        return 1

    for path in claude_config_files():
        try:
            info = claude_config.uninstall(path)
        except claude_config.ClaudeConfigError as e:
            print(str(e))
            continue
        if info["removed"]:
            print(f"Fjernet fra Claude-appen: {', '.join(info['removed'])} ({path})")

    ProtectedFileTokenStorage(token_file()).clear_sync()
    settings_file().unlink(missing_ok=True)
    print("Dit gemte Aula-login og dine indstillinger er slettet.")

    if legacy.exists():
        shutil.rmtree(legacy, ignore_errors=True)
        print(f"Slettet {legacy}")

    deferred = False
    if home.exists():
        if IS_WINDOWS and _running_inside(home):
            deferred = True
        else:
            errors: list[str] = []
            shutil.rmtree(home, onexc=lambda _f, p, _e: errors.append(p))
            if errors:
                print("Nogle filer kunne ikke slettes, sandsynligvis fordi Claude-appen kører.")
                print(f"Luk Claude-appen helt, og slet mappen {home} selv.")
            else:
                print(f"Slettet {home}")

    print()
    print("Færdig. Genstart Claude-appen, så forsvinder Aula fra den.")
    if deferred:
        if not yes:
            input("Tryk Enter for at lukke. Programmappen slettes, når vinduet er lukket. ")
        if _schedule_windows_delete(home):
            print(f"{home} bliver slettet om et øjeblik.")
        else:
            print(f"Slet selv mappen {home}.")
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
