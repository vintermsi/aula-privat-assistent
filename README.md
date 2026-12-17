# Aula Privat Assistent

**Spørg Claude om alt fra Aula: lektier, ugeplaner, kalender, opslag og beskeder for hele familien.**

- **Gratis.** Intet abonnement.
- **Privat.** Det hele kører på din egen computer. Dit login bliver ikke givet til nogen andre.
- **Nemt.** Du indsætter én linje, og så tager en guide i browseren dig igennem resten.

![Guiden: velkommen, vælg hvad Claude må se, scan QR-koden med MitID, prøv det](docs/guide.png)

> Dette er et uofficielt projekt. Det er ikke lavet af eller tilknyttet Aula, KOMBIT, Anthropic eller de betalte Aula-assistenter. Læs [Privatliv](#privatliv), før du går i gang.

---

## Kom i gang (cirka 5 minutter)

### Det skal du have klar

- ☐ En computer med **Windows** eller **Mac**
- ☐ **Claude-appen** på computeren. Hent den på [claude.ai/download](https://claude.ai/download), installer den, og log ind. Har du den ikke endnu, hjælper guiden dig
- ☐ **MitID-appen** på din telefon (eller en MitID-kodeviser)
- ☐ Dit **MitID-brugernavn**. Det er det, du skriver, når du logger ind med MitID. Du kan finde det på [mitid.dk](https://mitid.dk)

### På Windows

**1. Åbn PowerShell**
Tryk på **Windows-tasten** ⊞, skriv `PowerShell`, og tryk **Enter**. Der åbner et blåt eller sort vindue.

**2. Kopiér og indsæt denne linje**
Klik på kopiér-ikonet til højre for linjen herunder. Gå til PowerShell-vinduet, **højreklik** (så indsættes linjen), og tryk **Enter**.

```powershell
irm https://raw.githubusercontent.com/vintermsi/aula-privat-assistent/main/install.ps1 | iex
```

**3. Tryk Enter, når du bliver spurgt**
Programmet installerer sig selv. Det tager 1-3 minutter første gang. Lad vinduet være åbent.

**4. Følg guiden i din browser**
Din browser åbner en side, der tager dig igennem fem korte trin:
1. Velkommen
2. Vælg, hvad Claude må se
3. Log ind med MitID (scan QR-koden med MitID-appen, eller brug kodeviser)
4. Genstart Claude med ét klik
5. Prøv det!

Så er du færdig. 🎉

### På Mac

**1. Åbn Terminal**
Tryk **⌘ + mellemrum**, skriv `Terminal`, og tryk **Enter**.

**2. Kopiér og indsæt denne linje**
Indsæt med **⌘ + V**, og tryk **Enter**.

```bash
curl -LsSf https://raw.githubusercontent.com/vintermsi/aula-privat-assistent/main/install.sh | sh
```

**3. Følg resten** som på Windows: tryk Enter, når du bliver spurgt, og følg guiden i browseren.

<details>
<summary><b>Vil du hellere undgå PowerShell eller Terminal?</b> Klik her</summary>

1. Tryk på den grønne knap **Code → Download ZIP** øverst på denne side.
2. Højreklik på zip-filen, og vælg **Udpak alle**.
3. Åbn den udpakkede mappe, og dobbeltklik på **`installer.cmd`**. På Mac: højreklik på `installer.command`, og vælg **Åbn**.
4. Hvis Windows viser *"Windows beskyttede din pc"*, så tryk **Flere oplysninger → Kør alligevel**. Advarslen kommer, fordi filen er hentet fra internettet.
5. Svar **J**, hvis du bliver spurgt, om uv skal installeres. Følg derefter guiden i browseren.

</details>

---

## Sådan bruger du den

Skriv til Claude, som du plejer. Claude henter selv oplysningerne fra Aula, når du spørger om skole eller institution. For eksempel:

- *Hvad skal børnene huske i morgen?*
- *Har Emma lektier for til fredag?*
- *Hvad står der i Olivers ugeplan for næste uge?*
- *Er der tilmeldinger eller svarfrister, jeg skal huske?*
- *Hvornår er der juleafslutning?*

**Genveje:** Tryk på **+** i chatfeltet, og vælg *Hvad skal huskes i morgen?*, *Ugen der kommer* eller *Nyt fra skolen*.

**Første gang** spørger Claude, om den må bruge Aula. Tryk **Tillad**.

**Bliver du logget ud?** Så skriv **"log mig ind på Aula"** til Claude. Der åbner en side i din browser, hvor du logger ind igen. På Windows kan du også bruge Start-menuen: **Aula Privat Assistent → Log ind på Aula**.

---

## Hvis noget går galt

<details>
<summary><b>Der står "irm" is not recognized (eller "'irm' genkendes ikke")</b></summary>

Så er du i **Kommandoprompt** og ikke i PowerShell. Luk vinduet, tryk på **Windows-tasten**, skriv `PowerShell`, og tryk **Enter**. Indsæt så linjen igen.

</details>

<details>
<summary><b>Der sker ingenting, når jeg har indsat linjen</b></summary>

Vent et minut. Første gang skal programmet hente Python, og så kan der gå lidt tid, før der står noget nyt i vinduet.

</details>

<details>
<summary><b>Browseren åbner ikke</b></summary>

I vinduet står en adresse, der starter med `http://127.0.0.1:`. Kopiér den ind i din browser. Lad vinduet være åbent imens.

</details>

<details>
<summary><b>Login med MitID virker ikke</b></summary>

- Tjek, at du har skrevet dit **MitID-brugernavn** og ikke dit Aula-navn.
- Bruger du **kodeviser**, så vælg "Kodeviser" på login-siden. Tryk på knappen på kodeviseren for en ny kode, hvis koden bliver afvist.
- Hold telefonen **stille** foran QR-koden. Koden skifter mellem to halvdele, og appen skal se dem begge.
- Bruger du **VPN**, eller er du i **udlandet**? Så kan login blive stoppet. Prøv fra en almindelig dansk forbindelse.
- Tryk **Log ind** igen på siden. Du kan prøve så mange gange, du vil.

</details>

<details>
<summary><b>Aula dukker ikke op i Claude</b></summary>

1. Luk Claude-appen **helt**. På Windows: højreklik på Claude-ikonet ved uret nederst til højre, og vælg **Afslut** (Quit). På Mac: tryk **⌘Q**.
2. Åbn Claude igen.
3. Hjælper det ikke, så kør installationslinjen igen.

Det er ikke sikkert, at lokale værktøjer virker på Claudes gratisplan.

</details>

<details>
<summary><b>Claude siger, at jeg ikke er logget ind</b></summary>

Skriv **"log mig ind på Aula"** til Claude, eller vælg **Log ind på Aula** i Start-menuen under *Aula Privat Assistent*. Du kan også dobbeltklikke på **`log-ind.cmd`** i mappen `%LOCALAPPDATA%\AulaPrivatAssistent` (Mac: `log-ind.command` i `~/Library/Application Support/AulaPrivatAssistent`).

</details>

<details>
<summary><b>Der kommer ingen lektier eller ugeplaner</b></summary>

Assistenten understøtter MinUddannelse, EasyIQ, Meebook og Docendo. Bruger skolen noget andet, eller har skolen ikke lagt noget ud endnu, er der ikke noget at hente.

</details>

<details>
<summary><b>Jeg vil ændre, om Claude må læse beskeder</b></summary>

Kør installationslinjen igen, og vælg igen i guiden. Dit login bliver bevaret.

</details>

**Fandt du en fejl?** Opret en [issue](../../issues). Skriv aldrig dit MitID-brugernavn, dit login eller indhold fra Aula i en issue.

---

## Privatliv

- **Det, assistenten henter, bliver sendt til Claude.** Når Claude bruger Aula, bliver de filtrerede oplysninger en del af samtalen og sendes til Anthropic, ligesom alt andet du skriver til Claude. Slå træning fra under **Indstillinger → Privatliv → "Help improve Claude"**. Guiden viser dig hvordan.
- **Aula indeholder oplysninger om andre børn.** Beskeder og opslag handler ofte om andre børn og forældre. Derfor er beskeder slået fra, medmindre du selv vælger dem, og tråde, som Aula har markeret som følsomme, bliver aldrig læst.
- **Retsstillingen er uafklaret.** KOMBIT, der ejer Aula, har ikke godkendt løsninger som denne, og det er ikke afklaret, hvordan reglerne om databeskyttelse gælder for forældre, der bruger AI på deres Aula. Det er dit eget ansvar, hvordan du bruger den.
- **Dit MitID bliver ikke delt.** Du logger selv ind på din egen computer, og QR-koden vises kun i din browser. Loginnet gemmes på din computer. På Windows er det krypteret med Windows' egen beskyttelse (DPAPI). På Mac gemmes det i en fil, som kun din bruger kan læse.
- **Den kan kun læse.** Assistenten kan ikke sende beskeder eller ændre noget i Aula.

<details>
<summary><b>Privatlivsfilteret i detaljer</b></summary>

Alt, hvad assistenten henter, går gennem filteret i [`privacy.py`](src/aula_privat/privacy.py), før Claude får det.

**Udelades helt:**
- Beskedtråde, som Aula har markeret som følsomme, og sikre filer
- Mailadresser, telefonnumre og adresser
- Profilbilleder, links og interne ID-numre
- Modtagerlister på beskeder (de andre forældre i en tråd)
- Beskeder, hvis du ikke har valgt dem. Du får kun at vide, hvor mange ulæste der er

**Fjernes fra fritekst:** Mailadresser, danske telefonnumre og CPR-numre bliver erstattet med fx `[telefon fjernet]`.

**Bliver sendt videre:** Titler, tidspunkter, steder, lektier, ugeplaner, opslag, beskeder (hvis valgt) og navnene på dem, der har skrevet dem. Det er jo dem, du spørger om.

Filteret er ikke en anonymisering, og det kan ikke garantere, at alt bliver fanget, fx et telefonnummer skrevet på en usædvanlig måde.

**Servere:** Assistenten taler kun med Aula, MitID, UniLogin og de skoleværktøjer, Aula selv bruger (MinUddannelse, EasyIQ, Meebook, Docendo, MoMo). Den har ingen sporing. Under installationen hentes uv, Python og pakker fra deres officielle steder (astral.sh, GitHub og PyPI).

</details>

---

## Fjern det hele

**Windows:** Åbn Start-menuen, find **Aula Privat Assistent**, og vælg **Fjern Aula Privat Assistent**. (Eller dobbeltklik på `frakobl.cmd` i mappen `%LOCALAPPDATA%\AulaPrivatAssistent`.)

**Mac:** Dobbeltklik på `frakobl.command` i `~/Library/Application Support/AulaPrivatAssistent`.

Den lukker Claude et øjeblik og fjerner:
- Aula fra Claude-appen (der gemmes en sikkerhedskopi af Claudes opsætning)
- dit login og dine indstillinger
- selve programmet og genvejene i Start-menuen

Bagefter åbner den Claude igen.

---

## For nysgerrige: teknikken

<details>
<summary>Klik for detaljer</summary>

- **MCP-server** i Python (`mcp` 2.3). Claude-appen starter den lokalt.
- **Aula-adgang** gennem [`aula`](https://github.com/nickknissen/aula) af Nick Nissen (MIT), version 1.28.1. Alle pakker er låst med hashes i `uv.lock`.
- **Guiden og login-siden** kører på `127.0.0.1` på en tilfældig port, med en tilfældig nøgle i adressen og kontrol af Host og Origin.

| Hvad | Windows | Mac |
|---|---|---|
| Programmet | `%LOCALAPPDATA%\AulaPrivatAssistent` | `~/Library/Application Support/AulaPrivatAssistent` |
| Login | `...\data\login.bin` (DPAPI) | `.../data/login.bin` (kun din bruger) |
| Indstillinger | `...\data\indstillinger.json` | `.../data/indstillinger.json` |
| Claudes opsætning | `%APPDATA%\Claude\claude_desktop_config.json` | `~/Library/Application Support/Claude/claude_desktop_config.json` |

**Værktøjer i Claude:** `aula_status`, `aula_log_ind`, `aula_boern`, `aula_dagsoverblik`, `aula_ugeoverblik`, `aula_kalender`, `aula_opslag`, plus `aula_beskeder` og `aula_besked_traad`, hvis beskeder er valgt.

**Kommandoer:** `aula-privat install | login [--terminal] | logout | status | beskeder til|fra | uninstall | server`

**Udvikling:** `uv sync` og `uv run pytest`

**Testet:** 70+ automatiske tests med en simuleret MitID (også kodeviser), gennemløb af installation og frakobling, MCP-protokolversioner fra 2024-11-05 til 2025-11-25, og at alle pakker findes færdigbyggede til Windows (x64 og ARM), Mac (Intel og Apple Silicon) og Linux. Et rigtigt MitID-login kan ikke testes automatisk, så meld gerne tilbage, om det virker for dig.

</details>

## Licens og tak

MIT, se [LICENSE](LICENSE). Tak til [Nick Nissen](https://github.com/nickknissen/aula) for `aula`-biblioteket, der klarer det tunge arbejde med MitID og Aula.
