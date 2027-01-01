"""W61.13 (``plan-w61-enough-flow.md``; the fixes after the critique of the history and the
analyses, ``fixes-4-analyses.md``): a burn ended by a hold only where the hold began during the
burn, a rest with a hold at its end, a hold shorter than a second, the days' marks of a hold read
back from the recorder, a relay's opening right after a hold.

Written from the plan and the fixes' list, not from the code. Each test puts the critic's own way
to the point: what the older rule said is in the docstring where it differs. The learned length of
VT's "off" hold (fix 1) is in ``test_analyses_held_days.py``, ``ended_by_hold`` itself in
``test_history_held.py``.
"""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core import starts
from custom_components.vtherm_smart_boiler.core.alarms import HOUR, unstable_ignition
from custom_components.vtherm_smart_boiler.core.history import OWN_HOLD_LEAST_S, History, HoldKind
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.starts import LINK_S, Trigger
from custom_components.vtherm_smart_boiler.core.water_bands import WaterBand
from tests.core.test_analyses_held import (
    DAY,
    MIN,
    SILENT,
    H,
    bands_of,
    breaks_house,
    counted,
    hold_series,
    plant_with_holds,
    short_burns,
    the_breaks,
)
from tests.core.test_analyses_held_days import held_day_series
from tests.core.test_breaks import series
from tests.core.test_daily import _season, _summaries
from tests.core.test_starts_hold import (
    FIRST_END,
    HOLD_BEGAN,
    T0,
    burn,
    held_series,
    last_start,
    plain_trigger,
)

# === fix 2: a hold from before the burn says nothing of its end ================================


def test_a_hold_begun_before_a_short_burn_and_over_within_it_is_not_its_end_for_the_breaks() -> (
    None
):
    """A relay's opening begun 50 s before a burn of a minute and over 30 s into it: the older rule
    took the burn's end within two minutes of its beginning for the plugin's stop and left the break
    after it out. It is not: the break counts as without the series."""
    history = breaks_house()
    history.signals[Signal.FLAME] = series(
        (0.0, False), (1000.0, True), (1060.0, False), (9 * H, True), (10 * H, False)
    )
    plain = the_breaks(history)
    history.held = hold_series((950.0, "opening"), (1030.0, "none"))
    assert counted(history) == sum(band.total for band in plain.bands) == 1
    assert the_breaks(history) == plain


def test_a_hold_begun_in_the_short_burn_is_its_end_for_the_breaks() -> None:
    """The same burn, the hold begun 30 s into it (held, wanted heat): the burn's end is the
    plugin's, the break after it is left out."""
    history = breaks_house()
    history.signals[Signal.FLAME] = series(
        (0.0, False), (1000.0, True), (1060.0, False), (9 * H, True), (10 * H, False)
    )
    assert counted(history) == 1
    history.held = hold_series((1030.0, "held"), (1200.0, "none"))
    assert counted(history) == 0  # the break between burns one and two is left out


def test_the_unstable_ignition_counts_a_burn_of_a_hold_from_before_it() -> None:
    """Twelve burns of 30 s a minute apart; a hold of 20 s begun at the end of the fifth (0-based
    four) and standing into the sixth: the fifth it ended, the sixth began after the hold did —
    the hold says nothing of its end. The older rule left both out: 10 failed ignitions."""
    history = History()
    history.held = Series([(0.0, "none"), (270.0, "held"), (290.0, "none")])
    burns = short_burns(12)
    alarm = unstable_ignition(burns, DAY, ended_by_hold=history.ended_by_hold)
    assert alarm.value == 11
    assert alarm.active


def test_the_water_bands_ask_a_hold_with_the_burns_start_as_well_as_its_end() -> None:
    """Twelve burns of a minute at 30 °C, a hold for five of them begun 30 s before the flame went
    out — in the burn —: the five are undecided, as burns VT's "off" ends are. A hold begun 100 s
    before it, 40 s before the burn, calls no heat at its start: those burns are not looked at."""
    history = plant_with_holds(1, 12, {1, 3, 6, 8, 10}, began=-30.0)
    assert bands_of(history) == (WaterBand(30, 12, 7, 5),)
    earlier = plant_with_holds(1, 12, {1, 3, 6, 8, 10}, began=-100.0)
    assert bands_of(earlier) == (WaterBand(30, 7, 7),)


# === fix 3: a rest with a hold at its end stays a rest =========================================


def a_rest_house(*holds: tuple[float, str], helper_off_from: float = 2 * H) -> History:
    """VT's helper on, off from ``helper_off_from`` on (nothing called: a rest of 7 h in the break
    between the burns); the holds as given."""
    history = breaks_house(hold_series(*holds) if holds else None)
    history.vt_called = series((0.0, True), (helper_off_from, False))
    return history


def rests(history: History) -> int:
    return sum(band.rest for band in the_breaks(history).bands)


def test_the_rest_today_is_a_rest() -> None:
    assert rests(a_rest_house()) == 1


def test_a_hold_at_the_end_of_a_rest_leaves_it_a_rest() -> None:
    """The rooms warm again in the morning and the guard holds them for the last hour before the
    flame: the time outside the hold is 6 h of nobody calling — a rest. The older rule left the
    whole break out."""
    history = a_rest_house((8 * H, "held"), (9 * H - 5 * MIN, "none"))
    assert rests(history) == 1
    assert counted(history) == 1


def test_an_opening_at_the_end_of_a_rest_leaves_it_a_rest_too() -> None:
    history = a_rest_house((8 * H, "opening"), (9 * H - 5 * MIN, "none"))
    assert rests(history) == 1


def test_a_hold_that_leaves_less_than_a_rest_outside_it_leaves_the_break_out() -> None:
    """The helper off for 7 min only, the guard holding the rest of the break: no rest — the call
    is not known in the hold — and wanted heat was kept back in it: left out."""
    history = a_rest_house((2 * H + 7 * MIN, "held"), (9 * H - 5 * MIN, "none"))
    assert rests(history) == 0
    assert counted(history) == 0


def test_a_hold_whose_time_outside_is_just_over_a_rest_stays_a_rest() -> None:
    """Longer than ten minutes outside the hold, as a rest needs: a rest; ten minutes exactly, as
    without the hold no rest: left out."""
    for outside, expected in ((10 * MIN + 1.0, 1), (10 * MIN, 0)):
        history = a_rest_house((2 * H + outside, "held"), (9 * H - 5 * MIN, "none"))
        assert counted(history) == expected, outside


def test_a_hold_that_began_the_burn_before_it_ended_is_left_out_whole_as_now() -> None:
    """A hold begun 30 s before the flame went out ended the burn, so the break is the plugin's
    though the helper's own rest follows it."""
    history = a_rest_house((H - 30.0, "held"), (H + 100.0, "none"), helper_off_from=H + 100.0)
    assert counted(history) == 0


def test_a_rest_with_a_hold_of_nobody_in_it_is_a_rest_as_before() -> None:
    history = a_rest_house((4 * H, "idle"), (5 * H, "none"))
    assert rests(history) == 1


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_a_rest_as_it_was(series_: Series[Any]) -> None:
    history = a_rest_house()
    history.held = series_
    assert the_breaks(history) == the_breaks(a_rest_house())


# === fix 4: two sensors, two stamps ============================================================

EDGE = 50_000.0  # the cut-off on from here ...
LAST = EDGE + H  # ... until here


def cutoff_alone(before: float, after: float, kind: str = "held") -> History:
    """A house with the cut-off alone: its series on from ``EDGE`` to ``LAST``, and "Heating held"
    as the recorder stamps it — the first edge ``before`` seconds later (negative: earlier), the
    last ``after`` seconds later. VT's helper is on throughout (``kind`` "shown" needs it)."""
    history = History(
        vt_called=Series([(0.0, True)]),
        outdoor_cutoff=Series([(0.0, False), (EDGE, True), (LAST, False)]),
    )
    history.held = Series([(0.0, "none"), (EDGE + before, kind), (LAST + after, "none")])
    return history


def held_s(history: History) -> float:
    return sum(
        part.duration
        for part in history.own_holds(0.0, 2 * LAST).segments(0.0, 2 * LAST)
        if part.value == HoldKind.HELD
    )


EDGES = [(0.0001, 0.0001), (-0.0001, -0.0001), (0.9, 0.9), (-0.9, -0.9), (-0.9, 0.9), (0.9, -0.9)]


@pytest.mark.parametrize("kind", ["held", "shown"])
@pytest.mark.parametrize(("before", "after"), EDGES)
def test_a_hold_shorter_than_a_second_beside_the_cutoff_is_none(
    before: float, after: float, kind: str
) -> None:
    """The cut-off's edge and "Heating held"'s lie a fraction of a second apart, in any order: the
    sliver is no hold of the plugin's own."""
    history = cutoff_alone(before, after, kind)
    assert held_s(history) == 0.0
    assert history.held_wanted_s(0.0, 2 * LAST) == 0.0
    assert history.ended_by_hold(EDGE - 500.0, EDGE + 20.0) is False
    assert history.ended_by_hold(LAST - 500.0, LAST + 1.0) is False


@pytest.mark.parametrize("kind", ["held", "shown"])
@pytest.mark.parametrize(
    ("before", "after", "seconds"),
    [(-2.0, 0.0, 2.0), (0.0, 2.0, 2.0), (-2.0, 2.0, 4.0), (2.0, 2.0, 2.0), (-2.0, -2.0, 2.0)],
)
def test_two_seconds_beside_the_cutoff_are_a_hold(
    before: float, after: float, seconds: float, kind: str
) -> None:
    """Over the least: what the sensor says outside the cut-off's own time is the plugin's."""
    history = cutoff_alone(before, after, kind)
    assert held_s(history) == pytest.approx(seconds)
    assert history.held_wanted_s(0.0, 2 * LAST) == pytest.approx(seconds)


def test_the_least_is_a_second() -> None:
    """Exactly a second is a hold (the list says "shorter than 1 s is none"); under it is not."""
    assert OWN_HOLD_LEAST_S == 1.0
    assert held_s(cutoff_alone(-1.0, 0.0)) == pytest.approx(1.0)
    assert held_s(cutoff_alone(-0.999, 0.0)) == 0.0


def test_a_second_hold_right_after_the_first_is_one_hold_not_two_slivers() -> None:
    """A hold of 0.6 s followed at once by an opening of 0.6 s is 1.2 s of one hold."""
    history = History(outdoor_cutoff=Series([(0.0, False)]))
    history.held = Series([(0.0, "none"), (100.0, "held"), (100.6, "opening"), (101.2, "none")])
    found = history.own_holds(0.0, 200.0)
    assert [(part.start, part.value) for part in found.segments(0.0, 200.0) if part.start > 0] == [
        (100.0, HoldKind.HELD),
        (100.6, HoldKind.OPENING),
        (101.2, HoldKind.NONE),
    ]


def test_a_sliver_away_from_the_cutoff_is_none_too() -> None:
    """A hold of 0.5 s with no cut-off anywhere is none all the same."""
    history = History()
    history.held = Series([(0.0, "none"), (100.0, "held"), (100.5, "none")])
    assert held_s(history) == 0.0


def test_a_hold_cut_by_the_edge_of_the_window_is_not_taken_for_a_sliver() -> None:
    """The window's edge is no hold's end: 5 s of a long hold seen through a window of 5 s is a
    hold."""
    history = History()
    history.held = Series([(0.0, "none"), (100.0, "held"), (1000.0, "none")])
    found = history.own_holds(100.0, 105.0)
    assert [part.value for part in found.segments(100.0, 105.0)] == [HoldKind.HELD]


# === fix 5 (b): of a hold read back from the recorder only VT's helper on counts for a day ======


def a_shown_day(helper: bool | None, room_asks: bool) -> History:
    """A day of the building's fit: the guard's sensor "on" for 8 h as the recorder shows it, a room
    asking, VT's helper as given (``None``: not kept)."""
    history = _season([4.0])
    held_day_series(history, {0: [(4 * H, 12 * H, "shown")]})
    history.vt_called = Series() if helper is None else Series([(0.0, helper)])
    for zone in history.zones.values():
        zone.calling = Series([(0.0, room_asks)])
    return history


@pytest.mark.parametrize(
    ("helper", "room_asks", "long"),
    [
        (True, True, True),
        (True, False, True),
        (False, True, False),  # the helper off by the plugin's own word, a room asking: not counted
        (False, False, False),
        (None, True, False),  # the helper not kept
    ],
)
def test_a_shown_hold_makes_a_long_held_day_only_where_vts_helper_was_on(
    helper: bool | None, room_asks: bool, long: bool
) -> None:
    [day] = _summaries(a_shown_day(helper, room_asks), 1)
    assert day.held_long is long


def test_a_shown_cutoff_day_is_marked_only_where_vts_helper_was_on() -> None:
    """``cutoff_held``: the cut-off held and VT called — through its helper on, or a hold of wanted
    heat; read back from the recorder the second is not known, the helper alone counts."""
    for helper, marked in ((True, True), (False, False), (None, False)):
        history = a_shown_day(helper, True)
        history.outdoor_cutoff = Series([(0.0, False), (5 * H, True), (7 * H, False)])
        assert history.cutoff_held_while_called(4 * H, 12 * H) is marked, helper
        [day] = _summaries(history, 1)
        assert day.cutoff_held is marked, helper


def test_a_held_hold_keeps_the_cutoffs_day_where_the_plugin_knew_who_wanted() -> None:
    """The plugin's own record (``held``, not ``shown``) says wanted heat was held: the day is
    marked though VT's helper was off by the plugin's word."""
    history = _season([4.0])
    held_day_series(history, {0: [(4 * H, 12 * H, "held")]})
    history.vt_called = Series([(0.0, False)])
    history.outdoor_cutoff = Series([(0.0, False), (5 * H, True), (7 * H, False)])
    assert history.cutoff_held_while_called(4 * H, 12 * H) is True


# === fix 6: a relay's opening right after a hold belongs to the same hold =====================


def a_hold_then_an_opening(hold_s: float, opening_s: float, *, flame_after: float = 4 * MIN):
    """VT calls from 5 min in; the first burn ends at 20 min as the plugin says no; it holds
    ``hold_s`` (wanted heat), then waits a relay's opening for ``opening_s`` (nothing held between);
    the flame comes ``flame_after`` after the opening."""
    held_end = HOLD_BEGAN + hold_s
    opened = held_end + opening_s
    history = History(
        vt_called=Series([(T0, False), (T0 + 5 * MIN, True), (HOLD_BEGAN, False), (opened, True)])
    )
    history.held = held_series((HOLD_BEGAN, "held"), (held_end, "opening"), (opened, "none"))
    burns = [burn(T0 + 10 * MIN, FIRST_END), burn(opened + flame_after, opened + flame_after + 600)]
    return history, burns


@pytest.mark.parametrize("opening_s", [1.0, 10.0, 3 * MIN, 10 * MIN])
def test_an_opening_right_after_a_long_hold_is_the_holds_whatever_its_length(
    opening_s: float,
) -> None:
    """The hold lets go at the end of the opening: the start after it is the hold's, not VT's
    call, and the opening's length does not put it out of reach."""
    history, burns = a_hold_then_an_opening(35 * MIN, opening_s)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD
    assert plain_trigger(history, burns, delay_s=120.0) is Trigger.CALL


def test_an_opening_after_a_hold_of_under_two_minutes_is_nobodys_hold() -> None:
    """The guard's hold shorter than ``HOLD_TOLD_S``, the opening after it long: the morning's
    first room, whose valve opens — VT's call."""
    assert starts.HOLD_TOLD_S == 2 * MIN
    for hold_s in (30.0, 119.0):
        history, burns = a_hold_then_an_opening(hold_s, 5 * MIN)
        assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD, hold_s
    history, burns = a_hold_then_an_opening(120.0, 5 * MIN)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


def test_the_flame_must_still_follow_the_end_of_the_opening_in_reach() -> None:
    """The reach counts from the end of the opening: a flame an hour after it is not told to the
    hold; one within the link and VT's delay of it is, though the hold itself ended long before."""
    history, burns = a_hold_then_an_opening(35 * MIN, 5 * MIN, flame_after=HOUR)
    assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD
    assert LINK_S < HOUR
    history, burns = a_hold_then_an_opening(35 * MIN, 30 * MIN, flame_after=LINK_S)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


def test_an_idle_hold_and_an_opening_after_it_tell_no_start() -> None:
    history, burns = a_hold_then_an_opening(35 * MIN, 5 * MIN)
    held_end = HOLD_BEGAN + 35 * MIN
    history.held = held_series(
        (HOLD_BEGAN, "idle"), (held_end, "opening"), (held_end + 5 * MIN, "none")
    )
    assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD
