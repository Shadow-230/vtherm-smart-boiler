"""W61.9 (``plan-w61-enough-flow.md``, "What tells something wrong today, and its cure"; R25): the
analyses of the boiler's pauses, breaks, burns and waits no longer read a helper that Smart Boiler
itself turned off — a hold — as "VT does not call" or as the boiler's own doing.

Here: the stops ("rooms keep calling"), the breaks by cause, the hysteresis from burns and its
drift, the water bands, the unstable-ignition alarm and the rooms that cannot call alone. The
off-hold's samples, the long burn, the building's fit and the days are in
``test_analyses_held_days.py``; the history itself in ``test_history_held.py``; the starts in
``test_starts_hold.py``.

Written from the plan and the contract, not from the code. The series ``History.held`` says, for
each moment, ``none``, ``idle``, ``held`` (heat wanted), ``opening`` or ``shown``. Every test with
the series empty — or telling nothing — expects exactly today's result.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import (
    RECENT_WINDOW,
    AlarmKind,
    unstable_ignition,
)
from custom_components.vtherm_smart_boiler.core.breaks import BreakBands, look_at_breaks
from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.daily import summarize_day
from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.parameters import ParameterSet
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stops import (
    REST_MIN_S,
    StopLook,
    history_call,
    look_at_stops,
    since_last_stop,
)
from custom_components.vtherm_smart_boiler.core.water_bands import WaterBand, count_water_bands
from custom_components.vtherm_smart_boiler.core.water_source import ONE_WATER
from custom_components.vtherm_smart_boiler.core.zone_call import (
    CallAnswer,
    VtThresholds,
    Wait,
    ZoneCallView,
    ZoneLoad,
    zones_call,
)
from tests.core.test_analysis import (
    BASELINE as BASELINE_STARTS,
)
from tests.core.test_analysis import (
    JUDGED,
    RECENT,
    trend_history,
    trends_of,
    unknown_hysteresis,
)
from tests.core.test_breaks import AT_SETPOINT, CROSSOVER, burns_of, series
from tests.core.test_water_bands import (
    OPTIONS,
    WINDOW_END,
    WINDOW_START,
    Plant,
)

H = 3600.0
MIN = 60.0
DAY = 86400.0

# Series that tell nothing: the guard off, missing, unknown, foreign, of the wrong type, or dated
# after everything else.
SILENT = [
    pytest.param(Series(), id="empty"),
    pytest.param(Series([(0.0, "none")]), id="never_held"),
    pytest.param(Series([(0.0, None)]), id="unknown"),
    pytest.param(Series([(0.0, "bogus")]), id="foreign"),
    pytest.param(Series([(0.0, True)]), id="flag"),
    pytest.param(Series([(0.0, 3.0)]), id="number"),
    pytest.param(Series([(0.0, math.nan)]), id="nan"),
    pytest.param(Series([(10_000 * DAY, "held")]), id="future"),
]


def hold_series(*samples: tuple[float, Any]) -> Series[Any]:
    """The ``held`` series, ``none`` from 0."""
    return Series([(0.0, "none"), *samples])


# === the stops: "rooms keep calling" ========================================================

NOW = 100 * H
START = NOW - 8 * DAY


def flame(*samples: tuple[float, bool | None]) -> Series[bool]:
    """The flame: each sample ``ago`` seconds before now."""
    return Series([(NOW - ago, value) for ago, value in samples])


def room_short(since: float = 20 * H) -> ZoneSeries:
    """A room short of its setpoint by 2 K, heating, with its valve open."""
    zone = ZoneSeries("climate.x")
    zone.record(
        ZoneState(
            "climate.x",
            temperature=19.0,
            target=21.0,
            heating_enabled=True,
            calling=True,
            valve_open=0.4,
        ),
        NOW - since,
    )
    return zone


def stops_house(
    kind: str | None, *, calling: bool | None = True, pause: tuple[float, float] = (10 * H, 2 * H)
) -> History:
    """VT calling all the while (``calling``; ``None``: the helper not kept), the flame off over
    ``pause`` (hours before now), the hold of ``kind`` over the same stretch, a room short all
    along."""
    begin, finish = pause
    history = History()
    history.signals[Signal.FLAME] = flame((20 * H, True), (begin, False), (finish, True))
    history.zones = {"a": room_short()}
    if calling is not None:
        history.vt_called = flame((24 * H, calling))
    if kind is not None:
        history.held = flame((24 * H, "none"), (begin, kind), (finish, "none"))
    return history


def look(history: History, rest_s: float = REST_MIN_S) -> StopLook:
    return since_last_stop(history.signal(Signal.FLAME), history_call(history), NOW, START, rest_s)


@pytest.mark.parametrize("helper", [True, False], ids=["helper_on", "helper_off"])
def test_a_hold_while_heat_was_wanted_is_neither_a_rest_nor_a_call(helper: bool) -> None:
    """The flame off 8 h while Smart Boiler held heat the room wanted — the helper on, or off by
    our own "no". It is not the boiler cycling under a call and not the boiler resting:
    unknown. The run counts from the flame's return and is "at least" that long, never a stop
    guessed."""
    found = look(stops_house("held", calling=helper))
    assert found.since_s == pytest.approx(2 * H)
    assert found.at_least is True
    assert found.stopped_now is False


def test_a_hold_nobody_wanted_is_a_rest_as_vts_off_is() -> None:
    """Held while nobody wanted heat (VT off): the boiler rested — a stop, the run counts from the
    flame's return, "at least" not said."""
    found = look(stops_house("idle", calling=False))
    assert found.since_s == pytest.approx(2 * H)
    assert found.at_least is False


def test_without_the_series_the_pause_under_a_standing_call_is_no_stop_as_today() -> None:
    """Reference: the same hours without the series — the boiler cycling under the call."""
    assert look(stops_house(None)).since_s != pytest.approx(2 * H)


@pytest.mark.parametrize(
    ("unknown_s", "at_least"),
    [(REST_MIN_S, False), (REST_MIN_S + 1.0, True)],
    ids=["exactly_one_period", "one_second_over"],
)
def test_a_hold_over_one_room_period_ends_the_run_as_at_least(
    unknown_s: float, at_least: bool
) -> None:
    """A hold of exactly one room-control period is no break in the run (the flame off under the
    call as it was); one second longer, the run is counted from the flame's return."""
    found = look(stops_house("held", pause=(3 * H, 3 * H - unknown_s)))
    if at_least:
        assert found.since_s == pytest.approx(3 * H - unknown_s)
    else:
        assert found.since_s == pytest.approx(20 * H)  # from the first reading: no break at all
    assert found.at_least is True  # no stop is known in the history kept, either way


def test_an_opening_of_a_few_minutes_changes_nothing() -> None:
    """A rest of 30 min whose last 5 min are a relay's opening before the next start: the stop is
    counted as it was."""
    history = stops_house(None, calling=False, pause=(3 * H, 3 * H - 30 * MIN))
    history.vt_called = flame((24 * H, False), (3 * H - 25 * MIN, True))
    plain = look(history)
    history.held = flame(
        (24 * H, "none"), (3 * H - 25 * MIN, "opening"), (3 * H - 30 * MIN, "none")
    )
    assert look(history) == plain
    assert plain.since_s == pytest.approx(3 * H - 30 * MIN)


def test_rooms_keep_calling_counts_from_the_end_of_the_hold() -> None:
    """A room short through 20 h while the flame was off 8 h under the guard: the run is counted
    from its return, 2 h — short of 6 h, so the room is not named. Without the series the boiler
    never stopped and the room is named."""
    assert look_at_stops(stops_house(None), NOW, START).rooms_keep_calling == ("a",)
    found = look_at_stops(stops_house("held"), NOW, START)
    assert found.rooms_keep_calling == ()
    assert found.stop.since_s == pytest.approx(2 * H)
    assert found.stop.at_least is True


def test_the_share_of_the_day_vt_called_goes_on_counting_the_heat_asked() -> None:
    """6 of the last 24 h held: VT's helper was on, but no heat was asked of the boiler then."""
    history = stops_house(None)
    history.held = flame((30 * H, "none"), (20 * H, "held"), (14 * H, "none"))
    assert look_at_stops(stops_house(None), NOW, START).vt_call_share == pytest.approx(1.0)
    assert look_at_stops(history, NOW, START).vt_call_share == pytest.approx(0.75)


def test_shown_is_judged_by_who_asked() -> None:
    """The recorder shows the sensor only: with a room calling it is a hold while heat was wanted
    (unknown, "at least"); with nobody asking, idle — a rest."""
    asking = look(stops_house("shown", calling=False))
    assert asking.at_least is True  # the short room calls through it
    quiet = stops_house("shown", calling=False)
    quiet.zones = {}
    assert look(quiet).at_least is False


@pytest.mark.parametrize("series", SILENT)
def test_a_series_that_tells_nothing_leaves_the_stops_as_they_were(series: Series[Any]) -> None:
    plain = look_at_stops(stops_house(None), NOW, START)
    history = stops_house(None)
    history.held = series
    assert look_at_stops(history, NOW, START) == plain


# === the breaks by cause =====================================================================

END = 8 * DAY


def breaks_house(held: Series[Any] | None = None, cutoff: Series[Any] | None = None) -> History:
    """VT calling all along, the rooms at their setpoint, the flame on 0-1 h and 9-10 h."""
    history = History()
    history.signals[Signal.FLAME] = series((0.0, True), (H, False), (9 * H, True), (10 * H, False))
    history.vt_called = series((0.0, True))
    history.zones = {z.zone_id: z for z in AT_SETPOINT}
    history.weather = series((0.0, 0.0))
    if held is not None:
        history.held = held
    if cutoff is not None:
        history.outdoor_cutoff = cutoff
    return history


def the_breaks(history: History) -> BreakBands:
    found = look_at_breaks(
        history, burns_of(history.signals[Signal.FLAME]), 0.0, END, REST_MIN_S, CROSSOVER
    )
    assert found is not None
    return found


def counted(history: History) -> int:
    return sum(band.total for band in the_breaks(history).bands)


def test_the_break_today_is_the_boiler_cycling_under_the_call() -> None:
    assert sum(b.cycling_at_setpoint for b in the_breaks(breaks_house()).bands) == 1


def test_a_break_whose_burn_a_hold_ended_is_left_out_whole() -> None:
    """Smart Boiler said no 30 s before the flame went out and held for 8 h: the stop was ours,
    not the boiler's own — no cause, no count."""
    history = breaks_house(hold_series((H - 30.0, "held"), (9 * H - 60.0, "none")))
    assert counted(history) == 0
    assert the_breaks(history).lead is None


def test_a_break_in_which_a_hold_stood_while_heat_was_wanted_is_left_out_whole() -> None:
    """The burn ended on its own, then the guard held heat the rooms wanted for 2 h of the
    break: a break the guard took part in — left out, whatever its cause would have been."""
    history = breaks_house(hold_series((3 * H, "held"), (5 * H, "none")))
    assert counted(history) == 0


def test_a_hold_of_one_second_inside_the_break_is_enough() -> None:
    history = breaks_house(hold_series((3 * H, "held"), (3 * H + 1.0, "none")))
    assert counted(history) == 0


def test_idle_inside_a_break_changes_nothing() -> None:
    """Held while nobody wanted heat (VT off then): the break is the same as without the series."""
    vt = series((0.0, True), (3 * H, False), (5 * H, True))
    plain = breaks_house()
    plain.vt_called = vt
    held = breaks_house(hold_series((3 * H, "idle"), (5 * H, "none")))
    held.vt_called = vt
    assert the_breaks(held) == the_breaks(plain)
    assert counted(held) == 1


def test_the_outdoor_cutoffs_hold_is_not_a_hold_of_the_guard_here() -> None:
    """The sensor is on for the cut-off too: its break stays a rest as W33 made it, not left
    out."""
    cutoff = series((0.0, False), (H - 30.0, True), (9 * H - 60.0, False))
    alone = breaks_house(cutoff=cutoff)
    both = breaks_house(hold_series((H - 30.0, "held"), (9 * H - 60.0, "none")), cutoff)
    assert sum(b.rest for b in the_breaks(alone).bands) == 1
    assert the_breaks(both) == the_breaks(alone)


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_breaks_as_they_were(series_: Series[Any]) -> None:
    assert the_breaks(breaks_house(series_)) == the_breaks(breaks_house())


# === the hysteresis from burns, and its drift ================================================

DAY_1 = DAY  # the day looked at


def swinging_day(hold_ended: set[int]) -> History:
    """13 burns of 10 min every 30 min from 00:05 on day 1; the flow 50 °C at each start, 60 °C as
    the boiler stops on its own — 52 °C where ``hold_ended`` says Smart Boiler's hold stopped it,
    which began 30 s before the flame went out and lasted to a minute before the next start. A
    room calls throughout: no VT helper is kept."""
    flame_series: Series[bool] = Series([(0.0, False)])
    flow: Series[float] = Series()
    held: Series[str] = Series([(0.0, "none")])
    for k in range(13):
        begin = DAY_1 + 5 * MIN + k * 30 * MIN
        flame_series.append(begin, True)
        flame_series.append(begin + 10 * MIN, False)
        flow.append(begin, 50.0)
        flow.append(begin + 10 * MIN, 52.0 if k in hold_ended else 60.0)
        if k in hold_ended:
            held.append(begin + 10 * MIN - 30.0, "held")
            held.append(begin + 30 * MIN - 60.0, "none")
    history = History(
        signals={
            Signal.FLAME: flame_series,
            Signal.FLOW: flow,
            Signal.DHW_ACTIVE: Series([(0.0, False)]),
        },
        zones={"zone_a": ZoneSeries("zone_a", calling=Series([(0.0, True)]))},
    )
    history.held = held
    return history


def hysteresis_median(history: History) -> float | None:
    found = summarize_day(history, ParameterSet(), DAY_1, 2 * DAY_1, known_until=2 * DAY_1)
    return found.hysteresis_median


def test_a_burn_a_hold_ended_is_no_hysteresis_sample() -> None:
    """Six pauses of 10 K after the boiler's own stops and six of 2 K after stops the guard made:
    the day's median is the boiler's own, 10 K — not the 6 K the guard's stops would make of
    it."""
    history = swinging_day({1, 3, 5, 7, 9, 11})
    assert hysteresis_median(history) == pytest.approx(10.0)
    history.held = Series()
    assert hysteresis_median(history) == pytest.approx(6.0)  # today


def test_too_few_own_pauses_leave_the_day_without_a_median() -> None:
    """Four pauses of the boiler's own are under the five a day needs: no median, where the guard's
    pauses would have made it."""
    history = swinging_day({0, 1, 2, 3, 4, 5, 6, 7})
    assert hysteresis_median(history) is None
    history.held = Series()
    assert hysteresis_median(history) is not None


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_median_as_it_was(series_: Series[Any]) -> None:
    history = swinging_day({1, 3, 5, 7, 9, 11})
    history.held = Series()
    expected = hysteresis_median(history)
    history.held = series_
    assert hysteresis_median(history) == expected


def drift_history(hold_ended: set[int]) -> History:
    """The drift's fixture (test_analysis): a zone calling throughout, the hysteresis 10 K in the
    baseline and 5 K in the last day; the burns of the last day in ``hold_ended`` (by index) were
    stopped by a hold that began 30 s before and lasted to a minute before the next start."""
    history = trend_history([*BASELINE_STARTS, *RECENT])
    held: Series[str] = Series([(0.0, "none")])
    for k, begin in enumerate(RECENT):
        if k in hold_ended:
            held.append(begin + 10 * MIN - 30.0, "held")
            held.append(begin + 30 * MIN - 60.0, "none")
    history.held = held
    return history


def test_the_drift_is_judged_as_before_with_no_hold() -> None:
    assert (
        trends_of(drift_history(set()))[AlarmKind.HYSTERESIS_DRIFT]
        == JUDGED[AlarmKind.HYSTERESIS_DRIFT]
    )


def test_pauses_after_the_guards_stops_are_no_samples_of_the_drift() -> None:
    """Every pause of the last day followed a stop of the guard's: none is the boiler's own, the
    drift cannot be judged — not told from what the guard did."""
    found = trends_of(drift_history(set(range(10))))[AlarmKind.HYSTERESIS_DRIFT]
    assert found == unknown_hysteresis(RECENT_WINDOW, 0)


def test_the_drift_names_how_many_of_its_own_pauses_are_missing() -> None:
    """Five of the last day's ten pauses were after the guard's stops: five left, of the ten
    needed."""
    found = trends_of(drift_history({0, 2, 4, 6, 8}))[AlarmKind.HYSTERESIS_DRIFT]
    assert found == unknown_hysteresis(RECENT_WINDOW, 5)


# === the water bands =========================================================================


def plant_with_holds(
    minutes: float, count: int, held_at: set[int], began: float = -30.0
) -> History:
    """``count`` burns of ``minutes`` at 30 °C; a hold of 230 s for each burn in ``held_at`` (by
    index), which began ``began`` s from the flame going out — by default 30 s before: stopped by
    Smart Boiler. A room calls throughout (no VT helper is kept)."""
    plant = Plant()
    held: Series[str] = Series([(plant.begin - 60.0, "none")])
    for k in range(count):
        start = plant.t
        plant.burn(minutes, setpoint=30.0)
        end = start + minutes * 60.0
        if k in held_at:
            held.append(end + began, "held")
            held.append(end + began + 230.0, "none")
    history = plant.history()
    history.held = held
    return history


def bands_of(history: History) -> tuple[WaterBand, ...]:
    found = count_water_bands(history, ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, ONE_WATER)
    assert found is not None
    return found.main


def test_a_short_burn_a_hold_stopped_is_no_short_one_of_the_bands() -> None:
    """Twelve short burns at 30 °C, five stopped by the guard: the seven the boiler ended on its
    own temperature count as short; the five are undecided, as burns VT's "off" ends are — the
    band's share short is not bent by what the guard did."""
    history = plant_with_holds(3, 12, {1, 3, 6, 8, 10})
    assert bands_of(history) == (WaterBand(30, 12, 7, 5),)
    history.held = Series()
    assert bands_of(history) == (WaterBand(30, 12, 12),)  # today


def test_a_long_burn_keeps_its_place_whatever_ended_it() -> None:
    """A long burn (10 min or more) counts as long "whatever ended it": the guard's stop does not
    take it out."""
    history = plant_with_holds(25, 3, {1})
    assert bands_of(history) == (WaterBand(30, 3, 0),)


def test_a_hold_away_from_every_burns_end_changes_nothing() -> None:
    """A hold that began 5 min after each burn ended stopped none of them."""
    history = plant_with_holds(3, 6, {0, 1, 2, 3, 4, 5}, began=300.0)
    assert bands_of(history) == (WaterBand(30, 6, 6),)


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_bands_as_they_were(series_: Series[Any]) -> None:
    history = plant_with_holds(3, 12, set())
    history.held = series_
    assert bands_of(history) == (WaterBand(30, 12, 12),)


# === the unstable-ignition alarm =============================================================


def short_burn_at(start_s: float) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start_s, start_s + 30.0, True, True), BurnKind.CH, 1.0)


def short_burns(count: int) -> list[ClassifiedBurn]:
    """``count`` burns of 30 s a minute apart within the day before ``DAY``: one call."""
    return [short_burn_at(60.0 * i) for i in range(count)]


def test_a_burn_a_hold_ended_is_no_failed_ignition() -> None:
    """Twelve short burns, seven of them ended by Smart Boiler's own "no": only the five the
    boiler lost count; with none of its own left (two is the limit) no alarm."""
    burns = short_burns(12)
    stopped = {burns[k].burn.end for k in (0, 2, 3, 5, 6, 8, 11)}
    alarm = unstable_ignition(burns, DAY, ended_by_hold=lambda _start, end: end in stopped)
    assert alarm.value == 5
    assert alarm.active
    everything = unstable_ignition(burns, DAY, ended_by_hold=lambda _start, _end: True)
    assert everything.value == 0
    assert not everything.active


def test_without_the_question_or_with_none_ended_by_a_hold_the_count_is_as_before() -> None:
    burns = short_burns(12)
    assert unstable_ignition(burns, DAY).value == 12
    assert unstable_ignition(burns, DAY, ended_by_hold=None).value == 12
    assert unstable_ignition(burns, DAY, ended_by_hold=lambda _start, _end: False).value == 12


def test_the_history_answers_which_burns_a_hold_ended() -> None:
    """With the history's own answer: a hold began 10 s into the sixth burn, 20 s before it went
    out; that one is no failed ignition. The next burn began after the hold had, so the hold
    says nothing of its end (W61.13): the others count."""
    history = History()
    history.held = Series([(0.0, "none"), (310.0, "held"), (330.0, "none")])
    burns = short_burns(12)
    alarm = unstable_ignition(burns, DAY, ended_by_hold=history.ended_by_hold)
    assert alarm.value == 11
    assert alarm.active
    plain = unstable_ignition(burns, DAY, ended_by_hold=History().ended_by_hold)
    assert plain.value == 12


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_ignitions_as_they_were(
    series_: Series[Any],
) -> None:
    history = History()
    history.held = series_
    assert unstable_ignition(short_burns(12), DAY, ended_by_hold=history.ended_by_hold).value == 12


# === the rooms that cannot call alone ========================================================

ZNOW = 30 * DAY
FLOOR = ZoneLoad("climate.floor", known=True, devices=1, power_w=300.0, staggered=True)
THRESHOLDS = VtThresholds(devices=2, power_w=800.0)


def ago(hours: float) -> float:
    return ZNOW - hours * H


def waiting_house(
    hold: tuple[float, float, str] | None = None, cutoff: tuple[float, float] | None = None
) -> History:
    """A floor loop at full demand for 10 h while VT's helper is off (by VT, or by Smart Boiler's
    "no" where it holds); the hold over ``(began, ended, kind)`` hours ago."""
    history = History(vt_called=Series([(ago(10), False)]))
    zone = ZoneSeries("climate.floor")
    zone.on_percent.append(ago(10), 1.0)
    history.zones["climate.floor"] = zone
    if hold is not None:
        began, ended, kind = hold
        history.held = Series([(ago(12), "none"), (ago(began), kind), (ago(ended), "none")])
    if cutoff is not None:
        began, ended = cutoff
        history.outdoor_cutoff = Series([(ago(12), False), (ago(began), True), (ago(ended), False)])
    return history


def the_wait(history: History, grace_s: float = 0.0) -> ZoneCallView:
    [view] = zones_call([FLOOR], THRESHOLDS, history, ZNOW, grace_s)
    assert view.call.answer is CallAnswer.NEVER
    return view


def test_a_wait_today_is_the_whole_time_vt_did_not_call() -> None:
    view = the_wait(waiting_house())
    assert view.day == Wait(10 * H, 10 * H, 10 * H)
    assert view.week == Wait(10 * H, 10 * H, 10 * H)


@pytest.mark.parametrize("kind", ["held", "idle", "opening", "shown"])
def test_time_held_back_is_no_wait_and_no_known_time(kind: str) -> None:
    """Four of the ten hours Smart Boiler held the boiler: the helper was off by our own word, so
    VT's "not calling" there tells nothing — not in the wait and not in the known time."""
    view = the_wait(waiting_house((8, 4, kind)))
    assert view.day == Wait(6 * H, 6 * H, 6 * H)
    assert view.week == Wait(6 * H, 6 * H, 6 * H)


def test_the_outdoor_cutoffs_hours_are_left_out_too() -> None:
    """The cut-off is told to VT as the limit of open valves is, so its hours are in ``held`` too.
    In a history from before that, the helper's "off" was VT's own word: as today."""
    history = waiting_house((8, 4, "held"), cutoff=(8, 4))
    assert the_wait(history).day == Wait(6 * H, 6 * H, 6 * H)
    assert the_wait(waiting_house(cutoff=(8, 4))).day == Wait(10 * H, 10 * H, 10 * H)


def test_after_a_hold_a_wait_begins_anew_with_vts_delay_left_out_again() -> None:
    """VT's 15-min delay is VT's own at the start of each wait: a wait cut by a hold is two
    waits, each losing it — without the hold one wait loses it once."""
    delay = 900.0
    plain = the_wait(waiting_house(), delay).day
    assert plain is not None
    assert plain.waiting_s == pytest.approx(10 * H - delay)
    held = the_wait(waiting_house((8, 4, "held")), delay)
    assert held.day is not None
    assert (held.day.known_s, held.day.full_s) == (6 * H, 6 * H)
    assert held.day.waiting_s == pytest.approx(6 * H - 2 * delay)


def test_a_wait_of_vt_alone_before_and_after_the_hold_still_counts() -> None:
    """The hold's own hours are out, the rest is VT's own "not calling" as ever: before and after,
    both count in full."""
    view = the_wait(waiting_house((6, 5, "held")))
    assert view.day == Wait(9 * H, 9 * H, 9 * H)


@pytest.mark.parametrize("series_", SILENT)
def test_a_series_that_tells_nothing_leaves_the_wait_as_it_was(series_: Series[Any]) -> None:
    history = waiting_house()
    history.held = series_
    assert the_wait(history).day == Wait(10 * H, 10 * H, 10 * H)


def test_a_hold_that_began_before_the_history_and_never_ended_leaves_nothing_to_wait() -> None:
    """A hold standing through the whole window: VT's state tells nothing there."""
    history = waiting_house()
    history.held = Series([(ago(12), "held")])
    view = the_wait(history)
    assert view.day is None or view.day.waiting_s == 0.0


def test_no_vt_helper_kept_still_gives_no_wait() -> None:
    """Negative: without VT's call (monitoring only) the wait is unknown, hold or not."""
    history = waiting_house((8, 4, "held"))
    history.vt_called = Series()
    view = the_wait(history)
    assert (view.day, view.week) == (None, None)
