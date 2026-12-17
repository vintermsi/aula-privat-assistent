"""Guiden og MitID-login, vist som en lille side i din browser.

Siden kører kun på din egen computer (127.0.0.1) på en tilfældig port og med en
tilfældig nøgle i adressen. QR-koden vises kun her og sendes ikke til Claude.

Der er to udgaver:
* "guide": hele opsætningen trin for trin (bruges af installationen)
* "login": kun MitID-login (bruges af log-ind og af Claude via aula_log_ind)
"""

import asyncio
import inspect
import json
import os
import secrets
import subprocess
import sys
from collections.abc import Awaitable, Callable
from typing import Any

from aula.auth.exceptions import (
    MitIDTimeoutError,
    PasswordInvalidError,
    PrivateOrganisationError,
    SecurityCheckError,
    TokenInvalidError,
)
from aula.auth_flow import authenticate_and_create_client

from .paths import token_file
from .settings import Settings, load_settings, save_settings
from .storage import ProtectedFileTokenStorage

TIMEOUT_SECONDS = 30 * 60
MAX_BODY = 10_000

STATE_TEXT = {
    "klar": "Klar til login",
    "starter": "Forbinder til MitID ...",
    "qr": "Scan QR-koden med MitID-appen",
    "kode": "Skriv koden i MitID-appen",
    "godkend": "Godkend login i MitID-appen",
    "identitet": "Vælg identitet",
    "kodeviser": "Skriv koden fra kodeviseren og din adgangskode",
    "faerdig": "Du er logget ind",
    "fejl": "Login lykkedes ikke",
    "udloebet": "Siden er lukket",
}


def qr_svg(qr: Any) -> str:
    """Tegn en QR-kode (qrcode.QRCode) som SVG."""
    matrix = qr.get_matrix()
    size = len(matrix)
    parts = []
    for y, row in enumerate(matrix):
        x = 0
        while x < size:
            if row[x]:
                start = x
                while x < size and row[x]:
                    x += 1
                parts.append(f"M{start} {y}h{x - start}v1h-{x - start}z")
            else:
                x += 1
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'shape-rendering="crispEdges"><rect width="{size}" height="{size}" fill="#fff"/>'
        f'<path d="{"".join(parts)}" fill="#000"/></svg>'
    )


def open_url(url: str) -> bool:
    """Åbn en adresse i standardbrowseren uden at skrive noget til stdout."""
    try:
        if sys.platform == "win32":
            os.startfile(url)  # noqa: S606
            return True
        command = ["open", url] if sys.platform == "darwin" else ["xdg-open", url]
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def friendly_error(error: BaseException) -> str:
    cause = error.__cause__
    if isinstance(cause, TokenInvalidError):
        return "Koden fra kodeviseren blev afvist. Tryk på knappen på kodeviseren for en ny kode, og prøv igen."
    if isinstance(cause, PasswordInvalidError):
        return "MitID afviste adgangskoden. Tjek den, og prøv igen."
    if isinstance(cause, MitIDTimeoutError):
        return "Login tog for lang tid. Prøv igen, og godkend i MitID-appen inden for et par minutter."
    if isinstance(cause, SecurityCheckError):
        return (
            "Login blev stoppet, fordi din internetforbindelse ikke ser dansk ud (fx VPN eller "
            "udlandet). Slå en eventuel VPN fra, og prøv igen."
        )
    text = str(error)
    lowered = text.lower()
    if "danish ip" in lowered or "security-check" in lowered or "security check" in lowered:
        return (
            "Login blev stoppet, fordi din internetforbindelse ikke ser dansk ud (fx VPN eller "
            "udlandet). Slå en eventuel VPN fra, og prøv igen."
        )
    if "could not reach" in lowered or "network" in lowered or "connect" in lowered:
        return "Kunne ikke få forbindelse til MitID. Tjek din internetforbindelse, og prøv igen."
    if "timeout" in lowered or "timed out" in lowered or "expired" in lowered:
        return "Login tog for lang tid. Prøv igen, og godkend i MitID-appen inden for et par minutter."
    if "cancel" in lowered or "rejected" in lowered or "afvist" in lowered:
        return "Login blev afvist i MitID-appen. Prøv igen."
    if "user" in lowered and ("not found" in lowered or "unknown" in lowered):
        return "MitID kender ikke det brugernavn. Tjek stavningen, og prøv igen."
    return f"Login lykkedes ikke. Prøv igen. (Teknisk besked: {text[:200]})"


class LocalPage:
    """Én side i browseren. Start den med start(), og luk den med close()."""

    def __init__(
        self,
        *,
        mode: str = "login",
        on_login: Callable[[], Awaitable[None] | None] | None = None,
        restart_claude: Callable[[], tuple[bool, str]] | None = None,
        claude_installed: Callable[[], bool] | None = None,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        if mode not in {"guide", "login"}:
            raise ValueError(mode)
        self.mode = mode
        self.token = secrets.token_urlsafe(18)
        self.port: int | None = None
        self.state = "klar"
        self.message = ""
        self.qr: list[str] = []
        self.qr_version = 0
        self.otp: str | None = None
        self.identities: list[str] = []
        self.children: list[str] = []
        self.guide_done = False
        self._identity_future: asyncio.Future[int] | None = None
        self._task: asyncio.Task | None = None
        self._watchdog: asyncio.Task | None = None
        self._server: asyncio.Server | None = None
        self._finished = asyncio.Event()
        self._on_login = on_login
        self._restart_claude = restart_claude
        self._claude_installed = claude_installed
        self.claude_installed: bool | None = None
        self._digits_future: asyncio.Future[str] | None = None
        self._password: str | None = None
        self._timeout = timeout

    # --- livscyklus -----------------------------------------------------------------

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/{self.token}/"

    @property
    def active(self) -> bool:
        return self._server is not None and not self._finished.is_set()

    async def start(self) -> str:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]
        self._watchdog = asyncio.get_running_loop().create_task(self._expire())
        await self.check_claude()
        return self.url

    async def check_claude(self) -> None:
        if self._claude_installed is not None:
            try:
                self.claude_installed = await asyncio.to_thread(self._claude_installed)
            except Exception:  # noqa: BLE001
                self.claude_installed = None

    async def _expire(self) -> None:
        await asyncio.sleep(self._timeout)
        if self.state != "faerdig" or self.mode == "guide":
            self.state = "udloebet"
            self.message = "Siden er lukket, fordi der gik for lang tid."
        await self.close()

    async def close(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
        if self._watchdog and not self._watchdog.done() and self._watchdog is not asyncio.current_task():
            self._watchdog.cancel()
        server, self._server = self._server, None
        if server is not None:
            server.close()
            try:
                await asyncio.wait_for(server.wait_closed(), 2)
            except (TimeoutError, asyncio.CancelledError):
                pass
        self._finished.set()

    def status(self) -> dict[str, Any]:
        settings = load_settings()
        return {
            "mode": self.mode,
            "state": self.state,
            "titel": STATE_TEXT.get(self.state, ""),
            "besked": self.message,
            "qr": self.qr,
            "qr_version": self.qr_version,
            "kode": self.otp,
            "identiteter": self.identities,
            "boern": self.children,
            "brugernavn": settings.mitid_username,
            "beskeder": settings.beskeder,
            "logget_ind": ProtectedFileTokenStorage(token_file()).exists(),
            "kan_genstarte_claude": self._restart_claude is not None,
            "claude_installeret": self.claude_installed,
            "metode": settings.mitid_metode,
            "platform": "mac" if sys.platform == "darwin" else "windows",
        }

    # --- selve login ------------------------------------------------------------------

    def begin(self, username: str, method: str = "app") -> str | None:
        """Start login. Returnerer en fejltekst, hvis det ikke kan startes."""
        username = (username or "").strip()
        method = "kodeviser" if method == "kodeviser" else "app"
        if not username:
            return "Skriv dit MitID-brugernavn."
        if len(username) > 100:
            return "Brugernavnet er for langt."
        if self._task and not self._task.done():
            return None
        settings = load_settings()
        settings.mitid_username = username
        settings.mitid_metode = method
        save_settings(settings)
        self._password = None
        self.state, self.message, self.qr, self.otp = "starter", "", [], None
        self.identities, self.children = [], []
        self._task = asyncio.get_running_loop().create_task(self._run(settings))
        return None

    def choose_identity(self, index: int) -> str | None:
        future = self._identity_future
        if future is None or future.done():
            return "Der er ingen identitet at vælge lige nu."
        if not 0 <= index < len(self.identities):
            return "Ugyldigt valg."
        future.set_result(index)
        return None

    def submit_code_display(self, code: str, password: str) -> str | None:
        future = self._digits_future
        if future is None or future.done():
            return "Login venter ikke på en kode lige nu. Tryk Log ind igen."
        code = "".join(ch for ch in str(code) if ch.isdigit())
        if len(code) != 6:
            return "Koden fra kodeviseren skal være 6 cifre."
        if not password:
            return "Skriv din MitID-adgangskode."
        self._password = str(password)
        future.set_result(code)
        return None

    async def _run(self, settings: Settings) -> None:
        for _attempt in range(2):
            try:
                self.children = await self._login_once(settings)
            except asyncio.CancelledError:
                raise
            except RuntimeError as e:
                if isinstance(e.__cause__, PrivateOrganisationError) and not settings.privat_organisation:
                    settings.privat_organisation = True
                    save_settings(settings)
                    self.state = "starter"
                    continue
                self._fail(e)
                return
            except Exception as e:  # noqa: BLE001
                self._fail(e)
                return
            self.state, self.qr, self.otp, self.message = "faerdig", [], None, ""
            if self._on_login is not None:
                result = self._on_login()
                if inspect.isawaitable(result):
                    await result
            if self.mode == "login":
                # Lad siden nå at vise "Du er logget ind", før serveren lukkes.
                asyncio.get_running_loop().call_later(
                    30, lambda: asyncio.ensure_future(self.close())
                )
            return

    def _fail(self, error: BaseException) -> None:
        self._password = None
        self.state, self.qr, self.otp = "fejl", [], None
        self.message = friendly_error(error)

    async def _login_once(self, settings: Settings) -> list[str]:
        loop = asyncio.get_running_loop()

        def on_qr(qr1: Any, qr2: Any) -> None:
            self.qr = [qr_svg(qr1), qr_svg(qr2)]
            self.qr_version += 1
            self.state = "qr"

        def on_qr_done() -> None:
            self.qr = []
            self.state = "godkend"

        def on_otp(code: str) -> None:
            self.otp = code
            self.state = "kode"

        async def on_identity(identities: list[str]) -> int:
            self.identities = [str(i) for i in identities]
            self._identity_future = loop.create_future()
            self.state = "identitet"
            try:
                return await self._identity_future
            finally:
                self._identity_future = None
                self.identities = []
                self.state = "godkend"

        async def on_token_digits() -> str:
            self._digits_future = loop.create_future()
            self.state = "kodeviser"
            try:
                return await self._digits_future
            finally:
                self._digits_future = None
                self.state = "godkend"

        async def on_password() -> str:
            password, self._password = self._password, None
            if not password:
                raise RuntimeError("Der mangler en adgangskode.")
            return password

        client = await authenticate_and_create_client(
            settings.mitid_username,
            ProtectedFileTokenStorage(token_file()),
            on_qr_codes=on_qr,
            on_qr_done=on_qr_done,
            on_otp_code=on_otp,
            on_identity_selected=on_identity,
            auth_method="token" if settings.mitid_metode == "kodeviser" else "app",
            on_token_digits=on_token_digits,
            on_password=on_password,
            force_login=True,
            private_organisation=settings.privat_organisation,
        )
        self._password = None
        async with client:
            profile = await client.get_profile()
            return [c.name for c in profile.children]

    # --- handlinger fra guiden ------------------------------------------------------

    def set_messages(self, enabled: bool) -> None:
        settings = load_settings()
        settings.beskeder = bool(enabled)
        save_settings(settings)

    async def restart_claude(self) -> tuple[bool, str]:
        if self._restart_claude is None:
            return False, "Genstart Claude-appen selv."
        return await asyncio.to_thread(self._restart_claude)

    def finish_guide(self) -> None:
        self.guide_done = True
        asyncio.get_running_loop().call_later(1.0, self._finished.set)

    # --- lille webserver ----------------------------------------------------------------

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            status, ctype, body = await self._route(reader)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError, ValueError):
            status, ctype, body = 400, "text/plain; charset=utf-8", b"Ugyldig forespoergsel"
        except Exception:  # noqa: BLE001
            status, ctype, body = 500, "text/plain; charset=utf-8", b"Fejl"
        reason = {
            200: "OK",
            400: "Bad Request",
            403: "Forbidden",
            404: "Not Found",
            405: "Method Not Allowed",
            413: "Payload Too Large",
            500: "Internal Server Error",
        }.get(status, "OK")
        head = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {ctype}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store\r\n"
            "X-Frame-Options: DENY\r\n"
            "X-Content-Type-Options: nosniff\r\n"
            "Referrer-Policy: no-referrer\r\n"
            "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'\r\n"
            "Connection: close\r\n\r\n"
        )
        try:
            writer.write(head.encode("latin-1") + body)
            await writer.drain()
        except ConnectionError:
            pass
        finally:
            writer.close()

    async def _route(self, reader: asyncio.StreamReader) -> tuple[int, str, bytes]:
        text = "text/plain; charset=utf-8"
        raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        lines = raw.decode("latin-1").split("\r\n")
        method, target, _version = lines[0].split(" ", 2)
        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()

        # Kun forespørgsler til netop denne adresse (beskytter mod DNS-rebinding).
        allowed_hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if headers.get("host") not in allowed_hosts:
            return 403, text, b"Forbidden"

        length = int(headers.get("content-length") or 0)
        if length > MAX_BODY:
            return 413, text, b"For stor"
        body = await asyncio.wait_for(reader.readexactly(length), 10) if length else b""

        path = target.split("?", 1)[0]
        prefix = f"/{self.token}"
        if not secrets.compare_digest(path[: len(prefix)], prefix):
            return 404, text, b"Not found"
        route = path[len(prefix):] or "/"

        if method == "GET" and route == "/":
            return 200, "text/html; charset=utf-8", PAGE.encode("utf-8")
        if method == "GET" and route == "/status":
            return 200, "application/json", json.dumps(self.status()).encode("utf-8")

        actions = {"/start", "/identitet", "/kodeviser", "/indstillinger", "/claude", "/faerdig"}
        if route not in actions:
            return (405 if route in {"/", "/status"} else 404), text, b"Not found"
        if method != "POST":
            return 405, text, b"Method not allowed"
        origin = headers.get("origin")
        if origin and origin not in {f"http://{h}" for h in allowed_hosts}:
            return 403, text, b"Forbidden"
        if not headers.get("content-type", "").startswith("application/json"):
            return 400, text, b"JSON forventet"
        data = json.loads(body.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("ugyldig JSON")

        payload: dict[str, Any]
        if route == "/start":
            error = self.begin(str(data.get("brugernavn", "")), str(data.get("metode", "app")))
            payload = {"ok": error is None, "fejl": error}
        elif route == "/kodeviser":
            error = self.submit_code_display(str(data.get("kode", "")), str(data.get("adgangskode", "")))
            payload = {"ok": error is None, "fejl": error}
        elif route == "/identitet":
            error = self.choose_identity(int(data.get("valg", -1)))
            payload = {"ok": error is None, "fejl": error}
        elif self.mode != "guide":
            return 404, text, b"Not found"
        elif route == "/indstillinger":
            self.set_messages(bool(data.get("beskeder")))
            payload = {"ok": True}
        elif route == "/claude":
            ok, message = await self.restart_claude()
            await self.check_claude()
            payload = {"ok": ok, "besked": message, "claude_installeret": self.claude_installed}
        else:
            self.finish_guide()
            payload = {"ok": True}
        return 200, "application/json", json.dumps(payload).encode("utf-8")


async def run_page(
    mode: str,
    *,
    echo: Callable[[str], None] = print,
    restart_claude: Callable[[], tuple[bool, str]] | None = None,
    claude_installed: Callable[[], bool] | None = None,
    open_browser: bool = True,
    timeout: float = TIMEOUT_SECONDS,
) -> bool:
    """Åbn siden i browseren, og vent til guiden er færdig eller login er lykkedes."""
    page = LocalPage(
        mode=mode, restart_claude=restart_claude, claude_installed=claude_installed, timeout=timeout
    )
    url = await page.start()
    opened = open_url(url) if open_browser else False
    echo("")
    if opened:
        echo("  Der er åbnet en side i din browser. Følg trinene der.")
        echo("  Hvis du ikke kan se den, så kopiér denne adresse ind i din browser:")
    else:
        echo("  Kopiér denne adresse ind i din browser, og følg trinene der:")
    echo(f"  {url}")
    echo("")
    echo("  Lad dette vindue være åbent, indtil du er færdig i browseren.")
    echo("  Lukkede du siden ved et uheld? Så kopiér adressen ovenfor ind i browseren igen.")

    last = None
    try:
        while not page._finished.is_set():
            if page.state != last:
                last = page.state
                note = {
                    "qr": "Venter på, at du scanner QR-koden med MitID-appen ...",
                    "kode": "Skriv koden fra browseren i MitID-appen ...",
                    "godkend": "Godkend login i MitID-appen ...",
                    "identitet": "Vælg identitet i browseren ...",
                    "kodeviser": "Skriv koden fra din kodeviser og din adgangskode i browseren ...",
                    "fejl": f"{page.message} Du kan prøve igen i browseren.",
                    "faerdig": "Du er logget ind på Aula.",
                }.get(last)
                if note:
                    echo(f"  {note}")
                if last == "faerdig" and mode == "login":
                    await asyncio.sleep(2)
                    return True
            await asyncio.sleep(0.4)
        return page.guide_done if mode == "guide" else page.state == "faerdig"
    finally:
        await page.close()


PAGE = r"""<!DOCTYPE html>
<html lang="da">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aula Privat Assistent</title>
<style>
  :root { color-scheme: light dark; --accent: #2f6fde; --ok: #1f8a4c; --bad: #c0392b; --muted: color-mix(in srgb, CanvasText 60%, transparent); }
  * { box-sizing: border-box; }
  body { margin: 0; font: 17px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif;
         background: color-mix(in srgb, Canvas 94%, CanvasText 6%); color: CanvasText; }
  main { width: min(560px, 94vw); margin: 5vh auto; padding: 34px 32px 26px; border-radius: 20px; background: Canvas;
         box-shadow: 0 2px 24px color-mix(in srgb, CanvasText 10%, transparent); }
  .progress { display: flex; gap: 6px; margin-bottom: 22px; }
  .progress span { flex: 1; height: 6px; border-radius: 3px; background: color-mix(in srgb, CanvasText 12%, transparent); }
  .progress span.on { background: var(--accent); }
  .stepno { font-size: .85rem; color: var(--muted); margin: 0 0 4px; }
  h1 { font-size: 1.55rem; margin: 0 0 10px; line-height: 1.25; }
  p { margin: 0 0 14px; }
  ul.list { margin: 0 0 18px; padding-left: 20px; } ul.list li { margin-bottom: 6px; }
  label.field { display: block; font-weight: 600; margin-bottom: 6px; }
  input[type=text] { width: 100%; padding: 13px 14px; font: inherit; border-radius: 10px; background: Canvas; color: CanvasText;
          border: 1.5px solid color-mix(in srgb, CanvasText 25%, transparent); }
  input[type=text]:focus { outline: none; border-color: var(--accent); }
  .hint { font-size: .9rem; color: var(--muted); margin: 6px 0 18px; }
  button { font: inherit; font-weight: 600; border: 0; border-radius: 12px; padding: 13px 18px; cursor: pointer; }
  .primary { width: 100%; background: var(--accent); color: #fff; font-size: 1.05rem; }
  .ghost { background: transparent; color: var(--accent); padding: 8px 0; }
  button:disabled { opacity: .55; cursor: default; }
  .row { display: flex; gap: 12px; align-items: center; justify-content: space-between; margin-top: 8px; }
  .choice { display: block; border: 2px solid color-mix(in srgb, CanvasText 15%, transparent); border-radius: 14px;
            padding: 14px 16px; margin-bottom: 12px; cursor: pointer; }
  .choice:has(input:checked) { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 7%, Canvas); }
  .choice input { margin-right: 8px; transform: scale(1.2); }
  .choice b { font-size: 1.02rem; }
  .choice small { display: block; color: var(--muted); margin: 4px 0 0 28px; font-size: .9rem; }
  .tag { display: inline-block; font-size: .75rem; font-weight: 700; background: var(--ok); color: #fff;
         padding: 2px 8px; border-radius: 99px; margin-left: 6px; vertical-align: 2px; }
  .qr { background: #fff; border-radius: 16px; padding: 14px; width: min(290px, 78vw); margin: 6px auto 16px; }
  .qr svg { display: block; width: 100%; height: auto; }
  .center { text-align: center; }
  .code { font-size: 2.6rem; letter-spacing: .25em; font-weight: 800; text-align: center; margin: 12px 0 18px; }
  .spinner { width: 46px; height: 46px; margin: 14px auto 18px; border-radius: 50%;
             border: 4px solid color-mix(in srgb, CanvasText 14%, transparent); border-top-color: var(--accent);
             animation: spin 1s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .big-ok { font-size: 3.2rem; color: var(--ok); line-height: 1; text-align: center; margin-bottom: 8px; }
  .err { color: var(--bad); background: color-mix(in srgb, var(--bad) 9%, Canvas); padding: 10px 12px; border-radius: 10px; }
  .box { background: color-mix(in srgb, CanvasText 5%, Canvas); border-radius: 12px; padding: 14px 16px; margin-bottom: 14px; }
  .box > b:first-child { display: block; margin-bottom: 4px; }
  .copy { display: flex; gap: 8px; align-items: center; margin-top: 8px; }
  .copy code { flex: 1; background: Canvas; border-radius: 8px; padding: 8px 10px; font: inherit; font-size: .95rem;
               border: 1px solid color-mix(in srgb, CanvasText 18%, transparent); }
  .copy button { background: var(--accent); color: #fff; padding: 8px 12px; font-size: .9rem; }
  .method { display: flex; gap: 10px; margin: 0 0 18px; }
  .method label { flex: 1; border: 2px solid color-mix(in srgb, CanvasText 15%, transparent); border-radius: 12px;
                  padding: 10px 12px; cursor: pointer; font-size: .95rem; }
  .method label:has(input:checked) { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 7%, Canvas); }
  input[type=password] { width: 100%; padding: 13px 14px; font: inherit; border-radius: 10px; background: Canvas; color: CanvasText;
          border: 1.5px solid color-mix(in srgb, CanvasText 25%, transparent); }
  a.button { display: block; text-align: center; text-decoration: none; background: var(--accent); color: #fff;
             font-weight: 600; border-radius: 12px; padding: 13px 18px; margin: 10px 0; }
  .ids button { width: 100%; margin-bottom: 10px; background: color-mix(in srgb, var(--accent) 12%, Canvas); color: CanvasText; text-align: left; }
  .foot { margin-top: 22px; font-size: .8rem; color: var(--muted); text-align: center; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<main>
  <div class="progress" id="progress" hidden><span></span><span></span><span></span><span></span><span></span></div>
  <p class="stepno" id="stepno"></p>

  <!-- 1. Velkommen -->
  <section id="s-velkommen" hidden>
    <h1>Velkommen 👋</h1>
    <p>Aula Privat Assistent er nu installeret på din computer. Om få minutter kan du spørge Claude om lektier, ugeplaner og beskeder fra skolen.</p>
    <p>Guiden tager dig igennem tre ting:</p>
    <ul class="list">
      <li>Vælg, hvad Claude må se i Aula</li>
      <li>Log ind med MitID (som du plejer)</li>
      <li>Start Claude-appen, og prøv det</li>
    </ul>
    <div class="box"><b>Dit privatliv</b>Dit login bliver på din computer. Når du spørger Claude om noget fra Aula, sendes svaret gennem et filter, der fjerner følsomme beskeder og kontaktoplysninger, og derefter til Claude.</div>
    <button class="primary" data-next>Kom i gang</button>
  </section>

  <!-- 2. Hvad må Claude se? -->
  <section id="s-valg" hidden>
    <h1>Hvad må Claude se?</h1>
    <p>Du kan altid ændre det senere ved at køre installationen igen.</p>
    <label class="choice"><input type="radio" name="beskeder" value="nej" checked>
      <b>Kalender, lektier, ugeplaner og opslag</b><span class="tag">Anbefalet</span>
      <small>Det meste af det, du har brug for i hverdagen.</small></label>
    <label class="choice"><input type="radio" name="beskeder" value="ja">
      <b>Det hele, også beskeder</b>
      <small>Beskeder handler ofte om andre børn og forældre. Tråde, som Aula har markeret som følsomme, bliver aldrig læst.</small></label>
    <button class="primary" id="valg-ok">Næste</button>
    <div class="row"><button class="ghost" data-back>← Tilbage</button></div>
  </section>

  <!-- 3. MitID -->
  <section id="s-login" hidden>
    <div id="l-form">
      <h1>Log ind med MitID</h1>
      <p id="l-intro">Det er samme login, som når du bruger Aula-appen.</p>
      <p class="err" id="l-err" hidden></p>
      <label class="field" for="user">Dit MitID-brugernavn</label>
      <input type="text" id="user" autocomplete="username" autocapitalize="off" spellcheck="false">
      <p class="hint">Det, du skriver, når du logger ind med MitID (ikke dit Aula-navn). Kan du ikke huske det? Se det på mitid.dk.</p>
      <p style="font-weight:600;margin-bottom:6px">Jeg logger ind med</p>
      <div class="method">
        <label><input type="radio" name="metode" value="app" checked> MitID-appen</label>
        <label><input type="radio" name="metode" value="kodeviser"> Kodeviser</label>
      </div>
      <button class="primary" id="go">Log ind</button>
    </div>
    <div id="l-wait" class="center" hidden>
      <h1 id="w-title">Forbinder til MitID ...</h1>
      <div class="spinner"></div>
      <p id="w-text"></p>
    </div>
    <div id="l-qr" hidden>
      <h1 class="center">Scan QR-koden</h1>
      <div class="qr" id="qr"></div>
      <ol class="list">
        <li>Åbn <b>MitID-appen</b> på din telefon.</li>
        <li>Tryk på <b>QR-scanneren</b> (nederst eller øverst i appen).</li>
        <li>Hold telefonen <b>stille</b> foran koden. Koden skifter mellem to halvdele, og appen skal se begge.</li>
      </ol>
    </div>
    <div id="l-code" hidden>
      <h1 class="center">Skriv koden i MitID-appen</h1>
      <p class="code" id="code"></p>
    </div>
    <div id="l-kv" hidden>
      <h1>Log ind med kodeviser</h1>
      <p class="err" id="kv-err" hidden></p>
      <label class="field" for="kv-code">Koden fra din kodeviser (6 cifre)</label>
      <input type="text" id="kv-code" inputmode="numeric" maxlength="7" autocomplete="one-time-code">
      <p class="hint">Tryk på knappen på kodeviseren for at få en ny kode.</p>
      <label class="field" for="kv-pass">Din MitID-adgangskode</label>
      <input type="password" id="kv-pass" autocomplete="current-password">
      <p class="hint">Adgangskoden bruges kun til dette login og gemmes ikke.</p>
      <button class="primary" id="kv-go">Log ind</button>
    </div>
    <div id="l-ids" hidden>
      <h1>Hvilken identitet bruger du til Aula?</h1>
      <div class="ids" id="ids"></div>
    </div>
    <div id="l-done" hidden>
      <div class="big-ok">✓</div>
      <h1 class="center">Du er logget ind</h1>
      <p class="center" id="kids"></p>
      <button class="primary" data-next id="login-next">Næste</button>
      <p class="center" id="login-only-done" hidden>Du kan lukke denne side og gå tilbage til Claude. Stil dit spørgsmål igen dér.</p>
    </div>
    <div id="l-already" hidden>
      <div class="big-ok">✓</div>
      <h1 class="center">Du er allerede logget ind</h1>
      <button class="primary" data-next>Næste</button>
      <div class="row" style="justify-content:center"><button class="ghost" id="relogin">Log ind igen</button></div>
    </div>
  </section>

  <!-- 4. Claude -->
  <section id="s-claude" hidden>
    <h1 id="c-title">Start Claude-appen igen</h1>
    <div id="c-missing" hidden>
      <p>Det ser ud til, at <b>Claude-appen</b> ikke er installeret på denne computer endnu. Det er den, du skal skrive til.</p>
      <ol class="list">
        <li>Hent den her: <a class="button" href="https://claude.ai/download" target="_blank" rel="noopener noreferrer">Hent Claude-appen</a></li>
        <li>Installer den, og log ind med din Claude-konto.</li>
        <li>Kom tilbage hertil, og tryk på knappen herunder.</li>
      </ol>
    </div>
    <p id="c-text">Claude-appen skal genstartes én gang, før den kan se Aula.</p>
    <p class="hint" id="c-hint">Har du noget i gang i Claude, så gem det først.</p>
    <button class="primary" id="restart">Genstart Claude nu</button>
    <div id="restart-result" class="box" hidden></div>
    <div id="manual" class="box" hidden>
      <b>Sådan gør du selv</b>
      <span id="manual-text"></span>
    </div>
    <div class="row"><button class="ghost" data-back>← Tilbage</button><button class="ghost" data-next id="claude-next">Næste →</button></div>
  </section>

  <!-- 5. Sidste trin -->
  <section id="s-prov" hidden>
    <h1>Prøv det! 🎉</h1>
    <div class="box"><b>1. Slå træning fra (anbefalet)</b>
      I Claude: klik på dit navn nederst til venstre → <b>Indstillinger</b> (Settings) → <b>Privatliv</b> (Privacy) → slå <b>"Help improve Claude"</b> fra. Så bliver dine samtaler ikke brugt til at træne AI'en.</div>
    <div class="box"><b>2. Stil dit første spørgsmål</b>
      Skriv det her i Claude:
      <div class="copy"><code id="q">Hvad skal børnene huske i morgen?</code><button id="copy">Kopiér</button></div>
    </div>
    <div class="box"><b>3. Sig ja, når Claude spørger</b>
      Første gang beder Claude om lov til at bruge Aula. Tryk på <b>Tillad</b> (gerne "altid").</div>
    <div class="box"><b>Godt at vide</b>
      <ul class="list" style="margin:6px 0 0">
        <li>Tryk på <b>+</b> i chatfeltet for at bruge genvejene "Hvad skal huskes i morgen?", "Ugen der kommer" og "Nyt fra skolen".</li>
        <li>Bliver du logget ud, så skriv <b>"log mig ind på Aula"</b> til Claude.</li>
        <li>Vil du fjerne det hele igen, så kør <b>frakobl</b> (se vejledningen på GitHub).</li>
      </ul></div>
    <button class="primary" id="finish">Færdig</button>
  </section>

  <!-- Færdig / lukket -->
  <section id="s-slut" hidden>
    <div class="big-ok">✓</div>
    <h1 class="center">Alt er klar</h1>
    <p class="center">Du kan lukke denne side. God fornøjelse!</p>
  </section>
  <section id="s-lukket" hidden>
    <h1>Siden er lukket</h1>
    <p>Start installationen eller log-ind igen, hvis du ikke blev færdig.</p>
  </section>

  <p class="foot">Kører kun på din egen computer · QR-koden sendes ikke til Claude</p>
</main>
<script>
(() => {
  const base = location.pathname.replace(/\/?$/, "/");
  const $ = (id) => document.getElementById(id);
  const steps = ["velkommen", "valg", "login", "claude", "prov"];
  const loginViews = ["form", "wait", "qr", "code", "kv", "ids", "done", "already"];
  let mode = "login", step = 0, started = false, frames = [], frameIdx = 0, qrVersion = -1,
      flipTimer = null, lastState = "", status = null, forceLogin = false, pollTimer = null;

  function showSection(name) {
    document.querySelectorAll("main > section").forEach(s => s.hidden = s.id !== "s-" + name);
  }
  function goto(i) {
    step = Math.max(0, Math.min(steps.length - 1, i));
    showSection(steps[step]);
    $("progress").hidden = false;
    [...$("progress").children].forEach((el, k) => el.classList.toggle("on", k <= step));
    $("stepno").textContent = "Trin " + (step + 1) + " af " + steps.length;
    window.scrollTo(0, 0);
    if (status) render(status);
  }
  document.querySelectorAll("[data-next]").forEach(b => b.onclick = () => goto(step + 1));
  document.querySelectorAll("[data-back]").forEach(b => b.onclick = () => goto(step - 1));

  async function post(path, data) {
    const r = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json" },
                                         body: JSON.stringify(data || {}) });
    return r.json();
  }

  // Trin 2
  $("valg-ok").onclick = async () => {
    const ja = document.querySelector("input[name=beskeder]:checked").value === "ja";
    $("valg-ok").disabled = true;
    try { await post("indstillinger", { beskeder: ja }); } finally { $("valg-ok").disabled = false; }
    goto(step + 1);
  };

  // Trin 3
  $("go").onclick = async () => {
    $("go").disabled = true; $("l-err").hidden = true;
    try {
      const metode = document.querySelector("input[name=metode]:checked").value;
      const res = await post("start", { brugernavn: $("user").value, metode: metode });
      if (!res.ok) { $("l-err").textContent = res.fejl; $("l-err").hidden = false; }
      else { forceLogin = false; }
    } catch (e) { $("l-err").textContent = "Kunne ikke starte login. Er installationsvinduet stadig åbent?"; $("l-err").hidden = false; }
    $("go").disabled = false; poll();
  };
  $("user").addEventListener("keydown", e => { if (e.key === "Enter") $("go").click(); });
  $("relogin").onclick = () => { forceLogin = true; render(status); };
  $("kv-go").onclick = async () => {
    $("kv-go").disabled = true; $("kv-err").hidden = true;
    try {
      const res = await post("kodeviser", { kode: $("kv-code").value, adgangskode: $("kv-pass").value });
      if (!res.ok) { $("kv-err").textContent = res.fejl; $("kv-err").hidden = false; }
      else { $("kv-pass").value = ""; $("kv-code").value = ""; }
    } catch (e) { $("kv-err").textContent = "Kunne ikke sende koden."; $("kv-err").hidden = false; }
    $("kv-go").disabled = false; poll();
  };
  $("kv-pass").addEventListener("keydown", e => { if (e.key === "Enter") $("kv-go").click(); });

  // Trin 4
  $("restart").onclick = async () => {
    $("restart").disabled = true; $("restart").textContent = "Genstarter Claude ...";
    let res;
    try { res = await post("claude"); } catch (e) { res = { ok: false, besked: "Det lykkedes ikke at genstarte Claude." }; }
    $("restart").disabled = false; applyClaude(status || {});
    $("restart-result").textContent = (res.ok ? "✓ " : "") + res.besked;
    $("restart-result").hidden = false;
    if (status) { status.claude_installeret = res.claude_installeret; applyClaude(status); }
    if (!res.ok) showManual();
    $("claude-next").textContent = "Næste →";
    if (res.ok) setTimeout(() => goto(step + 1), 1500);
  };
  function applyClaude(s) {
    const missing = s.claude_installeret === false;
    $("c-missing").hidden = !missing;
    $("c-title").textContent = missing ? "Hent Claude-appen" : "Start Claude-appen igen";
    $("c-text").hidden = missing; $("c-hint").hidden = missing;
    if (s.kan_genstarte_claude) $("restart").textContent = missing ? "Jeg har installeret Claude, start den" : "Genstart Claude nu";
  }
  function showManual() {
    if (status && status.claude_installeret === false) {
      $("manual-text").textContent = "Installer Claude-appen fra linket ovenfor, åbn den, og log ind. Tryk så på Næste.";
      $("manual").hidden = false;
      return;
    }
    $("manual-text").textContent = status && status.platform === "mac"
      ? "Tryk ⌘Q i Claude-appen for at lukke den helt, og åbn den igen fra Programmer eller Dock."
      : "Højreklik på Claude-ikonet ved uret nederst til højre, og vælg Afslut (Quit). Åbn så Claude igen fra Start-menuen.";
    $("manual").hidden = false;
  }

  // Trin 5
  $("copy").onclick = async () => {
    try { await navigator.clipboard.writeText($("q").textContent); $("copy").textContent = "Kopieret ✓"; }
    catch (e) { $("copy").textContent = "Markér og kopiér selv"; }
  };
  $("finish").onclick = async () => {
    try { await post("faerdig"); } catch (e) {}
    showSection("slut"); $("progress").hidden = true; $("stepno").textContent = "";
    clearTimeout(pollTimer);
  };

  // QR-animation: første halvdel i 2 sekunder, derefter skift hvert sekund.
  function drawFrame() { if (frames.length) $("qr").innerHTML = frames[frameIdx % frames.length]; }
  function startFlip() {
    if (flipTimer) return;
    frameIdx = 0; drawFrame();
    flipTimer = setTimeout(function tick() { frameIdx++; drawFrame(); flipTimer = setTimeout(tick, 1000); }, 2000);
  }
  function stopFlip() { if (flipTimer) clearTimeout(flipTimer); flipTimer = null; }

  function showLogin(view) { loginViews.forEach(v => $("l-" + v).hidden = v !== view); }

  function render(s) {
    if (!s) return;
    if (!started) {
      started = true; mode = s.mode;
      $("user").value = s.brugernavn || "";
      document.querySelector("input[name=beskeder][value=" + (s.beskeder ? "ja" : "nej") + "]").checked = true;
      document.querySelector("input[name=metode][value=" + (s.metode === "kodeviser" ? "kodeviser" : "app") + "]").checked = true;
      applyClaude(s);
      if (!s.kan_genstarte_claude) { $("restart").hidden = true; showManual(); }
      if (mode === "guide") { goto(0); return; }
      showSection("login"); $("l-intro").textContent = "Dit Aula-login er udløbet eller mangler. Log ind igen, så kan Claude hente dine oplysninger.";
    }
    if (s.state === "udloebet") { showSection("lukket"); $("progress").hidden = true; $("stepno").textContent = ""; return; }

    if (s.state !== "qr") stopFlip();
    const st = s.state;
    if (st === "klar" || st === "fejl") {
      if (s.logget_ind && !forceLogin && mode === "guide" && st === "klar") showLogin("already");
      else showLogin("form");
      if (st === "fejl") { $("l-err").textContent = s.besked; $("l-err").hidden = false; }
    } else if (st === "starter" || st === "godkend") {
      $("w-title").textContent = st === "godkend" ? "Godkend i MitID-appen" : "Forbinder til MitID ...";
      $("w-text").textContent = st === "godkend" ? "Åbn MitID-appen på din telefon, og godkend login. Siden går videre af sig selv." : "";
      showLogin("wait");
    } else if (st === "qr") {
      if (s.qr_version !== qrVersion) { qrVersion = s.qr_version; frames = s.qr; drawFrame(); }
      showLogin("qr"); startFlip();
    } else if (st === "kodeviser") {
      if (lastState !== "kodeviser") { $("kv-err").hidden = true; setTimeout(() => $("kv-code").focus(), 50); }
      showLogin("kv");
    } else if (st === "kode") {
      $("code").textContent = s.kode || ""; showLogin("code");
    } else if (st === "identitet") {
      if (lastState !== "identitet") {
        const box = $("ids"); box.textContent = "";
        s.identiteter.forEach((name, i) => {
          const b = document.createElement("button"); b.textContent = name;
          b.onclick = () => post("identitet", { valg: i }).then(poll);
          box.appendChild(b);
        });
      }
      showLogin("ids");
    } else if (st === "faerdig") {
      $("kids").textContent = s.boern && s.boern.length ? "Børn i Aula: " + s.boern.join(", ") : "";
      showLogin("done");
      if (mode === "login") { $("login-next").hidden = true; $("login-only-done").hidden = false; }
    }
    lastState = st;
  }

  async function poll() {
    clearTimeout(pollTimer);
    try {
      const r = await fetch(base + "status", { cache: "no-store" });
      status = await r.json(); render(status);
      if (status.state === "udloebet") return;
      if (mode === "login" && status.state === "faerdig") return;
      const fast = ["qr", "starter", "godkend", "kode", "identitet"].includes(status.state);
      pollTimer = setTimeout(poll, fast ? 400 : 1200);
    } catch (e) {
      if (!$("s-slut").hidden) return;
      showSection("lukket"); $("progress").hidden = true; $("stepno").textContent = "";
    }
  }
  poll();
})();
</script>
</body>
</html>
"""
