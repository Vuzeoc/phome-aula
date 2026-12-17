"""sensor.phome_aula: antal kommende aftaler. Panelets data (navne, beskeder, opslag) hentes med websocket-kommandoen
phome_aula/data – de ligger ikke i sensorens attributter, hvor alle med adgang til tilstande (også AI-agenter) kunne læse dem."""
from __future__ import annotations

import copy
from datetime import date

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import tolk
from .const import CONF_AI, CONF_KALENDER, CONF_RESUME_TID, CONF_TEMA, FUNKTIONER, STANDARD_RESUME_TID, TEMAER


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add([Status(entry.runtime_data)])


class Status(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "status"
    _attr_icon = "mdi:school-outline"
    _attr_native_unit_of_measurement = "aftaler"
    _unrecorded_attributes = frozenset({"version"})

    def __init__(self, a) -> None:
        self.a = a
        self._attr_unique_id = f"{a.entry.entry_id}_status"
        self.entity_id = "sensor.phome_aula"

    async def async_added_to_hass(self) -> None:
        self.a.lyttere.append(self.async_write_ha_state)
        self.async_on_remove(lambda: self.a.lyttere.remove(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        return len(self.a.v["aftaler"])

    @property
    def extra_state_attributes(self) -> dict:
        return {"opdateret": self.a.v.get("opdateret"), "version": self.a.version}  # version: panelet henter data igen, når den ændrer sig


def panel_data(a) -> dict:
    """Alt, panelet viser – kun til websocket-kommandoen phome_aula/data (kræver et logget ind HA-login)."""
    o = a.o
    m = a.hass.states.get(a.besked_sensor)
    besked = ({"emne": tolk.ren(m.attributes.get("subject")), "afsender": tolk.ren(m.attributes.get("sender")),
               "tekst": tolk.ren(m.attributes.get("text"))[:600]} if m and m.state == "on" else None)
    beskeder = tolk.husk_beskeder(a.t["beskeder"], None, dt_util.now())
    if besked:  # står den ulæste besked på listen, mærkes den dér i stedet for at blive vist to gange
        fp = tolk.fingeraftryk(m.attributes.get("subject"), m.attributes.get("sender"), m.attributes.get("text"))
        if any(b["id"] == fp for b in beskeder):
            beskeder, besked = [b | {"ulaest": True} if b["id"] == fp else b for b in beskeder], None
    # delebørn: aftaler og skoledata kun på dagene hos mig; et fornavn kan høre til flere profiler (skole + SFO) – mindst én tilladt
    fornavn: dict[str, list[dict]] = {}
    for b in a.alle_boern:
        fornavn.setdefault(b["fornavn"], []).append(b)
    aftaler = [x for x in a.v["aftaler"] if not (bs := [b for n in x.get("boern") or [x.get("barn")] for b in fornavn.get(n, [])])
               or a.tillad("panel", bs, _dato(x.get("dato")))]
    skole = {n: d for n, d in a.skole().items() if a.tillad("panel", fornavn.get(n, []))}
    # komme/gå kan også følge samværet: status som "ikke relevant", planlagte tider kun på mine dage
    boern = [x if a.tillad("fremmoede", [b]) else x | {"status": "n/a", "ind": None, "ud": None, "exit_with": None}
             for b, x in zip(a.boern + a.intra_boern, a.status(med_intra=True))]
    tider = {b["fornavn"]: [t for t in a.v["tider"].get(b["id"], []) if a.tillad("fremmoede", [b], _dato(t.get("dato")))]
             for b in a.boern} if a.har("fremmoede") else {}
    return copy.deepcopy({
        "boern": boern,
        "besked": besked, "beskeder": beskeder, "resume": a.t["resume"],
        "aftaler": aftaler, "samtaler": a.v["samtaler"], "opslag": a.v["opslag"] if a.har("opslag") else [],
        "opdateret": a.v.get("opdateret"),
        "tider": tider,
        "ferie": [f | {"barn": next((b["fornavn"] for b in a.boern if b["id"] == f["barn"]), "")} for f in a.v["ferie"]] if a.har("ferie") else [],
        "lukket": a.v["lukket"] if a.har("ferie") else [],
        "fridage": tolk.fridage(dt_util.now().date(), 21, a.v.get("lukket", [])) if a.har("helligdage") else [],
        "skole": skole, "uge": a.t["uge"] if a.har("skole") else {},
        "indstillinger": {"skygge": a.skygge, "ai": bool(o.get(CONF_AI)), "kalender": o.get(CONF_KALENDER),
                          "funktioner": [f for f in FUNKTIONER if a.har(f)], "resume": a.har("resume") and bool(o.get(CONF_AI)),
                          "resume_tid": str(o.get(CONF_RESUME_TID) or STANDARD_RESUME_TID)[:5], "ai_fejl": a.ai_fejl,
                          "tema": o.get(CONF_TEMA) if o.get(CONF_TEMA) in TEMAER else TEMAER[0], "aula": bool(a.aula)},
    })


def _dato(v: object):
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None
