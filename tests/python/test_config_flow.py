import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DATA, DOMAIN, POWER


async def start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


def field(schema, name):
    return next((k, v) for k, v in schema.schema.items() if k == name)


async def test_defaults_create_an_entry(hass):
    result = await start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"power_sensor": POWER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Oven"
    assert result["data"] == DATA


async def test_the_power_picker_offers_power_sensors_only(hass):
    result = await start(hass)
    _, selector = field(result["data_schema"], "power_sensor")
    assert selector.config["filter"] == [{"domain": ["sensor"], "device_class": ["power"]}]


async def test_phones_are_the_companion_app_notify_actions(hass):
    hass.services.async_register("notify", "mobile_app_pixel", lambda call: None)
    hass.services.async_register("notify", "persistent_notification", lambda call: None)
    result = await start(hass)
    _, selector = field(result["data_schema"], "phones")
    assert [o["value"] for o in selector.config["options"]] == ["mobile_app_pixel"]
    assert selector.config["multiple"]


@pytest.mark.parametrize("bad", [{"off_w": 400}, {"cut_w": 2000}, {"off_w": 300}])
async def test_thresholds_must_be_in_order(hass, bad):
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"power_sensor": POWER, **bad})
    assert result["errors"] == {"base": "threshold_order"}


async def test_two_ovens(hass):
    for name in ("Oven", "Small oven"):
        result = await start(hass)
        await hass.config_entries.flow.async_configure(result["flow_id"], {"name": name, "power_sensor": POWER})
    await hass.async_block_till_done()
    entries = hass.config_entries.async_entries(DOMAIN)
    assert [e.title for e in entries] == ["Oven", "Small oven"]
    assert all(e.state is config_entries.ConfigEntryState.LOADED for e in entries)


async def test_options_change_everything_and_reload(hass, oven):
    result = await hass.config_entries.options.async_init(oven.entry.entry_id)
    changed = {
        "name": "Big oven", "power_sensor": "sensor.other", "phones": [], "click_page": "/lovelace/oven",
        "notify_on": False, "heat_w": 1000, "cut_w": 200, "off_w": 40,
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], changed)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert oven.entry.title == "Big oven"
    assert oven.coordinator.power_entity == "sensor.other"
    assert oven.coordinator.thresholds.heat_w == 1000
    assert oven.coordinator.config["click_page"] == "/lovelace/oven"


async def test_clearing_the_page_in_options_removes_the_link(hass, oven):
    result = await hass.config_entries.options.async_init(oven.entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Oven", "power_sensor": POWER})
    await hass.async_block_till_done()
    assert oven.coordinator.config["click_page"] == ""
