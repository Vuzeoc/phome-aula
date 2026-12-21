"""Ren logik (ingen HA): tekst, AI-svar, opslag, kalendere og afhentning. Overført fra de oprindelige YAML-pakker."""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlsplit

FOEDSELSDAG = re.compile(r"f[øo]dsel|f[øo]delsdag|🎂|birthday|fylder", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
# skjult indhold (display:none, script, style) – forældrene ser det ikke i Aula, så AI'en skal heller ikke
_SKJULT = re.compile(r"<(script|style)\b.*?</\1>|<(\w+)\b[^>]*display\s*:\s*none[^>]*>.*?</\2>", re.I | re.S)
_FOEDSELSDAG = re.compile(r"fødselsdag|fødselsdagsfest|\bfylder \d", re.I)
_MELLEMRUM = re.compile(r"\s+")
MAKS_EVENTS = 4
MAKS_SYNK = 25
MAKS_SKEMA = 12  # flere skemalektioner end dette på 30 dage kopieres ikke (ville fylde kalenderen)


def ren(tekst: object) -> str:
    """HTML → én linje tekst. Loft på input: regexerne er langsomme på lange tekster med mange '<'."""
    return _rette_tegn(_MELLEMRUM.sub(" ", html.unescape(_TAG.sub(" ", _SKJULT.sub(" ", str(tekst or "")[:20000])))).strip())  # &aelig; → æ


_LINJE = re.compile(r"<br\s*/?>|</(?:p|div|ul|ol|tr|h[1-6])\s*>", re.I)
_PUNKT = re.compile(r"<li\b[^>]*>", re.I)
_FED = re.compile(r"</?(?:b|strong)\b[^>]*>", re.I)
_TOMME_LINJER = re.compile(r"\n\s*\n\s*(?:\n\s*)+")


def _rette_tegn(t: str) -> str:
    """UTF-8 læst som Latin-1 ("Ã¦" for "æ") rettes tilbage – ellers urørt."""
    if "Ã" not in t and "Â" not in t:
        return t
    try:
        return t.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return t


def formateret(tekst: object) -> str:
    """HTML → tekst med linjeskift, punkter og **fed** (ugenoter, huskeliste). Panelet viser **…** som fed – efter escaping, så intet HTML slipper ind."""
    t = _SKJULT.sub(" ", str(tekst or "")[:20000]).replace("*", "")
    t = _FED.sub("**", _PUNKT.sub("\n• ", _LINJE.sub("\n", t)))
    t = _rette_tegn(html.unescape(_TAG.sub(" ", t)))
    linjer = [re.sub(r"[ \t\r\f\v\xa0]+", " ", l).strip() for l in t.split("\n")]
    t = _TOMME_LINJER.sub("\n\n", "\n".join(linjer)).strip()
    return re.sub(r"\*\*\s*\*\*", "", t)  # tom fed (fx <b></b>)


def formateret_tekst(tekst: str) -> str:
    """Ren tekst (fra en PDF) → samme mellemrum og tomme linjer som formateret()."""
    linjer = [re.sub(r"[ \t\r\f\v\xa0]+", " ", l).strip() for l in tekst.replace("*", "").replace("\x00", "").split("\n")]
    return _TOMME_LINJER.sub("\n\n", "\n".join(linjer)).strip()


def ja(v: object) -> bool:
    """AI'ens ja/nej-felt – også "Ja", " ja " og true."""
    return v is True or str(v or "").strip().lower() in ("ja", "yes", "true")


def foedselsdag(tekst: str) -> bool:
    """Handler teksten om en fødselsdag (invitationer rummer ofte adresse og telefonnummer)?"""
    return bool(_FOEDSELSDAG.search(tekst))


def fingeraftryk(emne: object, afsender: object, tekst: object) -> str:
    return hashlib.md5(f"{emne or ''}|{afsender or ''}|{tekst or ''}".encode()).hexdigest()


# ---------- vedhæftede filer og beskedtråde (aula.api_call, messaging.*) ----------
def aula_url(url: object) -> bool:
    """Filer hentes kun over https hos aula.dk."""
    try:
        u = urlsplit(str(url or ""))
        return u.scheme == "https" and (u.hostname or "").endswith(".aula.dk") and u.port in (None, 443) and not u.username
    except ValueError:
        return False


def filer(vedhaeftede: object) -> list[dict]:
    """Aulas `attachments` → [{navn, slags: pdf/billede/andet, url}]. Adresserne er signerede og udløber: de må aldrig gemmes eller logges."""
    ud = []
    for v in vedhaeftede if isinstance(vedhaeftede, list) else []:
        if not isinstance(v, dict):
            continue
        m = v["media"] if isinstance(v.get("media"), dict) else {}
        f = next((x for x in (v.get("file"), m.get("file")) if isinstance(x, dict)), {})
        navn = str(v.get("name") or f.get("name") or "Fil")[:120]
        if m.get("mediaType") == "image" or (not m and re.search(r"\.(jpe?g|png|webp)$", navn, re.I)):
            slags_, url = "billede", m.get("largeThumbnailUrl") or f.get("url")  # 1200 px er nok til at læse tekst
        else:
            slags_, url = "pdf" if navn.lower().endswith(".pdf") and not m else "andet", f.get("url")
        ud.append({"navn": navn, "slags": slags_, "url": url if aula_url(url) else ""})
    return ud


FOELSOM = ("Følsom besked", "Ukendt afsender", "Log ind på Aula med MitID for at læse denne besked.")  # ordret som Aula-integrationens sensor


def _utc(v: object) -> str:
    """ISO-tid → UTC i én form, så tider kan sammenlignes som tekst. "" = ukendt."""
    try:
        t = datetime.fromisoformat(str(v))
    except ValueError:
        return ""
    return t.astimezone(timezone.utc).isoformat(timespec="seconds") if t.tzinfo else ""


def traade(svar: object) -> list[dict] | None:
    """messaging.getThreads → [{id, tid for seneste besked, laest}], ældste først. None = intet brugbart svar."""
    data = _data(svar)
    liste = data.get("threads") if isinstance(data, dict) else None
    if not isinstance(liste, list):
        return None
    ud = [{"id": str(t["id"]), "tid": _utc(t["latestMessage"].get("sendDateTime")), "laest": bool(t.get("read")),
           "foelsom": bool(t.get("sensitive"))} for t in liste
          if isinstance(t, dict) and t.get("id") is not None and isinstance(t.get("latestMessage"), dict)]
    if any(not t["tid"] for t in ud):  # ukendt tidsformat: hellere sensorens besked end ingen
        return None
    return sorted(ud, key=lambda t: t["tid"])


def traad_beskeder(svar: object) -> list[dict] | None:
    """messaging.getMessagesForThread → beskederne, ældste først. Emne, afsender og tekst ordret som Aula-integrationens sensor (samme fingeraftryk).
    None = intet brugbart svar."""
    data = _data(svar)
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        return None
    ud = []
    for b in data["messages"]:
        if not isinstance(b, dict) or b.get("messageType") != "Message" or b.get("deletedAt") or not (tid := _utc(b.get("sendDateTime"))):
            continue
        t = b.get("text")
        tekst, f = str((t.get("html") if isinstance(t, dict) else t) or ""), filer(b.get("attachments"))
        if tekst or f:
            ud.append({"emne": str(data.get("subject") or ""), "afsender": str((b.get("sender") or {}).get("fullName") or "Ukendt afsender"),
                       "tekst": tekst, "filer": f, "tid": tid})
    return sorted(ud, key=lambda b: b["tid"])


BESKEDER_DAGE, BESKEDER_MAKS, UVIGTIGE_MAKS = 14, 30, 10


def husk_beskeder(gamle: list[dict], ny: dict | None, nu: datetime) -> list[dict]:
    """Panelets beskeder, nyeste først: højst 30 vigtige og 10 sorteret fra, højst 14 dage gamle. Samme besked igen erstatter den gamle."""
    fra = (nu - timedelta(days=BESKEDER_DAGE)).isoformat()
    alle = ([ny] if ny else []) + [b for b in gamle if b["tid"] >= fra and not (ny and b["id"] == ny["id"])]
    vigtige, uvigtige = [b for b in alle if not b.get("uvigtig")][:BESKEDER_MAKS], [b for b in alle if b.get("uvigtig")][:UVIGTIGE_MAKS]
    return [b for b in alle if b in vigtige or b in uvigtige]


def egen(afsender: object, ignorer: list[str]) -> bool:
    """Skrevet af familien selv (afsenderen indeholder et af navnene)?"""
    a = str(afsender or "").lower()
    return any(n.strip().lower() in a for n in ignorer if n.strip())


def navne(tekst: object) -> list[str]:
    return [n.strip() for n in str(tekst or "").split(",") if n.strip()]


def titel(fornavn: str, navn: str) -> str:
    navn = navn.strip()
    return navn if navn.lower().startswith(fornavn.lower()) else f"{fornavn} · {navn}"


def events(raa: object, boern: list[dict], i_dag: date, uden_foedselsdage: bool) -> list[dict]:
    """AI'ens events_json → gyldige aftaler (dato -1..120 dage frem, højst 4). Ugyldigt svar → []."""
    try:
        liste = json.loads(raa) if isinstance(raa, str) else raa if isinstance(raa, list) else []
    except ValueError:
        return []
    fornavne = {b["fornavn"].lower(): b["fornavn"] for b in boern}
    ud = []
    for e in liste if isinstance(liste, list) else []:
        if not isinstance(e, dict) or not ai_tekst(e.get("titel"), 80):
            continue
        try:
            dag = date.fromisoformat(str(e.get("dato", "")))
        except ValueError:
            continue
        navn = ai_tekst(e["titel"], 80)  # titel og medbring vises og skrives i kalenderen: uden links ligesom resten
        if not 0 <= (dag - i_dag).days <= 120 or (uden_foedselsdage and FOEDSELSDAG.search(navn)):
            continue
        start, slut = _kl(e.get("start")), _kl(e.get("slut"))
        barn = fornavne.get(str(e.get("barn") or "").strip().lower()) or (boern[0]["fornavn"] if len(boern) == 1 else "")
        ud.append({"titel": navn, "dato": dag.isoformat(), "start": start, "slut": slut if start else "",
                   "hele_dagen": e.get("hele_dagen", not start) in (True, "true", "True") or not start,
                   "medbring": ai_tekst(e.get("medbring"), 200), "barn": barn})
    return ud[:MAKS_EVENTS]


def _kl(v: object) -> str:
    """'8:00' → '08:00'; ugyldigt (fx '12:60', 'ni') → ''."""
    try:
        return time.fromisoformat(str(v or "").strip().zfill(5)).strftime("%H:%M")
    except ValueError:
        return ""


def kalender_data(e: dict, beskrivelse: str) -> dict:
    """En tolket aftale → data til calendar.create_event (hele dagen eller med tid; uden sluttid: 1 time)."""
    navn = titel(e["barn"], e["titel"]) if e["barn"] else e["titel"]
    d = {"summary": navn, "description": beskrivelse}
    if e["hele_dagen"]:
        dag = date.fromisoformat(e["dato"])
        return d | {"start_date": dag.isoformat(), "end_date": (dag + timedelta(days=1)).isoformat()}
    start = datetime.fromisoformat(f"{e['dato']}T{e['start']}:00")
    slut = datetime.fromisoformat(f"{e['dato']}T{e['slut']}:00") if e["slut"] else start + timedelta(hours=1)
    if slut <= start:
        slut = start + timedelta(hours=1)
    return d | {"start_date_time": start.isoformat(sep=" "), "end_date_time": slut.isoformat(sep=" ")}


def beskrivelse(e: dict, resume: str) -> str:
    return (f"Medbring: {e['medbring']}. " if e["medbring"] else "") + "Fra Aula (auto) - " + (resume or "se besked i Aula")


def medbring(beskr: object) -> str:
    d = str(beskr or "")
    if "Medbring: " not in d:
        return ""
    return d.split("Medbring: ", 1)[1].split(" Fra Aula", 1)[0].strip(" .")


def dublet(summary: str, start: str, eksisterende: list[dict]) -> bool:
    """Samme titel samme dag står allerede i kalenderen?"""
    return any(x.get("summary") == summary and str(x.get("start", "")).startswith(start[:10]) for x in eksisterende)


def synk_nye(aula: dict[str, list[dict]], barn_for: dict[str, str], eksisterende: list[dict], uden_foedselsdage: bool) -> list[dict]:
    """Aula-kalendrenes aftaler (entity_id → events), der mangler i kalenderen. barn_for: entity_id → barnets fornavn."""
    ud: list[dict] = []
    for eid, evs in aula.items():
        if eid.startswith("calendar.skoleskema") and len(evs) > MAKS_SKEMA:
            continue
        if uden_foedselsdage and eid.startswith("calendar.fodselsdage"):
            continue
        for e in evs:
            s = str(e.get("summary") or "").strip()
            if not s or (uden_foedselsdage and FOEDSELSDAG.search(s)):
                continue
            t = titel(barn_for.get(eid, ""), s) if barn_for.get(eid) else s
            if dublet(t, e["start"], eksisterende) or any(n["summary"] == t and n["start"][:10] == e["start"][:10] for n in ud):
                continue
            ud.append({"summary": t, "start": e["start"], "end": e["end"], "location": e.get("location") or ""})
    return ud[:MAKS_SYNK]


AUTO = "Fra Aula (auto)"  # hele beskrivelsen på aftaler kopieret fra Aulas kalendere


def synk_data(n: dict) -> dict:
    d = {"summary": n["summary"], "description": AUTO} | ({"location": n["location"]} if n["location"] else {})
    if "T" not in n["start"]:
        return d | {"start_date": n["start"], "end_date": n["end"]}
    return d | {"start_date_time": n["start"], "end_date_time": n["end"]}


LOKAL_TZ = None  # HA's tidszone (sættes af koordinatoren); None = maskinens


def lokal(v: object) -> str:
    """En kalendertid som lokal ISO-tid – nogle kalendere (fx Google) giver UTC ("…Z"/"+00:00"). Datoer uden tid er urørte."""
    s = str(v or "")
    if "T" not in s:
        return s
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s
    return t.astimezone(LOKAL_TZ).isoformat() if t.tzinfo else s


def _start(e: dict) -> tuple[str, str]:
    """(dato, tid) – 'Hele dagen' uden klokkeslæt."""
    s = lokal(e.get("start", ""))
    if "T" not in s:
        return s[:10], "Hele dagen"
    return s[:10], s[11:16].replace(":", ".")


def aftaler(evs: list[dict], fornavne: list[str], maks: int = 400) -> list[dict]:
    """Kalenderens aftaler for børnene (navnet i titlen) → panelets liste."""
    ord_ = {f: re.compile(rf"(?<!\w){re.escape(f)}(?!\w)", re.I) for f in fornavne}  # "Bo" ikke i "Bowling", "Ida" ikke i "Frida"
    ud = []
    for e in sorted(evs, key=lambda x: str(x.get("start", ""))):
        s = str(e.get("summary") or "")
        if "🎂" in s or not (hvem := [f for f, r in ord_.items() if r.search(s)]):
            continue
        dato, tid = _start(e)
        navn = s
        for f in fornavne:
            navn = navn.replace(f"{f} · ", "")
        ud.append({"dato": dato, "tid": tid, "navn": navn.strip(), "medbring": medbring(e.get("description")), "barn": hvem[0], "boern": hvem}
                  | ({"skema": True} if e.get("skema") or str(e.get("description") or "").strip() == AUTO else {}))  # kun fra Aulas egen kalender
    return ud[:maks]


def liste(evs: list[dict], maks: int) -> list[dict]:
    return [{"dato": d, "tid": t, "navn": str(e.get("summary") or "").strip()}
            for e in sorted(evs, key=lambda x: str(x.get("start", ""))) for d, t in [_start(e)]][:maks]


def opslag(svar: object, boern: list[dict], lokal) -> list[dict]:
    """aula.api_call(posts.getAllPosts) → opslag. lokal: ISO-tid → lokal datetime. Gruppe: 'gruppe' (barnets egen), 'institution' eller 'andet'."""
    data = svar.get("data") if isinstance(svar, dict) else None
    poster = data.get("posts") if isinstance(data, dict) else None
    ud = []
    for p in poster if isinstance(poster, list) else []:
        if not isinstance(p, dict) or p.get("id") is None:
            continue
        grupper = ", ".join(str(g.get("name") or "") for g in p.get("sharedWithGroups") or [] if isinstance(g, dict))
        try:
            tid = lokal(str(p.get("timestamp")))
        except (TypeError, ValueError):
            continue
        ud.append({"id": str(p["id"]), "titel": str(p.get("title") or "")[:120],
                   "tekst": ren((p.get("content") or {}).get("html") if isinstance(p.get("content"), dict) else "")[:1800],
                   "tid": tid.isoformat(), "afsender": str((p.get("ownerProfile") or {}).get("fullName") or ""),
                   "gruppe": grupper, "slags": slags(grupper, boern),
                   "billeder": sum(1 for a in p.get("attachments") or [] if not (isinstance(a, dict) and a.get("file"))),
                   "filer": [f for f in filer(p.get("attachments")) if f["slags"] == "pdf"]})
    return ud


def slags(grupper: str, boern: list[dict]) -> str:
    g = grupper.lower()
    if any(b.get("gruppe") and b["gruppe"].lower() in g for b in boern):
        return "gruppe"
    if any(b.get("institution") and b["institution"].lower() in g for b in boern):
        return "institution"
    return "andet"


def nye_opslag(poster: list[dict], set_ids: list[str], foerste: bool, i_dag: date, maks: int = 5) -> list[dict]:
    """Ubehandlede opslag (ældste først). Første kørsel: kun dagens; ellers kun i dag og i går (fx nyt barn eller opslag slået til senere)."""
    fra = i_dag.isoformat() if foerste else (i_dag - timedelta(days=1)).isoformat()
    return [p for p in reversed(poster) if p["id"] not in set_ids and (p["tekst"] or p.get("filer")) and p["tid"][:10] >= fra][:maks]


def husk_ids(set_ids: list[str], poster: list[dict]) -> list[str]:
    """De seneste 40 sete opslag. Opslag, der stadig ses i Aula (fx fastgjorte), flyttes frem, så de ikke glemmes og meldes igen."""
    nye = list(dict.fromkeys(p["id"] for p in poster))
    return ([i for i in dict.fromkeys(set_ids) if i not in set(nye)] + nye)[-40:]


def jitter(noegle: object, maks: int = 55) -> int:
    """Fast forskydning i sekunder pr. installation, så alle husstande ikke kalder Aula i samme sekund."""
    return int(hashlib.sha256(str(noegle).encode()).hexdigest(), 16) % (maks + 1)


def tilstede(barn: str, status: str, ind: object, ud: object) -> str:
    ind_, ud_ = str(ind or "").replace(":", "."), str(ud or "").replace(":", ".")
    if status == "Gået" and ind and ud:
        return f"{barn} kom kl. {ind_} og blev hentet kl. {ud_}."
    if ind:
        return f"{barn} kom kl. {ind_} og er der stadig."
    return f"{barn}s fremmøde i dag kendes ikke (måske fri eller syg)."


def fremmed_afhenter(exit_with: object, tilladte: list[str]) -> bool:
    """Aula siger, at barnet gik med en, der ikke står på listen (delstreng, små bogstaver)."""
    e = str(exit_with or "").strip().lower()
    return bool(tilladte) and e not in ("", "none", "unknown", "null") and not any(t.lower() in e for t in tilladte)


def profiler(svar: object) -> tuple[list[dict], list[int], list[str]]:
    """aula.api_call(profiles.getProfilesByLogin) → (børn, forældrenes profil-id'er, forældrenes navne)."""
    data = svar.get("data") if isinstance(svar, dict) else None
    boern: dict[int, dict] = {}
    voksne: list[int] = []
    navne_: list[str] = []
    for prof in (data.get("profiles") if isinstance(data, dict) else None) or []:
        for ip in prof.get("institutionProfiles") or []:
            if isinstance(ip.get("id"), int):
                voksne.append(ip["id"])
            if ip.get("fullName") and ip["fullName"] not in navne_:
                navne_.append(ip["fullName"])
        for c in prof.get("children") or []:
            ip = c.get("institutionProfile") or {}
            if not isinstance(c.get("id"), int):
                continue
            navn = str(c.get("name") or ip.get("fullName") or "").strip()
            fornavn = (str(ip.get("firstName") or navn).split() or ["Barn"])[0]
            boern[c["id"]] = {"id": c["id"], "navn": navn, "fornavn": fornavn,
                              "institution": str(ip.get("institutionName") or "").strip(), "gruppe": str(ip.get("metadata") or "").strip(),
                              "kommune": str(ip.get("municipalityName") or "").strip(),
                              "kode": str(ip.get("institutionCode") or c.get("institutionCode") or "").strip()}
    return list(boern.values()), list(dict.fromkeys(voksne)), navne_


# ---------- fremmøde, ferie og lukkedage (aula.api_call, presence.*) ----------
def _data(svar: object) -> object:
    """Aula-svarets data – None, hvis Aula ikke tilbyder funktionen her (statuskode ≠ 0)."""
    if not isinstance(svar, dict) or (svar.get("status") or {}).get("code") not in (0, None):
        return None
    return svar.get("data")


def _hhmm(v: object) -> str:
    s = _kl(str(v)[:5]) if v else ""
    return "" if s in ("", "23:59") else s


def tider(svar: object) -> dict[int, list[dict]]:
    """presence.getPresenceTemplates → {barn-id: [{dato, ind, ud, ferie}]}. Tomme tider (standard) bliver ''."""
    data = _data(svar)
    ud: dict[int, list[dict]] = {}
    for uge in (data.get("presenceWeekTemplates") if isinstance(data, dict) else None) or []:
        bid = (uge.get("institutionProfile") or {}).get("id")
        if not isinstance(bid, int):
            continue
        for d in uge.get("dayTemplates") or []:
            if isinstance(d, dict) and d.get("byDate"):
                ud.setdefault(bid, []).append({"dato": str(d["byDate"])[:10], "ind": _hhmm(d.get("entryTime")), "ud": _hhmm(d.get("exitTime")),
                                               "ferie": bool(d.get("isOnVacation"))})
    return ud


def ferie(svar: object, i_dag: date) -> list[dict]:
    """presence.getVacationRegistrationsByChildren → ferieanmodninger, der ikke er slut. Sorteret efter start."""
    data = _data(svar)
    ud = []
    for b in data if isinstance(data, list) else []:
        bid = (b.get("child") or {}).get("id") if isinstance(b, dict) else None
        for r in (b.get("vacationRegistrations") if isinstance(b, dict) else None) or []:
            til = str(r.get("endDate") or r.get("startDate") or "")[:10]
            if not r.get("startDate") or til < i_dag.isoformat():
                continue
            ud.append({"id": r.get("vacationRegistrationId"), "barn": bid, "titel": ren(r.get("title")) or "Ferie",
                       "fra": str(r["startDate"])[:10], "til": til, "frist": str(r.get("responseDeadline") or "")[:10],
                       "mangler": bool(r.get("isMissingAnswer")), "note": ren(r.get("noteToGuardian"))[:600]})
    return sorted(ud, key=lambda x: x["fra"])


def lukkedage(svar: object, i_dag: date) -> list[dict]:
    """presence.getClosedDays → lukkedage, der ikke er slut.
    shortcut: elementernes form er ikke set (svaret var tomt i test) – alt med en dato og et navn tages med; ret når et rigtigt svar ses."""
    ud: list[dict] = []

    def gaa(x: object, kode: str) -> None:
        if isinstance(x, list):
            for y in x:
                gaa(y, kode)
        elif isinstance(x, dict):
            kode = str(x.get("institutionCode") or kode)
            fra = str(x.get("startDate") or x.get("date") or x.get("fromDate") or "")[:10]
            if len(fra) == 10:
                til = str(x.get("endDate") or x.get("toDate") or fra)[:10]
                if til >= i_dag.isoformat():
                    ud.append({"kode": kode, "fra": fra, "til": til,
                               "titel": ren(x.get("name") or x.get("title") or x.get("description")) or "Lukket"})
                return
            for v in x.values():
                gaa(v, kode)

    gaa(_data(svar), "")
    return sorted({(d["kode"], d["fra"], d["titel"]): d for d in ud}.values(), key=lambda d: d["fra"])


# ---------- helligdage og lukkedage ----------
def paaske(aar: int) -> date:
    """Påskedag (gregoriansk, anonym algoritme)."""
    a, b, c = aar % 19, aar // 100, aar % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ll = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * ll) // 433
    md = h + ll - 7 * m + 114
    return date(aar, md // 31, md % 31 + 1)


def helligdage(aar: int) -> dict[date, tuple[str, str]]:
    """Danske helligdage ('helligdag') og dage, hvor mange institutioner holder lukket eller har nødpasning ('tjek')."""
    p = paaske(aar)
    d = {p + timedelta(days=n): (navn, "helligdag") for n, navn in (
        (-3, "Skærtorsdag"), (-2, "Langfredag"), (0, "Påskedag"), (1, "2. påskedag"), (39, "Kristi himmelfartsdag"),
        (49, "Pinsedag"), (50, "2. pinsedag"))}
    d |= {date(aar, 1, 1): ("Nytårsdag", "helligdag"), date(aar, 12, 25): ("Juledag", "helligdag"), date(aar, 12, 26): ("2. juledag", "helligdag")}
    d |= {p + timedelta(days=40): ("Fredag efter Kristi himmelfart", "tjek"), date(aar, 6, 5): ("Grundlovsdag", "tjek"),
          date(aar, 12, 24): ("Juleaften", "tjek"), date(aar, 12, 31): ("Nytårsaftensdag", "tjek")}
    d |= {date(aar, 12, n): ("Mellem jul og nytår", "tjek") for n in range(27, 31)}
    return d


def fridage(i_dag: date, dage: int, lukket: list[dict]) -> list[dict]:
    """De næste dage, der ikke er almindelige hverdage: lukket (Aula) > helligdag > tjek > weekend."""
    ud = []
    for n in range(dage):
        d = i_dag + timedelta(days=n)
        iso = d.isoformat()
        luk = next((x for x in lukket if x["fra"] <= iso <= x["til"]), None)
        hd = helligdage(d.year).get(d)
        if luk:
            navn = luk["titel"] if not hd or luk.get("sted") else hd[0]
            ud.append({"dato": iso, "navn": navn if navn != "Lukket" else (hd[0] if hd else navn), "slags": "lukket"} | (
                {"sted": luk["sted"]} if luk.get("sted") else {}))
        elif hd:
            ud.append({"dato": iso, "navn": hd[0], "slags": hd[1]})
        elif d.weekday() >= 5:
            ud.append({"dato": iso, "navn": "Weekend", "slags": "weekend"})
    return ud


def fridag_tekst(f: dict) -> str:
    """'24.12 Juleaften (tjek om der er åbent)'."""
    hale = {"lukket": " (lukket ifølge Aula)", "tjek": " (tjek om der er åbent)"}.get(f["slags"], "")
    return f"{f['dato'][8:10]}.{f['dato'][5:7]} {f['navn']}{hale}"


def fridag_beskeder(i_dag: date, lukket: list[dict]) -> list[tuple[str, list[dict]]]:
    """Hvad der skal siges kl. 18 i dag: ('i_morgen', [fridage i stræk fra i morgen]) dagen før, når i dag er en almindelig hverdag,
    og ('naeste_uge', [hverdags-fridage mandag–fredag]) om søndagen. Weekender nævnes ikke."""
    kom = fridage(i_dag, 15, lukket)
    efter = {f["dato"]: f for f in kom}
    ud: list[tuple[str, list[dict]]] = []
    i_morgen = (i_dag + timedelta(days=1)).isoformat()
    if i_dag.weekday() < 5 and i_dag.isoformat() not in efter and efter.get(i_morgen, {}).get("slags", "weekend") != "weekend":
        stræk, n = [], 1
        while (f := efter.get((i_dag + timedelta(days=n)).isoformat())):
            if f["slags"] != "weekend":
                stræk.append(f)
            n += 1
        ud.append(("i_morgen", stræk))
    if i_dag.weekday() == 6:
        uge = [f for f in kom if f["slags"] != "weekend" and i_dag.isoformat() < f["dato"] <= (i_dag + timedelta(days=5)).isoformat()]
        if uge:
            ud.append(("naeste_uge", uge))
    return ud


def ferie_paamind(f: dict, mindet: list[str], i_dag: date, varsel: int) -> str | None:
    """Hvilken påmindelse en ferieanmodning skal have nu: 'ny' (første gang), 'frist' (få dage før svarfristen) eller None."""
    if not f["mangler"] or (f["frist"] and f["frist"] < i_dag.isoformat()):
        return None
    if "ny" not in mindet:
        return "ny"
    if f["frist"] and "frist" not in mindet and (date.fromisoformat(f["frist"]) - i_dag).days <= varsel:
        return "frist"
    return None


# ---------- skole (attributter på Aula-integrationens børnesensor) ----------
TOM = ("not available", "min uddannelse opgaver not available", "")


def _tekst(v: object, maks: int = 2500) -> str:
    t = formateret(v)
    return "" if t.lower() in TOM or "har ingen påmindelser" in t.lower() else t[:maks]


def _mu_dato(v: object) -> str:
    """Afleveringsdatoen fra Min Uddannelse → ÅÅÅÅ-MM-DD. Den kan komme som "/Date(1797465600000)/" (millisekunder siden 1970)."""
    s = str(v or "")
    if not s.startswith("/Date("):
        return lokal(s)[:10]
    if not (m := re.match(r"/Date\((-?\d{1,14})", s)):
        return ""
    if (ms := int(m.group(1))) <= 0:  # .NET's tomme dato er negativ
        return ""
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=ms)).astimezone(LOKAL_TZ).date().isoformat()


def skole(a: dict, i_dag: date) -> dict:
    """Barnets skoledata fra sensorens attributter – kun det, der findes. Tom dict, hvis der intet er."""
    ud: dict = {}
    for k, n in (("ugeplan", "ugeplan"), ("ugeplan_next", "ugeplan_naeste"), ("huskelisten", "huskeliste")):
        if t := _tekst(a.get(k)):
            ud[n] = t
    opg = []
    for o in [x for k in ("mu_opgaver_data", "mu_opgaver_next_data") if isinstance(a.get(k), list) for x in a[k]]:
        if isinstance(o, dict) and o.get("titel"):
            fag = o.get("fag")
            opg.append({"titel": ren(o["titel"])[:120], "dato": _mu_dato(o.get("dato")),
                        "fag": ", ".join(map(str, fag)) if isinstance(fag, list) else ren(fag), "indhold": ren(o.get("indhold"))[:300]})
    if opg:
        ud["opgaver"] = sorted(opg, key=lambda o: o["dato"] or "9")[:12]
    if a.get("skolemad_today"):
        ud["skolemad"] = ren(a["skolemad_today"])[:120]
    return ud


# Stuens navn → emoji (første træf vinder: "solsikke" før "sol"). Kun et gæt – familien kan ændre det under Indstillinger.
_IKONER = [(r"hjort|rådyr|bambi", "🦌"), (r"mariehøn", "🐞"), (r"solsikk", "🌻"), (r"sol(?:str|skin|en\b|\b)", "☀️"),
           (r"bjørn|bamse", "🐻"), (r"ræv", "🦊"), (r"frø", "🐸"), (r"\bbi(?:er|en|stade)|humlebi|bikube", "🐝"), (r"(?<![fk])ugle", "🦉"),
           (r"egern", "🐿️"), (r"pindsvin", "🦔"), (r"sommerfugl", "🦋"), (r"snegl", "🐌"), (r"fisk", "🐟"), (r"\bmus(?!ik)", "🐭"),
           (r"kanin|hare", "🐰"), (r"skildpadd", "🐢"), (r"myre", "🐜"), (r"løve", "🦁"), (r"elefant", "🐘"), (r"pingvin", "🐧"),
           (r"\bænd|\band(?:e|er)\b|ælling", "🦆"), (r"hest|pony|føl", "🐴"), (r"\bfår|\blam(?:me)?\b", "🐑"), (r"regnbue", "🌈"),
           (r"stjern", "⭐"), (r"måne", "🌙"), (r"svamp", "🍄"), (r"kløver", "🍀"), (r"blomst|rose|tulipan", "🌸"),
           (r"hval(?!p)", "🐳"), (r"delfin", "🐬"), (r"blæksprutte", "🐙"), (r"krabbe", "🦀"), (r"larve", "🐛"), (r"tiger", "🐯"),
           (r"\babe|aber\b", "🐵"), (r"giraf", "🦒"), (r"dino", "🦕"), (r"drage", "🐉"), (r"krokodill", "🐊"), (r"haj", "🦈"),
           (r"ulv", "🐺"), (r"gris", "🐷"), (r"\bkat|killing", "🐱"), (r"hund|hvalp", "🐶"), (r"svane", "🦢"), (r"\børn", "🦅"),
           (r"panda", "🐼"), (r"koala", "🐨"), (r"spurv|fugl|mejse", "🐦"), (r"træ|skov", "🌳"), (r"trold", "🧌")]


def gaet_ikon(stue: str) -> str:
    """Emoji ud fra stuens navn ("Hjortestuen" → 🦌) – "" hvis intet passer (så viser panelet forbogstavet)."""
    s = (stue or "").lower()
    return next((e for m, e in _IKONER if re.search(m, s)), "")


def json_svar(tekst: object, struktur: dict) -> dict | None:
    """En samtaleagents frie tekst → samme form som ai_task's data: kun strukturens felter, alt som tekst (lister som JSON),
    ja/nej-felter skal være ja/nej (også true/false). Første JSON-objekt med mindst ét kendt felt tæller – tåler ```json,
    <think>…</think> og tekst omkring. Intet brugbart objekt, eller et ja/nej-felt kan ikke læses → None."""
    s, dec, d = str(tekst or ""), json.JSONDecoder(), None
    for m in re.finditer(r"\{", s):
        try:
            o, _ = dec.raw_decode(s, m.start())
        except ValueError:
            continue
        if isinstance(o, dict) and o.keys() & struktur.keys():
            d = o
            break
    if d is None:
        return None
    ud = {}
    for k, f in struktur.items():
        v = d.get(k, "")
        if "select" in (f.get("selector") or {}):
            v = {True: "ja", False: "nej"}.get(v, v) if isinstance(v, bool) else str(v).strip(' ."\'').lower()
            if v not in f["selector"]["select"]["options"]:
                return None
        ud[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else "" if v is None else str(v)
    return ud


def ai_tekst(v: object, n: int) -> str:
    """AI'ens tekst, før den sendes eller vises: uden links (kan være phishing fra en narret AI) og beskåret."""
    return _LINK.sub("", str(v or "")).strip()[:n]


KORT_TEGN = 170  # ca. 4 linjer på telefonens låseskærm


def afkort(tekst: object, n: int = KORT_TEGN) -> str:
    """Højst n tegn, skåret ved et ord og med "…"."""
    t = " ".join(str(tekst or "").split())
    if len(t) <= n:
        return t
    t = t[:n - 1]
    return t.rsplit(" ", 1)[0].rstrip(" ,;:.–-") + "…"


def mobil(kort: str, lang: str, i_kal: list[str], hel: bool) -> str:
    """Telefonens besked. hel: hele teksten (haster, eller korte beskeder er slået fra). Ellers AI'ens korte tekst, eller den lange afkortet."""
    if hel:
        return lang + (f" I kalenderen: {', '.join(i_kal)}." if i_kal else "")
    kal = " " + afkort(f"📅 {', '.join(i_kal)}", 60) if i_kal else ""
    return afkort(kort or lang, KORT_TEGN - len(kal)) + kal


# links – også nøgne domæner som "snyd.dk/login" (en narret AI kan sende forældrene videre)
_LINK = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:dk|com|net|org|io|info|eu|de|se|no|ly|me|app|link|xyz|top|site|online|shop)\b(?:/\S*)?", re.I)


# ---------- skjul navne og numre for AI'en (valgfrit) ----------
_TOKEN = re.compile(r"\[\s*(BARN|NAVN|TLF|MAIL)[\s\\_-]*0*(\d+)\s*\]", re.I)  # også "[barn_1]", "[BARN 1]", "[BARN\_1]"
_REST = re.compile(r"\[\s*(?:BARN|NAVN|TLF|MAIL)[\W_\d]|(?:BARN|NAVN|TLF|MAIL)\\?_\s?\d", re.I)
_CPR = re.compile(r"(?<!\d)(?:0[1-9]|[12]\d|3[01])(?:0[1-9]|1[0-2])\d{2}-?\d{4}(?!\d)")
_MAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TLF = re.compile(r"(?<![\d-])(?:\+45 ?)?\d{8}(?![\d-])|\+45 ?(?:\d ?){7}\d(?!\d)")
_TLF_PAR = re.compile(r"(?<![\d-])(?<!\d )(?<!uge )(?<!uger )\d\d(?: \d\d){3}(?![\d-])", re.I)  # "22 33 44 55" – ikke "uge 49 50 51 52"
_MAANEDER = {"januar", "februar", "marts", "april", "maj", "juni", "juli", "august", "september", "oktober", "november", "december"}
_FOEDSELSDAG_NAVN = re.compile(r"🎂\s*(.+?)\s*\(\d+\)\s*$")


def kammerat(summary: object) -> str:
    """Fødselsdagskalenderens begivenhed ("Ida: 🎂 Bo Hansen (11)") → klassekammeratens navn, ellers tom."""
    m = _FOEDSELSDAG_NAVN.search(str(summary or "")[:200])
    return m.group(1) if m else ""


def skjul(tekst: str, boern: list[str], navne: list[str], undtag: set[str] = frozenset()) -> tuple[str, dict[str, str]]:
    """Erstat kendte navne (kun med stort, ikke efter en dato som "12. August"), telefon og e-mail med pladsholdere; CPR med ord.
    Hvert forskelligt stykke tekst får sin egen pladsholder, så præcis det, der stod, sættes tilbage.
    `undtag`: ord fra promptens faste tekst (fx "Tom", "AULA") – de skjules aldrig, så prompten selv ikke ændres."""
    kort: dict[str, str] = {}
    brugt: dict[tuple[str, str], str] = {}

    def token(slags: str, tekst_: str) -> str:
        if (slags, tekst_) not in brugt:
            brugt[(slags, tekst_)] = t = f"[{slags}_{sum(k[0] == slags for k in brugt) + 1}]"
            kort[t] = tekst_
        return brugt[(slags, tekst_)]

    tekst = _TOKEN.sub(r"(\1-\2)", tekst)  # en besked med "[NAVN_1]" må ikke få et rigtigt navn sat ind
    tekst = _CPR.sub("(cpr-nummer)", tekst)
    tekst = _MAIL.sub(lambda m: token("MAIL", m.group()), tekst)
    tekst = _TLF.sub(lambda m: token("TLF", m.group()), tekst)
    tekst = _TLF_PAR.sub(lambda m: token("TLF", m.group()), tekst)
    def med_fornavn(liste: list[str]) -> list[str]:  # "Lise Hansen (Pædagog)" → "Lise Hansen" og "Lise"
        ud = [re.sub(r"\s*\(.*?\)\s*$", "", str(n)[:200]).strip() for n in liste]
        return ud + [n.split()[0] for n in ud if " " in n]

    boern = med_fornavn(boern)
    alle = {n: "BARN" for n in boern if n} | {n: "NAVN" for n in med_fornavn(navne) if n and n not in boern}
    # shortcut: et navn på ét ord, der også står i promptens faste tekst (fx "Tom"), skjules ikke; hele navne ("Tom Hansen") skjules altid –
    # helt rent kræver, at datafelterne skjules, før prompten samles
    alle = {n: s for n, s in alle.items() if len(n) > 1 and n[0].isupper() and n not in undtag}
    if alle:
        mønster = re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n in sorted(alle, key=len, reverse=True)) + r")(?=s?(?!\w))")

        def erstat(m: re.Match) -> str:  # "12. August" er en dato, ikke August; "kl. 14.00. Ida" er Ida
            if m.group(1).split()[0].lower() in _MAANEDER and re.search(r"(?<![\d.])\d\d?\. $", m.string[max(0, m.start() - 5):m.start()]):
                return m.group()
            return token(alle[m.group(1)], m.group(1))
        tekst = mønster.sub(erstat, tekst)
    return tekst, kort


MS, ME, _SEP = "\ue000", "\ue001", "\ue002"  # usynlige mærker om data i prompten (private tegn: står aldrig i rigtig tekst)
_DATA = re.compile(f"{MS}(.*?){ME}", re.S)


def mark(v: object) -> str:
    """Data i prompten (Aula-tekst, navne): kun dét må Skjul navne ændre – promptens faste tekst ("Tom, hvis …") røres aldrig."""
    return MS + str(v or "").replace(MS, "").replace(ME, "").replace(_SEP, "") + ME


def uden_mark(tekst: str) -> str:
    return tekst.replace(MS, "").replace(ME, "")


def skjul_data(tekst: str, boern: list[str], navne: list[str]) -> tuple[str, dict[str, str]]:
    """skjul() på alle mærkede datafelter på én gang (samme pladsholder for samme navn overalt)."""
    dele = _DATA.findall(tekst)
    if not dele:
        return tekst, {}
    skjult, kort = skjul(_SEP.join(dele), boern, navne)
    nye = iter(skjult.split(_SEP))
    return _DATA.sub(lambda m: MS + next(nye) + ME, tekst), kort


def genskab(svar: dict, kort: dict[str, str]) -> dict | None:
    """Sæt de rigtige navne/numre tilbage i AI'ens svar. None, hvis svaret har pladsholdere, der ikke blev udstedt
    (AI'en har ændret eller fundet på dem) – så bruges reserven, og intet ukendt navn når frem."""
    ud: dict = {}
    for k, v in svar.items():
        def udstedt(m: re.Match) -> str | None:
            return t if (t := f"[{m.group(1).upper()}_{int(m.group(2))}]") in kort else None
        tjek = _TOKEN.sub(lambda m: "" if udstedt(m) else m.group(), v) if isinstance(v, str) else str(v)  # (andet end tekst sættes ikke tilbage)
        if _REST.search(tjek):  # tjekkes før navnene sættes ind: en e-mail som "navn_1@…" er ikke en opfundet pladsholder
            return None
        if isinstance(v, str):
            f = (lambda s: json.dumps(s, ensure_ascii=False)[1:-1]) if k == "events_json" else (lambda s: s)
            v = _TOKEN.sub(lambda m: f(kort[t]) if (t := udstedt(m)) else m.group(), v)
        ud[k] = v
    return ud


# ---------- delebørn: hvilke dage er barnet hos mig? ----------
def rytme_hos(dag: date, start: date, hos: int, vaek: int) -> bool:
    """Fast rytme (fx 7/7 eller 9/5) fra startdagen, hvor barnet kommer: de første `hos` dage hos mig, så `vaek` dage væk."""
    n = hos + vaek
    return n > 0 and (dag - start).days % n < hos


def samvaer_dage(evs: list[dict], ord_: str, fra: date, til: date) -> set[str]:
    """Datoer (ISO) mellem fra og til, som kalenderens aftaler dækker. ord_: kun aftaler med det ord i titlen (tomt = alle)."""
    r = re.compile(rf"(?<!\w){re.escape(ord_.strip())}(?=s?(?!\w))", re.I) if ord_.strip() else None  # "Ida" også i "Idas uge"
    ud: set[str] = set()
    for e in evs:
        if r and not r.search(str(e.get("summary") or "")) or "Fra Aula (auto)" in str(e.get("description") or ""):
            continue  # PHome Aulas egne aftaler (fx "Ida · Skovtur") betyder ikke, at barnet er hos mig
        try:
            s = lokal(e.get("start"))
            slut_s = lokal(e.get("end"))
            start, slut = date.fromisoformat(s[:10]), date.fromisoformat((slut_s or s)[:10])
        except ValueError:
            continue
        if slut > start and ("T" not in slut_s or slut_s[11:16] == "00:00"):  # heldagsaftaler (og aftaler til midnat) slutter dagen før
            slut -= timedelta(days=1)
        d = max(start, fra)
        while d <= min(slut, til):
            ud.add(d.isoformat())
            d += timedelta(days=1)
    return ud


def samvaer_tillad(valg: str, hos_dag: bool | None, hos_dagen_efter: bool | None) -> bool:
    """altid · mine (kun dage hos mig) · mine_foer (også dagen før). Ukendt (fx kalenderen kunne ikke læses) = tilladt: hellere en besked for meget."""
    if valg == "mine":
        return hos_dag is not False
    if valg == "mine_foer":
        return hos_dag is not False or hos_dagen_efter is True
    return True


def opslag_boern(grupper: str, boern: list[dict]) -> list[dict]:
    """De børn, et opslag er delt med (barnets gruppe, ellers institutionen). Ingen træf: alle (fx kommunen)."""
    g = grupper.lower()
    return ([b for b in boern if b.get("gruppe") and b["gruppe"].lower() in g]
            or [b for b in boern if b.get("institution") and b["institution"].lower() in g] or boern)
