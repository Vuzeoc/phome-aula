"""Institutionens placering: findes én gang ved opsætningen i OpenStreetMap (Nominatim) ud fra navn og kommune fra Aula,
og bekræftes på et kort. Kun institutionens navn og kommune sendes – aldrig børnenes eller jeres data eller position."""
from __future__ import annotations

import asyncio
import logging
import math

import aiohttp

_LOGGER = logging.getLogger(__name__)
URL = "https://nominatim.openstreetmap.org/search"
NAVN = "PHomeAula (Home Assistant integration)"  # Nominatims regler: et program skal kunne kendes på sit navn
RADIUS_M = 150  # standard: så tæt på institutionen tæller som "ved institutionen"
TYPER = ("kindergarten", "school", "childcare", "college")
FYLD = ("børnehave", "vuggestue", "dagtilbud", "skole", "sfo", "fritidshjem", "afdeling")


def afstand(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    """Meter mellem to punkter (haversine)."""
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    d = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b_lon - a_lon) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(d))


def vaelg(svar: object, hjem: tuple[float, float] | None = None) -> dict | None:
    """Nominatim-svar → {latitude, longitude}. Børnehaver/skoler foretrækkes, og blandt dem den nærmeste hjemmet
    (navne som "Solsikken" findes mange steder i landet)."""
    liste = []
    for x in svar if isinstance(svar, list) else []:
        try:
            liste.append((x.get("type") not in TYPER, float(x["lat"]), float(x["lon"])))
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    if not liste:
        return None
    _, la, lo = min(liste, key=lambda t: (t[0], afstand(hjem[0], hjem[1], t[1], t[2]) if hjem else 0))
    return {"latitude": la, "longitude": lo}


def soegninger(navn: str, kommune: str) -> list[str]:
    """Fuldt navn + kommune, så navnet uden 'børnehave/skole …' + kommune, så kun navnet."""
    kort = " ".join(o for o in navn.split() if o.lower().strip(",.-") not in FYLD).strip() or navn
    k = f", {kommune}" if kommune else ""
    return list(dict.fromkeys([f"{navn}{k}", f"{kort}{k}", navn]))


async def find(hass, navn: str, kommune: str) -> dict | None:  # kaldes højst én gang i sekundet (Nominatims regler)
    """Institutionens placering – None, hvis den ikke findes (så vælges den på kortet)."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession  # (her, så tolk-testene kan køre uden HA)
    session = async_get_clientsession(hass)
    hjem = (hass.config.latitude, hass.config.longitude)  # bruges kun lokalt til at vælge – sendes ikke
    for q in soegninger(navn, kommune):
        await asyncio.sleep(1.1)  # Nominatim: højst én forespørgsel i sekundet (også mellem institutioner)
        try:
            async with asyncio.timeout(15):
                async with session.get(URL, params={"q": q, "countrycodes": "dk", "format": "jsonv2", "limit": 10},
                                       headers={"User-Agent": NAVN}) as r:
                    svar = await r.json(content_type=None) if r.status == 200 else None
        except (TimeoutError, aiohttp.ClientError, ValueError) as e:
            _LOGGER.debug("PHome Aula: institutionen kunne ikke slås op: %r", e)
            return None
        if fund := vaelg(svar, hjem):
            return fund
    return None
