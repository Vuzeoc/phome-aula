"""Billeder til AI'en: HA's AI Task tager kun vedhæftninger som mediekilder. Et billede findes her kun i hukommelsen,
under et tilfældigt navn og kun, mens AI-kaldet kører (HA lægger det selv kort i en midlertidig fil under kaldet). Intet kan ses i mediebrowseren."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from secrets import token_urlsafe

from homeassistant.components.media_player import MediaClass
from homeassistant.components.media_source import BrowseMediaSource, MediaImage, MediaSource, MediaSourceItem, PlayMedia, Unresolvable
from homeassistant.core import HomeAssistant

from .const import DOMAIN

NOEGLE = f"{DOMAIN}_billeder"


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    return Billeder(hass)


@contextmanager
def laan(hass: HomeAssistant, billeder: list[tuple[str, bytes]]) -> Iterator[list[dict]]:
    """Vedhæftninger til ai_task.generate_data – fjernet igen, når kaldet er slut."""
    lager = hass.data.setdefault(NOEGLE, {})
    nye = {token_urlsafe(16): b for b in billeder}
    lager.update(nye)
    try:
        yield [{"media_content_id": f"media-source://{DOMAIN}/{n}", "media_content_type": m} for n, (m, _) in nye.items()]
    finally:
        for n in nye:
            lager.pop(n, None)


class Billeder(MediaSource):
    name = "PHome Aula"

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_get_media_image(self, item: MediaSourceItem) -> MediaImage | None:
        b = self.hass.data.get(NOEGLE, {}).get(item.identifier)
        return MediaImage(content=b[1], mime_type=b[0]) if b else None

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        raise Unresolvable("PHome Aula har ingen medier at afspille")

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        return BrowseMediaSource(domain=DOMAIN, identifier=None, media_class=MediaClass.APP, media_content_type="", title="PHome Aula",
                                 can_play=False, can_expand=True, children=[])
