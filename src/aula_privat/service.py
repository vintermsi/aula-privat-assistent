"""Henter data fra Aula og kører det gennem privatlivsfilteret.

Alt her læser kun. Der er ingen funktioner, der ændrer noget i Aula.
"""

import asyncio
import datetime
import logging
from typing import Any

from aula import (
    AulaApiClient,
    AulaAuthenticationError,
    AulaConnectionError,
    AulaLoginRequiredError,
    AulaRateLimitError,
    AulaRefreshTokenConflictError,
    AulaServerError,
    HttpRequestError,
)
from aula.auth_flow import authenticate_and_create_client
from aula.cli.daily_summary import build_daily_summary, daily_summary_json
from aula.cli.weekly_summary import (
    WeeklySummaryProvider,
    build_weekly_summary,
    weekly_summary_json,
)
from aula.models import Child, Profile

from . import dates
from .paths import app_home, token_file
from .privacy import FilterReport, clean
from .settings import Settings, load_settings
from .storage import ProtectedFileTokenStorage

_LOGGER = logging.getLogger(__name__)

MAX_CALENDAR_DAYS = 62


class UserFacingError(Exception):
    """En fejl med en besked, der giver mening for forælderen."""


class NotLoggedInError(UserFacingError):
    def __init__(self) -> None:
        super().__init__(
            "Forælderen er ikke logget ind på Aula, eller loginnet er udløbet. "
            "Brug værktøjet aula_log_ind: det åbner en MitID-login-side i forælderens browser. "
            "Bed forælderen følge siden og sige til, når det er gjort, og prøv så igen. "
            f"(Man kan også logge ind med log-ind i mappen {app_home()}.)"
        )


def _first_name(child: Child) -> str:
    return (child.name or "").split(" ")[0]


def select_children(children: list[Child], barn: str | None) -> list[Child]:
    if not barn or not barn.strip():
        return list(children)
    wanted = barn.strip().lower()
    hits = [
        c
        for c in children
        if (c.name or "").lower() == wanted
        or _first_name(c).lower() == wanted
        or (c.name or "").lower().startswith(wanted)
    ]
    if not hits:
        names = ", ".join(c.name for c in children) or "ingen"
        raise UserFacingError(f"Fandt intet barn, der hedder '{barn}'. Dine børn i Aula: {names}.")
    return hits


def _names(children: list[Child]) -> dict[int, str]:
    return {c.id: c.name for c in children}


def _with_report(payload: dict[str, Any], report: FilterReport) -> dict[str, Any]:
    note = report.as_note()
    if note:
        payload["privatlivsfilter"] = note
    return payload


class AulaService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings_override = settings
        self._client: AulaApiClient | None = None
        self._profile: Profile | None = None
        self._lock = asyncio.Lock()

    # --- opsætning og login -------------------------------------------------------

    @property
    def settings(self) -> Settings:
        return self._settings_override or load_settings()

    def is_logged_in_locally(self) -> bool:
        return bool(self.settings.mitid_username) and ProtectedFileTokenStorage(token_file()).exists()

    async def _get_client(self) -> AulaApiClient:
        async with self._lock:
            if self._client is not None:
                return self._client
            settings = self.settings
            storage = ProtectedFileTokenStorage(token_file())
            if not settings.mitid_username or await storage.load() is None:
                raise NotLoggedInError()
            self._client = await authenticate_and_create_client(
                settings.mitid_username,
                storage,
                allow_login=False,
                private_organisation=settings.privat_organisation,
            )
            self._profile = None
            return self._client

    async def reset(self) -> None:
        async with self._lock:
            client, self._client, self._profile = self._client, None, None
        if client is not None:
            try:
                await client.close()
            except Exception:  # noqa: BLE001 - lukning må aldrig vælte noget
                pass

    async def _run(self, action):
        """Kør en handling mod Aula og oversæt fejl til noget forståeligt."""
        for attempt in range(2):
            try:
                client = await self._get_client()
                return await action(client)
            except UserFacingError:
                raise
            except AulaRefreshTokenConflictError:
                # Loginnet er lige blevet fornyet et andet sted (fx log-ind.cmd).
                await self.reset()
                if attempt == 0:
                    continue
                raise NotLoggedInError() from None
            except (AulaLoginRequiredError, AulaAuthenticationError):
                # Måske er der lige logget ind på ny (fx med log-ind): prøv én gang
                # med det gemte login, før vi beder om et nyt.
                await self.reset()
                if attempt == 0:
                    continue
                raise NotLoggedInError() from None
            except AulaRateLimitError:
                raise UserFacingError("Aula beder os vente lidt. Prøv igen om et minut.") from None
            except AulaServerError:
                raise UserFacingError(
                    "Aula svarer ikke lige nu (det kan være vedligeholdelse). Prøv igen senere."
                ) from None
            except AulaConnectionError:
                raise UserFacingError(
                    "Kunne ikke få forbindelse til Aula. Tjek din internetforbindelse."
                ) from None
            except HttpRequestError as e:
                _LOGGER.warning("Aula-kald fejlede: %s", type(e).__name__)
                raise UserFacingError(
                    "Aula afviste forespørgslen. Prøv igen, eller log ind igen med log-ind.cmd."
                ) from None
        raise NotLoggedInError()

    async def _profile_and_children(self, client: AulaApiClient) -> tuple[Profile, list[Child]]:
        if self._profile is None:
            self._profile = await client.get_profile()
        return self._profile, list(self._profile.children)

    # --- værktøjer ---------------------------------------------------------------

    async def status(self) -> dict[str, Any]:
        settings = self.settings
        result: dict[str, Any] = {
            "logget_ind": self.is_logged_in_locally(),
            "beskeder_slaaet_til": settings.beskeder,
            "kan_aendre_i_aula": False,
        }
        if result["logget_ind"]:
            try:
                children = await self._run(lambda c: self._profile_and_children(c))
                result["boern"] = [c.name for c in children[1]]
            except UserFacingError as e:
                result["logget_ind"] = False
                result["besked"] = str(e)
        else:
            result["besked"] = str(NotLoggedInError())
        return result

    async def boern(self) -> dict[str, Any]:
        async def action(client):
            _, children = await self._profile_and_children(client)
            report = FilterReport()
            return _with_report({"boern": clean(children, report)}, report)

        return await self._run(action)

    async def dagsoverblik(self, dato: str | None, barn: str | None) -> dict[str, Any]:
        day = dates.parse_day(dato)
        is_today = day == dates.today()
        with_messages = self.settings.beskeder

        async def action(client):
            prof, children = await self._profile_and_children(client)
            chosen = select_children(children, barn)
            summary = await build_daily_summary(
                client,
                prof,
                chosen,
                dates.day_start(day),
                is_today=is_today,
                only_selected_children=bool(barn),
                with_thread_messages=False,
            )
            raw = daily_summary_json(summary, dates.day_start(day), datetime.datetime.now(dates.TZ))
            raw.pop("date", None)
            return self._finish(
                raw, with_messages, extra={"dag": dates.describe_day(day)}, children=children
            )

        return await self._run(action)

    async def ugeoverblik(self, uge: str | None, barn: str | None) -> dict[str, Any]:
        week = dates.parse_week(uge)
        with_messages = self.settings.beskeder

        async def action(client):
            prof, children = await self._profile_and_children(client)
            chosen = select_children(children, barn)
            summary = await build_weekly_summary(
                client,
                prof,
                chosen,
                week,
                set(WeeklySummaryProvider),
                only_selected_children=bool(barn),
                with_thread_messages=False,
            )
            raw = weekly_summary_json(summary, week, datetime.datetime.now(dates.TZ))
            if summary.widget_error:
                raw["bemaerkning"] = (
                    "Lektier og ugeplaner fra skolens værktøjer kunne ikke hentes denne gang."
                )
            raw.pop("week", None)
            start = datetime.date.fromisocalendar(*map(int, week.split("-W")), 1)
            extra = {"uge": week, "periode": f"mandag {start.day}/{start.month} - fredag "}
            friday = start + datetime.timedelta(days=4)
            extra["periode"] += f"{friday.day}/{friday.month} {friday.year}"
            return self._finish(raw, with_messages, extra=extra, children=children)

        return await self._run(action)

    async def kalender(self, fra: str | None, til: str | None, barn: str | None) -> dict[str, Any]:
        start = dates.parse_day(fra)
        end = dates.parse_day(til) if til else start + datetime.timedelta(days=6)
        if end < start:
            raise UserFacingError("Slutdatoen ligger før startdatoen.")
        if (end - start).days > MAX_CALENDAR_DAYS:
            raise UserFacingError(f"Vælg højst {MAX_CALENDAR_DAYS} dage ad gangen.")

        async def action(client):
            _, children = await self._profile_and_children(client)
            chosen = select_children(children, barn)
            events = await client.get_calendar_events(
                [c.id for c in chosen],
                dates.day_start(start),
                dates.day_start(end).replace(hour=23, minute=59, second=59),
            )
            report = FilterReport()
            payload = {
                "fra": start.isoformat(),
                "til": end.isoformat(),
                "begivenheder": clean(events, report, child_names=_names(children)),
            }
            return _with_report(payload, report)

        return await self._run(action)

    async def opslag(self, antal: int, barn: str | None) -> dict[str, Any]:
        antal = max(1, min(int(antal or 10), 30))

        async def action(client):
            prof, children = await self._profile_and_children(client)
            ids = (
                [c.id for c in select_children(children, barn)]
                if barn
                else list(prof.institution_profile_ids)
            )
            posts = await client.get_posts(institution_profile_ids=ids, page=1, limit=antal)
            report = FilterReport()
            return _with_report({"opslag": clean(posts, report)}, report)

        return await self._run(action)

    async def beskeder(self, antal: int, kun_ulaeste: bool) -> dict[str, Any]:
        self._require_messages()
        antal = max(1, min(int(antal or 10), 30))

        async def action(client):
            threads = await client.get_message_threads(filter_on="unread" if kun_ulaeste else None)
            report = FilterReport()
            # Følsomme tråde tælles og udelades, før vi skærer ned til antal.
            visible = clean(threads, report)
            return _with_report({"beskedtraade": visible[:antal]}, report)

        return await self._run(action)

    async def besked_traad(self, thread_id: str, antal: int) -> dict[str, Any]:
        self._require_messages()
        antal = max(1, min(int(antal or 10), 30))
        thread_id = str(thread_id).strip()
        if not thread_id:
            raise UserFacingError("Angiv hvilken tråd (thread_id) du vil læse.")

        async def action(client):
            threads = await client.get_message_threads()
            match = next((t for t in threads if str(t.thread_id) == thread_id), None)
            if match is not None and match.is_sensitive:
                raise UserFacingError(
                    "Denne tråd er markeret som følsom i Aula, så assistenten læser den ikke. "
                    "Åbn den i Aula-appen."
                )
            messages = await client.get_messages_for_thread(thread_id, limit=antal)
            report = FilterReport()
            payload: dict[str, Any] = {"thread_id": thread_id}
            if match is not None:
                payload["emne"] = clean(match.subject, report)
            payload["beskeder"] = clean(messages, report)
            return _with_report(payload, report)

        return await self._run(action)

    # --- hjælpere ------------------------------------------------------------------

    def _require_messages(self) -> None:
        if not self.settings.beskeder:
            raise UserFacingError(
                "Læsning af beskeder er slået fra. Kør installer.cmd igen og svar ja til beskeder, "
                "hvis du vil slå det til."
            )

    @staticmethod
    def _finish(
        raw: dict[str, Any],
        with_messages: bool,
        *,
        extra: dict[str, Any],
        children: list[Child],
    ) -> dict[str, Any]:
        unread = raw.pop("unread_messages", []) or []
        raw.pop("generated", None)
        report = FilterReport()
        payload = {**extra, **(clean(raw, report, child_names=_names(children)) or {})}
        if with_messages:
            payload["ulaeste_beskeder"] = clean(unread, report)
        else:
            payload["antal_ulaeste_beskeder"] = len(unread)
            payload["beskeder"] = "Læsning af beskeder er slået fra i indstillingerne."
        return _with_report(payload, report)
