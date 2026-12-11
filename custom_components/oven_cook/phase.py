"""The oven's phase from its power draw."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    heat_w: float = 1500  # element on full: preheating
    cut_w: float = 300  # first reading under this after a real run: preheated
    off_w: float = 60  # hot-idle draws about 100 W between thermostat cycles
    hold_s: float = 180


class PhaseTracker:
    """off -> starting -> preheating -> preheated; any reading under off_w is off.

    `since` is when the current run began (or, once preheated, when it cut out);
    `heat_since` is when the heating run behind preheating / preheated began.
    """

    def __init__(self, thresholds: Thresholds) -> None:
        self.thresholds = thresholds
        self.phase = "off"
        self.since: float | None = None
        self.heat_since: float | None = None
        self._run_start: float | None = None

    def update(self, watts: float | None, now: float) -> None:
        """Take a new reading. None (unavailable) neither ends nor starts a run."""
        self.tick(now)
        if watts is None:
            return
        th = self.thresholds
        if watts < th.off_w:
            self._off()
        elif self.phase == "preheated":
            return
        elif watts > th.heat_w:
            if self._run_start is None:
                self._run_start = self.since = now
                self.phase = "starting"
        elif self._run_start is not None:
            if now - self._run_start < th.hold_s:
                self._off()
            elif watts < th.cut_w:
                self.phase = "preheated"
                self.since = now
                self.heat_since = self._run_start
                self._run_start = None

    def tick(self, now: float) -> None:
        """Let time pass: a run that has lasted hold_s is preheating."""
        deadline = self.next_deadline()
        if deadline is not None and now >= deadline:
            self.phase = "preheating"
            self.heat_since = self._run_start

    def next_deadline(self) -> float | None:
        if self.phase != "starting" or self._run_start is None:
            return None
        return self._run_start + self.thresholds.hold_s

    def as_dict(self) -> dict:
        return {
            "phase": self.phase,
            "since": self.since,
            "heat_since": self.heat_since,
            "run_start": self._run_start,
        }

    @classmethod
    def from_dict(cls, thresholds: Thresholds, data: dict) -> "PhaseTracker":
        tracker = cls(thresholds)
        tracker.phase = data.get("phase", "off")
        tracker.since = data.get("since")
        tracker.heat_since = data.get("heat_since")
        tracker._run_start = data.get("run_start")
        return tracker

    def _off(self) -> None:
        self.phase = "off"
        self.since = self.heat_since = self._run_start = None
