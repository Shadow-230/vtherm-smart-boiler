"""The boiler stops once the rooms are warm (I14.15): the time since the boiler last stopped, the
rooms that keep calling while it never stops, and how much of the day some room was active.

I20.1: a stop is the boiler resting — the flame not on while nothing has asked for heat for
longer than one room-control period; a flame-off while the call stands is the boiler cycling."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stops import (
    BELOW_K,
    KEEP_CALLING_S,
    REST_MIN_S,
    SHARE_S,
    StopsLook,
    history_call,
    keep_calling_why,
    look_at_stops,
    rest_period_s,
    since_last_stop,
)

H = 3600.0
MIN = 60.0
NOW = 100 * H
START = NOW - 8 * 24 * H  # the history's horizon
REST = REST_MIN_S


def flame(*samples: tuple[float, bool | None]) -> Series[bool]:
    return Series([(NOW - ago, value) for ago, value in samples])


def call(*samples: tuple[float, bool | None]) -> Series[bool]:
    """Whether anything asked for heat, as ``flame``: each sample ``ago`` seconds before now."""
    return Series([(NOW - ago, value) for ago, value in samples])


ASKING = call((10 * 24 * H, True))  # a call standing all through the history kept


def test_the_provisional_values() -> None:
    """A room short by 0.5 K (the owner's decision of 2026-11-30: thermostats' dead bands are
    0.5–1 °C, EN 215 valves swing up to 1 K); 6 h, the plugin's choice. I20.1: a rest of more
    than 10 min, one TPI period at 6 cycles an hour (BRE 2017 p.15, p.34; Honeywell DT90 p.6)."""
    assert (REST_MIN_S, KEEP_CALLING_S, BELOW_K, SHARE_S) == (10 * MIN, 6 * H, 0.5, 24 * H)


def test_the_rest_period_is_the_longest_room_control_period() -> None:
    """I20.1: the longest of the longest VT cycle, 10 min and the boiler's anti-cycling time
    where the user gives it."""
    assert rest_period_s([], None) == 10 * MIN
    assert rest_period_s([5 * MIN, None], None) == 10 * MIN  # VT's default cycle is 5 min
    assert rest_period_s([5 * MIN, 15 * MIN], None) == 15 * MIN
    assert rest_period_s([5 * MIN], 20 * MIN) == 20 * MIN  # Vaillant's default anti-cycling
    assert rest_period_s([30 * MIN], 20 * MIN) == 30 * MIN
    assert rest_period_s([], -3.0) == 10 * MIN


def test_a_call_ending_with_the_flame_off_15_min_is_a_stop() -> None:
    """The call ends and the flame stays off 15 min: a stop — longer than one 10-min period. The
    run counts from the flame coming back on. Off now with the call ended 15 min ago: stopped
    now."""
    burning = flame((5 * H, True), (3 * H, False), (2.75 * H, True))
    asked = call((5 * H, True), (3 * H, False), (2.75 * H, True))
    look = since_last_stop(burning, asked, NOW, START, REST)
    assert look.since_s == pytest.approx(2.75 * H)
    assert (look.stopped_now, look.at_least) == (False, False)
    resting = flame((5 * H, True), (0.25 * H, False))
    ended = call((5 * H, True), (0.25 * H, False))
    look = since_last_stop(resting, ended, NOW, START, REST)
    assert (look.since_s, look.stopped_now) == (0.0, True)
    # The call came back 3 min before the flame: the rest still ends as the flame comes on.
    late = call((5 * H, True), (3 * H, False), (2.8 * H, True))
    assert since_last_stop(burning, late, NOW, START, REST).since_s == pytest.approx(2.75 * H)


def test_a_blink_is_no_stop() -> None:
    """A flame-off of 15 s with the call off as long — a room's relay between two cycles — is no
    stop: the run goes on from before it."""
    burning = flame((5 * H, True), (3 * H, False), (3 * H - 15, True))
    asked = call((5 * H, True), (3 * H, False), (3 * H - 15, True))
    look = since_last_stop(burning, asked, NOW, START, REST)
    assert look.since_s == pytest.approx(5 * H)
    assert look.at_least is True  # no stop in the history kept since the first reading


def test_a_pause_of_one_vt_cycle_is_no_stop() -> None:
    """With VT's longest cycle at 20 min, a 15-min pause with the call off is no stop, nor one
    of exactly one cycle; one a minute longer is."""
    rest = rest_period_s([20 * MIN], None)
    for minutes, stop in ((15, False), (20, False), (21, True)):
        off = 3 * H - minutes * MIN
        burning = flame((5 * H, True), (3 * H, False), (off, True))
        asked = call((5 * H, True), (3 * H, False), (off, True))
        look = since_last_stop(burning, asked, NOW, START, rest)
        assert look.since_s == pytest.approx(off if stop else 5 * H), minutes
    # The 10-min floor: exactly 10 min is no stop.
    burning = flame((5 * H, True), (3 * H, False), (3 * H - REST, True))
    asked = call((5 * H, True), (3 * H, False))
    assert since_last_stop(burning, asked, NOW, START, REST).since_s == pytest.approx(5 * H)


def test_a_pause_shorter_than_the_anti_cycling_time_is_no_stop() -> None:
    """With the boiler's anti-cycling time at 25 min, a 15-min rest is no stop: the boiler could
    not have started sooner anyway."""
    rest = rest_period_s([5 * MIN], 25 * MIN)
    burning = flame((5 * H, True), (3 * H, False), (2.75 * H, True))
    asked = call((5 * H, True), (3 * H, False), (2.75 * H, True))
    assert since_last_stop(burning, asked, NOW, START, rest).since_s == pytest.approx(5 * H)


def test_any_pause_under_a_standing_call_is_no_stop() -> None:
    """The flame off for 2 h while the call stands is the boiler cycling or going out on its own
    limit — never a stop (DESNZ 2023 p.4; Bennett et al. 2019 p.15). The 30 min of before has no
    source: a pause of 40 min under the call is no stop either. A call that drops for less than
    one period inside a long flame-off — TPI between two rooms — does not make it one."""
    burning = flame((6 * H, True), (4 * H, False), (2 * H, True), (H, False), (H - 40 * MIN, True))
    look = since_last_stop(burning, ASKING, NOW, START, REST)
    assert look.since_s == pytest.approx(6 * H)
    assert look.stopped_now is False
    off_now = flame((6 * H, True), (H, False))
    assert since_last_stop(off_now, ASKING, NOW, START, REST).stopped_now is False
    tpi = call(  # off 8 min, on 1 min, off 8 min within a 30-min flame-off
        (10 * H, True),
        (3 * H, False),
        (3 * H - 8 * MIN, True),
        (3 * H - 9 * MIN, False),
        (3 * H - 17 * MIN, True),
    )
    burning = flame((5 * H, True), (3 * H, False), (2.5 * H, True))
    assert since_last_stop(burning, tpi, NOW, START, REST).since_s == pytest.approx(5 * H)


def test_the_call_unknown_is_not_judged() -> None:
    """With the call unknown through a pause long enough to be a stop, the plugin does not judge:
    now, the figure is unknown; earlier, the run is at least as long as since that pause —
    never a stop guessed, never a long run guessed. A pause too short to be a stop needs no
    call. No call kept at all (no VT call, no setpoint and targets): unknown."""
    burning = flame((5 * H, True), (H, False))
    unknown = call((5 * H, True), (H, None))
    look = since_last_stop(burning, unknown, NOW, START, REST)
    assert look.since_s is None
    burning = flame((5 * H, True), (3 * H, False), (2 * H, True))
    unknown = call((5 * H, True), (3 * H, None), (2 * H, True))
    look = since_last_stop(burning, unknown, NOW, START, REST)
    assert look.since_s == pytest.approx(2 * H)
    assert look.at_least is True
    short = flame((5 * H, True), (3 * H, False), (3 * H - 5 * MIN, True))
    assert since_last_stop(short, unknown, NOW, START, REST).since_s == pytest.approx(5 * H)
    assert since_last_stop(burning, None, NOW, START, REST).since_s is None
    always = flame((5 * H, True))
    assert look_at_stops(history({}, always, called=None), NOW, START).stop.since_s is None


def test_since_the_last_stop() -> None:
    """The flame unknown now: unknown. No stop in the history kept: at least that long."""
    always = Series([(START - H, True)])
    whole = since_last_stop(always, ASKING, NOW, START, REST)
    assert whole.at_least is True
    assert whole.since_s == pytest.approx(NOW - START)
    unknown = flame((3 * H, True), (0.1 * H, None))
    assert since_last_stop(unknown, ASKING, NOW, START, REST).since_s is None
    assert since_last_stop(Series(), ASKING, NOW, START, REST).since_s is None


def test_since_the_first_reading_is_at_least() -> None:
    """Before the first reading the flame is unknown: no stop to count from, so the time since
    the first reading is "at least"."""
    fresh = flame((2 * H, True))
    look = since_last_stop(fresh, ASKING, NOW, START, REST)
    assert look.since_s == pytest.approx(2 * H)
    assert look.at_least is True


def test_heat_not_drawn() -> None:
    """Where the user gives the boiler's anti-cycling time, a flame-off under a standing call
    longer than it is named apart — heat not drawn (Bennett et al. 2019 p.15; EST/Gastec 2009
    p.79) — counted over the run since the last stop, never a stop. Shorter: the boiler's lock
    after a burn. Without the time: not judged."""
    burning = flame(
        (6 * H, True),
        (5 * H, False),
        (5 * H - 30 * MIN, True),  # off 30 min under the call: heat not drawn
        (4 * H, False),
        (4 * H - 10 * MIN, True),  # off 10 min: the lock
        (3 * H, False),
        (3 * H - 45 * MIN, True),  # off 45 min: heat not drawn
    )
    look = since_last_stop(burning, ASKING, NOW, START, REST, 20 * MIN)
    assert look.since_s == pytest.approx(6 * H)
    assert look.heat_not_drawn == 2
    assert look.heat_not_drawn_s == pytest.approx(45 * MIN)
    assert since_last_stop(burning, ASKING, NOW, START, REST).heat_not_drawn is None
    # Only the run since the last stop counts.
    rested = call((10 * H, True), (2 * H, False), (H, True))
    after = flame((6 * H, True), (5 * H, False), (4 * H, True), (2 * H, False), (H, True))
    look = since_last_stop(after, rested, NOW, START, REST, 20 * MIN)
    assert look.since_s == pytest.approx(H)
    assert (look.heat_not_drawn, look.heat_not_drawn_s) == (0, None)


def test_the_call_from_the_history_kept() -> None:
    """I20.1: whether anything asked for heat, at each change of the series kept — VT's call
    where its helper is kept; the CH setpoint against the heating rooms' targets: no warmer
    than the warmest is no call (``core.long_run.asks_for_heat``). A room not heating gives no
    target; none heating and no VT call: unknown."""
    found = History()
    found.signals[Signal.CH_SETPOINT] = Series([(NOW - 5 * H, 45.0), (NOW - 3 * H, 10.0)])
    a = ZoneSeries("a")
    a.record(ZoneState("a", 20.0, 21.0, True), NOW - 5 * H)
    a.record(ZoneState("a", 20.0, 21.0, False), NOW - 2 * H)
    found.zones = {"a": a}
    asked = history_call(found)
    assert asked is not None
    assert [(s.start, s.value) for s in asked.segments(NOW - 6 * H, NOW)] == [
        (NOW - 6 * H, None),
        (NOW - 5 * H, True),
        (NOW - 3 * H, False),
        (NOW - 2 * H, None),
    ]
    found.vt_called = Series([(NOW - 6 * H, True), (NOW - 4 * H, False)])
    asked = history_call(found)
    assert asked is not None
    assert [(s.start, s.value) for s in asked.segments(NOW - 6 * H, NOW)] == [
        (NOW - 6 * H, True),  # VT calls; no target known yet
        (NOW - 5 * H, True),
        (NOW - 4 * H, False),
        (NOW - 3 * H, False),
        (NOW - 2 * H, False),
    ]
    assert history_call(History()) is None
    setpoint_only = History()
    setpoint_only.signals[Signal.CH_SETPOINT] = Series([(NOW, 45.0)])
    assert history_call(setpoint_only) is None  # no target to weigh it against
    # Under control without the boiler's own CH setpoint: the control's read-back.
    read_back = History(zones={"a": a})
    read_back.setpoint_read_back = Series([(NOW - 5 * H, 10.0)])
    asked = history_call(read_back)
    assert asked is not None
    assert [s.value for s in asked.segments(NOW - 4 * H, NOW - 3 * H)] == [False]


def room(
    temperature: float | None,
    target: float | None,
    *,
    open_: float | None = 0.4,
    heating: bool | None = True,
    since: float = 10 * H,
) -> ZoneSeries:
    series = ZoneSeries("climate.x")
    series.record(
        ZoneState(
            "climate.x",
            temperature=temperature,
            target=target,
            heating_enabled=heating,
            calling=True,
            valve_open=open_,
        ),
        NOW - since,
    )
    return series


def history(
    zones: dict[str, ZoneSeries], burning: Series[bool], called: Series[bool] | None = ASKING
) -> History:
    """The flame and the rooms as given; VT's call as given — by default standing all through."""
    found = History()
    found.signals[Signal.FLAME] = burning
    found.zones = zones
    if called is not None:
        found.vt_called = called
    return found


def test_the_same_rooms_calling_without_a_break_while_the_boiler_never_stops() -> None:
    """The boiler burned without a stop for 6 h and a room stayed below its setpoint by 0.5 K or
    more, or fully open (VT's full demand), all that time: named. A room at its setpoint with its
    valve partly open — a PI controller holding it — is not calling, nor one 0.4 K short: inside
    a room controller's normal swing."""
    burning = flame((10 * H, True))
    cold = room(20.5, 21.0)
    open_full = room(21.0, 21.0, open_=1.0)
    held = room(20.95, 21.0, open_=0.4)
    swinging = room(20.6, 21.0, open_=0.6)
    rooms = {"a": cold, "b": open_full, "c": held, "d": swinging}
    look = look_at_stops(history(rooms, burning), NOW, START)
    assert look.rooms_keep_calling == ("a", "b")


def test_a_room_0_5_k_short_as_read_is_calling_whatever_the_rounding() -> None:
    """I16.1: readings come in tenths, and 16.4 − 15.9 is 0.49999… in binary — a room 0.5 K
    short as read is calling (``READING_TOLERANCE_K``). Negative: 0.49 is not."""
    assert 16.4 - 15.9 < BELOW_K
    burning = flame((10 * H, True))
    as_read = room(15.9, 16.4, open_=0.4)
    under = room(15.91, 16.4, open_=0.4)
    look = look_at_stops(history({"a": as_read, "b": under}, burning), NOW, START)
    assert look.rooms_keep_calling == ("a",)


def test_rooms_taking_turns_or_a_boiler_that_stopped_name_nothing() -> None:
    """Rooms that reach their setpoints in turn are fine, and so is a boiler that stopped within
    the 6 hours; a room off, or with its temperature unknown, is not counted as calling."""
    burning = flame((10 * H, True))
    turns = room(19.0, 21.0)
    turns.record(ZoneState("climate.x", 21.1, 21.0, True, True, valve_open=0.2), NOW - 2 * H)
    off = room(15.0, 21.0, heating=False)
    unknown = room(None, 21.0)
    look = look_at_stops(history({"a": turns, "b": off, "c": unknown}, burning), NOW, START)
    assert look.rooms_keep_calling == ()
    stopped = flame((10 * H, True), (3 * H, False), (2 * H, True))
    rested = call((10 * H, True), (3 * H, False), (2 * H, True))
    look = look_at_stops(history({"a": room(19.0, 21.0)}, stopped, rested), NOW, START)
    assert look.rooms_keep_calling == ()


def test_rooms_keep_calling_through_a_flame_off_under_the_call() -> None:
    """I20.1: an hour's flame-off while VT still calls is the boiler cycling, not a rest — the
    room short all along is named; the 30 min of before named nothing here."""
    burning = flame((10 * H, True), (3 * H, False), (2 * H, True))
    look = look_at_stops(history({"a": room(19.0, 21.0)}, burning), NOW, START)
    assert look.stop.since_s == pytest.approx(10 * H)
    assert look.rooms_keep_calling == ("a",)


def test_the_share_of_the_day_some_room_was_active() -> None:
    """How much of the last 24 h at least one room was active as VT shows it (its heater or valve
    active), over the time known; and how much VT called the boiler, where its helper is kept."""
    a = ZoneSeries("climate.a")
    a.record(ZoneState("climate.a", 20.0, 21.0, True, calling=True), NOW - 24 * H)
    a.record(ZoneState("climate.a", 21.0, 21.0, True, calling=False), NOW - 12 * H)
    b = ZoneSeries("climate.b")
    b.record(ZoneState("climate.b", 20.0, 21.0, True, calling=False), NOW - 24 * H)
    b.record(ZoneState("climate.b", 20.0, 21.0, True, calling=True), NOW - 6 * H)
    found = history({"a": a, "b": b}, flame((24 * H, True)))
    found.vt_called = Series([(NOW - 24 * H, True), (NOW - 3 * H, False)])
    look = look_at_stops(found, NOW, START)
    assert look.room_active_share == pytest.approx(0.75)
    assert look.vt_call_share == pytest.approx(21 / 24)
    assert look_at_stops(History(), NOW, START).room_active_share is None


def test_the_why_of_rooms_that_keep_calling() -> None:
    """I16.2, when "rooms keep calling" comes on: the rooms with their deficit and demand now
    and since when each has called without a break, since when the boiler has not stopped, the
    outdoor and the water, and the rule's own numbers — I20.1: the rest that makes a stop too. A
    room that stopped calling for a while calls since it began again. I20.1: a room whose
    thermometer is quiet — VT's last measurement older than its thermostat's safety delay — is
    named with its age; a fresh one is not."""
    burning = flame((10 * H, True))
    cold = room(20.5, 21.0)
    turns = room(19.0, 21.0, open_=1.0)
    turns.record(ZoneState("climate.x", 21.1, 21.0, True, True, valve_open=0.2), NOW - 8 * H)
    turns.record(ZoneState("climate.x", 20.0, 21.0, True, True, valve_open=1.0), NOW - 7 * H)
    found = history({"a": cold, "b": turns}, burning)
    look = look_at_stops(found, NOW, START, rest_s=15 * MIN)
    assert look.rooms_keep_calling == ("a", "b")
    now = {
        "a": ZoneState(
            "a",
            20.4,
            21.0,
            True,
            True,
            valve_open=0.8,
            temperature_at=NOW - 2 * H,
            safety_delay_s=H,
        ),
        "b": ZoneState(
            "b", 20.1, 21.0, True, True, on_percent=1.0, temperature_at=NOW - H, safety_delay_s=H
        ),
    }
    why = keep_calling_why(
        found, look, NOW, START, now, {"a": "Living"}, {"a": "underfloor"}, -2.0, 41.0, 42.0
    )
    assert why is not None
    assert {f.key: f.value for f in why.facts} == {
        "run_start": NOW - 10 * H,
        "run_length": 10 * H,
        "outdoor": -2.0,
        "flow": 41.0,
        "setpoint": 42.0,
        "rule_calling": KEEP_CALLING_S,
        "rule_below": BELOW_K,
        "rule_rest": 15 * MIN,
    }
    rows = {row.key: (row.label, {f.key: f.value for f in row.facts}) for row in why.rows}
    assert rows["a"] == (
        "Living",
        {
            "emitter": "underfloor",
            "deficit": pytest.approx(0.6),
            "demand": 80.0,
            "since": NOW - 10 * H,
            "quiet": 2 * H,
        },
    )
    assert rows["b"][0] == "b"  # no name known: its zone
    assert rows["b"][1]["since"] == NOW - 7 * H
    assert rows["b"][1]["demand"] == 100.0
    assert rows["b"][1]["emitter"] is None
    assert "quiet" not in rows["b"][1]  # just at its delay: fresh, as in VT
    # Nothing named, nothing kept.
    assert keep_calling_why(found, StopsLook(), NOW, START, now, {}, {}, None, None, None) is None


def test_the_run_start_in_the_why_after_a_rest() -> None:
    """I20.1: the run in the why starts as the flame comes back on after the last rest — a
    20-min flame-off with nothing asking, which the 30 min of before did not count."""
    burning = flame((10 * H, True), (8 * H, False), (8 * H - 20 * MIN, True))
    rested = call((10 * H, True), (8 * H, False), (8 * H - 20 * MIN, True))
    found = history({"a": room(19.0, 21.0)}, burning, rested)
    look = look_at_stops(found, NOW, START)
    assert look.stop.since_s == pytest.approx(8 * H - 20 * MIN)
    assert look.stop.at_least is False
    assert look.rooms_keep_calling == ("a",)
    why = keep_calling_why(found, look, NOW, START, {}, {}, {}, None, None, None)
    assert why is not None
    facts = {f.key: f.value for f in why.facts}
    assert facts["run_start"] == pytest.approx(NOW - 8 * H + 20 * MIN)
    assert facts["run_length"] == pytest.approx(8 * H - 20 * MIN)
