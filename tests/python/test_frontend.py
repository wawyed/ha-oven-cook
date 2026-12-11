import json
from pathlib import Path

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

from .conftest import Oven

ROOT = Path(__file__).parents[2]
VERSION = json.loads((ROOT / "custom_components/oven_cook/manifest.json").read_text())["version"]


async def test_versions_match():
    assert json.loads((ROOT / "package.json").read_text())["version"] == VERSION


async def test_the_card_is_served_and_registered_once_for_two_ovens(hass, hass_client, freezer):
    await Oven(hass, freezer).load()
    await Oven(hass, freezer).load(name="Small oven")
    urls = [u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "oven-cook" in u]
    assert urls == [f"/oven_cook/oven-cook-card.js?v={VERSION}"]
    client = await hass_client()
    response = await client.get(urls[0])
    assert response.status == 200
    assert "oven-cook-card" in await response.text()
