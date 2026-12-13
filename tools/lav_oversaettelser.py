"""Skriver strings.json, translations/en.json og translations/da.json (ét sted at rette teksterne)."""
import json
from pathlib import Path

MAPPE = Path(__file__).resolve().parent.parent / "custom_components" / "phome_aula"

FELTER = ["boern", "funktioner", "notify", "kalender", "ai_task", "skjul_navne", "resume_tid", "ignorer", "afhentere", "personer", "tema", "skygge"]
FUNK = ["beskeder", "opslag", "resume", "fremmoede", "afhentning", "ferie", "skole", "helligdage", "synk", "foedselsdage"]

T = {
    "en": {
        "titel": "PHome Aula",
        "beskr": "Children found in Aula: {boern}. Everything can be changed later. Shadow mode is on by default: PHome Aula reads and shows "
                 "everything, but sends no notifications and writes nothing to calendars until you turn it off.",
        "felter": {
            "boern": ("Children", "Children to follow."),
            "notify": ("Phones", "Phones that get notifications (mobile app notify services)."),
            "kalender": ("Calendar", "Optional: calendar where activities from Aula are written (e.g. the family calendar)."),
            "ai_task": ("AI", "Optional: AI task entity that reads messages and posts. Good to know: a cloud AI (e.g. Google Gemini or OpenAI) receives the text of messages and posts, which can also mention other children. If you prefer not to send the texts to an AI service, choose a local model (e.g. Ollama) or no AI. "
                              "Without AI you only get short notifications, no calendar entries from texts and no daily summary. Choose an AI task (best) or a conversation agent. A conversation agent that may control Home Assistant could in principle be tricked by a message, so prefer an AI task or an agent without control. Empty list? Add an AI integration (e.g. Google Gemini, free)."),
            "skjul_navne": ("Hide names from the AI", "Optional (off by default). Before a text goes to the AI, known names written with a capital letter – your children, the sender, the names in the fields below and classmates from the Aula birthday calendar – and phone numbers (8 digits in a row, +45 numbers, or after tlf./mobil/ring/sms) and e-mails are replaced with placeholders, and CPR numbers are removed. The names are put back in notifications and the calendar. Unknown names (e.g. substitutes or children in other classes), the group and the institution are still sent. Summaries can become a little less precise."),
            "funktioner": ("Features", "Choose what PHome Aula should do. Everything not chosen is off. Features marked AI need an AI below."),
            "resume_tid": ("Daily summary from", "Earliest time the summary is sent (it waits for the day's posts until 17:30)."),
            "ignorer": ("Ignore senders", "Comma separated. Messages from senders containing one of these (e.g. your own names) are not handled."),
            "afhentere": ("Allowed to pick up", "Optional, comma separated. Alert if Aula says a child left with someone else (part of name is enough)."),
            "personer": ("Persons who pick up", "Optional, for the pick-up guard. Empty = all persons in Home Assistant."),
            "tema": ("Colour theme", "The colours of the Aula panel."),
            "skygge": ("Shadow mode", "Read and show everything, but send nothing and write nothing to calendars. Texts are still read by the AI, if one is chosen."),
        },
        "abort": {
            "already_configured": "PHome Aula is already set up.",
            "single_instance_allowed": "PHome Aula is already set up.",
            "aula_mangler": "The Aula integration is not installed or not started. Install and set up Aula first.",
            "aula_svarer_ikke": "Aula did not answer. Check that the Aula integration is logged in, and try again.",
            "ingen_boern": "Aula found no children on your login.",
        },
        "fejl": {"mindst_et_barn": "Choose at least one child.",
                 "ikke_emoji": "Use one emoji (no letters or digits).",
                 "styrer": "This conversation agent may control Home Assistant. A message could trick it into doing something in your home. Choose an AI task or an agent without control."},
        "funk": {
            "beskeder": "Messages: AI reads new Aula messages, adds activities to the calendar and notifies you",
            "opslag": "Posts: important posts from the school/kindergarten are sent to the phones (AI)",
            "resume": "Daily summary of the children's day (AI)",
            "fremmoede": "Check-in/out: status and planned arrival/pick-up times",
            "afhentning": "Pick-up guard: alert on an unknown pick-up person, or check-out while none of you were there",
            "ferie": "Holidays and closed days: vacation requests with reminder before the answer deadline",
            "skole": "School: weekly plan, homework, reminder list, school meal + weekly overview on Sundays (AI)",
            "synk": "Copy Aula calendars (schedule, weekly plan, meetings) to your calendar - some calendars (e.g. iCloud) cannot be cleaned from Home Assistant",
            "helligdage": "Public holidays and closed days: message the day before and on Sunday for next week (weekends are skipped)",
            "foedselsdage": "Birthdays in the calendar",
        },
        "steder": ("Where is the institution?", "We looked up {institutioner} on OpenStreetMap. Check the pin on the map and move it if needed. "
                   "The circle is how close counts as 'at the institution'. Only the institution's name and municipality were sent to OpenStreetMap.{advarsel}"),
        "ikoner": ("Icons", "One emoji per child, shown in the Aula panel instead of the first letter (e.g. 🦌 for the Deer group). "
                   "The suggestion is guessed from the group name. Leave a field empty to show the first letter."),
        "sensor": "Aula",
        "ikke_klar": "PHome Aula is not set up or not started.",
        "aula_mangler_ex": "The Aula integration is not started yet.",
        "temaer": {"taskehuset": "Taskehuset (blue and green, like the logo)", "solnedgang": "Sunset (warm coral and apricot)", "hav": "Sea (petrol and turquoise)"},
        "tjenester": {
            "dagens_resume": ("Daily summary now", "Make and send today's summary now.", {"proev": ("Test only", "Make it but send nothing.")}),
            "synk_kalendere": ("Copy Aula calendars", "Copy missing Aula calendar entries to the calendar now.",
                               {"proev": ("Test only", "List them but create nothing.")}),
            "ugens_overblik": ("Weekly overview now", "Make and send the school week overview now (AI).",
                               {"proev": ("Test only", "Make it but send nothing.")}),
            "hent_opslag": ("Fetch posts", "Fetch and handle new posts now.", {"proev": ("Test only", "List new posts but handle nothing.")}),
            "proev_besked": ("Test a message", "Let the AI read a message and return its interpretation. Nothing is created or sent.",
                             {"afsender": ("Sender", ""), "emne": ("Subject", ""), "tekst": ("Text", "")}),
        },
    },
    "da": {
        "titel": "PHome Aula",
        "beskr": "Børn fundet i Aula: {boern}. Alt kan rettes bagefter. Skyggetilstand er slået til fra start: PHome Aula læser og viser "
                 "alt, men sender ingen beskeder og skriver intet i kalendere, før du slår den fra.",
        "felter": {
            "boern": ("Børn", "De børn, der skal følges."),
            "notify": ("Telefoner", "Telefoner, der får beskeder (mobilappens notify-tjenester)."),
            "kalender": ("Kalender", "Valgfri: kalenderen, aktiviteter fra Aula skrives i (fx familiens kalender)."),
            "ai_task": ("AI", "Valgfri: AI-entitet, der læser beskeder og opslag. Godt at vide: en AI i skyen (fx Google Gemini eller OpenAI) får teksten fra beskeder og opslag. Teksten kan også nævne andre børn. Vil du ikke sende teksterne til en AI-tjeneste, så vælg en lokal model (fx Ollama) eller ingen AI. "
                              "Uden AI får du kun korte beskeder, ingen aftaler fra tekster og intet dagsresumé. Vælg en AI Task (bedst) eller en samtaleagent. En samtaleagent, der må styre Home Assistant, kan i princippet narres af en besked, så vælg helst en AI Task eller en agent uden styring. Er listen tom? Tilføj en AI-integration (fx Google Gemini, gratis)."),
            "skjul_navne": ("Skjul navne for AI'en", "Valgfrit (standard fra). Før en tekst sendes til AI'en, erstattes kendte navne skrevet med stort – jeres børn, afsenderen, navnene i felterne nedenfor og klassekammerater fra Aulas fødselsdagskalender – samt telefonnumre (8 cifre i træk, +45-numre eller efter tlf./mobil/ring/sms) og e-mails med pladsholdere, og CPR-numre fjernes. Navnene sættes tilbage i beskeder og kalender. Ukendte navne (fx vikarer eller børn i andre klasser), stue og institution sendes stadig. Resuméerne kan blive lidt mindre præcise."),
            "funktioner": ("Funktioner", "Vælg, hvad PHome Aula skal gøre. Det, der ikke er valgt, er slået fra. Funktioner mærket AI kræver en AI nedenfor."),
            "resume_tid": ("Dagens resumé fra kl.", "Tidligste tidspunkt, resuméet sendes (det venter på dagens opslag til kl. 17.30)."),
            "ignorer": ("Spring afsendere over", "Adskilt med komma. Beskeder fra afsendere, der indeholder et af navnene (fx jeres egne), behandles ikke."),
            "afhentere": ("Må hente", "Valgfri, adskilt med komma. Advarsel, hvis Aula siger, at et barn gik med en anden (en del af navnet er nok)."),
            "personer": ("Personer, der henter", "Valgfri, til afhentningsvagten. Tom = alle personer i Home Assistant."),
            "tema": ("Farvetema", "Farverne i sidepanelet Aula."),
            "skygge": ("Skyggetilstand", "Læs og vis alt, men send intet og skriv intet i kalendere. Teksterne læses stadig af AI'en, hvis der er valgt en."),
        },
        "abort": {
            "already_configured": "PHome Aula er allerede sat op.",
            "single_instance_allowed": "PHome Aula er allerede sat op.",
            "aula_mangler": "Aula-integrationen er ikke installeret eller ikke startet. Installér og sæt Aula op først.",
            "aula_svarer_ikke": "Aula svarede ikke. Tjek at Aula-integrationen er logget ind, og prøv igen.",
            "ingen_boern": "Aula fandt ingen børn på dit login.",
        },
        "fejl": {"mindst_et_barn": "Vælg mindst ét barn.",
                 "ikke_emoji": "Brug én emoji (ingen bogstaver eller tal).",
                 "styrer": "Denne samtaleagent må styre Home Assistant. En besked kunne narre den til at gøre noget i huset. Vælg en AI Task eller en agent uden styring."},
        "funk": {
            "beskeder": "Beskeder: AI læser nye Aula-beskeder, skriver aktiviteter i kalenderen og giver besked",
            "opslag": "Opslag: vigtige opslag fra skolen/børnehaven sendes til telefonerne (AI)",
            "resume": "Dagens resumé af børnenes dag (AI)",
            "fremmoede": "Komme/gå: status og planlagte komme- og hentetider",
            "afhentning": "Afhentningsvagt: advarsel ved ukendt afhenter, eller udstempling mens ingen af jer var der",
            "ferie": "Ferie og lukkedage: ferieanmodninger med påmindelse før svarfristen",
            "skole": "Skole: ugeplan, lektier, huskeliste, skolemad + ugens overblik om søndagen (AI)",
            "synk": "Kopiér Aula-kalendrene (skema, ugeplan, samtaler) til jeres kalender – nogle kalendere (fx iCloud) kan ikke ryddes fra Home Assistant",
            "helligdage": "Helligdage og lukkedage: besked dagen før og søndag for næste uge (weekender springes over)",
            "foedselsdage": "Fødselsdage i kalenderen",
        },
        "steder": ("Hvor ligger institutionen?", "Vi har slået {institutioner} op i OpenStreetMap. Tjek nålen på kortet, og flyt den, hvis den "
                   "står forkert. Cirklen er, hvor tæt på der tæller som 'ved institutionen'. Kun institutionens navn og kommune blev sendt til OpenStreetMap.{advarsel}"),
        "ikoner": ("Ikoner", "Én emoji pr. barn, som vises i Aula-panelet i stedet for forbogstavet (fx 🦌 for Hjortestuen). "
                   "Forslaget er gættet ud fra stuens navn. Lad et felt være tomt for at vise forbogstavet."),
        "sensor": "Aula",
        "ikke_klar": "PHome Aula er ikke sat op eller ikke startet.",
        "aula_mangler_ex": "Aula-integrationen er ikke startet endnu.",
        "temaer": {"taskehuset": "Taskehuset (blå og grøn som logoet)", "solnedgang": "Solnedgang (varm koral og abrikos)", "hav": "Hav (petrol og turkis)"},
        "tjenester": {
            "dagens_resume": ("Dagens resumé nu", "Lav og send dagens resumé nu.", {"proev": ("Kun prøve", "Lav det, men send intet.")}),
            "synk_kalendere": ("Kopiér Aula-kalendrene", "Kopiér manglende Aula-aftaler til kalenderen nu.",
                               {"proev": ("Kun prøve", "Vis dem, men opret intet.")}),
            "ugens_overblik": ("Ugens overblik nu", "Lav og send skoleugens overblik nu (AI).", {"proev": ("Kun prøve", "Lav det, men send intet.")}),
            "hent_opslag": ("Hent opslag", "Hent og behandl nye opslag nu.", {"proev": ("Kun prøve", "Vis nye opslag, men behandl intet.")}),
            "proev_besked": ("Prøv en besked", "Lad AI'en læse en besked og vis tolkningen. Intet oprettes eller sendes.",
                             {"afsender": ("Afsender", ""), "emne": ("Emne", ""), "tekst": ("Tekst", "")}),
        },
    },
}


def byg(t: dict) -> dict:
    felter = {k: t["felter"][k][0] for k in FELTER}
    hjaelp = {k: t["felter"][k][1] for k in FELTER}
    trin = {"title": t["titel"], "description": t["beskr"], "data": felter, "data_description": hjaelp}
    steder = {"title": t["steder"][0], "description": t["steder"][1]}
    return {
        "config": {"step": {"user": trin, "steder": steder}, "abort": t["abort"], "error": t["fejl"]},
        "options": {"step": {"init": {"title": t["titel"], "data": felter, "data_description": hjaelp},
                              "ikoner": {"title": t["ikoner"][0], "description": t["ikoner"][1]}, "steder": steder}, "error": t["fejl"]},
        "entity": {"sensor": {"status": {"name": t["sensor"]}}},
        "selector": {"funktioner": {"options": {k: t["funk"][k] for k in FUNK}}, "tema": {"options": t["temaer"]}},
        "exceptions": {"ikke_klar": {"message": t["ikke_klar"]}, "aula_mangler": {"message": t["aula_mangler_ex"]}},
        "services": {k: {"name": n, "description": b, "fields": {f: {"name": fn, "description": fb} for f, (fn, fb) in fl.items()}}
                     for k, (n, b, fl) in t["tjenester"].items()},
    }


def skriv(sti: Path, d: dict) -> None:
    sti.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    skriv(MAPPE / "strings.json", byg(T["en"]))
    skriv(MAPPE / "translations" / "en.json", byg(T["en"]))
    skriv(MAPPE / "translations" / "da.json", byg(T["da"]))
    print("ok")
