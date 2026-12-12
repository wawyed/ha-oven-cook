import pytest

from custom_components.oven_cook import machine as m


def cooking(plan=(10, 10)):
    c = m.Cook()
    assert m.start(c, 0, list(plan))
    return c


def test_set_plan_only_from_idle_or_planned():
    c = m.Cook()
    assert m.set_plan(c, [20], 5) and (c.state, c.plan, c.changed_at) == ("planned", [20], 5)
    assert m.set_plan(c, [30], 9) and (c.plan, c.changed_at) == ([30], 5)  # no state change
    c = cooking()
    assert not m.set_plan(c, [45], 1) and c.plan == [10, 10]


def test_start_uses_the_stored_plan_when_planned():
    c = m.Cook()
    m.set_plan(c, [20], 0)
    assert m.start(c, 100)
    assert (c.state, c.stage, c.ends_at, c.changed_at) == ("cooking", 1, 1300, 100)


def test_start_from_idle_needs_a_plan():
    c = m.Cook(plan=[20])
    assert not m.start(c, 0) and c.state == "idle"  # an old "Dinner in" tap does nothing
    assert m.start(c, 0, [10])
    assert not m.start(c, 5, [30]) and c.plan == [10]


def test_a_stage_never_starts_by_itself():
    c = cooking()
    assert m.stage_done(c, 600)
    assert (c.state, c.stage, c.ends_at) == ("turn_food", 1, None)
    assert not m.stage_done(c, 1200)


def test_last_stage_is_done():
    c = cooking([10])
    assert m.stage_done(c, 600) and (c.state, c.changed_at) == ("done", 600)


def test_second_continue_is_ignored():
    c = cooking([10, 10, 10])
    m.stage_done(c, 600)
    assert m.resume(c, 700) and not m.resume(c, 700)
    assert (c.stage, c.ends_at, c.state) == (2, 1300, "cooking")


def test_extend_adds_to_the_running_stage():
    c = cooking([10])
    assert m.extend(c, 100)
    assert (c.ends_at, c.state, c.changed_at) == (900, "cooking", 0)


@pytest.mark.parametrize(("minutes", "seconds"), [(0, 60), (-5, 60), (90, 3600), (2, 120)])
def test_extend_clamps_to_1_to_60_minutes(minutes, seconds):
    c = cooking([10])
    m.extend(c, 0, minutes)
    assert c.ends_at == 600 + seconds


def test_extend_gives_a_finished_cook_more_time():
    c = cooking([10, 10])
    m.stage_done(c, 600), m.resume(c, 600), m.stage_done(c, 1200)
    assert m.extend(c, 2000)
    assert (c.state, c.stage, c.ends_at, c.changed_at) == ("cooking", 2, 2300, 2000)


@pytest.mark.parametrize("state", ["idle", "planned", "turn_food"])
def test_extend_is_ignored_elsewhere(state):
    c = m.Cook(state=state, plan=[10, 10])
    assert not m.extend(c, 0) and c.state == state


def test_dismiss_only_from_done():
    c = cooking([10])
    assert not m.dismiss(c, 1)
    m.stage_done(c, 600)
    assert m.dismiss(c, 700) and (c.state, c.stage, c.ends_at) == ("idle", 0, None)


def test_clear_cancels_and_keeps_the_plan():
    c = cooking()
    assert m.clear(c, 50)
    assert (c.state, c.stage, c.ends_at, c.plan, c.changed_at) == ("idle", 0, None, [10, 10], 50)


def test_finish_stage_starts_the_next_one_in_full():
    c = m.Cook("cooking", [10, 15], 1, 700.0, 100.0)
    assert m.finish_stage(c, 200.0, stage=1)
    assert (c.state, c.stage, c.ends_at) == ("cooking", 2, 200.0 + 900)


def test_finish_stage_on_the_last_stage_is_done():
    c = m.Cook("cooking", [10], 1, 700.0, 100.0)
    assert m.finish_stage(c, 200.0)
    assert (c.state, c.ends_at) == ("done", None)


def test_finish_stage_ignores_a_stale_stage_and_other_states():
    c = m.Cook("cooking", [10, 15], 2, 700.0, 100.0)
    assert not m.finish_stage(c, 200.0, stage=1)
    for state in ("idle", "planned", "turn_food", "done"):
        assert not m.finish_stage(m.Cook(state, [10, 15], 1), 200.0)
