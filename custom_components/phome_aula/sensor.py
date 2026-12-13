"""sensor.phome_aula: kommende aftaler (tilstand) + alt, panelet viser (attributter)."""
from __future__ import annotations

import copy

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import tolk
from .const import BESKED_SENSOR, CONF_AI, CONF_KALENDER, CONF_RESUME_TID, CONF_TEMA, FUNKTIONER, STANDARD_RESUME_TID, TEMAER


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add([Status(entry.runtime_data)])


class Status(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "status"
    _attr_icon = "mdi:school-outline"
    _attr_native_unit_of_measurement = "aftaler"
    # lister og tekster: panelet får dem, men de gemmes ikke i historikken
    _unrecorded_attributes = frozenset({"boern", "besked", "seneste", "resume", "aftaler", "samtaler", "opslag", "indstillinger", "tider", "ferie", "lukket", "skole", "uge", "fridage"})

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
        a, o = self.a, self.a.o
        m = self.hass.states.get(BESKED_SENSOR)
        besked = ({"emne": tolk.ren(m.attributes.get("subject")), "afsender": tolk.ren(m.attributes.get("sender")),
                   "tekst": tolk.ren(m.attributes.get("text"))[:600]} if m and m.state == "on" else None)
        return copy.deepcopy({
            "boern": a.status(med_intra=True),
            "besked": besked, "seneste": a.t["seneste"], "resume": a.t["resume"],
            "aftaler": a.v["aftaler"], "samtaler": a.v["samtaler"], "opslag": a.v["opslag"] if a.har("opslag") else [],
            "opdateret": a.v.get("opdateret"),
            "tider": {b["fornavn"]: a.v["tider"].get(b["id"], []) for b in a.boern} if a.har("fremmoede") else {},
            "ferie": [f | {"barn": next((b["fornavn"] for b in a.boern if b["id"] == f["barn"]), "")} for f in a.v["ferie"]] if a.har("ferie") else [],
            "lukket": a.v["lukket"] if a.har("ferie") else [],
            "fridage": tolk.fridage(dt_util.now().date(), 21, a.v.get("lukket", [])) if a.har("helligdage") else [],
            "skole": a.skole(), "uge": a.t["uge"] if a.har("skole") else {},
            "indstillinger": {"skygge": a.skygge, "ai": bool(o.get(CONF_AI)), "kalender": o.get(CONF_KALENDER),
                              "funktioner": [f for f in FUNKTIONER if a.har(f)], "resume": a.har("resume") and bool(o.get(CONF_AI)),
                              "resume_tid": str(o.get(CONF_RESUME_TID) or STANDARD_RESUME_TID)[:5], "ai_fejl": a.ai_fejl,
                              "tema": o.get(CONF_TEMA) if o.get(CONF_TEMA) in TEMAER else TEMAER[0]},
        })
