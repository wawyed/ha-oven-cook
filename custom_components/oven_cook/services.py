"""The actions: oven_cook.set_plan, start, continue, finish_stage, extend, clear, dismiss."""

import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_platform import async_get_current_platform

from .plan import parse_plan


ACTIONS = {
    # action name: (machine command, fields)
    "set_plan": ("set_plan", {vol.Required("plan"): cv.string}),
    "start": ("start", {vol.Optional("plan"): cv.string}),
    "continue": ("resume", {}),
    "finish_stage": ("finish_stage", {vol.Optional("stage"): vol.Coerce(int)}),
    "extend": ("extend", {vol.Optional("minutes", default=5): vol.Coerce(int)}),
    "clear": ("clear", {}),
    "dismiss": ("dismiss", {}),
}


def async_register_actions() -> None:
    platform = async_get_current_platform()
    for action, (command, fields) in ACTIONS.items():
        platform.async_register_entity_service(action, cv.make_entity_service_schema(fields), _handler(command))


def _handler(command: str):
    async def handle(entity, call) -> None:
        data = {k: v for k, v in call.data.items() if k in ("plan", "minutes", "stage")}
        if data.get("plan"):
            try:
                data["plan"] = parse_plan(data["plan"])
            except ValueError as err:
                raise ServiceValidationError(str(err)) from err
        else:
            data.pop("plan", None)
        await entity.async_cook_action(action=command, **data)

    return handle
