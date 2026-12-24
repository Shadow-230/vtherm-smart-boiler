"""W32, R6.4: a setpoint read as 0 for a moment is not another controller. A 0 waits two minutes
before it is judged, is answered by one resend, and the fourth separate one within an hour is
judged as before. What the boiler gets, and whether control is given back, is asserted."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import ControlConfig
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.guards import (
    HOUR,
    REACTIONS,
    ZERO_COUNT,
    ZERO_WAIT_S,
    ZERO_WINDOW_S,
    ChangeClass,
    GuardConfig,
    GuardContext,
    GuardEvent,
    GuardResult,
    GuardState,
    Reaction,
    WriteAction,
    WriteKind,
    WriteType,
    plan_write,
)
from custom_components.vtherm_smart_boiler.core.loop import LoopConfig, LoopState, loop_step

from .test_guards import ECHOED, EXPIRING, HELD, LATE, ON, held, keep, result_of, step
from .test_loop import inputs

REST = 20.0  # what the boiler showed before the plugin, where that was not 0
BOTH = pytest.mark.parametrize("config", [HELD, EXPIRING], ids=["held", "expiring"])

Shows = Callable[[float], float | None]


def settled(config: GuardConfig = HELD, first: float | None = REST) -> GuardState:
    """45 sent at 0 and read back until 390 s: the start phase is long over."""
    return keep(held(config, first), config, 160.0, 390.0)


def drive(
    state: GuardState,
    end: float,
    shows: Shows,
    config: GuardConfig = HELD,
    *,
    start: float = 400.0,
    dhw: Callable[[float], bool] | None = None,
    outage_at: Callable[[float], float | None] | None = None,
) -> tuple[GuardState, list[tuple[float, GuardResult]]]:
    """Steps every 10 s from ``start`` to ``end`` (included), 45 asked for."""
    results = []
    t = start
    while t <= end:
        context = GuardContext(
            dhw=None if dhw is None else dhw(t),
            outage_at=None if outage_at is None else outage_at(t),
        )
        result = plan_write(state, 45.0, shows(t), t, config, context)
        state = result.state
        results.append((t, result))
        t += 10.0
    return state, results


def spells(starts: tuple[float, ...], lasts: float, value: float = 0.0) -> Shows:
    """45, but ``value`` for ``lasts`` seconds from each of ``starts``."""
    return lambda t: value if any(at <= t < at + lasts for at in starts) else 45.0


def reactions(results: list[tuple[float, GuardResult]]) -> list[tuple[float, WriteKind]]:
    """What was written beside the usual repeats; every write is of the plugin's own value."""
    made = [(t, r.action) for t, r in results if r.action is not None]
    assert all(action.value == 45.0 for _t, action in made)
    return [(t, action.kind) for t, action in made if action.kind is not WriteKind.KEEPALIVE]


def events(results: list[tuple[float, GuardResult]]) -> list[tuple[float, GuardEvent]]:
    return [(t, event) for t, r in results for event in r.events]


def test_the_zeros_rule_in_numbers() -> None:
    """R6.4: two minutes, the time a write has to show; the fourth within an hour; no reaction of
    the class itself."""
    assert (ZERO_WAIT_S, ZERO_COUNT, ZERO_WINDOW_S) == (120.0, 4, HOUR)
    assert REACTIONS[ChangeClass.ZERO] is Reaction.NONE


# --- one 0 -----------------------------------------------------------------------------------


@BOTH
def test_a_zero_for_one_step_does_nothing(config: GuardConfig) -> None:
    state, results = drive(settled(config), 700.0, spells((400.0,), 10.0), config)
    assert reactions(results) == []
    assert events(results) == []
    assert results[0][1].judged is ChangeClass.ZERO
    assert state.blocked is None


@BOTH
@pytest.mark.parametrize("lasts", [20.0, 60.0, 120.0], ids=["20_s", "a_minute", "just_under"])
def test_a_zero_shorter_than_two_minutes_is_sent_again_once(
    config: GuardConfig, lasts: float
) -> None:
    """Sent again at its second step, once however long it lasts; no rewrite, no event, no loss
    of control. The last length: 0 at 400 to 510 s, so read for 110 s."""
    state, results = drive(settled(config), 1500.0, spells((400.0,), lasts), config)
    assert reactions(results) == [(410.0, WriteKind.RESEND)]
    assert events(results) == []
    assert state.blocked is None


@BOTH
def test_a_zero_that_lasts_two_minutes_is_judged_as_before(config: GuardConfig) -> None:
    """Just over two minutes: written over once, no earlier than the two minutes; still 0 another
    two minutes later, control is given back and nothing more is written."""
    state, results = drive(settled(config), 1500.0, spells((400.0,), 5000.0), config)
    kinds = reactions(results)
    assert [kind for _t, kind in kinds] == [WriteKind.RESEND, WriteKind.REWRITE]
    rewritten = kinds[1][0]
    assert 520.0 <= rewritten <= 540.0
    [(given_back, event)] = events(results)
    assert event is GuardEvent.OUTSIDE_CHANGE
    assert rewritten + 120.0 <= given_back <= rewritten + 130.0
    assert state.blocked is GuardEvent.OUTSIDE_CHANGE
    assert all(r.action is None for t, r in results if t >= given_back)


@BOTH
def test_a_device_that_holds_its_value_gets_it_back_within_two_steps(config: GuardConfig) -> None:
    """A gateway that restarted holds 0 until it is written to: the resend at the second step
    brings the value back, not the held refresh minutes later."""
    shown = 0.0
    state = settled(config)
    zeros = []
    for t in range(410, 800, 10):
        result = result_of(state, 45.0, shown, float(t), config)
        state = result.state
        if shown == 0.0:
            zeros.append(t)
        if result.action is not None:
            shown = result.action.value
        assert result.events == ()
    assert zeros in ([410, 420], [410])  # one step only where a repeat was due at the first


@BOTH
def test_an_unknown_read_back_between_zeros_ends_nothing(config: GuardConfig) -> None:
    gaps = {400.0: 0.0, 410.0: None, 420.0: None, 430.0: 0.0, 440.0: 0.0}
    state, results = drive(settled(config), 900.0, lambda t: gaps.get(t, 45.0), config)
    kinds = [kind for _t, kind in reactions(results)]
    assert WriteKind.RESEND in kinds
    assert WriteKind.REWRITE not in kinds
    assert (events(results), state.blocked) == ([], None)


@pytest.mark.parametrize("value", [0.04, -0.04], ids=["just_above", "just_below"])
def test_a_value_that_rounds_to_zero_counts_as_zero(value: float) -> None:
    state, results = drive(settled(), 900.0, spells((400.0,), 60.0, value))
    assert reactions(results) == [(410.0, WriteKind.RESEND)]
    assert (events(results), state.blocked) == ([], None)


@pytest.mark.parametrize("value", [1.0, 10.0, 60.0])
def test_any_other_value_is_judged_at_once_as_before(value: float) -> None:
    """Negative: only a 0 waits. Another value held two steps is written over at the second."""
    _state, results = drive(settled(), 420.0, spells((400.0,), 20.0, value))
    assert reactions(results) == [(410.0, WriteKind.REWRITE)]


# --- what a short 0 leaves untouched ------------------------------------------------------------


def test_a_short_zero_leaves_the_days_one_rewrite() -> None:
    """After two short zeros another controller's value is still written over once, not answered
    by giving control back."""
    zeros = spells((400.0, 1200.0), 60.0)

    def shows(t: float) -> float | None:
        return 60.0 if 2000.0 <= t < 2020.0 else zeros(t)

    state, results = drive(settled(), 3000.0, shows)
    assert reactions(results) == [
        (410.0, WriteKind.RESEND),
        (1210.0, WriteKind.RESEND),
        (2010.0, WriteKind.REWRITE),
    ]
    assert (events(results), state.blocked) == ([], None)


def test_a_short_zero_is_not_a_fall_back_to_the_value_from_before_the_plugin() -> None:
    """With 20 from before the plugin: a 0, then a real fall-back to 20 within the hour. It is
    the first one, so a lost command, not another controller."""
    zero = spells((400.0,), 60.0)
    _state, results = drive(settled(), 1500.0, lambda t: REST if t == 1000.0 else zero(t))
    assert dict(results)[1000.0].judged is ChangeClass.LOST_COMMAND
    assert reactions(results) == [(410.0, WriteKind.RESEND), (1000.0, WriteKind.RESEND)]


@BOTH
@pytest.mark.parametrize("then", [45.0, 60.0], ids=["ours", "the_other_controllers"])
def test_a_zero_during_a_rewrite_that_waits_leaves_it_to_the_next_real_value(
    config: GuardConfig, then: float
) -> None:
    """60 written over at 410 s, its two minutes end at 530 s, and 0 is read from 440 to 540 s.
    Nothing is judged on the 0; the next real value decides: ours and control goes on, the other
    controller's and control is given back."""

    def shows(t: float) -> float:
        return 60.0 if t < 440.0 else 0.0 if t < 550.0 else then

    state, results = drive(settled(config), 900.0, shows, config)
    assert reactions(results)[0] == (410.0, WriteKind.REWRITE)
    assert WriteKind.REWRITE not in [kind for _t, kind in reactions(results)[1:]]
    assert [e for e in events(results) if e[0] < 550.0] == []
    if then == 45.0:
        assert state.blocked is None
    else:
        [(given_back, event)] = events(results)
        assert event is GuardEvent.OUTSIDE_CHANGE
        assert given_back <= 560.0


def test_short_zeros_in_the_start_phase_do_not_end_in_ignored_from_the_start() -> None:
    """0 from before the plugin; each of the first three sends is read back for a minute, then 0
    for a step. Before, that was "ignored from the start": the setpoint was not written again."""
    state, action, _ = step(GuardState(), 45.0, 0.0, 0.0, EXPIRING)
    assert action == WriteAction(45.0, WriteKind.CHANGE)
    zeros = spells((70.0, 140.0, 210.0), 10.0)
    state, results = drive(state, 900.0, zeros, EXPIRING, start=10.0)
    assert (events(results), state.ignored, state.blocked) == ([], False, None)
    assert max(t for t, r in results if r.action is not None) >= 870.0  # it is still written


# --- repeated zeros ------------------------------------------------------------------------------


@BOTH
def test_twice_in_an_hour_and_twice_in_a_day_are_only_answered(config: GuardConfig) -> None:
    starts = (400.0, 1200.0, 400.0 + 12 * HOUR)
    state, results = drive(settled(config), 13 * HOUR, spells(starts, 30.0), config)
    assert reactions(results) == [(at + 10.0, WriteKind.RESEND) for at in starts]
    assert (events(results), state.blocked) == ([], None)


@pytest.mark.parametrize(
    ("fourth", "kind"),
    [(400.0 + HOUR - 10.0, WriteKind.REWRITE), (400.0 + HOUR + 100.0, WriteKind.RESEND)],
    ids=["within_the_hour", "after_it"],
)
def test_the_fourth_zero_within_an_hour_is_judged_as_before(fourth: float, kind: WriteKind) -> None:
    """However short: from its start, so written over at its second step."""
    starts = (400.0, 1600.0, 2800.0, fourth)
    state, results = drive(settled(), fourth + 200.0, spells(starts, 30.0))
    assert reactions(results) == [
        *((at + 10.0, WriteKind.RESEND) for at in starts[:3]),
        (fourth + 10.0, kind),
    ]
    assert (events(results), state.blocked) == ([], None)


def test_a_zero_every_half_hour_never_ends_control() -> None:
    """At most three starts in any hour, all day: each answered, control kept."""
    starts = tuple(400.0 + 1800.0 * i for i in range(47))
    state, results = drive(settled(), 24 * HOUR, spells(starts, 60.0))
    assert reactions(results) == [(at + 10.0, WriteKind.RESEND) for at in starts]
    assert (events(results), state.blocked) == ([], None)


@BOTH
@pytest.mark.parametrize("first", [REST, 0.0, None], ids=["20_before", "0_before", "not_known"])
def test_an_automation_writing_zero_every_minute_ends_control(
    config: GuardConfig, first: float | None
) -> None:
    """Another controller hidden behind short zeros is not fought without end: control is given
    back within minutes, after a few writes, and nothing is written from then on."""
    state = settled(config, first)
    shown = 45.0
    given_back = None
    made = 0
    for t in range(400, 4000, 10):
        result = result_of(state, 45.0, shown, float(t), config)
        state = result.state
        if result.action is not None:
            assert given_back is None
            shown = result.action.value
            made += result.action.kind is not WriteKind.KEEPALIVE
        if GuardEvent.OUTSIDE_CHANGE in result.events:
            given_back = t
        if t % 60 == 0:
            shown = 0.0  # the automation, just after the step
    assert given_back is not None
    assert given_back <= 400 + 15 * 60
    assert made <= 8


@BOTH
def test_a_zero_changing_with_another_controllers_value_does_not_hide_it(
    config: GuardConfig,
) -> None:
    """0, 0, 60, 60 without end: the 60 is written over once, no later than after the resend's own
    two minutes, and as ours never shows, control is given back within minutes."""

    def shows(t: float) -> float:
        return 0.0 if (t // 20) % 2 == 0 else 60.0

    state, results = drive(settled(config), 1500.0, shows, config)
    [rewritten] = [t for t, kind in reactions(results) if kind is WriteKind.REWRITE]
    assert rewritten <= 550.0
    assert state.blocked is GuardEvent.OUTSIDE_CHANGE
    [(given_back, _event)] = events(results)
    assert given_back <= 700.0


# --- 0 as the value from before the plugin ---------------------------------------------------


@BOTH
def test_with_zero_from_before_the_plugin_it_is_sent_again_at_the_first_step(
    config: GuardConfig,
) -> None:
    """As before, at the first step, and counted once for "commands lost"; new: the second and
    third within the hour too, neither written over nor another controller."""
    starts = (400.0, 1200.0, 2000.0)
    state, results = drive(settled(config, 0.0), 2600.0, spells(starts, 60.0), config)
    assert reactions(results) == [(at, WriteKind.RESEND) for at in starts]
    assert [t for t, r in results if r.lost] == list(starts)
    assert (events(results), state.blocked) == ([], None)


def test_with_zero_from_before_the_plugin_the_fourth_is_another_controller() -> None:
    """The number of short zeros that an hour allows takes the place of "the second unexplained
    fall-back": the fourth is written over, the next one gives control back."""
    starts = (400.0, 1200.0, 2000.0, 2800.0, 3400.0)
    state, results = drive(settled(first=0.0), 3500.0, spells(starts, 30.0))
    assert dict(reactions(results))[2800.0] is WriteKind.REWRITE
    assert events(results) == [(3400.0, GuardEvent.OUTSIDE_CHANGE)]
    assert state.blocked is GuardEvent.OUTSIDE_CHANGE


def test_with_a_trace_of_an_outage_zeros_stay_lost_commands() -> None:
    """As before: a gateway that keeps restarting, seen to be away each time, is never another
    controller, however often."""
    starts = tuple(400.0 + 600.0 * i for i in range(12))

    def outage(t: float) -> float | None:
        return max((at - 10.0 for at in starts if at <= t), default=None)

    state, results = drive(settled(first=0.0), 7600.0, spells(starts, 20.0), outage_at=outage)
    assert WriteKind.REWRITE not in [kind for _t, kind in reactions(results)]
    assert (events(results), state.blocked) == ([], None)


def test_a_short_zero_does_not_become_the_value_from_before_the_plugin() -> None:
    """The read-back unknown until the plugin's first send, then a short 0: the next short 0 is
    still answered at its second step, and the value the device then rests at is the one from
    before the plugin. Negative: a 0 that lasts two minutes does become it."""
    state, results = drive(settled(first=None), 1600.0, spells((400.0, 1200.0), 60.0))
    assert reactions(results) == [(410.0, WriteKind.RESEND), (1210.0, WriteKind.RESEND)]
    assert state.baseline is None
    result = result_of(state, 45.0, 25.0, 1610.0, HELD)
    assert result.judged is ChangeClass.LOST_COMMAND
    assert result.state.baseline == 25.0

    state, _results = drive(settled(first=None), 540.0, spells((400.0,), 150.0))
    assert state.baseline == 0.0


def test_a_short_fourth_zero_does_not_become_the_value_from_before_the_plugin() -> None:
    """The fourth within the hour is judged at once, but it has not lasted two minutes either."""
    starts = (400.0, 1000.0, 1600.0, 2200.0)
    state, _results = drive(settled(first=None), 2400.0, spells(starts, 30.0))
    assert state.baseline is None


# --- where the rule does not apply -----------------------------------------------------------


@BOTH
def test_zeros_during_hot_water_are_neither_answered_nor_counted(config: GuardConfig) -> None:
    """Four zeros in a hot-water draw and its two minutes, then three outside: none is the
    fourth, so control goes on and only those outside are answered."""
    inside = (420.0, 500.0, 580.0, 660.0)
    outside = (1200.0, 1500.0, 1800.0)
    state, results = drive(
        settled(config),
        2400.0,
        spells(inside + outside, 30.0),
        config,
        dhw=lambda t: 400.0 <= t < 600.0,
    )
    assert reactions(results) == [(at + 10.0, WriteKind.RESEND) for at in outside]
    assert (events(results), state.blocked) == ([], None)


@BOTH
@pytest.mark.parametrize("ends", [840.0, 5000.0], ids=["short", "lasting"])
def test_a_zero_begun_in_hot_water_has_its_two_minutes_after_it(
    config: GuardConfig, ends: float
) -> None:
    """0 from the middle of a draw that ends at 590 s, so nothing is judged up to 710 s: its two
    minutes run from there, answered at the second step. Short, that is all; lasting, it is
    written over then, no sooner."""
    state, results = drive(
        settled(config),
        900.0,
        spells((500.0,), ends - 500.0),
        config,
        dhw=lambda t: 400.0 <= t < 600.0,
    )
    made = reactions(results)
    assert made[0] == (730.0, WriteKind.RESEND)
    assert (events(results), state.blocked) == ([], None)
    if ends == 840.0:
        assert len(made) == 1
    else:
        [_resent, (rewritten, kind)] = made
        assert kind is WriteKind.REWRITE
        assert 840.0 <= rewritten <= 860.0


@pytest.mark.parametrize("late", [1, 3], ids=["a_step_late", "three_steps_late"])
def test_the_plugins_own_zero_for_off_is_no_zero_from_outside(late: int) -> None:
    """Where "off" is a setpoint of 0: heating on for five minutes, off for five, for hours, the
    read-back late. The 0 shown is the plugin's own: control goes on, nothing is written over."""
    state = GuardState()
    shown = [0.0] * late
    for i in range(6 * 360):
        desired = 45.0 if (i // 30) % 2 == 0 else 0.0
        result = result_of(state, desired, shown[0], LATE + 10.0 * i, EXPIRING)
        state = result.state
        now_held = shown[-1]
        if result.action is not None:
            assert result.action.value == desired
            assert result.action.kind is not WriteKind.REWRITE
            now_held = result.action.value
        shown = [*shown[1:], now_held]
        assert result.events == ()
    assert state.blocked is None
    assert not state.ignored


def test_heating_on_off_read_as_zero_is_judged_as_before() -> None:
    """Negative: for heating on/off 0 is "off", a real state: a lost command at once, the second
    within the hour another controller."""
    state = held(ECHOED, first=0.0, value=ON)
    first = result_of(state, ON, 0.0, 400.0, ECHOED)
    assert first.judged is ChangeClass.LOST_COMMAND
    assert first.action == WriteAction(ON, WriteKind.RESEND)
    state, _, _ = step(first.state, ON, ON, 410.0, ECHOED)
    second = result_of(state, ON, 0.0, 1600.0, ECHOED)
    assert second.judged is ChangeClass.ANOTHER_CONTROLLER
    assert second.action == WriteAction(ON, WriteKind.REWRITE)


def test_without_a_read_back_a_zero_is_never_looked_at() -> None:
    """Negative: nothing echoes the setpoint, so whatever is handed over is not judged."""
    config = replace(HELD, read_back=False)
    state, _, _ = step(GuardState(), 45.0, None, 0.0, config)
    state, results = drive(state, 900.0, lambda _t: 0.0, config, start=10.0)
    assert reactions(results) == []
    assert (events(results), state.blocked) == ([], None)


def test_a_clock_set_back_during_a_zero_does_not_hide_it() -> None:
    """The clock set back an hour a minute into a lasting 0: the two minutes count from then on,
    not an hour later."""
    state, _, _ = step(GuardState(), 45.0, REST, LATE, HELD)
    state = keep(state, HELD, LATE + 10.0, LATE + 390.0)
    rewritten = given_back = None
    for t in range(400, 1200, 10):
        clock = LATE + t - (3600.0 if t >= 460 else 0.0)
        result = result_of(state, 45.0, 0.0, clock, HELD)
        state = result.state
        if result.action is not None and result.action.kind is WriteKind.REWRITE:
            assert rewritten is None
            rewritten = t
        if GuardEvent.OUTSIDE_CHANGE in result.events:
            given_back = t
    assert rewritten is not None
    assert 520 <= rewritten <= 600
    assert given_back is not None
    assert given_back <= rewritten + 130


# --- the whole control step --------------------------------------------------------------------


def test_heating_on_off_is_sent_again_beside_the_setpoint() -> None:
    """A gateway that restarted has lost heating on/off too: both go again at the second step of
    the 0; nothing is given back and control writes on."""
    config = LoopConfig(
        control=ControlConfig(curve=HeatingCurve(), ramp_k_per_min=None),
        setpoint_guard=GuardConfig(write_type=WriteType.EXPIRING),
    )
    state, out = loop_step(LoopState(), inputs(0.0), REST, config)
    assert out.setpoint is not None
    value = out.setpoint.value
    for t in range(10, 400, 10):
        state, out = loop_step(state, inputs(float(t)), value, config)
    sent = []
    for t in range(400, 700, 10):
        shown = 0.0 if t < 460 else value
        state, out = loop_step(state, inputs(float(t)), shown, config)
        assert (out.blocked, out.hand_back, out.events) == (False, False, ()), t
        if out.heating is not None and out.heating.kind is WriteKind.RESEND:
            sent.append((t, out.setpoint, out.heating.value))
    assert sent == [(410, WriteAction(value, WriteKind.RESEND), ON)]
