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
    assert sent(phone) == ["Tap to set the timer.", "Oven is preheated"]


async def test_switched_on_message_can_be_turned_off(hass, freezer, phone):
    oven = await load(hass, freezer, notify_on=False)
    await oven.preheat()
    assert sent(phone) == ["Oven is preheated"]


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
