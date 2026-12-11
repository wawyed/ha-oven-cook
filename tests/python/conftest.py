from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

DOMAIN = "oven_cook"
POWER = "sensor.test_power"
DATA = {
    "name": "Oven", "power_sensor": POWER, "phones": [], "click_page": "", "notify_on": True,
    "heat_w": 1500, "cut_w": 300, "off_w": 60,
}


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    yield


class Oven:
    def __init__(self, hass, freezer):
        self.hass, self.freezer, self.events = hass, freezer, []
        self.entry = None

    async def load(self, **data):
        self.entry = MockConfigEntry(domain=DOMAIN, title=data.get("name", "Oven"), data={**DATA, **data})
        self.entry.add_to_hass(self.hass)
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self._listen()
        return self

    def _listen(self):
        self.coordinator.async_add_event_listener(self.events.append)

    @property
    def coordinator(self):
        return self.entry.runtime_data

    async def set_power(self, value, unit="W", sensor=POWER):
        self.hass.states.async_set(sensor, str(value), {"unit_of_measurement": unit, "device_class": "power"})
        await self.hass.async_block_till_done()

    async def advance(self, seconds):
        self.freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(self.hass, dt_util.utcnow())
        await self.hass.async_block_till_done()

    async def command(self, name, **kwargs):
        done = await self.coordinator.async_command(name, **kwargs)
        await self.hass.async_block_till_done()
        return done

    async def preheat(self, minutes=8):
        await self.set_power(2400)
        await self.advance(180)
        await self.advance(minutes * 60 - 180)
        await self.set_power(150)

    async def reload(self):
        assert await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.hass.async_block_till_done()
        self._listen()


@pytest.fixture
async def oven(hass, freezer):
    return await Oven(hass, freezer).load()
