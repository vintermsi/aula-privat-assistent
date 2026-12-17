"""Log ind på Aula med MitID fra din egen computer."""

import asyncio

from aula.auth.exceptions import PrivateOrganisationError
from aula.auth_flow import authenticate_and_create_client
from aula.utils.qr import TerminalQRDisplay

from .paths import token_file
from .settings import Settings, load_settings, save_settings
from .storage import ProtectedFileTokenStorage

QR_HEADER = """\
Åbn MitID-appen, tryk på QR-scanneren, og hold kameraet roligt på koden herunder.
Koden består af to halvdele, der skifter plads. Hold telefonen stille, indtil
appen har læst begge. Derefter beder appen dig godkende."""


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer or default


def ask_yes_no(prompt: str, default: bool) -> bool:
    hint = "J/n" if default else "j/N"
    while True:
        answer = input(f"{prompt} ({hint}): ").strip().lower()
        if not answer:
            return default
        if answer in {"j", "ja", "y", "yes"}:
            return True
        if answer in {"n", "nej", "no"}:
            return False
        print("Svar j eller n.")


def ask_username(settings: Settings) -> str:
    print()
    print("Dit MitID-brugernavn er det, du skriver, når du logger ind med MitID.")
    print("Du kan se det på mitid.dk. Det er ikke dit Aula-brugernavn.")
    while True:
        name = ask("MitID-brugernavn", settings.mitid_username)
        if name:
            return name
        print("Skriv dit MitID-brugernavn.")


async def _choose_identity(identities: list[str]) -> int:
    print()
    print("Din MitID har flere identiteter. Hvilken vil du bruge til Aula?")
    for i, name in enumerate(identities, 1):
        print(f"  {i}. {name}")
    while True:
        answer = await asyncio.to_thread(input, "Skriv nummeret: ")
        if answer.strip().isdigit() and 1 <= int(answer) <= len(identities):
            return int(answer) - 1
        print(f"Skriv et tal fra 1 til {len(identities)}.")


def _show_otp(code: str) -> None:
    print()
    print(f"MitID-appen beder om en kode. Skriv denne kode i appen: {code}")
    print()


async def _login(settings: Settings) -> list[str]:
    storage = ProtectedFileTokenStorage(token_file())
    display = TerminalQRDisplay(
        header=QR_HEADER,
        part_label="QR-kode {part} af 2:",
        done_message="MitID-appen har læst koden. Godkend nu login i appen.",
    )
    try:
        client = await authenticate_and_create_client(
            settings.mitid_username,
            storage,
            on_qr_codes=display.show,
            on_qr_done=display.done,
            on_otp_code=_show_otp,
            on_identity_selected=_choose_identity,
            force_login=True,
            private_organisation=settings.privat_organisation,
        )
    finally:
        display.stop()
    async with client:
        profile = await client.get_profile()
        return [c.name for c in profile.children]


def run_browser_login() -> bool:
    """Log ind på en side i browseren. Returnerer True, hvis det lykkedes."""
    from .weblogin import run_page

    print()
    print("Log ind på Aula med MitID")
    try:
        return asyncio.run(run_page("login"))
    except KeyboardInterrupt:
        print()
        print("Login afbrudt.")
        return False


def run_login(*, ask_for_username: bool = True) -> bool:
    """Log ind i terminalen (reserve). Returnerer True, hvis det lykkedes."""
    settings = load_settings()
    if ask_for_username or not settings.mitid_username:
        settings.mitid_username = ask_username(settings)
        save_settings(settings)

    print()
    print("Starter MitID-login ...")
    for _attempt in range(2):
        try:
            children = asyncio.run(_login(settings))
        except RuntimeError as e:
            if isinstance(e.__cause__, PrivateOrganisationError) and not settings.privat_organisation:
                print()
                print("Din MitID er knyttet til en privat organisation. Jeg prøver igen på den måde.")
                settings.privat_organisation = True
                save_settings(settings)
                continue
            print()
            print(f"Login lykkedes ikke: {e}")
            return False
        except KeyboardInterrupt:
            print()
            print("Login afbrudt.")
            return False
        except Exception as e:  # noqa: BLE001
            print()
            print(f"Login lykkedes ikke ({type(e).__name__}): {e}")
            return False
        print()
        print("Du er logget ind.")
        if children:
            print("Børn i Aula: " + ", ".join(children))
        return True
    return False


def run_logout() -> bool:
    return ProtectedFileTokenStorage(token_file()).clear_sync()
