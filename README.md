<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/phome_aula/brand/dark_logo@2x.png">
  <img src="custom_components/phome_aula/brand/logo@2x.png" alt="PHome Aula" width="420">
</picture></p>

<p align="center"><b>PHome Aula – familiens Aula (og ForældreIntra) i Home Assistant: beskeder læst for jer, aftaler i kalenderen, dagens resumé og tryg afhentning.</b><br>
<i>Aula and ForældreIntra companion for Home Assistant (Danish schools and day care). English summary at the bottom.</i></p>

> **Uofficiel.** PHome Aula er ikke lavet af, godkendt af eller forbundet med Aula eller KOMBIT. "Aula" nævnes kun for at sige,
> hvad integrationen arbejder sammen med.

---

PHome Aula bygger oven på [Aula-integrationen](https://github.com/scaarup/aula), som henter jeres data fra Aula. PHome Aula
læser de nye beskeder og opslag, finder det, I skal gøre eller huske, skriver aktiviteter i jeres kalender og sender en kort besked
til jeres telefoner. I sidepanelet **Aula** ser I børnenes dag, hvad der skal i tasken, ugen og de seneste opslag.

Bruger skolen **ForældreIntra** (SkoleIntra, fx mange fri- og privatskoler), kan den vælges i stedet for Aula eller sammen med
den – indtil videre kun beskeder og stadig eksperimentel ([se nedenfor](#forældreintra-eksperimentel)).

<p align="center"><img src="docs/billeder/guide/10-panel-hele.png" alt="Sidepanelet Aula (opdigtede børn)" width="720"></p>

## Det kan den

Til både dagtilbud og skole. Under **Funktioner** vælger I selv, hvad der skal være slået til – resten er slået fra
(standard: alt undtagen kopiering af Aula-kalendrene). Funktioner, institutionen ikke bruger, viser bare intet.

- **Beskeder læst for jer** – en ny besked fra Aula (eller ForældreIntra) læses af den AI, I vælger. Er den relevant, får I et kort resumé og hvad I skal gøre
  ("Pak madpakke og drikkedunk"). Haster den (i dag/i morgen), får I en tidsfølsom besked.
- **Korte beskeder på telefonen** – beskederne afkortes, så det vigtigste kan ses på låseskærmen. Haster-beskeder afkortes aldrig. Et tryk
  på beskeden åbner panelet, hvor den står i fuld længde. Kan slås fra.
- **Læs beskederne uden at åbne Aula** – panelet viser de vigtige beskeder fra de sidste 14 dage (højst 30): AI'ens korte udgave, og hele
  den oprindelige tekst at folde ud. Det, AI'en finder ligegyldigt, giver ingen besked og ligger bag en lukket linje i bunden.
  Kommer der flere beskeder på én gang, kommer de alle med. Beskeder, I selv nåede at læse i Aula først, vises også, men giver ingen besked.
- **Vedhæftede filer (valgfrit, standard fra)** – mange invitationer og ugeplaner kommer som fil. *Læs vedhæftede PDF-filer* læser teksten
  i jeres egen Home Assistant, viser den i panelet og lader AI'en bruge den. *Læs vedhæftede billeder* sender billeder i beskeder og
  scannede PDF-filer (sammen med *Læs vedhæftede PDF-filer*) til AI'en, som læser teksten i dem. Der skal ikke installeres andet. Selve billederne vises ikke i panelet, og
  Word-filer og links læses ikke – de står med navn.
- **Aktiviteter i kalenderen** – ture, lukkedage, møder m.m. med dato skrives i den kalender, I vælger, med "Medbring: …". Står
  aftalen der allerede samme dag, oprettes den ikke igen.
- **Opslag fra institutionen** – hentes hvert 20. minut kl. 6–20. Dagbogsopslag uden noget at gøre giver ingen besked; de kommer i
  dagens resumé.
- **Dagens resumé** – på hverdage, fra det tidspunkt I vælger (standard 15.30): 2–3 sætninger om, hvad børnene har lavet, og hvad I
  skal huske. Venter på dagens opslag til kl. 17.30. Er barnet ikke mødt, og er der intet opslag, sendes intet.
- **Komme/gå** – status lige nu og de planlagte komme- og hentetider for ugen.
- **Ferie og lukkedage** – institutionens ferieanmodninger ("Dagene op til jul") med svarfrist og status (besvaret/mangler svar) og
  lukkedage. Mangler I at svare, får I en besked – og igen to dage før fristen. Selve svaret giver I i Aula.
- **Helligdage og lukkedage** – besked kl. 18 dagen før en helligdag eller lukkedag ("I morgen: Kristi himmelfartsdag – Solsikken
  holder sandsynligvis lukket") og søndag for næste uge. Dage, hvor mange holder lukket eller har nødpasning (juleaften, mellem jul og
  nytår, grundlovsdag, fredag efter Kristi himmelfart), får et "tjek om der er åbent". Aulas egne lukkedage går forrest. Almindelige
  weekender nævnes ikke.
- **Skole** – ugeplan, lektier/opgaver (Min Uddannelse), huskeliste og dagens skolemad, når skolen bruger dem – og et kort
  **ugens overblik** med AI søndag kl. 18.
- **Farvetema** – vælg mellem tre farvetemaer til sidepanelet (Taskehuset, Solnedgang, Hav).
- **Emoji pr. barn** – barnet får en emoji i panelet, gættet ud fra stuens navn (Hjortestuen → 🦌, Mariehønen → 🐞). Passer intet,
  vises forbogstavet. Kan ændres under Indstillinger → Enheder & tjenester → PHome Aula → tandhjulet (trinnet *Ikoner*).
- **Kopiér Aula-kalendrene** – skema, ugeplan, samtaler og fødselsdage kopieres til jeres kalender (store skemaer springes over). Standard fra.
- **Fødselsdage** – invitationer i beskeder skrives i kalenderen (kræver AI), og med Kopiér Aula-kalendrene kommer Aulas
  fødselsdagskalender med. Slået fra: ingen fødselsdage i kalenderen.
- **Tryg afhentning** – advarsel, hvis Aula siger, at barnet gik med en, der ikke står i feltet **Må hente** (tomt felt = ingen advarsel; skriv også jer selv), eller hvis barnet stemples
  ud, og ingen af jer har været ved institutionen de sidste 45 minutter. **Ingen zone skal oprettes:** institutionen slås op i
  OpenStreetMap ud fra navn og kommune fra Aula, og I bekræfter stedet på et kort under opsætningen.
- **Sidepanel** – børnenes dag lige nu med tidslinje, dagens resumé (og "Lav resumé nu"), pak tasken i dag og i morgen, ulæst besked,
  ugen (bladr to uger frem med pilene), seneste opslag og samtaler. Følger jeres Home Assistant-tema. Ugen viser alle
  dagens moduler og aftaler. Ting i **Pak tasken**, der kun kommer fra skemaet, er mærket "(efter skemaet)": er timen aflyst
  i ugeplanen, ved panelet det ikke.
- **Delebørn** – valgfrit: bor et barn kun hos jer en del af tiden, kan beskeder, resumé, påmindelser og panelet holde sig til
  jeres dage ([Delebørn](#delebørn-valgfrit)).
- **ForældreIntra** – eksperimentelt: beskeder fra skoler med ForældreIntra/SkoleIntra ([ForældreIntra](#forældreintra-eksperimentel)).
- **Skyggetilstand** – slået til fra start, så I kan se, om PHome Aula forstår tingene rigtigt, før den gør noget. I skygge læses og
  vises alt i panelet, men intet sendes til telefonerne, og intet skrives i kalendere (en valgt AI læser dog stadig teksterne).
  Slår I den fra, begynder de funktioner, I har slået til, at arbejde – se [Når skyggetilstand slås fra](#når-skyggetilstand-slås-fra).

## Når skyggetilstand slås fra

Så sker der det her – kun for de funktioner, I har slået til:

**Beskeder på telefonerne**
- Nye beskeder fra Aula (og ForældreIntra): med AI et kort resumé af det relevante og hvad I skal gøre; haster noget, kommer det som
  en vigtig besked. Uden AI: afsender og begyndelsen af beskeden (kun direkte beskeder, ikke opslag).
- Dagens resumé på hverdage fra det tidspunkt, I vælger (standard 15.30).
- "Husk i morgen" kl. 18 før en helligdag eller lukkedag, og søndag et overblik over næste uge.
- Påmindelse, hvis I mangler at svare på en ferieanmodning – og igen to dage før fristen.
- Ugens overblik for skolebørn søndag kl. 18 (kræver AI).
- Advarsel ved afhentning, hvis barnet går med en, der ikke står i **Må hente**, eller stemples ud, uden at nogen af jer har været der.

**I kalenderen**
- Aftaler, som AI'en finder i beskederne (forældremøde, udflugt, fødselsdag …).
- Aulas egne kalendere, hvis **Kopiér Aula-kalendrene** er slået til (standard fra).

Ferie- og fristpåmindelser, der kom, mens skyggen var slået til, huskes ikke som sendt – de kommer, når skyggen slås fra. Gamle
beskeder fra før installationen sendes ikke.

## Udseende

Sidepanelet følger jeres Home Assistant-tema (lyst eller mørkt). Farvetemaet vælges under Indstillinger → Enheder & tjenester → PHome Aula → tandhjulet.
Hvert barn har sin egen farve overalt. Billederne viser opdigtede børn.

| Tema | Lyst | Mørkt |
|---|---|---|
| **Taskehuset** | <img src="docs/billeder/design/taskehuset-lys.png" alt="Taskehuset, lyst tema" width="380"> | <img src="docs/billeder/design/taskehuset-moerk.png" alt="Taskehuset, mørkt tema" width="380"> |
| **Solnedgang** | <img src="docs/billeder/design/solnedgang-lys.png" alt="Solnedgang, lyst tema" width="380"> | <img src="docs/billeder/design/solnedgang-moerk.png" alt="Solnedgang, mørkt tema" width="380"> |
| **Hav** | <img src="docs/billeder/design/hav-lys.png" alt="Hav, lyst tema" width="380"> | <img src="docs/billeder/design/hav-moerk.png" alt="Hav, mørkt tema" width="380"> |

| Telefon · ét barn | Telefon · flere børn |
|---|---|
| <img src="docs/billeder/design/mobil-moerk-1barn.png" alt="Telefon, ét barn, mørkt tema" width="260"> | <img src="docs/billeder/design/mobil-lys-3boern.png" alt="Telefon, flere børn, lyst tema" width="260"> |

På telefonen har panelet Home Assistants menuknap (☰), så I kan komme videre til resten af Home Assistant.

## Krav

- Home Assistant 2026.11 eller nyere.
- [Aula-integrationen](https://github.com/scaarup/aula), sat op og logget ind med MitID (forælder) – **eller** et almindeligt
  ForældreIntra-login (se [ForældreIntra](#forældreintra-eksperimentel)). Begge dele kan bruges samtidig.

## Valgfrit

- En AI-integration med en AI Task (bedst) eller en samtaleagent, fx Google Gemini, OpenAI eller en lokal model (Ollama) – se [Uden AI](#uden-ai).
- Home Assistant-appen på telefonerne (beskeder og placering til afhentningsvagten).
- En kalender (aktiviteter fra beskeder).

## Uden AI

AI er valgfri. Uden AI virker det meste stadig – kun det, der kræver, at en tekst bliver læst og forstået, falder bort:

| Virker uden AI | Kræver AI |
|---|---|
| Sidepanelet med børnenes dag, ugen, ferie og lukkedage, skole og de seneste opslag | Resumé af nye beskeder og "hvad skal I gøre" |
| Kort besked på telefonen om en ny Aula-besked (afsender og første linjer) | Aktiviteter fra beskeder skrevet i kalenderen |
| Komme/gå og afhentningsvagten | Vigtige opslag sendt til telefonen |
| Ferieanmodninger med påmindelse før svarfristen | Dagens resumé |
| Helligdage og lukkedage | Ugens overblik (skole) om søndagen |
| Kopiér Aula-kalendrene til jeres kalender | |

## Installation

**Trin for trin med billeder: [Installationsguide](docs/INSTALLATION.md).** Til Aula kræver PHome Aula
[Aula-integrationen](https://github.com/scaarup/aula) (scaarup) – den logger ind i Aula med jeres MitID; PHome Aula bygger oven på den.
Bruger I kun ForældreIntra, er den ikke nødvendig.

1. Installér **Aula** og sæt den op (springes over ved kun ForældreIntra).
2. Installér **PHome Aula** via Markedspladsen (HACS) – se guiden – og genstart Home Assistant.
3. **Indstillinger → Enheder & tjenester → Tilføj integration → PHome Aula.** Vælg skolens system (Aula, ForældreIntra eller begge). Børnene findes selv – vælg dem, og vælg
   telefoner, kalender og AI.
4. Se sidepanelet **Aula**. Når I er trygge ved det, I ser, så slå **Skyggetilstand** fra under integrationens indstillinger (tandhjulet – tryk **Indsend** gennem alle trin, så det gemmes).

## Børnedata og privatliv

Vælger I en AI i skyen (fx Google Gemini eller OpenAI), får den teksten fra beskeder og opslag – kun billeder, hvis I selv slår det til. Teksten kan også
nævne andre børn. Vil I ikke sende teksterne til en AI-tjeneste, så vælg en lokal model (fx Ollama) eller ingen AI. Uden AI får I
stadig korte beskeder om nye Aula-beskeder, ferie og helligdage, og panelet viser komme/gå.

Valgfrit kan I slå **Skjul navne for AI'en** til (standard fra). Så erstattes kendte navne skrevet med stort – jeres børn, afsenderen, navnene i
felterne Spring afsendere over og Må hente, og klassekammerater fra Aulas fødselsdagskalender – samt telefonnumre (8 cifre i træk, også med mellemrum som 22 33 44 55, og +45-numre) og e-mails med
pladsholdere, og CPR-numre fjernes, før teksten sendes. Navnene sættes tilbage i beskeder og kalender. Det er ikke fuld
anonymisering: ukendte navne (fx vikarer og børn i andre klasser), stue og institution sendes stadig, og resuméerne kan blive lidt
mindre præcise. Idéen kommer fra DKAnord.

To valg er slået fra, til I selv slår dem til:

- **Læs vedhæftede PDF-filer:** PDF'en hentes fra Aula og læses i jeres egen Home Assistant. Kun teksten går til AI'en, på samme måde som
  beskedens tekst (også med Skjul navne). Filen gemmes ikke.
- **Læs vedhæftede billeder:** billeder i beskeder (højst 4) og scannede PDF-filer i beskeder (sammen med *Læs vedhæftede PDF-filer*) sendes til AI'en. Det gælder også almindelige fotos,
  hvor andre børn kan være med, og tekst om fødselsdage inde i et billede. Vælger I en AI i skyen, så tænk over det, før I slår det til.
  Billeder i opslag sendes aldrig. Med Skjul navne slået til sendes ingen billeder, for navne i et billede kan ikke skjules.

PHome Aula gemmer kun lidt, og kun lokalt i Home Assistant: det, panelet viser (seneste resumé, ugens overblik og de seneste
beskeder – højst 40 og højst 14 dage, med hele teksten, også fra PDF-filer), og hvad der allerede er behandlet eller sendt (id'er og tidspunkter).

- **Hvad AI'en får:** børnenes fornavne, institution og stue, beskedernes og opslagenes tekst med afsenderens navn og – med
  Skole – ugeplan, opgaver og huskeliste. PHome Aula tilføjer aldrig selv børnenes efternavne, CPR, komme/gå-tider eller
  position. Skjult tekst i beskeder sendes ikke. Er fødselsdage slået fra, sendes en besked eller et opslag om en fødselsdag ikke
  enkeltvis til AI'en (dagens resumé får stadig alle dagens opslag).
- **AI'en kan ikke styre jeres hjem:** teksten fra Aula markeres som data, AI'ens svar renses for links, og en samtaleagent,
  der må styre Home Assistant, kan ikke vælges. Bedst er en AI Task, som slet ikke kan styre noget.
- **Hvem kan se panelet:** alle, der kan logge ind i jeres Home Assistant, kan åbne panelet Aula og læse beskederne – også et barns login eller en skærm på væggen.
- **Fejlrapport:** under Indstillinger → Enheder & tjenester → PHome Aula → ⋮ → Download diagnostik får I en fil uden navne,
  beskeder og steder.
- **Kun læsning i Aula:** PHome Aula læser fra Aula og ændrer aldrig noget dér – beskeder bliver ikke markeret som læst, ingen svar på ferieanmodninger, ingen sygemelding,
  ingen ændrede komme/gå-tider.
- **OpenStreetMap:** ved opsætningen af afhentningsvagten sendes kun institutionens navn og kommune til OpenStreetMap (Nominatim) –
  aldrig børnenes navne eller jeres position. Telefonernes placering bruges kun lokalt.

## Delebørn (valgfrit)

Bor et barn kun hos jer en del af tiden, kan PHome Aula holde sig til jeres dage. Det er slået fra, indtil I vælger det under
**Indstillinger → Enheder & tjenester → PHome Aula → tandhjulet** (trinnet *Delebørn*). Vælger I ingen børn, er alt som før.

**Hvornår er barnet hos jer?** Én af tre måder pr. barn:

- **Kalender** – fx samværskalenderen: de dage, en aftale dækker (heldags eller over flere dage). Kun aftaler med et bestemt
  ord i titlen tæller (som standard barnets navn), eller alle aftaler i kalenderen.
- **Fast rytme** – fx 7/7 eller 9/5 fra en dag, hvor barnet kommer til jer.
- **Kontakt eller skema i Home Assistant** – tændt betyder "hos os i dag". Den kender kun i dag.

**Hvad skal kun gælde jeres dage?** For hver del vælger I *Altid*, *Kun mine dage* eller *Mine dage + dagen før*:
beskeder og opslag, dagens resumé og ugens overblik, afhentningsvagten, påmindelser om fridage og ferie, aftaler og skole i panelet samt komme/gå
(status og planlagte tider – som standard altid).
**Haster-beskeder** (fx syg eller hent tidligere) kan altid komme igennem. Andre børn i familien er altid med.
Kan kalenderen ikke læses, sendes beskeder som normalt (hellere én for meget end én for lidt).
Beskeder på de andre dage eftersendes ikke, men handler en besked om en af jeres dage (fx idrætstøj onsdag), sendes den med det samme.
Uden AI (eller når AI'en ikke svarer) kan PHome Aula ikke se, om en besked haster – med "Haster-beskeder kommer altid" sendes den så.
Afhentningsvagt og komme/gå har kun *Altid* og *Kun mine dage*. Feriepåmindelsen før svarfristen sendes altid.

## ForældreIntra (eksperimentel)

Mange privat- og friskoler bruger ForældreIntra (SkoleIntra) i stedet for Aula. Ved opsætningen (og senere under Indstillinger)
vælger I **Aula**, **ForældreIntra** eller **begge**.

- **Det virker:** nye ForældreIntra-beskeder læses af AI'en ligesom Aula-beskeder – kort besked på telefonen, aktiviteter i
  kalenderen og **Skjul navne** (hvis slået til). Uden AI: kort besked med afsender og første linjer.
- **Det virker ikke (endnu):** ugeplan, lektier og ugens overblik, opslag, dagens resumé, komme/gå, afhentningsvagt, ferie og
  lukkedage, helligdagsbeskeder og kopiering af kalendere – de kræver Aula.
- **Panelet:** for ForældreIntra-børn vises beskederne, pak tasken og ugens aftaler fra den kalender, I har valgt –
  ingen ulæst besked og ingen status.
- **Login:** skolens adresse (fx `minskole` for minskole.m.skoleintra.dk), brugernavn og adgangskode. UNI-Login og MitID virker ikke.
  Adgangskoden gemmes i Home Assistant og sendes kun til skolens egen ForældreIntra-adresse.
- **Skånsomt:** beskeder hentes hvert 20. minut mellem kl. 6 og 20. Ud over selve login sender PHome Aula aldrig noget til
  skolen, markerer ikke selv beskeder som læst og bekræfter aldrig kontaktoplysninger for jer. Om ForældreIntra af sig selv markerer en besked som læst, når
  den hentes, ved vi ikke endnu – meld gerne tilbage. Afviser ForældreIntra adgangskoden, stopper hentningen (så kontoen ikke spærres),
  og der kommer en reparation under Indstillinger.
- **Ikke prøvet mod en rigtig skole af udvikleren.** Siderne er bygget efter, hvad andre åbne ForældreIntra-projekter beskriver, og
  prøvet mod en simuleret skole. Virker det ikke, så opret et issue med **diagnostikken** (Indstillinger → Enheder & tjenester →
  PHome Aula → ⋮ → Download diagnostik). Den viser kun tal, indstillinger, komme/gå-status og fejlkoder – aldrig adresse, brugernavn, navne eller beskeder.

## Tjenester

| Tjeneste | Gør |
|---|---|
| `phome_aula.dagens_resume` | Lav og send dagens resumé nu (`proev: true` sender intet) |
| `phome_aula.hent_opslag` | Hent og behandl nye opslag nu |
| `phome_aula.hent_foraeldreintra` | Hent og behandl nye ForældreIntra-beskeder nu (`proev: true` viser kun nye) |
| `phome_aula.ugens_overblik` | Lav og send skoleugens overblik nu (kræver AI) |
| `phome_aula.synk_kalendere` | Kopiér manglende Aula-aftaler til kalenderen nu |
| `phome_aula.proev_besked` | Lad AI'en læse en tekst og vis tolkningen – intet oprettes eller sendes |

## Begrænsninger

- **Aula-beskeder:** Aula-integrationen opdager nye beskeder hvert 5. minut. Derudover kigger PHome Aula selv hvert 20. minut kl. 6–20,
  så beskeder, I læste i Aula først, også kommer med. Beskeder, der er mere end 3 dage gamle, behandles ikke (fx hvis Home Assistant
  har været slukket). Følsomme beskeder kræver MitID og kan kun læses i Aula.
- **Vedhæftede filer:** kun PDF (højst 3 pr. besked og 10 sider pr. fil) og billeder (højst 4). AI'en kan læse forkert.
  Prøvet med opdigtede filer og Google Gemini – ikke endnu med et rigtigt billede på en Aula-besked, med håndskrift eller med en lokal model.
- **Kalendere:** nogle kalendere (fx iCloud via CalDAV) lader ikke Home Assistant slette aftaler. Ret fejl i kalender-appen.
- **Kun prøvet i lille skala:** udvikleren har ét børnehavebarn i Aula. Flere børn, skolefunktionerne (ugeplan, lektier,
  huskeliste, skolemad), lukkedage og afhentningsadvarslen fra Aula ("gik med") er bygget efter Aulas data og prøvet med
  opdigtede børn, men ikke i en rigtig familie med skolebørn. Meld gerne tilbage under Issues.
- **ForældreIntra** er ikke prøvet mod en rigtig skole og giver kun beskeder (se [ForældreIntra](#forældreintra-eksperimentel)).
- **Delebørn** er prøvet med opdigtede kalendere, endnu ikke med en rigtig samværskalender.
- **Afhentningsvagten** bygger på Aulas Komme/gå og virker kun, hvor institutionen bruger det (typisk dagtilbud og SFO). Den kræver, at telefonerne melder deres placering til Home Assistant, og at placeringen er frisk, når I henter.
  Melder en telefon sjældent, kan der komme en falsk advarsel. Har I selv en zone ved institutionen, tæller den også.
- **Skolefunktionerne** kræver, at de er slået til i Aula-integrationen (ugeplan, Min Uddannelse, skolemad).

---

## Tak

Stor tak til [scaarup](https://github.com/scaarup) for [Aula-integrationen](https://github.com/scaarup/aula). Den klarer
MitID-login og al kontakt med Aula – PHome Aula ville ikke findes uden den. Giv gerne også Aula-integrationen en stjerne.

ForældreIntra-delen er skrevet fra bunden, men bygger på, hvad andre har fundet ud af om ForældreIntras sider – tak til
[CagosDk/ha-foraeldreintra](https://github.com/CagosDk/ha-foraeldreintra), [tobiaslindgreen/fintra](https://github.com/tobiaslindgreen/fintra),
[fezdk/pyskoleintra](https://github.com/fezdk/pyskoleintra) og [svalgaard/fskintra](https://github.com/svalgaard/fskintra).

## English summary

PHome Aula is an unofficial companion for the [Aula integration](https://github.com/scaarup/aula) (Danish school and day-care
platform). It lets an AI of your choice read new Aula messages and posts, writes dated activities to a calendar, sends short
notifications to your phones, makes a daily summary of the children's day, shows planned check-in times, holiday requests
(with a reminder before the answer deadline), closed days, reminders before public holidays and school data (weekly plan, homework, school meal, a weekly overview on
Sundays), and warns about
unexpected pick-ups. Every feature can be turned on or off. PHome Aula only reads from Aula and never changes anything there. A sidebar panel
shows the day at a glance. Shadow mode is on by default (no notifications or calendar entries until you turn it off; a chosen AI still reads the texts). A cloud AI
receives the text of messages and posts (which can mention other children) – pick a local model or no AI if you prefer. The optional
"Hide names from the AI" (off by default) replaces known names, phone numbers and e-mails with placeholders before sending, and puts them back afterwards.

**Shared custody (optional):** for a child who only lives with you part of the time, messages, summaries, the pick-up guard,
reminders and the panel can be limited to your days (from a custody calendar, a fixed rotation such as 7/7, or a switch) – urgent messages can always come through.

**Experimental:** ForældreIntra (SkoleIntra, used by many private schools) can be chosen instead of, or together with, Aula – messages only,
with an ordinary username and password; not yet tested against a real school by the developer.

**Requires** the [Aula integration](https://github.com/scaarup/aula) by scaarup, which handles the MitID login (big thanks to scaarup) – or only a ForældreIntra login. Step-by-step guide with
pictures (Danish): [docs/INSTALLATION.md](docs/INSTALLATION.md).
