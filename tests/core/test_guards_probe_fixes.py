"""W32, Q2 and "After the approval": the probe's finer rules, which the first tests of the probe
(``test_guards_probe``) leave out — a warmer value must show two steps running, a write that fails
ends the probe, the value goes on the entity's own grid and never above its maximum, an accepted
lowest water falls only after two steps showing less, the request must show two steps on the
return, and a probe's value is never the value from before the plugin.

Small simulated boilers are driven step by step (``House``); what the boiler is sent and whether
control is given back is asserted. A write above the request is the probe's water."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.guards import (
    DAY,
    WARM_WAITS,
    GuardContext,
    GuardEvent,
    GuardState,
    WriteKind,
    after_hand_back,
    for_new_session,
    plan_write,
    write_failed,
)
from custom_components.vtherm_smart_boiler.core.probe import PROBE_LONGEST_S, probe_value

from .test_guards_probe import (
    HIGHEST,
    LATE,
    LOW,
    PROBED,
    REQUEST,
    Boiler,
    House,
    accepted_house,
    warm_house,
)

STEP = 10.0  # the house's step, seconds


def probe_writes(house: House) -> list[float]:
    """When the probe's value went out."""
    return house.kinds(WriteKind.PROBE)


def first_probe_without_a_wait() -> float:
    """When the probe starts where nothing makes it wait."""
    return probe_writes(warm_house().run(400.0))[0]


def failing_writes(house: House, fails) -> House:
    """Makes the writes ``fails(house, write)`` says fail: the boiler never gets them, and the
    guard is told so (``write_failed``), as control tells it. Returns the house."""
    saved: dict[str, tuple[float | None, float]] = {}
    house_run = house.run

    def reads(h: House, shown: float) -> float:
        saved["boiler"] = (h.boiler.given, h.boiler.given_at)
        return shown

    def controller(h: House) -> None:
        if h.writes and h.writes[-1].t == h.t and fails(h, h.writes[-1]):
            h.state = write_failed(h.state)
            h.boiler.given, h.boiler.given_at = saved["boiler"]

    house.run = lambda seconds, *args, **kw: house_run(  # type: ignore[method-assign]
        seconds, *args, reads=kw.pop("reads", reads), controller=controller, **kw
    )
    return house


# --- a warmer value must show two steps first ------------------------------------------------


def test_the_number_of_steps_a_reaction_waits_for_the_probe() -> None:
    assert WARM_WAITS == 2


def test_a_warmer_value_back_after_an_unknown_read_back_waits_a_step_for_its_second() -> None:
    """A reaction due just as the read-back returns after being unknown: the warmer value has
    shown one step only. Nothing is written or counted for it; the probe comes at the next step,
    and control is not given back."""
    due = first_probe_without_a_wait()
    house = warm_house().run(due - 20.0 - 300.0)  # up to the two steps with nothing read
    house.run(20.0, reads=lambda h, shown: None)
    before = len(house.writes)
    house.run(30.0)
    assert probe_writes(house) == [due + STEP]
    assert not [
        w for w in house.writes[before:] if w.t <= due and w.kind is not WriteKind.KEEPALIVE
    ]
    assert house.events == []
    assert house.given_back is None
    house.run(1800.0)
    assert house.state.lowest_water == LOW
    assert len(house.probes) == 1


def test_a_warmer_value_that_never_holds_waits_two_steps_and_is_then_judged_as_before() -> None:
    """The boiler shows a different warmer value at every step: it never shows one twice running.
    The reaction waits at most ``WARM_WAITS`` steps — nothing written, nothing counted — and then
    is the one it was before the probe: another controller's value, control given back. No probe
    is ever made for it."""
    due = first_probe_without_a_wait()
    house = warm_house().run(due - 20.0 - 300.0)
    assert house.given_back is None
    shown_at = house.t
    house.run(300.0, reads=lambda h, shown: shown + 0.7 * (1 + int(h.t // STEP) % 2))
    assert probe_writes(house) == []
    assert house.probes == []
    assert house.state.probes == ()
    assert house.state.probes_ended == ()
    assert house.given_back is not None
    waited = house.given_back - due
    assert waited >= WARM_WAITS * STEP, (waited, shown_at)
    assert waited <= (WARM_WAITS + 1) * STEP, (waited, shown_at)
    assert house.seen(GuardEvent.OUTSIDE_CHANGE) == [house.given_back]
    assert len(house.kinds(WriteKind.REWRITE)) == 1  # nothing written or counted meanwhile


def test_a_warmer_value_that_holds_for_two_steps_is_probed_without_a_wait() -> None:
    """Nothing is delayed where the warmer value has shown two steps already: the probe comes at
    the first step it is due."""
    assert first_probe_without_a_wait() == probe_writes(warm_house().run(900.0))[0]


# --- a probe whose write fails ---------------------------------------------------------------


def test_a_probe_whose_write_fails_ends_at_the_next_step_with_no_verdict() -> None:
    """The warmer value never reached the boiler: the request goes out in its place at the very
    next step, the probe is one of the day's ended ones, none with a verdict, and the probe's value
    is not sent again for it."""
    house = failing_writes(warm_house(), lambda h, w: w.kind is WriteKind.PROBE)
    house.run(300.0)
    [failed] = probe_writes(house)
    at = [w for w in house.writes if w.t == failed + STEP]
    assert [(w.value, w.kind) for w in at] == [(REQUEST, WriteKind.RESEND)]
    assert not [
        w for w in house.writes if failed < w.t <= failed + 60.0 and w.kind is WriteKind.PROBE
    ]
    assert house.state.probe is None
    assert len(house.state.probes_ended) == 1
    assert house.state.probes == ()
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []
    assert house.given_back is None


def test_a_probe_whose_writes_keep_failing_holds_the_request_back_one_step_only() -> None:
    """Every probe's write fails: three probes a day at most, each ending at the next step, so the
    request is never kept waiting; after the third the value is judged as before."""
    house = failing_writes(warm_house(), lambda h, w: w.kind is WriteKind.PROBE)
    house.run(3 * 3600.0)
    sent = probe_writes(house)
    assert 1 <= len(sent) <= 3
    for at in sent:
        assert any(
            w.t == at + STEP and w.value == REQUEST and w.kind is WriteKind.RESEND
            for w in house.writes
        )
    assert house.state.probes == ()


def test_the_five_minutes_of_the_return_run_on_whatever_fails() -> None:
    """The boiler followed the probe; the request does not go through, again and again: the
    return's five minutes do not start afresh with each try. The probe ends without a verdict
    within them, the request is written, and the day's counts have it among the ended ones."""
    house = warm_house()
    while house.state.probe is None or house.state.probe.phase != "returning":
        house.run(STEP)
        assert house.t < 3600.0
    returned_at = house.t
    started = house.state.probe.started_at
    house = failing_writes(house, lambda h, w: h.state.probe is not None)
    while not house.state.probes_ended:
        house.run(STEP)
        assert house.t < returned_at + 2 * PROBE_LONGEST_S, "the return never ended"
    ended_at = house.t - STEP  # the step it ended in
    assert PROBE_LONGEST_S - 2 * STEP <= ended_at - returned_at <= PROBE_LONGEST_S + 2 * STEP
    assert house.state.probes_ended == (started,)
    assert house.state.probes == ()
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []
    assert house.given_back is None
    assert house.writes[-1].value == REQUEST
    assert house.writes[-1].t == ended_at


# --- the entity's grid and maximum -----------------------------------------------------------


@pytest.mark.parametrize(
    ("step", "base", "highest"),
    [
        (0.5, 0.25, HIGHEST),  # steps counted from the entity's own lowest value
        (0.3, 5.0, HIGHEST),
        (1.0, 0.0, HIGHEST),
        (0.1, 0.0, HIGHEST),
        (0.5, 0.25, 40.2),  # a maximum that is not on the grid: the value just inside it
        (1.0, 0.5, 40.4),
    ],
    ids=["from_0.25", "from_5_by_0.3", "whole", "tenths", "max_off_grid", "whole_from_half"],
)
def test_the_probe_is_put_on_the_entitys_grid_and_never_above_its_maximum(
    step: float, base: float, highest: float
) -> None:
    house = warm_house(Boiler(lowest=37.7)).run(
        1800.0, step_k=step, step_base=base, highest=highest
    )
    [probe] = house.probes
    for value in probe.values:
        n = (value - base) / step
        assert abs(n - round(n)) < 1e-6, value  # on the grid
        assert value <= highest + 1e-6
        assert value - 37.7 > 1.0  # still a probe, well above what is shown
    assert house.state.lowest_water == 37.7
    assert house.given_back is None


def test_a_probe_is_made_only_where_a_grid_value_lies_far_enough_above_the_water() -> None:
    """Whole steps of 4 °C from 0: 44 is the nearest grid value below the highest water 45.3,
    which is less than 1 °C above 43.3: no probe; the value is judged as any other."""
    house = warm_house(Boiler(lowest=43.3)).run(2 * 3600.0, step_k=4.0, step_base=0.0, highest=45.3)
    assert probe_writes(house) == []
    assert house.probes == []
    for write in house.writes:
        assert write.value <= max(45.3, write.desired)
    assert house.given_back is not None


@pytest.mark.parametrize(
    ("shown", "step", "base", "highest", "expected"),
    [
        (43.3, 0.5, 0.0, 60.0, 45.5),
        (43.3, 0.5, 0.25, 60.0, 45.25),
        (43.3, 1.0, 0.0, 60.0, 45.0),
        (43.3, 0.0, 0.0, 60.0, 45.3),  # no grid: the value itself
        (43.3, 0.5, 0.0, 45.3, 45.0),  # the nearest grid value is above the maximum: the one below
        (43.0, 0.5, 0.0, 45.0, 45.0),  # exactly at the maximum
        (43.3, 4.0, 0.0, 45.3, None),  # the grid value below is under 1 °C above
        (43.3, 0.5, 0.0, 44.9, None),  # read-back + 2 °C above the highest water
        (43.3, 0.5, 0.0, None, None),  # the highest water not known
        (math.nan, 0.5, 0.0, 60.0, None),
        (43.3, 0.5, 0.0, math.nan, None),
        (43.3, 0.5, 0.0, math.inf, None),
        (math.inf, 0.5, 0.0, 60.0, None),
    ],
)
def test_the_probes_value_by_the_grid_and_the_highest_water(
    shown: float, step: float, base: float, highest: float | None, expected: float | None
) -> None:
    value = probe_value(shown, step, highest, base)
    if expected is None:
        assert value is None
    else:
        assert value == pytest.approx(expected)


@pytest.mark.parametrize("step", [math.nan, -0.5, math.inf])
def test_a_step_that_is_no_grid_gives_the_value_itself_or_no_probe(step: float) -> None:
    """Negative: a step that is not a positive number is no grid; never NaN or an infinity sent."""
    value = probe_value(43.3, step, 60.0, 0.0)
    assert value is None or (math.isfinite(value) and 44.3 < value <= 60.0)


# --- an accepted lowest water falls only after two steps ------------------------------------


def test_one_low_reading_does_not_lower_the_accepted_lowest_water() -> None:
    """A single step showing less — 34, above the request — leaves 38 as it was: the next right
    reading is no rise of 4 °C, which would need a new probe."""
    house = accepted_house()
    house.run(120.0)
    house.run(STEP, reads=lambda h, shown: 34.0)
    assert house.state.lowest_water == LOW
    house.run(3600.0)
    assert house.state.lowest_water == LOW
    assert len(house.probes) == 1
    assert house.given_back is None
    assert {w.value for w in house.writes if w.t > house.probes[0].end} == {REQUEST}


def test_a_lower_value_shown_two_steps_running_becomes_the_lowest_water() -> None:
    house = accepted_house()
    house.run(120.0)
    house.run(2 * STEP, reads=lambda h, shown: 34.0)
    house.run(STEP, reads=lambda h, shown: 34.0)
    assert house.state.lowest_water == 34.0
    assert house.given_back is None
    assert len(house.probes) == 1


def test_the_request_shown_for_one_step_does_not_lower_the_accepted_lowest_water() -> None:
    """One reading of the request itself (33) is no sign that the boiler's lowest water is gone."""
    house = accepted_house()
    house.run(120.0)
    house.run(STEP, reads=lambda h, shown: REQUEST)
    assert house.state.lowest_water == LOW
    house.run(1800.0)
    assert house.state.lowest_water == LOW
    assert len(house.probes) == 1
    assert house.given_back is None


def test_the_request_shown_two_steps_running_lowers_the_accepted_lowest_water() -> None:
    """The boiler's curve fell below the request: from two steps of the request on, nothing is held
    above it, and the value is no lowest water any more."""
    house = accepted_house()
    house.run(120.0)
    house.run(3 * STEP, reads=lambda h, shown: REQUEST)
    assert house.state.lowest_water is None or house.state.lowest_water <= REQUEST + 0.5
    assert house.given_back is None


def test_the_request_shown_in_two_steps_with_another_value_between_does_not_count() -> None:
    """Two readings of the request that are not running steps — a warmer value between — do not
    lower the accepted lowest water."""
    house = accepted_house()
    house.run(120.0)
    house.run(STEP, reads=lambda h, shown: REQUEST)
    house.run(STEP)
    house.run(STEP, reads=lambda h, shown: REQUEST)
    house.run(STEP)
    assert house.state.lowest_water == LOW
    assert house.given_back is None


# --- the request shown on the return ---------------------------------------------------------


def _returning(house: House) -> House:
    while house.state.probe is None or house.state.probe.phase != "returning":
        house.run(STEP)
        assert house.t < 3600.0
    return house


def test_one_reading_of_the_request_on_the_return_is_not_yet_no_lowest_water() -> None:
    """The boiler followed the probe and, asked for the request again, shows it for one step only:
    that starts the earlier value's two minutes afresh, and its lowest water is found."""
    house = _returning(warm_house())
    at = house.t + 2 * STEP
    house.run(600.0, reads=lambda h, shown: REQUEST if h.t == at else shown)
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) != []
    assert house.state.lowest_water == LOW
    assert house.given_back is None


def test_the_request_shown_two_steps_running_on_the_return_is_no_lowest_water() -> None:
    """Two steps showing the request: the boiler has no such lowest water. No lowest water is
    found, the probe is one of the day's, and no second probe is made for that value."""
    house = _returning(warm_house())
    at = house.t + 2 * STEP
    house.run(900.0, reads=lambda h, shown: REQUEST if at <= h.t < at + 2 * STEP else shown)
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []
    assert house.state.lowest_water is None
    assert len(house.probes) == 1
    assert len(house.state.probes) == 1
    assert house.state.not_lowest is not None


def test_the_request_shown_two_steps_apart_on_the_return_is_not_running_steps() -> None:
    house = _returning(warm_house())
    at = house.t + 2 * STEP
    shown_at = {at, at + 2 * STEP}
    house.run(600.0, reads=lambda h, shown: REQUEST if h.t in shown_at else shown)
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) != []
    assert house.state.lowest_water == LOW


# --- a probe's value is never the value from before the plugin -------------------------------

PROBE_VALUE = 40.0


def _after_a_probe(how: str) -> GuardState:
    """The guard's state as a new session or the unit that takes over has it, while the boiler may
    still hold the probe's value."""
    house = warm_house().run(300.0)
    assert house.state.probe is not None
    now = house.clock + house.t
    state = house.state
    if how == "hand_back":
        return after_hand_back(state)
    if how == "new_session":
        return for_new_session(after_hand_back(state), now)
    return GuardState(probed=(now, PROBE_VALUE))  # a restart: read back from the store


@pytest.mark.parametrize("how", ["hand_back", "new_session", "restart"])
def test_a_probes_value_the_boiler_may_hold_is_kept_through_a_hand_back_a_session_and_a_restart(
    how: str,
) -> None:
    state = _after_a_probe(how)
    assert state.probe is None
    assert state.probe_held == PROBE_VALUE
    # a hand-back keeps the session's own memory: the value that was there before the plugin
    assert state.baseline == (20.0 if how == "hand_back" else None)


@pytest.mark.parametrize("how", ["hand_back", "new_session", "restart"])
def test_the_probes_value_the_boiler_still_shows_is_not_the_value_from_before_the_plugin(
    how: str,
) -> None:
    """The boiler still shows 40; control asks for 33: 40 is the plugin's own, never the baseline.
    Without the probe's value remembered it would be learnt as the one from before."""
    state = _after_a_probe(how)
    now = LATE + 700.0
    result = plan_write(state, REQUEST, PROBE_VALUE, now, PROBED, GuardContext(heating=True))
    assert result.state.baseline == (20.0 if how == "hand_back" else None)
    assert result.state.blocked is None
    assert result.events == ()
    assert result.action is not None
    assert result.action.value == REQUEST
    if how != "hand_back":
        # the same step without it: 40 is taken for the value from before the plugin
        context = GuardContext(heating=True)
        plain = plan_write(GuardState(), REQUEST, PROBE_VALUE, now, PROBED, context)
        assert plain.state.baseline == PROBE_VALUE


def test_the_probes_value_is_forgotten_once_the_read_back_shows_another_value() -> None:
    state = _after_a_probe("new_session")
    result = plan_write(state, REQUEST, 35.0, LATE + 700.0, PROBED, GuardContext(heating=True))
    assert result.state.probe_held is None
    again = plan_write(
        result.state, REQUEST, PROBE_VALUE, LATE + 800.0, PROBED, GuardContext(heating=True)
    )
    assert again.state.probe_held is None  # a later 40 is whatever it is, not the probe's


@pytest.mark.parametrize("shown", [0.0, None], ids=["zero", "unknown"])
def test_a_zero_or_an_unknown_read_back_does_not_end_the_probes_value(shown: float | None) -> None:
    """A 0 or an unknown reading says nothing about what the boiler holds."""
    state = _after_a_probe("new_session")
    result = plan_write(state, REQUEST, shown, LATE + 700.0, PROBED, GuardContext(heating=True))
    assert result.state.probe_held == PROBE_VALUE


def test_the_probes_value_is_forgotten_after_a_day() -> None:
    house = warm_house().run(300.0)
    now = house.clock + house.t
    state = after_hand_back(house.state)
    assert for_new_session(state, now + DAY - 60.0).probe_held == PROBE_VALUE
    assert for_new_session(state, now + DAY + 60.0).probe_held is None


def test_a_probes_value_dated_after_the_clock_is_brought_back_to_it() -> None:
    """A clock set back: the time the value was asked for is never in the future."""
    state = replace(GuardState(), probed=(LATE + 9999.0, PROBE_VALUE))
    result = plan_write(state, REQUEST, 35.0, LATE, PROBED, GuardContext(heating=True))
    assert result.state.probed is None or result.state.probed[0] <= LATE
