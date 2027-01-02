"""W9.2: the rule of "valves held open until the pump stops" (``core/valve_hold.py``), pure.

Written from ``docs/en/development/plans/plan-w61-enough-flow.md`` (R32 to R38, R40, the table after
R41, "Tests" → "W9, in core and with the hook") and the second contract of W9, sections A and B
with its "Change 1" — never from the code. What the contract fixes and these tests rely on:

- ``Cause``, ``never`` and ``may_begin`` with their order; ``ended`` and its order;
- ``follow_run`` / ``run_over`` / ``announced_s`` for the water's run (a burn and the pump's
  overrun); only what the contract names of ``WaterRun`` is read, runs are built by stepping;
- ``follow_setpoint`` / ``highest_setpoint``; ``tolerance``; ``HoldNote`` with ``note_to_dict`` and
  ``notes_from``; ``judge``, ``Closing``, ``write_due``, ``written``, ``read_back_due``, ``stuck``;
  ``wanted_shut`` (with Change 1's ``cycle_s``) and ``only_held``.

Each rule has positive tests and negative ones at every place data enters: a number (text, bool,
NaN, infinite, huge, missing), a reading (unreadable, absent), a clock (a time later than now), a
stored note (broken, twice the same, swapped, empty). Each asserts the outcome at control's level:
a closing is not put off and a hold ends where the input cannot be trusted. The last two sections
hold two properties over many generated inputs.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import pairwise
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardRoom,
    Opening,
    open_sum,
)
from custom_components.vtherm_smart_boiler.core.valve_hold import (
    AFTER_HEATING_S,
    CLOSE_AGAIN_S,
    CLOSE_EVERY_S,
    CLOSE_S,
    OVERRUN_UNKNOWN_S,
    PUMP_OFF_S,
    READ_BACK_S,
    SETPOINT_KEPT_S,
    SHARE_WAIT_S,
    STUCK_S,
    TOLERANCE_PCT,
    WARM_K,
    Cause,
    Closing,
    ClosingAsked,
    Hold,
    HoldHouse,
    HoldNote,
    HoldRoom,
    RunSeen,
    ValveReads,
    WaterRun,
    announced_s,
    follow_run,
    follow_setpoint,
    highest_setpoint,
    judge,
    may_begin,
    never,
    note_to_dict,
    notes_from,
    only_held,
    read_back_due,
    run_over,
    stuck,
    tolerance,
    wanted_shut,
    write_due,
    written,
)
from custom_components.vtherm_smart_boiler.core.valve_hold import (
    ended as _ended,
)

MIN = 60.0
T0 = 1_000_000.0  # a realistic clock

JUNK: list[Any] = [
    None,
    True,
    False,
    "50",
    "",
    "abc",
    math.nan,
    math.inf,
    -math.inf,
    10**400,
    -(10**400),
    1e308,
    [],
    {},
]
JUNK_NUMBERS: list[Any] = [
    None,
    True,
    False,
    "5",
    "",
    "abc",
    math.nan,
    math.inf,
    -math.inf,
    10**400,
]


# --- builders -------------------------------------------------------------------------------------


def ended(*args: Any, guard_now: float | None = None, **kw: Any) -> Any:
    """``ended`` with the guard's clock as the running one, unless a test says otherwise."""
    return _ended(*args, guard_now=args[4] if guard_now is None else guard_now, **kw)


def seen(
    heating: bool = True,
    *,
    flame: bool | None = None,
    pump: bool | None = None,
    relay: bool | None = None,
    hot_water: bool = False,
) -> RunSeen:
    return RunSeen(heating=heating, flame=flame, pump=pump, relay=relay, hot_water=hot_water)


class Story:
    """A water's run followed step by step, as control follows it. Times are seconds after T0."""

    def __init__(self) -> None:
        self.run = WaterRun()

    def at(self, t: float, heating: bool = True, **signals: Any) -> WaterRun:
        self.run = follow_run(self.run, seen(heating, **signals), T0 + t)
        return self.run

    def over(self, t: float) -> bool:
        return run_over(self.run, T0 + t)

    def heat(self, start: float, end: float, **signals: Any) -> None:
        """SB heats for the rooms from ``start`` to ``end`` (exclusive), a step every 10 s."""
        t = start
        while t < end:
            self.at(t, True, **signals)
            t += 10.0

    def walk(
        self,
        start: float,
        end: float,
        heating: bool = False,
        signals: Callable[[float], dict[str, Any]] | None = None,
        **constant: Any,
    ) -> float | None:
        """A step a second from ``start`` to ``end``; the first second at which the run is over."""
        t = float(start)
        while t <= end:
            self.at(t, heating, **(signals(t) if signals else constant))
            if self.over(t):
                return t
            t += 1.0
        return None


BURN = follow_run(WaterRun(), seen(True, flame=True, pump=True), T0 - 100.0)
PUMP_OFF = follow_run(BURN, seen(True, flame=True, pump=False), T0 - 50.0)
NO_BURN = follow_run(WaterRun(), seen(True, flame=False, pump=True), T0 - 100.0)


def house(**kw: Any) -> HoldHouse:
    base: dict[str, Any] = {"on": True, "controls": True, "run": BURN}
    base.update(kw)
    return HoldHouse(**base)


def room(**kw: Any) -> HoldRoom:
    base: dict[str, Any] = {
        "room_id": "climate.a",
        "fits": True,
        "heats": True,
        "temperature": 20.0,
        "highest": 21.0,
    }
    base.update(kw)
    return HoldRoom(**base)


def ask(**kw: Any) -> ClosingAsked:
    base: dict[str, Any] = {
        "valve": "number.va",
        "value": 0.0,
        "regulation": True,
        "shut_at": 0.0,
        "reading": 60.0,
        "seen_open": True,
    }
    base.update(kw)
    return ClosingAsked(**base)


def begin(
    a: ClosingAsked | None = None,
    h: HoldHouse | None = None,
    r: HoldRoom | None = None,
    held: Sequence[str] = (),
    others: Any = 0.0,
    now: float = T0,
) -> Cause | None:
    return may_begin(a or ask(), h or house(), r or room(), held, others, now)


def note(**kw: Any) -> HoldNote:
    base: dict[str, Any] = {
        "room_id": "climate.a",
        "valve": "number.va",
        "closed": 0.0,
        "stood_at": 35.0,
        "closing_entity": None,
    }
    base.update(kw)
    return HoldNote(**base)


def hold(valve: str = "number.va", room_id: str = "climate.a", **kw: Any) -> Hold:
    base: dict[str, Any] = {"held_at": T0 - 60.0, "until": T0 + 5000.0}
    base.update(kw)
    return Hold(note=note(valve=valve, room_id=room_id), **base)


def g_room(room_id: str, *openings: Opening, asks: bool = False) -> GuardRoom:
    return GuardRoom(room_id, openings=tuple(openings), asks=asks)


def pct(device: str, percent: Any) -> Opening:
    return Opening(device, percent=percent)


def judge_ended(
    holds: Sequence[Hold],
    h: HoldHouse | None = None,
    rooms: dict[str, HoldRoom] | None = None,
    guard_rooms: Sequence[GuardRoom] | None = None,
    now: float = T0,
    **kw: Any,
) -> tuple[tuple[str, Cause], ...]:
    """``ended`` with a house of one room ``climate.a`` whose valve ``number.va`` reads 40."""
    if rooms is None:
        rooms = {"climate.a": room()}
    if guard_rooms is None:
        guard_rooms = [g_room("climate.a", pct("number.va", 40.0))]
    return ended(holds, h or house(), rooms, guard_rooms, now, **kw)


# --- the fixed names and numbers ---------------------------------------------------------------


def test_the_fixed_numbers() -> None:
    assert (WARM_K, SETPOINT_KEPT_S, PUMP_OFF_S, OVERRUN_UNKNOWN_S) == (1.0, 1800.0, 60.0, 300.0)
    assert (AFTER_HEATING_S, CLOSE_S, TOLERANCE_PCT, READ_BACK_S) == (1200.0, 120.0, 2.0, 60.0)
    assert CLOSE_AGAIN_S == (60.0, 120.0, 300.0, 600.0)
    assert (CLOSE_EVERY_S, STUCK_S, SHARE_WAIT_S) == (1800.0, 600.0, 300.0)


def test_the_causes_and_their_texts() -> None:
    assert {c.name: c.value for c in Cause} == {
        name.upper(): name
        for name in [
            "not_offered",
            "no_control",
            "fault",
            "stopped",
            "hot_water",
            "cutoff",
            "boiler_unknown",
            "room_off",
            "window",
            "shed",
            "not_trusted",
            "too_warm",
            "others_heated",
            "others_open",
            "not_regulation",
            "not_closing",
            "still_closing",
            "first_writing",
            "no_reading",
            "out_of_range",
            "nearly_shut",
            "no_run",
            "not_stored",
            "pump_stopped",
            "time_up",
            "announced_over",
            "vt_opened",
            "vt_closed",
            "room_gone",
            "unloaded",
        ]
    }
    assert {r.name: r.value for r in ValveReads} == {
        "CLOSED": "closed",
        "WIDER": "wider",
        "OTHER": "other",
    }


# --- the water's run: follow_run ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("signals", "burned"),
    [
        ({"flame": True}, True),
        ({"flame": True, "relay": False, "pump": False}, True),  # the flame wins
        ({"flame": False}, False),
        ({"flame": False, "relay": True, "pump": True}, False),  # the flame wins
        ({"relay": True}, True),  # the flame not known: the relay
        ({"relay": True, "pump": False}, True),
        ({"relay": False}, False),
        ({"relay": False, "pump": True}, False),  # the relay wins over the pump
        ({"pump": True}, True),  # neither: the pump
        ({"pump": False}, False),
        ({}, False),  # nothing known
        ({"flame": True, "hot_water": True}, False),  # a burn for hot water is no burn for rooms
    ],
)
def test_a_burn_for_the_rooms_is_seen_by_the_flame_else_the_relay_else_the_pump(
    signals: dict[str, Any], burned: bool
) -> None:
    run = follow_run(WaterRun(), seen(True, **signals), T0)
    assert run.burned is burned
    assert run.heating is True


def test_no_burn_is_seen_where_sb_does_not_heat_for_the_rooms() -> None:
    run = follow_run(WaterRun(), seen(False, flame=True, pump=True), T0)
    assert run.burned is False
    assert run.heating is False


@pytest.mark.parametrize(
    ("signals", "known"),
    [
        ({}, False),
        ({"flame": True}, True),
        ({"flame": False}, True),
        ({"pump": False}, True),
        ({"relay": True}, True),
    ],
)
def test_the_boiler_is_known_where_any_of_the_three_is(
    signals: dict[str, Any], known: bool
) -> None:
    assert follow_run(WaterRun(), seen(True, **signals), T0).known is known
    assert follow_run(WaterRun(), seen(False, **signals), T0).known is known


def test_a_burn_stays_seen_while_the_boiler_rests_and_goes_with_hot_water() -> None:
    s = Story()
    assert s.at(0, True, flame=True, pump=True).burned
    assert s.at(10, True, flame=False, pump=True).burned  # the boiler's own pause
    assert s.at(20, True, flame=None, pump=None).burned  # signals lost
    assert not s.at(30, True, flame=True, hot_water=True).burned  # hot water ends it
    assert not s.at(40, True, flame=False).burned
    assert s.at(50, True, flame=True).burned  # a new burn for the rooms
    assert s.at(60, False, flame=True, pump=True).burned  # SB stops; the water still moves


def test_hot_water_while_the_pump_runs_on_ends_the_run() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    s.at(300, False, flame=False, pump=True)
    assert not s.over(310)
    s.at(310, False, flame=True, pump=True, hot_water=True)
    assert s.over(310)
    assert not s.run.burned


def test_a_burn_only_for_hot_water_is_never_a_run() -> None:
    s = Story()
    for t in range(0, 600, 10):
        s.at(t, True, flame=True, pump=True, hot_water=True)
        assert not s.run.burned
        assert s.over(t)


def test_stopped_at_is_since_when_sb_no_longer_heats() -> None:
    s = Story()
    assert s.at(0, False, flame=False).stopped_at is None  # never heated
    assert s.at(10, True, flame=True).stopped_at is None  # while it heats
    assert s.at(20, True, flame=True).stopped_at is None
    assert s.at(30, False, flame=True).stopped_at == T0 + 30
    assert s.at(40, False, flame=True).stopped_at == T0 + 30  # kept, not moved
    assert s.at(50, True, flame=True).stopped_at is None  # heating again
    assert s.at(60, False, flame=True).stopped_at == T0 + 60  # the last stop


def test_out_at_is_since_when_the_burner_is_out() -> None:
    s = Story()
    assert s.at(0, True, flame=True).out_at is None
    assert s.at(10, True, flame=False).out_at == T0 + 10
    assert s.at(20, True, flame=False).out_at == T0 + 10  # since, not moved
    assert s.at(30, True, flame=True).out_at is None  # it burns again
    assert (
        s.at(40, True, flame=False, relay=True).out_at == T0 + 40
    )  # the flame wins over the relay
    assert s.at(50, True, flame=True).out_at is None


def test_out_at_by_the_relay_where_the_flame_is_not_known() -> None:
    s = Story()
    assert s.at(0, True, relay=True).out_at is None
    assert s.at(10, True, relay=False).out_at == T0 + 10
    assert s.at(20, True, relay=None).out_at == T0 + 10  # nothing tells: it stays out
    assert s.at(25, True, pump=True).out_at == T0 + 10  # the pump never tells it
    assert s.at(30, True, relay=True, pump=False).out_at is None  # it reads on: gone


def test_pump_off_since_is_only_while_the_pump_reads_off() -> None:
    s = Story()
    assert s.at(0, True, flame=True, pump=True).pump_off_since is None
    assert s.at(10, True, flame=True, pump=False).pump_off_since == T0 + 10
    assert s.at(20, True, flame=True, pump=False).pump_off_since == T0 + 10
    assert s.at(30, True, flame=True, pump=None).pump_off_since is None  # not known
    assert s.at(40, True, flame=True, pump=False).pump_off_since == T0 + 40
    assert s.at(50, True, flame=True, pump=True).pump_off_since is None


# --- the water's run: run_over, whole stories --------------------------------------------------


def test_a_run_that_was_never_a_burn_is_over() -> None:
    assert run_over(WaterRun(), T0) is True
    assert run_over(NO_BURN, T0) is True


def test_while_sb_heats_the_run_is_never_over() -> None:
    s = Story()
    for t in range(0, 7200, 10):
        s.at(t, True, flame=(t % 600 < 300), pump=False)  # pump "off", flame on and off
        assert not s.over(t)


def test_story_heat_flame_out_sb_stops_the_pump_runs_on_and_stops() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    assert s.walk(300, 599, flame=False, pump=True) is None  # the pump still runs
    assert s.walk(600, 2000, flame=False, pump=False) == 660  # 60 s off
    # once over it stays over: a later blink of the pump brings nothing back
    s.at(670, False, flame=False, pump=True)
    assert s.over(670)
    s.at(700, False, flame=False, pump=False)
    assert s.over(700)


@pytest.mark.parametrize("off_s", [59, 60])
def test_the_pump_off_for_sixty_seconds_is_the_end_and_fifty_nine_is_not(off_s: int) -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    s.at(300, False, flame=False, pump=True)
    s.at(400, False, flame=False, pump=False)
    s.at(400 + off_s, False, flame=False, pump=False)
    assert s.over(400 + off_s) is (off_s >= 60)


def test_a_blinking_pump_does_not_end_the_run_until_it_stays_off() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)

    def blinking(t: float) -> dict[str, Any]:
        return {"flame": False, "pump": (t - 300) % 60 >= 40}  # off 40 s, on 20 s

    assert s.walk(300, 1100, signals=blinking) is None
    assert s.walk(1101, 3000, flame=False, pump=False) is not None
    assert s.over(1300)


def test_a_pump_stuck_on_ends_the_run_only_twenty_minutes_after_the_stop() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    assert s.walk(300, 1499, flame=False, pump=True) is None
    assert s.walk(1500, 4000, flame=False, pump=True) == 300 + 1200


def test_a_pump_stuck_off_ends_the_run_at_the_latest_a_minute_after_sb_stops() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=False)
    first = s.walk(300, 4000, flame=True, pump=False)
    assert first is not None
    assert 300 <= first <= 360


def test_a_pump_signal_lost_falls_back_to_five_minutes_from_the_burner_out() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    for t in range(300, 340):
        s.at(t, False, flame=False, pump=False)
    assert not s.over(339)
    # the signal is lost (unavailable): five minutes since SB stopped and the flame went out
    assert s.walk(340, 2000, flame=False, pump=None) == 600


@pytest.mark.parametrize("flame_out_at", [100, 300])
def test_the_boiler_resting_before_sbs_stop_does_not_count_its_pause(flame_out_at: int) -> None:
    """The boiler's own pause (flame out, heating still asked, its pump running) is no overrun: the
    five minutes count from SB's stop, the later of the two moments."""
    s = Story()
    s.heat(0, flame_out_at, flame=True)
    s.heat(flame_out_at, 700, flame=False)  # resting on its own thermostat, pump unknown
    assert s.run.burned
    assert not s.over(699)
    assert s.walk(700, 3000, flame=False) == 700 + 300


def test_the_flame_going_out_after_sbs_stop_counts_from_then() -> None:
    s = Story()
    s.heat(0, 300, flame=True)
    assert s.walk(300, 499, flame=True) is None  # no pump signal, flame on: never over
    assert s.walk(500, 3000, flame=False) == 500 + 300


def test_a_flame_that_reads_on_keeps_the_run_while_the_pump_is_not_known() -> None:
    s = Story()
    s.heat(0, 300, flame=True)
    assert s.walk(300, 1499, flame=True) is None
    assert s.walk(1500, 5000, flame=True) == 300 + 1200  # and at 20 minutes in any case


def test_story_the_relay_path_has_no_flame_and_no_pump() -> None:
    s = Story()
    s.heat(0, 600, relay=True)
    assert s.run.burned
    assert s.walk(600, 3000, relay=False) == 600 + 300  # relay off when SB stops


def test_story_no_signal_at_all_never_begins_a_burn_and_so_no_hold() -> None:
    s = Story()
    s.heat(0, 600)
    assert not s.run.burned
    assert not s.run.known
    assert s.over(600)
    assert begin(h=house(run=s.run)) is Cause.BOILER_UNKNOWN


def test_story_a_restart_with_the_pump_running() -> None:
    """A fresh run after a restart: SB heating on a kept "heat", the pump and flame running, is a
    burn at once; SB not yet heating with the pump running is none, so no hold begins."""
    s = Story()
    assert s.at(0, True, flame=True, pump=True).burned
    fresh = Story()
    fresh.at(0, False, pump=True)
    assert not fresh.run.burned
    assert fresh.over(0)
    assert begin(h=house(run=fresh.run)) is Cause.NO_RUN


def test_story_hot_water_in_the_middle_and_after() -> None:
    s = Story()
    s.heat(0, 200, flame=True, pump=True)
    assert s.run.burned
    s.at(200, True, flame=True, pump=True, hot_water=True)
    assert s.over(200)
    s.at(210, True, flame=True, pump=True)
    assert s.run.burned
    assert not s.over(210)
    s.at(300, False, flame=False, pump=True)
    s.at(310, False, flame=False, pump=True, hot_water=True)
    assert s.over(310)


@pytest.mark.parametrize("since_stop", [290.0, 299.0])
def test_a_run_time_later_than_now_counts_from_now(since_stop: float) -> None:
    """The clock set back: a kept time later than now counts as now, so nothing ends early."""
    run = WaterRun(known=True, heating=False, burned=True, stopped_at=T0 + 500.0, out_at=T0 + 500.0)
    assert not run_over(run, T0)
    assert not run_over(run, T0 + since_stop)


@pytest.mark.parametrize("junk", [*JUNK_NUMBERS[1:], [], {}])
def test_a_run_with_unusable_moments_is_over_never_an_error(junk: Any) -> None:
    run = WaterRun(known=True, heating=False, burned=True, stopped_at=junk, out_at=junk)
    assert run_over(run, T0) is True


@pytest.mark.parametrize("junk", [math.nan, math.inf, -math.inf])
def test_follow_run_with_a_clock_that_is_no_finite_number_never_raises(junk: Any) -> None:
    run = follow_run(BURN, seen(False, flame=False, pump=False), junk)
    assert isinstance(run, WaterRun)
    run_over(run, junk)


# --- the water's run: signals that hold on, drop out and come back -----------------------------


def test_story_the_relay_path_with_the_relay_still_on_after_sbs_stop() -> None:
    """The relay is the burner's only sign: while it reads on the run goes on past five minutes,
    and at 20 minutes after the stop it is up in any case."""
    s = Story()
    s.heat(0, 600, relay=True)
    assert s.walk(600, 1799, relay=True) is None
    assert s.walk(1800, 3000, relay=True) == 600 + 1200


def test_story_the_relay_path_with_the_relay_off_later_than_the_stop() -> None:
    s = Story()
    s.heat(0, 600, relay=True)
    assert s.walk(600, 999, relay=True) is None
    assert s.walk(1000, 3000, relay=False) == 1000 + 300  # five minutes from the relay going off


OVERRUN_SIGNALS = [
    pytest.param({"flame": True}, id="flame"),
    pytest.param({"flame": False, "pump": True}, id="pump"),
    pytest.param({"relay": True}, id="relay"),
]


def _overrun_with_a_gap(
    steady: dict[str, Any], gap_from: float, gap_to: float, until: float
) -> float | None:
    """Stop at 300 with the ``steady`` signals still reading on; every signal unknown from
    ``gap_from`` to ``gap_to``; the first second the run is over, or ``None``."""
    s = Story()
    s.heat(0, 300, flame=True, pump=True, relay=True)

    def signals(t: float) -> dict[str, Any]:
        return {} if gap_from <= t < gap_to else steady

    return s.walk(300, until, signals=signals)


@pytest.mark.parametrize("steady", OVERRUN_SIGNALS)
@pytest.mark.parametrize("gap_s", [10.0, 20.0, 60.0])
def test_a_signal_unknown_for_a_step_or_two_in_a_long_overrun_does_not_end_the_run(
    steady: dict[str, Any], gap_s: float
) -> None:
    # the stop at 300; five minutes are up at 600; the gap begins just before
    assert _overrun_with_a_gap(steady, 560.0, 560.0 + gap_s, 1499) is None


@pytest.mark.parametrize("steady", OVERRUN_SIGNALS)
@pytest.mark.parametrize("gap_s", [70.0, 140.0, 600.0])
def test_a_signal_unknown_for_longer_than_a_minute_ends_the_run_where_five_minutes_are_up(
    steady: dict[str, Any], gap_s: float
) -> None:
    """Last read on at 559: a minute later (620) it counts as off, and 300 s have passed since
    the stop at 300."""
    assert _overrun_with_a_gap(steady, 560.0, 560.0 + gap_s, 1499) == 620


@pytest.mark.parametrize("steady", OVERRUN_SIGNALS)
def test_a_gap_before_the_five_minutes_are_up_ends_nothing_before_them(
    steady: dict[str, Any],
) -> None:
    first = _overrun_with_a_gap(steady, 310.0, 1499.0, 1499)
    assert first is not None
    assert first >= 600


def test_story_flame_out_at_minute_four_one_missing_reading_at_minute_six_is_over_at_nine() -> None:
    s = Story()
    s.heat(0, 240, flame=True)  # SB heats for four minutes; pump not known

    def signals(t: float) -> dict[str, Any]:
        return {} if t == 360.0 else {"flame": False}

    assert s.walk(240, 3000, signals=signals) == 9 * 60


def test_story_a_pump_stuck_on_and_heating_again_hours_later_with_the_burner_off() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    assert s.walk(300, 4000, flame=False, pump=True) == 300 + 1200  # twenty minutes: over
    assert begin(h=house(run=s.run), now=T0 + 1500) is Cause.NO_RUN
    # hours later SB heats again, the pump still reading on, the burner known off
    for t in range(10_000, 10_300, 10):
        s.at(t, True, flame=False, pump=True)
        assert not s.run.burned
        assert begin(h=house(run=s.run), now=T0 + t) is Cause.NO_RUN
    # the burner seen on: a burn for the rooms, and a hold may begin
    s.at(10_300, True, flame=True, pump=True)
    assert s.run.burned
    assert begin(h=house(run=s.run), now=T0 + 10_300) is None


def test_story_sb_heats_again_and_stops_without_a_burn_so_no_hold_follows() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    s.walk(300, 4000, flame=False, pump=True)
    for t in range(10_000, 10_200, 10):
        s.at(t, True, flame=False, pump=True)
    s.at(10_200, False, flame=False, pump=True)
    assert not s.run.burned
    assert s.over(10_200)
    assert begin(h=house(run=s.run), now=T0 + 10_200) is Cause.NO_RUN
    assert judge_ended([hold(until=T0 + 1e9)], house(run=s.run), now=T0 + 10_200) == (
        ("number.va", Cause.PUMP_STOPPED),
    )


# --- announced_s ----------------------------------------------------------------------------------


@pytest.mark.parametrize("before_stop_s", [120.0, 600.0, 900.0])
def test_announced_while_sb_heats_is_the_wait_plus_twenty_minutes_plus_the_closing(
    before_stop_s: float,
) -> None:
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    assert announced_s(s.run, T0 + 100, before_stop_s) == pytest.approx(
        before_stop_s + 1200.0 + 120.0
    )


@pytest.mark.parametrize(
    ("since_stop_s", "left"),
    [(0.0, 1320.0), (60.0, 1260.0), (19 * 60.0, 180.0), (1200.0, 120.0)],
)
def test_announced_once_sb_stopped_is_what_is_left_of_twenty_minutes_plus_the_closing(
    since_stop_s: float, left: float
) -> None:
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    s.at(100, False, flame=True, pump=True)
    # whatever the settings said before the stop, it no longer counts
    assert announced_s(s.run, T0 + 100 + since_stop_s, 900.0) == pytest.approx(left)
    assert announced_s(s.run, T0 + 100 + since_stop_s, 0.0) == pytest.approx(left)


def test_announced_is_never_negative_long_after_the_stop() -> None:
    s = Story()
    s.heat(0, 100, flame=True)
    s.at(100, False, flame=True)
    assert 0.0 <= announced_s(s.run, T0 + 100 + 5000.0, 600.0) <= CLOSE_S


@pytest.mark.parametrize("junk", [*JUNK_NUMBERS, -600.0])
def test_announced_with_an_unusable_wait_counts_the_wait_as_zero_at_most(junk: Any) -> None:
    s = Story()
    s.heat(0, 100, flame=True)
    got = announced_s(s.run, T0 + 100, junk)
    assert math.isfinite(got)
    assert 0.0 <= got <= 1200.0 + 120.0


def test_announced_with_a_stop_later_than_now_counts_from_now() -> None:
    run = WaterRun(known=True, heating=False, burned=True, stopped_at=T0 + 800.0)
    assert announced_s(run, T0, 900.0) == pytest.approx(1320.0)


# --- the rooms' setpoints ----------------------------------------------------------------------


def test_follow_setpoint_keeps_each_setpoint_with_when_it_was_last_in_force() -> None:
    trail = follow_setpoint((), 21.0, T0)
    assert dict(trail) == {21.0: T0}
    trail = follow_setpoint(trail, 19.0, T0 + 100.0)
    assert dict(trail) == {21.0: T0, 19.0: T0 + 100.0}
    trail = follow_setpoint(trail, 21.0, T0 + 200.0)  # the same again: moved, not doubled
    assert dict(trail) == {21.0: T0 + 200.0, 19.0: T0 + 100.0}
    assert len(trail) == 2


@pytest.mark.parametrize(
    ("age_s", "kept"),
    [(29 * MIN, True), (1799.0, True), (1801.0, False), (31 * MIN, False), (3 * 3600.0, False)],
)
def test_follow_setpoint_drops_what_is_older_than_thirty_minutes(age_s: float, kept: bool) -> None:
    trail = follow_setpoint(((22.0, T0 - age_s),), 20.0, T0)
    assert (22.0 in dict(trail)) is kept
    assert dict(trail)[20.0] == T0


@pytest.mark.parametrize("junk", [*JUNK_NUMBERS, [], {}])
def test_follow_setpoint_adds_nothing_for_a_setpoint_that_is_no_finite_number(junk: Any) -> None:
    start = ((22.0, T0 - 100.0),)
    assert follow_setpoint(start, junk, T0) == start
    assert follow_setpoint((), junk, T0) == ()


@pytest.mark.parametrize("junk", [math.nan, math.inf])
def test_follow_setpoint_with_a_clock_that_is_no_finite_number_never_raises(junk: Any) -> None:
    assert isinstance(follow_setpoint(((22.0, T0),), 20.0, junk), tuple)


@pytest.mark.parametrize("trail", [((math.nan, T0),), (("x", T0),), ((22.0, "x"),)])
def test_follow_setpoint_a_trail_with_unusable_numbers_never_raises(trail: Any) -> None:
    got = follow_setpoint(trail, 20.0, T0)
    assert isinstance(got, tuple)
    assert (20.0, T0) in got


def test_highest_setpoint_is_the_highest_of_the_last_thirty_minutes() -> None:
    trail = ((22.0, T0 - 29 * MIN), (19.0, T0 - 100.0), (20.5, T0))
    assert highest_setpoint(trail, T0) == 22.0
    assert highest_setpoint(((22.0, T0 - 31 * MIN), (19.0, T0 - 100.0)), T0) == 19.0
    assert highest_setpoint(((22.0, T0 - 31 * MIN),), T0) is None


def test_highest_setpoint_with_no_setpoint_known_is_none() -> None:
    assert highest_setpoint((), T0) is None


def test_highest_setpoint_counts_a_time_later_than_now_as_now() -> None:
    assert highest_setpoint(((22.0, T0 + 900.0),), T0) == 22.0


@pytest.mark.parametrize(
    "trail",
    [
        ((math.nan, T0), (21.0, T0)),
        ((True, T0), (21.0, T0)),
        (("99", T0), (21.0, T0)),
        ((99.0, math.nan), (21.0, T0)),
        ((99.0, None), (21.0, T0)),
        ((math.inf, T0), (21.0, T0)),
    ],
)
def test_highest_setpoint_leaves_out_an_unusable_entry(trail: Any) -> None:
    assert highest_setpoint(trail, T0) == 21.0


def test_highest_setpoint_of_a_trail_of_unusable_entries_is_none() -> None:
    assert highest_setpoint(((math.nan, math.nan),), T0) is None


@pytest.mark.parametrize("now", [math.nan, math.inf])
def test_highest_setpoint_with_a_clock_that_is_no_finite_number_never_raises(now: Any) -> None:
    got = highest_setpoint(((22.0, T0),), now)
    assert got is None or got == 22.0


# --- never: R32, R34, each reason alone --------------------------------------------------------

NEVER_ALONE = [
    pytest.param(Cause.NOT_OFFERED, {"on": False}, {}, id="option-off-or-vt-older-or-bypass"),
    pytest.param(Cause.NOT_OFFERED, {}, {"fits": False}, id="room-not-one-of-r32"),
    pytest.param(Cause.NO_CONTROL, {"controls": False}, {}, id="control-off-or-blocked"),
    pytest.param(Cause.FAULT, {"fault": True}, {}, id="fault"),
    pytest.param(Cause.STOPPED, {"stopped": True}, {}, id="vts-stopped"),
    pytest.param(Cause.HOT_WATER, {"hot_water": True}, {}, id="hot-water"),
    pytest.param(Cause.CUTOFF, {"cutoff": True}, {}, id="outdoor-cutoff"),
    pytest.param(Cause.BOILER_UNKNOWN, {"run": WaterRun()}, {}, id="none-of-pump-flame-relay"),
    pytest.param(Cause.ROOM_OFF, {}, {"heats": False}, id="not-in-mode-heat"),
    pytest.param(Cause.WINDOW, {}, {"window_open": True}, id="window"),
    pytest.param(Cause.SHED, {}, {"shed": True}, id="shed"),
    pytest.param(Cause.NOT_TRUSTED, {}, {"temperature": None}, id="temperature-not-trusted"),
    pytest.param(Cause.NOT_TRUSTED, {}, {"highest": None}, id="no-setpoint-known"),
    pytest.param(Cause.TOO_WARM, {}, {"temperature": 22.1}, id="too-warm"),
    pytest.param(Cause.OTHERS_HEATED, {"others_ask": True}, {}, id="a-circuit-asks"),
    pytest.param(
        Cause.OTHERS_HEATED,
        {"calling": frozenset({"climate.a", "climate.b"})},
        {},
        id="another-room-calls-without-the-guard",
    ),
]


def test_never_is_none_where_nothing_forbids_it() -> None:
    assert never(house(), room(), (), T0) is None
    # the room itself calling is fine, and so are held rooms calling
    assert never(house(calling=frozenset({"climate.a"})), room(), (), T0) is None
    both = house(calling=frozenset({"climate.a", "climate.b"}))
    assert never(both, room(), ("climate.b",), T0) is None


@pytest.mark.parametrize(("cause", "house_kw", "room_kw"), NEVER_ALONE)
def test_never_names_each_reason_alone(
    cause: Cause, house_kw: dict[str, Any], room_kw: dict[str, Any]
) -> None:
    assert never(house(**house_kw), room(**room_kw), (), T0) is cause


@pytest.mark.parametrize(("cause", "house_kw", "room_kw"), NEVER_ALONE)
def test_a_hold_ends_at_once_by_each_reason_of_never(
    cause: Cause, house_kw: dict[str, Any], room_kw: dict[str, Any]
) -> None:
    assert judge_ended([hold()], house(**house_kw), {"climate.a": room(**room_kw)}) == (
        ("number.va", cause),
    )


@pytest.mark.parametrize(("cause", "house_kw", "room_kw"), NEVER_ALONE)
def test_a_hold_does_not_begin_under_any_reason_of_never(
    cause: Cause, house_kw: dict[str, Any], room_kw: dict[str, Any]
) -> None:
    assert begin(h=house(**house_kw), r=room(**room_kw)) is cause


def test_never_walks_the_whole_order_taking_one_reason_away_at_a_time() -> None:
    h = house(
        on=False,
        controls=False,
        fault=True,
        stopped=True,
        hot_water=True,
        cutoff=True,
        others_ask=True,
        run=WaterRun(),
    )
    r = room(heats=False, window_open=True, shed=True, temperature=None)
    steps: list[tuple[Cause, Callable[[HoldHouse, HoldRoom], tuple[HoldHouse, HoldRoom]]]] = [
        (Cause.NOT_OFFERED, lambda h, r: (replace(h, on=True), r)),
        (Cause.NO_CONTROL, lambda h, r: (replace(h, controls=True), r)),
        (Cause.FAULT, lambda h, r: (replace(h, fault=False), r)),
        (Cause.STOPPED, lambda h, r: (replace(h, stopped=False), r)),
        (Cause.HOT_WATER, lambda h, r: (replace(h, hot_water=False), r)),
        (Cause.CUTOFF, lambda h, r: (replace(h, cutoff=False), r)),
        (Cause.BOILER_UNKNOWN, lambda h, r: (replace(h, run=BURN), r)),
        (Cause.ROOM_OFF, lambda h, r: (h, replace(r, heats=True))),
        (Cause.WINDOW, lambda h, r: (h, replace(r, window_open=False))),
        (Cause.SHED, lambda h, r: (h, replace(r, shed=False))),
        (Cause.NOT_TRUSTED, lambda h, r: (h, replace(r, temperature=23.0, highest=21.0))),
        (Cause.TOO_WARM, lambda h, r: (h, replace(r, temperature=21.0))),
        (Cause.OTHERS_HEATED, lambda h, r: (replace(h, others_ask=False), r)),
    ]
    r = replace(r, fits=True, highest=21.0)
    for cause, fix in steps:
        assert never(h, r, (), T0) is cause
        h, r = fix(h, r)
    assert never(h, r, (), T0) is None


def test_the_room_not_of_r32_is_not_offered_even_where_all_else_is_wrong_too() -> None:
    assert never(house(fault=True), room(fits=False), (), T0) is Cause.NOT_OFFERED


# --- never: the temperature against the highest setpoint of the last 30 minutes -------------------


@pytest.mark.parametrize(
    ("over_k", "cause"),
    [(0.0, None), (0.9, None), (1.0, None), (1.1, Cause.TOO_WARM), (3.0, Cause.TOO_WARM)],
)
def test_too_warm_is_above_the_highest_setpoint_by_more_than_one_kelvin(
    over_k: float, cause: Cause | None
) -> None:
    highest = 20.3
    r = room(temperature=highest + over_k, highest=highest)
    assert never(house(), r, (), T0) is cause


@pytest.mark.parametrize(
    ("age_s", "temperature", "cause"),
    [
        (29 * MIN, 22.9, None),  # the 22 of 29 minutes ago still counts: 0.9 above it
        (29 * MIN, 23.0, None),  # exactly 1.0 above
        (29 * MIN, 23.1, Cause.TOO_WARM),
        (31 * MIN, 20.9, None),  # gone: the highest is the present 20
        (31 * MIN, 21.0, None),
        (31 * MIN, 21.1, Cause.TOO_WARM),
        (0.0, 22.9, None),
        (0.0, 23.1, Cause.TOO_WARM),
    ],
)
def test_the_highest_setpoint_of_thirty_minutes_is_kept_and_then_forgotten(
    age_s: float, temperature: float, cause: Cause | None
) -> None:
    trail = follow_setpoint(follow_setpoint((), 22.0, T0 - age_s), 20.0, T0)
    r = room(temperature=temperature, highest=highest_setpoint(trail, T0))
    assert never(house(), r, (), T0) is cause


# --- never: others heated, with and without the guard ------------------------------------------


def test_another_room_calling_forbids_only_without_the_guard() -> None:
    calling = frozenset({"climate.a", "climate.b"})
    assert never(house(calling=calling), room(), (), T0) is Cause.OTHERS_HEATED
    assert never(house(calling=calling, guard_stop=25.0), room(), (), T0) is None
    assert never(house(calling=calling), room(), ("climate.b",), T0) is None  # held: never calls
    assert never(house(calling=calling), room(), ("climate.c",), T0) is Cause.OTHERS_HEATED
    assert never(house(calling=frozenset({"climate.b"})), room(), (), T0) is Cause.OTHERS_HEATED


@pytest.mark.parametrize("guard_stop", [None, 25.0])
def test_a_circuit_of_other_automation_forbids_with_and_without_the_guard(
    guard_stop: float | None,
) -> None:
    h = house(others_ask=True, guard_stop=guard_stop)
    assert never(h, room(), (), T0) is Cause.OTHERS_HEATED
    assert never(h, room(), ("climate.b",), T0) is Cause.OTHERS_HEATED


# --- may_begin: each reason alone, in order -----------------------------------------------------


def test_a_plain_closing_begins_a_hold() -> None:
    assert begin() is None


BEGIN_ALONE = [
    pytest.param(Cause.NOT_REGULATION, {"regulation": False}, id="cause-not-regulation"),
    pytest.param(Cause.NOT_CLOSING, {"value": 30.0}, id="value-above-the-closed-position"),
    pytest.param(Cause.NOT_CLOSING, {"value": None}, id="no-value"),
    pytest.param(Cause.STILL_CLOSING, {"closing": True}, id="still-closing"),
    pytest.param(Cause.FIRST_WRITING, {"seen_open": False}, id="vts-first-writing"),
    pytest.param(Cause.NO_READING, {"reading": None}, id="cannot-be-read"),
    pytest.param(Cause.OUT_OF_RANGE, {"least": 5.0}, id="under-the-entitys-least"),
    pytest.param(
        Cause.OUT_OF_RANGE,
        {"greatest": 50.0, "shut_at": 55.0, "value": 55.0, "reading": 50.0},
        id="above-the-entitys-greatest",
    ),
    pytest.param(Cause.NEARLY_SHUT, {"reading": 2.0}, id="nearly-shut"),
]


@pytest.mark.parametrize(("cause", "ask_kw"), BEGIN_ALONE)
def test_may_begin_names_each_reason_alone(cause: Cause, ask_kw: dict[str, Any]) -> None:
    assert begin(ask(**ask_kw)) is cause


def test_no_run_is_no_burn_or_a_pump_that_reads_off_now() -> None:
    assert begin(h=house(run=NO_BURN)) is Cause.NO_RUN  # a burn, but not for the rooms
    assert begin(h=house(run=follow_run(BURN, seen(False, flame=False, pump=False), T0))) is (
        Cause.NO_RUN
    )
    assert begin(h=house(run=PUMP_OFF)) is Cause.NO_RUN  # the pump reads off now
    assert begin(h=house(run=follow_run(BURN, seen(True, flame=True, pump=None), T0))) is None


def test_a_hold_begins_once_the_pump_runs_on_after_the_burn() -> None:
    s = Story()
    s.heat(0, 300, flame=True, pump=True)
    s.at(300, False, flame=False, pump=True)
    assert begin(h=house(run=s.run)) is None
    s.at(400, False, flame=False, pump=False)
    assert begin(h=house(run=s.run)) is Cause.NO_RUN


def test_may_begin_is_never_before_every_reason_of_never_is_gone() -> None:
    assert begin(ask(regulation=False), h=house(fault=True)) is Cause.FAULT
    assert begin(ask(regulation=False), r=room(window_open=True)) is Cause.WINDOW
    assert begin(ask(value=50.0), h=house(stopped=True)) is Cause.STOPPED


def test_may_begin_walks_the_whole_order_taking_one_reason_away_at_a_time() -> None:
    a = ask(
        regulation=False,
        value=20.0,
        shut_at=0.0,
        closing=True,
        seen_open=False,
        reading=None,
        greatest=15.0,
    )
    h = house(run=NO_BURN)
    others: Any = 30.0
    steps: list[tuple[Cause, Callable[[ClosingAsked], ClosingAsked]]] = [
        (Cause.NOT_REGULATION, lambda a: replace(a, regulation=True)),
        (Cause.NOT_CLOSING, lambda a: replace(a, shut_at=20.0)),
        (Cause.STILL_CLOSING, lambda a: replace(a, closing=False)),
        (Cause.FIRST_WRITING, lambda a: replace(a, seen_open=True)),
        (Cause.NO_READING, lambda a: replace(a, reading=15.0)),
        (Cause.OUT_OF_RANGE, lambda a: replace(a, greatest=100.0)),
        (Cause.NEARLY_SHUT, lambda a: replace(a, reading=60.0)),
    ]
    for cause, fix in steps:
        assert may_begin(a, h, room(), (), others, T0) is cause
        a = fix(a)
    assert may_begin(a, h, room(), (), others, T0) is Cause.NO_RUN
    h = house(run=BURN)
    assert may_begin(a, h, room(), (), others, T0) is Cause.OTHERS_OPEN
    assert may_begin(a, h, room(), (), 0.0, T0) is None


# --- may_begin: the boundaries of the closing ---------------------------------------------------


@pytest.mark.parametrize(
    ("shut_at", "value", "cause"),
    [
        (0.0, 0.0, None),
        (0.0, 0.1, Cause.NOT_CLOSING),
        (10.0, 10.0, None),  # VT's closed position: max_closing_degree 90
        (10.0, 10.1, Cause.NOT_CLOSING),
        (10.0, 5.0, None),
        (10.0, 60.0, Cause.NOT_CLOSING),  # VT asks to open: no closing
        (10.0, 100.0, Cause.NOT_CLOSING),
    ],
)
def test_only_a_value_at_or_under_vts_closed_position_is_a_closing(
    shut_at: float, value: float, cause: Cause | None
) -> None:
    assert begin(ask(shut_at=shut_at, value=value)) is cause


@pytest.mark.parametrize("junk", JUNK_NUMBERS)
def test_a_value_that_cannot_be_used_is_no_closing_and_is_not_put_off(junk: Any) -> None:
    assert begin(ask(value=junk)) is not None


@pytest.mark.parametrize("junk", JUNK_NUMBERS)
def test_a_closed_position_that_cannot_be_used_counts_zero(junk: Any) -> None:
    """0 is shut whatever VT's closed position is: a value of 0 may be held, any other is no
    closing."""
    assert begin(ask(shut_at=junk, value=0.0)) is None
    assert begin(ask(shut_at=junk, value=5.0)) is Cause.NOT_CLOSING


@pytest.mark.parametrize("junk", JUNK_NUMBERS)
def test_a_reading_that_cannot_be_used_is_no_reading(junk: Any) -> None:
    if junk is None:
        assert begin(ask(reading=junk)) is Cause.NO_READING
    else:
        assert begin(ask(reading=junk)) is not None


@pytest.mark.parametrize(
    ("least", "greatest", "value", "shut_at", "cause"),
    [
        (0.0, 100.0, 0.0, 0.0, None),
        (5.0, 100.0, 5.0, 10.0, None),  # at the least
        (5.0, 100.0, 4.9, 10.0, Cause.OUT_OF_RANGE),
        (5.0, 100.0, 0.0, 10.0, Cause.OUT_OF_RANGE),
        (0.0, 8.0, 8.1, 10.0, Cause.OUT_OF_RANGE),
        (0.0, 8.0, 10.0, 10.0, Cause.OUT_OF_RANGE),
        (None, None, 0.0, 10.0, None),  # not told
        (None, 100.0, 5.0, 10.0, None),
        (5.0, None, 5.0, 10.0, None),
    ],
)
def test_a_closed_value_outside_the_entitys_least_and_greatest_is_not_held(
    least: float | None, greatest: float | None, value: float, shut_at: float, cause: Cause | None
) -> None:
    reading = 60.0 if greatest is None else min(60.0, greatest)  # a reading the entity can have
    got = begin(ask(least=least, greatest=greatest, value=value, shut_at=shut_at, reading=reading))
    assert got is cause


def test_a_reading_the_entity_cannot_have_is_no_reading() -> None:
    """Above the entity's own greatest the reading itself is impossible, not the closed value."""
    assert begin(ask(greatest=15.0, reading=60.0)) is Cause.NO_READING


@pytest.mark.parametrize("junk", JUNK)
def test_a_least_and_greatest_that_cannot_be_used_never_raise(junk: Any) -> None:
    assert begin(ask(least=junk)) in (None, *Cause)
    assert begin(ask(greatest=junk)) in (None, *Cause)
    assert begin(ask(step=junk)) in (None, *Cause)


@pytest.mark.parametrize(
    ("step", "reading", "cause"),
    [
        (1.0, 2.0, Cause.NEARLY_SHUT),  # the closed value plus the tolerance: 2 points
        (1.0, 2.1, None),
        (1.0, 1.0, Cause.NEARLY_SHUT),
        (1.0, 0.0, Cause.NEARLY_SHUT),
        (5.0, 5.0, Cause.NEARLY_SHUT),
        (5.0, 5.1, None),
        (10.0, 10.0, Cause.NEARLY_SHUT),
        (10.0, 10.1, None),
        (None, 2.0, Cause.NEARLY_SHUT),
        (None, 2.1, None),
    ],
)
def test_a_valve_within_the_tolerance_of_its_closed_value_is_not_held(
    step: float | None, reading: float, cause: Cause | None
) -> None:
    assert begin(ask(value=0.0, step=step, greatest=100.0, reading=reading)) is cause


def test_the_tolerance_counts_from_the_closed_value_not_from_zero() -> None:
    assert begin(ask(value=10.0, shut_at=10.0, reading=12.0)) is Cause.NEARLY_SHUT
    assert begin(ask(value=10.0, shut_at=10.0, reading=12.1)) is None


# --- tolerance -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("step", "greatest", "expected"),
    [
        (1, 100, 2.0),
        (5, 100, 5.0),
        (10, 100, 10.0),
        (2, 100, 2.0),
        (3, 100, 3.0),
        (0.5, 100, 2.0),
        (None, 100, 2.0),
        (1, 200, 4.0),  # 2 % of the greatest
        (1, 50, 1.0),
        (0.5, 1, 0.5),  # an entity on a scale of 0 to 1
        (1, None, 2.0),  # the greatest not told: 100
        (5, None, 5.0),
        (None, None, 2.0),
    ],
)
def test_the_tolerance_is_the_larger_of_the_step_and_two_percent_of_the_greatest(
    step: Any, greatest: Any, expected: float
) -> None:
    assert tolerance(step, greatest) == pytest.approx(expected)


@pytest.mark.parametrize("junk", [*JUNK_NUMBERS, [], {}])
def test_an_unusable_step_counts_zero_and_an_unusable_greatest_counts_a_hundred(junk: Any) -> None:
    assert tolerance(junk, 100) == pytest.approx(2.0)
    assert tolerance(junk, None) == pytest.approx(2.0)
    assert tolerance(5, junk) == pytest.approx(5.0)
    assert tolerance(1, junk) == pytest.approx(2.0)
    assert tolerance(junk, junk) == pytest.approx(2.0)


@pytest.mark.parametrize(
    ("step", "greatest", "expected"),
    [
        (1, 10_000, 200.0),  # the largest greatest that counts
        (1, 10_000.1, 2.0),  # above it: as not told
        (1, 1e308, 2.0),
        (5, 1e308, 5.0),
        (1, 100_000, 2.0),
        (150, 100, 2.0),  # a step above the greatest is no step
        (1e308, 100, 2.0),
        (5, 3, 0.06),  # no step; 2 % of a greatest of 3
        (3, 3, 3.0),  # a step equal to the greatest is one
        (1e308, 1e308, 2.0),
    ],
)
def test_the_tolerance_of_a_huge_greatest_or_a_step_above_it(
    step: float, greatest: float, expected: float
) -> None:
    got = tolerance(step, greatest)
    assert math.isfinite(got)
    assert got == pytest.approx(expected)


@pytest.mark.parametrize("greatest", [10_000.1, 1e308, 1e300])
@pytest.mark.parametrize("step", [None, 1, 1e308])
def test_no_open_valve_ever_reads_closed_by_a_huge_greatest_or_step(
    greatest: float, step: float | None
) -> None:
    n = note(closed=0.0, stood_at=50.0)
    for opening in (30.0, 50.0, 100.0, 5.0):
        assert judge(n, opening, step=step, greatest=greatest) is not ValveReads.CLOSED
    assert judge(n, 60.0, step=step, greatest=greatest) is ValveReads.WIDER
    assert begin(ask(value=0.0, step=step, greatest=greatest, reading=50.0)) is None


def test_no_open_valve_reads_closed_by_a_step_above_the_greatest() -> None:
    n = note(closed=0.0, stood_at=50.0)
    assert judge(n, 30.0, step=1e6, greatest=100.0) is ValveReads.OTHER
    assert judge(n, 50.0, step=150.0, greatest=100.0) is ValveReads.OTHER
    assert begin(ask(value=0.0, step=150.0, greatest=100.0, reading=50.0)) is None


# --- may_begin: the others ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("others", "cause"),
    [(0.0, None), (0.1, Cause.OTHERS_OPEN), (5.0, Cause.OTHERS_OPEN), (60.0, Cause.OTHERS_OPEN)],
)
def test_without_the_guard_a_hold_begins_only_with_every_other_valve_shut(
    others: float, cause: Cause | None
) -> None:
    assert begin(others=others) is cause


@pytest.mark.parametrize(
    ("others", "cause"),
    [
        (0.0, None),
        (24.9, None),
        (24.9999999999, Cause.OTHERS_OPEN),  # equal is equal
        (25.0, Cause.OTHERS_OPEN),
        (25.1, Cause.OTHERS_OPEN),
        (100.0, Cause.OTHERS_OPEN),
    ],
)
def test_with_the_guard_a_hold_begins_only_with_the_others_under_y(
    others: float, cause: Cause | None
) -> None:
    assert begin(h=house(guard_stop=25.0), others=others) is cause


@pytest.mark.parametrize("guard_stop", [None, 25.0])
@pytest.mark.parametrize("junk", JUNK)
def test_others_that_cannot_be_counted_mean_others_are_open_so_nothing_is_held(
    guard_stop: float | None, junk: Any
) -> None:
    assert begin(h=house(guard_stop=guard_stop), others=junk) is Cause.OTHERS_OPEN


@pytest.mark.parametrize(
    ("percent", "cause"), [(0.0, None), (4.9, None), (5.0, None), (5.1, Cause.OTHERS_OPEN)]
)
def test_a_valve_at_five_percent_is_shut_for_the_others_and_at_5_1_is_not(
    percent: float, cause: Cause | None
) -> None:
    rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", percent)),
    ]
    others = open_sum(rooms, T0, heating=True, relays_on=None, without={"number.va"})
    assert begin(others=others) is cause


@pytest.mark.parametrize(
    ("second", "cause"), [(12.4, None), (12.5, Cause.OTHERS_OPEN), (12.6, Cause.OTHERS_OPEN)]
)
def test_with_the_guard_the_others_are_summed_and_compared_with_y(
    second: float, cause: Cause | None
) -> None:
    rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 12.5)),
        g_room("climate.c", pct("number.vc", second)),
    ]
    others = open_sum(rooms, T0, heating=True, relays_on=None, without={"number.va"})
    expected = None if 12.5 + second < 25.0 - 1e-9 else Cause.OTHERS_OPEN
    assert expected is cause
    assert begin(h=house(guard_stop=25.0), others=others) is cause


def test_a_valve_already_held_counts_among_the_others_at_its_reading() -> None:
    rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", Opening("number.vb", percent=30.0, held=True)),
    ]
    others = open_sum(rooms, T0, heating=True, relays_on=None, without={"number.va"})
    assert others == pytest.approx(30.0)
    assert begin(others=others, held=("climate.b",)) is Cause.OTHERS_OPEN
    assert begin(h=house(guard_stop=25.0), others=others, held=("climate.b",)) is Cause.OTHERS_OPEN
    assert begin(h=house(guard_stop=50.0), others=others, held=("climate.b",)) is None


def test_two_closings_in_the_same_moment_only_one_is_held() -> None:
    """VT asks for two valves at once, each judged after the other and knowing what VT is about to
    write: the first sees the second still open, the second sees the first shut."""
    rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]

    def others_of(valve: str, told: dict[str, float]) -> float:
        return open_sum(rooms, T0, heating=True, relays_on=None, without={valve}, told=told)

    first = may_begin(ask(valve="number.va"), house(), room(), (), others_of("number.va", {}), T0)
    second = may_begin(
        ask(valve="number.vb"),
        house(),
        room(room_id="climate.b"),
        (),
        others_of("number.vb", {"number.va": 0.0}),
        T0,
    )
    assert first is Cause.OTHERS_OPEN
    assert second is None


def test_two_closings_in_the_same_moment_with_the_guard_only_one_is_held_beside_a_third() -> None:
    rooms = [
        g_room("climate.a", pct("number.va", 20.0)),
        g_room("climate.b", pct("number.vb", 20.0)),
        g_room("climate.c", pct("number.vc", 10.0)),
    ]
    h = house(guard_stop=25.0)

    def others_of(valve: str, told: dict[str, float]) -> float:
        return open_sum(rooms, T0, heating=True, relays_on=None, without={valve}, told=told)

    first = may_begin(ask(valve="number.va"), h, room(), (), others_of("number.va", {}), T0)
    second = may_begin(
        ask(valve="number.vb"),
        h,
        room(room_id="climate.b"),
        (),
        others_of("number.vb", {"number.va": 0.0}),
        T0,
    )
    assert first is Cause.OTHERS_OPEN  # 20 + 10 = 30, at Y or above
    assert second is None  # 10 only


def test_with_the_guard_a_closing_beside_nothing_open_is_held_and_so_is_its_neighbour() -> None:
    """Judged one after the other: a held valve counts at its reading, so with two of 20 under a Y
    of 25 each sees only the other (20): both are held, as the rule counts per valve."""
    rooms = [
        g_room("climate.a", pct("number.va", 20.0)),
        g_room("climate.b", pct("number.vb", 20.0)),
    ]
    h = house(guard_stop=25.0)
    first_others = open_sum(rooms, T0, heating=True, relays_on=None, without={"number.va"})
    assert may_begin(ask(valve="number.va"), h, room(), (), first_others, T0) is None
    second_others = open_sum(rooms, T0, heating=True, relays_on=None, without={"number.vb"})
    assert (
        may_begin(
            ask(valve="number.vb"), h, room(room_id="climate.b"), ("climate.a",), second_others, T0
        )
        is None
    )


# --- ended: each cause, alone -------------------------------------------------------------------


def test_a_hold_goes_on_while_nothing_ends_it() -> None:
    assert judge_ended([hold()]) == ()
    assert judge_ended([]) == ()


def test_a_hold_of_a_room_that_is_gone_ends() -> None:
    assert judge_ended([hold()], rooms={}) == (("number.va", Cause.ROOM_GONE),)
    assert judge_ended([hold()], rooms={"climate.z": room(room_id="climate.z")}) == (
        ("number.va", Cause.ROOM_GONE),
    )


@pytest.mark.parametrize(
    ("after_s", "ends"), [(-61.0, False), (-1.0, False), (0.0, True), (1.0, True), (500.0, True)]
)
def test_a_hold_ends_when_the_announced_time_is_over(after_s: float, ends: bool) -> None:
    until = T0 + 600.0
    got = judge_ended([hold(until=until)], now=until + after_s)
    assert got == ((("number.va", Cause.ANNOUNCED_OVER),) if ends else ())


@pytest.mark.parametrize("junk", [x for x in JUNK if x != 1e308])
def test_a_hold_with_an_announced_time_that_cannot_be_read_ends(junk: Any) -> None:
    got = judge_ended([hold(until=junk)])
    assert [v for v, _ in got] == ["number.va"]


def _stopped_run(stop_s: float = 100.0, **after: Any) -> WaterRun:
    """Heating to ``stop_s``, with the flame on and the pump running on after it."""
    s = Story()
    s.heat(0, stop_s, flame=True, pump=True)
    s.at(stop_s, False, **(after or {"flame": True, "pump": True}))
    return s.run


@pytest.mark.parametrize(
    ("since_stop_s", "cause"),
    [(1199.0, None), (1200.0, Cause.TIME_UP), (1201.0, Cause.TIME_UP), (3600.0, Cause.TIME_UP)],
)
def test_a_hold_ends_twenty_minutes_after_sb_stopped_heating(
    since_stop_s: float, cause: Cause | None
) -> None:
    """19:59 and 20:00, the pump stuck on and the flame on: nothing else ends it."""
    run = _stopped_run(100.0)
    got = judge_ended([hold(until=T0 + 1e9)], house(run=run), now=T0 + 100.0 + since_stop_s)
    assert got == ((("number.va", cause),) if cause else ())


@pytest.mark.parametrize("wait_min", [10, 15])
@pytest.mark.parametrize("since_stop_s", [1199.0, 1200.0])
def test_the_hold_announced_with_the_wait_ends_no_later_than_twenty_minutes_after_the_stop(
    wait_min: int, since_stop_s: float
) -> None:
    """A hold begun at the start of the wait W, SB stopping at its end: announced = W + 20 + 2
    minutes, the hold's own end 2 minutes before that: the same moment as the 20 minutes."""
    s = Story()
    held_at = 0.0
    s.heat(0, wait_min * 60.0, flame=True, pump=True)
    s.at(wait_min * 60.0, False, flame=True, pump=True)
    start_run = follow_run(WaterRun(), seen(True, flame=True, pump=True), T0)
    until = T0 + held_at + announced_s(start_run, T0, wait_min * 60.0) - CLOSE_S
    now = T0 + wait_min * 60.0 + since_stop_s
    got = judge_ended([hold(until=until, held_at=T0)], house(run=s.run), now=now)
    if since_stop_s < 1200.0:
        assert got == ()
    else:
        assert got
        assert got[0][1] in (Cause.TIME_UP, Cause.ANNOUNCED_OVER)


@pytest.mark.parametrize(
    ("off_for_s", "cause"), [(59.0, None), (60.0, Cause.PUMP_STOPPED), (61.0, Cause.PUMP_STOPPED)]
)
def test_a_hold_ends_when_sb_heats_no_more_and_the_pump_has_read_off_for_a_minute(
    off_for_s: float, cause: Cause | None
) -> None:
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    s.at(100, False, flame=False, pump=True)
    s.at(200, False, flame=False, pump=False)
    s.at(200 + off_for_s, False, flame=False, pump=False)
    got = judge_ended([hold()], house(run=s.run), now=T0 + 200 + off_for_s)
    assert got == ((("number.va", cause),) if cause else ())


@pytest.mark.parametrize(
    ("after_s", "cause"),
    [(299.0, None), (300.0, Cause.PUMP_STOPPED), (301.0, Cause.PUMP_STOPPED)],
)
def test_without_a_pump_signal_the_hold_ends_five_minutes_after_the_burner_is_out(
    after_s: float, cause: Cause | None
) -> None:
    s = Story()
    s.heat(0, 100, flame=True)
    s.at(100, False, flame=False)
    s.at(100 + after_s, False, flame=False)
    got = judge_ended([hold()], house(run=s.run), now=T0 + 100 + after_s)
    assert got == ((("number.va", cause),) if cause else ())


def test_a_hold_never_ends_by_the_pump_while_sb_heats() -> None:
    s = Story()
    s.heat(0, 400, flame=True, pump=False)
    assert judge_ended([hold()], house(run=s.run), now=T0 + 400) == ()
    assert judge_ended([hold()], house(run=replace(s.run, burned=False)), now=T0 + 400) == (
        ("number.va", Cause.PUMP_STOPPED),
    )


def test_a_hold_ends_by_hot_water_and_a_run_that_is_over() -> None:
    assert judge_ended([hold()], house(hot_water=True)) == (("number.va", Cause.HOT_WATER),)
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    s.at(100, True, flame=True, pump=True, hot_water=True)
    assert judge_ended([hold()], house(run=s.run, hot_water=False), now=T0 + 100) == (
        ("number.va", Cause.PUMP_STOPPED),
    )


@pytest.mark.parametrize(
    ("other", "ends"), [(0.0, False), (4.9, False), (5.0, False), (5.1, True), (60.0, True)]
)
def test_without_the_guard_a_hold_ends_as_soon_as_any_other_valve_is_open(
    other: float, ends: bool
) -> None:
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", other)),
    ]
    got = judge_ended([hold()], guard_rooms=guard_rooms)
    assert got == ((("number.va", Cause.OTHERS_OPEN),) if ends else ())


@pytest.mark.parametrize(
    ("other", "ends"), [(0.0, False), (24.9, False), (25.0, True), (25.1, True), (100.0, True)]
)
def test_with_the_guard_a_hold_ends_when_the_others_reach_y(other: float, ends: bool) -> None:
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", other)),
    ]
    got = judge_ended([hold()], house(guard_stop=25.0), guard_rooms=guard_rooms)
    assert got == ((("number.va", Cause.OTHERS_OPEN),) if ends else ())


def test_the_valve_of_the_hold_itself_never_counts_among_the_others() -> None:
    guard_rooms = [g_room("climate.a", pct("number.va", 100.0))]
    assert judge_ended([hold()], guard_rooms=guard_rooms) == ()
    assert judge_ended([hold()], house(guard_stop=25.0), guard_rooms=guard_rooms) == ()


def test_ended_counts_the_relays_of_other_rooms_by_their_times() -> None:
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", Opening("switch.rb", relay=True, on=True)),
    ]
    h = house(guard_stop=25.0)
    on_long = [("switch.rb", T0 - 600.0)]
    on_now = [("switch.rb", T0 - 10.0)]
    assert judge_ended(
        [hold()], h, guard_rooms=guard_rooms, relays_on=on_long, opening_s=180.0
    ) == (("number.va", Cause.OTHERS_OPEN),)
    assert (
        judge_ended([hold()], h, guard_rooms=guard_rooms, relays_on=on_now, opening_s=180.0) == ()
    )
    # the guard's times not kept (None): a relay that is on counts in full
    assert judge_ended([hold()], h, guard_rooms=guard_rooms, relays_on=None, opening_s=180.0) == (
        ("number.va", Cause.OTHERS_OPEN),
    )


def test_ended_counts_what_vt_is_about_to_write_as_the_lower_of_it_and_the_reading() -> None:
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 30.0)),
    ]
    h = house(guard_stop=25.0)
    assert judge_ended([hold()], h, guard_rooms=guard_rooms) == (("number.va", Cause.OTHERS_OPEN),)
    assert judge_ended([hold()], h, guard_rooms=guard_rooms, told={"number.vb": 10.0}) == ()


# --- ended: the order of the reasons, several holds -----------------------------------------------


def test_ended_walks_the_whole_order_taking_one_reason_away_at_a_time() -> None:
    """never, then the announced time, then 20 minutes, then the pump, then the others."""
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    s.at(100, False, flame=False, pump=False)
    run_over_now = s.run  # SB stopped, the pump off for long
    stuck_run = _stopped_run(100.0)  # a run that is not over
    guard_open = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]
    guard_shut = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 0.0)),
    ]
    now = T0 + 100.0 + 5000.0

    def cause(h: HoldHouse, until: float, guard_rooms: Sequence[GuardRoom], r: HoldRoom) -> Cause:
        got = judge_ended([hold(until=until)], h, {"climate.a": r}, guard_rooms, now=now)
        return got[0][1]

    # all five present; a window (never) first
    assert cause(house(run=run_over_now), T0, guard_open, room(window_open=True)) is Cause.WINDOW
    assert cause(house(run=run_over_now), T0, guard_open, room()) is Cause.ANNOUNCED_OVER
    assert cause(house(run=run_over_now), now + 1, guard_open, room()) is Cause.TIME_UP
    # the run not over, the 20 minutes long past, the pump stuck on: time is up
    assert cause(house(run=stuck_run), now + 1, guard_open, room()) is Cause.TIME_UP
    # 20 minutes not yet up, the pump over, others open: the pump first
    soon = T0 + 100.0 + 600.0
    s2 = Story()
    s2.heat(0, 100, flame=True, pump=True)
    s2.at(100, False, flame=False, pump=False)
    assert (
        judge_ended(
            [hold(until=T0 + 1e9)], house(run=s2.run), {"climate.a": room()}, guard_open, now=soon
        )[0][1]
        is Cause.PUMP_STOPPED
    )
    assert (
        judge_ended(
            [hold(until=T0 + 1e9)],
            house(run=stuck_run),
            {"climate.a": room()},
            guard_open,
            now=soon,
        )[0][1]
        is Cause.OTHERS_OPEN
    )
    assert (
        judge_ended(
            [hold(until=T0 + 1e9)],
            house(run=stuck_run),
            {"climate.a": room()},
            guard_shut,
            now=soon,
        )
        == ()
    )


def _two_holds(
    h: HoldHouse,
    *,
    a_held_at: float,
    b_held_at: float,
    a_until: float = T0 + 1e6,
    b_until: float = T0 + 1e6,
    other: float | None = None,
    reverse: bool = False,
) -> tuple[tuple[str, Cause], ...]:
    rooms = {"climate.a": room(), "climate.b": room(room_id="climate.b")}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]
    if other is not None:
        guard_rooms.append(g_room("climate.c", pct("number.vc", other)))
    holds = [
        hold("number.va", "climate.a", held_at=a_held_at, until=a_until),
        hold("number.vb", "climate.b", held_at=b_held_at, until=b_until),
    ]
    if reverse:
        holds.reverse()
    return ended(holds, h, rooms, guard_rooms, T0)


@pytest.mark.parametrize("reverse", [False, True])
def test_of_two_held_valves_without_the_guard_only_the_oldest_is_released(reverse: bool) -> None:
    got = _two_holds(house(), a_held_at=T0 - 200.0, b_held_at=T0 - 100.0, reverse=reverse)
    assert got == (("number.va", Cause.OTHERS_OPEN),)
    got = _two_holds(house(), a_held_at=T0 - 100.0, b_held_at=T0 - 200.0, reverse=reverse)
    assert got == (("number.vb", Cause.OTHERS_OPEN),)


@pytest.mark.parametrize("reverse", [False, True])
def test_of_two_held_valves_of_the_same_age_the_lower_id_is_judged_first(reverse: bool) -> None:
    got = _two_holds(house(), a_held_at=T0 - 100.0, b_held_at=T0 - 100.0, reverse=reverse)
    assert got == (("number.va", Cause.OTHERS_OPEN),)


def test_two_held_valves_and_a_third_opening_only_as_many_are_released_as_the_rest_allows() -> None:
    h = house(guard_stop=25.0)
    # each of the two held valves reads 40; with Y 25 each alone is over Y for the other
    assert _two_holds(h, a_held_at=T0 - 200.0, b_held_at=T0 - 100.0) == (
        ("number.va", Cause.OTHERS_OPEN),
    )
    # the oldest goes first, and the younger one has only the third valve left
    got = _two_holds(h, a_held_at=T0 - 200.0, b_held_at=T0 - 100.0, other=10.0)
    assert got == (("number.va", Cause.OTHERS_OPEN),)
    # a third valve open enough by itself releases both
    got = _two_holds(h, a_held_at=T0 - 200.0, b_held_at=T0 - 100.0, other=30.0)
    assert got == (("number.va", Cause.OTHERS_OPEN), ("number.vb", Cause.OTHERS_OPEN))


def test_two_held_valves_at_twenty_with_a_sixth_valve_open_at_six_release_one() -> None:
    h = house(guard_stop=25.0)
    rooms = {"climate.a": room(), "climate.b": room(room_id="climate.b")}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 20.0)),
        g_room("climate.b", pct("number.vb", 20.0)),
        g_room("climate.c", pct("number.vc", 6.0)),
    ]
    holds = [
        hold("number.va", "climate.a", held_at=T0 - 200.0),
        hold("number.vb", "climate.b", held_at=T0 - 100.0),
    ]
    assert ended(holds, h, rooms, guard_rooms, T0) == (("number.va", Cause.OTHERS_OPEN),)
    # without the third valve both stay: each sees only the other, 20, under Y
    assert ended(holds, h, rooms, guard_rooms[:2], T0) == ()


def test_a_hold_that_ended_before_in_the_same_call_counts_as_shut_for_the_next() -> None:
    """A ends by its announced time; B then sees A shut and stays (without the guard)."""
    assert _two_holds(house(), a_held_at=T0 - 200.0, b_held_at=T0 - 100.0, a_until=T0) == (
        ("number.va", Cause.ANNOUNCED_OVER),
    )
    # the same A not over: B would have been ended by A's open valve only if A came first
    got = _two_holds(house(), a_held_at=T0 - 100.0, b_held_at=T0 - 200.0)
    assert got == (("number.vb", Cause.OTHERS_OPEN),)


def test_both_holds_end_by_their_own_reasons_and_each_is_named() -> None:
    rooms = {"climate.a": room(window_open=True), "climate.b": room(room_id="climate.b")}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]
    holds = [
        hold("number.va", "climate.a", held_at=T0 - 200.0),
        hold("number.vb", "climate.b", held_at=T0 - 100.0, until=T0),
    ]
    got = ended(holds, house(), rooms, guard_rooms, T0)
    assert sorted(got) == [("number.va", Cause.WINDOW), ("number.vb", Cause.ANNOUNCED_OVER)]


def test_each_holds_own_reasons_are_settled_before_the_others_are_judged() -> None:
    """The younger hold ends by its window; the older then sees it shut and stays, so the two
    never leave each other shut (without the guard, one valve open is enough to end a hold)."""
    rooms = {"climate.a": room(), "climate.b": room(room_id="climate.b", window_open=True)}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]
    holds = [
        hold("number.va", "climate.a", held_at=T0 - 200.0),
        hold("number.vb", "climate.b", held_at=T0 - 100.0),
    ]
    assert ended(holds, house(), rooms, guard_rooms, T0) == (("number.vb", Cause.WINDOW),)
    assert ended(list(reversed(holds)), house(), rooms, guard_rooms, T0) == (
        ("number.vb", Cause.WINDOW),
    )
    # with the guard too: the older one's others are the younger (now shut) and a third at 10
    guard_rooms.append(g_room("climate.c", pct("number.vc", 10.0)))
    assert ended(holds, house(guard_stop=25.0), rooms, guard_rooms, T0) == (
        ("number.vb", Cause.WINDOW),
    )
    # the same two holds, each over by its own reason: both go
    both = {
        "climate.a": room(window_open=True),
        "climate.b": room(room_id="climate.b", window_open=True),
    }
    assert sorted(ended(holds, house(), both, guard_rooms, T0)) == [
        ("number.va", Cause.WINDOW),
        ("number.vb", Cause.WINDOW),
    ]


def test_ended_leaves_the_held_valves_out_of_told_itself() -> None:
    """What VT is about to write for a valve SB holds is the hold's own: it is not counted lower."""
    rooms = {"climate.a": room(), "climate.b": room(room_id="climate.b")}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 40.0)),
    ]
    holds = [
        hold("number.va", "climate.a", held_at=T0 - 200.0),
        hold("number.vb", "climate.b", held_at=T0 - 100.0),
    ]
    told = {"number.vb": 0.0, "number.va": 0.0}
    assert ended(holds, house(), rooms, guard_rooms, T0, told=told) == (
        ("number.va", Cause.OTHERS_OPEN),
    )
    # a valve that is not held is counted by what VT told
    third = [guard_rooms[0], g_room("climate.c", pct("number.vc", 40.0))]
    assert ended(holds[:1], house(), rooms, third, T0, told={"number.vc": 0.0}) == ()
    assert ended(holds[:1], house(), rooms, third, T0, told={"number.vc": 60.0}) == (
        ("number.va", Cause.OTHERS_OPEN),
    )


def test_ended_counts_the_relays_by_the_guards_own_clock_where_it_is_told() -> None:
    """``guard_now`` is the wall clock ``relays_on`` is kept by; ``now`` the running one."""
    guard_now = T0 + 5e6
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", Opening("switch.rb", relay=True, on=True)),
    ]
    h = house(guard_stop=25.0)
    on_long = [("switch.rb", guard_now - 600.0)]
    on_now = [("switch.rb", guard_now - 10.0)]
    args = {"opening_s": 180.0, "guard_now": guard_now}
    assert judge_ended([hold()], h, guard_rooms=guard_rooms, relays_on=on_long, **args) == (
        ("number.va", Cause.OTHERS_OPEN),
    )
    assert judge_ended([hold()], h, guard_rooms=guard_rooms, relays_on=on_now, **args) == ()


def test_no_hold_begins_twenty_minutes_after_heating_ended_with_the_pump_stuck_on() -> None:
    s = Story()
    s.heat(0, 100, flame=True, pump=True)
    s.at(100, False, flame=False, pump=True)
    s.at(100 + 1199, False, flame=False, pump=True)
    assert begin(h=house(run=s.run), now=T0 + 100 + 1199) is None
    s.at(100 + 1200, False, flame=False, pump=True)
    assert begin(h=house(run=s.run), now=T0 + 100 + 1200) is Cause.NO_RUN
    s.at(100 + 3600, False, flame=True, pump=True)
    assert begin(h=house(run=s.run), now=T0 + 100 + 3600) is Cause.NO_RUN


def test_another_room_calling_ends_a_hold_without_the_guard_and_a_held_one_does_not() -> None:
    calling = frozenset({"climate.a", "climate.b"})
    assert judge_ended([hold()], house(calling=calling)) == (("number.va", Cause.OTHERS_HEATED),)
    assert judge_ended([hold()], house(calling=calling, guard_stop=25.0)) == ()
    rooms = {"climate.a": room(), "climate.b": room(room_id="climate.b")}
    guard_rooms = [
        g_room("climate.a", pct("number.va", 0.0)),
        g_room("climate.b", pct("number.vb", 0.0)),
    ]
    holds = [hold("number.va", "climate.a"), hold("number.vb", "climate.b")]
    assert ended(holds, house(calling=calling), rooms, guard_rooms, T0) == ()


# --- ended: whole stories, clock by clock -------------------------------------------------------


def _hold_story(
    signals: Callable[[float], tuple[bool, dict[str, Any]]],
    *,
    before_stop_s: float = 600.0,
    held_from: float = 100.0,
    until_t: float = 6000.0,
) -> tuple[float, Cause] | None:
    """A hold begun at ``held_from`` with the time the settings announce; the run followed a
    second at a time by ``signals(t)`` = (heating, the rest); the moment and cause it ends."""
    s = Story()
    t = 0.0
    h: Hold | None = None
    while t <= until_t:
        heating, rest = signals(t)
        s.at(t, heating, **rest)
        if t == held_from:
            until = T0 + t + announced_s(s.run, T0 + t, before_stop_s) - CLOSE_S
            h = hold(held_at=T0 + t, until=until)
        if h is not None:
            got = judge_ended([h], house(run=s.run), now=T0 + t)
            if got:
                return t, got[0][1]
        t += 1.0
    return None


def test_story_sb_heats_on_the_hold_ends_at_the_announced_time() -> None:
    got = _hold_story(lambda t: (True, {"flame": True, "pump": True}), before_stop_s=600.0)
    assert got == (100.0 + 600.0 + 1200.0, Cause.ANNOUNCED_OVER)  # announced less the closing


def test_story_the_pump_runs_on_and_stops() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        if t < 300:
            return True, {"flame": True, "pump": True}
        return False, {"flame": False, "pump": t < 500}

    assert _hold_story(signals) == (560.0, Cause.PUMP_STOPPED)


def test_story_a_pump_stuck_on_the_hold_ends_twenty_minutes_after_the_stop() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        return t < 300, {"flame": t < 300, "pump": True}

    assert _hold_story(signals) == (300.0 + 1200.0, Cause.TIME_UP)


def test_story_no_pump_signal_the_boiler_rested_ten_minutes_before_sbs_stop() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        return t < 700, {"flame": t < 100}

    assert _hold_story(signals, held_from=50.0) == (700.0 + 300.0, Cause.PUMP_STOPPED)


def test_story_the_relay_path_ends_five_minutes_after_the_relay_goes_off() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        return t < 400, {"relay": t < 400}

    assert _hold_story(signals) == (400.0 + 300.0, Cause.PUMP_STOPPED)


def test_story_hot_water_in_the_middle_ends_the_hold_at_once() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        return True, {"flame": True, "pump": True, "hot_water": 200 <= t < 260}

    got = _hold_story(signals)
    assert got is not None
    assert got[0] == 200.0


def test_story_a_pump_stuck_off_ends_the_hold_soon_after_sbs_stop() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        return t < 300, {"flame": t < 300, "pump": False}

    got = _hold_story(signals)
    assert got is not None
    assert got[1] is Cause.PUMP_STOPPED
    assert got[0] <= 360.0 + 1


def test_story_a_blinking_pump_ends_the_hold_only_when_it_stays_off() -> None:
    def signals(t: float) -> tuple[bool, dict[str, Any]]:
        if t < 300:
            return True, {"flame": True, "pump": True}
        return False, {"flame": False, "pump": (t - 300) % 60 >= 40 if t < 1000 else False}

    # the last time the pump reads on is 959; off from 960, a minute later it is over
    assert _hold_story(signals) == (960.0 + 60.0, Cause.PUMP_STOPPED)


# --- the note: note_to_dict and notes_from -------------------------------------------------------

NOTE_KEYS = {"room_id", "valve", "closed", "stood_at", "closing_entity"}


def _dict(**kw: Any) -> dict[str, Any]:
    raw = note_to_dict(note(closing_entity="number.vc"))
    raw.update(kw)
    return raw


def test_the_note_is_kept_as_a_dict_of_its_fields() -> None:
    raw = note_to_dict(note(closed=10.0, stood_at=55.0, closing_entity="number.vc"))
    assert set(raw) == NOTE_KEYS
    assert raw["room_id"] == "climate.a"
    assert raw["valve"] == "number.va"
    assert raw["closed"] == 10.0
    assert raw["stood_at"] == 55.0
    assert raw["closing_entity"] == "number.vc"


@pytest.mark.parametrize(
    "n",
    [
        note(),
        note(closing_entity="number.vc"),
        note(closed=10.0, stood_at=10.5),
        note(closed=0.0, stood_at=100.0),
        note(closed=0.0, stood_at=0.0001),
    ],
)
def test_a_note_survives_the_round_trip(n: HoldNote) -> None:
    assert notes_from([note_to_dict(n)]) == (n,)


def test_several_notes_round_trip() -> None:
    notes = [
        note(valve=f"number.v{i}", room_id=f"climate.r{i}", stood_at=30.0 + i) for i in range(4)
    ]
    got = notes_from([note_to_dict(n) for n in notes])
    assert sorted(got, key=lambda n: n.valve) == notes


@pytest.mark.parametrize("raw", [None, "x", "", 5, 5.5, True, {}, {"valve": "number.va"}, object()])
def test_a_store_that_is_no_list_holds_no_note(raw: Any) -> None:
    assert notes_from(raw) == ()


def test_an_empty_list_holds_no_note() -> None:
    assert notes_from([]) == ()


@pytest.mark.parametrize("item", [None, 5, "x", [], ["a"], (), True, math.nan, object()])
def test_an_item_that_is_no_dict_is_left_out_and_the_others_stay(item: Any) -> None:
    good = note(valve="number.vb", room_id="climate.b")
    assert notes_from([item, note_to_dict(good), item]) == (good,)


@pytest.mark.parametrize("key", sorted(NOTE_KEYS - {"closing_entity"}))
def test_a_note_with_a_field_missing_is_left_out(key: str) -> None:
    raw = _dict()
    del raw[key]
    assert notes_from([raw]) == ()


@pytest.mark.parametrize(
    "junk", [None, True, False, "5", "", "abc", math.nan, math.inf, -math.inf, 10**400, [], {}]
)
@pytest.mark.parametrize("key", ["closed", "stood_at"])
def test_a_number_that_is_no_finite_number_leaves_the_note_out(key: str, junk: Any) -> None:
    assert notes_from([_dict(**{key: junk})]) == ()


@pytest.mark.parametrize(
    ("closed", "stood_at", "kept"),
    [
        (0.0, 35.0, True),
        (0, 35, True),  # whole numbers are numbers
        (34.9, 35.0, True),
        (35.0, 35.0, False),  # closed must be under where it stood
        (35.1, 35.0, False),
        (40.0, 35.0, False),  # swapped
        (-0.1, 35.0, False),
        (-5.0, 35.0, False),
        (0.0, -1.0, False),
        (0.0, 0.0, False),
        (-3.0, -1.0, False),
    ],
)
def test_the_closed_value_must_be_under_the_opening_and_neither_negative(
    closed: Any, stood_at: Any, kept: bool
) -> None:
    got = notes_from([_dict(closed=closed, stood_at=stood_at)])
    assert (len(got) == 1) is kept


@pytest.mark.parametrize("junk", [None, 5, True, "", "nodot", "two.dots.here", [], {}])
@pytest.mark.parametrize("key", ["room_id", "valve"])
def test_an_id_that_is_not_a_text_with_one_dot_leaves_the_note_out(key: str, junk: Any) -> None:
    assert notes_from([_dict(**{key: junk})]) == ()


@pytest.mark.parametrize("junk", [5, True, "", "nodot", "two.dots.here", [], {}, math.nan])
def test_a_closing_entity_that_cannot_be_used_is_never_kept_as_it_is(junk: Any) -> None:
    """Left out, or kept without it: never with the unusable text as the entity to write."""
    got = notes_from([_dict(closing_entity=junk)])
    assert all(n.closing_entity is None for n in got)


def test_a_valve_twice_keeps_the_last_note() -> None:
    first = note(closed=0.0, stood_at=30.0)
    last = note(closed=5.0, stood_at=50.0, closing_entity="number.vc")
    assert notes_from([note_to_dict(first), note_to_dict(last)]) == (last,)
    assert notes_from([note_to_dict(last), note_to_dict(first)]) == (first,)


def test_a_note_twice_the_same_is_one() -> None:
    raw = note_to_dict(note())
    assert notes_from([raw, dict(raw), dict(raw)]) == (note(),)


def test_a_valve_named_by_two_rooms_is_one_note_and_the_other_valves_stay() -> None:
    a = note(room_id="climate.a")
    b = note(room_id="climate.b")
    other = note(valve="number.vz", room_id="climate.z")
    got = notes_from([note_to_dict(a), note_to_dict(other), note_to_dict(b)])
    assert sorted(n.valve for n in got) == ["number.va", "number.vz"]
    assert [n.room_id for n in got if n.valve == "number.va"] == ["climate.b"]


def test_a_broken_note_among_good_ones_leaves_only_itself_out() -> None:
    goods = [note(valve=f"number.v{i}", room_id=f"climate.r{i}") for i in range(3)]
    raws = [note_to_dict(g) for g in goods]
    raws.insert(1, _dict(valve="number.vx", closed=math.nan))
    raws.insert(0, {"x": 1})
    assert sorted(notes_from(raws), key=lambda n: n.valve) == goods


def test_notes_from_a_huge_list_of_nonsense_never_raises() -> None:
    assert notes_from([None] * 1000 + [{}] * 1000) == ()


def test_the_dict_of_a_note_holds_only_plain_values() -> None:
    raw = note_to_dict(note(closing_entity="number.vc"))
    assert all(v is None or isinstance(v, str | int | float) for v in raw.values())


# --- judge: what the valve reads -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("opening", "expected"),
    [
        (0.0, ValveReads.CLOSED),
        (1.0, ValveReads.CLOSED),
        (2.0, ValveReads.CLOSED),  # the closed value plus 2 points
        (2.1, ValveReads.OTHER),
        (20.0, ValveReads.OTHER),  # noted at 35: read as 20, the note stays
        (34.0, ValveReads.OTHER),  # read as 34: the note stays
        (35.0, ValveReads.OTHER),
        (37.0, ValveReads.OTHER),  # not wider than the tolerance
        (37.1, ValveReads.WIDER),
        (60.0, ValveReads.WIDER),  # read as 60: somebody opened it, the note goes
        (100.0, ValveReads.WIDER),
    ],
)
def test_judge_reads_closed_wider_or_other_against_the_note(
    opening: float, expected: ValveReads
) -> None:
    assert judge(note(closed=0.0, stood_at=35.0), opening) is expected


@pytest.mark.parametrize(
    ("step", "opening", "expected"),
    [
        (1, 1.0, ValveReads.CLOSED),
        (1, 2.0, ValveReads.CLOSED),
        (1, 3.0, ValveReads.OTHER),
        (5, 3.0, ValveReads.CLOSED),
        (5, 5.0, ValveReads.CLOSED),
        (5, 5.1, ValveReads.OTHER),
        (10, 3.0, ValveReads.CLOSED),
        (10, 10.0, ValveReads.CLOSED),
        (10, 10.1, ValveReads.OTHER),
    ],
)
def test_judge_the_closed_value_plus_one_two_and_three_points_by_the_entitys_step(
    step: int, opening: float, expected: ValveReads
) -> None:
    assert judge(note(closed=0.0, stood_at=50.0), opening, step=step) is expected


def test_judge_the_tolerance_grows_with_the_greatest_and_the_wider_side_follows_it() -> None:
    n = note(closed=0.0, stood_at=35.0)
    assert judge(n, 4.0, greatest=200) is ValveReads.CLOSED
    assert judge(n, 4.1, greatest=200) is ValveReads.OTHER
    assert judge(n, 39.0, greatest=200) is ValveReads.OTHER
    assert judge(n, 39.1, greatest=200) is ValveReads.WIDER
    assert judge(n, 40.0, step=5) is ValveReads.OTHER
    assert judge(n, 40.1, step=5) is ValveReads.WIDER
    assert judge(n, 40.1, step=5.0) is ValveReads.WIDER


def test_judge_counts_from_the_noted_closed_value() -> None:
    n = note(closed=10.0, stood_at=50.0)
    assert judge(n, 10.0) is ValveReads.CLOSED
    assert judge(n, 12.0) is ValveReads.CLOSED
    assert judge(n, 12.1) is ValveReads.OTHER
    assert judge(n, 5.0) is ValveReads.CLOSED  # a little lower is closed too
    assert judge(n, 52.1) is ValveReads.WIDER


@pytest.mark.parametrize("junk", [*JUNK_NUMBERS, [], {}])
def test_judge_an_opening_that_cannot_be_read_is_other_and_keeps_the_note(junk: Any) -> None:
    assert judge(note(), junk) is ValveReads.OTHER
    assert judge(note(closing_entity="number.vc"), junk, 100.0) is ValveReads.OTHER


CLOSED_10 = note(closed=10.0, stood_at=50.0, closing_entity="number.vc")


@pytest.mark.parametrize(
    ("closing", "expected"),
    [
        (90.0, ValveReads.CLOSED),  # 100 minus the closed value
        (100.0, ValveReads.CLOSED),
        (88.0, ValveReads.CLOSED),  # less the tolerance
        (87.9, ValveReads.OTHER),
        (50.0, ValveReads.OTHER),  # the closing entity did not follow
        (0.0, ValveReads.OTHER),
    ],
)
def test_judge_with_a_closing_entity_both_must_read_closed(
    closing: float, expected: ValveReads
) -> None:
    assert judge(CLOSED_10, 10.0, closing) is expected


def test_judge_a_closing_entity_that_follows_does_not_make_an_open_valve_closed() -> None:
    assert judge(CLOSED_10, 30.0, 90.0) is ValveReads.OTHER
    assert judge(CLOSED_10, 60.0, 90.0) is ValveReads.WIDER


def test_judge_a_note_without_a_closing_entity_ignores_what_it_is_given() -> None:
    plain = note(closed=10.0, stood_at=50.0, closing_entity=None)
    assert judge(plain, 10.0, 0.0) is ValveReads.CLOSED
    assert judge(plain, 10.0, "junk") is ValveReads.CLOSED
    assert judge(plain, 10.0) is ValveReads.CLOSED


@pytest.mark.parametrize("junk", [None, True, "x", "", math.nan, math.inf, []])
def test_judge_a_closing_entity_that_reads_no_number_is_not_asked(junk: Any) -> None:
    """By the contract: "where the note has a closing entity and it reads a number"."""
    assert judge(CLOSED_10, 10.0, junk) is ValveReads.CLOSED
    assert judge(CLOSED_10, 60.0, junk) is ValveReads.WIDER
    assert judge(CLOSED_10, 30.0, junk) is ValveReads.OTHER


@pytest.mark.parametrize("junk", JUNK_NUMBERS)
def test_judge_a_step_or_greatest_that_cannot_be_used_never_raises_and_keeps_the_standard(
    junk: Any,
) -> None:
    assert judge(note(), 2.0, step=junk, greatest=junk) is ValveReads.CLOSED
    assert judge(note(), 30.0, step=junk, greatest=junk) is ValveReads.OTHER


# --- Closing: the writings -----------------------------------------------------------------------


def fresh() -> Closing:
    return Closing(note=note())


def writings(*moments: float) -> Closing:
    """A closing written at each of the moments (seconds after T0), as control calls ``written``."""
    c = fresh()
    for m in moments:
        c = written(c, T0 + m)
    return c


def test_a_new_closing_is_due_at_once_and_a_written_one_is_recorded() -> None:
    assert write_due(fresh(), T0) is True
    assert write_due(fresh(), T0 - 1e6) is True
    c = written(fresh(), T0)
    assert c.first_at == T0
    assert c.last_at == T0
    assert c.writes == 1
    assert c.note == note()
    c = written(c, T0 + 60.0)
    assert c.first_at == T0  # the first stays the first
    assert c.last_at == T0 + 60.0
    assert c.writes == 2


def test_written_keeps_the_cause_and_never_touches_the_note() -> None:
    c = written(Closing(note=note(), cause=Cause.WINDOW), T0)
    assert c.cause is Cause.WINDOW
    assert c.note == note()


@pytest.mark.parametrize(
    ("at", "due"),
    [
        (0.0, False),
        (59.0, False),
        (60.0, True),  # 1 minute
        (61.0, True),
    ],
)
def test_after_the_first_writing_the_next_is_due_at_one_minute(at: float, due: bool) -> None:
    assert write_due(writings(0.0), T0 + at) is due


@pytest.mark.parametrize(
    ("done", "at", "due"),
    [
        ((0.0, 60.0), 119.0, False),
        ((0.0, 60.0), 120.0, True),  # 2 minutes
        ((0.0, 60.0, 120.0), 299.0, False),
        ((0.0, 60.0, 120.0), 300.0, True),  # 5 minutes
        ((0.0, 60.0, 120.0, 300.0), 599.0, False),
        ((0.0, 60.0, 120.0, 300.0), 600.0, True),  # 10 minutes
        ((0.0, 60.0, 120.0, 300.0, 600.0), 601.0, False),
        ((0.0, 60.0, 120.0, 300.0, 600.0), 1799.0, False),
    ],
)
def test_the_repeats_come_after_1_2_5_and_10_minutes_from_the_first_writing(
    done: tuple[float, ...], at: float, due: bool
) -> None:
    assert write_due(writings(*done), T0 + at) is due


def test_after_the_tenth_minute_a_writing_is_due_every_thirty_minutes() -> None:
    c = writings(0.0, 60.0, 120.0, 300.0, 600.0)
    # "every 30 minutes": the contract does not say from the first writing or from the last; both
    # readings are due by 40 minutes and neither is due a moment after a writing
    assert write_due(c, T0 + 2400.0) is True
    c = written(c, T0 + 2400.0)
    assert write_due(c, T0 + 2401.0) is False
    assert write_due(c, T0 + 2400.0 + 1800.0) is True


def test_a_writing_late_after_a_gap_is_one_and_not_several() -> None:
    c = writings(0.0)
    late = T0 + 5000.0
    assert write_due(c, late) is True
    c = written(c, late)
    assert write_due(c, late) is False
    assert write_due(c, late + 1.0) is False
    assert write_due(c, late + 59.0) is False
    # and it comes again, within the longest interval
    due_at = next(
        (d for d in range(1, 1900) if write_due(c, late + d)),
        None,
    )
    assert due_at is not None
    assert due_at <= 1800


def test_a_writing_in_the_clock_of_a_step_every_ten_seconds_is_written_once_each_moment() -> None:
    c = fresh()
    times: list[float] = []
    t = 0.0
    while t <= 7200.0:
        if write_due(c, T0 + t):
            c = written(c, T0 + t)
            times.append(t)
        t += 10.0
    assert times[:5] == [0.0, 60.0, 120.0, 300.0, 600.0]
    assert times[5] in (1800.0, 2400.0)  # from the first writing, or from the last
    gaps = [b - a for a, b in pairwise(times[5:])]
    assert len(gaps) >= 2
    assert all(g == 1800.0 for g in gaps)


def test_the_times_of_a_closing_later_than_now_count_as_now() -> None:
    c = Closing(note=note(), first_at=T0 + 900.0, last_at=T0 + 900.0, writes=1)
    assert write_due(c, T0) is False
    assert read_back_due(c, T0) is False
    assert stuck(c, T0) is False


@pytest.mark.parametrize("junk", [None, "x", math.nan, math.inf, True, []])
def test_a_closing_with_unusable_times_never_raises(junk: Any) -> None:
    c = Closing(note=note(), first_at=junk, last_at=junk, writes=1)
    for now in (T0, junk):
        assert isinstance(write_due(c, now), bool)
        assert isinstance(read_back_due(c, now), bool)
        assert isinstance(stuck(c, now), bool)
    assert isinstance(written(c, T0), Closing)
    assert isinstance(written(fresh(), junk), Closing)


@pytest.mark.parametrize("junk", [math.nan, True, -1, 1e9])
def test_a_closing_with_an_odd_count_never_raises(junk: Any) -> None:
    c = Closing(note=note(), first_at=T0, last_at=T0, writes=junk)
    assert isinstance(write_due(c, T0 + 100.0), bool)
    assert isinstance(written(c, T0 + 100.0), Closing)


# --- read back, stuck -----------------------------------------------------------------------------


def test_nothing_is_read_back_before_a_writing() -> None:
    assert read_back_due(fresh(), T0) is False
    assert read_back_due(fresh(), T0 + 1e6) is False


@pytest.mark.parametrize(
    ("at", "due"), [(0.0, False), (59.0, False), (60.0, True), (61.0, True), (3600.0, True)]
)
def test_a_reading_back_is_due_a_minute_after_the_last_writing(at: float, due: bool) -> None:
    assert read_back_due(writings(0.0), T0 + at) is due


def test_a_new_writing_starts_the_minute_again() -> None:
    c = writings(0.0, 100.0)
    assert read_back_due(c, T0 + 100.0 + 59.0) is False
    assert read_back_due(c, T0 + 100.0 + 60.0) is True


@pytest.mark.parametrize(
    ("at", "is_stuck"), [(0.0, False), (599.0, False), (600.0, True), (601.0, True), (7200.0, True)]
)
def test_a_closing_is_stuck_ten_minutes_after_the_first_writing(at: float, is_stuck: bool) -> None:
    assert stuck(writings(0.0, 60.0, 120.0), T0 + at) is is_stuck


def test_a_closing_never_written_is_not_stuck() -> None:
    assert stuck(fresh(), T0 + 1e6) is False


# --- wanted_shut: the table after a crash ---------------------------------------------------------


@pytest.mark.parametrize("waited", [0.0, 1.0, 299.0, 300.0, 1e6])
@pytest.mark.parametrize("thresholds", [(10, 5), (0, 0), (), [3]])
def test_a_share_of_zero_means_vt_wants_the_valve_shut(waited: float, thresholds: Any) -> None:
    assert wanted_shut(0.0, thresholds, waited) is True
    assert wanted_shut(0, thresholds, waited) is True


@pytest.mark.parametrize(
    ("share", "thresholds", "expected"),
    [
        (0.04, (10, 5), True),  # from 4 to 5 % under a threshold of 10
        (0.05, (10, 5), True),
        (0.0999, (10, 5), True),
        (0.10, (10, 5), False),  # at the larger threshold: VT has opened it
        (0.11, (10, 5), False),
        (0.5, (10, 5), False),
        (1.0, (10, 5), False),
        (0.05, (5,), False),  # equal is equal
        (0.07, (7.0,), False),  # 0.07 * 100 is a hair above 7 in floating point
        (0.29, (29,), False),  # and 0.29 * 100 a hair below 29
        (0.0499, (5,), True),
        (0.04, (5, 10), True),  # the order of the two does not matter
        (0.10, (5, 10), False),
        (0.04, [10, 5], True),
        (0.04, (10.0,), True),
    ],
)
def test_a_share_under_the_larger_threshold_means_shut_and_at_or_above_means_vt_opened_it(
    share: float, thresholds: Any, expected: bool
) -> None:
    assert wanted_shut(share, thresholds, 0.0) is expected
    assert wanted_shut(share, thresholds, 1e6) is expected  # waiting changes nothing once told


def test_the_thresholds_may_come_as_any_iterable() -> None:
    assert wanted_shut(0.04, iter([10, 5]), 0.0) is True
    assert wanted_shut(0.12, iter([10, 5]), 0.0) is False
    assert wanted_shut(0.04, (x for x in [10, 5]), 0.0) is True
    assert wanted_shut(0.04, {10, 5}, 0.0) is True


def test_with_both_thresholds_zero_any_share_above_zero_is_vt_opening_it() -> None:
    assert wanted_shut(0.0, (0, 0), 0.0) is True
    assert wanted_shut(0.001, (0, 0), 0.0) is False
    assert wanted_shut(0.04, (0, 0), 1e6) is False


@pytest.mark.parametrize(
    "thresholds",
    [(), [], (None,), ("x",), (math.nan,), (True,), ("", None), (math.inf, "x"), "10"],
)
def test_thresholds_that_cannot_be_used_count_zero_so_any_share_above_zero_is_opened(
    thresholds: Any,
) -> None:
    assert wanted_shut(0.04, thresholds, 0.0) is False
    assert wanted_shut(0.0, thresholds, 0.0) is True


def test_one_unusable_threshold_does_not_spoil_the_other() -> None:
    assert wanted_shut(0.04, (10, "x"), 0.0) is True
    assert wanted_shut(0.04, (math.nan, 10), 0.0) is True
    assert wanted_shut(0.12, (math.nan, 10), 0.0) is False


@pytest.mark.parametrize(
    ("waited", "expected"),
    [(0.0, None), (1.0, None), (299.0, None), (300.0, True), (301.0, True), (1e6, True)],
)
def test_no_share_told_waits_five_minutes_and_then_means_shut(
    waited: float, expected: bool | None
) -> None:
    assert wanted_shut(None, (10, 5), waited) is expected
    assert wanted_shut(None, None, waited) is expected


@pytest.mark.parametrize(
    ("cycle_s", "wait_s"),
    [(300.0, 360.0), (600.0, 660.0), (900.0, 960.0), (120.0, 300.0), (60.0, 300.0), (240.0, 300.0)],
)
def test_no_share_told_waits_the_longer_of_five_minutes_and_the_cycle_plus_a_minute(
    cycle_s: float, wait_s: float
) -> None:
    """VT tells the share at each cycle's start: with a 10-minute cycle five minutes of silence
    mean nothing, and a valve VT has opened would be shut in a cold room."""
    assert wanted_shut(None, (10, 5), wait_s - 1.0, cycle_s) is None
    assert wanted_shut(None, (10, 5), wait_s, cycle_s) is True
    assert wanted_shut(None, (10, 5), wait_s + 1.0, cycle_s) is True
    assert wanted_shut(None, (10, 5), 0.0, cycle_s) is None


@pytest.mark.parametrize("cycle_s", [5 * 60.0, 10 * 60.0, 15 * 60.0])
def test_a_long_cycle_waits_longer_than_the_plain_five_minutes(cycle_s: float) -> None:
    assert wanted_shut(None, (10, 5), 300.0, cycle_s) is (True if cycle_s + 60.0 <= 300.0 else None)
    assert wanted_shut(None, (10, 5), 300.0) is True  # no cycle told: five minutes


@pytest.mark.parametrize(
    "cycle_s", [None, "x", "", math.nan, math.inf, -math.inf, True, False, -600.0, 0.0, [], {}]
)
def test_a_cycle_that_cannot_be_used_leaves_the_five_minutes_alone(cycle_s: Any) -> None:
    assert wanted_shut(None, (10, 5), 299.0, cycle_s) is None
    assert wanted_shut(None, (10, 5), 300.0, cycle_s) is True


@pytest.mark.parametrize("cycle_s", [None, 300.0, 600.0, 900.0, "x", math.nan])
def test_a_told_share_ignores_the_cycle(cycle_s: Any) -> None:
    assert wanted_shut(0.0, (10, 5), 0.0, cycle_s) is True
    assert wanted_shut(0.04, (10, 5), 0.0, cycle_s) is True
    assert wanted_shut(0.2, (10, 5), 1e6, cycle_s) is False


@pytest.mark.parametrize("junk", [x for x in JUNK if x is not None])
def test_a_share_that_cannot_be_used_never_shuts_a_valve_before_the_wait_and_never_raises(
    junk: Any,
) -> None:
    for waited in (0.0, 100.0, 299.0):
        assert wanted_shut(junk, (10, 5), waited) is not True or junk is False
    assert wanted_shut(junk, (10, 5), 1e6) in (True, False, None)


@pytest.mark.parametrize("share", [1.5, 5.0, 100.0])
def test_a_share_above_one_is_still_vt_opening_it(share: float) -> None:
    assert wanted_shut(share, (10, 5), 0.0) is False


@pytest.mark.parametrize("share", [-0.1, -5.0])
def test_a_negative_share_counts_as_zero_and_so_as_shut(share: float) -> None:
    assert wanted_shut(share, (10, 5), 0.0) is True


# --- only_held: R40 -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("calling", "held", "expected"),
    [
        (set(), {"a"}, True),  # none calling counts too
        ({"a"}, {"a"}, True),
        ({"a", "b"}, {"a", "b"}, True),
        (set(), {"a", "b"}, True),
        ({"a", "b"}, {"a"}, False),
        ({"b"}, {"a"}, False),
        ({"a"}, set(), False),
        (set(), set(), False),  # nothing is held
        ([], ["a"], True),
        (("a",), ("a", "b"), True),
        (frozenset({"a"}), frozenset(), False),
    ],
)
def test_only_held_is_true_with_a_hold_and_no_room_calling_but_held_ones(
    calling: Any, held: Any, expected: bool
) -> None:
    assert only_held(calling, held) is expected


# --- property 1: no hold outlasts the announced time or twenty minutes after the stop -----------


def _story(seed: int, steps: int = 450) -> None:
    """A random house run a step of 10 s at a time: the burner, the pump (believed or not, stuck,
    blinking), hot water, the rooms' calls, windows, other valves opening and closing. Holds begin
    as ``may_begin`` allows and end as ``ended`` says; what stays is checked each step."""
    rnd = random.Random(seed)
    names = ["a", "b", "c"]
    state: dict[str, Any] = {
        "heating": False,
        "flame": True,
        "pump": True,
        "relay": None,
        "hot_water": False,
    }
    window = dict.fromkeys(names, False)
    opened = {n: rnd.choice([0.0, 0.0, 30.0]) for n in names}
    holds: dict[str, Hold] = {}
    run = WaterRun()
    guard_stop: float | None = rnd.choice([None, 25.0])
    before_stop = rnd.choice([120.0, 600.0, 900.0])
    t = T0
    for _ in range(steps):
        t += 10.0
        if rnd.random() < 0.02:
            state["heating"] = not state["heating"]
        if rnd.random() < 0.03:
            state["flame"] = rnd.choice([True, False, None])
        if rnd.random() < 0.03:
            state["pump"] = rnd.choice([True, False, None])
        if rnd.random() < 0.02:
            state["relay"] = rnd.choice([True, False, None])
        state["hot_water"] = rnd.random() < 0.01
        for n in names:
            if rnd.random() < 0.01:
                window[n] = not window[n]
            if rnd.random() < 0.02:
                opened[n] = rnd.choice([0.0, 4.0, 30.0, 70.0])
        run = follow_run(run, seen(**state), t)
        rooms = {f"climate.{n}": room(room_id=f"climate.{n}", window_open=window[n]) for n in names}
        guard_rooms = [g_room(f"climate.{n}", pct(f"number.v{n}", opened[n])) for n in names]
        calling = frozenset(f"climate.{n}" for n in names if rnd.random() < 0.3)
        h = HoldHouse(on=True, controls=True, run=run, guard_stop=guard_stop, calling=calling)
        for valve, _cause in ended(list(holds.values()), h, rooms, guard_rooms, t):
            del holds[valve]
        for valve, hd in holds.items():
            assert t <= hd.until + 1e-6, (seed, valve, "outlasted the announced time")
            if run.stopped_at is not None and not run.heating:
                assert t - run.stopped_at < AFTER_HEATING_S + 1e-6, (seed, valve, "past 20 minutes")
        held_rooms = {hd.note.room_id for hd in holds.values()}
        for n in names:
            valve = f"number.v{n}"
            if valve in holds:
                continue
            others = open_sum(
                [g for g in guard_rooms if g.room_id != f"climate.{n}"] + [],
                t,
                heating=run.heating,
                relays_on=None,
            )
            a = ask(valve=valve, value=0.0, reading=opened[n] or 60.0)
            began = may_begin(a, h, rooms[f"climate.{n}"], tuple(held_rooms), others, t)
            after_stop = run.stopped_at is not None and not run.heating
            if after_stop and t - (run.stopped_at or 0.0) >= AFTER_HEATING_S + 1e-6:
                assert began is not None, (seed, valve, "begun 20 minutes after the stop")
            if began is None:
                until = t + announced_s(run, t, before_stop) - CLOSE_S
                holds[valve] = Hold(
                    note=note(valve=valve, room_id=f"climate.{n}"), held_at=t, until=until
                )
                held_rooms.add(f"climate.{n}")


@pytest.mark.parametrize("seed", range(5))
def test_no_story_keeps_a_hold_longer_than_announced_or_past_twenty_minutes_after_the_stop(
    seed: int,
) -> None:
    _story(seed)


# --- property 2: nothing raises, and unusable input is met cautiously ---------------------------


def _pick(rnd: random.Random, good: Any, p: float = 0.4) -> Any:
    return rnd.choice(JUNK) if rnd.random() < p else good


def _numbers(rnd: random.Random) -> Any:
    return rnd.choice([0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 40.0, 60.0, 100.0, 1800.0, T0])


def test_no_function_raises_for_any_mixture_of_wrong_types_and_none_of_it_puts_a_closing_off() -> (
    None
):
    rnd = random.Random(20270101)
    guard_rooms = [
        g_room("climate.a", pct("number.va", 40.0)),
        g_room("climate.b", pct("number.vb", 30.0)),
    ]
    for _ in range(300):
        # --- may_begin: a junk in a number that decides means no hold ---
        # (an unusable closed position counts 0, so it alone puts nothing off)
        a = ask(
            value=_pick(rnd, 0.0, 0.3),
            shut_at=_pick(rnd, 0.0, 0.3),
            reading=_pick(rnd, 60.0, 0.3),
            least=_pick(rnd, None),
            greatest=_pick(rnd, None),
            step=_pick(rnd, None),
        )
        others = _pick(rnd, 0.0, 0.3)
        bad_room = rnd.random() < 0.3
        r = room(
            temperature=_pick(rnd, 20.0, 1.0 if bad_room else 0.0), highest=_pick(rnd, 21.0, 0.3)
        )
        h = house(guard_stop=_pick(rnd, rnd.choice([None, 25.0])))
        got = may_begin(a, h, r, (), others, T0)
        assert got is None or isinstance(got, Cause)
        clean_numbers = all(isinstance(x, float) and math.isfinite(x) for x in (a.value, a.reading))
        clean_others = isinstance(others, float) and math.isfinite(others)
        clean_room = (
            isinstance(r.temperature, float)
            and math.isfinite(r.temperature)
            and isinstance(r.highest, float)
            and math.isfinite(r.highest)
        )
        if not (clean_numbers and clean_others and clean_room):
            assert got is not None, (a, others, r)

        # --- never, with junk numbers ---
        assert never(h, r, (), T0) in (None, *Cause)

        # --- ended: a hold whose announced time is junk ends ---
        until = _pick(rnd, T0 + 5000.0, 0.5)
        if until == 1e308:  # a huge finite number is a time far away, not a wrong one
            until = T0 + 5000.0
        got_ended = ended([hold(until=until)], h, {"climate.a": room()}, guard_rooms, T0)
        unusable = not (isinstance(until, float) and math.isfinite(until))
        if unusable:
            assert [v for v, _ in got_ended] == ["number.va"], until

        # --- the run, the setpoints ---
        run = follow_run(
            _pick(rnd, WaterRun(), 0.0),
            seen(
                bool(rnd.random() < 0.5),
                flame=rnd.choice([True, False, None]),
                pump=rnd.choice([True, False, None]),
                relay=rnd.choice([True, False, None]),
            ),
            T0,
        )
        assert isinstance(run_over(run, T0), bool)
        announced = announced_s(run, T0, _pick(rnd, 600.0, 0.5))
        assert isinstance(announced, float)
        assert not math.isnan(announced)
        trail = follow_setpoint((), _pick(rnd, 21.0), T0)
        assert isinstance(trail, tuple)
        assert highest_setpoint(trail, T0) in (None, *[s for s, _ in trail])

        # --- tolerance, judge, the writings ---
        tol = tolerance(_pick(rnd, 1.0), _pick(rnd, 100.0))
        assert math.isfinite(tol)
        assert tol >= 0.0
        opening = _pick(rnd, _numbers(rnd), 0.4)
        read = judge(
            note(), opening, _pick(rnd, 50.0), step=_pick(rnd, None), greatest=_pick(rnd, None)
        )
        assert isinstance(read, ValveReads)
        if not (isinstance(opening, float) and math.isfinite(opening)):
            assert read is ValveReads.OTHER
        c = Closing(note=note(), first_at=T0, last_at=T0, writes=1)
        now = T0 + _numbers(rnd)
        for fn in (write_due, read_back_due, stuck):
            assert isinstance(fn(c, now), bool)
        assert isinstance(written(c, now), Closing)

        # --- wanted_shut, only_held, notes_from ---
        share = _pick(rnd, rnd.choice([None, 0.0, 0.04, 0.5]), 0.4)
        thresholds = tuple(_pick(rnd, x, 0.3) for x in rnd.choice([(10, 5), (0, 0), ()]))
        waited = rnd.choice([0.0, 299.0, 300.0])
        cycle = _pick(rnd, rnd.choice([None, 600.0]), 0.5)
        shut = wanted_shut(share, thresholds, waited, cycle)
        assert shut in (True, False, None)
        junk_share = not (share is None or (isinstance(share, float) and math.isfinite(share)))
        if junk_share and waited < 300.0:
            assert shut is not True, (share, waited)
        assert only_held({"a"}, {"a"}) is True
        raw = _pick(rnd, [_pick(rnd, note_to_dict(note()), 0.5) for _ in range(3)], 0.3)
        assert isinstance(notes_from(raw), tuple)

        # --- open_sum with a junk everywhere ---
        rooms_g = [
            g_room(
                "climate.a",
                pct("number.va", _pick(rnd, 40.0)),
                Opening("r", relay=True, on=_pick(rnd, True, 0.2)),
            ),
            g_room("climate.b", pct("number.vb", _pick(rnd, 30.0))),
        ]
        total_ = open_sum(
            rooms_g,
            T0,
            heating=bool(rnd.random() < 0.5),
            relays_on=rnd.choice([None, [("r", T0 - 100.0)]]),
            opening_s=_pick(rnd, 180.0, 0.3),
            without=rnd.choice([(), {"number.va"}]),
            told=rnd.choice([None, {"number.vb": _pick(rnd, 10.0, 0.5)}]),
        )
        assert total_ == total_  # not NaN
