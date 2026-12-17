"""Vedhæftede filer fra Aula: hentes i hukommelsen og gemmes aldrig. PDF-tekst læses her i Home Assistant."""
from __future__ import annotations

import asyncio
import io
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import tolk

_LOGGER = logging.getLogger(__name__)
MAKS_BYTES = 10 * 1024 * 1024
MAKS_PDF, MAKS_BILLEDER, MAKS_SIDER, MAKS_TEGN = 3, 4, 10, 6000
MINDST_TEGN = 20  # mindre tekst end det: PDF'en er et scannet billede
_MAGI = ((b"%PDF", "application/pdf"), (b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))


def mime(data: bytes) -> str:
    """Filtypen ud fra indholdet – navnet kan være forkert. "" = ukendt."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return next((m for start, m in _MAGI if data.startswith(start)), "")


def pdf_tekst(data: bytes) -> str:
    """Teksten i en PDF ("" for en scannet, låst eller ødelagt fil). Kører uden for HA's hovedtråd."""
    from pypdf import PdfReader  # noqa: PLC0415 – indlæses kun, når en PDF skal læses
    dele: list[str] = []
    for side in PdfReader(io.BytesIO(data)).pages[:MAKS_SIDER]:
        dele.append(side.extract_text() or "")
        if sum(map(len, dele)) >= MAKS_TEGN:
            break
    return tolk.formateret_tekst("\n".join(dele))[:MAKS_TEGN]


async def _hent(hass: HomeAssistant, url: str) -> bytes:
    """Kun https hos aula.dk (tjekket i tolk.filer), ingen omdirigering, loft på størrelsen."""
    async with async_get_clientsession(hass).get(url, allow_redirects=False) as r:
        if r.status != 200:
            raise ValueError(f"HTTP {r.status}")
        data = bytearray()
        async for del_ in r.content.iter_chunked(65536):
            data += del_
            if len(data) > MAKS_BYTES:
                raise ValueError("for stor")
        return bytes(data)


async def laes(hass: HomeAssistant, filer: list[dict], pdf: bool, billeder: bool) -> tuple[list[dict], list[tuple[str, bytes]]]:
    """→ (filerne som {navn, tekst} til panel og AI – uden adresser, [(mime, indhold)] til AI'en).
    En fil, der ikke kan læses, stopper aldrig beskeden: så står kun navnet."""
    ud, bil, antal = [], [], 0
    for f in filer:
        d = {"navn": f["navn"], "tekst": ""}
        ud.append(d)
        er_pdf = f["slags"] == "pdf"
        if not f["url"] or not (pdf and antal < MAKS_PDF if er_pdf else f["slags"] == "billede" and billeder and len(bil) < MAKS_BILLEDER):
            continue
        antal += er_pdf
        try:
            async with asyncio.timeout(30):  # shortcut: en PDF, der er gået i gang, læses færdig i baggrunden (højst 10 sider)
                data = await _hent(hass, f["url"])
                type_ = mime(data)
                if er_pdf and type_ == "application/pdf":
                    tekst = await hass.async_add_executor_job(pdf_tekst, data)
                    d["tekst"] = tekst if len(tekst) >= MINDST_TEGN else ""
                if billeder and len(bil) < MAKS_BILLEDER and not d["tekst"] and (type_.startswith("image/") or (er_pdf and type_)):
                    bil.append((type_, data))  # billede, eller en scannet PDF uden tekst
                    d["ai"] = True
        except Exception as e:  # noqa: BLE001 – kun fejltypen: aiohttp skriver den signerede adresse i fejlteksten
            _LOGGER.warning("PHome Aula: en vedhæftet fil kunne ikke læses (%s)", type(e).__name__)
    return ud, bil
