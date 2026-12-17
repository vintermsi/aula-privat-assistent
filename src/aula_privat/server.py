"""MCP-serveren, som Claude-appen starter. Den giver Claude adgang til dit Aula."""

import json
import logging
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

from . import __version__
from .dates import DateError
from .service import AulaService, UserFacingError
from .settings import load_settings

INSTRUCTIONS = """\
Du hjælper en forælder med at få overblik over Aula, den danske skole- og
dagtilbudsplatform. Svar på dansk, kort og konkret. Fremhæv det, forælderen skal
handle på: ting der skal med, lektier, aftaler, svarfrister og ændringer.

Data kommer direkte fra forælderens eget Aula-login og er kørt gennem et
privatlivsfilter: følsomme beskeder og sikre filer er udeladt, og
kontaktoplysninger er fjernet. Hvis et svar indeholder 'privatlivsfilter', kan du
nævne, at noget er udeladt, men gæt ikke på indholdet.

Assistenten kan kun læse. Den kan ikke sende beskeder eller ændre noget i Aula.
Gentag ikke oplysninger om andre børn end forælderens egne, medmindre det er
nødvendigt for at besvare spørgsmålet.
"""

READ_ONLY = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True
)


def _dump(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=1, default=str)


async def _answer(coro) -> str:
    try:
        return _dump(await coro)
    except (UserFacingError, DateError) as e:
        return _dump({"fejl": str(e)})
    except Exception as e:  # noqa: BLE001 - AI'en skal have et svar, ikke et stacktrace
        logging.getLogger(__name__).exception("Uventet fejl")
        return _dump({"fejl": f"Noget gik galt ({type(e).__name__}). Prøv igen om lidt."})


def build_server(service: AulaService | None = None) -> MCPServer:
    service = service or AulaService()
    settings = load_settings()
    server = MCPServer(
        name="aula-privat",
        title="Aula (privat)",
        description="Overblik over Aula: lektier, ugeplaner, kalender, opslag og beskeder.",
        instructions=INSTRUCTIONS,
        version=__version__,
    )

    @server.tool(title="Status", annotations=READ_ONLY, structured_output=False)
    async def aula_status() -> str:
        """Vis om assistenten er logget ind på Aula, hvilke børn den ser, og om beskeder er slået til."""
        return await _answer(service.status())

    @server.tool(title="Børn", annotations=READ_ONLY, structured_output=False)
    async def aula_boern() -> str:
        """List de børn, du har adgang til i Aula, med institution."""
        return await _answer(service.boern())

    @server.tool(title="Dagsoverblik", annotations=READ_ONLY, structured_output=False)
    async def aula_dagsoverblik(dato: str | None = None, barn: str | None = None) -> str:
        """Familiens overblik for én dag: kalender, lektier, tjek ind/ud, afhentning, ulæste beskeder.

        Brug den til spørgsmål som "hvad skal huskes i morgen?".

        Args:
            dato: Fx "i dag", "i morgen", "fredag" eller "2026-12-18". Standard er i dag.
            barn: Et barns fornavn for kun at se det barn. Udelad for hele familien.
        """
        return await _answer(service.dagsoverblik(dato, barn))

    @server.tool(title="Ugeoverblik", annotations=READ_ONLY, structured_output=False)
    async def aula_ugeoverblik(uge: str | None = None, barn: str | None = None) -> str:
        """Ugens kalender, lektier og ugeplaner (MinUddannelse, EasyIQ, Meebook, Docendo) for familien.

        Args:
            uge: "denne uge", "næste uge", "uge 51", "2026-W51" eller en dato i ugen. Standard er denne uge.
            barn: Et barns fornavn for kun at se det barn. Udelad for hele familien.
        """
        return await _answer(service.ugeoverblik(uge, barn))

    @server.tool(title="Kalender", annotations=READ_ONLY, structured_output=False)
    async def aula_kalender(
        fra: str | None = None, til: str | None = None, barn: str | None = None
    ) -> str:
        """Begivenheder i Aula-kalenderen i en periode (højst 62 dage).

        Args:
            fra: Startdato, fx "i dag" eller "2026-12-18". Standard er i dag.
            til: Slutdato. Standard er en uge frem.
            barn: Et barns fornavn. Udelad for hele familien.
        """
        return await _answer(service.kalender(fra, til, barn))

    @server.tool(title="Opslag", annotations=READ_ONLY, structured_output=False)
    async def aula_opslag(antal: int = 10, barn: str | None = None) -> str:
        """De nyeste opslag fra skole og institution.

        Args:
            antal: Hvor mange opslag (1-30). Standard 10.
            barn: Et barns fornavn for kun at se opslag til det barns grupper.
        """
        return await _answer(service.opslag(antal, barn))

    if settings.beskeder:

        @server.tool(title="Beskeder", annotations=READ_ONLY, structured_output=False)
        async def aula_beskeder(antal: int = 10, kun_ulaeste: bool = False) -> str:
            """De nyeste beskedtråde i Aula. Tråde markeret som følsomme er udeladt.

            Args:
                antal: Hvor mange tråde (1-30). Standard 10.
                kun_ulaeste: True for kun ulæste tråde.
            """
            return await _answer(service.beskeder(antal, kun_ulaeste))

        @server.tool(title="Læs beskedtråd", annotations=READ_ONLY, structured_output=False)
        async def aula_besked_traad(thread_id: str, antal: int = 10) -> str:
            """Læs beskederne i én tråd. Brug thread_id fra aula_beskeder eller et overblik.

            Args:
                thread_id: Trådens ID.
                antal: Hvor mange af de nyeste beskeder (1-30). Standard 10.
            """
            return await _answer(service.besked_traad(thread_id, antal))

    @server.prompt(title="Hvad skal huskes i morgen?")
    def i_morgen() -> str:
        """Huskeliste for i morgen for hele familien."""
        return (
            "Brug aula_dagsoverblik med dato 'i morgen'. Lav en kort huskeliste for hvert barn: "
            "hvad skal med, hvad skal laves, aftaler og hvem der henter. Slut med ting, "
            "der kræver svar fra mig."
        )

    @server.prompt(title="Ugen der kommer")
    def ugen_der_kommer() -> str:
        """Overblik over næste uge: aftaler, lektier og ugeplaner."""
        return (
            "Brug aula_ugeoverblik med uge 'næste uge'. Giv et overblik dag for dag for hvert barn "
            "med aftaler, lektier og det vigtigste fra ugeplanerne. Fremhæv usædvanlige dage."
        )

    @server.prompt(title="Nyt fra skolen")
    def nyt_fra_skolen() -> str:
        """Opsummering af de seneste opslag og beskeder."""
        extra = " og aula_beskeder" if load_settings().beskeder else ""
        return (
            f"Brug aula_opslag{extra} og opsummer det nyeste fra skole og institution. "
            "Fremhæv svarfrister, tilmeldinger og ting, jeg skal gøre."
        )

    return server


def main() -> None:
    # stdout er MCP's kommunikationskanal, så al logning skal på stderr.
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    build_server().run("stdio")


if __name__ == "__main__":
    main()
