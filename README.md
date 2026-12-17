# Aula Privat Assistent

Få overblik over Aula direkte i Claude-appen: lektier, ugeplaner, kalender, opslag og beskeder for hele familien.

- **Gratis og open source.** Intet abonnement.
- **Kører på din egen computer.** Der er ingen server hos en mellemmand, og dit login bliver ikke givet til nogen andre.
- **Kan kun læse.** Assistenten kan ikke sende beskeder eller ændre noget i Aula.
- **Har et privatlivsfilter.** Følsomme beskeder springes over, og kontaktoplysninger fjernes, før noget sendes til AI'en.

> Dette er et uofficielt projekt. Det er ikke lavet af eller tilknyttet Aula, KOMBIT, Anthropic eller de betalte Aula-assistenter. Du bruger det på eget ansvar. Læs afsnittet [Privatliv](#privatliv--læs-det-her-først), før du går i gang.

---

## Indhold

- [Hvad kan den?](#hvad-kan-den)
- [Sådan hænger det sammen](#sådan-hænger-det-sammen)
- [Privatliv: læs det her først](#privatliv--læs-det-her-først)
- [Det skal du bruge](#det-skal-du-bruge)
- [Installation på Windows](#installation-på-windows)
- [Installation på Mac](#installation-på-mac)
- [Sådan bruger du den](#sådan-bruger-du-den)
- [Indstillinger og nyt login](#indstillinger-og-nyt-login)
- [Frakobl og slet det hele](#frakobl-og-slet-det-hele)
- [Fejlfinding](#fejlfinding)
- [Privatlivsfilteret i detaljer](#privatlivsfilteret-i-detaljer)
- [Hvor ligger hvad?](#hvor-ligger-hvad)
- [For nysgerrige: teknikken](#for-nysgerrige-teknikken)
- [Licens og tak](#licens-og-tak)

---

## Hvad kan den?

| Funktion | Hvad du får |
|---|---|
| **Dagsoverblik** | For hele familien eller ét barn: kalender, lektier til dagen, ind- og udtjekning, hvem der henter, og ulæste beskeder |
| **Ugeoverblik** | Ugens kalender plus lektier og ugeplaner fra MinUddannelse, EasyIQ, Meebook og Docendo |
| **Kalender** | Begivenheder i en periode på op til 62 dage |
| **Opslag** | De nyeste opslag fra skole og institution |
| **Beskeder** *(kan slås til)* | Beskedtråde og indholdet af en tråd. Tråde, som Aula har markeret som følsomme, bliver aldrig læst |
| **Genveje** | "Hvad skal huskes i morgen?", "Ugen der kommer" og "Nyt fra skolen" i Claude-appens menu |

Du kan for eksempel spørge:

- *Hvad skal børnene huske i morgen?*
- *Har Emma lektier for til fredag?*
- *Hvad står der i Olivers ugeplan for næste uge?*
- *Er der nogen tilmeldinger eller svarfrister, jeg skal holde øje med?*
- *Hvornår er der juleafslutning?*

## Sådan hænger det sammen

```
Claude-appen  <->  Aula Privat Assistent  <->  Aula (og skolens værktøjer)
(på din computer)    (på din computer)
```

1. Du logger ind på Aula med MitID én gang, i et vindue på din egen computer.
2. Loginnet gemmes krypteret på din computer.
3. Når du stiller Claude et spørgsmål, henter assistenten de nødvendige oplysninger fra Aula, kører dem gennem privatlivsfilteret og giver dem til Claude.
4. Claude svarer dig.

## Privatliv – læs det her først

- **Det, assistenten henter, bliver sendt til Claude.** Når Claude bruger assistenten, bliver de filtrerede Aula-oplysninger en del af samtalen og sendes til Anthropic, ligesom alt andet du skriver til Claude. Slå træning fra i Claude-appen under **Indstillinger → Privatliv → "Help improve Claude"**.
- **Aula indeholder oplysninger om andre børn.** Opslag og især beskeder handler ofte om andre børn og forældre, og de har ikke sagt ja til, at oplysningerne sendes til en AI. Derfor er beskeder **slået fra**, medmindre du selv slår dem til, og filteret springer følsomme tråde over. Brug assistenten med omtanke.
- **Retsstillingen er uafklaret.** KOMBIT, der ejer Aula, har ikke godkendt løsninger som denne, og det er ikke afklaret, hvordan reglerne for databeskyttelse gælder for forældre, der bruger AI på deres Aula. Det er dit eget ansvar, hvordan du bruger den.
- **Dit MitID bliver ikke delt.** Du logger selv ind på din egen computer, og loginnet forlader aldrig computeren. På Windows er det krypteret med Windows' egen beskyttelse (DPAPI), så kun din Windows-bruger kan læse det.

## Det skal du bruge

- En computer med **Windows 10/11** eller **macOS**
- **Claude-appen** til computeren (hent den på [claude.ai/download](https://claude.ai/download)) og en Claude-konto
- **MitID-appen** (eller en MitID-kodeviser) og dit MitID-brugernavn. Du kan finde brugernavnet på [mitid.dk](https://mitid.dk)
- **Internet fra Danmark.** MitID-login fra en udenlandsk forbindelse kan blive blokeret
- **uv**, et lille program der henter Python og de rigtige pakker. På Windows tilbyder installationen selv at installere det

## Installation på Windows

1. **Hent programmet.** Tryk på den grønne knap **Code → Download ZIP** øverst på denne side. Højreklik på zip-filen, og vælg **Udpak alle**.
2. **Start installationen.** Åbn den udpakkede mappe, og dobbeltklik på **`installer.cmd`**.
   - Hvis Windows viser *"Windows beskyttede din pc"*, er det fordi filen er hentet fra internettet. Du kan åbne `installer.cmd` i Notesblok og se, hvad den gør. Tryk så på **Flere oplysninger → Kør alligevel**.
   - Mangler du uv, bliver du spurgt, om det skal installeres. Svar **J**.
3. **Svar på spørgsmålene:**
   - Vil du fortsætte? **J**
   - Må assistenten læse beskeder? Du vælger selv (se [Privatliv](#privatliv--læs-det-her-først))
   - Dit MitID-brugernavn
4. **Log ind med MitID.** Der vises en QR-kode i vinduet. Åbn MitID-appen, tryk på QR-scanneren, og hold telefonen stille på koden. Koden består af to halvdele, der skifter plads. Godkend derefter i appen.
5. **Genstart Claude-appen helt.** Luk den, og luk den også ved uret nederst til højre (højreklik på Claude-ikonet → Afslut). Åbn den så igen.
6. **Slå træning fra** i Claude: Indstillinger → Privatliv → "Help improve Claude".

Programmet bliver installeret i `%LOCALAPPDATA%\AulaPrivatAssistent`, så du kan slette den downloadede mappe bagefter.

## Installation på Mac

1. Hent og udpak programmet som beskrevet under Windows (**Code → Download ZIP**).
2. Åbn **Terminal**, og installer uv, hvis du ikke har det:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
   Luk Terminal, og åbn den igen.
3. Start installationen. Ret stien, hvis mappen ligger et andet sted:
   ```bash
   cd ~/Downloads/aula-privat-assistent-main
   sh installer.command
   ```
4. Følg trin 3 til 6 fra Windows-vejledningen. På Mac afslutter du Claude med **⌘Q**.

Programmet bliver installeret i `~/Library/Application Support/AulaPrivatAssistent`.

## Sådan bruger du den

Skriv til Claude, som du plejer. Claude bruger selv Aula-værktøjerne, når dit spørgsmål handler om skole eller institution.

Du kan også trykke på **+** i chatfeltet og vælge en af Aula-genvejene:

- **Hvad skal huskes i morgen?** giver en huskeliste for hvert barn
- **Ugen der kommer** giver overblik over næste uge dag for dag
- **Nyt fra skolen** opsummerer de nyeste opslag (og beskeder, hvis de er slået til)

Første gang Claude vil bruge et Aula-værktøj, spørger appen måske, om den må. Det kan du godkende.

## Indstillinger og nyt login

**Er du blevet logget ud?** Hvis Claude siger, at du ikke er logget ind, så dobbeltklik på **`log-ind.cmd`** i `%LOCALAPPDATA%\AulaPrivatAssistent` (Mac: `log-ind.command`). Genstart derefter Claude-appen.

**Vil du slå beskeder til eller fra?** Kør `installer.cmd` igen, og svar på spørgsmålet om beskeder. Du kan også skrive dette i et kommandovindue:

```bat
"%LOCALAPPDATA%\AulaPrivatAssistent\.venv\Scripts\python.exe" -m aula_privat beskeder til
```

Skriv `fra` i stedet for `til` for at slå dem fra. Genstart derefter Claude-appen helt.

**Se status:**

```bat
"%LOCALAPPDATA%\AulaPrivatAssistent\.venv\Scripts\python.exe" -m aula_privat status
```

**Opdatering:** Hent den nyeste ZIP, og kør `installer.cmd` igen. Dine indstillinger og dit login bliver bevaret.

## Frakobl og slet det hele

Luk Claude-appen helt, og dobbeltklik så på **`frakobl.cmd`** (Mac: `frakobl.command`). Det fjerner:

- Aula-assistenten fra Claude-appens opsætning. Der gemmes en sikkerhedskopi af opsætningen først.
- Dit gemte Aula-login og dine indstillinger
- Programmappen
- Login fra en eventuel tidligere opsætning med `@ilenhart/aula-mcp-server` (mappen `.aula-mcp`)

Genstart Claude-appen bagefter.

## Fejlfinding

**Aula dukker ikke op i Claude**
- Luk Claude-appen *helt* (også ved uret), og åbn den igen.
- Tjek, at installationen sluttede med "Færdig!".
- Kig i Claude-appens log: `%LOCALAPPDATA%\Claude\logs\mcp-server-aula-privat.log` (Mac: `~/Library/Logs/Claude/mcp-server-aula-privat.log`).
- Det er ikke sikkert, at lokale værktøjer virker på Claudes gratisplan.

**"Du er ikke logget ind på Aula"**
Kør `log-ind.cmd`, og genstart Claude-appen.

**Login bliver blokeret**
MitID-login kan blive stoppet, hvis din forbindelse ikke er dansk, fx på VPN eller i udlandet. Prøv igen fra en dansk forbindelse.

**MitID siger noget om en "privat organisation"**
Assistenten prøver automatisk igen på den rigtige måde. Ellers kør `log-ind.cmd` igen.

**Der kommer ingen lektier eller ugeplaner**
Assistenten understøtter MinUddannelse, EasyIQ, Meebook og Docendo. Hvis din skole bruger noget andet, eller skolen ikke har lagt noget ud, er der ikke noget at hente.

**Claude fra Microsoft Store**
Installationen finder selv opsætningen, også når Claude-appen er installeret fra Microsoft Store.

**Fandt du en fejl?** Opret en [issue](../../issues) på GitHub. Skriv aldrig dit login, dit MitID-brugernavn eller indhold fra Aula i en issue.

## Privatlivsfilteret i detaljer

Alt, hvad assistenten henter, går gennem filteret i [`privacy.py`](src/aula_privat/privacy.py), før Claude får det.

**Udelades helt:**
- Beskedtråde, som Aula har markeret som følsomme, og sikre filer
- Mailadresser, telefonnumre og adresser
- Profilbilleder, links og interne ID-numre
- Modtagerlister på beskeder (de andre forældre i en tråd)
- Beskeder, hvis du ikke har slået dem til. Du får kun at vide, hvor mange ulæste der er

**Fjernes fra fritekst:**
- Mailadresser, danske telefonnumre og CPR-numre bliver erstattet med fx `[telefon fjernet]`

**Bliver sendt videre:**
- Titler, tidspunkter, steder, lektier, ugeplaner, opslag og (hvis slået til) beskeder, og navnene på dem, der har skrevet dem. Det er jo dem, du spørger om.

Filteret er ikke en anonymisering, og det kan ikke garantere, at alt følsomt bliver fanget, for eksempel et telefonnummer, der er skrevet på en usædvanlig måde.

## Hvor ligger hvad?

| Hvad | Windows | Mac |
|---|---|---|
| Programmet | `%LOCALAPPDATA%\AulaPrivatAssistent` | `~/Library/Application Support/AulaPrivatAssistent` |
| Dit login (krypteret) | `...\AulaPrivatAssistent\data\login.bin` | `.../AulaPrivatAssistent/data/login.bin` |
| Indstillinger | `...\AulaPrivatAssistent\data\indstillinger.json` | `.../AulaPrivatAssistent/data/indstillinger.json` |
| Claude-appens opsætning | `%APPDATA%\Claude\claude_desktop_config.json` | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Sikkerhedskopier af opsætningen | Samme mappe, `...json.backup-DATO` | Samme mappe, `...json.backup-DATO` |

**Hvilke servere kontaktes?** Assistenten taler kun med Aula, MitID, UniLogin og de skoleværktøjer, Aula selv bruger (MinUddannelse, EasyIQ, Meebook, Docendo, MoMo). Den sender ikke data til andre servere, og der er ingen sporing. Under installationen hentes uv, Python og pakker fra deres officielle steder (astral.sh, GitHub og PyPI).

På Mac og Linux gemmes loginnet i en fil, som kun din bruger kan læse, men det er ikke krypteret.

## For nysgerrige: teknikken

- **MCP-server** skrevet i Python (`mcp` 2.3). Claude-appen starter den lokalt.
- **Aula-adgang** gennem biblioteket [`aula`](https://github.com/nickknissen/aula) af Nick Nissen (MIT), version 1.28.1.
- **Låste versioner:** Alle pakker er låst med hashes i `uv.lock`, så alle får præcis de samme versioner.

**Værktøjer**

| Navn | Funktion |
|---|---|
| `aula_status` | Login, børn og indstillinger |
| `aula_boern` | Dine børn og deres institution |
| `aula_dagsoverblik` | `dato` ("i morgen", "fredag", "2026-12-18"), `barn` |
| `aula_ugeoverblik` | `uge` ("næste uge", "uge 2", "2027-W2"), `barn` |
| `aula_kalender` | `fra`, `til` (højst 62 dage), `barn` |
| `aula_opslag` | `antal` (1-30), `barn` |
| `aula_beskeder` | `antal`, `kun_ulaeste`. Findes kun, hvis beskeder er slået til |
| `aula_besked_traad` | `thread_id`, `antal`. Findes kun, hvis beskeder er slået til |

**Kommandoer**

```
aula-privat install     installer eller opdater
aula-privat login       log ind med MitID
aula-privat logout      slet dit gemte login
aula-privat status      vis status
aula-privat beskeder til|fra
aula-privat uninstall   fjern det hele
aula-privat server      MCP-serveren (bruges af Claude-appen)
```

**Udvikling**

```bash
uv sync
uv run pytest
```

**Status:** Dette er version 1.0. Testene kører med falske Aula-data, fordi et rigtigt MitID-login ikke kan testes automatisk. Windows-krypteringen og `.cmd`-filerne er ikke testet bredt endnu. Meld gerne tilbage, om det virker for dig.

## Licens og tak

MIT-licens, se [LICENSE](LICENSE).

Tak til [Nick Nissen](https://github.com/nickknissen/aula) for `aula`-biblioteket, der gør det tunge arbejde med MitID og Aula. Projektet bygger også på [Model Context Protocol](https://modelcontextprotocol.io).
