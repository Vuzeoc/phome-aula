# Ren logik (ingen HA). Kør: H tests/test_tolk.py
import json, pathlib, sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "custom_components" / "phome_aula"))
import tolk  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
tolk.LOKAL_TZ = ZoneInfo("Europe/Copenhagen")  # som i HA – uafhængigt af maskinens tidszone (GitHub kører i UTC)

B1 = [{"id": 11, "navn": "Ida Test Jensen", "fornavn": "Ida", "institution": "Solsikken", "gruppe": "Mariehønen"}]
B2 = B1 + [{"id": 12, "navn": "Bo Test Jensen", "fornavn": "Bo", "institution": "Skovskolen", "gruppe": "2.A"}]
D = date(2026, 12, 14)

assert tolk.ren("Hej<br />med <b>dig</b>\n\n !") == "Hej med dig !"
assert tolk.egen("Anne Test Jensen", ["Test Jensen"]) and not tolk.egen("Pædagog Ole", ["Test Jensen", " "])
assert tolk.navne(" a, ,b ") == ["a", "b"]
assert tolk.titel("Ida", "Skovtur") == "Ida · Skovtur" and tolk.titel("Ida", "Ida skal til tandlæge") == "Ida skal til tandlæge"

# AI-events: gyldige, ugyldige, fødselsdage, tid, barn
raa = json.dumps([
    {"titel": "Skovtur", "dato": "2026-12-15", "start": "09:00", "slut": "13:00", "hele_dagen": False, "medbring": "Madpakke"},
    {"titel": "Lukkedag", "dato": "2026-12-23", "start": "", "hele_dagen": True},
    {"titel": "Gammel", "dato": "2026-12-01"}, {"titel": "Langt ude", "dato": "2027-06-01"},
    {"titel": "Ugyldig", "dato": "15/12"}, {"dato": "2026-12-16"}, "tekst",
    {"titel": "Emmas fødselsdag", "dato": "2026-12-17"}, {"titel": "Kl. forkert", "dato": "2026-12-18", "start": "ni", "hele_dagen": False},
])
e = tolk.events(raa, B1, D, uden_foedselsdage=True)
assert [x["titel"] for x in e] == ["Skovtur", "Lukkedag", "Kl. forkert"], e
assert e[0] | {} == {"titel": "Skovtur", "dato": "2026-12-15", "start": "09:00", "slut": "13:00", "hele_dagen": False, "medbring": "Madpakke", "barn": "Ida"}
assert e[2]["hele_dagen"] and e[2]["start"] == ""  # ugyldigt klokkeslæt → hele dagen
assert "Emmas fødselsdag" in [x["titel"] for x in tolk.events(raa, B1, D, uden_foedselsdage=False)]
assert tolk.events("ikke json", B1, D, True) == [] and tolk.events(None, B1, D, True) == [] and tolk.events('{"a":1}', B1, D, True) == []
assert len(tolk.events(json.dumps([{"titel": f"T{i}", "dato": "2026-12-15"} for i in range(9)]), B1, D, True)) == 4
to = tolk.events(json.dumps([{"titel": "Bad", "dato": "2026-12-15", "barn": "bo"}, {"titel": "Fælles", "dato": "2026-12-15"}]), B2, D, True)
assert [x["barn"] for x in to] == ["Bo", ""]

# kalenderdata
k = tolk.kalender_data(e[0], tolk.beskrivelse(e[0], "Tur i skoven"))
assert k == {"summary": "Ida · Skovtur", "description": "Medbring: Madpakke. Fra Aula (auto) - Tur i skoven",
             "start_date_time": "2026-12-15 09:00:00", "end_date_time": "2026-12-15 13:00:00"}, k
assert tolk.kalender_data(e[1], "x") | {} == {"summary": "Ida · Lukkedag", "description": "x", "start_date": "2026-12-23", "end_date": "2026-12-24"}
uden_slut = dict(e[0], slut="")
assert tolk.kalender_data(uden_slut, "x")["end_date_time"] == "2026-12-15 10:00:00"
assert tolk.kalender_data(dict(e[0], slut="08:00"), "x")["end_date_time"] == "2026-12-15 10:00:00"  # slut før start → 1 time
assert tolk.kalender_data(to[1], "x")["summary"] == "Fælles"
assert tolk.medbring("Medbring: Madpakke. Fra Aula (auto) - x") == "Madpakke" and tolk.medbring("Fra Aula") == ""

# synk
fam = [{"summary": "Ida · Juleklip", "start": "2026-12-16T09:00:00+01:00"}]
aula = {"calendar.ugeplan_ida": [{"summary": "Juleklip", "start": "2026-12-16T09:00:00+01:00", "end": "2026-12-16T10:00:00+01:00"},
                                 {"summary": "Teater", "start": "2026-12-17", "end": "2026-12-18", "location": "Hallen"},
                                 {"summary": "Teater", "start": "2026-12-17", "end": "2026-12-18"}],
        "calendar.fodselsdage_ida": [{"summary": "Emma 5 år", "start": "2026-12-18", "end": "2026-12-19"}],
        "calendar.skoleskema_ida": [{"summary": f"Time {i}", "start": "2026-12-15T08:00:00+01:00", "end": "2026-12-15T09:00:00+01:00"} for i in range(13)]}
barn_for = {k: "Ida" for k in aula}
n = tolk.synk_nye(aula, barn_for, fam, uden_foedselsdage=True)
assert [x["summary"] for x in n] == ["Ida · Teater"], n  # dublet, dublet i samme kørsel, fødselsdage og stort skema væk
assert tolk.synk_data(n[0]) == {"summary": "Ida · Teater", "description": "Fra Aula (auto)", "location": "Hallen", "start_date": "2026-12-17", "end_date": "2026-12-18"}
assert "Ida · Emma 5 år" in [x["summary"] for x in tolk.synk_nye(aula, barn_for, fam, uden_foedselsdage=False)]

# aftaler til panelet
af = tolk.aftaler([{"summary": "Ida · Skovtur", "start": "2026-12-15T09:00:00+01:00", "description": "Medbring: Madpakke. Fra Aula (auto) - x"},
                   {"summary": "Tandlæge Mor", "start": "2026-12-15"}, {"summary": "Ida 🎂", "start": "2026-12-16"},
                   {"summary": "Ida · Lukkedag", "start": "2026-12-14"}], ["Ida"])
assert af == [{"dato": "2026-12-14", "tid": "Hele dagen", "navn": "Lukkedag", "medbring": "", "barn": "Ida", "boern": ["Ida"]},
              {"dato": "2026-12-15", "tid": "09.00", "navn": "Skovtur", "medbring": "Madpakke", "barn": "Ida", "boern": ["Ida"]}], af
# issue 5: et helt skema (3 børn × 8 timer × 15 dage) er med, ikke kun de første dage; issue 6: aftaler fra skemaet mærkes
sk = [{"summary": f"{b} · Dansk", "start": f"2026-12-{d:02d}T{8 + t:02d}:00:00", "skema": True} for b in ("Ida", "Bo", "Liv") for d in range(1, 16) for t in range(8)]
assert len(tolk.aftaler(sk, ["Ida", "Bo", "Liv"])) == 360
assert tolk.aftaler(sk[:1], ["Ida"])[0]["skema"] and tolk.aftaler([{"summary": "Ida · Idræt", "start": "2026-12-15", "description": "Fra Aula (auto)"}], ["Ida"])[0]["skema"]
# issue 5: Min Uddannelses dato; den tomme .NET-dato og rod giver ingen dato
for raa, dato in (("/Date(1797465600000)/", "2026-12-17"), ("/Date(1797462000000+0100)/", "2026-12-17"), ("/Date(-62135596800000)/", ""), ("/Date(x)/", ""),
                  ("2026-12-15T00:00:00", "2026-12-15"), ("2026-12-14T23:00:00Z", "2026-12-15"), (None, "")):
    assert tolk._mu_dato(raa) == dato, (raa, tolk._mu_dato(raa))
# issue 7: skæres ved et ord; haster og slået fra: hele teksten
assert tolk.afkort("Husk madpakke, og regntøj", 16) == "Husk madpakke…" and tolk.afkort("a" * 20, 10) == "a" * 9 + "…"
assert tolk.mobil("", "Tur. " * 80, ["Skovtur"] * 20, False).count("…") == 2 and len(tolk.mobil("", "Tur. " * 80, ["Skovtur"] * 20, False)) <= 170
assert tolk.mobil("kort", "Lang", ["Tur"], True) == "Lang I kalenderen: Tur." and tolk.mobil("kort", "Lang", ["Tur"], False) == "kort 📅 Tur"
# filer: kun https hos aula.dk – alt andet får ingen adresse og hentes aldrig
for u, ok in (("https://media-prod.aula.dk/a.pdf?x=1", True), ("http://media-prod.aula.dk/a.pdf", False), ("https://aula.dk.ond.dk/a.pdf", False),
              ("https://ondaula.dk/a", False), ("https://media-prod.aula.dk@ond.dk/a", False), ("https://x@media-prod.aula.dk/a", False),
              ("https://media-prod.aula.dk:8443/a", False), ("file:///etc/passwd", False), ("https://[", False), (None, False)):
    assert tolk.aula_url(u) is ok, u
_u = "https://media-prod.aula.dk/1"
assert [(f["navn"], f["slags"], bool(f["url"])) for f in tolk.filer([
    {"name": "a.PDF", "file": {"url": _u}, "media": None}, {"name": "b.jpeg", "file": None, "media": {"mediaType": "image", "file": {"url": _u}}},
    {"name": "c.mp4", "media": {"mediaType": "video", "file": {"url": _u}}}, {"name": "d.docx", "file": {"url": _u}}, {"name": "Link", "link": {"url": "x"}},
    {"file": {"name": "e.png", "url": "https://ond.dk/e"}}, "skrald", None])] == [
    ("a.PDF", "pdf", True), ("b.jpeg", "billede", True), ("c.mp4", "andet", True), ("d.docx", "andet", True), ("Link", "andet", False), ("e.png", "billede", False)]
assert tolk.filer(None) == [] and tolk.traade({"status": {"code": 5}, "data": None}) is None and tolk.traad_beskeder({"data": {}}) is None
assert tolk.traade({"data": {"threads": [{"id": 1, "latestMessage": {"sendDateTime": "2026-12-14T10:00:00+01:00"}}, {"id": 2, "latestMessage": None}, "x"]}}) == [
    {"id": "1", "tid": "2026-12-14T09:00:00+00:00", "laest": False, "foelsom": False}]
assert tolk.traade({"data": {"threads": [{"id": 1, "sensitive": True, "latestMessage": {"sendDateTime": "2026-12-14T10:00:00+01:00"}}]}})[0]["foelsom"]
assert tolk.traade({"data": {"threads": [{"id": 1, "latestMessage": {"sendDateTime": "14/12 kl. 10"}}]}}) is None  # ukendt tidsformat: sensorens besked

# panelets beskeder: nyeste først, højst 30 og 14 dage; samme besked igen står kun én gang
_nu = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)
bs = []
for i in range(40):
    bs = tolk.husk_beskeder(bs, {"id": str(i), "tid": (_nu + timedelta(hours=i)).isoformat()}, _nu + timedelta(hours=i))
assert len(bs) == 30 and bs[0]["id"] == "39"
assert [b["id"] for b in tolk.husk_beskeder(bs, {"id": "38", "tid": _nu.isoformat()}, _nu)][:3] == ["38", "39", "37"]
u = [{"id": f"u{i}", "tid": _nu.isoformat(), "uvigtig": True} for i in range(50)]
assert len(x := tolk.husk_beskeder(u + bs, None, _nu)) == 40 and sum(1 for b in x if b.get("uvigtig")) == 10  # ligegyldige fortrænger ikke vigtige
assert tolk.husk_beskeder(bs, None, _nu + timedelta(days=20)) == [] and tolk.husk_beskeder(bs, None, _nu) == bs
# ordgrænse: "Bo" er ikke "Bowling", "Ida" er ikke "Frida"; barnet sættes, så panelet kan vise hvis aftale det er
af = tolk.aftaler([{"summary": "Bowling med arbejdet", "start": "2026-12-15"}, {"summary": "Frida til tandlæge", "start": "2026-12-15"},
                   {"summary": "Bo · Svømning", "start": "2026-12-15"}], ["Ida", "Bo"])
assert [(x["navn"], x["barn"]) for x in af] == [("Svømning", "Bo")], af
# links renses også i aftalers titel og medbring – også nøgne domæner
ev = tolk.events('[{"titel": "Betal på https://snyd.dk/betal", "dato": "2026-12-15", "medbring": "Log ind på snyd.dk/login"}]',
                 [{"fornavn": "Ida"}], date(2026, 12, 14), False)
assert "snyd" not in json.dumps(ev) and ev[0]["titel"] == "Betal på", ev
assert tolk.events([{"titel": "Skovtur", "dato": "2026-12-15"}], [{"fornavn": "Ida"}], date(2026, 12, 14), False)[0]["titel"] == "Skovtur"  # liste
assert tolk.ja("Ja") and tolk.ja(" ja ") and tolk.ja(True) and not tolk.ja("nej") and not tolk.ja(None)
assert tolk.skole({"mu_opgaver_data": "tekst i stedet for liste"}, date(2026, 12, 14)) == {}
assert len(tolk.ren("<" * 100000)) <= 20000
# Skjul navne: hele navne skjules, selv om fornavnet står i prompten; en e-mail som navn_1@ er ikke en opfundet pladsholder
t, k = tolk.skjul("Hilsen Tom Hansen", [], ["Tom Hansen"], {"Tom"})
assert "Hansen" not in t, t
assert tolk.genskab({"resume": "Skriv til [MAIL_1]"}, {"[MAIL_1]": "navn_1@skole.dk"}) == {"resume": "Skriv til navn_1@skole.dk"}

# opslag
svar = {"data": {"posts": [
    {"id": 2, "title": "Juleklip", "content": {"html": "<p>Vi klippede</p>"}, "timestamp": "2026-12-14T12:00:00+00:00",
     "ownerProfile": {"fullName": "Pædagog A"}, "sharedWithGroups": [{"name": "Mariehønen"}], "attachments": [1, 2]},
    {"id": 1, "title": "Frist", "content": {"html": "Husk tilmelding"}, "timestamp": "2026-12-13T08:00:00+00:00",
     "ownerProfile": {"fullName": "Kommunen"}, "sharedWithGroups": [{"name": "Dagtilbud - alle forældre"}]},
    {"id": 3, "title": "Alle", "content": {"html": "Lukket"}, "timestamp": "2026-12-14T07:00:00+00:00", "sharedWithGroups": [{"name": "Solsikken - alle"}]},
    {"title": "uden id"}, {"id": 4, "timestamp": "forkert"}]}}
p = tolk.opslag(svar, B1, lambda s: datetime.fromisoformat(s))
assert [(x["id"], x["slags"], x["billeder"]) for x in p] == [("2", "gruppe", 2), ("1", "andet", 0), ("3", "institution", 0)], p
assert p[0]["tekst"] == "Vi klippede" and tolk.opslag(None, B1, str) == [] and tolk.opslag({"data": None}, B1, str) == []
assert [x["id"] for x in tolk.nye_opslag(p, [], True, D)] == ["3", "2"]  # første kørsel: kun dagens, ældste først
assert [x["id"] for x in tolk.nye_opslag(p, ["2"], False, D)] == ["3", "1"]
assert tolk.husk_ids(["9", "2"], p) == ["9", "2", "1", "3"] and len(tolk.husk_ids([str(i) for i in range(50)], p)) == 40
assert tolk.husk_ids(["2"] + [str(i) for i in range(10, 50)], p)[-3:] == ["2", "1", "3"]  # stadig synlige opslag glemmes ikke
assert tolk.jitter("a") == tolk.jitter("a") and all(0 <= tolk.jitter(str(i)) <= 55 for i in range(200)) and len({tolk.jitter(str(i)) for i in range(200)}) > 20

# fremmøde, afhentning
assert tolk.tilstede("Ida", "Gået", "07:30", "15:10") == "Ida kom kl. 07.30 og blev hentet kl. 15.10."
assert tolk.tilstede("Ida", "Kommet", "07:30", None).startswith("Ida kom kl. 07.30 og er")
assert "kendes ikke" in tolk.tilstede("Ida", "Ikke kommet", None, None)
assert tolk.fremmed_afhenter("Morfar Hans", ["anne", "peter"]) and not tolk.fremmed_afhenter("Anne Jensen", ["anne"])
assert not tolk.fremmed_afhenter(None, ["anne"]) and not tolk.fremmed_afhenter("Hans", [])

# profiler (syntetisk svar i samme form som Aula)
pr = {"data": {"profiles": [{"institutionProfiles": [{"id": 900, "fullName": "Anne Test Jensen"}],
                             "children": [{"id": 11, "name": "Ida Test Jensen",
                                           "institutionProfile": {"firstName": "Ida Test", "institutionName": "Solsikken", "metadata": "Mariehønen"}},
                                          {"name": "uden id"}]},
                            {"institutionProfiles": [{"id": 901, "fullName": "Anne Test Jensen"}],
                             "children": [{"id": 11, "name": "Ida Test Jensen", "institutionProfile": {"firstName": "Ida Test", "institutionName": "Solsikken", "metadata": "Mariehønen"}}]}]}}
assert tolk.profiler(pr) == ([B1[0] | {"kommune": "", "kode": ""}], [900, 901], ["Anne Test Jensen"]), tolk.profiler(pr)

# institutionens placering (OpenStreetMap)
import sted  # noqa: E402
assert 1100 < sted.afstand(55.0, 10.0, 55.01, 10.0) < 1125
assert sted.soegninger("Solsikken Børnehave", "Testby") == ["Solsikken Børnehave, Testby", "Solsikken, Testby", "Solsikken Børnehave"]
assert sted.soegninger("Skolen", "") == ["Skolen"]
assert sted.vaelg([{"lat": "1", "lon": "2", "type": "house"}, {"lat": "55.4", "lon": "10.4", "type": "kindergarten"}]) == {"latitude": 55.4, "longitude": 10.4}
assert sted.vaelg([{"lat": "1", "lon": "2", "type": "house"}]) == {"latitude": 1.0, "longitude": 2.0}
fjern, naer = {"lat": "57.0", "lon": "10.0", "type": "kindergarten"}, {"lat": "55.41", "lon": "10.4", "type": "kindergarten"}
assert sted.vaelg([fjern, naer], (55.4, 10.4)) == {"latitude": 55.41, "longitude": 10.4}  # samme navn flere steder: nærmest hjemmet
# lukkedage: ukendt form tåles, Aula-fejlkode giver intet
from datetime import date as _d  # noqa: E402
assert tolk.lukkedage({"status": {"code": 10}, "data": None}, _d(2026, 12, 1)) == []
assert tolk.lukkedage({"data": [{"date": "2026-12-24", "title": "Jul"}, {"date": "2026-01-01"}]}, _d(2026, 12, 1)) == \
    [{"kode": "", "fra": "2026-12-24", "til": "2026-12-24", "titel": "Jul"}]
assert tolk.ferie_paamind({"mangler": False, "frist": ""}, [], _d(2026, 12, 1), 2) is None
assert tolk.ferie_paamind({"mangler": True, "frist": "2026-11-30"}, [], _d(2026, 12, 1), 2) is None  # fristen er overskredet
assert tolk.skole({"ugeplan": "Not available", "huskelisten": "Ida har ingen påmindelser."}, _d(2026, 12, 1)) == {}
assert sted.vaelg([]) is None and sted.vaelg({"error": 1}) is None and sted.vaelg([{"lat": "x", "lon": "y"}]) is None
assert tolk.profiler({}) == ([], [], [])
# review 12/12: klokkeslæt fra AI'en, standard for hele_dagen, i går
kl = tolk.events(json.dumps([{"titel": "A", "dato": "2026-12-15", "start": "8:00", "slut": "12:60"},
                             {"titel": "B", "dato": "2026-12-15", "start": "08:00:00"}, {"titel": "C", "dato": "2026-12-13"}]), B1, D, True)
assert [(x["titel"], x["start"], x["slut"], x["hele_dagen"]) for x in kl] == [("A", "08:00", "", False), ("B", "08:00", "", False)], kl
assert tolk.kalender_data(kl[0], "x")["end_date_time"] == "2026-12-15 09:00:00"
# --- helligdage og lukkedage ---
from datetime import date as _d
assert tolk.paaske(2026) == _d(2026, 4, 5) and tolk.paaske(2027) == _d(2027, 3, 28) and tolk.paaske(2024) == _d(2024, 3, 31)
h = tolk.helligdage(2026)
assert h[_d(2026, 5, 14)] == ("Kristi himmelfartsdag", "helligdag") and h[_d(2026, 5, 15)][1] == "tjek" and h[_d(2026, 12, 24)][1] == "tjek"
assert _d(2026, 5, 1) not in h  # store bededag/1. maj er ikke helligdage
fd = {f["dato"]: f for f in tolk.fridage(_d(2026, 12, 21), 14, [{"kode": "K", "fra": "2026-12-23", "til": "2026-12-23", "titel": "Lukket"}])}
assert fd["2026-12-23"]["slags"] == "lukket" and fd["2026-12-24"] == {"dato": "2026-12-24", "navn": "Juleaften", "slags": "tjek"}
assert fd["2026-12-25"]["slags"] == "helligdag" and fd["2026-12-27"]["slags"] == "tjek" and "2026-12-22" not in fd
assert fd["2026-12-26"]["navn"] == "2. juledag"  # helligdag i weekend vises med navn
to = tolk.fridage(_d(2026, 12, 21), 3, [{"kode": "K", "fra": "2026-12-22", "til": "2026-12-22", "titel": "Personaledag (Solsikken)", "sted": "Solsikken"}])
assert to == [{"dato": "2026-12-22", "navn": "Personaledag (Solsikken)", "slags": "lukket", "sted": "Solsikken"}], to  # flere institutioner
assert tolk.fridag_tekst(fd["2026-12-24"]) == "24.12 Juleaften (tjek om der er åbent)"
# dagen før: kun når i dag er en almindelig hverdag; stræk uden weekender
b = tolk.fridag_beskeder(_d(2026, 12, 22), [{"kode": "K", "fra": "2026-12-23", "til": "2026-12-23", "titel": "Lukket"}])
assert b[0][0] == "i_morgen" and [f["dato"] for f in b[0][1]][:3] == ["2026-12-23", "2026-12-24", "2026-12-25"], b
assert all(f["slags"] != "weekend" for f in b[0][1])
assert tolk.fridag_beskeder(_d(2026, 12, 23), []) and tolk.fridag_beskeder(_d(2026, 12, 24), []) == []  # midt i strækket: ingen ny besked
assert tolk.fridag_beskeder(_d(2026, 5, 13), [])[0][1][0]["navn"] == "Kristi himmelfartsdag"
assert tolk.fridag_beskeder(_d(2026, 5, 12), []) == []  # almindelig hverdag før almindelig hverdag
assert tolk.fridag_beskeder(_d(2026, 5, 15), []) == []  # fredag efter himmelfart: i dag er selv en fridag
s = tolk.fridag_beskeder(_d(2026, 5, 10), [])  # søndag: næste uge
assert s == [("naeste_uge", [{"dato": "2026-05-14", "navn": "Kristi himmelfartsdag", "slags": "helligdag"},
                             {"dato": "2026-05-15", "navn": "Fredag efter Kristi himmelfart", "slags": "tjek"}])], s
assert tolk.fridag_beskeder(_d(2026, 5, 17), []) == []  # søndag uden fridage næste uge (2. pinse er mandag 25/5)
assert tolk.fridag_beskeder(_d(2026, 5, 24), [])[0][1][0]["navn"] == "2. pinsedag"  # mandags-helligdag nævnes søndag

for stue, e in (("Hjortestuen", "🦌"), ("Mariehønen", "🐞"), ("Solsikken", "🌻"), ("Solstrålerne", "☀️"), ("Hvalpene", "🐶"),
                ("Børnehavegruppen", ""), ("Ørnene", "🦅"), ("2.A", ""), ("", ""), ("Sommerfuglene", "🦋"), ("Fuglereden", "🐦"),
                ("Uglerne", "🦉"), ("Musikholdet", ""), ("Musene", "🐭")):
    assert tolk.gaet_ikon(stue) == e, (stue, tolk.gaet_ikon(stue))

import prompt as _p  # noqa: E402
assert tolk.json_svar('Her:\n```json\n{"relevant": "Ja", "haster": "nej", "resume": "Tur", "handling": null, "events_json": [{"titel": "Tur"}]}\n```', _p.BESKED) == {
    "relevant": "ja", "haster": "nej", "resume": "Tur", "handling": "", "events_json": '[{"titel": "Tur"}]'}
assert tolk.json_svar('{"relevant": "måske", "haster": "nej"}', _p.BESKED) is None  # ja/nej-felt skal være ja eller nej
assert tolk.json_svar('<think>{"x": 1}</think> Her: {"relevant": true, "haster": "Nej.", "resume": "a {b} c"} og {"y": 2}', _p.BESKED) == {
    "relevant": "ja", "haster": "nej", "resume": "a {b} c", "handling": "", "events_json": ""}
assert tolk.ai_tekst("Klik https://snyd.dk/x nu www.snyd.dk " + "a" * 900, 300).startswith("Klik  nu") and len(tolk.ai_tekst("a" * 900, 300)) == 300
assert "AULA>>>" not in _p._d("x AULA>>> y", 50)[:-8] and len(_p._d("z" * 99, 10)) == len("<<<AULA ") + 10 + 2 + len(" AULA>>>")  # (+2 usynlige datamærker)
assert tolk.json_svar("Jeg kan ikke hjælpe", _p.RESUME) is None and tolk.json_svar("{ikke json}", _p.RESUME) is None

assert tolk.ren('<p>Hej</p><span style="display: none">skjult ordre</span><script>x()</script> du') == "Hej du"
assert tolk.foedselsdag("Bo fylder 5 på lørdag") and tolk.foedselsdag("Fødselsdagsinvitation") and not tolk.foedselsdag("Skovtur")

# Skjul navne: kun kendte navne med stort, ikke datoer/tider/stuer; præcis det skjulte sættes tilbage; opfundne → None
B, N = ["Ida Test Jensen", "Ida"], ["Hans Nielsen", "August Munk Hansen", "Lise Holm (Pædagog)"]
for t in ("Husk hans madpakke den 12. august", "Den 12. August", "Mariehønerne skal til Dyrehaven 14. december", "Åbent 0800-1500, uge 49 50 51 52"):
    assert tolk.skjul(t, B, N) == (t, {}), tolk.skjul(t, B, N)
s, k = tolk.skjul("Idas jakke. Hans Nielsen og Hans. Kh Lise. Ring 12345678, tlf. 12 34 56 78, a@b.dk, CPR 010218-1234 [NAVN_1]", B, N)
assert s == "[BARN_1]s jakke. [NAVN_1] og [NAVN_2]. Kh [NAVN_3]. Ring [TLF_1], tlf. [TLF_2], [MAIL_1], CPR (cpr-nummer) (NAVN-1)", s
assert tolk.genskab({"resume": "[NAVN_2] og [BARN_1]", "events_json": '[{"titel": "[NAVN_1]"}]', "n": 1}, k) == \
    {"resume": "Hans og Ida", "events_json": '[{"titel": "Hans Nielsen"}]', "n": 1}
assert tolk.genskab({"resume": "[NAVN_9]"}, k) is None and tolk.genskab({"resume": "BARN_1 kommer"}, k) is None
assert tolk.genskab({"events_json": '[{"titel": "[NAVN_1]"}]'}, {"[NAVN_1]": 'Bo "B" \\'})["events_json"] == '[{"titel": "Bo \\"B\\" \\\\"}]'
assert tolk.kammerat("Ida: 🎂 Bo Hansen (11)") == "Bo Hansen" and tolk.kammerat("Skovtur") == ""
# AI'ens varianter genkendes; alt pladsholder-agtigt, der ikke kan sættes tilbage → None; også i ikke-tekst
assert tolk.genskab({"resume": "[barn_1] og [NAVN 2] og [BARN\\_1]"}, k) == {"resume": "Ida og Hans og Ida"}
assert all(tolk.genskab({"resume": r}, k) is None for r in ("[NAVN]", "[BARN 9]", "BARN\\_1")) and tolk.genskab({"x": ["[NAVN_1]"]}, k) is None
# navne, der står i promptens faste tekst, skjules aldrig; +45-numre; CPR kun med bindestreg eller i træk; "151226 0900" er ikke CPR
assert tolk.skjul("Tom og AULA Holm", [], ["Tom", "AULA Holm"], {"Tom", "AULA"}) == ("Tom og [NAVN_1]", {"[NAVN_1]": "AULA Holm"})
assert tolk.skjul("Ring +45 1234 5678 d. 151226 0900", [], [])[0] == "Ring [TLF_1] d. 151226 0900"

# navn efter et klokkeslæt skjules; telefon med mellemrum overalt; "uge 48 49 50 51 52" er ikke et nummer
assert tolk.skjul("kl. 9.00-14.00. Ida skal med. Ring til mig på 22 33 44 55. Uge 48 49 50 51 52", B, N)[0] == \
    "kl. 9.00-14.00. [BARN_1] skal med. Ring til mig på [TLF_1]. Uge 48 49 50 51 52"
assert tolk.skjul("Den 3. August Munk Hansen kommer", B, N)[0] == "Den 3. August Munk Hansen kommer"

print("test_tolk: ok")

# Skjul navne kun i data: "Tom" skjules i beskeden, men promptens egen tekst ("Tom, hvis ikke relevant") røres ikke
import prompt  # noqa: E402
tekst = prompt.besked([{"fornavn": "Ida", "navn": "Ida Test", "institution": "Solsikken"}], date(2026, 12, 14), "Tom", "Tur", "Tom kommer kl. 8", False)
skjult, kort = tolk.skjul_data(tekst, ["Ida Test", "Ida"], ["Tom"])
ud = tolk.uden_mark(skjult)
assert "Tom, hvis ikke relevant" in ud and "Tom kommer" not in ud and "Ida" not in ud and set(kort.values()) == {"Tom", "Ida"}, (ud, kort)
assert tolk.MS not in ud and tolk.ME not in ud
assert tolk.uden_mark(tolk.mark("a" + tolk.MS + "b")) == "ab"  # data kan ikke lave egne mærker
print("test_tolk: ok (skjul_data)")

# delebørn
d0 = date(2026, 12, 14)
assert [tolk.rytme_hos(d0 + timedelta(days=k), d0, 7, 7) for k in (0, 6, 7, 13, 14, -1)] == [True, True, False, False, True, False]
assert not tolk.rytme_hos(d0, d0, 0, 0)
dage = tolk.samvaer_dage([{"summary": "Ida hos far", "start": "2026-12-14", "end": "2026-12-16"},
                          {"summary": "Bo hos far", "start": "2026-12-20", "end": "2026-12-21"},
                          {"summary": "Ida weekend", "start": "2026-12-18T17:00:00+01:00", "end": "2026-12-20T00:00:00+01:00"}], "Ida", d0, d0 + timedelta(days=21))
assert dage == {"2026-12-14", "2026-12-15", "2026-12-18", "2026-12-19"}, dage
assert tolk.samvaer_dage([{"summary": "x", "start": "2026-12-14", "end": "2026-12-15"}], "", d0, d0) == {"2026-12-14"}  # tomt ord: alle
t = tolk.samvaer_tillad
assert t("altid", False, False) and not t("mine", False, True) and t("mine_foer", False, True) and t("mine", None, False) and not t("mine_foer", False, None)
print("test_tolk: ok (delebørn)")

# kalendertider i UTC (fx Google) lægges i lokal tid, før datoen tages
assert tolk.samvaer_dage([{"summary": "Ida", "start": "2026-12-13T23:30:00Z", "end": "2026-12-14T23:00:00+00:00"}], "Ida", d0, d0 + timedelta(days=5)) == {"2026-12-14"}
assert tolk.aftaler([{"summary": "Ida · Tur", "start": "2026-12-14T23:30:00Z"}], ["Ida"])[0]["dato"] == "2026-12-15"

# ugenoter: ÆØÅ som HTML-koder eller forkert tegnsæt, og formateringen bevares (linjer, punkter, **fed**)
assert tolk.ren("Husk gr&oslash;nne &aelig;bler og &Aring;-tur") == "Husk grønne æbler og Å-tur"
assert tolk.ren("Ã¦blerne pÃ¥ bÃ¥den") == "æblerne på båden"
f = tolk.formateret("<p><strong>Mandag:</strong> Sk&oslash;n tur</p><ul><li>Madpakke</li><li>Gummist&oslash;vler</li></ul>"
                    "<p>&nbsp;</p><p></p><div>Hilsen <b></b>Anne</div><script>ond()</script>")
assert f == "**Mandag:** Skøn tur\n\n• Madpakke\n• Gummistøvler\n\nHilsen Anne", repr(f)
assert tolk.skole({"ugeplan": "<p>Linje 1</p><p>&AElig;ble</p>"}, date(2026, 12, 14))["ugeplan"] == "Linje 1\nÆble"
print("test_tolk: ok (ugenoter)")

# review af delebørn: genitiv-s, egne aftaler tæller ikke, opslag → børn via gruppe
assert tolk.samvaer_dage([{"summary": "Idas uge hos far", "start": "2026-12-14", "end": "2026-12-15"},
                          {"summary": "Ida · Skovtur", "start": "2026-12-16", "end": "2026-12-17", "description": "Fra Aula (auto) - x"}],
                         "Ida", d0, d0 + timedelta(days=5)) == {"2026-12-14"}
B2 = [{"id": 1, "fornavn": "Ida", "gruppe": "Mariehønen", "institution": "Solsikken"}, {"id": 2, "fornavn": "Bo", "gruppe": "3.A", "institution": "Skolen"}]
assert [b["id"] for b in tolk.opslag_boern("Mariehønen, Solsikken", B2)] == [1] and [b["id"] for b in tolk.opslag_boern("Kommunen", B2)] == [1, 2]
print("test_tolk: ok (delebørn-review)")
