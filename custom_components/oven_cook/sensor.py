"""The oven's sensors. The cook state sensor carries everything the card needs."""

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import OvenCoordinator
from .plan import format_plan
from .services import async_register_actions

STATES = ["idle", "planned", "cooking", "turn_food", "done"]
PHASES = ["off", "starting", "preheating", "preheated"]


def _time(timestamp: float | None) -> datetime | None:
    return None if timestamp is None else dt_util.utc_from_timestamp(timestamp)


def _iso(timestamp: float | None) -> str | None:
    return None if timestamp is None else _time(timestamp).isoformat()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: OvenCoordinator = entry.runtime_data
    async_register_actions()
    async_add_entities(
        cls(coordinator) for cls in (StateSensor, StageSensor, StageEndSensor, PhaseSensor, PreheatTimeSensor)
    )


class OvenSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    key: str

    def __init__(self, coordinator: OvenCoordinator) -> None:
        self.coordinator = coordinator
        entry = coordinator.entry
        self._attr_translation_key = self.key
        self._attr_unique_id = f"{entry.entry_id}_{self.key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name=entry.title)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.coordinator.async_add_listener(self.async_write_ha_state))

    async def async_cook_action(self, **kwargs) -> None:
        """Actions aimed at a whole device reach every sensor; only the cook state sensor acts."""


class StateSensor(OvenSensor):
    key = "state"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATES
    _attr_icon = "mdi:stove"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # the attributes name the sibling entities, so a rename has to be re-read
        self.async_on_remove(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._registry_updated)
        )

    @callback
    def _registry_updated(self, _event) -> None:
        if self.extra_state_attributes != self._written:
            self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        return self.coordinator.cook.state

    def _sibling(self, key: str) -> str | None:
        return er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{self.coordinator.entry.entry_id}_{key}")

    @property
    def extra_state_attributes(self) -> dict:
        c = self.coordinator
        last = c.last_cook
        return {
            "oven_cook": True,
            "plan": format_plan(c.cook.plan),
            "stage": c.cook.stage,
            "ends_at": _iso(c.cook.ends_at),
            "changed_at": _iso(c.cook.changed_at),
            "power_entity": c.power_entity,
            "phase_entity": self._sibling("phase"),
            "stage_entity": self._sibling("stage"),
            "phase": c.tracker.phase,
            "phase_since": _iso(c.tracker.since),
            "preheat_minutes": c.preheat_minutes,
            "last_cook": last and {**last, "finished_at": _iso(last["finished_at"])},
        }

    _written: dict | None = None

    @callback
    def async_write_ha_state(self) -> None:
        self._written = self.extra_state_attributes
        super().async_write_ha_state()

    async def async_cook_action(self, action: str, **kwargs) -> None:
        await self.coordinator.async_command(action, **kwargs)


class StageSensor(OvenSensor):
    key = "stage"
    _attr_icon = "mdi:numeric"

    @property
    def native_value(self) -> int:
        return self.coordinator.cook.stage


class StageEndSensor(OvenSensor):
    key = "stage_end"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        return _time(self.coordinator.cook.ends_at)


class PhaseSensor(OvenSensor):
    key = "phase"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = PHASES

    @property
    def native_value(self) -> str:
        return self.coordinator.tracker.phase

    @property
    def extra_state_attributes(self) -> dict:
        return {"since": _iso(self.coordinator.tracker.since), "heat_since": _iso(self.coordinator.tracker.heat_since)}


class PreheatTimeSensor(OvenSensor):
    key = "preheat_time"
    _attr_native_unit_of_measurement = "min"
    _attr_icon = "mdi:timer-sand"

    @property
    def native_value(self) -> float | None:
        return self.coordinator.preheat_minutes
