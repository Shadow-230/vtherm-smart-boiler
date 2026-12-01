"""The boiler stops once the rooms are warm (I14.15): the time since the boiler last stopped, the
rooms that keep calling while it never stops, and how much of the day some room was active."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stops import (
    BELOW_K,
    KEEP_CALLING_S,
    SHARE_S,
    STOP_S,
    StopsLook,
    keep_calling_why,
    look_at_stops,
    since_last_stop,
)

H = 3600.0
NOW = 100 * H
START = NOW - 8 * 24 * H  # the history's horizon


def flame(*samples: tuple[float, bool | None]) -> Series[bool]:
    return Series([(NOW - ago, value) for ago, value in samples])


def test_the_provisional_values() -> None:
    """A room short by 0.5 K (the owner's decision of 2026-11-30: thermostats' dead bands are
    0.5–1 °C, EN 215 valves swing up to 1 K); 6 h, the plugin's choice."""
    assert (STOP_S, KEEP_CALLING_S, BELOW_K, SHARE_S) == (30 * 60.0, 6 * H, 0.5, 24 * H)


def test_since_the_last_stop() -> None:
    """A pause of 30 min or more is a stop; a shorter one is the burner cycling, not a stop. Off
    for 30 min now: stopped now. No stop in the history kept: at least that long. The flame
    unknown now: unknown."""
    burning = flame((10 * H, False), (5 * H, True), (2 * H, False), (1.9 * H, True))
    look = since_last_stop(burning, NOW, START)
    assert look.since_s == pytest.approx(5 * H)  # the 6-minute pause was cycling
    assert (look.stopped_now, look.at_least) == (False, False)
    stopped = flame((3 * H, True), (0.6 * H, False))
    assert since_last_stop(stopped, NOW, START).since_s == 0.0
    assert since_last_stop(stopped, NOW, START).stopped_now is True
    pausing = flame((3 * H, True), (0.2 * H, False))  # off for 12 min: still the same run
    assert since_last_stop(pausing, NOW, START).stopped_now is False
    always = Series([(START - H, True)])
    whole = since_last_stop(always, NOW, START)
    assert whole.at_least is True
    assert whole.since_s == pytest.approx(NOW - START)
    unknown = flame((3 * H, True), (0.1 * H, None))
    assert since_last_stop(unknown, NOW, START).since_s is None
    assert since_last_stop(Series(), NOW, START).since_s is None


def test_since_the_first_reading_is_at_least() -> None:
    """Before the first reading the flame is unknown: no stop to count from, so the time since
    the first reading is "at least"."""
    fresh = flame((2 * H, True))
    look = since_last_stop(fresh, NOW, START)
    assert look.since_s == pytest.approx(2 * H)
    assert look.at_least is True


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


def history(zones: dict[str, ZoneSeries], burning: Series[bool]) -> History:
    found = History()
    found.signals[Signal.FLAME] = burning
    found.zones = zones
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
    look = look_at_stops(history({"a": room(19.0, 21.0)}, stopped), NOW, START)
    assert look.rooms_keep_calling == ()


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
    outdoor and the water, and the rule's own numbers. A room that stopped calling for a while
    calls since it began again."""
    burning = flame((10 * H, True))
    cold = room(20.5, 21.0)
    turns = room(19.0, 21.0, open_=1.0)
    turns.record(ZoneState("climate.x", 21.1, 21.0, True, True, valve_open=0.2), NOW - 8 * H)
    turns.record(ZoneState("climate.x", 20.0, 21.0, True, True, valve_open=1.0), NOW - 7 * H)
    found = history({"a": cold, "b": turns}, burning)
    look = look_at_stops(found, NOW, START)
    assert look.rooms_keep_calling == ("a", "b")
    now = {
        "a": ZoneState("a", 20.4, 21.0, True, True, valve_open=0.8),
        "b": ZoneState("b", 20.1, 21.0, True, True, on_percent=1.0),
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
    }
    rows = {row.key: (row.label, {f.key: f.value for f in row.facts}) for row in why.rows}
    assert rows["a"] == (
        "Living",
        {
            "emitter": "underfloor",
            "deficit": pytest.approx(0.6),
            "demand": 80.0,
            "since": NOW - 10 * H,
        },
    )
    assert rows["b"][0] == "b"  # no name known: its zone
    assert rows["b"][1]["since"] == NOW - 7 * H
    assert rows["b"][1]["demand"] == 100.0
    assert rows["b"][1]["emitter"] is None
    # Nothing named, nothing kept.
    assert keep_calling_why(found, StopsLook(), NOW, START, now, {}, {}, None, None, None) is None
