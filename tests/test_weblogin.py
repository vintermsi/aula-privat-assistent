import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import httpx
import qrcode
from aula.auth.exceptions import PrivateOrganisationError
from aula.models import Child, Profile
from mcp import Client

from aula_privat import server as server_module
from aula_privat import weblogin
from aula_privat.service import AulaService
from aula_privat.settings import Settings, load_settings, save_settings
from aula_privat.weblogin import LocalPage, friendly_error, qr_svg


def _qr(data: str) -> qrcode.QRCode:
    qr = qrcode.QRCode()
    qr.add_data(data)
    qr.make(fit=True)
    return qr


def _fake_client(names):
    client = MagicMock()
    client.get_profile = AsyncMock(
        return_value=Profile(
            profile_id=1,
            display_name="Forælder",
            children=[
                Child(id=i, profile_id=i, name=n, institution_name="Skole", profile_picture="")
                for i, n in enumerate(names)
            ],
        )
    )
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=None)
    return client


class FakeMitID:
    """Spiller MitID: viser QR, venter på 'scan', beder om identitet og logger ind."""

    def __init__(self, *, fail_first_with=None, identities=None):
        self.scanned = asyncio.Event()
        self.calls = []
        self.fail_first_with = fail_first_with
        self.identities = identities

    async def __call__(self, username, storage, **kw):
        self.calls.append({"username": username, "private": kw.get("private_organisation")})
        self.calls[-1]["method"] = kw.get("auth_method")
        if self.fail_first_with is not None and len(self.calls) == 1:
            raise self.fail_first_with
        if kw.get("auth_method") == "token":
            self.calls[-1]["digits"] = await kw["on_token_digits"]()
            self.calls[-1]["password"] = await kw["on_password"]()
        else:
            kw["on_qr_codes"](_qr("halvdel-1"), _qr("halvdel-2"))
            await self.scanned.wait()
            kw["on_qr_done"]()
        if self.identities:
            chosen = await kw["on_identity_selected"](self.identities)
            self.calls[-1]["identity"] = chosen
        storage.save_sync({"tokens": {"access_token": "x"}})
        return _fake_client(["Emma Hansen", "Oliver Hansen"])


async def _wait_for(page, state, timeout=3):
    for _ in range(int(timeout / 0.02)):
        if page.state == state:
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"state blev {page.state}, ikke {state}")


def test_qr_svg_draws_the_code():
    svg = qr_svg(_qr("hej"))
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert 'fill="#000"' in svg and "M" in svg


def test_friendly_errors_are_danish():
    assert "dansk" in friendly_error(RuntimeError("Login blocked: not connecting from a Danish IP"))
    assert "internet" in friendly_error(RuntimeError("could not reach the login servers"))


def test_page_rejects_wrong_host_and_token():
    async def run():
        page = LocalPage(mode="login")
        url = await page.start()
        try:
            async with httpx.AsyncClient() as http:
                assert (await http.get(url)).status_code == 200
                assert "Aula Privat Assistent" in (await http.get(url)).text
                bad_token = url.replace(page.token, "forkert-noegle-123456")
                assert (await http.get(bad_token)).status_code == 404
                assert (await http.get(url, headers={"Host": "evil.example"})).status_code == 403
                r = await http.post(url + "start", json={"brugernavn": "x"}, headers={"Origin": "http://evil.example"})
                assert r.status_code == 403
                r = await http.post(url + "start", content=b"brugernavn=x")
                assert r.status_code == 400
                # Guide-handlinger findes ikke i login-udgaven.
                assert (await http.post(url + "indstillinger", json={"beskeder": True})).status_code == 404
        finally:
            await page.close()

    asyncio.run(run())


def test_full_login_with_qr_and_identity(monkeypatch):
    fake = FakeMitID(identities=["Privat", "Arbejde"])
    monkeypatch.setattr(weblogin, "authenticate_and_create_client", fake)
    reset = AsyncMock()

    async def run():
        page = LocalPage(mode="login", on_login=reset)
        url = await page.start()
        try:
            async with httpx.AsyncClient() as http:
                r = await http.post(url + "start", json={"brugernavn": " "})
                assert r.json() == {"ok": False, "fejl": "Skriv dit MitID-brugernavn."}

                r = await http.post(url + "start", json={"brugernavn": "anne123"})
                assert r.json()["ok"] is True
                await _wait_for(page, "qr")
                status = (await http.get(url + "status")).json()
                assert len(status["qr"]) == 2 and status["qr"][0].startswith("<svg")
                assert status["brugernavn"] == "anne123"

                fake.scanned.set()
                await _wait_for(page, "identitet")
                status = (await http.get(url + "status")).json()
                assert status["identiteter"] == ["Privat", "Arbejde"]
                r = await http.post(url + "identitet", json={"valg": 5})
                assert r.json()["ok"] is False
                r = await http.post(url + "identitet", json={"valg": 0})
                assert r.json()["ok"] is True

                await _wait_for(page, "faerdig")
                status = (await http.get(url + "status")).json()
                assert status["boern"] == ["Emma Hansen", "Oliver Hansen"]
                assert status["logget_ind"] is True
        finally:
            await page.close()

    asyncio.run(run())
    assert fake.calls[-1]["identity"] == 0
    reset.assert_awaited_once()
    assert load_settings().mitid_username == "anne123"


def test_private_organisation_is_retried_automatically(monkeypatch):
    error = RuntimeError("refused")
    error.__cause__ = PrivateOrganisationError("privat organisation")
    fake = FakeMitID(fail_first_with=error)
    fake.scanned.set()
    monkeypatch.setattr(weblogin, "authenticate_and_create_client", fake)

    async def run():
        page = LocalPage(mode="login")
        await page.start()
        try:
            page.begin("anne123")
            await _wait_for(page, "faerdig")
        finally:
            await page.close()

    asyncio.run(run())
    assert [c["private"] for c in fake.calls] == [False, True]
    assert load_settings().privat_organisation is True


def test_blocked_login_shows_danish_error(monkeypatch):
    fake = FakeMitID(fail_first_with=RuntimeError("Login blocked: you are not connecting from a Danish IP"))
    monkeypatch.setattr(weblogin, "authenticate_and_create_client", fake)

    async def run():
        page = LocalPage(mode="login")
        await page.start()
        try:
            page.begin("anne123")
            await _wait_for(page, "fejl")
            return page.message
        finally:
            await page.close()

    assert "VPN" in asyncio.run(run())


def test_guide_saves_choice_restarts_claude_and_finishes():
    restarts = []

    def fake_restart():
        restarts.append(True)
        return True, "Claude-appen er genstartet."

    async def run():
        task = asyncio.create_task(
            weblogin.run_page(
                "guide",
                restart_claude=fake_restart,
                claude_installed=lambda: True,
                open_browser=False,
                echo=lines.append,
            )
        )
        for _ in range(100):
            url = next((ln.strip() for ln in lines if ln.strip().startswith("http://127.0.0.1")), None)
            if url:
                break
            await asyncio.sleep(0.02)
        async with httpx.AsyncClient() as http:
            status = (await http.get(url + "status")).json()
            assert status["mode"] == "guide" and status["kan_genstarte_claude"] is True
            assert status["claude_installeret"] is True
            assert (await http.post(url + "indstillinger", json={"beskeder": True})).json()["ok"]
            r = await http.post(url + "claude", json={})
            assert r.json() == {"ok": True, "besked": "Claude-appen er genstartet.", "claude_installeret": True}
            assert (await http.post(url + "faerdig", json={})).json()["ok"]
        return await asyncio.wait_for(task, 5)

    lines: list[str] = []
    assert asyncio.run(run()) is True
    assert restarts == [True]
    assert load_settings().beskeder is True


def test_claude_can_open_the_login_page(monkeypatch):
    opened = []
    monkeypatch.setattr(server_module, "open_url", lambda url: opened.append(url) or True)
    save_settings(Settings())

    async def run():
        async with Client(server_module.build_server(AulaService())) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert "aula_log_ind" in names
            result = json.loads((await c.call_tool("aula_log_ind", {})).content[0].text)
            again = json.loads((await c.call_tool("aula_log_ind", {})).content[0].text)
            status = json.loads((await c.call_tool("aula_status", {})).content[0].text)
            return result, again, status

    result, again, status = asyncio.run(run())
    assert result["adresse"].startswith("http://127.0.0.1:")
    assert again["adresse"] == result["adresse"]  # samme side, ikke en ny
    assert opened == [result["adresse"], result["adresse"]]
    assert "browser" in result["besked"]
    assert status["login_side_aaben"] == "klar"


def test_login_with_code_display(monkeypatch):
    fake = FakeMitID()
    monkeypatch.setattr(weblogin, "authenticate_and_create_client", fake)

    async def run():
        page = LocalPage(mode="login")
        url = await page.start()
        try:
            async with httpx.AsyncClient() as http:
                r = await http.post(url + "start", json={"brugernavn": "anne123", "metode": "kodeviser"})
                assert r.json()["ok"] is True
                await _wait_for(page, "kodeviser")
                assert (await http.get(url + "status")).json()["metode"] == "kodeviser"
                r = await http.post(url + "kodeviser", json={"kode": "12 34", "adgangskode": "x"})
                assert r.json()["fejl"] == "Koden fra kodeviseren skal være 6 cifre."
                r = await http.post(url + "kodeviser", json={"kode": "123 456", "adgangskode": ""})
                assert r.json()["fejl"] == "Skriv din MitID-adgangskode."
                r = await http.post(url + "kodeviser", json={"kode": "123 456", "adgangskode": "hemmelig"})
                assert r.json()["ok"] is True
                await _wait_for(page, "faerdig")
                assert page._password is None  # adgangskoden huskes ikke
        finally:
            await page.close()

    asyncio.run(run())
    assert fake.calls[-1] == {
        "username": "anne123",
        "private": False,
        "method": "token",
        "digits": "123456",
        "password": "hemmelig",
    }
    assert load_settings().mitid_metode == "kodeviser"


def test_rejected_code_display_gives_clear_message():
    from aula.auth.exceptions import PasswordInvalidError, TokenInvalidError

    for cause, expected in [(TokenInvalidError("x"), "kodeviseren"), (PasswordInvalidError("x"), "adgangskoden")]:
        error = RuntimeError("MitID authentication failed")
        error.__cause__ = cause
        assert expected in friendly_error(error)
