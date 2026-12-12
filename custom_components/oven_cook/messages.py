"""What the phone is told. Each message is the data for a notify action; no Home Assistant state is read here."""

from dataclasses import dataclass

from homeassistant.util import dt as dt_util

from .machine import Cook

QUIET = "Oven quiet"
ALARM = "alarm_stream"
NBSP3 = " " * 3  # Samsung's Now Bar puts the countdown right against the title


@dataclass
class Context:
    entry_id: str
    name: str
    cook: Cook
    now: float
    power_w: float | None
    off_w: float
    click_page: str
    previous_state: str
    early: bool = False  # the cook was finished by a tap: no need to ring
    heat_since: float | None = None
    preheat_minutes: float | None = None


def cook_tag(entry_id: str) -> str:
    return f"oven_cook_{entry_id}"


def preheat_tag(entry_id: str) -> str:
    return f"oven_preheat_{entry_id}"


def action_id(name: str, entry_id: str) -> str:
    return f"OVEN_COOK_{name}_{entry_id}"


def _link(ctx: Context) -> dict:
    return {"clickAction": ctx.click_page} if ctx.click_page else {}


def _clear(ctx: Context) -> dict:
    return {"message": "clear_notification", "data": {"tag": cook_tag(ctx.entry_id)}}


def _hhmm(timestamp: float) -> str:
    return dt_util.as_local(dt_util.utc_from_timestamp(timestamp)).strftime("%H:%M")


def _live(ctx: Context, tag: str, message: str, when: int, actions: list[dict]) -> dict:
    """A quiet notification with a timer: counts down to `when` seconds from now, or up from a negative one."""
    return {
        "title": ctx.name + NBSP3,
        "message": message,
        "data": {
            "tag": tag, "live_update": True, "persistent": True, "sticky": "true",
            "alert_once": True, "chronometer": True, "when": when, "when_relative": True,
            # no timeout: an expired notification is reported as dismissed and would be taken for a swipe
            "channel": QUIET, "importance": "low", "visibility": "public", "notification_icon": "mdi:stove",
            **_link(ctx), "ttl": 0, "priority": "high",
            **({"actions": actions} if actions else {}),
        },
    }


def _countdown(ctx: Context, left: int) -> dict:
    stage = ctx.cook.stage
    title = "Continue" if stage < len(ctx.cook.plan) else "Finish"
    actions = [{"action": action_id(f"NEXT{stage}", ctx.entry_id), "title": title}]
    return _live(ctx, cook_tag(ctx.entry_id), f"Done at {_hhmm(ctx.cook.ends_at)}", left, actions)


def _alarm(ctx: Context, trigger: str, message: str, action: str, title: str) -> dict:
    loud = trigger == "state" and not ctx.early
    return {
        "title": ctx.name,
        "message": message,
        "data": {
            "tag": cook_tag(ctx.entry_id), "persistent": True, "sticky": "true",
            "channel": ALARM if loud else QUIET, "importance": "high" if loud else "low",
            "visibility": "public", "notification_icon": "mdi:stove", **_link(ctx), "ttl": 0, "priority": "high",
            "actions": [{"action": action_id(action, ctx.entry_id), "title": title}],
        },
    }


def cook_messages(ctx: Context, trigger: str) -> list[dict]:
    """The one cook notification, drawn from the current state. trigger: state, time, swiped or oven_off."""
    cook, state = ctx.cook, ctx.cook.state
    first = [_clear(ctx)] if trigger == "state" else []

    if (trigger == "state" and state in ("idle", "planned") and ctx.previous_state != state) or (
        trigger == "oven_off" and state == "done"
    ):
        return [_clear(ctx)]
    if state == "cooking" and trigger != "oven_off" and cook.ends_at is not None:
        left = int(cook.ends_at - ctx.now)
        # a new stage clears first, so the countdown does not inherit the alarm notification
        return [*first, _countdown(ctx, left)] if left > 0 else []
    if state == "turn_food" and trigger in ("state", "swiped"):
        text = f"Turn the food. Next {cook.plan[cook.stage]} min starts when you tap Continue."
        return [*first, _alarm(ctx, trigger, text, "CONTINUE", "Continue")]
    oven_on = ctx.power_w is None or ctx.power_w >= ctx.off_w
    if state == "done" and (trigger == "state" or (trigger == "swiped" and oven_on)):
        return [*first, _alarm(ctx, trigger, "Dinner's ready", "PLUS5", "+5 min")]
    return []


def _dinner_in(ctx: Context, words: str) -> list[dict]:
    if ctx.cook.state != "planned":
        return []
    return [{"action": action_id("DINNER_IN", ctx.entry_id), "title": f"{words} ({sum(ctx.cook.plan)} min)"}]


def turned_on_message(ctx: Context) -> dict:
    return {
        "title": f"{ctx.name} is on",
        "message": "Tap to set the timer.",
        "data": {
            "tag": f"oven_on_{ctx.entry_id}", "timeout": 1800, **_link(ctx),
            "actions": _dinner_in(ctx, "Start now"),
        },
    }


def preheat_clear(ctx: Context) -> dict:
    return {"message": "clear_notification", "data": {"tag": preheat_tag(ctx.entry_id)}}


def preheating_messages(ctx: Context) -> list[dict]:
    """The live preheating notification, in place of "Oven is on"."""
    due = None if ctx.preheat_minutes is None else ctx.heat_since + ctx.preheat_minutes * 60
    if due is not None and due > ctx.now:
        message, when = f"Ready about {_hhmm(due)}", int(due - ctx.now)
    else:
        message, when = "Preheating" if due is None else "Ready soon", -int(ctx.now - ctx.heat_since)
    turned_on = {"message": "clear_notification", "data": {"tag": f"oven_on_{ctx.entry_id}"}}
    return [turned_on, _live(ctx, preheat_tag(ctx.entry_id), message, when, _dinner_in(ctx, "Start now"))]


def preheated_message(ctx: Context) -> dict:
    """No tag, so nothing can replace or hide it."""
    actions = _dinner_in(ctx, "Dinner in")
    return {
        "title": ctx.name,
        "message": f"{ctx.name} is preheated",
        "data": {
            **({"actions": actions} if actions else {}), **_link(ctx),
            "ttl": 0, "priority": "high", "channel": ALARM,
        },
    }
