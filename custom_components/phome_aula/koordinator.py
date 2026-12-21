"""Kernen: lytter på Aula-integrationen, lader AI'en læse beskeder/opslag, skriver aftaler, sender beskeder og samler panelets data."""
from __future__ import annotations

import asyncio
import logging

import voluptuous as vol
from datetime import datetime, timedelta
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

import aiohttp

from . import filer as filer_, intra, media_source, prompt, sted, tolk
from .const import (
    AULA, AULA_FUNKTIONER, BESKED_SENSOR, CONF_INTRA, CONF_KILDER, CONF_AFHENTERE, CONF_AI, CONF_BOERN, CONF_FUNKTIONER, CONF_IGNORER, CONF_IKONER, CONF_KALENDER, CONF_NOTIFY, CONF_PERSONER,
    CONF_RESUME_TID, CONF_SAMVAER, CONF_SKJUL, CONF_KORTE, CONF_PDF, CONF_BILLEDER, CONF_SKYGGE, CONF_STEDER, CONF_VOKSNE, DOMAIN, FERIE_VARSEL_DAGE, GAAET, OPSLAG_FRA, OPSLAG_TIL, RESUME_SENEST,
    FERIE_TIMER, FRIDAG_KL, RESUME_SLUT, STANDARD_FUNKTIONER, STANDARD_RESUME_TID, UGE_OVERBLIK, VED_MINUTTER,
)

INTRA_ISSUES = ("intra_login", "intra_forbindelse")
INTRA_STOP = ("intra_login", "intra_kontakt")
PLADS_FEJL = "AI'en ændrede pladsholderne for navne"  # så får også et opslag en kort besked i stedet for at forsvinde
_LOGGER = logging.getLogger(__name__)
AI_TID = 120
TRAADE = "?method=messaging.getThreads&sortOn=date&orderDirection=desc&page=0"
TRAAD = "?method=messaging.getMessagesForThread&threadId={}&page=0"
TRAAD_DAGE, TRAAD_MAKS = 3, 8  # ældre beskeder behandles ikke (fx HA slukket i ferien); flere tråde end det: resten næste gang


def date_dk(iso: str) -> str:
    """'2026-12-21' → '21.12'."""
    return f"{iso[8:10]}.{iso[5:7]}" if len(iso) >= 10 else iso



def styrer(hass: HomeAssistant, agent: str) -> bool:
    """Må samtaleagenten styre Home Assistant (CONTROL)? Så kan en besked i princippet narre den til at gøre noget i huset."""
    s = hass.states.get(agent)
    return bool(s and int(s.attributes.get("supported_features") or 0) & 1)

class Aula:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict] = Store(hass, 1, f"{DOMAIN}.tilstand")
        tolk.LOKAL_TZ = dt_util.get_default_time_zone()  # kalendertider i UTC → lokale datoer
        self.t: dict[str, Any] = {}
        self.v: dict[str, Any] = {"aftaler": [], "samtaler": [], "opslag": [], "tider": {}, "ferie": [], "lukket": [], "samvaer": {}}  # panelets data (genberegnes)
        self.lyttere: list[Callable[[], None]] = []
        self._laas = asyncio.Lock()  # én besked ad gangen
        self._opslag_laas = asyncio.Lock()
        self._traad_laas = asyncio.Lock()
        self._traad_ny = False
        self._resume_laas = asyncio.Lock()
        self._uge_laas = asyncio.Lock()
        self._synk_laas = asyncio.Lock()
        self._opslag_forsoeg: dict[str, int] = {}
        self._boern_lytter = False
        self.stoppet = False
        self.version = 0  # tælles op ved hver ændring af panelets data
        self._resume_fejl: tuple = (None, 0)  # (dato, mislykkede resumé-forsøg)  # sat ved unload: en kørsel, der stadig er i gang, må ikke sende eller gemme mere
        self.ai_fejl = ""
        self._kam: tuple = (None, [])  # (dato, klassekammeraters navne fra fødselsdagskalenderen)
        self._intra_laas = asyncio.Lock()
        self.intra: intra.Klient | None = None
        self._fejl_i_traek = 0
        self.intra_fejl = ""  # kode fra intra.IntraFejl; login/kontakt-fejl stopper hentningen (gemt – også efter genstart) til login virker igen

    # ---------- opsætning ----------
    @property
    def o(self) -> dict:
        return self.entry.data | self.entry.options

    @property
    def alle_boern(self) -> list[dict]:
        return self.o[CONF_BOERN]

    @property
    def boern(self) -> list[dict]:
        """Aula-børnene (alt, der kalder Aula, bruger kun dem)."""
        return [b for b in self.alle_boern if b.get("kilde") != "intra"]

    @property
    def intra_boern(self) -> list[dict]:
        return [b for b in self.alle_boern if b.get("kilde") == "intra"]

    @property
    def aula(self) -> bool:
        return "aula" in self.o.get(CONF_KILDER, ["aula"])

    @property
    def skygge(self) -> bool:
        return bool(self.o.get(CONF_SKYGGE, True))

    @property
    def ai(self) -> str | None:
        return self.o.get(CONF_AI) or None

    @property
    def skjul_navne(self) -> bool:
        return bool(self.o.get(CONF_SKJUL, False))

    @property
    def korte(self) -> bool:
        return bool(self.o.get(CONF_KORTE, True))

    @property
    def laes_pdf(self) -> bool:
        return bool(self.o.get(CONF_PDF, False))

    @property
    def ai_kan_se(self) -> bool:
        """Kan AI'en tage imod billeder (AITaskEntityFeature.SUPPORT_ATTACHMENTS)? Samtaleagenter kan ikke."""
        s = self.hass.states.get(self.ai or "")
        return bool(s and s.domain == "ai_task" and int(s.attributes.get("supported_features") or 0) & 2)

    @property
    def laes_billeder(self) -> bool:
        """Navne inde i et billede kan ikke skjules: er Skjul navne slået til, sendes billeder aldrig."""
        return bool(self.o.get(CONF_BILLEDER, False)) and not self.skjul_navne

    # ---------- delebørn ----------
    @property
    def samvaer(self) -> dict:
        return self.o.get(CONF_SAMVAER) or {}

    def hos_mig(self, barn_id: object, dag) -> bool | None:
        """Er barnet hos mig den dag? True for børn, der ikke er delebørn. None = ukendt (fx kalenderen ikke læst endnu)."""
        c = (self.samvaer.get("boern") or {}).get(str(barn_id))
        if not c:
            return True
        if c.get("kilde") == "rytme":
            try:
                return tolk.rytme_hos(dag, datetime.fromisoformat(str(c.get("start"))).date(), int(c.get("hos") or 0), int(c.get("vaek") or 0))
            except ValueError:
                return None
        if c.get("kilde") == "entitet":  # en kontakt kender kun i dag
            s = self.hass.states.get(c.get("entitet") or "")
            if dag != dt_util.now().date() or not s or s.state not in ("on", "off"):
                return None
            return s.state == "on"
        k = self.v["samvaer"].get(str(barn_id))  # kalender: (læst, fra, til, dage) fra _samvaer_kalendere
        if not k or dt_util.now() - k[0] > timedelta(hours=6) or not k[1] <= dag.isoformat() <= k[2]:
            return None  # ikke læst, for gammel eller uden for vinduet: ukendt (= tilladt)
        return dag.isoformat() in k[3]

    def tillad(self, funktion: str, boern: list[dict] | None = None, dag=None) -> bool:
        """Må funktionen bruges for (mindst ét af) børnene den dag? Børn, der ikke er delebørn, er altid med."""
        valg = (self.samvaer.get("funktioner") or {}).get(funktion, "altid")
        if valg == "mine_foer" and funktion in ("afhentning", "fremmoede"):  # dagen før henter den anden forælder: ingen falske alarmer
            valg = "mine"
        dag = dag or dt_util.now().date()
        boern = self.alle_boern if boern is None else boern
        return not boern or any(tolk.samvaer_tillad(valg, self.hos_mig(b["id"], dag), self.hos_mig(b["id"], dag + timedelta(days=1))) for b in boern)

    async def _samvaer_kalendere(self) -> None:
        """Samværskalendrene – højst hver time (ét kald pr. kalender). Kunne de ikke læses, bliver dagene ukendte efter 6 timer."""
        nu = dt_util.now()
        boern = {i: c for i, c in (self.samvaer.get("boern") or {}).items() if c.get("kilde") == "kalender" and c.get("kalender")}
        if not boern or all((k := self.v["samvaer"].get(i)) and nu - k[0] < timedelta(minutes=55) for i in boern):
            return
        i_dag, til = nu.date(), nu.date() + timedelta(days=21)
        evs = await self._events(sorted({c["kalender"] for c in boern.values()}), 22)
        for i, c in boern.items():
            if c["kalender"] in evs:  # kunne ikke læses: behold de kendte dage (til de er for gamle)
                self.v["samvaer"][i] = (nu, i_dag.isoformat(), til.isoformat(),
                                        tolk.samvaer_dage(evs[c["kalender"]], str(c.get("ord") or ""), i_dag, til))

    def har(self, funktion: str) -> bool:
        """Er funktionen slået til (opsætningens 'Funktioner')? Aulas egne funktioner kun, når Aula er valgt."""
        return funktion in self.o.get(CONF_FUNKTIONER, STANDARD_FUNKTIONER) and (self.aula or funktion not in AULA_FUNKTIONER)

    @property
    def uden_foedselsdage(self) -> bool:
        return not self.har("foedselsdage")

    async def start(self) -> None:
        gemt = await self._store.async_load()
        self.t = {"fp": "", "fps": [], "set_ids": [], "foerste": True, "resume_dato": "", "resume": {}, "beskeder": [], "ved": {},
                  "ferie_mindet": {}, "uge_dato": "", "uge": {}, "fi": {}, "traad_fra": "", "traade": {}} | (gemt or {})
        if (s := self.t.pop("seneste", None)) and not self.t["beskeder"]:  # (til og med 0.1.5: kun den seneste besked)
            self.t["beskeder"] = [{"id": "", "kilde": "Aula", "tekst": ""} | s]
        if self.t["fp"] and self.t["fp"] not in self.t["fps"]:  # (fra 0.1.4: kun ét fingeraftryk)
            self.t["fps"].append(self.t["fp"])
        if gemt is None:  # ny installation: den besked, der står nu, er gammel – den behandles ikke
            self.t["fps"] = [f for f in [self._fp()] if f]
            await self._gem()
        if not self.t["traad_fra"]:  # første start med tråde: alt før nu er gammelt – undtagen den besked, sensoren viser (se _efter_start)
            self.t["traad_fra"], self._traad_ny = dt_util.as_utc(dt_util.now()).isoformat(timespec="seconds"), True
            await self._gem()
        lyt = self.entry.async_on_unload
        if self.aula:
            lyt(async_track_state_change_event(self.hass, [self.besked_sensor], self._besked_aendret))
        if self.intra_boern and (fi := self.o.get(CONF_INTRA)):  # noqa: SIM102  # egen cookie-krukke: ForældreIntra-login blandes ikke med andet
            # oprettet under opsætningen af integrationen: HA lukker sessionen selv, når den genindlæses eller fjernes
            self.intra = intra.Klient(async_create_clientsession(self.hass, cookie_jar=aiohttp.CookieJar()), fi["skole"], fi["brugernavn"], fi["adgangskode"])
            if (self.t.get("fi_stop") or {}).get("fp") == intra.fingeraftryk(fi):  # stoppet for dette login: prøv ikke igen efter genstart
                self.intra_fejl = self.t["fi_stop"]["kode"]
                ir.async_create_issue(self.hass, DOMAIN, "intra_login", is_fixable=False, severity=ir.IssueSeverity.ERROR,
                                      translation_key=self.intra_fejl)  # reparationer overlever ikke en genstart: stoppet skal stadig ses
            else:
                self.t.pop("fi_stop", None)
        else:  # ForældreIntra fravalgt: gamle reparationer væk
            self.t.pop("fi_stop", None)
            for i in INTRA_ISSUES:
                ir.async_delete_issue(self.hass, DOMAIN, i)
        lyt(async_track_time_change(self.hass, self._tik, second=tolk.jitter(self.entry.entry_id)))
        self._lyt_boern()
        if self.har("afhentning") and self.o.get(CONF_STEDER) and self.personer():
            lyt(async_track_state_change_event(self.hass, self.personer(), self._person_aendret))
        lyt(async_call_later(self.hass, 90, self._efter_start))  # Aula-integrationen skal nå at hente først

    def _lyt_boern(self) -> None:
        """Afhentningsvagten – også hvis Aulas børnesensorer først dukker op efter start."""
        sensorer = [s for b in self.boern if (s := self.barn_sensor(b["id"]))]
        if sensorer and not self._boern_lytter:
            self.entry.async_on_unload(async_track_state_change_event(self.hass, sensorer, self._barn_aendret))
            self._boern_lytter = True

    async def _sikkert(self, navn: str, fn: Callable[[], Any]) -> Any:
        """Én fejl må ikke stoppe de næste trin i opstarten eller i den faste kørsel."""
        if self.stoppet:
            return None
        try:
            return await fn()
        except Exception:  # noqa: BLE001
            _LOGGER.exception("PHome Aula: fejl i %s", navn)
            return None

    async def _efter_start(self, _now=None) -> None:
        self._lyt_boern()
        await self._sikkert("samvaer", self._samvaer_kalendere)  # delebørn: dagene kendes, før ventende beskeder behandles
        if self.aula and (s := self.hass.states.get(self.besked_sensor)):  # kom beskeden, mens vi ikke lyttede (genstart), behandles den nu
            await self._sikkert("besked", lambda: self._ny_besked(s))
        self._traad_ny = False
        if self.aula and self.har("beskeder") and not s:  # ingen beskedsensor: ellers kommer der bare ingen beskeder, uden at nogen ved hvorfor
            _LOGGER.warning("PHome Aula: Aula-integrationens beskedsensor findes ikke – der kommer ingen Aula-beskeder")
            ir.async_create_issue(self.hass, DOMAIN, "besked_sensor", is_fixable=False, severity=ir.IssueSeverity.WARNING,
                                  translation_key="besked_sensor")
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "besked_sensor")
        dag = OPSLAG_FRA <= dt_util.now().hour < OPSLAG_TIL  # ingen beskeder om natten efter en natlig genstart
        if dag and self.intra and self.har("beskeder"):
            await self._sikkert("hent_intra", self.hent_intra)
        if dag and (self.har("opslag") or self.har("resume")):
            await self._sikkert("hent_opslag", self.hent_opslag)
        await self._sikkert("opdater", self.opdater)
        await self._sikkert("hent_fremmoede", self.hent_fremmoede)

    async def _gem(self) -> None:
        if self.stoppet:
            return
        await self._store.async_save(self.t)
        self.meld()

    @callback
    def meld(self) -> None:
        self.version += 1
        for f in self.lyttere:
            try:
                f()
            except Exception:  # noqa: BLE001 – en fejl i panelets data må aldrig stoppe beskeder eller afhentningsvagten
                _LOGGER.exception("PHome Aula: sensoren kunne ikke opdateres")

    # ---------- Aula-entiteter ----------
    def barn_sensor(self, barn_id: int) -> str | None:
        """Aula-integrationens sensor for barnet: unik id 'aula<barn-id>' – ellers attributten institutionProfileId
        (den findes kun, når institutionen bruger komme/gå)."""
        if eid := er.async_get(self.hass).async_get_entity_id("sensor", AULA, f"aula{barn_id}"):
            return eid
        return next((s.entity_id for s in self.hass.states.async_all("sensor")
                     if s.attributes.get("institutionProfileId") == barn_id), None)

    def aula_kalendere(self, slags: tuple[str, ...] = ("skoleskema", "ugeplan", "samtaler", "fodselsdage")) -> dict[str, str]:
        """Aula-kalendre (slags_<fornavn>…) → barnets fornavn. Deaktiverede findes ikke i tilstandene og springes over."""
        ud = {}
        for s in self.hass.states.async_all("calendar"):
            obj = s.entity_id.split(".", 1)[1]
            for b in self.boern:
                rest, f = obj.split("_", 1)[-1], slugify(b["fornavn"])
                if any(obj.startswith(f"{k}_") for k in slags) and (rest == f or rest.startswith(f"{f}_")):
                    ud[s.entity_id] = b["fornavn"]
        return ud

    @property
    def besked_sensor(self) -> str:
        """Aula-integrationens beskedsensor – slået op på dens unikke id, så en omdøbt sensor stadig virker."""
        return er.async_get(self.hass).async_get_entity_id("binary_sensor", AULA, "aulamessage") or BESKED_SENSOR

    def _fp(self) -> str | None:
        s = self.hass.states.get(self.besked_sensor)
        if not s or s.state != "on":
            return None
        a = s.attributes
        return tolk.fingeraftryk(a.get("subject"), a.get("sender"), a.get("text"))

    # ---------- tjenestekald ----------
    async def _kammerater(self) -> list[str]:
        """Klassekammeraters navne fra Aulas fødselsdagskalendere – højst én vellykket læsning om dagen."""
        i_dag = dt_util.now().date()
        if self._kam[0] != i_dag and (kal := list(self.aula_kalendere(("fodselsdage",)))):
            if evs := await self._events(kal, 366):
                self._kam = (i_dag, sorted({n for liste in evs.values() for e in liste if (n := tolk.kammerat(e.get("summary")))}))
        return self._kam[1]

    async def _ai(self, opgave: str, instruktioner: str, struktur: dict, navne: list[str] | None = None,
                  billeder: list[tuple[str, bytes]] | None = None) -> dict | None:
        """`navne`: afsendere o.l., der skjules ud over børn, felterne i opsætningen og klassekammerater (kun når Skjul navne er slået til)."""
        self.ai_fejl = ""
        if self.korte:
            instruktioner, struktur = instruktioner + prompt.KORT, struktur | prompt.KORT_FELT
        kort: dict[str, str] = {}
        if self.skjul_navne:
            andre = tolk.navne(self.o.get(CONF_IGNORER)) + tolk.navne(self.o.get(CONF_AFHENTERE)) + list(navne or []) + await self._kammerater()
            instruktioner, kort = tolk.skjul_data(instruktioner, [b["navn"] for b in self.alle_boern] + [b["fornavn"] for b in self.alle_boern], andre)
            if kort:
                instruktioner += prompt.PLADSHOLDERE
        instruktioner = tolk.uden_mark(instruktioner)
        try:
            async with asyncio.timeout(AI_TID):
                if self.ai.startswith("conversation."):  # samtaleagent: svaret er fri tekst – bed om JSON og læs det selv
                    if styrer(self.hass, self.ai):
                        raise ValueError("samtaleagenten må styre Home Assistant – vælg en AI Task eller en agent uden styring")
                    felter = ", ".join(f'"{k}": {f["description"]}' for k, f in struktur.items())
                    r = await self.hass.services.async_call("conversation", "process", {
                        "agent_id": self.ai, "text": f"{instruktioner}\n\nSvar KUN med ét JSON-objekt med felterne {{{felter}}} – ingen anden tekst."},
                        blocking=True, return_response=True)
                    svar = (r or {}).get("response") or {}
                    tale = ((svar.get("speech") or {}).get("plain") or {}).get("speech")
                    if svar.get("response_type") == "error":
                        raise ValueError(f"samtaleagenten fejlede: {str(tale)[:200]}")
                    r = {"data": tolk.json_svar(tale, struktur)}
                    if r["data"] is None:
                        raise ValueError("samtaleagenten svarede ikke med gyldigt JSON")
                else:
                    with media_source.laan(self.hass, billeder or []) as vedhaeftet:
                        r = await self.hass.services.async_call("ai_task", "generate_data", {
                            "entity_id": self.ai, "task_name": opgave, "instructions": instruktioner, "structure": struktur}
                            | ({"attachments": vedhaeftet} if vedhaeftet else {}), blocking=True, return_response=True)
        except (HomeAssistantError, ValueError, TimeoutError, vol.Invalid) as e:
            _LOGGER.warning("PHome Aula: AI-kaldet '%s' fejlede: %r", opgave, e)
            self.ai_fejl = str(e) or type(e).__name__
            return None
        except Exception as e:  # noqa: BLE001 – en AI-integration, der lader en ukendt fejl slippe ud, må ikke stoppe resten
            _LOGGER.exception("PHome Aula: AI-kaldet '%s' fejlede", opgave)
            self.ai_fejl = str(e) or type(e).__name__
            return None
        data = (r or {}).get("data")
        if not isinstance(data, dict):
            return None
        # en fejl i det korte felt må ikke kassere resten af svaret
        if kort and (data := tolk.genskab(data, kort) or tolk.genskab({k: v for k, v in data.items() if k != "kort"}, kort)) is None:  # ændrede eller opfundne pladsholdere: reserven, intet ukendt navn ud
            _LOGGER.warning("PHome Aula: AI-svaret '%s' havde ukendte pladsholdere – bruger reserven", opgave)
            self.ai_fejl = PLADS_FEJL
        return data

    async def _kald(self, domæne: str, tjeneste: str, data: dict, svar: bool = False) -> Any:
        try:
            async with asyncio.timeout(60):  # et kald, der hænger, må ikke holde låsene til næste genstart
                r = await self.hass.services.async_call(domæne, tjeneste, data, blocking=True, return_response=svar)
            return r if svar else True
        except Exception as e:  # noqa: BLE001 – fx netværksfejl fra Aula-integrationen lige efter opstart
            _LOGGER.warning("PHome Aula: %s.%s fejlede: %s", domæne, tjeneste, type(e).__name__)
            _LOGGER.debug("PHome Aula: %s.%s – detaljer", domæne, tjeneste, exc_info=True)
            return None

    async def _send(self, titel: str, tekst: str, haster: bool = False, tag: str | None = None) -> None:
        if self.stoppet:
            return
        if self.skygge:
            _LOGGER.debug("PHome Aula (skygge – sendes ikke): %s", titel)
            return
        ekstra = {"group": "aula", "priority": "high" if haster else "normal", "ttl": 0,
                  "push": {"interruption-level": "time-sensitive" if haster else "active"},
                  "url": "/phome-aula", "clickAction": "/phome-aula"} | ({"tag": tag} if tag else {})
        for n in self.o.get(CONF_NOTIFY) or []:
            domæne, _, tjeneste = n.rpartition(".")
            await self._kald(domæne or "notify", tjeneste, {"title": titel, "message": tekst, "data": ekstra})

    async def _events(self, eids: list[str], dage: int) -> dict[str, list[dict]]:
        if not eids:
            return {}
        r = await self._kald("calendar", "get_events", {"entity_id": eids, "start_date_time": dt_util.start_of_local_day().isoformat(),
                                                         "duration": {"days": dage}}, svar=True)
        return {k: v.get("events", []) for k, v in (r or {}).items() if isinstance(v, dict)}

    async def _api(self, uri: str) -> object:
        """Læsekald til Aula (kun GET). None, hvis Aula ikke svarer, eller funktionen ikke findes for institutionen."""
        r = await self._kald(AULA, "api_call", {"uri": uri}, svar=True)
        return r if tolk._data(r) is not None else None

    async def _opret(self, data: dict) -> bool:
        if self.stoppet or self.skygge or not (kal := self.o.get(CONF_KALENDER)):
            _LOGGER.debug("PHome Aula (skygge/ingen kalender – oprettes ikke): %s", data.get("summary"))
            return False
        return await self._kald("calendar", "create_event", {"entity_id": kal} | data) is not None

    # ---------- beskeder ----------
    async def _besked_aendret(self, event: Event) -> None:
        self.meld()  # panelet viser den ulæste besked
        await self._ny_besked(event.data.get("new_state"))

    async def _ny_besked(self, ny) -> None:
        if not ny or ny.state != "on" or not self.har("beskeder"):
            return
        if not self._traad_ny and await self._sikkert("hent_beskeder", self.hent_beskeder):  # sensoren viser kun én besked: alle nye hentes i stedet
            return
        a = ny.attributes  # Aula gav ikke trådene: sensorens ene besked
        if str(a.get("text") or ""):
            await self._en_besked({"afsender": str(a.get("sender") or ""), "emne": str(a.get("subject") or ""), "tekst": str(a.get("text") or "")})

    async def _en_besked(self, b: dict, stille: bool = False) -> bool:
        """Én Aula-besked, højst én gang. False: afbrudt af en genindlæsning – tages igen ved næste start."""
        afsender, emne, tekst = b["afsender"], b["emne"], b["tekst"]
        if tolk.egen(afsender, tolk.navne(self.o.get(CONF_IGNORER))):
            return True
        foelsom = (emne, afsender, tekst) == tolk.FOELSOM
        fp = tolk.fingeraftryk(emne, afsender, tekst)
        # de seneste 20: en ældre ulæst besked, der bliver "seneste" igen, er ikke ny. I tråde er to ens tekster (følsom, kun filer) to beskeder
        if fp in self.t["fps"] and not ("filer" in b and (foelsom or not tekst)):
            return True
        self.t["fps"] = [*self.t["fps"], fp][-20:]
        try:
            r = await self.behandl(afsender, emne, tekst, filer=b.get("filer"), stille=stille, uden_ai=foelsom, tid=b.get("tid"))
            if r.get("stoppet"):
                return False
        except Exception:  # noqa: BLE001 – beskeden må ikke forsvinde lydløst
            _LOGGER.exception("PHome Aula: beskeden kunne ikke behandles")
            await self._husk_besked("Aula", afsender, emne, tekst)
            if not stille and (self.tillad("beskeder") or self.samvaer.get("haster", True)):  # ukendt indhold: kan haste
                await self._send("Aula · ny besked", "Der er en ny besked i Aula, som PHome Aula ikke kunne behandle. Læs den i panelet.")
        await self._gem()  # gemt efter behandlingen: afbrydes den af en genstart, tages beskeden igen ved næste start
        return True

    async def hent_beskeder(self) -> bool:
        """Alle nye Aula-beskeder – også samtidige, og dem I nåede at læse i Aula først (de vises, men giver ingen besked på telefonen).
        False: Aula gav ikke alle trådene – så behandles sensorens ene besked også (fingeraftrykket forhindrer dubletter)."""
        async with self._traad_laas:
            return await self._hent_beskeder()

    async def _hent_beskeder(self) -> bool:
        if (liste := tolk.traade(await self._api(TRAADE))) is None:
            return False
        gammel = (dt_util.as_utc(dt_util.now()) - timedelta(days=TRAAD_DAGE)).isoformat(timespec="seconds")
        alle = True
        maerke: dict[str, str] = self.t["traade"]  # tråd → tiden for den seneste behandlede besked
        for t in [t for t in liste if t["tid"] > max(maerke.get(t["id"], ""), self.t["traad_fra"], gammel)][:TRAAD_MAKS]:
            fra = max(maerke.get(t["id"], ""), self.t["traad_fra"], gammel)
            svar = None if t["foelsom"] else await self._kald(AULA, "api_call", {"uri": TRAAD.format(t["id"])}, svar=True)  # kun GET: markerer ikke beskeden som læst
            if t["foelsom"] or isinstance(svar, dict) and (svar.get("status") or {}).get("code") == 403:  # kræver MitID – også når sessionen kunne læse den
                emne, afsender, tekst = tolk.FOELSOM
                beskeder = [{"emne": emne, "afsender": afsender, "tekst": tekst, "filer": [], "tid": t["tid"]}]
            elif (beskeder := tolk.traad_beskeder(svar)) is None:
                alle = False  # svarede ikke: prøves igen næste gang
                continue
            for b in beskeder:
                if b["tid"] <= fra:
                    continue
                if self.stoppet or not await self._en_besked(b, stille=t["laest"]):
                    return True
                maerke[t["id"]] = b["tid"]
            maerke.pop(t["id"], None)  # bagest i rækken, så de ældste tråde glemmes først
            maerke[t["id"]] = t["tid"]
            self.t["traade"] = maerke = dict(list(maerke.items())[-200:])
            await self._gem()
        return alle

    async def _husk_besked(self, kilde: str, afsender: str, emne: str, tekst: str, tid: str | None = None, filer: list[dict] | None = None,
                           **ai: Any) -> None:
        """Panelets liste "Beskeder": AI'ens tekst og hele den oprindelige besked, så den kan læses uden at åbne Aula."""
        ny = {"id": tolk.fingeraftryk(emne, afsender, tekst or (tid if filer else "")), "kilde": kilde, "afsender": afsender, "emne": emne,
              "tekst": tolk.formateret(tekst),
              "tid": (dt_util.as_local(datetime.fromisoformat(tid)) if tid else dt_util.now()).isoformat()} | ai
        if filer:
            ny["filer"] = [{"navn": f["navn"], "tekst": f["tekst"]} for f in filer]
        self.t["beskeder"] = tolk.husk_beskeder(self.t["beskeder"], ny, dt_util.now())
        await self._gem()

    async def behandl(self, afsender: str, emne: str, tekst: str, kun_vigtigt: bool = False, proev: bool = False, kilde: str = "Aula",
                      boern: list[dict] | None = None, filer: list[dict] | None = None, stille: bool = False, uden_ai: bool = False,
                      tid: str | None = None) -> dict:
        """En Aula-besked eller et opslag: AI'en tolker, aftaler i kalenderen, besked til telefonerne. proev=True ændrer intet.
        boern: de børn, beskeden handler om (delebørn: besked kun på deres dage – haster-beskeder altid, hvis valgt).
        filer: fra tolk.filer. stille: allerede læst i Aula – kalender og panel, men ingen besked. uden_ai: følsom besked."""
        maa = True

        async def send(titel: str, tekst_: str, haster: bool | None = False) -> None:
            """haster=None: ukendt (ingen AI eller AI'en svarede ikke) – sendes som en mulig haster-besked (hellere én for meget)."""
            if not stille and (maa or ((haster or haster is None) and self.samvaer.get("haster", True))):
                await self._send(titel, tekst_, bool(haster))
        async with self._laas:
            if self.stoppet and not proev:  # genindlæses: tages igen ved næste start
                return {"ai_ok": False, "stoppet": True}
            maa = self.tillad("beskeder", boern)  # (først her: låsen og AI'en kan tage tid)
            ren = tolk.ren(tekst)
            i_dag = dt_util.now().date()
            foedsel = lambda s: self.uden_foedselsdage and tolk.foedselsdag(s)  # noqa: E731
            ai = bool(self.ai) and not uden_ai and not foedsel(" ".join([emne, ren, *(f["navn"] for f in filer or [])]))
            laeste, billeder = await filer_.laes(self.hass, filer or [], self.laes_pdf, ai and self.laes_billeder and self.ai_kan_se and not kun_vigtigt)  # billeder i opslag sendes aldrig
            husk = {"tid": tid, "filer": laeste}
            # uden AI – eller fødselsdage fravalgt og teksten er en fødselsdag (sendes ikke til AI'en):
            # kun en kort besked om direkte beskeder (ikke opslag)
            kort_ud = (f"{emne}: " if emne else "") + (tolk.afkort(ren, 200) or ("Vedhæftet: " + ", ".join(f["navn"] for f in laeste) if laeste else ""))
            if not ai:
                ud = {"ai_ok": False, "relevant": not kun_vigtigt, "haster": False, "resume": ren[:200], "handling": "", "events": []}
                if not proev and not kun_vigtigt:
                    await self._husk_besked(kilde, afsender, emne, tekst, **husk)
                    await send(f"{kilde} · {afsender or kilde}", kort_ud, None)
                return ud
            def spoerg(b: list[tuple[str, bytes]]) -> Any:
                # en PDF om en fødselsdag (fravalgt) nævnes kun ved navn, og filer, AI'en ikke får alligevel, står som ulæste
                f = [x if b else {k: v for k, v in x.items() if k != "ai"} for x in laeste]
                f = [x | {"tekst": ""} if foedsel(x["tekst"]) else x for x in f]
                return self._ai("Aula besked", prompt.besked(self.alle_boern, i_dag, afsender, emne, ren, self.uden_foedselsdage, f, len(b)),
                                prompt.BESKED, [afsender], b)
            svar = await spoerg(billeder)
            if svar is None and billeder:  # AI'en kunne ikke bruge filerne: beskeden læses som ellers
                svar = await spoerg([])
            ok = svar is not None
            resume = tolk.ai_tekst((svar or {}).get("resume"), 300)
            handling = tolk.ai_tekst((svar or {}).get("handling"), 300)
            kort = tolk.ai_tekst((svar or {}).get("kort"), 300)
            relevant = ok and tolk.ja(svar.get("relevant"))  # "nej": heller ingen aftaler i kalenderen
            evs = tolk.events((svar or {}).get("events_json"), self.alle_boern, i_dag, self.uden_foedselsdage) if relevant else []
            ud = {"ai_ok": ok, "relevant": relevant, "haster": ok and tolk.ja(svar.get("haster")),
                  "resume": resume, "handling": handling, "kort": kort, "events": evs, "ai_fejl": "" if ok else self.ai_fejl}
            if proev:
                return ud
            if not ok and (not kun_vigtigt or ud["ai_fejl"] == PLADS_FEJL):  # AI'en svarede ikke: beskeden må ikke forsvinde – som uden AI
                await self._husk_besked(kilde, afsender, emne, tekst, **husk)
                await send(f"{kilde} · {afsender or kilde}", kort_ud, None)
                return ud
            # delebørn: handler beskeden om en af mine dage (fx idrætstøj onsdag), sendes den nu – den eftersendes ikke senere
            maa = maa or any(self.tillad("beskeder", boern, datetime.fromisoformat(e["dato"]).date()) for e in evs)
            findes = await self._events([self.o[CONF_KALENDER]], 122) if evs and self.o.get(CONF_KALENDER) else {}
            i_kal = []  # kun det, der faktisk står i kalenderen, nævnes i beskeden
            if self.o.get(CONF_KALENDER) in findes:  # kunne kalenderen ikke læses, oprettes intet (ellers dubletter)
                eksisterende = findes[self.o[CONF_KALENDER]]
                for e in evs:
                    d = tolk.kalender_data(e, tolk.beskrivelse(e, resume))
                    start = d.get("start_date") or d["start_date_time"]
                    if tolk.dublet(d["summary"], start, eksisterende) or await self._opret(d):
                        i_kal.append(e["titel"])
                        eksisterende.append({"summary": d["summary"], "start": start})
            if ud["relevant"] and resume and (not kun_vigtigt or ud["haster"] or handling or evs):
                lang = resume + (f" {handling}" if handling and handling not in resume else "")
                await self._husk_besked(kilde, afsender, emne, tekst, resume=lang, kalender=i_kal, haster=ud["haster"], **husk)
                if not kort and handling and handling not in resume and len(lang) > 100:  # ingen kort tekst: det, I skal gøre, må ikke skæres væk
                    kort = f"{handling} · {resume}"
                tekst_ud = tolk.mobil(kort, lang, i_kal, ud["haster"] or not self.korte)
                await send(f"{kilde} · {afsender or kilde}{' · HASTER' if ud['haster'] else ''}", tekst_ud, ud["haster"])
            elif ok and not kun_vigtigt:  # ikke vigtig: ingen besked, og i panelet kun under "sorteret fra"
                await self._husk_besked(kilde, afsender, emne, tekst, uvigtig=not relevant, **husk)
            return ud

    # ---------- opslag ----------
    async def _hent_poster(self, antal: int = 30) -> list[dict] | None:
        ids = list(self.o.get(CONF_VOKSNE) or []) + [b["id"] for b in self.boern]
        uri = "?method=posts.getAllPosts&parent=profile&index=0&" + "&".join(f"institutionProfileIds[]={i}" for i in ids) + \
              f"&limit={antal}&isUnread=false&ownPost=false"
        if (r := await self._api(uri)) is None:  # også Aulas fejlsvar: panelets opslag og første kørsel røres ikke
            return None
        poster = tolk.opslag(r, self.boern, lambda s: dt_util.as_local(datetime.fromisoformat(s)))
        return poster if self.laes_pdf else [p | {"filer": []} for p in poster]

    async def hent_opslag(self, proev: bool = False) -> dict:
        async with self._opslag_laas:  # tik, opstart og tjenesten må ikke behandle de samme opslag samtidig
            return await self._hent_opslag(proev)

    async def _hent_opslag(self, proev: bool) -> dict:
        poster = await self._hent_poster()
        if poster is None:
            return {"fejl": "Aula svarede ikke"}
        self.v["opslag"] = [{k: v for k, v in p.items() if k != "filer"} | {"tekst": p["tekst"][:420]} for p in poster[:6]]  # uden de signerede adresser
        alle = tolk.nye_opslag(poster, self.t["set_ids"], self.t["foerste"], dt_util.now().date(), maks=len(poster))
        nye = alle[:5]
        ud = {"antal_hentet": len(poster), "foerste_koersel": self.t["foerste"], "nye": [p["titel"] for p in nye]}
        if proev:
            return ud
        aktiv = bool(self.ai and self.har("opslag"))  # uden AI sendes opslag ikke (for mange beskeder)
        senere = {p["id"] for p in alle} if aktiv else set()  # de nye markeres som set ét ad gangen; flere end 5: resten næste gang
        self.t["set_ids"] = tolk.husk_ids(self.t["set_ids"], [p for p in poster if p["id"] not in senere])
        self.t["foerste"] = False
        await self._gem()
        for p in nye if aktiv else []:
            if self.stoppet:
                break
            try:
                r = await self.behandl(f"{p['afsender']} ({p['gruppe']})", p["titel"], p["tekst"], kun_vigtigt=True,
                                       boern=tolk.opslag_boern(p["gruppe"], self.boern), filer=p["filer"], tid=p["tid"])
            except Exception:  # noqa: BLE001 – ét opslag, der fejler, må ikke stoppe de andre (og gentages ikke)
                _LOGGER.exception("PHome Aula: et opslag kunne ikke behandles")
                r = {"ai_ok": True}
            if r.get("stoppet"):
                break
            if not r["ai_ok"] and r.get("ai_fejl") != PLADS_FEJL and (n := self._opslag_forsoeg.get(p["id"], 0) + 1) < 3:
                self._opslag_forsoeg[p["id"]] = n  # AI'en svarede ikke: prøv igen næste gang (højst 3 gange)
                continue
            self._opslag_forsoeg.pop(p["id"], None)
            self.t["set_ids"] = tolk.husk_ids(self.t["set_ids"], [p])
            await self._gem()
        return ud

    # ---------- ForældreIntra (eksperimentel) ----------
    async def hent_intra(self, proev: bool = False) -> dict:
        async with self._intra_laas:
            return await self._hent_intra(proev)

    async def _hent_intra(self, proev: bool) -> dict:
        """Nye beskeder i ForældreIntra → samme behandling som Aula-beskeder. Højst 5 samtaler pr. kørsel (ældste først); resten næste gang.
        Hvert barn har sit eget højvandsmærke (højeste sete besked-id): nyt barn, ny skole eller nyt login starter med "det, der står, er gammelt",
        og en ældre samtale, der rykker op i indbakken (fx efter arkivering), meldes ikke igen."""
        if not self.intra:
            return {"fejl": "ForældreIntra er ikke sat op"}
        if self.intra_fejl in INTRA_STOP:  # prøv ikke igen: en afvist adgangskode kan spærre kontoen
            return {"fejl": self.intra_fejl}
        gemt: dict = self.t.setdefault("fi", {})
        lister: dict[str, tuple[str, list[dict]]] = {}
        barn: dict[str, dict] = {}
        try:
            for b in self.intra_boern:
                lister[n := f"{self.intra.skole}:{self.intra.bruger}:{b['id']}"] = (b["sti"], await self.intra.samtaler(b["sti"]))
                barn[n] = b
        except intra.IntraFejl as e:
            return await self._intra_fejlede(e)
        await self._intra_virker()
        nye: dict[int, tuple[str, dict, int, str]] = {}
        hvem: dict[int, list[dict]] = {}  # seneste besked-id → (barnets sti, samtalen, mærket beskeder skal være over, barnets nøgle)
        for n, (sti, liste) in lister.items():
            if not isinstance(maerke := gemt.get(n), int):  # barnets første kørsel: intet er nyt
                continue
            for k in liste:
                if k["id"] > maerke:
                    nye[k["id"]] = (sti, k, min(maerke, nye[k["id"]][2]) if k["id"] in nye else maerke, n)
                    hvem.setdefault(k["id"], []).append(barn[n])  # samme samtale hos søskende: alle børnene
        orden = sorted(nye)
        tag, graense = orden[:5], (orden[4] if len(orden) > 5 else None)  # flere end 5: resten tages næste gang – ikke tabt
        ud = {"samtaler": len({k["id"] for _, l in lister.values() for k in l}), "foerste_koersel": any(not isinstance(gemt.get(n), int) for n in lister),
              "nye": [nye[i][1]["emne"] for i in orden]}
        if proev:
            return ud
        slut = {n: max([gemt[n] if isinstance(gemt.get(n), int) else 0] + [k["id"] for k in l if graense is None or k["id"] <= graense])
                for n, (_, l) in lister.items()}
        # første kørsel: slutmærket med det samme; ellers rykkes mærket én samtale ad gangen (ældste først), så en genstart midt i ikke taber noget
        self.t["fi"] = {n: gemt[n] if isinstance(gemt.get(n), int) else slut[n] for n in lister}
        await self._gem()
        ignorer = tolk.navne(self.o.get(CONF_IGNORER))
        for i in tag:
            sti, k, maerke, n = nye[i]
            if self.stoppet:
                break
            try:
                beskeder = await self.intra.beskeder(sti, k, maerke)
            except intra.IntraFejl as e:
                if e.kode in INTRA_STOP:
                    await self._intra_fejlede(e)
                    break
                beskeder = None
            if beskeder is None and (self.tillad("beskeder", hvem[i]) or self.samvaer.get("haster", True)):  # ukendt format eller fejl: kort besked i stedet for ingenting
                await self._send(f"ForældreIntra · {k['afsender'] or 'ny besked'}", f"{k['emne'] or 'Ny besked'} – åbn ForældreIntra for at læse den.")
            for b in beskeder or []:
                if tolk.egen(b["afsender"], ignorer):
                    continue
                try:
                    await self.behandl(b["afsender"], b["emne"], b["tekst"], kilde="ForældreIntra", boern=hvem[i])
                except Exception as e:  # noqa: BLE001 – id'et er gemt: beskeden må ikke forsvinde lydløst (og indholdet logges ikke)
                    _LOGGER.warning("PHome Aula: en ForældreIntra-besked kunne ikke behandles (%s)", type(e).__name__)
                    _LOGGER.debug("PHome Aula: ForældreIntra-besked – detaljer", exc_info=True)
                    if self.tillad("beskeder", hvem[i]) or self.samvaer.get("haster", True):
                        await self._send("ForældreIntra · ny besked", "Der er en ny besked i ForældreIntra, som PHome Aula ikke kunne læse. Åbn ForældreIntra.")
            if self.stoppet:
                break
            self.t["fi"][n] = max(self.t["fi"][n], i)
            await self._gem()
        if not self.stoppet and self.intra_fejl not in INTRA_STOP:
            self.t["fi"] = slut
            await self._gem()
        return ud

    async def _intra_fejlede(self, e: intra.IntraFejl) -> dict:
        self.intra_fejl, self.intra.diag["fejl"] = e.kode, f"{e.kode}: {e}"
        if e.kode in INTRA_STOP:  # gemt stop (gælder kun dette login) + reparation + én besked
            self.t["fi_stop"] = {"fp": intra.fingeraftryk(self.o.get(CONF_INTRA) or {}), "kode": e.kode}
            await self._gem()
            ir.async_create_issue(self.hass, DOMAIN, "intra_login", is_fixable=False, severity=ir.IssueSeverity.ERROR, translation_key=e.kode)
            await self._send("ForældreIntra", "PHome Aula kan ikke logge ind i ForældreIntra. Se Indstillinger → Reparationer.")
        else:
            self._fejl_i_traek += 1
            _LOGGER.warning("PHome Aula: ForældreIntra svarede ikke (%s)", e.kode)
            if self._fejl_i_traek >= 18:  # ca. 6 timer uden svar: synligt under Reparationer (forsvinder, når det virker igen)
                ir.async_create_issue(self.hass, DOMAIN, "intra_forbindelse", is_fixable=False, severity=ir.IssueSeverity.WARNING,
                                      translation_key="intra_forbindelse")
        self.meld()
        return {"fejl": e.kode}

    async def _intra_virker(self) -> None:
        self.intra_fejl, self._fejl_i_traek = "", 0
        for i in INTRA_ISSUES:
            ir.async_delete_issue(self.hass, DOMAIN, i)
        if self.t.pop("fi_stop", None):
            await self._gem()

    async def intra_ok(self) -> None:
        """Indstillingerne har netop logget ind: ophæv et stop (fx efter bekræftede kontaktoplysninger), også uden genindlæsning."""
        if self.intra:
            self.intra.kode_sendt = 0
            self.intra.logget_ind = False
        await self._intra_virker()

    # ---------- dagens resumé ----------
    def status(self, med_intra: bool = False) -> list[dict]:
        """Aula-børnenes fremmøde. med_intra: også ForældreIntra-børn (status n/a – panelet bruger dem til farver og emoji)."""
        ikoner = self.o.get(CONF_IKONER) or {}
        ud = []
        for b in self.boern:
            s = self.hass.states.get(self.barn_sensor(b["id"]) or "")
            a = s.attributes if s else {}
            ud.append({"fornavn": b["fornavn"], "institution": b["institution"], "gruppe": b.get("gruppe", ""),
                       "status": s.state if s else "unavailable", "ind": a.get("checkInTime"), "ud": a.get("checkOutTime"),
                       "exit_with": a.get("exitWith"),
                       "ikon": ikoner.get(str(b["id"]), tolk.gaet_ikon(b.get("gruppe", "")))})
        if med_intra:  # efter Aula-børnene, så farverne ikke flytter sig
            ud += [{"fornavn": b["fornavn"], "institution": b["institution"], "gruppe": "", "status": "n/a", "ind": None, "ud": None,
                    "exit_with": None, "ikon": ikoner.get(str(b["id"]), "")} for b in self.intra_boern]
        return ud

    async def dagens_resume(self, tvang: bool = False, proev: bool = False) -> dict:
        async with self._resume_laas:  # knap, tjeneste og tik må ikke sende to resuméer
            if not tvang and self.t["resume_dato"] == dt_util.now().date().isoformat():
                return {"status": "Allerede sendt i dag"}
            return await self._dagens_resume(tvang, proev)

    async def _dagens_resume(self, tvang: bool, proev: bool) -> dict:
        if not self.ai:
            return {"status": "Dagens resumé kræver en AI"}
        boern = [b for b in self.boern if tvang or proev or self.tillad("resume", [b])]  # delebørn: kun børnene hos mig i dag
        if not boern:
            return {"status": "Ingen af børnene er hos dig i dag – intet resumé"}
        nu = dt_util.now()
        i_dag = nu.date()
        if (poster := await self._hent_poster()) is None:
            return {"status": "Aula svarede ikke – prøver igen"}
        dagens = [p | {"kl": p["tid"][11:16].replace(":", ".")} for p in poster if p["tid"][:10] == i_dag.isoformat()]
        status = [x for x in self.status() if x["fornavn"] in {b["fornavn"] for b in boern}]
        tilstede = " ".join(tolk.tilstede(s["fornavn"], s["status"], s["ind"], s["ud"]) for s in status)
        egne = [p for p in dagens if p["slags"] != "andet"]
        if not tvang:
            if not egne and not any(s["ind"] for s in status):
                return {"status": "Ingen opslag og intet fremmøde i dag – intet resumé"} if (nu.hour, nu.minute) >= RESUME_SENEST else \
                    {"status": "Venter på dagens opslag"}
            if not egne and (nu.hour, nu.minute) < RESUME_SENEST:
                return {"status": "Venter på dagens opslag"}
        svar = await self._ai("Aula dagens resumé", prompt.resume(boern, i_dag, dagens), prompt.RESUME,
                              [p["afsender"] for p in dagens])
        resume, husk = tolk.ai_tekst((svar or {}).get("resume"), 600), tolk.ai_tekst((svar or {}).get("husk"), 300)
        kort = tolk.ai_tekst((svar or {}).get("kort"), 300)
        ud = {"dato": i_dag.isoformat(), "tekst": resume, "husk": husk, "opslag": len(dagens),
              "billeder": sum(p["billeder"] for p in dagens), "tilstede": tilstede, "sendt": nu.isoformat()}
        if proev or not resume:
            return ud | ({"status": f"AI'en svarede ikke: {self.ai_fejl}"} if not resume else {})
        self.t["resume"], self.t["resume_dato"] = ud, i_dag.isoformat()
        await self._gem()
        navne = " og ".join(b["fornavn"] for b in boern)
        await self._send(f"{navne}s dag · {prompt.UGEDAGE[i_dag.weekday()]}", tolk.mobil(kort, (f"Husk: {husk} · " if husk else "") + resume, [], not self.korte))
        return ud

    def _resume_tid(self) -> tuple[int, int]:
        h, m, *_ = str(self.o.get(CONF_RESUME_TID) or STANDARD_RESUME_TID).split(":")
        return min((int(h), int(m)), (RESUME_SLUT - 1, 30))  # et tidspunkt efter kl. 19 ville aldrig sende

    # ---------- kalendere ----------
    async def synk(self, proev: bool = False) -> dict:
        """Aula-kalendrene (30 dage) → den valgte kalender. Kun det, der mangler (samme titel samme dag)."""
        async with self._synk_laas:  # tik og tjenesten må ikke kopiere de samme aftaler samtidig
            return await self._synk(proev)

    async def _synk(self, proev: bool) -> dict:
        kal = self.o.get(CONF_KALENDER)
        if not kal:
            return {"nye": [], "status": "Ingen kalender valgt"}
        barn_for = self.aula_kalendere()
        aula = await self._events(list(barn_for), 30)
        findes = await self._events([kal], 30)
        if kal not in findes:  # kunne kalenderen ikke læses, kopieres intet (ellers dubletter)
            return {"nye": [], "status": "Kalenderen kunne ikke læses"}
        nye = tolk.synk_nye(aula, barn_for, findes[kal], self.uden_foedselsdage)
        if not proev:
            for n in nye:
                await self._opret(tolk.synk_data(n))
        return {"nye": [n["summary"] for n in nye]}

    async def opdater(self) -> None:
        """Panelets aftaler (21 dage) og samtaler (60 dage) – og delebørnenes samværskalendere."""
        await self._samvaer_kalendere()
        kal = self.o.get(CONF_KALENDER)
        fornavne = [b["fornavn"] for b in self.alle_boern]
        aula = self.aula_kalendere(("skoleskema", "ugeplan", "samtaler"))
        if kal:
            evs = (await self._events([kal], 21)).get(kal)  # None: kunne ikke læses – behold de viste aftaler
        else:  # uden egen kalender: direkte fra Aula (titlen får barnets navn, så filtret finder den)
            evs = [e | {"summary": tolk.titel(aula[k], str(e.get("summary") or "")), "skema": k.startswith("calendar.skoleskema")}
                   for k, l in (await self._events([k for k in aula if not k.startswith("calendar.samtaler")], 21)).items() for e in l]
        if evs is not None:
            self.v["aftaler"] = tolk.aftaler(evs, fornavne)
        samtaler = await self._events([k for k in aula if k.startswith("calendar.samtaler")], 60)
        self.v["samtaler"] = tolk.liste([e for l in samtaler.values() for e in l], 4)
        self.v["opdateret"] = dt_util.now().isoformat()
        self.meld()

    # ---------- fremmøde, ferie og lukkedage ----------
    async def hent_fremmoede(self, ferie: bool = True) -> None:
        """Planlagte komme/gå-tider (21 dage), ferieanmodninger og lukkedage – kun det, der er slået til, og kun GET."""
        i_dag = dt_util.now().date()
        ids = "&".join(f"childIds[]={b['id']}" for b in self.boern)
        if self.har("fremmoede"):
            r = await self._api("?method=presence.getPresenceTemplates&" + "&".join(f"filterInstitutionProfileIds[]={b['id']}" for b in self.boern)
                                + f"&fromDate={i_dag.isoformat()}&toDate={(i_dag + timedelta(days=20)).isoformat()}")  # 3 uger: ugekortets pile
            if r is not None:
                self.v["tider"] = tolk.tider(r)
        if ferie and self.har("ferie"):
            if (r := await self._api(f"?method=presence.getVacationRegistrationsByChildren&{ids}")) is not None:
                self.v["ferie"] = tolk.ferie(r, i_dag)
                self.v["ferie_hentet"] = True
        if ferie and (self.har("ferie") or self.har("helligdage")):
            koder = sorted({b["kode"] for b in self.boern if b.get("kode")})
            if koder and (r := await self._api("?method=presence.getClosedDays&" + "&".join(f"institutionCodes[]={k}" for k in koder))) is not None:
                self.v["lukket"] = tolk.lukkedage(r, i_dag)
                sted = {b["kode"]: b["institution"] for b in self.boern if b.get("kode")}
                if len(set(sted.values())) > 1:  # flere institutioner: sig hvilken, der holder lukket
                    for x in self.v["lukket"]:
                        if x["kode"] in sted:
                            x["titel"] = f"{x['titel']} ({sted[x['kode']]})"
                            x["sted"] = sted[x["kode"]]
        self.meld()

    async def fridag_beskeder(self, i_dag) -> None:
        """Kl. 18: dagen før en lukkedag/helligdag, og søndag for næste uge."""
        steder = " og ".join(sorted({b["institution"] for b in self.boern}))
        for slags, dage in tolk.fridag_beskeder(i_dag, self.v.get("lukket", [])):
            linjer = "\n".join(tolk.fridag_tekst(f) for f in dage[:8])
            if not any(self.tillad("paamindelser", self.boern, datetime.fromisoformat(f["dato"]).date()) for f in dage):
                continue  # delebørn: ingen af fridagene er mine
            if slags == "i_morgen":
                f = dage[0]
                start = {"lukket": f"I morgen: {f['navn']} – lukket ifølge Aula." if f.get("sted") else f"I morgen: {f['navn']} – {steder} har lukket ifølge Aula.",
                         "helligdag": f"I morgen: {f['navn']} – {steder} holder sandsynligvis lukket.",
                         "tjek": f"I morgen: {f['navn']} – mange holder lukket eller har nødpasning. Tjek i Aula, om {steder} har åbent."}[f["slags"]]
                await self._send("Aula · Husk i morgen", start + (f"\n{linjer}" if len(dage) > 1 else ""), tag="aula_fridag")
            else:
                await self._send("Aula · Næste uge", f"Dage, hvor {steder} kan være lukket:\n{linjer}", tag="aula_fridag_uge")

    async def ferie_paamindelser(self) -> None:
        """Besked om en ny ferieanmodning, der mangler svar – og igen kort før svarfristen."""
        i_dag = dt_util.now().date()
        if not self.v.get("ferie_hentet"):  # Aula svarede ikke (fx udløbet login): rør hverken beskeder eller hukommelse
            return
        mindet = self.t["ferie_mindet"]
        navn = {b["id"]: b["fornavn"] for b in self.boern}
        for f in self.v["ferie"]:
            nøgle = f"{f['id']}_{f['barn']}"
            delebarn = [b for b in self.boern if b["id"] == f["barn"]]
            if (not (slags := tolk.ferie_paamind(f, mindet.get(nøgle, []), i_dag, FERIE_VARSEL_DAGE)) or self.stoppet or self.skygge
                    or (slags != "frist" and not self.tillad("paamindelser", delebarn))):  # delebørn: venter til mine dage – fristen sendes altid
                continue  # i skygge huskes intet som sendt – så kommer påmindelsen, når skyggen slås fra
            frist = f" Svar senest {date_dk(f['frist'])}." if f["frist"] else ""
            await self._send(f"Aula · {'Husk at svare: ' if slags == 'frist' else ''}{f['titel']}",
                             f"{navn.get(f['barn'], '')}: {date_dk(f['fra'])}–{date_dk(f['til'])}. Svar i Aula under Komme/gå.{frist}",
                             tag=f"aula_ferie_{nøgle}")
            mindet[nøgle] = [*mindet.get(nøgle, []), slags]
            await self._gem()
        if gamle := [k for k in mindet if k not in {f"{f['id']}_{f['barn']}" for f in self.v["ferie"]}]:
            for k in gamle:
                mindet.pop(k)  # slut eller slettet
            await self._gem()

    # ---------- skole ----------
    def skole(self) -> dict[str, dict]:
        """Fornavn → skoledata fra Aula-sensoren (ugeplan, opgaver, huskeliste, skolemad). Kun børn med noget."""
        if not self.har("skole"):
            return {}
        ud = {}
        for b in self.boern:
            s = self.hass.states.get(self.barn_sensor(b["id"]) or "")
            if s and (d := tolk.skole(s.attributes, dt_util.now().date())):
                ud[b["fornavn"]] = d
        return ud

    async def ugens_overblik(self, tvang: bool = False, proev: bool = False) -> dict:
        async with self._uge_laas:
            i_dag = dt_util.now().date()
            if not tvang and self.t["uge_dato"] == i_dag.isoformat():
                return {"status": "Allerede sendt i dag"}
            if not self.ai:
                return {"status": "Ugens overblik kræver en AI"}
            uge_boern = [b for b in self.boern if tvang or proev or any(self.tillad("resume", [b], i_dag + timedelta(days=k)) for k in range(1, 6))]
            if not uge_boern:
                return {"status": "Ingen af børnene er hos dig i den kommende uge"}  # delebørn
            naeste = i_dag.weekday() >= 5  # i weekenden: den kommende uge
            data = {n: {"ugeplan": d.get("ugeplan_naeste" if naeste else "ugeplan", ""), "huskeliste": d.get("huskeliste", ""),
                        "opgaver": d.get("opgaver", [])} for n, d in self.skole().items()
                    if n in {b["fornavn"] for b in uge_boern}}
            data = {n: d for n, d in data.items() if d["ugeplan"] or d["huskeliste"] or d["opgaver"]}
            if not data:
                return {"status": "Ingen ugeplan, opgaver eller huskeliste i Aula"}
            svar = await self._ai("Aula ugens overblik", prompt.uge(uge_boern, i_dag, data, naeste), prompt.RESUME)
            tekst, husk = tolk.ai_tekst((svar or {}).get("resume"), 600), tolk.ai_tekst((svar or {}).get("husk"), 300)
            ud = {"dato": i_dag.isoformat(), "tekst": tekst, "husk": husk, "sendt": dt_util.now().isoformat()}
            if proev or not tekst:
                return ud | ({"status": f"AI'en svarede ikke: {self.ai_fejl}"} if not tekst else {})
            self.t["uge"], self.t["uge_dato"] = ud, i_dag.isoformat()
            await self._gem()
            await self._send(f"Ugen for {' og '.join(data)}", tolk.mobil(tolk.ai_tekst((svar or {}).get("kort"), 300), (f"Husk: {husk} · " if husk else "") + tekst, [], not self.korte))
            return ud

    # ---------- afhentning ----------
    async def _barn_aendret(self, event: Event) -> None:
        ny, gl = event.data.get("new_state"), event.data.get("old_state")
        self.meld()
        udfald = ("unavailable", "unknown")
        if not ny or not gl or ny.state in udfald or gl.state in udfald:  # Aula faldt ud/genstartede: ingen falske alarmer
            return
        b = next((b for b in self.boern if b["id"] == ny.attributes.get("institutionProfileId")), None)
        if not b:
            return
        if not self.har("afhentning") or not self.tillad("afhentning", [b]):
            return
        ew = ny.attributes.get("exitWith")
        if ew != (gl.attributes.get("exitWith") if gl else None) and tolk.fremmed_afhenter(ew, tolk.navne(self.o.get(CONF_AFHENTERE))):
            await self._send(f"⚠️ {b['fornavn']} er hentet af en anden",
                             f"Aula: {b['fornavn']} forlod {b['institution']} {ny.attributes.get('checkOutTime') or ''} med \"{ew}\". Tjek Aula.",
                             haster=True, tag=f"aula_afhentning_{b['id']}")
        if ny.state == GAAET and gl.state != GAAET and self._ingen_ved(b["institution"]):
            await self._send(f"⚠️ {b['fornavn']} er stemplet ud",
                             f"{b['fornavn']} blev stemplet ud kl. {ny.attributes.get('checkOutTime') or ''}, men ingen af jer har været ved "
                             f"{b['institution']}. Tjek Aula.", haster=True, tag=f"aula_udstemplet_{b['id']}")

    def personer(self) -> list[str]:
        """De valgte personer – eller alle personer i Home Assistant."""
        return list(self.o.get(CONF_PERSONER) or self.hass.states.async_entity_ids("person"))

    def _ved(self, person: str) -> list[str]:
        """Institutioner, personen er ved lige nu: GPS-afstand (+ telefonens unøjagtighed, højst 100 m) – eller personen står i en
        zone, hvis midtpunkt ligger ved institutionen (iPhones melder ofte kun position ved zoneskift)."""
        s = self.hass.states.get(person)
        if not s:
            return []
        a = s.attributes
        punkter = []
        if isinstance(a.get("latitude"), (int, float)) and isinstance(a.get("longitude"), (int, float)):
            punkter.append((a["latitude"], a["longitude"], min(max(float(a.get("gps_accuracy") or 0), 0), 100)))
        for z in self.hass.states.async_all("zone"):
            if s.state not in ("home", "not_home") and z.name == s.state and isinstance(z.attributes.get("latitude"), (int, float)):
                punkter.append((z.attributes["latitude"], z.attributes["longitude"], 0))
        return [i for i, p in (self.o.get(CONF_STEDER) or {}).items()
                if any(sted.afstand(la, lo, p["latitude"], p["longitude"]) <= float(p.get("radius") or sted.RADIUS_M) + u for la, lo, u in punkter)]

    def _ingen_ved(self, institution: str) -> bool:
        """Ingen af personerne er ved institutionen nu eller har været der de sidste 45 min (kun når vagten er slået til)."""
        if not self.har("afhentning") or institution not in (self.o.get(CONF_STEDER) or {}):
            return False
        if any(institution in self._ved(p) for p in self.personer()):
            return False
        sidst = dt_util.parse_datetime(self.t["ved"].get(institution) or "")
        return not sidst or dt_util.now() - sidst > timedelta(minutes=VED_MINUTTER)

    async def _person_aendret(self, event: Event) -> None:
        nu = dt_util.now()
        gamle = [i for i in self._ved(event.data["entity_id"])  # kun når stemplet er over 5 min gammelt: ikke en skrivning pr. GPS-opdatering
                 if not (t := dt_util.parse_datetime(self.t["ved"].get(i) or "")) or nu - t > timedelta(minutes=5)]
        if gamle:
            for i in gamle:
                self.t["ved"][i] = nu.isoformat()
            await self._gem()

    # ---------- rytme ----------
    async def _tik(self, nu: datetime) -> None:
        m, sik = nu.minute, self._sikkert
        if m % 20 == 0 and OPSLAG_FRA <= nu.hour < OPSLAG_TIL and self.har("opslag"):
            await sik("hent_opslag", self.hent_opslag)
        if m % 20 == 5 and OPSLAG_FRA <= nu.hour < OPSLAG_TIL and self.aula and self.har("beskeder"):  # beskeder, sensoren ikke viste
            await sik("hent_beskeder", self.hent_beskeder)
        if m % 20 == 10 and OPSLAG_FRA <= nu.hour < OPSLAG_TIL and self.intra and self.har("beskeder"):  # ForældreIntra: hvert 20. min, forskudt
            await sik("hent_intra", self.hent_intra)
        if (nu.hour, m) == (FRIDAG_KL, 0) and self.har("helligdage"):
            await sik("fridag_beskeder", lambda: self.fridag_beskeder(nu.date()))
        if m == 5 and nu.hour in (6, 9, 12, 15, 18) and (self.har("fremmoede") or self.har("ferie") or self.har("helligdage")):
            ferie = nu.hour in FERIE_TIMER  # ferie og lukkedage ændrer sig sjældent: 2×/dag, påmindelser lige efter (friske data)
            await sik("hent_fremmoede", lambda: self.hent_fremmoede(ferie))
            if ferie and self.har("ferie"):
                await sik("ferie_paamindelser", self.ferie_paamindelser)
        if (self.har("skole") and self.ai and (nu.weekday(), nu.hour, m) == (UGE_OVERBLIK[0], UGE_OVERBLIK[1], 0)):
            await sik("ugens_overblik", self.ugens_overblik)
        if m % 30 == 0 and self.har("synk"):
            await sik("synk", self.synk)
        if m % 15 == 0:
            self._lyt_boern()
            await sik("opdater", self.opdater)
        if (m % 10 == 0 and self.ai and self.har("resume") and nu.weekday() < 5
                and self.t["resume_dato"] != nu.date().isoformat() and self._resume_tid() <= (nu.hour, m) and nu.hour < RESUME_SLUT):
            st = str((await sik("dagens_resume", self.dagens_resume) or {}).get("status", ""))
            if st.startswith("AI'en svarede ikke"):  # højst 3 forsøg om dagen, når AI'en fejler
                self._resume_fejl = (nu.date(), (self._resume_fejl[1] + 1) if self._resume_fejl[0] == nu.date() else 1)
            if "Ingen opslag og intet fremmøde" in st or self._resume_fejl == (nu.date(), 3):
                self.t["resume_dato"] = nu.date().isoformat()  # fri, syg eller AI'en nede: prøv ikke igen i dag
                await sik("gem", self._gem)

