"""W61.9 (``plan-w61-enough-flow.md``, "What tells something wrong today, and its cure"; R17, R25):
the history keeps when Smart Boiler itself held heating back — the new series ``History.held`` —
so that "the helper is off" no longer means "VT does not call".

Written from the plan and the contract (``HoldKind``, ``hold_kind``, ``History.hold_at``,
``holds``, ``held_back``, ``held_wanted_s``, ``ended_by_hold``, ``heat_asked``,
``cutoff_held_while_called``, the store's series ``held``), not from the code. The series holds
one text for each moment: ``none``, ``idle``, ``held``, ``opening`` or ``shown``; another text, a
number or a flag is not known.
"""

from __future__ import annotations

import copy
import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core import history as history_module
from custom_components.vtherm_smart_boiler.core.history import (
    History,
    HoldKind,
    ZoneSeries,
    history_size,
    hold_kind,
)
from custom_components.vtherm_smart_boiler.core.history_store import (
    FORMAT,
    Kind,
    history_from_named,
    history_from_stored,
    history_to_stored,
    named_series,
)
from custom_components.vtherm_smart_boiler.core.series import Series

B = 10_000.0  # the history's first moment
NONE, IDLE, HELD, OPENING, SHOWN = (
    HoldKind.NONE,
    HoldKind.IDLE,
    HoldKind.HELD,
    HoldKind.OPENING,
    HoldKind.SHOWN,
)


def held_series(*samples: tuple[float, Any]) -> Series[Any]:
    """The ``held`` series, each sample ``(seconds after B, value)``."""
    return Series([(B + t, value) for t, value in samples])


def the_samples(series: Series[Any]) -> list[tuple[float, Any]]:
    return [(s.t, s.value) for s in series]


def a_room(calling: list[tuple[float, bool]]) -> dict[str, ZoneSeries]:
    """One room whose "calling" flag is as given (seconds after B)."""
    zone = ZoneSeries("climate.room", calling=Series([(B + t, value) for t, value in calling]))
    return {"climate.room": zone}


# --- the kinds and the one place that makes a value --------------------------------------------


def test_the_kinds_of_a_hold_are_the_plans() -> None:
    """Nine texts, as the recorder keeps them: nothing held; held while nobody wanted heat; held
    while heat was wanted; only a relay's opening waited for; the least pause after heating (W4)
    that kept wanted heat waiting; a room too small to heat alone waiting (W66); and the sensor
    "Heating held" as the recorder shows it, when who wanted heat is not recorded — by any hold, by
    the least pause, and by a small room's wait."""
    assert [kind.value for kind in HoldKind] == [
        "none",
        "idle",
        "held",
        "opening",
        "pause",
        "small",
        "shown",
        "shown_pause",
        "shown_small",
    ]
    assert HoldKind("held") is HoldKind.HELD
    assert HoldKind.HELD == "held"  # a text series holds the plain texts


@pytest.mark.parametrize(
    ("held", "wanted", "opening", "kind"),
    [
        (False, False, False, NONE),
        (False, True, False, NONE),  # heat wanted and nothing held: VT's own business
        (True, False, False, IDLE),
        (True, True, False, HELD),
        (False, True, True, OPENING),  # R12: the sensor is off while only a relay opens
        (None, False, False, None),
        (None, True, False, None),
        (None, True, True, None),
    ],
)
def test_the_value_of_a_step_is_made_in_one_place(
    held: bool | None, wanted: bool, opening: bool, kind: HoldKind | None
) -> None:
    """The sensor on with heat wanted is held; on with nobody wanting heat, idle; a relay's
    opening alone, opening; the sensor not known, not known — never a guessed kind."""
    assert hold_kind(held, wanted, opening) is kind


# --- what the series says at a moment ------------------------------------------------------------


@pytest.mark.parametrize("kind", [NONE, IDLE, HELD, OPENING])
def test_a_kind_recorded_is_the_kind_at_its_moment_and_until_the_next(kind: HoldKind) -> None:
    history = History(held=held_series((0, NONE), (100, kind), (200, NONE)))
    assert history.hold_at(B + 99) is NONE
    assert history.hold_at(B + 100) is kind  # at the sample itself
    assert history.hold_at(B + 199) is kind
    assert history.hold_at(B + 200) is NONE


def test_shown_is_held_where_a_room_asks_and_idle_where_nobody_does() -> None:
    """The recorder shows only the sensor: who wanted heat is read from the history — a room
    calling, a circuit run by other automation asking, or VT's helper on makes it held."""
    shown = held_series((0, SHOWN))
    rooms = History(held=shown, zones=a_room([(0, False), (100, True), (200, False)]))
    assert [rooms.hold_at(B + t) for t in (50, 150, 250)] == [IDLE, HELD, IDLE]
    circuit = History(
        held=shown, circuits_asking={"switch.pump": Series([(B, False), (B + 100, True)])}
    )
    assert [circuit.hold_at(B + t) for t in (50, 150)] == [IDLE, HELD]
    helper = History(held=shown, vt_called=Series([(B, False), (B + 100, True)]))
    assert [helper.hold_at(B + t) for t in (50, 150)] == [IDLE, HELD]
    nobody = History(held=shown)
    assert nobody.hold_at(B + 50) is IDLE


def test_a_room_asking_counts_while_vts_helper_is_off_by_smart_boilers_own_no() -> None:
    """The helper off because Smart Boiler said no, a room calling: heat was wanted — held, not
    idle. The helper off and no room calling: idle."""
    history = History(
        held=held_series((0, SHOWN)),
        vt_called=Series([(B, False)]),
        zones=a_room([(0, True), (100, False)]),
    )
    assert [history.hold_at(B + t) for t in (50, 150)] == [HELD, IDLE]


@pytest.mark.parametrize(
    "value",
    [None, "bogus", "HELD", "", True, False, 1, 0.5, math.nan, ["held"]],
    ids=["none", "foreign", "upper_case", "empty", "true", "false", "one", "half", "nan", "list"],
)
def test_an_unknown_foreign_or_wrongly_typed_value_is_not_known(value: object) -> None:
    """A text the plugin never wrote, a flag, a number: no kind — not "none" and not a hold."""
    history = History(held=held_series((0, NONE), (100, value), (200, NONE)))
    assert history.hold_at(B + 150) is None
    assert history.hold_at(B + 50) is NONE
    assert history.hold_at(B + 250) is NONE
    assert history.held_back(B + 150) is False
    assert history.ended_by_hold(B + 50, B + 150) is False


def test_no_series_and_before_its_first_sample_nothing_is_known() -> None:
    assert History().hold_at(B) is None
    assert History().held_back(B) is False
    history = History(held=held_series((100, HELD)))
    assert history.hold_at(B + 99) is None
    assert history.hold_at(B + 100) is HELD


def test_two_samples_at_one_moment_keep_the_later() -> None:
    """Mixed-up input: the series keeps the later of two samples at the same moment."""
    history = History(held=held_series((0, NONE), (100, HELD), (100, IDLE)))
    assert history.hold_at(B + 100) is IDLE


def test_the_holds_over_a_window_as_a_series() -> None:
    """``holds``: the kind at each change over ``[start, end)``, not known where it is not."""
    history = History(held=held_series((0, NONE), (100, HELD), (200, None), (300, NONE)))
    found = history.holds(B, B + 400)
    assert [found.value_at(B + t) for t in (50, 150, 250, 350)] == [NONE, HELD, None, NONE]
    inside = history.holds(B + 120, B + 180)
    assert inside.value_at(B + 150) is HELD
    assert history.holds(B - 100, B - 50).value_at(B - 75) is None
    assert all(sample.value is None for sample in History().holds(B, B + 100))
    assert len(History().holds(B + 100, B)) == 0  # an empty window


def test_holds_resolve_shown_as_hold_at_does() -> None:
    history = History(
        held=held_series((0, SHOWN)), zones=a_room([(0, False), (100, True), (200, False)])
    )
    found = history.holds(B, B + 300)
    assert [found.value_at(B + t) for t in (50, 150, 250)] == [IDLE, HELD, IDLE]


# --- a hold at all, and the seconds held while heat was wanted -----------------------------------


@pytest.mark.parametrize(
    ("kind", "back"),
    [(NONE, False), (IDLE, True), (HELD, True), (OPENING, True), (SHOWN, True), (None, False)],
)
def test_any_hold_but_none_is_held_back(kind: HoldKind | None, back: bool) -> None:
    assert History(held=held_series((0, kind))).held_back(B + 10) is back


def test_the_cutoffs_hold_is_held_back_too() -> None:
    """The outdoor cut-off's own series counts as a hold, with no ``held`` series at all (a copy
    from before); anything but ``True`` in it holds nothing."""
    cutoff = History(outdoor_cutoff=Series([(B, False), (B + 100, True), (B + 200, False)]))
    assert [cutoff.held_back(B + t) for t in (50, 150, 250)] == [False, True, False]
    for odd in (None, 1, "yes", math.nan):
        assert History(outdoor_cutoff=Series([(B, odd)])).held_back(B + 10) is False


def test_the_seconds_held_while_heat_was_wanted() -> None:
    """Only held counts: idle, a relay's opening and not known do not; shown counts where a room
    asks. The window cuts a hold at both ends."""
    history = History(
        held=held_series(
            (0, HELD), (1000, IDLE), (2000, OPENING), (2500, None), (3000, SHOWN), (4000, NONE)
        ),
        zones=a_room([(0, False), (3400, True)]),
        vt_called=Series([(B, False), (B + 3400, True)]),
    )
    assert history.held_wanted_s(B, B + 5000) == pytest.approx(1000 + 600)
    assert history.held_wanted_s(B + 500, B + 1500) == pytest.approx(500)
    assert history.held_wanted_s(B - 1000, B) == 0.0
    assert history.held_wanted_s(B + 200, B + 200) == 0.0
    assert history.held_wanted_s(B + 300, B + 100) == 0.0  # an empty window


def test_of_a_hold_read_back_only_vts_helper_on_counts_in_the_seconds_held() -> None:
    """A room asking while VT's helper is off is no call of VT's: a hold read back from the
    recorder (shown) marks the day only where the helper was on (W61.13, finding 5 b)."""
    held = held_series((0, SHOWN), (1000, NONE))
    rooms = a_room([(0, True)])
    off = History(held=held, zones=rooms, vt_called=Series([(B, False)]))
    assert off.held_wanted_s(B, B + 1000) == 0.0
    unknown = History(held=held, zones=rooms)  # the helper not recorded at all
    assert unknown.held_wanted_s(B, B + 1000) == 0.0
    late = History(held=held, zones=rooms, vt_called=Series([(B, False), (B + 400, True)]))
    assert late.held_wanted_s(B, B + 1000) == pytest.approx(600)
    on = History(held=held, vt_called=Series([(B, True)]))  # the helper on, no room asks
    assert on.held_wanted_s(B, B + 1000) == pytest.approx(1000)


def test_the_cutoffs_own_seconds_are_left_out_of_the_seconds_held() -> None:
    """The sensor is on for the cut-off's holds too; the time the cut-off's own series says it
    held is not Smart Boiler's guard: left out."""
    history = History(
        held=held_series((0, HELD), (4000, NONE)),
        outdoor_cutoff=Series([(B, False), (B + 1000, True), (B + 3000, False)]),
    )
    assert history.held_wanted_s(B, B + 4000) == pytest.approx(2000)


def test_without_a_series_nothing_was_held_in_seconds() -> None:
    assert History().held_wanted_s(B, B + 1000) == 0.0
    history = History(held=held_series((0, "bogus"), (500, None)))
    assert history.held_wanted_s(B, B + 1000) == 0.0


# --- the burn Smart Boiler's own command ended ---------------------------------------------------


def test_the_limits_are_two_minutes_before_and_ten_seconds_after() -> None:
    """Smart Boiler's "no" goes out, then the flame: up to 120 s; the clocks may differ by 10 s."""
    assert history_module.HOLD_STOP_BEFORE_S == 120.0
    assert history_module.HOLD_STOP_AFTER_S == 10.0


@pytest.mark.parametrize(
    ("after_begin", "ended"),
    [
        (0, True),  # the flame out the moment the hold began
        (60, True),
        (120, True),  # exactly two minutes after it began
        (121, False),  # one second later: a hold that began long before
        (-10, True),  # the hold began 10 s after the flame went out: clocks
        (-11, False),
    ],
)
def test_a_hold_that_began_within_the_limits_ended_the_burn_while_it_stands(
    after_begin: float, ended: bool
) -> None:
    """The burn began long before the hold; it ended ``after_begin`` seconds after it began."""
    history = History(held=held_series((-5000, NONE), (0, HELD)))
    assert history.ended_by_hold(B - 1000, B + after_begin) is ended


def test_a_hold_that_began_long_before_or_was_over_long_before_did_not_end_it() -> None:
    history = History(held=held_series((-5000, NONE), (0, HELD), (600, NONE)))
    assert history.ended_by_hold(B + 1900, B + 2000) is False  # the hold was over long before
    assert history.ended_by_hold(B - 2100, B - 2000) is False  # it had not begun
    lasting = History(held=held_series((-5000, NONE), (0, HELD)))
    assert lasting.ended_by_hold(B + 4900, B + 5000) is False  # begun hours before


def test_a_hold_that_began_before_the_history_ended_nothing_we_can_tell() -> None:
    """The series begins in the middle of a hold: when it began is not known, so a burn hours
    into it is not told as ended by it."""
    history = History(held=held_series((0, HELD)))
    assert history.ended_by_hold(B + 3 * 3600.0 - 600, B + 3 * 3600.0) is False


def test_a_hold_or_an_opening_from_before_the_burn_says_nothing_of_its_end() -> None:
    """W61.13, finding 2: only a hold that began after the burn's start can have ended it. One
    already there at the start — a relay's opening the burn came out of, say — tells nothing, the
    flame's end within two minutes of its beginning or not."""
    start, end = B + 300, B + 400
    for kind in (HELD, OPENING):
        before = History(held=held_series((-5000, NONE), (100, kind)))  # there before the burn
        assert before.ended_by_hold(start, end) is False
        over = History(held=held_series((-5000, NONE), (100, kind), (350, NONE)))
        assert over.ended_by_hold(start, end) is False  # over within the burn: it began before
        within = History(held=held_series((-5000, NONE), (350, kind)))
        assert within.ended_by_hold(start, end) is True  # began during the burn


def test_a_hold_begun_again_during_the_burn_ended_it() -> None:
    history = History(held=held_series((-5000, HELD), (200, NONE), (350, HELD)))
    assert history.ended_by_hold(B + 300, B + 400) is True


def test_a_hold_begun_within_two_minutes_but_before_the_burn_is_no_end() -> None:
    """The flame went out 30 s after it began, the hold 100 s earlier: the hold was there first."""
    history = History(held=held_series((-5000, NONE), (0, HELD)))
    assert history.ended_by_hold(B + 100, B + 130) is False
    assert history.ended_by_hold(B - 100, B + 30) is True


def test_a_hold_that_began_early_in_a_long_burn_counts_back_only_two_minutes() -> None:
    """The window of the burn's end is two minutes whatever its length: a hold that began long
    before the flame went out, in a burn of an hour, did not end it."""
    history = History(held=held_series((-5000, NONE), (100, HELD)))
    assert history.ended_by_hold(B, B + 3600) is False
    assert history.ended_by_hold(B, B + 200) is True


def test_an_idle_hold_and_the_cutoffs_end_no_burn() -> None:
    """Idle: nobody wanted heat, nothing was stopped for it. The cut-off's hold: no heat was
    asked from there on (``heat_asked``), read by each analysis already (W61.13)."""
    idle = History(held=held_series((-5000, NONE), (50, IDLE)))
    assert idle.ended_by_hold(B, B + 100) is False
    cutoff = History(outdoor_cutoff=Series([(B - 5000, False), (B, True), (B + 5000, False)]))
    assert cutoff.ended_by_hold(B - 1000, B + 100) is False
    assert cutoff.ended_by_hold(B - 1000, B + 300) is False


def test_the_sensor_on_beside_the_cutoff_is_no_end_either() -> None:
    """A house with the cut-off alone: "Heating held" is on with it, the edges a fraction of a
    second apart; the burn the cut-off ended is not the plugin's own hold's."""
    history = History(
        held=held_series((-5000, NONE), (0.4, HELD), (5000, NONE)),
        outdoor_cutoff=Series([(B - 5000, False), (B, True), (B + 5000, False)]),
    )
    assert history.ended_by_hold(B - 1000, B + 20) is False


@pytest.mark.parametrize("start_after_end", [True, False])
def test_an_empty_or_reversed_burn_is_no_end(start_after_end: bool) -> None:
    history = History(held=held_series((-5000, NONE), (0, HELD)))
    start, end = (B + 100, B) if start_after_end else (B, B)
    assert history.ended_by_hold(start, end) is False


def test_no_series_and_no_hold_ended_nothing() -> None:
    assert History().ended_by_hold(B - 10, B) is False
    assert History(held=held_series((0, NONE))).ended_by_hold(B, B + 5) is False
    assert History().tells_ended() is None


def test_a_history_that_tells_holds_gives_the_question_of_two_moments() -> None:
    history = History(held=held_series((-5000, NONE), (0, HELD)))
    asks = history.tells_ended()
    assert asks is not None
    assert asks(B - 100, B + 5) is True
    assert asks(B + 100, B + 150) is False


# --- the call for heat, under a hold -------------------------------------------------------------

CALLED = Series([(B, True), (B + 200, None), (B + 300, False), (B + 400, None), (B + 500, True)])
HELD_THEN = held_series(
    (0, NONE),
    (100, HELD),
    (400, NONE),
    (500, IDLE),
    (600, OPENING),
    (700, SHOWN),
    (800, None),
    (900, "bogus"),
    (1000, NONE),
)


def test_no_heat_was_asked_wherever_smart_boiler_held_whatever_the_helper_says() -> None:
    """Held, idle, a relay's opening or shown: the helper's state is Smart Boiler's own word, so
    VT's call is no heat asked — also where the helper's state is unknown. None, not known or a
    foreign text: VT's call as it stood."""
    history = History(vt_called=CALLED, held=HELD_THEN)
    asked = history.heat_asked()
    at = {t: asked.value_at(B + t) for t in (50, 150, 250, 350, 450, 550, 650, 750, 850, 950, 1050)}
    assert at == {
        50: True,  # nothing held
        150: False,  # held while the helper says on
        250: False,  # held while the helper is not known
        350: False,  # held while the helper says off
        450: None,  # nothing held, the helper not known
        550: False,  # idle
        650: False,  # a relay's opening
        750: False,  # shown
        850: True,  # the series not known: as VT says
        950: True,  # a foreign text: as VT says
        1050: True,
    }


@pytest.mark.parametrize(
    "held",
    [
        Series(),
        Series([(B, NONE)]),
        Series([(B, None)]),
        Series([(B, "bogus")]),
        Series([(B + 10_000, HELD)]),  # dated after everything else
        Series([(B, True)]),  # a flag
        Series([(B, math.nan)]),
    ],
    ids=["empty", "never_held", "unknown", "foreign", "future", "flag", "nan"],
)
def test_a_series_that_holds_nothing_leaves_vts_call_exactly_as_it_was(held: Series[Any]) -> None:
    """The guard off, or the series telling nothing: no sample of ``heat_asked`` changes."""
    plain = History(vt_called=CALLED)
    history = History(vt_called=CALLED, held=held)
    for t in range(0, 600, 25):
        assert history.heat_asked().value_at(B + t) == plain.heat_asked().value_at(B + t)
    assert the_samples(history.heat_asked())[0] == the_samples(plain.heat_asked())[0]


def test_the_rooms_and_the_demand_follow_heat_asked_under_a_hold() -> None:
    """VT's helper on and a room calling while Smart Boiler held: the boiler was asked for nothing
    — the helper was on only for a moment, or by a "no" not yet heard. Without the series, as
    today."""
    plain = History(vt_called=Series([(B, True)]), zones=a_room([(0, True)]))
    history = History(
        vt_called=Series([(B, True)]),
        zones=a_room([(0, True)]),
        held=held_series((0, NONE), (30, HELD), (60, NONE)),
    )
    for found in (history.zone_calling(B, B + 100), history.zone_demand(B, B + 100)):
        assert found is not None
        assert found.value_at(B + 10) is True
        assert found.value_at(B + 45) is False
        assert found.value_at(B + 75) is True
    for found in (plain.zone_calling(B, B + 100), plain.zone_demand(B, B + 100)):
        assert found is not None
        assert found.value_at(B + 45) is True


# --- the cut-off held while VT called ------------------------------------------------------------


def _cutoff_day(called: bool, held: Series[Any] | None) -> History:
    history = History(
        vt_called=Series([(B, called)]),
        outdoor_cutoff=Series([(B, False), (B + 1000, True), (B + 2000, False)]),
    )
    if held is not None:
        history.held = held
    return history


@pytest.mark.parametrize(
    ("called", "held", "result"),
    [
        (True, None, True),  # as today
        (False, None, False),  # VT did not call: as today
        (False, held_series((0, NONE), (1000, HELD), (2000, NONE)), True),  # by its own "no"
        (True, held_series((0, NONE), (1000, HELD), (2000, NONE)), True),
        (False, held_series((0, NONE), (1000, IDLE), (2000, NONE)), False),
        (False, held_series((0, NONE), (1000, OPENING), (2000, NONE)), False),
        (False, held_series((0, NONE)), False),
        (False, held_series((0, None)), False),
        (False, held_series((0, "bogus")), False),
        (False, Series(), False),
    ],
    ids=[
        "vt_calls",
        "vt_does_not_call",
        "helper_off_by_our_no",
        "both",
        "idle",
        "opening",
        "never_held",
        "unknown",
        "foreign",
        "empty",
    ],
)
def test_the_cutoff_held_while_called_counts_a_helper_off_by_our_own_no(
    called: bool, held: Series[Any] | None, result: bool
) -> None:
    """The cut-off held and VT's helper on — or the helper off only because Smart Boiler held heat
    the rooms wanted: a day the heating threshold's fit leaves out. VT itself not calling, or
    nobody wanting heat: the day stays."""
    assert _cutoff_day(called, held).cutoff_held_while_called(B, B + 3000) is result


def test_the_cutoff_held_window_and_missing_series() -> None:
    history = _cutoff_day(False, held_series((0, NONE), (1000, HELD), (2000, NONE)))
    assert history.cutoff_held_while_called(B, B + 900) is False  # before the hold
    assert history.cutoff_held_while_called(B + 2000, B + 3000) is False  # after it
    assert history.cutoff_held_while_called(B + 3000, B + 3000) is False
    assert History(held=held_series((0, HELD))).cutoff_held_while_called(B, B + 100) is False


# --- copied, cut, backfilled and counted with the rest ------------------------------------------


def test_the_series_is_copied_cut_and_backfilled_with_the_rest() -> None:
    history = History(held=Series([(0.0, NONE), (20.0, HELD), (40.0, NONE)]))
    assert the_samples(history.copy_window(15.0, 30.0).held) == [(15.0, NONE), (20.0, HELD)]
    history.drop_before(30.0)
    assert the_samples(history.held) == [(20.0, HELD), (40.0, NONE)]
    history.prepend(History(held=Series([(5.0, None), (10.0, NONE)])))
    assert the_samples(history.held) == [(5.0, None), (10.0, NONE), (20.0, HELD), (40.0, NONE)]


def test_an_independent_copy_does_not_follow_the_original() -> None:
    history = History(held=Series([(0.0, HELD)]))
    copied = history.copy_window(0.0, 100.0)
    history.held.append(50.0, NONE)
    assert the_samples(copied.held) == [(0.0, HELD)]


def test_the_series_counts_in_the_histories_size() -> None:
    base = history_size(History())
    assert history_size(History(held=Series([(0.0, NONE), (5.0, HELD)]))) == base + 2


def test_a_history_without_the_series_copies_and_backfills_as_before() -> None:
    history = History(vt_called=Series([(0.0, True)]))
    assert history.copy_window(0.0, 10.0).holds_told is False
    history.prepend(History())
    history.drop_before(5.0)
    assert len(history.held) == 0


# --- the store -----------------------------------------------------------------------------------

NOW = 1_800_000_000.0
DAY = 86400.0
CUT = int(NOW) - 600


def _source(kind: Kind) -> dict[str, Any]:
    return {
        "source": "registry-id",
        "unit": None,
        "kind": kind.value,
        "band": 0.0,
        "read": "entity",
    }


def _fingerprint(*, held: bool = True) -> dict[str, Any]:
    series = {"vt_called": _source(Kind.FLAG), "outdoor_cutoff": _source(Kind.FLAG)}
    if held:
        series["held"] = _source(Kind.TEXT)
    return {"format": FORMAT, "plugin": "0.3.3", "unitless": "°C", "series": series}


def _held_history() -> History:
    start = NOW - 3 * DAY
    return History(
        vt_called=Series([(start, True), (start + 900, False)]),
        outdoor_cutoff=Series([(start, False), (start + 300, True)]),
        held=Series(
            [
                (start, "none"),
                (start + 300, "held"),
                (start + 900, "idle"),
                (start + 1200, "opening"),
                (start + 1500, None),
                (start + 1800, "shown"),
            ]
        ),
    )


def _stored() -> dict[str, Any]:
    stored = history_to_stored(named_series(_held_history()), _fingerprint(), CUT, 1_000)
    assert stored is not None
    return stored


def test_the_series_is_named_only_where_it_holds_something() -> None:
    """A history that never held names no ``held``, as it names no ``outdoor_cutoff`` then: a
    copy written without it reads as no hold."""
    history = _held_history()
    assert the_samples(named_series(history)["held"]) == the_samples(history.held)
    assert "held" not in named_series(History(vt_called=Series([(B, True)])))
    assert "held" not in named_series(History(held=Series()))


def test_the_series_round_trips_through_the_store_as_text() -> None:
    """A text series: each text once in the store's table; nothing where unknown. What is read
    back equals what was written, also through JSON."""
    history = _held_history()
    stored = _stored()
    assert sorted(stored["codes"]["held"]) == sorted(["none", "held", "idle", "opening", "shown"])
    read = history_from_stored(json.loads(json.dumps(stored)), _fingerprint(), NOW, NOW - 8 * DAY)
    assert read.reason is None
    assert the_samples(read.series["held"]) == the_samples(history.held)
    back = history_from_named(read.series, [])
    assert the_samples(back.held) == the_samples(history.held)
    assert back.hold_at(NOW - 3 * DAY + 400) is HELD


def test_a_copy_from_before_reads_as_no_hold_at_all() -> None:
    """An older copy, written under a fingerprint that did not name the series, is read under
    that fingerprint: the history it gives has no ``held`` and every analysis is as before."""
    stored = history_to_stored(named_series(_held_history()), _fingerprint(held=False), CUT, 1_000)
    assert stored is not None
    assert "held" not in stored["series"]
    read = history_from_stored(stored, _fingerprint(held=False), NOW, NOW - 8 * DAY)
    assert read.reason is None
    assert "held" not in (read.series or {})
    assert len(history_from_named(read.series or {}, []).held) == 0


def test_a_copy_read_under_a_fingerprint_that_names_more_or_less_is_not_used() -> None:
    """The copy and the fingerprint must name the same series: one with the series is not read
    under one without it, nor the other way round — the recorder is read instead."""
    with_held = _stored()
    read = history_from_stored(with_held, _fingerprint(held=False), NOW, NOW - 8 * DAY)
    assert read.series is None
    assert read.reason
    without = history_to_stored(named_series(_held_history()), _fingerprint(held=False), CUT, 1000)
    read = history_from_stored(without, _fingerprint(), NOW, NOW - 8 * DAY)
    assert read.series is None
    assert read.reason


def _mutated(path: tuple[Any, ...], value: object) -> dict[str, Any]:
    stored = copy.deepcopy(_stored())
    target: Any = stored
    for key in path[:-1]:
        target = target[key]
    if value is _DELETE:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return stored


_DELETE = object()


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("series", "held"), _DELETE),
        (("series", "held"), 17),
        (("series", "held"), "100:9"),  # no such code
        (("series", "held"), "100:x"),
        (("series", "held"), "100:0,-5:1"),  # a step back in time
        (("series", "held"), "x:0"),
        (("series", "held"), f"{CUT * 1000}:0"),  # a sample at the cut
        (("codes", "held"), "held"),
        (("codes", "held"), [1, 2]),
        (("codes",), _DELETE),
    ],
)
def test_a_broken_series_makes_the_copy_unusable_with_a_reason(
    path: tuple[Any, ...], value: object
) -> None:
    read = history_from_stored(_mutated(path, value), _fingerprint(), NOW, NOW - 8 * DAY)
    assert read.series is None
    assert read.reason is not None
    assert "held" in read.reason or "codes" in read.reason


def test_a_foreign_text_in_a_copy_reads_back_as_a_moment_not_known() -> None:
    """The text is only text to the store; the history does not know it, as any foreign text."""
    stored = _mutated(("codes", "held"), ["none", "bogus", "idle", "opening", "shown"])
    read = history_from_stored(stored, _fingerprint(), NOW, NOW - 8 * DAY)
    assert read.reason is None
    history = history_from_named(read.series or {}, [])
    history.outdoor_cutoff = Series()  # only what the foreign text itself says
    assert history.hold_at(NOW - 3 * DAY + 400) is None  # "held" was code 1: now "bogus"
    assert history.held_back(NOW - 3 * DAY + 400) is False
