import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .conftest import Oven


async def test_stage_ends_on_time(oven):
    await oven.command("start", plan=[10, 10])
    await oven.advance(599)
    assert oven.coordinator.cook.state == "cooking"
    await oven.advance(1)
    assert oven.coordinator.cook.state == "turn_food"
    assert oven.events == ["state", "state"]


async def test_extend_moves_the_end_and_says_time(oven):
    await oven.command("start", plan=[10])
    await oven.command("extend", minutes=5)
    await oven.advance(600)
    assert oven.coordinator.cook.state == "cooking"
    await oven.advance(300)
    assert oven.coordinator.cook.state == "done"
    assert oven.events == ["state", "time", "state"]


async def test_ignored_command_returns_false(oven):
    assert not await oven.command("resume")
    assert oven.events == []


async def test_a_plan_nobody_starts_is_dropped_after_3_hours(oven):
    await oven.command("set_plan", plan=[20])
    await oven.advance(3 * 3600 - 1)
    assert oven.coordinator.cook.state == "planned"
    await oven.advance(1)
    assert oven.coordinator.cook.state == "idle"


async def test_done_clears_5_minutes_after_the_oven_is_off(oven):
    await oven.set_power(100)
    await oven.command("start", plan=[5])
    await oven.advance(300)
    await oven.advance(3600)
    assert oven.coordinator.cook.state == "done"
    await oven.set_power(0)
    await oven.advance(299)
    assert oven.coordinator.cook.state == "done"
    await oven.advance(1)
    assert oven.coordinator.cook.state == "idle"


async def test_done_with_the_oven_already_off_counts_from_done(oven):
    await oven.set_power(0)
    await oven.command("start", plan=[5])
    await oven.advance(300)
    await oven.advance(299)
    assert oven.coordinator.cook.state == "done"
    await oven.advance(1)
    assert oven.coordinator.cook.state == "idle"


async def test_oven_off_event_after_30_seconds_once(oven):
    await oven.set_power(100)
    await oven.set_power(10)
    await oven.advance(29)
    assert "oven_off" not in oven.events
    await oven.advance(1)
    await oven.advance(60)
    assert oven.events.count("oven_off") == 1


async def test_turned_on_once_per_use(oven):
    await oven.set_power(2400)
    await oven.advance(9)
    assert oven.events == []
    await oven.advance(1)
    assert oven.events == ["turned_on"]
    await oven.set_power(100)
    await oven.set_power(2400)
    await oven.advance(60)
    assert oven.events.count("turned_on") == 1
    await oven.set_power(0)
    await oven.advance(300)
    await oven.set_power(2400)
    await oven.advance(10)
    assert oven.events.count("turned_on") == 2


async def test_preheated_logs_the_minutes(oven):
    await oven.preheat(minutes=8)
    assert oven.events.count("preheated") == 1
    assert oven.coordinator.preheat_minutes == 8.0


async def test_preheated_fires_once_across_a_brief_dip(oven):
    await oven.preheat()
    await oven.set_power(20)
    await oven.preheat()
    assert oven.events.count("preheated") == 1


async def test_no_preheat_when_the_cut_out_takes_over_45_minutes(oven):
    await oven.preheat(minutes=3 + 46)
    assert "preheated" not in oven.events
    assert oven.coordinator.preheat_minutes is None


async def test_estimate_is_the_median_of_the_last_14(oven):
    for minutes in [20, 20] + [8] * 7 + [10] * 7:
        await oven.preheat(minutes=minutes)
        await oven.set_power(0)
        await oven.advance(300)
    assert oven.coordinator.preheat_minutes == 9.0


async def test_flat_power_reaches_preheating_without_new_readings(oven):
    await oven.set_power(2400)
    await oven.advance(181)
    assert oven.coordinator.tracker.phase == "preheating"


async def test_kw_sensor(oven):
    await oven.set_power(2.4, "kW")
    await oven.advance(181)
    assert oven.coordinator.tracker.phase == "preheating"
    assert oven.coordinator.power_w == 2400


async def test_unavailable_is_not_off(oven):
    await oven.set_power(0)
    await oven.command("start", plan=[5])
    await oven.advance(300)
    await oven.set_power("unavailable")
    await oven.advance(3600)
    assert oven.coordinator.cook.state == "done"
    assert oven.coordinator.power_w is None


async def test_reload_mid_cook(oven):
    await oven.preheat()
    await oven.command("start", plan=[10, 10])
    ends = oven.coordinator.cook.ends_at
    await oven.reload()
    assert (oven.coordinator.cook.state, oven.coordinator.cook.ends_at) == ("cooking", ends)
    assert oven.coordinator.preheat_minutes == 8.0
    oven.events.clear()
    await oven.set_power(2400)
    await oven.advance(180)
    await oven.set_power(150)
    assert "preheated" not in oven.events and "turned_on" not in oven.events


async def test_a_stage_that_ended_while_down_is_ended_at_load(hass, freezer, hass_storage):
    oven = Oven(hass, freezer)
    now = dt_util.utcnow().timestamp()
    hass_storage["oven_cook.abc"] = {
        "version": 1, "key": "oven_cook.abc",
        "data": {"cook": {"state": "cooking", "plan": [10], "stage": 1, "ends_at": now - 5, "changed_at": now - 605}},
    }
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from .conftest import DATA, DOMAIN

    oven.entry = MockConfigEntry(domain=DOMAIN, data=DATA, entry_id="abc")
    oven.entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(oven.entry.entry_id)
    await hass.async_block_till_done()
    assert oven.coordinator.cook.state == "done"


async def test_removing_the_entry_deletes_its_store(hass, oven, hass_storage):
    await oven.command("set_plan", plan=[20])
    await oven.reload()
    key = f"oven_cook.{oven.entry.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(oven.entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_a_renamed_power_sensor_is_followed(hass, freezer):
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", "test", "power1", suggested_object_id="test_power")
    oven = await Oven(hass, freezer).load()
    registry.async_update_entity("sensor.test_power", new_entity_id="sensor.kitchen_oven")
    await hass.async_block_till_done()
    assert oven.coordinator.power_entity == "sensor.kitchen_oven"
    await oven.set_power(2400, sensor="sensor.kitchen_oven")
    await oven.advance(181)
    assert oven.coordinator.tracker.phase == "preheating"


async def test_nothing_runs_after_a_coordinator_is_stopped(hass, oven):
    old = oven.coordinator
    await old.async_stop()
    await oven.set_power(2400)
    old._process()
    assert (old.tracker.phase, old._timer) == ("off", None)


@pytest.mark.parametrize("at_start", ["0", "unavailable"])
async def test_a_reload_does_not_take_dinners_ready_away(oven, at_start):
    await oven.set_power(0)
    await oven.advance(60)
    await oven.command("start", plan=[5])
    await oven.advance(300)
    assert oven.coordinator.cook.state == "done"
    await oven.set_power(at_start)
    await oven.reload()
    oven.events.clear()
    await oven.set_power(0)
    await oven.advance(60)
    assert "oven_off" not in oven.events
