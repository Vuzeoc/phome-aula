# ForældreIntra (eksperimentel) mod en falsk skole: klienten, opsætningen og beskedflowet. Kun opdigtede data, intet netværk.
# Siderne efterligner det, andre åbne projekter beskriver – ikke en rigtig skole. Kør: H tests/test_intra.py
import asyncio, html, json, pathlib, shutil, sys, tempfile, types
if sys.platform == "win32":
    for m in ("fcntl", "resource"):
        mod = types.ModuleType(m); mod.__getattr__ = lambda n: (lambda *a, **k: (0, 0)); sys.modules[m] = mod
from datetime import datetime
from urllib.parse import parse_qs, urlparse
import homeassistant.util.dt as dtu
from homeassistant import bootstrap, config_entries, core, loader
from homeassistant.core import SupportsResponse
from homeassistant.helpers import issue_registry as ir

REPO = pathlib.Path(__file__).parent.parent
TZ = dtu.get_time_zone("Europe/Copenhagen")
dtu.now = lambda time_zone=None: datetime(2026, 12, 14, 9, 0, tzinfo=TZ)
SKOLE = "testskole.m.skoleintra.dk"
B = f"https://{SKOLE}"
LOGIN = ('<form action="/Account/IdpLogin" method="post"><input type="hidden" name="__RequestVerificationToken" value="tok">'
         '<input type="radio" name="RoleType" value="Parent"><input type="radio" name="RoleType" value="Student">'
         '<input name="UserName"><input type="password" name="Password"><button type="submit">Log ind</button></form>')


class Skole:
    """Falsk ForældreIntra: login-formular → SAML-formular → barnets forside, indbakke (JSON i attribut) og beskeder (JSON)."""

    def __init__(self):
        self.kode, self.inde, self.kontakt, self.ond, self.maerkelig = "hemmelig", False, False, False, False
        self.omdiriger, self.ond307 = False, False
        self.bo = [{"LatestMessageId": 601, "ThreadId": "t-9", "Subject": "Bos gamle", "ProfileImageViewModel": {"Name": "Lærer C"}}]  # Bos egen indbakke
        self.samtaler = [{"LatestMessageId": 501, "ThreadId": "t-1", "Subject": "Gammel", "IsUnread": False, "ProfileImageViewModel": {"Name": "Lærer A"}}]
        self.beskeder = {"501": {"Id": 501, "Subject": "Gammel", "SenderName": "Lærer A", "BaseText": "Fra i sommer", "SentReceivedDateText": "1. aug. 2026 08:00"}}
        self.kald: list = []

    def svar(self, metode, url, data):
        p = urlparse(url)
        self.kald.append((metode, p.hostname, p.path))
        if metode == "GET" and p.path == "/Account/IdpLogin" and self.omdiriger and "x=1" not in p.query:
            return 302, url, "", {"Location": "/Account/IdpLogin?x=1"}  # omdirigering på skolens egen adresse følges
        if metode == "POST" and p.path == "/Account/IdpLogin" and self.ond307:
            return 307, url, "", {"Location": "https://ond.example/stjael"}  # ville sende adgangskoden videre
        if metode == "POST" and p.path == "/Account/IdpLogin":
            if self.maerkelig:  # ukendt side efter adgangskoden (fx ny login-side hos skolen)
                return 200, f"{B}/noget/nyt", "<html>Velkommen til den nye side</html>"
            if data.get("UserName") == "anne" and data.get("Password") == self.kode and data.get("__RequestVerificationToken") == "tok" \
                    and data.get("RoleType") == "Parent":
                return 200, f"{B}/sso/complete", '<form action="/sso/assertionconsumerservice" method="post"><input type="hidden" name="SAMLResponse" value="x"></form>'
            return 200, f"{B}/Account/IdpLogin", LOGIN
        if metode == "POST" and p.path == "/sso/assertionconsumerservice":
            if self.kontakt:
                return 200, f"{B}/parent/123/Ida/ConfirmContacts", '<form method="post"><input name="Email" value="a@b"><button>Bekræft</button></form>'
            self.inde = True
            return 200, f"{B}/parent/123/Ida/Index", ('<div id="sk-personal-menu-container"><a href="/parent/123/Ida/Index">Ida Test</a>'
                                                      '<a href="/parent/124/Bo/Index">Bo Test</a><a href="/parent/123/Ida/settings/Index">Indstillinger</a>'
                                                      '<a href="https://andet.m.skoleintra.dk/parent/9/X/Index">Fremmed</a></div>')
        if p.path == "/Account/IdpLogin":
            return 200, url, LOGIN.replace('action="/Account/IdpLogin"', 'action="https://ond.example/stjael"') if self.ond else LOGIN
        if not self.inde:
            return 200, f"{B}/Account/IdpLogin", LOGIN  # udløbet session: login-formularen
        if p.path.endswith("/messages/conversations"):
            liste = self.bo if p.path.startswith("/parent/124/") else self.samtaler
            attr = html.escape(json.dumps({"Conversations": liste}))  # attributnavnet som pyskoleintra beskriver det
            return 200, url, f'<div data-clientlogic-settings-messageconversationswitharchivefunctionality="{attr}"></div>'
        if p.path.endswith("/loadmessagesforselectedconversation"):
            b = self.beskeder[parse_qs(p.query)["takeFromRootMessageId"][0]]
            return 200, url, b if isinstance(b, str) else json.dumps(b if isinstance(b, list) or "Messages" in b else [b])
        return 404, url, "ikke fundet"


SK = Skole()


class _Svar:
    def __init__(self, status, url, tekst, headers=None):
        self.status, self.url, self._t, self.headers = status, url, tekst, headers or {}

    async def text(self):
        return self._t

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class FalskSession:
    """Som en rigtig server: lander svaret et andet sted, kommer det som 303 + Location, og indholdet ved den næste GET."""

    def __init__(self):
        self.venter: dict = {}

    def _svar(self, url, svar):
        status, landet, tekst, *h = svar
        if status == 200 and landet != url:
            self.venter[landet] = tekst
            return _Svar(303, url, "", {"Location": landet})
        return _Svar(status, url, tekst, *h)

    def get(self, url, allow_redirects=True):
        assert allow_redirects is False  # klienten følger selv omdirigeringer (med værtstjek)
        if url in self.venter:
            return _Svar(200, url, self.venter.pop(url))
        return self._svar(url, SK.svar("GET", url, {}))

    def post(self, url, data, allow_redirects=True):
        assert allow_redirects is False
        if urlparse(url).hostname != SKOLE:
            raise AssertionError(f"POST til fremmed adresse: {url}")
        return self._svar(url, SK.svar("POST", url, dict(data)))


KALD = {"ai": [], "notify": []}
AI = {"svar": {"relevant": "ja", "haster": "nej", "resume": "Ida skal have madpakke med fredag.", "handling": "", "events_json": "[]"}}



def panel(hass):
    """Panelets data, som websocket-kommandoen phome_aula/data giver dem."""
    return sys.modules["custom_components.phome_aula.sensor"].panel_data(hass.config_entries.async_entries("phome_aula")[0].runtime_data)

async def falsk_ai(call):
    KALD["ai"].append(call.data)
    return {"data": AI["svar"]}


async def ny_hass():
    cfg = pathlib.Path(tempfile.mkdtemp())
    shutil.copytree(REPO / "custom_components", cfg / "custom_components")
    hass = core.HomeAssistant(str(cfg))
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    loader.async_setup(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    await hass.config.async_set_time_zone("Europe/Copenhagen")
    hass.config.language, hass.config.skip_pip = "da", True
    hass.set_state(core.CoreState.running)
    hass.services.async_register("ai_task", "generate_data", falsk_ai, supports_response=SupportsResponse.ONLY)
    for t in ("mobile_app_a",):
        hass.services.async_register("notify", t, lambda c, t=t: KALD["notify"].append((c.data["title"], c.data["message"])))
    return hass


async def klient_test(intra):
    k = intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig")
    boern = await k.login()
    assert [(b["id"], b["navn"], b["fornavn"], b["sti"], b["kilde"]) for b in boern] == [
        ("fi_123_Ida", "Ida Test", "Ida", "/parent/123/Ida", "intra"), ("fi_124_Bo", "Bo Test", "Bo", "/parent/124/Bo", "intra")], boern  # ikke fremmed skole
    assert [m for m, *_ in SK.kald].count("POST") == 2 and all(h == SKOLE for _, h, _ in SK.kald)  # kun login + SAML, kun skolens adresse
    liste = await k.samtaler("/parent/123/Ida")
    assert liste == [{"id": 501, "traad": "t-1", "emne": "Gammel", "afsender": "Lærer A"}], liste
    assert await k.beskeder("/parent/123/Ida", liste[0], 0) == [{"id": 501, "afsender": "Lærer A", "emne": "Gammel", "tekst": "Fra i sommer"}]
    assert await k.beskeder("/parent/123/Ida", liste[0], 501) == []  # intet over mærket
    sos = intra.boern('<a href="/parent/77/Ida/Index">Ida</a><a href="/parent/77/Anne-Sofie/Index">Anne-Sofie</a>', f"{B}/x", SKOLE)
    assert [(b["id"], b["navn"]) for b in sos] == [("fi_77_Ida", "Ida"), ("fi_77_AnneSofie", "Anne-Sofie")], sos  # søskende med samme nr.
    SK.inde = False  # udløbet session: nyt login af sig selv
    assert len(await k.samtaler("/parent/123/Ida")) == 1 and SK.inde
    assert intra.vaert("TestSkole") == SKOLE and intra.vaert(f"https://{SKOLE}/parent/1") == SKOLE
    assert intra.vaert("evil.com") is None and intra.vaert("x.m.skoleintra.dk.evil.com") is None and intra.vaert("") is None
    for kode, fejl in (("forkert", intra.LoginFejl),):
        try:
            await intra.Klient(FalskSession(), SKOLE, "anne", kode).login()
            raise AssertionError("skulle afvises")
        except fejl:
            pass
    SK.inde, SK.kontakt = False, True
    try:
        await intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig").login()
        raise AssertionError("kontaktbekræftelse skulle stoppe")
    except intra.KontaktFejl:
        pass
    assert not any(p.lower().endswith("confirmcontacts") for m, _, p in SK.kald if m == "POST")  # udfyldes aldrig af os
    SK.kontakt, SK.ond, SK.inde = False, True, False
    try:
        await intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig").login()
        raise AssertionError("fremmed formular-adresse skulle afvises")
    except intra.IntraFejl as e:
        assert type(e) is intra.IntraFejl and "ukendt adresse" in str(e)
    SK.ond, SK.omdiriger = False, True
    assert len(await intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig").login()) == 2  # egen omdirigering følges
    SK.omdiriger, SK.ond307, SK.inde = False, True, False
    try:
        await intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig").login()
        raise AssertionError("307 med adgangskoden skulle afvises")
    except intra.IntraFejl as e:
        assert "omdirigering" in str(e)
    assert not any(h != SKOLE for _, h, _ in SK.kald)
    SK.ond307 = False
    k = intra.Klient(FalskSession(), SKOLE, "anne", "hemmelig")
    k.kode_sendt = intra.MAKS_KODE
    try:
        await k.login()
        raise AssertionError("for mange forsøg skulle stoppe før adgangskoden sendes")
    except intra.LoginFejl:
        pass
    assert intra.samtaler("<html>ingen indbakke</html>") is None


async def main():
    sys.path.insert(0, str(REPO))
    hass = await ny_hass()
    intra = sys.modules.get("custom_components.phome_aula.intra")
    # opsætningen indlæser modulet; klienten får den falske skole i stedet for netværket
    r = await hass.config_entries.flow.async_init("phome_aula", context={"source": "user"})
    intra = sys.modules["custom_components.phome_aula.intra"]
    _ægte = intra.Klient.__init__
    intra.Klient.__init__ = lambda self, session, *a: _ægte(self, FalskSession(), *a)
    class Lukbar:  # den minimale test-HA har ikke netværksdelen, som HA's egne sessioner bruger
        lukket = 0

        def detach(self):
            Lukbar.lukket += 1
    for m in ("config_flow", "koordinator"):
        sys.modules[f"custom_components.phome_aula.{m}"].async_create_clientsession = lambda hass, **kw: Lukbar()
    await klient_test(intra)

    # --- opsætning: kun ForældreIntra (Aula er ikke installeret) ---
    assert r["step_id"] == "user" and r["data_schema"]({})["kilder"] == ["intra"], r  # Aula mangler: ForældreIntra foreslås
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"kilder": ["intra"]})
    assert r["step_id"] == "intra", r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"skole": "ond.example", "brugernavn": "anne", "adgangskode": "x"})
    assert r["errors"] == {"base": "intra_adresse"}, r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne", "adgangskode": "forkert"})
    assert r["errors"] == {"base": "intra_login"}, r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne", "adgangskode": "hemmelig"})
    assert r["step_id"] == "valg" and r["description_placeholders"]["boern"] == "Ida Test, Bo Test", r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "boern": ["fi_123_Ida"], "notify": ["notify.mobile_app_a"], "ai_task": "ai_task.test", "ignorer": "Anne Forælder",
        "funktioner": ["beskeder", "afhentning", "opslag", "resume"], "skygge": False})
    assert r["type"] == "create_entry", r  # afhentningsvagt valgt, men ingen Aula-børn: intet kort-trin
    assert Lukbar.lukket == 2  # opsætningens to prøve-logins frigiver deres session (forkert adresse kontaktes slet ikke)
    entry = hass.config_entries.async_entries("phome_aula")[0]
    assert entry.options["kilder"] == ["intra"] and entry.options["intra"] == {"skole": SKOLE, "brugernavn": "anne", "adgangskode": "hemmelig"}
    assert [b["id"] for b in entry.options["boern"]] == ["fi_123_Ida"]
    await hass.async_block_till_done()
    a = entry.runtime_data
    assert a.intra and a.boern == [] and [b["fornavn"] for b in a.intra_boern] == ["Ida"]
    assert not a.har("opslag") and not a.har("resume") and not a.har("afhentning") and a.har("beskeder")  # Aula-funktioner kræver Aula

    # --- første kørsel: det, der står, er gammelt; derefter behandles nye beskeder ---
    r = await a.hent_intra()
    assert r["foerste_koersel"] and not KALD["ai"] and not KALD["notify"] and a.t["fi"] == {f"{SKOLE}:anne:fi_123_Ida": 501}, r
    SK.samtaler.insert(0, {"LatestMessageId": 502, "ThreadId": "t-2", "Subject": "Madpakke", "ProfileImageViewModel": {"Name": "Lærer B"}})
    SK.beskeder["502"] = {"Id": 502, "Subject": "Madpakke", "SenderName": "Lærer B", "BaseText": "<p>Husk madpakke til Ida fredag</p>"}
    SK.samtaler.insert(0, {"LatestMessageId": 503, "ThreadId": "t-3", "Subject": "Tak", "ProfileImageViewModel": {"Name": "Anne Forælder"}})
    SK.beskeder["503"] = {"Id": 503, "Subject": "Tak", "SenderName": "Anne Forælder", "BaseText": "Tak for i dag"}
    SK.samtaler.insert(0, {"LatestMessageId": 504, "ThreadId": "t-4", "Subject": "Udflugt", "ProfileImageViewModel": {"Name": "Lærer D"}})
    SK.beskeder["504"] = {"Messages": [{"Id": 504, "Subject": "Udflugt", "SenderName": "Lærer D", "BaseText": "Udflugt til skoven"}]}  # indpakket
    SK.samtaler.insert(0, {"LatestMessageId": 505, "ThreadId": "t-5", "Subject": "Billeder", "ProfileImageViewModel": {"Name": "Lærer E"}})
    SK.beskeder["505"] = "<html>en side i stedet for JSON</html>"  # ukendt format: kort besked i stedet for ingenting
    SK.samtaler.insert(0, {"LatestMessageId": 508, "ThreadId": "t-6", "Subject": "Svar", "ProfileImageViewModel": {"Name": "Anne Forælder"}})
    SK.beskeder["508"] = [{"Id": 400, "Subject": "Svar", "SenderName": "Lærer F", "BaseText": "gammel i tråden"},  # under mærket
                          {"Id": 506, "Subject": "Svar", "SenderName": "Lærer F", "BaseText": "Skolefoto onsdag"},
                          {"Id": 507, "Subject": "Svar", "SenderName": "Lærer F", "BaseText": "Husk pænt tøj"},
                          {"Id": 508, "Subject": "Svar", "SenderName": "Anne Forælder", "BaseText": "Tak", "IsOutbox": True}]  # egen sendt
    assert (await a.hent_intra(proev=True))["nye"] == ["Madpakke", "Tak", "Udflugt", "Billeder", "Svar"] and not KALD["ai"]  # prøve ændrer intet
    posts = [m for m, *_ in SK.kald].count("POST")
    r = await a.hent_intra()
    tekster = [c["instructions"] for c in KALD["ai"]]
    assert len(tekster) == 4 and "Husk madpakke" in tekster[0] and "Udflugt til skoven" in tekster[1], tekster  # ældste først, "Tak" ignoreret
    assert "Skolefoto onsdag" in tekster[2] and "Husk pænt tøj" in tekster[3] and not any("gammel i tråden" in t for t in tekster)
    assert [n[0] for n in KALD["notify"]] == ["ForældreIntra · Lærer B", "ForældreIntra · Lærer D", "ForældreIntra · Lærer E",
                                              "ForældreIntra · Lærer F", "ForældreIntra · Lærer F"], KALD["notify"]
    assert KALD["notify"][2][1] == "Billeder – åbn ForældreIntra for at læse den."  # ukendt format: kort besked
    assert a.t["fi"][f"{SKOLE}:anne:fi_123_Ida"] == 508
    assert [m for m, *_ in SK.kald].count("POST") == posts  # samme session: intet nyt login
    await a.hent_intra()
    assert len(KALD["ai"]) == 4  # ingen gentagelse
    SK.samtaler.append({"LatestMessageId": 300, "ThreadId": "t-0", "Subject": "Arkiv-gammel", "ProfileImageViewModel": {"Name": "Lærer A"}})
    await a.hent_intra()
    assert len(KALD["ai"]) == 4  # ældre samtale, der rykker ind i listen, er ikke ny

    # --- ukendt side efter adgangskoden: højst 3 forsøg, så stoppes der som ved afvisning ---
    SK.inde, SK.maerkelig = False, True
    posts = [m for m, *_ in SK.kald].count("POST")
    for _ in range(3):
        assert (await a.hent_intra())["fejl"] == "intra_forbindelse"
    assert (await a.hent_intra())["fejl"] == "intra_login" and ir.async_get(hass).async_get_issue("phome_aula", "intra_login")
    assert [m for m, *_ in SK.kald].count("POST") == posts + 3  # adgangskoden højst 3 gange
    n = len(SK.kald)
    assert (await a.hent_intra())["fejl"] == "intra_login" and len(SK.kald) == n

    # --- stoppet overlever en genstart (genindlæsning) – og ophæves, når Indstillinger logger ind igen uden ændringer ---
    assert await hass.config_entries.async_reload(entry.entry_id)
    a = entry.runtime_data
    assert a.intra_fejl == "intra_login" and (await a.hent_intra())["fejl"] == "intra_login" and len(SK.kald) == n
    SK.maerkelig = False
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"kilder": ["intra"]})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne"})  # tomt felt, men stop: prøv
    assert r["step_id"] == "valg" and not a.intra_fejl and not ir.async_get(hass).async_get_issue("phome_aula", "intra_login"), r
    assert "fi_stop" not in a.t
    hass.config_entries.options.async_abort(r["flow_id"])
    assert "fejl" not in await a.hent_intra()

    # --- afvist adgangskode: reparation, én besked, og der prøves ikke igen ---
    SK.inde, SK.kode = False, "ny-kode"
    KALD["notify"].clear()
    assert (await a.hent_intra())["fejl"] == "intra_login"
    assert ir.async_get(hass).async_get_issue("phome_aula", "intra_login") is not None
    n = len(SK.kald)
    assert (await a.hent_intra())["fejl"] == "intra_login" and len(SK.kald) == n and len(KALD["notify"]) == 1  # intet nyt forsøg

    # --- diagnostik: aldrig adresse, brugernavn, adgangskode, navne eller tekst ---
    diag = await (await (await loader.async_get_integration(hass, "phome_aula")).async_get_platform("diagnostics")) \
        .async_get_config_entry_diagnostics(hass, entry)
    tekst = json.dumps(diag, ensure_ascii=False)
    assert diag["kilder"] == ["intra"] and diag["foraeldreintra"]["fejl"] == "intra_login", diag
    for privat in ("testskole", "anne", "hemmelig", "Ida", "Lærer", "madpakke", "/parent"):
        assert privat.lower() not in tekst.lower(), (privat, tekst)

    # --- Indstillinger: ny adgangskode (tomt felt ville beholde den gamle) → genindlæst, reparationen væk ---
    SK.inde = False
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"kilder": ["intra"]})
    assert r["step_id"] == "intra", r
    r2 = await hass.config_entries.options.async_configure(r["flow_id"], {"skole": "anden", "brugernavn": "anne"})
    assert r2["errors"] == {"base": "intra_kode_kraeves"}, r2  # den gemte kode sendes aldrig til en anden skole
    r2 = await hass.config_entries.options.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne"})
    assert r2["errors"] == {"base": "intra_login"}, r2  # tomt felt + stop: den gemte (nu forkerte) kode prøves
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne", "adgangskode": "ny-kode"})
    assert r["step_id"] == "valg", r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"boern": ["fi_123_Ida", "fi_124_Bo"], "notify": ["notify.mobile_app_a"],
                                                                         "ai_task": "ai_task.test", "funktioner": ["beskeder"], "skygge": False})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"Ida Test": "🦊", "Bo Test": ""})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {})  # delebørn: ingen
    assert r["type"] == "create_entry", r
    await hass.async_block_till_done()
    a = entry.runtime_data
    assert entry.options["intra"]["adgangskode"] == "ny-kode" and len(a.intra_boern) == 2
    n = len(KALD["ai"])
    await a.hent_intra()
    assert not ir.async_get(hass).async_get_issue("phome_aula", "intra_login") and not a.intra_fejl
    assert len(KALD["ai"]) == n, KALD["ai"][n:]  # nyt barn med egen indbakke: det, der står, er gammelt
    SK.bo.insert(0, {"LatestMessageId": 602, "ThreadId": "t-10", "Subject": "Bos nye", "ProfileImageViewModel": {"Name": "Lærer C"}})
    SK.beskeder["602"] = {"Id": 602, "Subject": "Bos nye", "SenderName": "Lærer C", "BaseText": "Bo skal have gummistøvler"}
    await a.hent_intra()
    assert len(KALD["ai"]) == n + 1 and "gummistøvler" in KALD["ai"][-1]["instructions"]
    r = await hass.config_entries.options.async_init(entry.entry_id)  # Aula tilføjes, men Aula-integrationen findes ikke: afbryd pænt
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"kilder": ["aula", "intra"]})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne"})  # uændret: intet login
    assert r["type"] == "abort" and r["reason"] == "aula_mangler", r
    st = panel(hass)["boern"]
    assert [(b["fornavn"], b["status"], b["ikon"]) for b in st] == [("Ida", "n/a", "🦊"), ("Bo", "n/a", "")], st  # panelet: ingen komme/gå
    await hass.async_stop()

    # --- begge systemer: Aula + ForældreIntra gennem hele opsætningen ---
    hass = await ny_hass()
    api = []

    async def falsk_api(call):
        api.append(call.data["uri"])
        if "getProfilesByLogin" in call.data["uri"]:
            return {"data": {"profiles": [{"institutionProfiles": [{"id": 900, "fullName": "Anne Test"}], "children": [{"id": 11, "name": "Ida Aula",
                    "institutionProfile": {"firstName": "Ida", "institutionName": "Solsikken", "metadata": "Mariehønen", "institutionCode": "T9"}}]}]}}
        return {"data": {"posts": []}}
    hass.services.async_register("aula", "api_call", falsk_api, supports_response=SupportsResponse.ONLY)
    SK.inde = False
    r = await hass.config_entries.flow.async_init("phome_aula", context={"source": "user"})
    assert r["data_schema"]({})["kilder"] == ["aula"], r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"kilder": ["intra", "aula"]})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"skole": "testskole", "brugernavn": "anne", "adgangskode": "ny-kode"})
    assert r["step_id"] == "valg" and r["description_placeholders"]["boern"] == "Ida Aula, Ida Test, Bo Test", r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"boern": ["11", "fi_124_Bo"], "ai_task": "ai_task.test",
                                                                      "funktioner": ["beskeder", "opslag"], "skygge": True})
    assert r["type"] == "create_entry", r
    entry = hass.config_entries.async_entries("phome_aula")[0]
    a = entry.runtime_data
    assert entry.options["kilder"] == ["aula", "intra"] and entry.data == {"voksne": [900]}
    assert [b["id"] for b in a.boern] == [11] and [b["id"] for b in a.intra_boern] == ["fi_124_Bo"] and a.har("opslag") and a.intra
    await a.hent_opslag()
    assert (await a.hent_intra())["foerste_koersel"]
    assert any("getAllPosts" in u for u in api) and not any("fi_" in u or "124" in u for u in api), api  # ForældreIntra-børn aldrig i Aula-kald
    assert [b["fornavn"] for b in panel(hass)["boern"]] == ["Ida", "Bo"]  # Aula først
    r = await hass.config_entries.options.async_init(entry.entry_id)  # ForældreIntra fravælges: forvalget har kun børn, der kan vælges
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"kilder": ["aula"]})
    assert r["step_id"] == "valg" and r["data_schema"]({})["boern"] == ["11"], r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"boern": ["11"], "funktioner": ["beskeder"], "skygge": True})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"Ida Aula": ""})
    if r["type"] == "form":
        r = await hass.config_entries.options.async_configure(r["flow_id"], {})
    assert r["type"] == "create_entry" and entry.options["kilder"] == ["aula"] and "intra" not in entry.options and entry.options["voksne"] == [900], r
    await hass.async_block_till_done()
    assert entry.runtime_data.intra is None
    await hass.async_stop()
    print("test_intra: ok")


asyncio.run(main())
