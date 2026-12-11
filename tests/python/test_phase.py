from custom_components.oven_cook.phase import PhaseTracker, Thresholds


def run(rows, now_min):
    """rows: (minute, watts). Feed readings up to now, then let time pass to now."""
    t = PhaseTracker(Thresholds())
    for m, w in rows:
        if m > now_min:
            break
        t.tick(m * 60)
        t.update(w, m * 60)
    t.tick(now_min * 60)
    return t


def test_all_near_zero_is_off():
    t = run([(0, 0), (1, 0)], 2)
    assert (t.phase, t.since) == ("off", None)


def test_two_minutes_is_still_starting():
    t = run([(0, 0), (1, 2400)], 3)
    assert (t.phase, t.since) == ("starting", 60)


def test_flat_run_with_sparse_readings_becomes_preheating():
    t = run([(0, 0), (1, 2400)], 9)
    assert (t.phase, t.since, t.heat_since) == ("preheating", 60, 60)


def test_first_drop_after_a_real_run_is_preheated():
    t = run([(0, 0), (1, 2400), (9, 150)], 10)
    assert (t.phase, t.since, t.heat_since) == ("preheated", 540, 60)


def test_unavailable_readings_are_ignored():
    t = run([(1, 2400), (2, None), (6, None), (7, 2400)], 9)
    assert (t.phase, t.since) == ("preheating", 60)


def test_short_spike_never_preheats():
    t = run([(0, 0), (1, 2400), (3, 100)], 4)
    assert (t.phase, t.heat_since) == ("off", None)


def test_later_thermostat_cycles_stay_preheated():
    t = run([(0, 0), (1, 2400), (9, 100), (10, 2400), (11, 100)], 12)
    assert (t.phase, t.since) == ("preheated", 540)


def test_under_off_after_preheat_is_off():
    t = run([(0, 0), (1, 2400), (9, 100), (20, 34)], 21)
    assert (t.phase, t.since, t.heat_since) == ("off", None, None)


def test_tick_turns_a_silent_run_into_preheating():
    t = PhaseTracker(Thresholds())
    t.update(2400, 0)
    assert t.phase == "starting" and t.next_deadline() == 180
    t.tick(180)
    assert t.phase == "preheating" and t.next_deadline() is None


def test_survives_a_save_and_load():
    t = run([(1, 2400)], 2)
    back = PhaseTracker.from_dict(Thresholds(), t.as_dict())
    back.tick(240)
    assert (back.phase, back.heat_since) == ("preheating", 60)


def test_an_evening_with_standby_draw_and_thermostat_cycles():
    # off, a few watts of standby, an 8 minute preheat with jitter, 2 minute thermostat cycles, switched off
    rows = [(0, 0), (1, -78), (2, 34), (3, 2410), (3.5, 2385), (7, 2402), (11, 98)]
    for m in range(13, 33, 4):
        rows += [(m, 2395), (m + 1, 99)]
    rows += [(40, 21)]
    assert run(rows, 2.5).phase == "off"
    assert run(rows, 4).phase == "starting"
    assert run(rows, 7).phase == "preheating"
    assert run(rows, 12).phase == "preheated"
    assert run(rows, 30).phase == "preheated"
    assert run(rows, 41).phase == "off"
