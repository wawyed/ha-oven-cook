"""The cook's state. Every command is guarded by the state it expects, so a stale or double tap does nothing.

idle -> planned -> cooking -> turn_food (waits for Continue) -> cooking -> ... -> done -> idle
"""

from dataclasses import dataclass, field


@dataclass
class Cook:
    state: str = "idle"
    plan: list[int] = field(default_factory=list)
    stage: int = 0
    ends_at: float | None = None
    changed_at: float = 0.0  # when `state` last changed


def _enter(c: Cook, state: str, now: float) -> None:
    if c.state != state:
        c.state = state
        c.changed_at = now


def _run_stage(c: Cook, stage: int, now: float) -> None:
    c.stage = stage
    c.ends_at = now + c.plan[stage - 1] * 60
    _enter(c, "cooking", now)


def set_plan(c: Cook, plan: list[int], now: float) -> bool:
    if c.state not in ("idle", "planned"):
        return False
    c.plan = list(plan)
    _enter(c, "planned", now)
    return True


def start(c: Cook, now: float, plan: list[int] | None = None) -> bool:
    """From idle only when the caller names a plan: an old "Dinner in" button names none."""
    if not (c.state == "planned" or (c.state == "idle" and plan)):
        return False
    if plan:
        c.plan = list(plan)
    if not c.plan:
        return False
    _run_stage(c, 1, now)
    return True


def resume(c: Cook, now: float) -> bool:
    """Continue after "turn the food": the only way the next stage starts."""
    if c.state != "turn_food" or c.stage >= len(c.plan):
        return False
    _run_stage(c, c.stage + 1, now)
    return True


def finish_stage(c: Cook, now: float, stage: int | None = None) -> bool:
    """End the running stage early. `stage` is the one the button was drawn for: a stale tap does nothing."""
    if c.state != "cooking" or stage not in (None, c.stage):
        return False
    if c.stage < len(c.plan):
        _run_stage(c, c.stage + 1, now)
    else:
        c.ends_at = None
        _enter(c, "done", now)
    return True


def extend(c: Cook, now: float, minutes: int = 5) -> bool:
    add = max(1, min(minutes, 60)) * 60
    if c.state == "cooking" and c.ends_at is not None:
        c.ends_at += add
    elif c.state == "done":
        c.ends_at = now + add
        _enter(c, "cooking", now)
    else:
        return False
    return True


def stage_done(c: Cook, now: float) -> bool:
    if c.state != "cooking":
        return False
    c.ends_at = None
    _enter(c, "turn_food" if c.stage < len(c.plan) else "done", now)
    return True


def clear(c: Cook, now: float) -> bool:
    c.stage = 0
    c.ends_at = None
    _enter(c, "idle", now)
    return True


def dismiss(c: Cook, now: float) -> bool:
    return clear(c, now) if c.state == "done" else False
