"""Setup and options, the same fields in both."""

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_CLICK_PAGE,
    CONF_CUT_W,
    CONF_HEAT_W,
    CONF_NAME,
    CONF_NOTIFY_ON,
    CONF_OFF_W,
    CONF_PHONES,
    CONF_POWER_SENSOR,
    DEFAULT_CUT_W,
    DEFAULT_HEAT_W,
    DEFAULT_NAME,
    DEFAULT_OFF_W,
    DOMAIN,
)

DEFAULTS = {
    CONF_NAME: DEFAULT_NAME,
    CONF_PHONES: [],
    CONF_CLICK_PAGE: "",
    CONF_NOTIFY_ON: True,
    CONF_HEAT_W: DEFAULT_HEAT_W,
    CONF_CUT_W: DEFAULT_CUT_W,
    CONF_OFF_W: DEFAULT_OFF_W,
}


def _schema(hass: HomeAssistant, current: dict) -> vol.Schema:
    phones = sorted(s for s in hass.services.async_services_for_domain("notify") if s.startswith("mobile_app_"))
    # a phone chosen earlier stays selectable even if its app is not registered right now
    phones += [p for p in current.get(CONF_PHONES, []) if p not in phones]
    watts = selector.NumberSelector(
        selector.NumberSelectorConfig(min=1, max=20000, step=1, unit_of_measurement="W", mode="box")
    )
    power = (
        vol.Required(CONF_POWER_SENSOR, description={"suggested_value": current[CONF_POWER_SENSOR]})
        if CONF_POWER_SENSOR in current
        else vol.Required(CONF_POWER_SENSOR)
    )
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=current[CONF_NAME]): selector.TextSelector(),
            power: selector.EntitySelector(
                selector.EntitySelectorConfig(filter={"domain": "sensor", "device_class": "power"})
            ),
            vol.Optional(CONF_PHONES, default=current[CONF_PHONES]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[{"value": p, "label": p.removeprefix("mobile_app_")} for p in phones], multiple=True
                )
            ),
            # suggested, not default: an emptied box must come back as "no page"
            vol.Optional(
                CONF_CLICK_PAGE, description={"suggested_value": current[CONF_CLICK_PAGE]}
            ): selector.TextSelector(),
            vol.Required(CONF_NOTIFY_ON, default=current[CONF_NOTIFY_ON]): selector.BooleanSelector(),
            vol.Required(CONF_HEAT_W, default=current[CONF_HEAT_W]): watts,
            vol.Required(CONF_CUT_W, default=current[CONF_CUT_W]): watts,
            vol.Required(CONF_OFF_W, default=current[CONF_OFF_W]): watts,
        }
    )


def _clean(user_input: dict) -> dict:
    data = {**DEFAULTS, CONF_CLICK_PAGE: "", **user_input}
    for key in (CONF_HEAT_W, CONF_CUT_W, CONF_OFF_W):
        data[key] = int(data[key])
    return data


def _errors(data: dict) -> dict:
    return {} if data[CONF_OFF_W] < data[CONF_CUT_W] < data[CONF_HEAT_W] else {"base": "threshold_order"}


class OvenCookConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        data, errors = DEFAULTS, {}
        if user_input is not None:
            data = _clean(user_input)
            errors = _errors(data)
            if not errors:
                self._async_abort_entries_match({CONF_POWER_SENSOR: data[CONF_POWER_SENSOR]})
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, data), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return OvenCookOptionsFlow()


class OvenCookOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict | None = None) -> ConfigFlowResult:
        data, errors = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}, {}
        if user_input is not None:
            current_sensor = data[CONF_POWER_SENSOR]
            data = _clean(user_input)
            errors = _errors(data)
            if not errors:
                # only a changed sensor: ovens already sharing one can still save their other options
                if data[CONF_POWER_SENSOR] != current_sensor:
                    self._async_abort_entries_match({CONF_POWER_SENSOR: data[CONF_POWER_SENSOR]})
                self.hass.config_entries.async_update_entry(self.config_entry, title=data[CONF_NAME])
                return self.async_create_entry(data=data)
        return self.async_show_form(step_id="init", data_schema=_schema(self.hass, data), errors=errors)
