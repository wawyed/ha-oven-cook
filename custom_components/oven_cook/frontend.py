"""Serves the card and loads it on every page, so no dashboard resource is needed."""

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

CARD = "oven-cook-card.js"
URL = f"/{DOMAIN}/{CARD}"


async def async_register_card(hass: HomeAssistant) -> None:
    version = (await async_get_integration(hass, DOMAIN)).version
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL, str(Path(__file__).parent / "frontend" / CARD), True)]
    )
    add_extra_js_url(hass, f"{URL}?v={version}")
