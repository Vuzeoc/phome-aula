"""Faste værdier for PHome Aula (ingen HA-import, så testene kan læse dem direkte)."""

DOMAIN = "phome_aula"
AULA = "aula"  # integrationen, vi bygger oven på (beskeder, børn, kalendere, aula.api_call)
BESKED_SENSOR = "binary_sensor.aula_aulamessage"  # Aula-integrationens ene beskedsensor (seneste ulæste besked)

# Opsætningens felter
CONF_BOERN = "boern"  # [{id, navn, fornavn, institution, gruppe}] – fundet via Aula (profiles.getProfilesByLogin)
CONF_VOKSNE = "voksne"  # forældrenes institutionsprofil-id'er (opslag hentes med dem)
CONF_KALENDER = "kalender"  # valgfri: kalender, aftaler skrives i (fx familiens)
CONF_NOTIFY = "notify"  # telefoner (notify-tjenester), der får beskeder
CONF_AI = "ai_task"  # valgfri: AI-entitet, der læser beskeder og opslag. Uden: kun korte beskeder, ingen aftaler fra tekst
CONF_IGNORER = "ignorer"  # afsendere (delstreng, fx eget efternavn), hvis beskeder ikke behandles
CONF_AFHENTERE = "afhentere"  # valgfri: navne, der må hente (delstreng, komma)
CONF_STEDER = "steder"  # institution → {latitude, longitude, radius}: findes selv i OpenStreetMap og bekræftes på et kort
CONF_PERSONER = "personer"  # valgfri: hvem der henter – tom = alle personer i Home Assistant
CONF_RESUME_TID = "resume_tid"
CONF_FUNKTIONER = "funktioner"  # de funktioner, familien vil have (resten er slået fra)
# beskeder: AI læser nye beskeder · opslag: vigtige opslag · resume: dagens resumé · fremmoede: komme/gå og planlagte tider
# afhentning: afhentningsvagt · ferie: ferieanmodninger og lukkedage · skole: ugeplan, lektier, huskeliste, skolemad + ugens overblik
# synk: kopiér Aula-kalendrene (standard fra – CalDAV-kalendere kan ikke slettes i fra HA) · foedselsdage: fødselsdage i kalenderen
FUNKTIONER = ("beskeder", "opslag", "resume", "fremmoede", "afhentning", "ferie", "skole", "helligdage", "synk", "foedselsdage")
STANDARD_FUNKTIONER = [f for f in FUNKTIONER if f != "synk"]
CONF_TEMA = "tema"
CONF_IKONER = "ikoner"  # barn-id → emoji i panelet ("" = forbogstavet). Mangler barnet: gættes ud fra stuen (tolk.gaet_ikon)
TEMAER = ("taskehuset", "solnedgang", "hav")  # panelets farvetemaer; første er standard
CONF_SKJUL = "skjul_navne"  # valgfri (standard fra): kendte navne og numre erstattes med pladsholdere, før teksten går til AI'en
CONF_KORTE = "korte_beskeder"  # standard til: telefonens besked afkortes til låseskærmen (haster-beskeder aldrig) – hele teksten står i panelet
CONF_PDF = "laes_pdf"  # valgfri (standard fra): teksten i vedhæftede PDF-filer læses her i HA og går med til AI'en
CONF_BILLEDER = "laes_billeder"  # valgfri (standard fra): vedhæftede billeder i beskeder sendes til AI'en (aldrig sammen med Skjul navne)
CONF_KILDER = "kilder"  # skolens system: "aula" og/eller "intra" (ForældreIntra, eksperimentel). Mangler: kun Aula (ældre opsætninger)
KILDER = ("aula", "intra")
CONF_INTRA = "intra"  # {skole: <skole>.m.skoleintra.dk, brugernavn, adgangskode}
AULA_FUNKTIONER = ("opslag", "resume", "fremmoede", "afhentning", "ferie", "skole", "helligdage", "synk")  # kræver Aula
# Delebørn (valgfrit, standard fra): {"boern": {barn-id: {kilde, kalender, ord, start, hos, vaek, entitet}}, "funktioner": {funktion: valg}, "haster": bool}
CONF_SAMVAER = "samvaer"
SAMVAER_FUNKTIONER = ("beskeder", "resume", "afhentning", "paamindelser", "panel", "fremmoede")
SAMVAER_VALG = ("altid", "mine", "mine_foer")  # altid · kun mine dage · mine dage + dagen før
SAMVAER_KILDER = ("kalender", "rytme", "entitet")
CONF_SKYGGE = "skygge"  # True: læser og viser alt, men sender ingen beskeder og skriver intet i kalenderen

STANDARD_RESUME_TID = "15:30:00"
RESUME_SENEST = (17, 30)  # herefter sendes resuméet, også uden opslag
RESUME_SLUT = 19  # ingen resumé efter kl. 19
OPSLAG_FRA, OPSLAG_TIL = 6, 20  # opslag hentes hvert 20. minut i dette tidsrum
VED_MINUTTER = 45  # en voksen skal have været ved institutionen inden for så mange minutter før barnet stemples ud
FERIE_TIMER = (9, 15)  # ferieanmodninger og lukkedage hentes kl. 9.05 og 15.05 (+ ved opstart)
FRIDAG_KL = 18  # dagen før en lukkedag/helligdag og søndag (næste uge): besked kl. 18
UGE_OVERBLIK = (6, 18)  # søndag kl. 18: ugens overblik (skole)
FERIE_VARSEL_DAGE = 2  # påmindelse igen så mange dage før svarfristen
GAAET = "Gået"  # Aula-integrationens tilstand, når barnet er hentet
