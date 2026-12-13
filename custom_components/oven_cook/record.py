"""What the current cook has taken so far: its start time and the electricity metered for it."""

from dataclasses import dataclass

from .machine import Cook
from .plan import format_plan


@dataclass
class Run:
    started: float | None = None  # when the first stage started
    wh: float | None = None  # None: not metering
    at: float = 0.0  # `wh` is up to here
    watts: float | None = None  # the reading that holds since `at`
    trusted: bool = True
    recorded: bool = False  # what is metered is already in a summary


def _accrue(r: Run, now: float) -> None:
    if r.wh is not None:
        r.wh += (r.watts or 0) * (now - r.at) / 3600
        r.at = now


def meter_start(r: Run, watts: float | None, now: float) -> None:
    r.wh, r.at, r.watts, r.trusted = 0.0, now, watts, watts is not None


def meter_read(r: Run, watts: float | None, now: float) -> None:
    if r.wh is None:
        return
    _accrue(r, now)
    r.watts = watts
    if watts is None:
        r.trusted = False


def meter_stop(r: Run) -> None:
    r.wh = None


def summary(r: Run, cook: Cook) -> dict | None:
    """The cook that has just become ready, or None if its start is not known."""
    if r.started is None:
        return None
    _accrue(r, cook.changed_at)
    r.recorded = True
    return {
        "finished_at": cook.changed_at,
        "plan": format_plan(cook.plan),
        "minutes": round((cook.changed_at - r.started) / 60),
        "kwh": round(r.wh / 1000, 2) if r.wh is not None and r.trusted else None,
    }
