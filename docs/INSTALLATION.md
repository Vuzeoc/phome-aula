<p align="center"><img src="../custom_components/phome_aula/brand/icon@2x.png" alt="PHome Aula" width="120"></p>

# Installationsguide – PHome Aula

Guiden tager dig fra en tom Home Assistant til PHome Aula med børn, telefoner og sidepanel. Regn med 15–20 minutter.
Billederne er taget i en test-Home Assistant med opdigtede børn (Ida i børnehave og Bo i skole). Det, du skal trykke på, er
markeret med rødt.

> **Til Aula kræver PHome Aula Aula-integrationen** (bruger I kun ForældreIntra, kan I springe afsnit 2 over). PHome Aula logger ikke selv ind i Aula. Det gør den gratis
> [Aula-integration af scaarup](https://github.com/scaarup/aula), som henter jeres data med jeres MitID. PHome Aula bygger
> oven på den og læser beskeder, opslag, ferie og skole for jer. **Installér og sæt Aula op først (afsnit 2)** – ellers er ForældreIntra
> valgt på forhånd i første trin, og vælger du Aula, stopper PHome Aula med beskeden *"Aula-integrationen er ikke installeret eller ikke startet"*.

**Kort fortalt – det skal du igennem:**

1. Installér **Aula** (scaarup) og log ind med MitID (afsnit 2) – ikke nødvendigt, hvis skolen kun bruger ForældreIntra.
2. Installér **PHome Aula**, og genstart (afsnit 3).
3. Sæt en **AI** op, fx Google Gemini med en gratis nøgle – **valgfrit, men anbefalet** (afsnit 4).
4. **Tilføj integration → PHome Aula**: vælg Aula og/eller ForældreIntra, børn, funktioner, telefoner og kalender (afsnit 5).
5. Bekræft institutionen på kortet (afsnit 6), se sidepanelet **Aula** (afsnit 7), og slå **Skyggetilstand** fra, når du er tryg (afsnit 8).

**Indhold**

1. [Før du starter](#1-før-du-starter)
2. [Aula-integrationen (påkrævet for Aula)](#2-aula-integrationen-påkrævet-for-aula)
3. [Installér PHome Aula](#3-installér-phome-aula)
4. [Sæt en AI op (valgfri)](#4-sæt-en-ai-op-valgfri)
5. [Tilføj PHome Aula](#5-tilføj-phome-aula)
6. [Institutionen på kortet](#6-institutionen-på-kortet)
7. [Sidepanelet Aula](#7-sidepanelet-aula)
8. [Skyggetilstand og ændringer bagefter](#8-skyggetilstand-og-ændringer-bagefter)
9. [Fejlfinding](#9-fejlfinding)
10. [Afinstallation](#10-afinstallation)

---

## 1. Før du starter

| | |
|---|---|
| **Home Assistant** | 2026.11 eller nyere (Home Assistant OS, Container eller Core). |
| **Aula-integrationen** | [scaarup/aula](https://github.com/scaarup/aula), logget ind som forælder med MitID. **Påkrævet for Aula** (afsnit 2) – ikke ved kun ForældreIntra. |
| **En AI** (valgfrit) | En integration, der giver en *AI Task*-entitet (`ai_task.…`, bedst) eller en samtaleagent, fx Google Gemini, OpenAI eller en lokal model (Ollama). Se [hvad der virker uden AI](../README.md#uden-ai). |
| **Telefoner** (valgfrit) | Home Assistant-appen (Companion) på de telefoner, der skal have beskeder. Appens placering bruges også af afhentningsvagten. |
| **En kalender** (valgfrit) | Fx *Lokal kalender*, Google eller CalDAV, hvis aktiviteter skal skrives i kalenderen. |

## 2. Aula-integrationen (påkrævet for Aula)

> Bruger skolen **ForældreIntra** (SkoleIntra) i stedet for Aula, kan du springe dette afsnit over. ForældreIntra er
> **eksperimentel** og giver kun beskeder – se afsnit 5.

Aula-integrationen er lavet af en anden udvikler (scaarup) og er ikke en del af PHome Aula. Den findes på Marketplace / HACS.

1. **Indstillinger → Marketplace** (eller **HACS**), søg på **Aula**, åbn den, og tryk **Download**.
2. Genstart Home Assistant: **Indstillinger → System → ⏻ (øverst til højre) → Genstart Home Assistant**.
3. **Indstillinger → Enheder & tjenester → Tilføj integration → Aula**, og log ind som forælder med MitID. Følg
   [Aula-integrationens egen vejledning](https://github.com/scaarup/aula), hvis du går i stå.
4. Tjek, at det virker: under **Indstillinger → Enheder & tjenester → Aula** skal der være en sensor for hvert barn.

> **Tip til skolebørn:** Sæt flueben ved **ugeplaner** og **opgaver fra Min Uddannelse** i Aula-integrationens opsætning. Ellers
> har PHome Aula ingen ugeplan eller lektier at vise.

## 3. Installér PHome Aula

### Med Marketplace / HACS (anbefalet)

1. **Indstillinger → Marketplace → Tilføj fra link** (eller **HACS → ⋮ → Brugerdefinerede repositories**, typen **Integration**).
2. Indsæt `https://github.com/Vuzeoc/phome-aula`, og tryk **Tilføj**.
3. Åbn **PHome Aula** i listen, og tryk **Download**.
4. Genstart Home Assistant (som i afsnit 2).

### Uden Marketplace

1. Hent den nyeste udgave under [Releases](https://github.com/Vuzeoc/phome-aula/releases) (eller **Code → Download ZIP**).
2. Kopiér mappen `custom_components/phome_aula` til `/config/custom_components/phome_aula` (fx med *File editor*, *Samba* eller
   *SSH*). Mappen skal indeholde `manifest.json`.
3. Genstart Home Assistant.

## 4. Sæt en AI op (valgfri)

AI'en læser de nye beskeder og opslag, finder det, I skal gøre ("Pak madpakke"), skriver aktiviteter i kalenderen og laver dagens
resumé og ugens overblik. PHome Aula virker med enhver AI-integration, der giver en `ai_task`-entitet eller en samtaleagent.

**Google Gemini (gratis):**

1. Gå til [Google AI Studio](https://aistudio.google.com/apikey), log ind, og tryk **Create API key** (gerne i et nyt projekt,
   fx "Aula"). Nøglen begynder med `AIza`.
2. **Indstillinger → Enheder & tjenester → Tilføj integration → Google Gemini**, indsæt nøglen, og tryk **Indsend**.
3. Nu findes der en AI, der hedder **Google AI Task**. Den vælger du i næste afsnit.

**Har du allerede en AI (fx OpenAI, Gemini, Anthropic eller Ollama)?** Så kan du vælge dens samtaleagent direkte. Bedst er dog
en **AI Task**: den svarer altid i den rigtige form og kan ikke styre noget i huset. Tilføj den ved at åbne integrationen under
**Indstillinger → Enheder & tjenester** og tilføje en **AI Task** ved siden af samtaleagenten.

> **Vigtigt:** En samtaleagent, der må styre Home Assistant, kan ikke vælges – en ondsindet besked kunne i princippet bede den
> om at gøre noget i huset. Vælg en AI Task eller en samtaleagent uden styring.

> **Børnedata:** En AI i skyen (fx Google Gemini eller OpenAI) får teksten fra beskeder og opslag – kun billeder, hvis I selv slår det til. Teksten kan
> også nævne andre børn. Vil I ikke sende teksterne til en AI-tjeneste, så vælg en lokal model (fx Ollama) eller ingen AI. Uden AI
> får I stadig korte beskeder om nye Aula-beskeder, ferie og helligdage, og panelet viser komme/gå.
> Valgfrit kan I slå **Skjul navne for AI'en** til (standard fra): kendte navne skrevet med stort, telefonnumre og e-mails erstattes med
> pladsholdere, før teksten sendes, og sættes tilbage bagefter. Ukendte navne, stue og institution sendes stadig.

## 5. Tilføj PHome Aula

1. Gå til **Indstillinger → Enheder & tjenester**, og tryk **Tilføj integration** nederst til højre.

![Tilføj integration](billeder/guide/01-tilfoej-integration.png)

2. Søg på **PHome Aula**, og vælg den.

![Søg efter PHome Aula](billeder/guide/02-soeg-phome-aula.png)

3. Vælg skolens system: **Aula**, **ForældreIntra (eksperimentel: kun beskeder)** eller begge, og tryk **Indsend**. Vælger du ForældreIntra,
   kommer et login-trin – se [ForældreIntra trin for trin](#forældreintra-trin-for-trin) nedenfor.

![Skolens system](billeder/guide/02b-skolens-system.png)

4. PHome Aula spørger selv Aula (og ForældreIntra), hvilke børn I har, og viser dem. Sæt flueben ved de børn, der skal følges, og vælg under
   **Funktioner**, hvad PHome Aula skal gøre. Det, der ikke har flueben, er slået fra. Funktioner mærket *AI* kræver en AI – ved **Skole** dog kun ugens overblik.

![Børn og funktioner](billeder/guide/03-opsaetning-top.png)

| Funktion | Det gør den |
|---|---|
| **Beskeder** | AI læser nye beskeder (Aula og ForældreIntra), skriver aktiviteter i kalenderen og sender en kort besked. Uden AI: kort besked med afsender og første linjer. |
| **Opslag** | Vigtige opslag fra skolen/børnehaven sendes til telefonerne. |
| **Dagens resumé** | 2–3 sætninger om børnenes dag på hverdage. |
| **Komme/gå** | Status lige nu og de planlagte komme- og hentetider. |
| **Afhentningsvagt** | Advarsel, hvis barnet gik med en, der ikke står i **Må hente**, eller stemples ud, mens ingen af jer var der. Kræver Aulas Komme/gå. |
| **Ferie og lukkedage** | Ferieanmodninger med påmindelse før svarfristen. Selve svaret giver I i Aula. |
| **Skole** | Ugeplan, lektier, huskeliste, skolemad og ugens overblik søndag kl. 18 (overblikket kræver AI). |
| **Helligdage og lukkedage** | Besked kl. 18 dagen før en helligdag eller lukkedag og søndag for næste uge. "Tjek om der er åbent" på dage, hvor mange holder lukket. |
| **Kopiér Aula-kalendrene** | Skema, ugeplan, samtaler og fødselsdage kopieres til jeres kalender. Standard **fra** – nogle kalendere (fx iCloud) kan ikke ryddes igen fra Home Assistant. |
| **Fødselsdage** | Fødselsdage må komme i kalenderen: invitationer i beskeder (AI) og – med Kopiér Aula-kalendrene – Aulas fødselsdagskalender. |

Funktioner, institutionen ikke bruger, viser bare intet.

5. Rul ned, og vælg **telefoner**, **kalender** og **AI**. Felterne nederst:
   - **Korte beskeder på telefonen** – standard til. Beskederne afkortes til låseskærmen; haster-beskeder afkortes aldrig. Feltet står lige under telefonerne.
   - **Skjul navne for AI'en** – valgfrit, standard fra (se [Børnedata og privatliv](../README.md#børnedata-og-privatliv)).
   - **Læs vedhæftede PDF-filer** – valgfrit, standard fra. Teksten i PDF-filer læses i jeres egen Home Assistant, vises i panelet og går med til AI'en.
   - **Læs vedhæftede billeder** – valgfrit, standard fra. Billeder i beskeder og – sammen med PDF-valget – scannede PDF-filer sendes til AI'en, også almindelige fotos. Kræver en AI Task, der kan tage imod billeder (fx Google Gemini). Virker ikke sammen med Skjul navne (se [Børnedata og privatliv](../README.md#børnedata-og-privatliv)).
   - **Dagens resumé fra kl.** – tidligste tidspunkt for resuméet (standard 15.30).
   - **Spring afsendere over** – fx jeres egne navne, så jeres egne beskeder ikke behandles. Udfyldt på forhånd fra Aula (ForældreIntra springer selv jeres sendte beskeder over).
   - **Må hente** – navne på alle, der må hente, også jer selv (fx "Anne, morfar"). En del af navnet er nok. Tomt felt = ingen advarsel om, hvem barnet gik med.
   - **Personer, der henter** – de personer i Home Assistant, afhentningsvagten holder øje med. Tom = alle.
   - **Farvetema** – farverne i sidepanelet (Taskehuset, Solnedgang eller Hav).
   - **Skyggetilstand** – lad den være slået til indtil videre (afsnit 8).

   Tryk **Indsend** (eller **Næste**).

![Nederste felter og skyggetilstand](billeder/guide/04-opsaetning-bund.png)

### ForældreIntra trin for trin

ForældreIntra (også kaldt SkoleIntra) bruges af mange fri- og privatskoler. Det er **eksperimentelt** og giver indtil videre kun
**beskeder** – ugeplan, lektier, opslag, resumé, komme/gå, afhentningsvagt, ferie, helligdagsbeskeder og kalenderkopiering kræver Aula.

**Det skal du bruge:**

- **Skolens adresse** – den adresse, I logger ind på i browseren. Står der fx `https://minskole.m.skoleintra.dk`, skriver du
  `minskole` (hele adressen virker også).
- **Brugernavn og adgangskode** – det almindelige ForældreIntra-login. **UNI-Login og MitID virker ikke.** Logger I kun ind med
  UNI-Login eller MitID, så spørg skolens kontor, om I kan få et almindeligt forældre-login.
- Log gerne ind én gang i en browser først. Beder ForældreIntra jer bekræfte jeres kontaktoplysninger, skal det gøres dér – PHome
  Aula gør det aldrig for jer.

**Sådan gør du:**

1. Sæt flueben ved **ForældreIntra** i trinnet *Hvilket system bruger skolen?* (sammen med Aula, hvis I også bruger Aula), og tryk **Indsend**.
2. Skriv skolens adresse, brugernavn og adgangskode, og tryk **Indsend**. PHome Aula logger ind og finder børnene.

![ForældreIntra-login](billeder/guide/12-foraeldreintra.png)

3. Herefter er resten som for Aula: vælg børn, **Beskeder** under Funktioner, telefoner, kalender og evt. AI. Trinnet med kortet
   (afsnit 6) kommer ikke for ForældreIntra-børn.

Har I allerede PHome Aula, tilføjes ForældreIntra under **tandhjulet** (afsnit 8): sæt flueben ved ForældreIntra i første trin.
Adgangskoden kan senere ændres samme sted – lad feltet stå tomt for at beholde den gemte.

**Tjek, at det virker:** gå til **Udviklerværktøjer → Handlinger**, vælg **PHome Aula: Hent ForældreIntra-beskeder**, sæt
flueben ved **Kun prøve**, og tryk **Udfør handling**. Svaret viser `samtaler` (antal samtaler i indbakken) og `nye` (emnerne på nye beskeder) – intet sendes. Lige efter opsætningen er
`nye` tom, og `foerste_koersel` er sand: det, der allerede står i indbakken, regnes som gammelt. Står der `fejl`, virker login ikke.
Herefter hentes nye beskeder hvert 20. minut mellem kl. 6 og 20.

**Hvis det driller:**

| Besked | Det betyder |
|---|---|
| *"ForældreIntra afviste brugernavnet eller adgangskoden"* | Forkert login, eller I bruger UNI-Login/MitID. Prøv at logge ind i en browser med samme brugernavn og adgangskode. Sker det efter opsætningen, stopper hentningen (så kontoen ikke spærres), og der kommer en reparation under **Indstillinger** – ret adgangskoden under tandhjulet. |
| *"…bekræfte jeres kontaktoplysninger"* | Log ind på skolens ForældreIntra i en browser, bekræft dem, og prøv igen. |
| *"ForældreIntra svarede ikke, eller login-siden blev ikke genkendt"* | Skolen svarer ikke lige nu, eller dens sider ser anderledes ud. Prøv igen senere. Bliver det ved, så opret et issue med diagnostikken. |

Virker noget ikke, så hjælper det meget med **diagnostikken** (Indstillinger → Enheder & tjenester → PHome Aula → ⋮ → Download
diagnostik) i et [issue](https://github.com/Vuzeoc/phome-aula/issues). Den viser kun tal, indstillinger, komme/gå-status og fejlkoder – aldrig adresse,
brugernavn, navne eller beskeder.

## 6. Institutionen på kortet

Har du valgt **Afhentningsvagt**, skal PHome Aula vide, hvor institutionen ligger. **Du skal ikke oprette en zone.** PHome Aula
slår institutionen op i OpenStreetMap ud fra navnet og kommunen fra Aula og sætter en nål på kortet.

![Institutionen på kortet](billeder/guide/05-institution-paa-kort.png)

1. Tjek, at nålen står ved institutionen. Står den forkert, så træk den det rigtige sted hen.
2. Cirklen er, hvor tæt på der tæller som "ved institutionen" (standard 150 m). Træk i prikken på kanten for at gøre den større.
3. Blev institutionen ikke fundet, står der **Ikke fundet** med fed, og nålen står ved jeres hjem. Så **skal** du flytte den hen til
   institutionen, ellers tror vagten, at hjemmet er institutionen.
4. Tryk **Indsend**, og derefter **Afslut**.

![Færdig](billeder/guide/06-faerdig.png)

> Kun institutionens navn og kommune sendes til OpenStreetMap – aldrig børnenes navne eller jeres adresse.

## 7. Sidepanelet Aula

Nu er der kommet **Aula** i sidepanelet til venstre. Efter et par minutter (PHome Aula venter lidt, så Aula-integrationen kan nå
at hente først) viser det børnenes dag lige nu, hvad der skal i tasken, ulæste beskeder, ugen med planlagte tider, ferie og
lukkedage, skole og de seneste opslag.

![Sidepanelet Aula](billeder/guide/09-panel-aula.png)

Hele panelet (her uden AI – med en AI kommer dagens resumé og ugens overblik også):

![Hele sidepanelet](billeder/guide/10-panel-hele.png)

Kort, der ikke har noget at vise (fx skole for et børnehavebarn), bliver væk af sig selv. Med kun ForældreIntra viser panelet
beskederne, pak tasken og ugens aftaler fra jeres kalender.

## 8. Skyggetilstand og ændringer bagefter

Fra start er **Skyggetilstand** slået til: PHome Aula læser og viser alt, men sender ingen beskeder og skriver intet i
kalendere. En valgt AI læser dog stadig teksterne. Det ses på det orange bånd øverst i panelet. Kig panelet igennem et par dage, og slå den fra, når I er trygge.

Når skyggen er slået fra, begynder de funktioner, I har slået til, at arbejde: beskeder på telefonerne (nye beskeder, dagens resumé,
"Husk i morgen", ferie-påmindelser, ugens overblik og afhentningsadvarsler) og aftaler i kalenderen. Hele listen står i README under
*Når skyggetilstand slås fra*.

Alt kan ændres bagefter: gå til **Indstillinger → Enheder & tjenester → PHome Aula**, og tryk på **tandhjulet**.

![Tandhjulet åbner indstillingerne](billeder/guide/07-konfigurer.png)

Indstillingerne er flere trin efter hinanden – tryk **Indsend** for at gå videre:

1. **Skolens system** (med ForældreIntra kommer login-trinnet).
2. **Børn, funktioner, telefoner, kalender og AI** – **Skyggetilstand** står nederst her.
3. **Ikoner** – en emoji pr. barn.
4. **Delebørn** (valgfrit).
5. **Institutionen på kortet** (kun med afhentningsvagt).

Ændringerne gemmes først, når du har trykket **Indsend** på sidste trin. Lukker du vinduet før, er intet ændret.

![Indstillinger](billeder/guide/08-indstillinger.png)

**Delebørn:** bor et barn kun hos jer en del af tiden, så sæt flueben ved barnet i trinnet *Delebørn*, og vælg samme sted, hvad der
kun skal gælde jeres dage. I næste trin (*Samvær: barnets navn*) vælger du, hvordan PHome Aula ved, hvornår barnet er hos jer
(samværskalender, fast rytme som 7/7 eller en kontakt i Home Assistant). Se [Delebørn i README](../README.md#delebørn-valgfrit).

![Delebørn](billeder/guide/11-deleboern.png)

**Tjenester til automationer** (under **Udviklerværktøjer → Handlinger**):

| Tjeneste | Det gør den |
|---|---|
| `phome_aula.ugens_overblik` | Laver ugens overblik nu (`proev: true` viser det uden at sende). |

Se [README](../README.md) for alle tjenester.

## 9. Fejlfinding

| Problem | Løsning |
|---|---|
| *"Aula-integrationen er ikke installeret eller ikke startet"* | Installér og sæt Aula op først (afsnit 2), og genstart. |
| *"Aula svarede ikke"* | Aula-integrationen er ikke logget ind. Log ind igen med MitID under **Enheder & tjenester → Aula**, og prøv igen. |
| *"Aula fandt ingen børn på dit login"* | Log ind i Aula-integrationen som forælder (ikke som medarbejder). Vent et par minutter efter genstart, og prøv igen. |
| Panelet er tomt lige efter opsætningen | Vent 2 minutter – PHome Aula henter første gang lidt efter start. |
| Ingen beskeder på telefonen | Er **Skyggetilstand** stadig slået til? Er telefonerne valgt? |
| Ingen resuméer | Der er ikke valgt en AI, eller **Dagens resumé** er slået fra. |
| Komme/gå viser intet | Komme/gå virker kun, hvis institutionen bruger Aulas Komme/gå (typisk dagtilbud og SFO). Tjek også, at **Komme/gå** er slået til. |
| Ingen ugeplan eller lektier | Slå **ugeplaner** og **opgaver fra Min Uddannelse** til i Aula-integrationen (afsnit 2). |
| Ingen beskeder på nogle dage | Er barnet valgt under **Delebørn**? Så kommer beskeder kun på jeres dage – tjek kalenderen/rytmen, eller sæt delen til *Altid*. |
| ForældreIntra: *"ForældreIntra afviste brugernavnet eller adgangskoden"* | Brug skolens almindelige ForældreIntra-login (ikke UNI-Login/MitID), og ret det under tandhjulet. Hentningen stopper, til det er rettet, så kontoen ikke spærres. |
| Afhentningsvagten advarer forkert | Tjek nålen og cirklen (tandhjulet → sidste trin), at telefonerne sender placering i baggrunden, og at alle, der må hente – også jer selv – står i **Må hente**. |
| Ingen besked om det, der allerede lå der | Med vilje: en besked, der var ulæst ved installationen, og ældre opslag behandles ikke. Kun nyt herefter. |

Fejl og ønsker: [GitHub Issues](https://github.com/Vuzeoc/phome-aula/issues). Skriv aldrig børns navne eller beskeder fra Aula i
en fejlrapport.

## 10. Afinstallation

1. **Indstillinger → Enheder & tjenester → PHome Aula → ⋮ → Slet.**
2. Fjern PHome Aula i **Marketplace / HACS** (eller slet mappen `/config/custom_components/phome_aula`), og genstart.
3. Aktiviteter, PHome Aula har skrevet i jeres kalender, bliver liggende – slet dem i kalenderen, hvis I vil.
