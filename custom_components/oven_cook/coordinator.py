"""One oven: watches its power sensor, runs the cook, and says when something happens.

All time-based rules go through `_process`, which handles whatever is due and then sets one timer for the
next deadline.
"""

import statistics
from collections.abc import Callable
from dataclasses import asdict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_entity_registry_updated_event,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import machine, record
from .const import (
    CONF_CUT_W,
    CONF_HEAT_W,
    CONF_OFF_W,
    CONF_POWER_SENSOR,
    DEFAULT_CUT_W,
    DEFAULT_HEAT_W,
    DEFAULT_OFF_W,
    DOMAIN,
)
from .phase import PhaseTracker, Thresholds
from .plan import format_plan

PLAN_TIMEOUT = 3 * 3600  # a plan nobody started
DONE_CLEARS = 300  # oven off this long after a finished cook
OFF_EVENT = 30  # oven off this long takes "Dinner's ready" away
USE_ENDS = 300  # oven off this long: the next heating is a new use
TURNED_ON = 10  # heating this long counts as switched on
PREHEAT_TIMEOUT = 45 * 60  # no cut-out within this of "preheating": record and announce nothing
LOG_LENGTH = 14


def store_for(hass: HomeAssistant, entry_id: str) -> Store:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}")


class OvenCoordinator:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.config = {**entry.data, **entry.options}
        self.power_entity: str = self.config[CONF_POWER_SENSOR]
        self.thresholds = Thresholds(
            heat_w=self.config.get(CONF_HEAT_W, DEFAULT_HEAT_W),
            cut_w=self.config.get(CONF_CUT_W, DEFAULT_CUT_W),
            off_w=self.config.get(CONF_OFF_W, DEFAULT_OFF_W),
        )
        self.cook = machine.Cook()
        self.tracker = PhaseTracker(self.thresholds)
        self.run = record.Run()
        self.last_cook: dict | None = None
        self.power_w: float | None = None
        self.previous_state = "idle"  # the cook state before the latest change
        self.finished_early = False  # the latest state change was someone tapping Finish
        self._log: list[float] = []
        self._used_on = False
        self._used_preheat = False
        self._high_since: float | None = None
        self._off_since: float | None = None
        self._off_sent = False
        self._preheat_key: str | None = None  # what the preheating notification shows; None: there is none
        self._preheat_dismissed = False  # swiped away: stays away for this use
        self.preheat_now = 0.0  # the time the latest preheating decision was made at
        self._ready = False  # cook deadlines wait for Home Assistant to have started
        self._timer: CALLBACK_TYPE | None = None
        self._stopped = False
        self._listeners: list[Callable[[], None]] = []
        self._event_listeners: list[Callable[[str], None]] = []
        self._store = store_for(hass, entry.entry_id)

    @property
    def preheat_minutes(self) -> float | None:
        return round(statistics.median(self._log), 1) if self._log else None

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        if "cook" in data:
            self.cook = machine.Cook(**data["cook"])
        if "tracker" in data:
            self.tracker = PhaseTracker.from_dict(self.thresholds, data["tracker"])
        if "run" in data:
            self.run = record.Run(**data["run"])
            self.run.trusted = False  # readings were missed while this was not running
        self.last_cook = data.get("last_cook")
        self._log = data.get("log", [])
        self._used_on = data.get("used_on", False)
        self._used_preheat = data.get("used_preheat", False)
        self._off_since = data.get("off_since")
        self._off_sent = data.get("off_sent", False)
        self._preheat_key = data.get("preheat_key")
        self._preheat_dismissed = data.get("preheat_dismissed", False)
        self.previous_state = self.cook.state

    @callback
    def async_start(self) -> None:
        self.entry.async_on_unload(
            async_track_state_change_event(self.hass, [self.power_entity], self._power_changed)
        )
        self.entry.async_on_unload(
            async_track_entity_registry_updated_event(self.hass, self.power_entity, self._power_renamed)
        )
        self._read_power()
        self.entry.async_on_unload(async_at_started(self.hass, self._started))

    async def async_stop(self) -> None:
        # the listeners are only removed after unload returns: nothing may run or save again from here
        self._stopped = True
        self._cancel_timer()
        await self._store.async_save(self._data())

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def async_add_event_listener(self, listener: Callable[[str], None]) -> CALLBACK_TYPE:
        """Kinds: state, time, oven_off, turned_on, preheating, preheating_end, preheated."""
        self._event_listeners.append(listener)
        return lambda: self._event_listeners.remove(listener)

    async def async_command(self, name: str, **kwargs) -> bool:
        """Run a machine command (set_plan, start, resume, finish_stage, extend, clear, dismiss)."""
        before = self._snapshot()
        done = getattr(machine, name)(self.cook, now=self.now(), **kwargs)
        if done:
            self._cook_changed(before, early=name == "finish_stage")
            self._process()
        return done

    @callback
    def async_dismiss_preheat(self) -> None:
        if self._preheat_key is not None:
            self._preheat_dismissed = True
            self._store.async_delay_save(self._data, 1)

    @staticmethod
    def now() -> float:
        return dt_util.utcnow().timestamp()

    @callback
    def _started(self, _hass: HomeAssistant) -> None:
        self._ready = True
        self._process()

    @callback
    def _power_renamed(self, event: Event) -> None:
        """Keep following the sensor: the new id is saved, which reloads the entry."""
        new = event.data.get("entity_id")
        if event.data["action"] != "update" or new == self.power_entity:
            return
        entry = self.entry
        self.hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_POWER_SENSOR: new},
            options={**entry.options, CONF_POWER_SENSOR: new} if entry.options else entry.options,
        )

    @callback
    def _power_changed(self, _event: Event) -> None:
        self._read_power()
        self._process()

    def _watts(self) -> float | None:
        state = self.hass.states.get(self.power_entity)
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value * 1000 if state.attributes.get("unit_of_measurement") == "kW" else value

    @callback
    def _read_power(self) -> None:
        if self._stopped:
            return
        now = self.now()
        self.tracker.tick(now)
        watts = self.power_w = self._watts()
        before = self.tracker.phase
        self.tracker.update(watts, now)
        record.meter_read(self.run, watts, now)
        if self.cook.state in ("idle", "planned"):
            if self.tracker.phase == "off":
                record.meter_stop(self.run)
            elif before == "off":
                record.meter_start(self.run, watts, now)
        if before != "preheated" and self.tracker.phase == "preheated":
            self._preheated(now)

        if watts is None or watts <= self.thresholds.heat_w:
            self._high_since = None
        elif self._high_since is None:
            self._high_since = now

        if watts is None:
            self._off_since = None  # unavailable is not off, and not on either
        elif watts >= self.thresholds.off_w:
            self._off_since = None
            self._off_sent = False
        elif self._off_since is None:
            self._off_since = now

    def _preheated(self, now: float) -> None:
        started = self.tracker.heat_since
        if self._used_preheat or started is None:
            return
        if now - (started + self.thresholds.hold_s) > PREHEAT_TIMEOUT:
            return
        self._used_preheat = True
        self._log = [round((now - started) / 60, 1), *self._log][:LOG_LENGTH]
        self._emit("preheated")

    @callback
    def _process(self, _when=None) -> None:
        """Handle everything that is due, publish, and set the next timer."""
        if self._stopped:
            return
        now = self.now()
        self.tracker.tick(now)

        if self._high_since is not None and not self._used_on and now >= self._high_since + TURNED_ON:
            self._used_on = True
            self._emit("turned_on")
        if self._off_since is not None:
            if not self._off_sent and now >= self._off_since + OFF_EVENT:
                self._off_sent = True
                self._emit("oven_off")
            if now >= self._off_since + USE_ENDS:
                self._used_on = self._used_preheat = self._preheat_dismissed = False

        if self._ready:
            self._process_cook(now)
            self._process_preheat(now)

        for update in list(self._listeners):
            update()
        self._store.async_delay_save(self._data, 1)
        self._schedule(now)

    def _process_cook(self, now: float) -> None:
        before = self._snapshot()
        c = self.cook
        if c.state == "cooking" and c.ends_at is not None and now >= c.ends_at:
            machine.stage_done(c, now)
        elif c.state == "planned" and now >= c.changed_at + PLAN_TIMEOUT:
            machine.clear(c, now)
        elif c.state == "done" and self._off_since is not None:
            if now >= max(self._off_since, c.changed_at) + DONE_CLEARS:
                machine.dismiss(c, now)
        self._cook_changed(before)

    def _preheat_end(self) -> float:
        """When a run that never cuts out stops being called preheating."""
        return self.tracker.heat_since + self.thresholds.hold_s + PREHEAT_TIMEOUT

    def _preheat_due(self) -> float | None:
        """When the estimate says the oven will be hot."""
        estimate = self.preheat_minutes
        return None if estimate is None else self.tracker.heat_since + estimate * 60

    def _process_preheat(self, now: float) -> None:
        key = None
        if (
            self.tracker.phase == "preheating"
            and not self._used_preheat
            and self.cook.state in ("idle", "planned")
            and now < self._preheat_end()
        ):
            due = self._preheat_due()
            mode = "up" if due is None else "down" if now < due else "soon"
            plan = format_plan(self.cook.plan) if self.cook.state == "planned" else ""
            key = f"{mode}:{plan}"
        if key == self._preheat_key:
            return
        self._preheat_key = key
        self.preheat_now = now
        if key is None:
            self._emit("preheating_end")
        elif not self._preheat_dismissed:
            self._emit("preheating")

    def _snapshot(self) -> tuple[str, int, float | None]:
        return self.cook.state, self.cook.stage, self.cook.ends_at

    def _cook_changed(self, before: tuple[str, int, float | None], early: bool = False) -> None:
        state = before[0]
        if self.cook.state != state:
            self.previous_state = state
            self.finished_early = early
            self._record(state)
            self._emit("state")
        elif self._snapshot() != before:
            self._emit("time")

    def _record(self, before: str) -> None:
        """Follow a change of cook state for the last cook summary."""
        state = self.cook.state
        if state == "cooking" and before in ("idle", "planned"):
            self.run.started = self.cook.changed_at
            if self.run.wh is None:
                record.meter_start(self.run, self.power_w, self.cook.changed_at)
        elif state == "done":
            self.last_cook = record.summary(self.run, self.cook) or self.last_cook
        elif state == "idle" and (before == "done" or self.run.recorded):
            self.run = record.Run()
        elif state == "idle":  # cancelled, or a plan cleared: the same heating carries on to the next cook
            self.run.started = None
            if self.tracker.phase == "off":
                record.meter_stop(self.run)

    def _emit(self, kind: str) -> None:
        for listener in list(self._event_listeners):
            listener(kind)

    def _schedule(self, now: float) -> None:
        self._cancel_timer()
        c = self.cook
        due = [self.tracker.next_deadline()]
        if self.tracker.phase == "preheating":
            due += [self._preheat_due(), self._preheat_end()]
        if self._high_since is not None and not self._used_on:
            due.append(self._high_since + TURNED_ON)
        if self._off_since is not None:
            due += [self._off_since + OFF_EVENT, self._off_since + USE_ENDS]
        if self._ready:
            if c.state == "cooking":
                due.append(c.ends_at)
            elif c.state == "planned":
                due.append(c.changed_at + PLAN_TIMEOUT)
            elif c.state == "done" and self._off_since is not None:
                due.append(max(self._off_since, c.changed_at) + DONE_CLEARS)
        future = [d for d in due if d is not None and d > now]
        if future:
            self._timer = async_track_point_in_utc_time(
                self.hass, self._process, dt_util.utc_from_timestamp(min(future))
            )

    def _cancel_timer(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None

    def _data(self) -> dict:
        return {
            "cook": asdict(self.cook),
            "tracker": self.tracker.as_dict(),
            "run": asdict(self.run),
            "last_cook": self.last_cook,
            "log": self._log,
            "used_on": self._used_on,
            "used_preheat": self._used_preheat,
            "off_since": self._off_since,
            "off_sent": self._off_sent,
            "preheat_key": self._preheat_key,
            "preheat_dismissed": self._preheat_dismissed,
        }
