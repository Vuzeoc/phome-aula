"""Opsætning: børnene findes via Aula og/eller ForældreIntra, institutionerne i OpenStreetMap; resten vælges. Alt kan rettes bagefter.
Trin: skolens system → ForældreIntra-login (hvis valgt) → børn og valg → institutionernes placering (kun med afhentningsvagt)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector as sel
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.util import dt as dt_util

import aiohttp

from . import intra, sted, tolk
from .koordinator import styrer
from .const import (
    AULA, CONF_INTRA, CONF_KILDER, KILDER, CONF_AFHENTERE, CONF_AI, CONF_BOERN, CONF_IKONER, CONF_FUNKTIONER, CONF_IGNORER, CONF_KALENDER, CONF_NOTIFY, CONF_PERSONER, CONF_RESUME_TID, CONF_SAMVAER, SAMVAER_FUNKTIONER, SAMVAER_KILDER, SAMVAER_VALG,
    CONF_SKJUL, CONF_KORTE, CONF_PDF, CONF_BILLEDER, CONF_SKYGGE, CONF_STEDER, CONF_TEMA, CONF_VOKSNE, DOMAIN, TEMAER, FUNKTIONER, STANDARD_FUNKTIONER, STANDARD_RESUME_TID,
)


async def _find(hass: HomeAssistant) -> tuple[list[dict], list[int], list[str]] | str:
    """Børn og forældre fra Aula – eller en fejlnøgle."""
    if not hass.services.has_service(AULA, "api_call"):
        return "aula_mangler"
    try:
        r = await hass.services.async_call(AULA, "api_call", {"uri": "?method=profiles.getProfilesByLogin"}, blocking=True, return_response=True)
    except Exception:  # noqa: BLE001 – fx netværksfejl fra Aula-integrationen: en forståelig fejl i stedet for "Ukendt fejl"
        return "aula_svarer_ikke"
    boern, voksne, navne = tolk.profiler(r)
    return (boern, voksne, navne) if boern else "ingen_boern"


def _navn(b: dict, boern: list[dict]) -> str:
    """Samme navn to gange (fx skole + SFO): institutionen skiller dem ad."""
    return b["navn"] if [x["navn"] for x in boern].count(b["navn"]) == 1 else f"{b['navn']} – {b['institution']}"


def _kilde_schema(standard: list[str]) -> vol.Schema:
    return vol.Schema({vol.Required(CONF_KILDER, default=standard): sel.SelectSelector(sel.SelectSelectorConfig(
        options=list(KILDER), multiple=True, translation_key="kilder", mode=sel.SelectSelectorMode.LIST))})


def _intra_schema(d: dict, kode_paakraevet: bool) -> vol.Schema:
    kode = vol.Required("adgangskode") if kode_paakraevet else vol.Optional("adgangskode")  # Indstillinger: tomt felt = behold den gemte
    return vol.Schema({vol.Required("skole", default=d.get("skole", "")): sel.TextSelector(),
                       vol.Required("brugernavn", default=d.get("brugernavn", "")): sel.TextSelector(),
                       kode: sel.TextSelector(sel.TextSelectorConfig(type=sel.TextSelectorType.PASSWORD))})


async def _intra_find(hass: HomeAssistant, svar: dict) -> tuple[dict, list[dict]] | str:
    """Prøv at logge ind i ForældreIntra – (login, børn) eller en fejlnøgle. Kun skolens egen adresse kontaktes."""
    if not (skole := intra.vaert(svar.get("skole"))):
        return "intra_adresse"
    login = {"skole": skole, "brugernavn": str(svar.get("brugernavn") or "").strip(), "adgangskode": str(svar.get("adgangskode") or "")}
    session = async_create_clientsession(hass, auto_cleanup=False, cookie_jar=aiohttp.CookieJar())
    try:
        k = intra.Klient(session, skole, login["brugernavn"], login["adgangskode"])
        boern = await k.login()
        await k.samtaler(boern[0]["sti"])  # også indbakken skal kunne læses – ellers opdages en ukendt side først i loggen
    except intra.IntraFejl as e:
        return e.kode
    finally:
        session.detach()  # HA's fælles forbindelser må ikke lukkes – kun frigives
    return login, boern


def _schema(hass: HomeAssistant, boern: list[dict], d: dict) -> vol.Schema:
    notify = sorted(f"notify.{s}" for s in hass.services.async_services_for_domain("notify") if s.startswith("mobile_app_"))
    valgfri = lambda k: vol.Optional(k, description={"suggested_value": d.get(k)})  # noqa: E731 – tomt felt må kunne ryddes
    return vol.Schema({
        vol.Required(CONF_BOERN, default=[str(b["id"]) for b in d.get(CONF_BOERN, boern) if any(str(x["id"]) == str(b["id"]) for x in boern)]): sel.SelectSelector(sel.SelectSelectorConfig(
            options=[sel.SelectOptionDict(value=str(b["id"]), label=f"{b['navn']} – {b['institution']}" + (" (ForældreIntra)" if b.get("kilde") == "intra" else ""))
                     for b in boern], multiple=True)),
        vol.Required(CONF_FUNKTIONER, default=list(d.get(CONF_FUNKTIONER, STANDARD_FUNKTIONER))): sel.SelectSelector(sel.SelectSelectorConfig(
            options=list(FUNKTIONER), multiple=True, translation_key="funktioner", mode=sel.SelectSelectorMode.LIST)),
        valgfri(CONF_NOTIFY): sel.SelectSelector(sel.SelectSelectorConfig(options=notify, multiple=True, custom_value=True)),
        vol.Required(CONF_KORTE, default=d.get(CONF_KORTE, True)): sel.BooleanSelector(),
        valgfri(CONF_KALENDER): sel.EntitySelector(sel.EntitySelectorConfig(domain="calendar")),
        valgfri(CONF_AI): sel.EntitySelector(sel.EntitySelectorConfig(domain=["ai_task", "conversation"],
            exclude_entities=["conversation.home_assistant"])),  # HA's egen Assist forstår ikke opgaven – og ville udføre kommandoer i beskeden
        vol.Required(CONF_SKJUL, default=d.get(CONF_SKJUL, False)): sel.BooleanSelector(),
        vol.Required(CONF_PDF, default=d.get(CONF_PDF, False)): sel.BooleanSelector(),
        vol.Required(CONF_BILLEDER, default=d.get(CONF_BILLEDER, False)): sel.BooleanSelector(),
        vol.Required(CONF_RESUME_TID, default=d.get(CONF_RESUME_TID, STANDARD_RESUME_TID)): sel.TimeSelector(),
        valgfri(CONF_IGNORER): sel.TextSelector(),
        valgfri(CONF_AFHENTERE): sel.TextSelector(),
        valgfri(CONF_PERSONER): sel.EntitySelector(sel.EntitySelectorConfig(domain="person", multiple=True)),
        vol.Required(CONF_TEMA, default=d.get(CONF_TEMA, TEMAER[0])): sel.SelectSelector(sel.SelectSelectorConfig(
            options=list(TEMAER), translation_key="tema", mode=sel.SelectSelectorMode.LIST)),
        vol.Required(CONF_SKYGGE, default=d.get(CONF_SKYGGE, True)): sel.BooleanSelector(),
    })


def _gem(hass: HomeAssistant, svar: dict, boern: list[dict]) -> tuple[dict, dict]:
    """Formularen → indstillinger (valgte børn som hele poster) + fejl."""
    valgt = [b for b in boern if str(b["id"]) in svar.get(CONF_BOERN, [])]
    fejl = {} if valgt else {CONF_BOERN: "mindst_et_barn"}
    if str(svar.get(CONF_AI) or "").startswith("conversation.") and styrer(hass, svar[CONF_AI]):
        fejl[CONF_AI] = "styrer"
    return svar | {CONF_BOERN: valgt}, fejl


def _kilder(kilder: list[str], valgt: list[dict]) -> list[str]:
    """Et system uden valgte børn slås fra (ellers fx Aula-kald uden børn)."""
    brugt = {b.get("kilde", "aula") for b in valgt}
    return [k for k in kilder if k in brugt] or kilder


class _Steder:
    """Fælles trin 2: én kortnål pr. institution. Gemt placering → OpenStreetMap → Home Assistants egen placering."""

    hass: HomeAssistant
    _valg: dict

    async def _forslag(self, gamle: dict) -> dict[str, dict]:
        ud: dict[str, dict] = {}
        for b in self._valg[CONF_BOERN]:
            i = b["institution"]
            if b.get("kilde") == "intra":  # afhentningsvagten bygger på Aulas komme/gå
                continue
            if i in ud:
                continue
            fund = gamle.get(i) or await sted.find(self.hass, i, b.get("kommune", ""))
            if not fund:
                self._ikke_fundet.append(i)
            ud[i] = {"radius": sted.RADIUS_M} | (fund or {"latitude": self.hass.config.latitude, "longitude": self.hass.config.longitude})
        return ud

    async def _steder_trin(self, step_id: str, user_input: dict | None, gamle: dict, faerdig) -> ConfigFlowResult:
        if "afhentning" not in self._valg.get(CONF_FUNKTIONER, []) or all(b.get("kilde") == "intra" for b in self._valg[CONF_BOERN]):  # ingen vagt
            return faerdig(self._valg | {CONF_STEDER: gamle})
        if user_input is not None:
            return faerdig(self._valg | {CONF_STEDER: {k: {"latitude": v["latitude"], "longitude": v["longitude"],
                                                           "radius": v.get("radius", sted.RADIUS_M)} for k, v in user_input.items()}})
        self._ikke_fundet: list[str] = []
        forslag = await self._forslag(gamle)
        fundet = [i for i in forslag if i not in self._ikke_fundet]
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id=step_id, data_schema=vol.Schema({vol.Required(i, default=v): sel.LocationSelector(sel.LocationSelectorConfig(radius=True))
                                                     for i, v in forslag.items()}),
            description_placeholders={"institutioner": ", ".join(fundet) or "-", "advarsel": self._advarsel()})

    def _advarsel(self) -> str:
        """Advarslen vises kun, når en institution ikke blev fundet (pladsholdere kan ikke gøres betingede i oversættelserne)."""
        if not self._ikke_fundet:
            return ""
        navne = ", ".join(self._ikke_fundet)
        if self.hass.config.language.startswith("da"):
            return f"\n\n**Ikke fundet: {navne}.** Nålen står ved jeres hjem – I SKAL flytte den hen til institutionen, ellers tror vagten, at hjemmet er institutionen."
        return f"\n\n**Not found: {navne}.** Its pin starts at your home - you MUST move it to the institution, or the guard will think home is the institution."


class PHomeAulaConfigFlow(_Steder, ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._boern: list[dict] = []
        self._voksne: list[int] = []
        self._navne: list[str] = []
        self._valg: dict = {}
        self._kilder: list[str] = []
        self._intra: dict = {}
        self._hentet = False

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Skolens system: Aula, ForældreIntra (eksperimentel) eller begge."""
        if user_input is not None and user_input.get(CONF_KILDER):
            self._kilder = [k for k in KILDER if k in user_input[CONF_KILDER]]
            return await (self.async_step_intra() if "intra" in self._kilder else self.async_step_valg())
        standard = ["aula"] if self.hass.services.has_service(AULA, "api_call") else ["intra"]
        return self.async_show_form(step_id="user", data_schema=_kilde_schema(standard),
                                    errors={CONF_KILDER: "mindst_en_kilde"} if user_input is not None else {})

    async def async_step_intra(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fejl = {}
        if user_input is not None:
            r = await _intra_find(self.hass, user_input)
            if not isinstance(r, str):
                self._intra, self._boern = r[0], r[1]
                return await self.async_step_valg()
            fejl = {"base": r}
        return self.async_show_form(step_id="intra", data_schema=_intra_schema(user_input or {}, True), errors=fejl)

    async def async_step_valg(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self._hentet:
            if "aula" in self._kilder:
                r = await _find(self.hass)
                if isinstance(r, str):
                    return self.async_abort(reason=r)
                aula, self._voksne, self._navne = r
                self._boern = aula + self._boern
            self._hentet = True
        fejl = {}
        if user_input is not None:
            self._valg, fejl = _gem(self.hass, user_input, self._boern)
            kilder = _kilder(self._kilder, self._valg[CONF_BOERN])
            self._valg |= {CONF_KILDER: kilder} | ({CONF_INTRA: self._intra} if "intra" in kilder else {})
            if not fejl:
                return await self.async_step_steder()
        start = {CONF_IGNORER: ", ".join(self._navne)} | (user_input or {})
        if user_input is not None:
            start[CONF_BOERN] = [b for b in self._boern if str(b["id"]) in user_input.get(CONF_BOERN, [])]
        return self.async_show_form(step_id="valg", data_schema=_schema(self.hass, self._boern, start), errors=fejl,
                                    description_placeholders={"boern": ", ".join(b["navn"] for b in self._boern)})

    async def async_step_steder(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._steder_trin("steder", user_input, {}, lambda o: self.async_create_entry(
            title="PHome Aula", data={CONF_VOKSNE: self._voksne}, options=o))

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return Indstillinger()


class Indstillinger(_Steder, OptionsFlow):
    def __init__(self) -> None:
        self._valg: dict = {}
        self._kilder: list[str] = []
        self._intra: dict = {}
        self._intra_boern: list[dict] = []
        self._voksne: list[int] = []

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Skolens system – ForældreIntra kan tilføjes eller fjernes her."""
        if user_input is not None and user_input.get(CONF_KILDER):
            self._kilder = [k for k in KILDER if k in user_input[CONF_KILDER]]
            return await (self.async_step_intra() if "intra" in self._kilder else self.async_step_valg())
        return self.async_show_form(step_id="init", data_schema=_kilde_schema(self.config_entry.options.get(CONF_KILDER, ["aula"])),
                                    errors={CONF_KILDER: "mindst_en_kilde"} if user_input is not None else {})

    async def async_step_intra(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        gemt = self.config_entry.options.get(CONF_INTRA) or {}
        a = getattr(self.config_entry, "runtime_data", None)
        fejl = {}
        if user_input is not None:
            samme = intra.vaert(user_input.get("skole")) == gemt.get("skole") and str(user_input.get("brugernavn") or "").strip() == gemt.get("brugernavn")
            kendte = [b for b in self.config_entry.options[CONF_BOERN] if b.get("kilde") == "intra"]
            if not user_input.get("adgangskode") and gemt and not samme:
                fejl = {"base": "intra_kode_kraeves"}  # den gemte adgangskode sendes aldrig til en anden skole eller bruger
            elif not user_input.get("adgangskode") and samme and kendte and not getattr(a, "intra_fejl", ""):
                self._intra, self._intra_boern = gemt, kendte  # intet ændret og intet stop: ingen nyt login (skolen kan være nede)
                return await self.async_step_valg()
            else:
                r = await _intra_find(self.hass, user_input | {"adgangskode": user_input.get("adgangskode") or gemt.get("adgangskode", "")})
                if not isinstance(r, str):
                    self._intra, self._intra_boern = r
                    if hasattr(a, "intra_ok") and r[0] == gemt:  # kun når det afprøvede login er det gemte (ellers ved gem → genindlæsning)
                        await a.intra_ok()  # login virker igen: stop og reparation ophæves med det samme
                    return await self.async_step_valg()
                fejl = {"base": r}
        return self.async_show_form(step_id="intra", data_schema=_intra_schema(user_input or gemt, not gemt), errors=fejl)

    async def async_step_valg(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        gamle = self.config_entry.options[CONF_BOERN]
        boern = list(self._intra_boern)
        if "aula" in self._kilder:
            r = await _find(self.hass)
            if r == "aula_mangler" and "aula" not in self.config_entry.options.get(CONF_KILDER, ["aula"]):
                return self.async_abort(reason="aula_mangler")  # Aula tilføjes, men integrationen findes ikke: ellers står alt stille
            boern = (r[0] if not isinstance(r, str) else [b for b in gamle if b.get("kilde") != "intra"]) + boern  # Aula nede: de kendte børn
            self._voksne = r[1] if not isinstance(r, str) else list(self.config_entry.options.get(CONF_VOKSNE) or [])  # opslag bruger dem
        fejl = {}
        if user_input is not None:
            self._valg, fejl = _gem(self.hass, user_input, boern)
            kilder = _kilder(self._kilder, self._valg[CONF_BOERN])
            self._valg |= {CONF_KILDER: kilder} | ({CONF_INTRA: self._intra} if "intra" in kilder else {}) | (
                {CONF_VOKSNE: self._voksne} if self._voksne else {})
            if not fejl:
                return await self.async_step_ikoner()
        start = dict(self.config_entry.options) | (user_input or {})  # en fejl i formularen nulstiller ikke det, der er tastet
        if user_input is not None:
            start[CONF_BOERN] = [b for b in boern if str(b["id"]) in user_input.get(CONF_BOERN, [])]
        return self.async_show_form(step_id="valg", data_schema=_schema(self.hass, boern, start), errors=fejl)

    async def async_step_ikoner(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Én emoji pr. barn (feltet hedder barnets navn). Forslaget gættes ud fra stuen; tomt felt = forbogstavet."""
        boern = self._valg[CONF_BOERN]
        gemt = self.config_entry.options.get(CONF_IKONER) or {}
        nu = {str(b["id"]): gemt.get(str(b["id"]), tolk.gaet_ikon(b.get("gruppe", ""))) for b in boern}
        navne = [b["navn"] for b in boern]  # samme navn to gange (fx skole + SFO): institutionen skiller dem ad
        felt = {str(b["id"]): b["navn"] if navne.count(b["navn"]) == 1 else f"{b['navn']} – {b['institution']}" for b in boern}
        fejl = {}
        if user_input is not None:
            valgt = {i: str(user_input.get(f) or "").strip() for i, f in felt.items()}
            fejl = {felt[i]: "ikke_emoji" for i, v in valgt.items() if len(v) > 8 or any(c.isalnum() for c in v)}  # tekst løber ud af cirklen
            if not fejl:
                self._valg[CONF_IKONER] = valgt
                return await self.async_step_samvaer()
            nu = valgt
        return self.async_show_form(step_id="ikoner", errors=fejl, data_schema=vol.Schema({
            vol.Optional(f, description={"suggested_value": nu[i]}): sel.TextSelector() for i, f in felt.items()}))

    async def async_step_samvaer(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Delebørn (valgfrit): hvilke børn, og hvad der kun skal ske på dagene hos mig."""
        gemt = self.config_entry.options.get(CONF_SAMVAER) or {}
        boern = self._valg[CONF_BOERN]
        if user_input is not None:
            self._sv_boern = [b for b in boern if str(b["id"]) in user_input.get("deleboern", [])]
            self._sv_advaret: dict = {}
            self._valg[CONF_SAMVAER] = {"boern": {}, "funktioner": {f: user_input.get(f, "altid") for f in SAMVAER_FUNKTIONER},
                                        "haster": bool(user_input.get("haster", True))} if self._sv_boern else {}
            return await self.async_step_samvaer_barn()
        valgt = [str(b["id"]) for b in boern if str(b["id"]) in (gemt.get("boern") or {})]
        fv = gemt.get("funktioner") or {}
        standard = {"beskeder": "mine_foer", "paamindelser": "mine_foer", "panel": "altid", "fremmoede": "altid"}
        kun_dag = ("afhentning", "fremmoede")  # "dagen før" giver ingen mening her (den anden forælder henter)
        return self.async_show_form(step_id="samvaer", data_schema=vol.Schema({
            vol.Optional("deleboern", description={"suggested_value": valgt}): sel.SelectSelector(sel.SelectSelectorConfig(  # kan ryddes
                options=[sel.SelectOptionDict(value=str(b["id"]), label=_navn(b, boern)) for b in boern], multiple=True)),
            **{vol.Required(f, default=fv.get(f, standard.get(f, "mine")) if f not in kun_dag or fv.get(f) != "mine_foer" else "mine"):
               sel.SelectSelector(sel.SelectSelectorConfig(options=list(SAMVAER_VALG[:2] if f in kun_dag else SAMVAER_VALG),
                                                           translation_key="samvaer_valg", mode=sel.SelectSelectorMode.DROPDOWN))
               for f in SAMVAER_FUNKTIONER},
            vol.Required("haster", default=gemt.get("haster", True)): sel.BooleanSelector()}))

    async def _samvaer_dage(self, c: dict) -> bool:
        """Giver kalender + ord mindst én dag de næste 21 dage? (Kan kalenderen ikke læses: ja – så advares der ikke.)"""
        try:
            r = await self.hass.services.async_call("calendar", "get_events", {"entity_id": c["kalender"], "duration": {"days": 21}},
                                                    blocking=True, return_response=True)
        except Exception:  # noqa: BLE001
            return True
        i_dag = dt_util.now().date()
        return bool(tolk.samvaer_dage(((r or {}).get(c["kalender"]) or {}).get("events", []), c["ord"], i_dag, i_dag + timedelta(days=21)))

    async def async_step_samvaer_barn(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ét trin pr. delebarn: hvordan ved PHome Aula, hvornår barnet er hos mig?"""
        if not self._sv_boern:
            return await self.async_step_steder()
        b = self._sv_boern[0]
        gemt = ((self.config_entry.options.get(CONF_SAMVAER) or {}).get("boern") or {}).get(str(b["id"])) or {}
        fejl = {}
        if user_input is not None:
            c = {"kilde": user_input.get("kilde", "kalender")}
            if c["kilde"] == "kalender" and user_input.get("kalender"):
                c |= {"kalender": user_input["kalender"], "ord": str(user_input.get("ord") or "").strip()}
                if c != self._sv_advaret and not await self._samvaer_dage(c):  # ordet giver ingen dage: sig det én gang (så kan det gemmes)
                    fejl, self._sv_advaret = {"base": "samvaer_ingen_dage"}, c
            elif c["kilde"] == "rytme" and user_input.get("start") and int(user_input.get("hos") or 0) > 0:
                c |= {"start": str(user_input["start"]), "hos": int(user_input["hos"]), "vaek": int(user_input.get("vaek") or 0)}
            elif c["kilde"] == "entitet" and user_input.get("entitet"):
                c |= {"entitet": user_input["entitet"]}
            else:
                fejl = {"base": f"samvaer_{c['kilde']}"}
            if not fejl:
                self._valg[CONF_SAMVAER]["boern"][str(b["id"])] = c
                self._sv_boern.pop(0)
                return await self.async_step_samvaer_barn()
            gemt = gemt | dict(user_input)
        valgfri = lambda k, v=None: vol.Optional(k, description={"suggested_value": gemt.get(k, v)})  # noqa: E731
        return self.async_show_form(step_id="samvaer_barn", errors=fejl, description_placeholders={"barn": _navn(b, self._valg[CONF_BOERN])},
                                    data_schema=vol.Schema({
            vol.Required("kilde", default=gemt.get("kilde", "kalender")): sel.SelectSelector(sel.SelectSelectorConfig(
                options=list(SAMVAER_KILDER), translation_key="samvaer_kilde", mode=sel.SelectSelectorMode.LIST)),
            valgfri("kalender"): sel.EntitySelector(sel.EntitySelectorConfig(domain="calendar")),
            valgfri("ord", b["fornavn"]): sel.TextSelector(),
            valgfri("start"): sel.DateSelector(),
            vol.Optional("hos", default=int(gemt.get("hos", 7))): sel.NumberSelector(sel.NumberSelectorConfig(min=1, max=28, mode=sel.NumberSelectorMode.BOX)),
            vol.Optional("vaek", default=int(gemt.get("vaek", 7))): sel.NumberSelector(sel.NumberSelectorConfig(min=0, max=28, mode=sel.NumberSelectorMode.BOX)),
            valgfri("entitet"): sel.EntitySelector(sel.EntitySelectorConfig(domain=["input_boolean", "schedule", "binary_sensor", "switch"])),
        }))

    async def async_step_steder(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._steder_trin("steder", user_input, self.config_entry.options.get(CONF_STEDER) or {},
                                       lambda o: self.async_create_entry(data=o))
