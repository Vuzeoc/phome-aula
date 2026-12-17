"""Diagnostik-download (Indstillinger → Enheder og tjenester → PHome Aula → ⋮ → Download diagnostik) til fejlrapporter.

Kun det, der står her, kommer med – tal, indstillinger og tilstande. Aldrig navne, beskeder, institutioner, steder,
personer eller entitets-id'er (Aulas sensorer bærer barnets og institutionens navn) – og aldrig ForældreIntra-adresse, brugernavn eller adgangskode.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (AULA, CONF_AFHENTERE, CONF_IGNORER, CONF_KALENDER, CONF_NOTIFY, CONF_PERSONER,
                    CONF_RESUME_TID, CONF_STEDER, CONF_TEMA, CONF_VOKSNE, FUNKTIONER)


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    if (a := getattr(entry, "runtime_data", None)) is None:  # ikke indlæst (fx Aula mangler): det, der kan ses uden
        return {"indlaest": False, "aula_api_call": hass.services.has_service(AULA, "api_call"),
                "kilder": list((entry.data | entry.options).get("kilder", ["aula"]))}
    o = a.o
    besked = hass.states.get(a.besked_sensor)
    boern = []
    for b in a.boern:
        s = (eid := a.barn_sensor(b["id"])) and hass.states.get(eid)
        boern.append({"sensor": bool(eid), "tilstand": (s.state if s.state != "Syg" else "skjult") if s else None,  # sygdom er helbredsdata
                      "komme_gaa": bool(s and s.attributes.get("institutionProfileId"))})
    return {
        "kilder": [k for k in ("aula", "intra") if (k == "aula" and a.aula) or (k == "intra" and a.intra_boern)],
        "aula_api_call": hass.services.has_service(AULA, "api_call"),
        "foraeldreintra": {"boern": len(a.intra_boern), "fejl": a.intra_fejl, "set": a.intra.diag if a.intra else {},
                           "boern_med_udgangspunkt": len(a.t.get("fi") or {}), "stoppet": bool(a.t.get("fi_stop"))} if a.intra_boern else None,
        "besked_sensor": besked.state if besked else None,
        "samvaer": {"boern": len(a.samvaer.get("boern") or {}), "kilder": sorted({c.get("kilde", "") for c in (a.samvaer.get("boern") or {}).values()}),
                    "funktioner": a.samvaer.get("funktioner") or {}, "haster": a.samvaer.get("haster")} if a.samvaer else None,
        "indstillinger": {"funktioner": [f for f in FUNKTIONER if a.har(f)],
                          "skygge": a.skygge, "tema": o.get(CONF_TEMA), "resume_tid": o.get(CONF_RESUME_TID), "ai": bool(a.ai), "skjul_navne": a.skjul_navne,
                          "korte_beskeder": a.korte, "laes_pdf": a.laes_pdf, "laes_billeder": a.laes_billeder, "ai_kan_se_billeder": a.ai_kan_se,
                          "kalender": bool(o.get(CONF_KALENDER)), "telefoner": len(o.get(CONF_NOTIFY) or []),
                          "voksne": len(o.get(CONF_VOKSNE) or []), "steder": len(o.get(CONF_STEDER) or {}),
                          "personer": len(o.get(CONF_PERSONER) or []), "ignorer": bool(o.get(CONF_IGNORER)),
                          "afhentere": bool(o.get(CONF_AFHENTERE))},
        "boern": boern,
        "data": {k: len(v) for k, v in a.v.items() if isinstance(v, (list, dict))},
        "tilstand": {"foerste": a.t.get("foerste"), "behandlede_opslag": len(a.t.get("set_ids") or []),
                     "resume_dato": a.t.get("resume_dato"), "uge_dato": a.t.get("uge_dato")},
        "ai_fejl": bool(a.ai_fejl),  # teksten kan gengive beskedens indhold
        "stoppet": a.stoppet,
    }
