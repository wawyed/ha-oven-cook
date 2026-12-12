import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr

from .conftest import Oven

STATE = "sensor.oven_state"


async def act(hass, action, target=None, **data):
    await hass.services.async_call(
        "oven_cook", action, data, target=target or {"entity_id": STATE}, blocking=True)
    await hass.async_block_till_done()


def state(hass, entity=STATE):
    return hass.states.get(entity).state


async def test_each_action_drives_the_cook(hass, oven):
    await act(hass, "set_plan", plan="10+10")
    assert state(hass) == "planned"
    await act(hass, "start")
    assert state(hass) == "cooking"
    await oven.advance(600)
    assert state(hass) == "turn_food"
    await act(hass, "continue")
    await act(hass, "continue")
    assert (state(hass), oven.coordinator.cook.stage) == ("cooking", 2)
    await oven.advance(600)
    await act(hass, "extend")
    assert state(hass) == "cooking"
    await oven.advance(300)
    await act(hass, "dismiss")
    assert state(hass) == "idle"
    await act(hass, "start", plan="20")
    await act(hass, "clear")
    assert state(hass) == "idle"


async def test_comma_plans_are_stored_with_plus(hass, oven):
    await act(hass, "set_plan", plan="5,5")
    assert hass.states.get(STATE).attributes["plan"] == "5+5"


async def test_a_bad_plan_is_an_error(hass, oven):
    with pytest.raises(ServiceValidationError, match="5 to 180"):
        await act(hass, "set_plan", plan="3")
    assert state(hass) == "idle"


async def test_wrong_state_does_nothing(hass, oven):
    await act(hass, "dismiss")
    await act(hass, "start")
    assert state(hass) == "idle"


async def test_targeting_the_device_acts_once(hass, oven):
    await act(hass, "start", plan="10")
    ends = oven.coordinator.cook.ends_at
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), oven.entry.entry_id)
    await act(hass, "extend", target={"device_id": device.id}, minutes=5)
    assert oven.coordinator.cook.ends_at == ends + 300


async def test_an_action_changes_only_its_oven(hass, oven, freezer):
    await Oven(hass, freezer).load(name="Small oven")
    await act(hass, "start", plan="10")
    assert (state(hass), state(hass, "sensor.small_oven_state")) == ("cooking", "idle")


async def test_finish_stage(hass, oven):
    await act(hass, "start", plan="10+10")
    await act(hass, "finish_stage", stage=1)
    await act(hass, "finish_stage", stage=1)
    assert (state(hass), oven.coordinator.cook.stage) == ("cooking", 2)
    await act(hass, "finish_stage")
    assert state(hass) == "done"
