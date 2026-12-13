from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util


def attrs(hass, entity="sensor.oven_state"):
    return hass.states.get(entity).attributes


async def test_one_device_with_five_sensors(hass, oven):
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), oven.entry.entry_id)
    assert device.name == "Oven"
    ids = sorted(e.entity_id for e in er.async_entries_for_device(er.async_get(hass), device.id))
    assert ids == [
        "sensor.oven_phase", "sensor.oven_preheat_time", "sensor.oven_stage",
        "sensor.oven_stage_ends", "sensor.oven_state",
    ]


async def test_idle_attributes(hass, oven):
    assert hass.states.get("sensor.oven_state").state == "idle"
    a = attrs(hass)
    assert a["oven_cook"] is True
    assert (a["plan"], a["stage"], a["ends_at"], a["phase"], a["phase_since"], a["preheat_minutes"]) == (
        "", 0, None, "off", None, None)
    assert (a["power_entity"], a["phase_entity"], a["stage_entity"]) == (
        "sensor.test_power", "sensor.oven_phase", "sensor.oven_stage")


async def test_a_running_cook(hass, oven):
    await oven.command("start", plan=[10, 15])
    state = hass.states.get("sensor.oven_state")
    assert (state.state, state.attributes["plan"], state.attributes["stage"]) == ("cooking", "10+15", 1)
    ends = dt_util.parse_datetime(state.attributes["ends_at"])
    assert (ends - dt_util.utcnow()).total_seconds() == 600
    assert dt_util.parse_datetime(state.attributes["changed_at"]) == dt_util.utcnow()
    assert hass.states.get("sensor.oven_stage").state == "1"
    assert dt_util.parse_datetime(hass.states.get("sensor.oven_stage_ends").state) == ends.replace(microsecond=0)


async def test_phase_and_preheat_time(hass, oven):
    await oven.preheat(minutes=8)
    assert hass.states.get("sensor.oven_phase").state == "preheated"
    assert attrs(hass, "sensor.oven_phase")["heat_since"]
    assert hass.states.get("sensor.oven_preheat_time").state == "8.0"
    assert attrs(hass)["preheat_minutes"] == 8.0 and attrs(hass)["phase"] == "preheated"


async def test_renamed_entities_are_followed(hass, oven):
    registry = er.async_get(hass)
    registry.async_update_entity("sensor.oven_phase", new_entity_id="sensor.kitchen_phase")
    registry.async_update_entity("sensor.oven_stage", new_entity_id="sensor.kitchen_stage")
    await hass.async_block_till_done()
    a = attrs(hass)
    assert (a["phase_entity"], a["stage_entity"]) == ("sensor.kitchen_phase", "sensor.kitchen_stage")


async def test_last_cook_attribute(hass, oven):
    assert attrs(hass)["last_cook"] is None
    await oven.set_power(1000)
    await oven.command("start", plan=[6])
    await oven.advance(360)
    record = attrs(hass)["last_cook"]
    assert (record["plan"], record["minutes"], record["kwh"]) == ("6", 6, 0.1)
    assert dt_util.parse_datetime(record["finished_at"]) == dt_util.utcnow()
