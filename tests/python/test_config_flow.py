import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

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
    for name, power in (("Oven", POWER), ("Small oven", "sensor.other")):
        result = await start(hass)
        await hass.config_entries.flow.async_configure(result["flow_id"], {"name": name, "power_sensor": power})
    await hass.async_block_till_done()
    entries = hass.config_entries.async_entries(DOMAIN)
    assert [e.title for e in entries] == ["Oven", "Small oven"]
    assert all(e.state is config_entries.ConfigEntryState.LOADED for e in entries)


async def test_a_power_sensor_is_set_up_once(hass, oven):
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Again", "power_sensor": POWER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_a_sensor_chosen_in_options_counts_as_used(hass, oven):
    hass.config_entries.async_update_entry(oven.entry, options={**DATA, "power_sensor": "sensor.other"})
    await hass.async_block_till_done()
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"power_sensor": "sensor.other"})
    assert result["reason"] == "already_configured"


async def test_options_refuse_the_sensor_of_another_oven(hass, oven):
    other = MockConfigEntry(domain=DOMAIN, title="Small oven", data={**DATA, "power_sensor": "sensor.other"})
    other.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(oven.entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"power_sensor": "sensor.other"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert oven.coordinator.power_entity == POWER


async def test_ovens_already_sharing_a_sensor_can_still_change_other_options(hass, oven):
    MockConfigEntry(domain=DOMAIN, title="Twin", data=DATA).add_to_hass(hass)
    result = await hass.config_entries.options.async_init(oven.entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"power_sensor": POWER, "notify_on": False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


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
