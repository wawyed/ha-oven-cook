from homeassistant.util import dt as dt_util

from custom_components.oven_cook import messages as m
from custom_components.oven_cook.machine import Cook

NOW = 1_800_000_000.0
NBSP = " "
CLEAR = {"message": "clear_notification", "data": {"tag": "oven_cook_e1"}}


def ctx(cook, previous="cooking", power=2000.0, page="/lovelace/oven"):
    return m.Context(entry_id="e1", name="Oven", cook=cook, now=NOW, power_w=power, off_w=60,
                     click_page=page, previous_state=previous)


def cooking():
    return Cook("cooking", [10, 15], 1, NOW + 600, NOW)


def hhmm(ts):
    return dt_util.as_local(dt_util.utc_from_timestamp(ts)).strftime("%H:%M")


def countdown():
    return {
        "title": "Oven" + NBSP * 3,
        "message": f"Done at {hhmm(NOW + 600)}",
        "data": {
            "tag": "oven_cook_e1", "live_update": True, "persistent": True, "sticky": "true", "alert_once": True,
            "chronometer": True, "when": 600, "when_relative": True, "channel": "Oven quiet", "importance": "low",
            "visibility": "public", "notification_icon": "mdi:stove", "clickAction": "/lovelace/oven", "ttl": 0,
            "priority": "high",
            "actions": [{"action": "OVEN_COOK_NEXT1_e1", "title": "Continue"}],
        },
    }


def alarm(message, action, title, sound="alarm_stream", importance="high"):
    return {
        "title": "Oven",
        "message": message,
        "data": {
            "tag": "oven_cook_e1", "persistent": True, "sticky": "true", "channel": sound, "importance": importance,
            "visibility": "public", "notification_icon": "mdi:stove", "clickAction": "/lovelace/oven", "ttl": 0,
            "priority": "high", "actions": [{"action": action, "title": title}],
        },
    }


TURN = "Turn the food. Next 15 min starts when you tap Continue."
CONTINUE = ("OVEN_COOK_CONTINUE_e1", "Continue")
PLUS5 = ("OVEN_COOK_PLUS5_e1", "+5 min")


def test_a_new_stage_clears_then_counts_down():
    assert m.cook_messages(ctx(cooking()), "state") == [CLEAR, countdown()]


def test_a_new_end_time_or_swipe_redraws_without_clearing():
    assert m.cook_messages(ctx(cooking()), "time") == [countdown()]
    assert m.cook_messages(ctx(cooking()), "swiped") == [countdown()]
    assert m.cook_messages(ctx(cooking()), "oven_off") == []


def test_turn_the_food():
    c = ctx(Cook("turn_food", [10, 15], 1, None, NOW))
    assert m.cook_messages(c, "state") == [CLEAR, alarm(TURN, *CONTINUE)]
    assert m.cook_messages(c, "swiped") == [alarm(TURN, *CONTINUE, sound="Oven quiet", importance="low")]
    assert m.cook_messages(c, "oven_off") == []


def test_dinners_ready():
    c = ctx(Cook("done", [10], 1, None, NOW))
    assert m.cook_messages(c, "state") == [CLEAR, alarm("Dinner's ready", *PLUS5)]
    assert m.cook_messages(c, "swiped") == [alarm("Dinner's ready", *PLUS5, sound="Oven quiet", importance="low")]
    assert m.cook_messages(c, "oven_off") == [CLEAR]


def test_done_with_the_oven_off_still_notifies_but_a_swipe_is_left_alone():
    c = ctx(Cook("done", [10], 1, None, NOW), power=0.0)
    assert len(m.cook_messages(c, "state")) == 2
    assert m.cook_messages(c, "swiped") == []


def test_leaving_a_cook_clears():
    assert m.cook_messages(ctx(Cook("idle", [10]), previous="cooking"), "state") == [CLEAR]
    assert m.cook_messages(ctx(Cook("planned", [10]), previous="idle"), "state") == [CLEAR]
    assert m.cook_messages(ctx(Cook("idle", [10])), "swiped") == []


def test_no_page_means_no_link():
    for state in ("cooking", "turn_food", "done"):
        cook = cooking() if state == "cooking" else Cook(state, [10, 15], 1, None, NOW)
        for message in m.cook_messages(ctx(cook, page=""), "state"):
            assert "clickAction" not in message.get("data", {})


def test_the_cook_notification_never_expires():
    for cook in (cooking(), Cook("turn_food", [10, 15], 1), Cook("done", [10], 1)):
        for trigger in ("state", "time", "swiped", "oven_off"):
            assert not any("timeout" in x["data"] for x in m.cook_messages(ctx(cook), trigger))


def test_oven_switched_on():
    assert m.turned_on_message(ctx(Cook())) == {
        "title": "Oven is on", "message": "Tap to set the timer.",
        "data": {"tag": "oven_on_e1", "timeout": 1800, "clickAction": "/lovelace/oven", "actions": []},
    }
    planned = m.turned_on_message(ctx(Cook("planned", [10, 15])))
    assert planned["data"]["actions"] == [{"action": "OVEN_COOK_DINNER_IN_e1", "title": "Start now (25 min)"}]


def test_preheated():
    base = {"clickAction": "/lovelace/oven", "ttl": 0, "priority": "high", "channel": "alarm_stream"}
    assert m.preheated_message(ctx(Cook())) == {"title": "Oven", "message": "Oven is preheated", "data": base}
    assert m.preheated_message(ctx(Cook("planned", [10, 15]))) == {
        "title": "Oven", "message": "Oven is preheated",
        "data": {**base, "actions": [{"action": "OVEN_COOK_DINNER_IN_e1", "title": "Dinner in (25 min)"}]},
    }


def test_a_short_estimate_is_ready_soon_at_once():
    c = ctx(Cook())
    c.heat_since, c.preheat_minutes = NOW - 180, 2.5
    message = m.preheating_messages(c)[-1]
    assert (message["message"], message["data"]["when"]) == ("Ready soon", -180)
    assert message["title"] == "Oven" + NBSP * 3
    assert message["data"]["channel"] == "Oven quiet" and "timeout" not in message["data"]
