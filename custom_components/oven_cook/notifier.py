"""Sends the messages to the chosen phones and takes their button taps and swipes."""

import asyncio
import logging
from dataclasses import replace

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback

from . import messages
from .const import CONF_CLICK_PAGE, CONF_NOTIFY_ON, CONF_PHONES
from .coordinator import OvenCoordinator
from .plan import MAX_STAGES

_LOGGER = logging.getLogger(__name__)

# notification button: (machine command, its arguments)
ACTIONS = {
    "DINNER_IN": ("start", {}),
    "CONTINUE": ("resume", {}),
    "PLUS5": ("extend", {}),
    **{f"NEXT{stage}": ("finish_stage", {"stage": stage}) for stage in range(1, MAX_STAGES + 1)},
}


@callback
def async_setup_notifier(hass: HomeAssistant, coordinator: OvenCoordinator) -> list[CALLBACK_TYPE]:
    entry_id = coordinator.entry.entry_id
    config = coordinator.config
    lock = asyncio.Lock()  # a clear must arrive before what follows it

    def context() -> messages.Context:
        return messages.Context(
            entry_id=entry_id, name=coordinator.entry.title, cook=coordinator.cook, now=coordinator.now(),
            power_w=coordinator.power_w, off_w=coordinator.thresholds.off_w,
            click_page=config.get(CONF_CLICK_PAGE, ""), previous_state=coordinator.previous_state,
            early=coordinator.finished_early,
            heat_since=coordinator.tracker.heat_since, preheat_minutes=coordinator.preheat_minutes,
        )

    async def send(batch: list[dict]) -> None:
        async with lock:
            for message in batch:
                for phone in config.get(CONF_PHONES, []):
                    try:
                        await hass.services.async_call("notify", phone, dict(message), blocking=True)
                    except Exception as err:  # noqa: BLE001 - one phone must not stop the cook or the others
                        _LOGGER.warning("Could not notify %s: %s", phone, err)

    @callback
    def queue(batch: list[dict]) -> None:
        if batch and config.get(CONF_PHONES):
            coordinator.entry.async_create_task(hass, send(batch), "oven_cook notify")

    @callback
    def on_event(kind: str) -> None:
        if kind == "preheating":
            # the same time the coordinator chose by, or the estimate could pass in between
            queue(messages.preheating_messages(replace(context(), now=coordinator.preheat_now)))
        elif kind == "preheating_end":
            queue([messages.preheat_clear(context())])
        elif kind == "preheated":
            queue([messages.preheated_message(context())])
        elif kind == "turned_on":
            if config.get(CONF_NOTIFY_ON, True) and coordinator.cook.state in ("idle", "planned"):
                queue([messages.turned_on_message(context())])
        else:
            queue(messages.cook_messages(context(), kind))

    async def on_action(event: Event) -> None:
        for name, (command, kwargs) in ACTIONS.items():
            if event.data.get("action") == messages.action_id(name, entry_id):
                await coordinator.async_command(command, **kwargs)

    @callback
    def on_cleared(event: Event) -> None:
        if event.data.get("tag") == messages.preheat_tag(entry_id):
            coordinator.async_dismiss_preheat()
            return
        if event.data.get("tag") != messages.cook_tag(entry_id):
            return
        # A dismissed countdown carries `chronometer`; it must not replace "Turn the food" or "Dinner's ready".
        if ("chronometer" in event.data) != (coordinator.cook.state == "cooking"):
            return
        queue(messages.cook_messages(context(), "swiped"))

    return [
        coordinator.async_add_event_listener(on_event),
        hass.bus.async_listen("mobile_app_notification_action", on_action),
        hass.bus.async_listen("mobile_app_notification_cleared", on_cleared),
    ]
