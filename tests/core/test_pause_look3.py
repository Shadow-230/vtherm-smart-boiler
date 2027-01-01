"""W4, after the critique's second look (``research/2026-12-31-plan-w61/fixes-7-pause.md``,
points 1 and 2; ``fixes-6-pause.md``, point 6): the decision's word on the step that ends a burn,
a tank's request inside a pause, and a hold read back from the recorder that is the pause's.

Written from those texts, not from the code. Points 1 and 2 change what the history and the
analyses are told and never when heat starts or stops, so each test checks that timing is as it was
where it looks at the words.

Waiting for the coder's branch (point 1 and 2 of the second look): the tests of the step that ended
the burn by the limit, the lock or the cut-off, and the tests of a tank's request in a pause.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlMode,
    HeldReason,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.history import History, HoldKind, ZoneSeries
from custom_components.vtherm_smart_boiler.core.off_hold import evidence, target
from custom_components.vtherm_smart_boiler.core.series import Series

from .test_analyses_held_days import NOW as DAYS_NOW
from .test_analyses_held_days import OFF_DELAY, control_around, helper_history, offs
from .test_controller_least_pause import (
    CAUSES,
    PATHS,
    PAUSE_S,
    asking,
    at,
    first_stop,
    house,
    play,
    seconds,
)

# --- point 1: the step that ended the burn says what ended it ---------------------------------


def _lock(t: float) -> Any:
    """The only valve cannot be read for a while: the wait of 2 minutes, then off; read again."""
    return asking(t, percent=None if 10 <= t < 200 else 60.0)


def _vt_off_room_calls(t: float) -> Any:
    """VT's "off" while the room still calls (its own threshold): the burn is VT's."""
    return asking(t, vt_heat=not 50 <= t < 70)


# (cause, house's inputs, what the step that ended the burn tells)
ENDED_BY = [
    pytest.param("limit", CAUSES["limit"], HeldReason.VALVES_TOO_CLOSED, id="the_limit"),
    pytest.param("limit", _lock, HeldReason.VALVES_NOT_KNOWN, id="the_lock"),
    pytest.param("cutoff", CAUSES["cutoff"], HeldReason.LEAST_PAUSE, id="the_cutoff"),
]


@PATHS
@pytest.mark.parametrize(("cause", "make", "reason"), ENDED_BY)
def test_the_step_that_ended_the_burn_tells_what_ended_it_and_the_next_the_pause(
    config: Any, cause: str, make: Any, reason: HeldReason
) -> None:
    """Point 1: the limit, or its lock, ends the burn and the pause begins at that same step: that
    one step's "held" is what it would be without the pause; the next step's is ``least_pause``,
    while the room calls and the reason still holds on. The cut-off has a sensor and a series of
    its own: there "held" is the pause from the first step. Heat starts and stops as before: off at
    that step, on again when the pause is over."""
    ticks = play(house(config, cause), make, seconds(700))
    stop = first_stop(ticks)
    ended = at(ticks, stop)
    assert ended.d.pause.pausing
    assert ended.d.held is reason
    assert ended.d.heat_wanted
    assert not ended.on
    later = [tick for tick in ticks if stop < tick.t < stop + PAUSE_S - 1]
    assert later
    assert all(tick.d.pause.pausing for tick in later)
    assert {tick.d.held for tick in later} == {HeldReason.LEAST_PAUSE}
    assert not any(tick.on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert at(ticks, stop + PAUSE_S).on


@PATHS
@pytest.mark.parametrize("make", [CAUSES["vt_off"], _vt_off_room_calls], ids=["idle", "room_calls"])
def test_where_nothing_but_the_pause_holds_the_step_that_ended_the_burn_says_the_pause(
    config: Any, make: Any
) -> None:
    """Point 1: VT's "off" ended the burn: no hold of the plugin's is what ended it, so "held"
    stays ``least_pause`` at that very step and after it — whether a room calls or not."""
    ticks = play(house(config, "vt_off"), make, seconds(500))
    stop = first_stop(ticks)
    assert at(ticks, stop).d.held is HeldReason.LEAST_PAUSE
    assert at(ticks, stop + 1).d.held is HeldReason.LEAST_PAUSE
    assert Reason.LEAST_PAUSE not in at(ticks, stop + PAUSE_S).d.reasons


@PATHS
def test_the_steps_after_a_pause_that_the_limit_began_tell_the_limit_once_the_pause_is_over(
    config: Any,
) -> None:
    """Point 1 changes one step's word and nothing after the pause: with the limit still holding
    when the pause ends, the reason is the limit's again and nothing heats."""
    config = house(config, "limit")

    def make(t: float) -> Any:
        return asking(t, percent=60.0 if t < 10 else 20.0)  # then too closed for good

    ticks = play(config, make, seconds(700))
    stop = first_stop(ticks)
    after = at(ticks, stop + PAUSE_S + 30)
    assert after.d.mode is ControlMode.IDLE
    assert not after.on
    assert after.d.held is HeldReason.VALVES_TOO_CLOSED
    assert not after.d.pause.pausing


# --- point 2: a tank's request is not VT's call returning -------------------------------------

STOP = 100.0  # VT's "off", seconds after the history's start


def tank_house(
    *, tank_at: float | None, room_at: float | None = None, vt_at: float | None = None
) -> History:
    """VT's helper on, off at ``STOP`` (control idle from then: the burn ended), the pause told
    from the "off": idle until somebody asks, then the pause to 400. A tank (a circuit run by
    other automation) asks from ``tank_at``, a room from ``room_at``, VT's helper is on again from
    ``vt_at``; ``None``: never."""
    asks = [t for t in (tank_at, room_at, vt_at) if t is not None]
    first = min(asks) if asks else 400.0
    history = History()
    history.held = Series([(0.0, "none"), (STOP, "idle"), (first, "pause"), (400.0, "none")])
    history.control_state = Series([(0.0, "heating"), (STOP, "idle")])
    called: list[tuple[float, Any]] = [(0.0, True), (STOP, False)]
    if vt_at is not None:
        called.append((vt_at, True))
    history.vt_called = Series(called)
    share: list[tuple[float, Any]] = [(0.0, 0.6), (STOP, 0.0)]
    if room_at is not None:
        share.append((room_at, 0.6))
    history.zones = {"room": ZoneSeries("room", on_percent=Series(share))}
    tank: list[tuple[float, Any]] = [(0.0, False)]
    if tank_at is not None:
        tank.append((tank_at, True))
    history.circuits_asking = {"tank": Series(tank)}
    return history


def test_a_tank_asking_alone_in_the_pause_is_no_return() -> None:
    """Outcome: VT's "off" at t, a tank asks at t + 40 s, no room for an hour: a true stop."""
    history = tank_house(tank_at=STOP + 40.0)
    assert history.wanted_held_again(STOP, 3000.0) is None
    assert history.wanted_held_again(STOP - 10.0, 3000.0) is None


def test_a_room_calling_in_the_pause_is_a_return_of_its_own_length() -> None:
    """Outcome: a room calls at t + 20 s: a return of 20 s, as now."""
    history = tank_house(tank_at=None, room_at=STOP + 20.0)
    assert history.wanted_held_again(STOP, 3000.0) == pytest.approx(STOP + 20.0)


def test_vts_call_in_the_pause_is_a_return_even_beside_a_tank() -> None:
    """A room or VT wants heat: VT's helper on again at t + 20 s is a return, the tank or not."""
    history = tank_house(tank_at=STOP + 20.0, vt_at=STOP + 20.0)
    assert history.wanted_held_again(STOP, 3000.0) == pytest.approx(STOP + 20.0)


def test_a_tank_first_and_a_room_later_in_one_pause_never_tell_the_tanks_moment() -> None:
    """Outcome: a tank at t + 40 s and a room at t + 90 s in the same pause: 90 s where the series
    can tell it, else no sample; never 40 s."""
    history = tank_house(tank_at=STOP + 40.0, room_at=STOP + 90.0)
    found = history.wanted_held_again(STOP, 3000.0)
    assert found is None or found == pytest.approx(STOP + 90.0)
    assert found is None or found != pytest.approx(STOP + 40.0)


@pytest.mark.parametrize("tank_at", [STOP + 1.0, STOP + 40.0, STOP + 250.0])
def test_a_tank_at_any_moment_of_the_pause_is_no_return(tank_at: float) -> None:
    assert tank_house(tank_at=tank_at).wanted_held_again(STOP, 3000.0) is None


def test_a_pause_that_is_never_asked_in_is_no_return_with_or_without_a_tank_series() -> None:
    history = tank_house(tank_at=None)
    assert history.wanted_held_again(STOP, 3000.0) is None
    history.circuits_asking = {}
    assert history.wanted_held_again(STOP, 3000.0) is None


def test_a_tank_series_of_unknown_values_tells_no_return() -> None:
    """Negative: a tank whose request was unavailable (not known) in the pause is no call."""
    history = tank_house(tank_at=None)
    history.circuits_asking = {"tank": Series([(0.0, None), (STOP + 40.0, None)])}
    assert history.wanted_held_again(STOP, 3000.0) is None


def test_a_tank_after_the_pause_changes_nothing_of_a_return_in_it() -> None:
    """A return in the pause stays the return, whatever a tank does after it."""
    history = tank_house(tank_at=STOP + 200.0, room_at=STOP + 20.0)
    assert history.wanted_held_again(STOP, 3000.0) == pytest.approx(STOP + 20.0)


def _thirty(tank: bool) -> History:
    """Thirty hours in each of which VT's "off" ends a burn and the helper stays off (our "no");
    with a pause of 5 minutes told from each, and a tank asking 40 s into it."""
    start = DAYS_NOW - 5 * 86400.0
    called, moments = offs([math.inf] * 30, start=start)
    history = helper_history(called)
    if not tank:
        return history
    samples: list[tuple[float, Any]] = [(0.0, "none")]
    asked: list[tuple[float, Any]] = [(0.0, False)]
    for moment in moments:
        samples += [(moment, "idle"), (moment + 40.0, "pause"), (moment + 300.0, "none")]
        asked += [(moment + 40.0, True), (moment + 300.0, False)]
    history.held = Series(samples)
    history.circuits_asking = {"tank": Series(asked)}
    control_around(history, moments, 0.0, 3000.0)
    return history


def test_a_tank_in_thirty_pauses_teaches_vts_off_hold_nothing_it_would_not_without_them() -> None:
    """The learned length of VT's "off" hold: thirty stops, a tank asking 40 s into each pause: the
    evidence and the length are those of the same house without the pause — a true stop each,
    never thirty returns of 40 s."""
    plain = evidence(_thirty(False), OFF_DELAY, DAYS_NOW)
    found = evidence(_thirty(True), OFF_DELAY, DAYS_NOW)
    assert (found.samples, found.returns, found.percentile_s) == (
        plain.samples,
        plain.returns,
        plain.percentile_s,
    )
    assert found.returns == 0
    assert target(found) == target(plain)


# --- fixes-6, point 6: a hold read back from the recorder that is the pause's -----------------

B = 10_000.0
PAUSE_SHOWN = "shown_pause"


def shown(kind: str = PAUSE_SHOWN, **series: Any) -> History:
    """A hold of ``kind`` from B to B + 600 as the recorder shows the sensor."""
    history = History(held=Series([(B - 100.0, "none"), (B, kind), (B + 600.0, "none")]))
    for name, value in series.items():
        setattr(history, name, value)
    return history


def asked_from(start: float = B) -> dict[str, ZoneSeries]:
    return {"room": ZoneSeries("room", on_percent=Series([(start, 0.6)]))}


def test_the_pause_shown_is_the_pause_where_vt_called() -> None:
    history = shown(vt_called=Series([(B - 100.0, True)]))
    assert history.hold_at(B + 10.0) is HoldKind.PAUSE
    assert history.hold_at(B - 10.0) is HoldKind.NONE
    assert history.hold_at(B + 700.0) is HoldKind.NONE


def test_the_pause_shown_is_the_pause_where_a_room_asked_though_vt_did_not() -> None:
    history = shown(zones=asked_from(), vt_called=Series([(B - 100.0, False)]))
    assert history.hold_at(B + 10.0) is HoldKind.PAUSE


def test_the_pause_shown_with_nobody_wanting_heat_is_idle() -> None:
    history = shown(vt_called=Series([(B - 100.0, False)]))
    assert history.hold_at(B + 10.0) is HoldKind.IDLE
    assert shown().hold_at(B + 10.0) is HoldKind.IDLE  # nothing recorded of anybody


def test_the_pause_shown_is_idle_once_the_room_stops_asking_and_the_pause_again_when_it_does() -> (
    None
):
    room = ZoneSeries("room", on_percent=Series([(B, 0.6), (B + 100.0, 0.0), (B + 200.0, 0.6)]))
    history = shown(zones={"room": room})
    assert history.hold_at(B + 50.0) is HoldKind.PAUSE
    assert history.hold_at(B + 150.0) is HoldKind.IDLE
    assert history.hold_at(B + 250.0) is HoldKind.PAUSE
    assert [sample.value for sample in history.holds(B, B + 600.0)][:3] == [
        HoldKind.PAUSE,
        HoldKind.IDLE,
        HoldKind.PAUSE,
    ]


def test_a_tank_alone_asking_is_wanted_heat_for_the_pause_shown_unless_the_cutoff_holds() -> None:
    """A circuit asks beside the cut-off: it heats on top of it, so its ask is no wanted heat the
    cut-off keeps back; without the cut-off it is."""
    tank = {"tank": Series([(B, True)])}
    assert shown(circuits_asking=tank).hold_at(B + 10.0) is HoldKind.PAUSE
    cutoff = Series([(B - 100.0, True)])
    assert shown(circuits_asking=tank, outdoor_cutoff=cutoff).hold_at(B + 10.0) is HoldKind.IDLE


def test_under_the_cutoff_the_pause_shown_is_still_the_pause_where_vt_called() -> None:
    history = shown(
        vt_called=Series([(B - 100.0, True)]), outdoor_cutoff=Series([(B - 100.0, True)])
    )
    assert history.hold_at(B + 10.0) is HoldKind.PAUSE
    assert history.held_back(B + 10.0)


def test_the_own_holds_leave_the_pause_shown_out_where_the_cutoff_held_as_its_own_rules() -> None:
    history = shown(
        vt_called=Series([(B - 100.0, True)]), outdoor_cutoff=Series([(B - 100.0, True)])
    )
    assert {s.value for s in history.own_holds(B, B + 600.0)} <= {HoldKind.NONE, None}
    free = shown(vt_called=Series([(B - 100.0, True)]))
    assert HoldKind.PAUSE in {s.value for s in free.own_holds(B, B + 600.0)}


def test_the_pause_shown_takes_no_wanted_minutes_where_the_limit_shown_does() -> None:
    """A pause takes no heat from a day's minutes (it is no sign of a house that cannot heat);
    the limit's hold, recorded as the sensor showed it, does — only where VT's helper was on."""
    called = Series([(B - 100.0, True)])
    assert shown(vt_called=called).held_wanted_s(B - 100.0, B + 700.0) == 0.0
    assert shown("shown", vt_called=called).held_wanted_s(B - 100.0, B + 700.0) == pytest.approx(
        600.0
    )


@pytest.mark.parametrize("kind", ["shown", PAUSE_SHOWN])
def test_a_hold_shown_is_a_hold_whoever_wanted_heat(kind: str) -> None:
    """The sensor said the plugin held heating back: ``held_back`` is true, wanted or not."""
    history = shown(kind)
    assert history.held_back(B + 10.0)
    assert not history.held_back(B + 700.0)


def test_the_pause_shown_round_trips_through_the_copy_as_text() -> None:
    history = shown(vt_called=Series([(B - 100.0, True)]))
    assert [s.value for s in history.held][1] == PAUSE_SHOWN
    assert replace(history).hold_at(B + 10.0) is HoldKind.PAUSE
