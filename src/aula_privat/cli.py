"""Kommandoen aula-privat."""

import argparse
import sys
from pathlib import Path


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if sys.platform == "win32":
        # Slå farver og markørstyring til i Windows' kommandovindue, så
        # MitID-QR-koden kan tegnes på samme sted.
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:  # noqa: BLE001
            pass


def _yes_no(value: str) -> bool:
    value = value.strip().lower()
    if value in {"ja", "j", "til", "on", "yes", "true", "1"}:
        return True
    if value in {"nej", "n", "fra", "off", "no", "false", "0"}:
        return False
    raise argparse.ArgumentTypeError("brug ja eller nej")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="aula-privat", description="Din egen Aula-assistent i Claude-appen."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("install", help="installer eller opdater assistenten")
    p.add_argument("--source", type=Path, help="mappen med programmet (standard: denne)")
    p.add_argument("--yes", action="store_true", help="spørg ikke om noget")
    p.add_argument("--skip-login", action="store_true", help="spring guiden og MitID-login over")
    p.add_argument("--beskeder", type=_yes_no, help="ja/nej: må assistenten læse beskeder")
    p.add_argument("--mitid-brugernavn", dest="username", help="dit MitID-brugernavn")
    p.add_argument("--no-browser", action="store_true", help="åbn ikke browseren automatisk")

    p = sub.add_parser("login", help="log ind på Aula med MitID (åbner browseren)")
    p.add_argument("--terminal", action="store_true", help="vis QR-koden i terminalen i stedet")
    sub.add_parser("logout", help="slet dit gemte Aula-login")
    p = sub.add_parser("uninstall", help="fjern assistenten og dit login")
    p.add_argument("--yes", action="store_true", help="spørg ikke om noget")
    sub.add_parser("status", help="vis status")
    p = sub.add_parser("beskeder", help="slå læsning af beskeder til eller fra")
    p.add_argument("value", type=_yes_no, metavar="til|fra")
    sub.add_parser("server", help="start MCP-serveren (bruges af Claude-appen)")

    args = parser.parse_args(argv)

    if args.command == "server":
        from .server import main as server_main

        server_main()
        return 0

    _utf8_console()
    from . import installer, login

    if args.command == "install":
        return installer.run_install(
            args.source,
            yes=args.yes,
            skip_login=args.skip_login,
            beskeder=args.beskeder,
            username=args.username,
            open_browser=not args.no_browser,
        )
    if args.command == "login":
        ok = login.run_login() if args.terminal else login.run_browser_login()
        return 0 if ok else 1
    if args.command == "logout":
        removed = login.run_logout()
        print("Dit Aula-login er slettet." if removed else "Du var ikke logget ind.")
        return 0
    if args.command == "uninstall":
        return installer.run_uninstall(yes=args.yes)
    if args.command == "status":
        return installer.run_status()
    if args.command == "beskeder":
        return installer.set_messages(args.value)
    return 2


if __name__ == "__main__":
    sys.exit(main())
