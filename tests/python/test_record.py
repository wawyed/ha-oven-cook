from .conftest import Oven


def last(oven):
    return oven.coordinator.last_cook


async def cook(oven, minutes=10):
    await oven.command("start", plan=[minutes])
    await oven.advance(minutes * 60)


async def test_a_cook_with_preheat_and_a_turn(oven):
    await oven.preheat(minutes=8)  # 2400 W for 8 min: 320 Wh, then 150 W
    await oven.command("start", plan=[10, 10])
    await oven.advance(600)
    await oven.advance(240)
    assert last(oven) is None
    await oven.command("resume")
    await oven.advance(600)  # 150 W for 24 min: 60 Wh
    assert last(oven) == {"finished_at": oven.coordinator.now(), "plan": "10+10", "minutes": 24, "kwh": 0.38}


async def test_without_a_preheat_it_meters_from_the_first_stage(oven):
    await oven.set_power(1000)
    await cook(oven, 6)
    assert (last(oven)["minutes"], last(oven)["kwh"]) == (6, 0.1)


async def test_finish_counts_and_the_plan_is_the_planned_one(oven):
    await oven.command("start", plan=[10])
    await oven.command("extend", minutes=5)
    await oven.advance(420)
    await oven.command("finish_stage")
    assert (last(oven)["plan"], last(oven)["minutes"]) == ("10", 7)


async def test_a_cancelled_cook_changes_nothing(oven):
    await cook(oven)
    before = last(oven)
    await oven.command("clear")
    await oven.command("start", plan=[20])
    await oven.advance(60)
    await oven.command("clear")
    assert before and last(oven) == before


async def test_five_more_minutes_is_the_same_cook(oven):
    await oven.set_power(1000)
    await cook(oven)
    await oven.command("extend")
    await oven.advance(300)
    assert (last(oven)["plan"], last(oven)["minutes"], last(oven)["kwh"]) == ("10", 15, 0.25)


async def test_no_electricity_without_a_sensor_reading(oven):
    await cook(oven)  # the power sensor was never set
    assert (last(oven)["minutes"], last(oven)["kwh"]) == (10, None)


async def test_no_electricity_after_the_sensor_dropped_out(oven):
    await oven.set_power(1000)
    await oven.command("start", plan=[10])
    await oven.set_power("unavailable")
    await oven.set_power(1000)
    await oven.advance(600)
    assert last(oven)["kwh"] is None


async def test_a_reload_mid_cook_keeps_the_record_without_electricity(oven):
    await oven.set_power(1000)
    await oven.command("start", plan=[10])
    await oven.advance(120)
    await oven.reload()
    await oven.advance(480)
    assert (last(oven)["minutes"], last(oven)["kwh"]) == (10, None)
    await oven.reload()
    assert last(oven)["minutes"] == 10


async def test_a_second_cook_on_a_hot_oven_does_not_count_the_first_again(oven):
    await oven.preheat(minutes=8)
    await cook(oven)
    await oven.command("dismiss")
    await oven.set_power(1000)
    await cook(oven, 6)
    assert last(oven)["kwh"] == 0.1


async def test_clearing_a_plan_while_preheating_keeps_the_meter(oven):
    await oven.set_power(2400)
    await oven.command("set_plan", plan=[10])
    await oven.advance(300)  # 200 Wh
    await oven.command("clear")
    await oven.set_power(600)
    await cook(oven, 10)  # 100 Wh
    assert last(oven)["kwh"] == 0.3


async def test_a_cook_stored_by_the_previous_version_makes_no_record(hass, freezer):
    oven = await Oven(hass, freezer).load()
    await oven.command("start", plan=[10])
    oven.coordinator.run.started = None
    await oven.advance(600)
    assert oven.coordinator.cook.state == "done" and last(oven) is None


async def test_cancelling_and_starting_again_still_counts_the_preheat(oven):
    await oven.preheat(minutes=8)  # 320 Wh, then 150 W
    await oven.command("start", plan=[20])
    await oven.command("clear")
    await cook(oven, 10)  # 25 Wh
    assert last(oven)["kwh"] == 0.34


async def test_cancelling_five_more_minutes_does_not_count_that_cook_again(oven):
    await oven.set_power(1000)
    await cook(oven)
    await oven.command("extend")
    await oven.command("clear")
    await cook(oven, 6)
    assert last(oven)["kwh"] == 0.1
