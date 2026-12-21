"""PHome Aula – familiens Aula i Home Assistant: AI-læste beskeder, aftaler, dagens resumé og afhentning (domæne: phome_aula).
Bygger oven på Aula-integrationen (scaarup/aula) og bruger kun dens entiteter og tjenesten aula.api_call."""
from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, ServiceCall, callback, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import AULA, CONF_KILDER, DOMAIN
from .koordinator import Aula

HER = Path(__file__).parent
STI = f"/{DOMAIN}_static"
PANEL = "phome-aula"
PLATFORMS = ["sensor"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _aula(hass: HomeAssistant) -> Aula:
    e = hass.config_entries.async_loaded_entries(DOMAIN)
    if not e:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ikke_klar")
    return e[0].runtime_data


@websocket_api.websocket_command({vol.Required("type"): "phome_aula/data"})
@callback
def ws_data(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Panelets data – kun for et logget ind HA-login (ikke i sensorens attributter, hvor AI-agenter med tilstandsadgang kan læse dem)."""
    if not (e := hass.config_entries.async_loaded_entries(DOMAIN)):
        connection.send_error(msg["id"], "ikke_klar", "PHome Aula er ikke startet")
        return
    from .sensor import panel_data  # noqa: PLC0415
    connection.send_result(msg["id"], panel_data(e[0].runtime_data))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    websocket_api.async_register_command(hass, ws_data)
    async def resume(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).dagens_resume(tvang=True, proev=call.data["proev"])

    async def proev_besked(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).behandl(call.data.get("afsender", ""), call.data.get("emne", ""), call.data["tekst"], proev=True)

    async def synk(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).synk(proev=call.data["proev"])

    async def opslag(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).hent_opslag(proev=call.data["proev"])

    async def intra_hent(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).hent_intra(proev=call.data["proev"])

    async def uge(call: ServiceCall) -> ServiceResponse:
        return await _aula(hass).ugens_overblik(tvang=True, proev=call.data["proev"])

    proev = vol.Schema({vol.Optional("proev", default=False): cv.boolean})
    hass.services.async_register(DOMAIN, "ugens_overblik", uge, proev, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "dagens_resume", resume, proev, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "synk_kalendere", synk, proev, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "hent_opslag", opslag, proev, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "hent_foraeldreintra", intra_hent, proev, SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "proev_besked", proev_besked, vol.Schema({
        vol.Optional("afsender", default=""): cv.string, vol.Optional("emne", default=""): cv.string, vol.Required("tekst"): cv.string}),
        SupportsResponse.ONLY)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Aula ikke startet (endnu) – med begge systemer kører ForældreIntra videre, og Aula-kaldene giver bare intet, til Aula er oppe
    if (entry.data | entry.options).get(CONF_KILDER, ["aula"]) == ["aula"] and not hass.services.has_service(AULA, "api_call"):
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="aula_mangler")
    a = Aula(hass, entry)
    await a.start()
    entry.runtime_data = a
    entry.async_on_unload(entry.add_update_listener(_genindlaes))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await _panel(hass)
    return True


async def _panel(hass: HomeAssistant) -> None:
    """Sidepanelet. Versionen i adressen henter den nye fil efter en opdatering."""
    if "frontend" not in hass.config.components or getattr(hass, "http", None) is None:  # (findes altid i en rigtig HA, ikke i testene)
        return
    if not hass.data.get(STI):
        await hass.http.async_register_static_paths([StaticPathConfig(STI, str(HER / "www"), cache_headers=False)])
        hass.data[STI] = True
    version = (await async_get_integration(hass, DOMAIN)).version
    frontend.async_remove_panel(hass, PANEL, warn_if_unknown=False)
    await panel_custom.async_register_panel(hass, frontend_url_path=PANEL, webcomponent_name="phome-aula-panel", sidebar_title="Aula",
                                            sidebar_icon="mdi:school-outline", module_url=f"{STI}/phome-aula-panel.js?v={version}", config={})


async def _genindlaes(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    async with entry.runtime_data._laas:  # noqa: SLF001 – en besked, der behandles, gøres færdig (og sendes) først
        entry.runtime_data.stoppet = True  # kørsler, der venter, sender og gemmer ikke mere – de tages igen ved næste start
        ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok and "frontend" in hass.config.components:
        frontend.async_remove_panel(hass, PANEL, warn_if_unknown=False)
    if not ok:  # kunne ikke fjernes: kører videre. Ellers forbliver den gamle stoppet, så kørsler i gang ikke sender eller gemmer
        entry.runtime_data.stoppet = False
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Fjernet: glem behandlede beskeder/opslag, så en ny installation starter forfra."""
    await Store(hass, 1, f"{DOMAIN}.tilstand").async_remove()
    for i in ("intra_login", "intra_forbindelse"):
        ir.async_delete_issue(hass, DOMAIN, i)
