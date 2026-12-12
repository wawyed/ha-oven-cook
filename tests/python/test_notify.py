import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from .conftest import Oven

PHONE = "mobile_app_pixel"


@pytest.fixture
async def phone(hass):
    return async_mock_service(hass, "notify", PHONE)


async def load(hass, freezer, **data):
    return await Oven(hass, freezer).load(phones=[PHONE], **data)


def sent(calls):
    return [c.data["message"] for c in calls]


async def fire(hass, event, **data):
    hass.bus.async_fire(event, data)
    await hass.async_block_till_done()


async def test_a_cook_from_start_to_dinner(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.command("start", plan=[10, 10])
    assert sent(phone) == ["clear_notification", phone[1].data["message"]]
    assert phone[1].data["data"]["chronometer"]
    await oven.advance(600)
    assert phone[-1].data["message"].startswith("Turn the food")
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_CONTINUE_{oven.entry.entry_id}")
    assert oven.coordinator.cook.stage == 2
    await oven.advance(600)
    assert phone[-1].data["message"] == "Dinner's ready"
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_PLUS5_{oven.entry.entry_id}")
    assert oven.coordinator.cook.state == "cooking"


async def test_buttons_of_another_oven_are_ignored(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.command("set_plan", plan=[10])
    await fire(hass, "mobile_app_notification_action", action="OVEN_COOK_DINNER_IN_someoneelse")
    assert oven.coordinator.cook.state == "planned"
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_DINNER_IN_{oven.entry.entry_id}")
    assert oven.coordinator.cook.state == "cooking"


async def test_a_swipe_sends_it_again(hass, freezer, phone):
    oven = await load(hass, freezer)
    tag = f"oven_cook_{oven.entry.entry_id}"
    await oven.command("start", plan=[10, 10])
    phone.clear()
    await fire(hass, "mobile_app_notification_cleared", tag=tag, chronometer=True)
    assert len(phone) == 1
    await oven.advance(600)
    phone.clear()
    await fire(hass, "mobile_app_notification_cleared", tag=tag, chronometer=True)  # the old countdown
    assert not phone
    await fire(hass, "mobile_app_notification_cleared", tag=tag)
    assert sent(phone) == ["Turn the food. Next 10 min starts when you tap Continue."]
    await fire(hass, "mobile_app_notification_cleared", tag="other")
    assert len(phone) == 1


async def test_switched_on_and_preheated(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.preheat()
    assert sent(phone) == [
        "Tap to set the timer.", "clear_notification", "Preheating", "Oven is preheated", "clear_notification"]


async def test_switched_on_message_can_be_turned_off(hass, freezer, phone):
    oven = await load(hass, freezer, notify_on=False)
    await oven.preheat()
    assert sent(phone) == ["clear_notification", "Preheating", "Oven is preheated", "clear_notification"]


async def test_not_told_the_oven_is_on_during_a_cook(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.command("start", plan=[10])
    phone.clear()
    await oven.set_power(2400)
    await oven.advance(10)
    assert not phone


async def test_a_phone_that_has_gone_does_not_stop_the_others(hass, freezer, phone, caplog):
    oven = await Oven(hass, freezer).load(phones=["mobile_app_gone", PHONE])
    await oven.command("start", plan=[10])
    assert len(phone) == 2
    assert oven.coordinator.cook.state == "cooking"
    assert "mobile_app_gone" in caplog.text


async def test_no_phones(hass, freezer):
    oven = await Oven(hass, freezer).load()
    await oven.preheat()
    await oven.command("start", plan=[10])
    assert oven.coordinator.cook.state == "cooking"


async def test_a_stage_that_ended_while_down_is_notified(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.command("start", plan=[10])
    await hass.config_entries.async_unload(oven.entry.entry_id)
    phone.clear()
    freezer.tick(700)
    await hass.config_entries.async_setup(oven.entry.entry_id)
    await hass.async_block_till_done()
    assert sent(phone) == ["clear_notification", "Dinner's ready"]


async def test_the_countdown_button_ends_the_stage(hass, freezer, phone):
    oven = await load(hass, freezer)
    e = oven.entry.entry_id
    await oven.command("start", plan=[10, 10])
    assert phone[-1].data["data"]["actions"] == [{"action": f"OVEN_COOK_NEXT1_{e}", "title": "Continue"}]
    phone.clear()
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_NEXT1_{e}")
    # same instant, same end time: the countdown must still be redrawn
    assert phone[-1].data["data"]["actions"] == [{"action": f"OVEN_COOK_NEXT2_{e}", "title": "Finish"}]
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_NEXT1_{e}")  # stale
    assert oven.coordinator.cook.stage == 2
    phone.clear()
    await fire(hass, "mobile_app_notification_action", action=f"OVEN_COOK_NEXT2_{e}")
    assert sent(phone) == ["clear_notification", "Dinner's ready"]
    assert phone[-1].data["data"]["channel"] == "Oven quiet"
    # a later stage that runs out on its own alarms again
    await oven.command("extend")
    await oven.advance(300)
    assert phone[-1].data["data"]["channel"] == "alarm_stream"


def preheats(calls, oven):
    tag = f"oven_preheat_{oven.entry.entry_id}"
    return [c.data for c in calls if c.data.get("data", {}).get("tag") == tag]


async def start_preheating(oven):
    await oven.set_power(2400)
    await oven.advance(180)


async def switch_off(oven):
    await oven.set_power(0)
    await oven.advance(300)


async def test_preheating_counts_up_then_down_once_there_is_an_estimate(hass, freezer, phone):
    oven = await load(hass, freezer)
    await start_preheating(oven)
    [first] = preheats(phone, oven)
    assert (first["message"], first["data"]["when"]) == ("Preheating", -180)
    await oven.advance(300)
    await oven.set_power(150)  # 8 minutes: the estimate
    assert preheats(phone, oven)[-1]["message"] == "clear_notification"
    await switch_off(oven)
    phone.clear()
    await start_preheating(oven)
    [down] = preheats(phone, oven)
    assert down["message"].startswith("Ready about ")
    assert down["data"]["when"] == 300 and down["data"]["chronometer"]
    await oven.advance(300)
    soon = preheats(phone, oven)[-1]
    assert (soon["message"], soon["data"]["when"]) == ("Ready soon", -480)


async def test_it_replaces_oven_is_on_and_keeps_start_now(hass, freezer, phone):
    oven = await load(hass, freezer)
    await oven.command("set_plan", plan=[10])
    await start_preheating(oven)
    cleared = {"message": "clear_notification", "data": {"tag": f"oven_on_{oven.entry.entry_id}"}}
    assert cleared in [c.data for c in phone]
    assert preheats(phone, oven)[-1]["data"]["actions"][0]["title"] == "Start now (10 min)"


@pytest.mark.parametrize("end", ["off", "cook", "limit", "unavailable"])
async def test_the_preheat_notification_is_removed(hass, freezer, phone, end):
    oven = await load(hass, freezer)
    await start_preheating(oven)
    if end == "off":
        await oven.set_power(0)
    elif end == "cook":
        await oven.command("start", plan=[10])
    else:
        if end == "unavailable":
            await oven.set_power("unavailable")
        await oven.advance(45 * 60)
    assert preheats(phone, oven)[-1]["message"] == "clear_notification"


async def test_a_swiped_preheat_notification_stays_away(hass, freezer, phone):
    oven = await load(hass, freezer)
    await start_preheating(oven)
    await fire(hass, "mobile_app_notification_cleared", tag=f"oven_preheat_{oven.entry.entry_id}")
    phone.clear()
    await oven.command("set_plan", plan=[10])  # would otherwise redraw it with Start now
    assert not preheats(phone, oven)


async def test_a_reload_mid_preheat_does_not_resend(hass, freezer, phone):
    oven = await load(hass, freezer)
    await start_preheating(oven)
    phone.clear()
    await oven.reload()
    assert not preheats(phone, oven)
    await oven.set_power(0)
    assert preheats(phone, oven)[-1]["message"] == "clear_notification"


async def test_the_preheat_message_uses_the_time_the_coordinator_decided_on(hass, freezer, phone):
    oven = await load(hass, freezer)
    oven.coordinator._log = [8.0]
    await start_preheating(oven)
    await oven.advance(299.5)  # half a second before the estimate
    # the clock passes the estimate between the decision and the writing of the message
    oven.coordinator._event_listeners.insert(0, lambda kind: freezer.tick(1) if kind == "preheating" else None)
    phone.clear()
    await oven.command("set_plan", plan=[10])
    assert [p["message"][:12] for p in preheats(phone, oven)] == ["Ready about "]
