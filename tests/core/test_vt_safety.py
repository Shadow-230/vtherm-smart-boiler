"""W21 (``plan-w21-vt-safety-warning.md``, D1, D2, D6): the rule that says when the outdoor sensor's
silence is worth a warning, before and after VT's safety mode takes a room's heating down
(``core.vt_safety``, pure, no Home Assistant).

The rule judges each room by its own outdoor clock (VT's ``last_ext_temperature_measure``): a room
is **cut** where VT's "start" came for it since the sensor's last value and the clock is past the
delay (past 1.5 times the delay where the sensor still reads), or **early** where the sensor is
gone, has been so for half the delay, the clock is between half the delay and the delay plus two of
the room's cycles, and the room heats with a duty above 0 and at or above its safety minimum.
Written from the plan and the contract, not from the code.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import (
    HELD,
    NO_ZONE_DATA,
    UNKNOWN_HOLD_S,
    UNKNOWN_INPUT,
    AlarmKind,
    Level,
    outdoor_silent,
)
from custom_components.vtherm_smart_boiler.core.vt_safety import (
    EARLY_SHARE,
    STILL_SHARE,
    CutMark,
    OutdoorSilence,
    SafetyRoom,
    SafetyWatch,
    cut_started,
    follow,
)

MINUTE = 60.0
HOUR = 3600.0
T0 = 1_000_000.0  # the outdoor sensor's last new value, epoch seconds
DELAY = HOUR  # VT's default safety delay
CYCLE = 5 * MINUTE
SENSOR = "sensor.outdoor"
A, B, C = "climate.a", "climate.b", "climate.c"


def room(entity_id: str = A, **changes: object) -> SafetyRoom:
    """A room over switches, heating at 60 % (above its safety minimum of 50 %), whose outdoor
    sensor is gone, last heard at ``T0``."""
    values: dict[str, object] = {
        "entity_id": entity_id,
        "thermostat": 1,
        "judged": True,
        "sensor": SENSOR,
        "sensor_gone": True,
        "outdoor_at": T0,
        "delay_s": DELAY,
        "minimum": 0.5,
        "cycle_s": CYCLE,
        "duty": 0.6,
        "heating": True,
        "off_by_safety": False,
    }
    return SafetyRoom(**(values | changes))  # type: ignore[arg-type]


class Day:
    """The rule followed over a day: each look hands the new watch to the next."""

    def __init__(self, *, start: SafetyWatch | None = None) -> None:
        self.watch = start or SafetyWatch()

    def look(self, at: float, *rooms: SafetyRoom) -> OutdoorSilence:
        self.watch, finding = follow(self.watch, rooms, at)
        return finding

    def cut(self, one: SafetyRoom) -> None:
        """VT's "start" for a room."""
        self.watch = cut_started(self.watch, one)


def counts(finding: OutdoorSilence) -> bool:
    return bool(finding.rooms)


def gone_for(day: Day, seconds: float, *rooms: SafetyRoom) -> OutdoorSilence:
    """The sensor first seen gone at ``T0``, then looked at again ``seconds`` later."""
    day.look(T0, *rooms)
    return day.look(T0 + seconds, *rooms)


# --- the names the plan and the contract give ------------------------------------------------


def test_the_shares_are_the_plans_half_and_one_and_a_half() -> None:
    assert EARLY_SHARE == 0.5
    assert STILL_SHARE == 1.5


def test_the_alarm_is_a_warning_named_outdoor_silent() -> None:
    assert AlarmKind.OUTDOOR_SILENT == "outdoor_silent"
    assert Level.WARNING == "warning"


# --- early: the sensor is plainly gone --------------------------------------------------------


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0.0, False), (DELAY / 2 - 1.0, False), (DELAY / 2, True), (DELAY / 2 + 1.0, True)],
    ids=["gone_just_now", "just_under_half", "at_half", "just_past_half"],
)
def test_early_the_warning_comes_at_half_the_delay_not_before(
    seconds: float, expected: bool
) -> None:
    finding = gone_for(Day(), seconds, room())
    assert counts(finding) is expected
    assert finding.judged is True
    if expected:
        assert finding.rooms == (A,)
        assert finding.held == ()  # VT has cut nothing yet
        assert finding.sensors == (SENSOR,)
        assert finding.since == T0


def test_early_once_on_it_stays_on_look_after_look_until_the_window_ends() -> None:
    day = Day()
    seen = {at: counts(day.look(T0 + at, room())) for at in range(0, int(DELAY + 2 * CYCLE), 60)}
    assert not any(seen[at] for at in seen if at < DELAY / 2)
    assert all(seen[at] for at in seen if at >= DELAY / 2)


@pytest.mark.parametrize(
    ("duty", "minimum", "expected"),
    [
        (0.4999, 0.5, False),
        (0.5, 0.5, True),
        (0.9, 0.5, True),
        (0.0, 0.5, False),
        (0.0, 0.0, False),  # a minimum of 0: a duty above 0 is still needed
        (0.01, 0.0, True),
        (1.0, 1.5, False),  # a minimum above 1 is kept: never met
        (1.0, 1.0, True),
        (0.6, float("nan"), False),
    ],
    ids=[
        "just_under_the_minimum",
        "at_the_minimum",
        "above",
        "no_duty",
        "no_duty_minimum_zero",
        "a_little_duty_minimum_zero",
        "minimum_above_one",
        "minimum_one_full_duty",
        "minimum_nan",
    ],
)
def test_early_the_duty_must_be_above_zero_and_reach_the_safety_minimum(
    duty: float, minimum: float, expected: bool
) -> None:
    finding = gone_for(Day(), DELAY / 2, room(duty=duty, minimum=minimum))
    assert counts(finding) is expected


@pytest.mark.parametrize("duty", [None, float("nan"), -0.2], ids=["none", "nan", "negative"])
def test_early_a_duty_not_known_or_not_a_share_is_no_warning(duty: float | None) -> None:
    for minimum in (0.5, 0.0):
        assert not counts(gone_for(Day(), DELAY / 2, room(duty=duty, minimum=minimum)))


def test_early_the_window_ends_at_the_delay_plus_two_cycles_and_stays_over() -> None:
    """VT has checked the room at least once by then: with no "start" the early warning ends by
    itself — whoever switched VT's outdoor check off sees it for less than an hour — and it stays
    off, hours later."""
    day = Day()
    assert counts(day.look(T0, room())) is False
    assert counts(day.look(T0 + DELAY + 2 * CYCLE - 1.0, room())) is True
    assert counts(day.look(T0 + DELAY + 2 * CYCLE + 1.0, room())) is False
    for hours in (2, 5, 12, 30):
        assert counts(day.look(T0 + hours * HOUR, room())) is False


def test_early_a_cycle_not_known_counts_as_no_cycle() -> None:
    day = Day()
    day.look(T0, room(cycle_s=None))
    assert counts(day.look(T0 + DELAY - 1.0, room(cycle_s=None))) is True
    assert counts(day.look(T0 + DELAY + 1.0, room(cycle_s=None))) is False


def test_early_needs_the_sensor_gone_for_half_the_delay_not_only_an_old_clock() -> None:
    """The clock is old, but the sensor read until a moment ago (it only stood still, or a
    reading was passed over): VT may well have checked the room already, and the plugin cannot
    tell a still sensor from a dead one — no early warning."""
    day = Day()
    old = T0 - 0.9 * DELAY  # the clock's age at the first look: 0.9 of the delay
    assert counts(day.look(T0, room(outdoor_at=old, sensor_gone=False))) is False
    assert counts(day.look(T0 + 60.0, room(outdoor_at=old))) is False  # gone for a minute
    assert counts(day.look(T0 + 120.0, room(outdoor_at=old))) is False


def test_early_a_sensor_back_for_a_moment_starts_the_half_delay_anew() -> None:
    day = Day()
    day.look(T0, room())
    assert counts(day.look(T0 + 1500.0, room(sensor_gone=False))) is False  # back, reads
    day.look(T0 + 1560.0, room())  # gone again
    assert counts(day.look(T0 + 2000.0, room())) is False  # 1800 s since T0, 440 s since gone
    assert counts(day.look(T0 + 1560.0 + DELAY / 2, room())) is True


def test_early_a_sensor_that_reads_is_never_an_early_warning() -> None:
    day = Day()
    day.look(T0, room(sensor_gone=False))
    for at in (DELAY / 2, DELAY, DELAY + CYCLE):
        assert counts(day.look(T0 + at, room(sensor_gone=False))) is False


# --- a hub lost: everything unavailable at once -----------------------------------------------


def test_a_hub_lost_the_warning_comes_at_half_the_delay_and_stays_through_vts_cut() -> None:
    """Everything unavailable at once: on at half the delay, still on when VT cuts the room (its
    duty falls to the safety rate, 10 %) and for hours after."""
    day = Day()
    day.look(T0, room())
    for at in range(60, int(8 * HOUR), 60):
        one = room()
        if at > DELAY:  # VT's check after the delay: its "start", the room at the safety rate
            if at == int(DELAY) + 60:
                day.cut(room(duty=0.6))
            one = room(duty=0.1)
        found = day.look(T0 + at, one)
        assert counts(found) is (at >= DELAY / 2), at
    assert found.rooms == (A,)
    assert found.held == (A,)
    assert found.sensors == (SENSOR,)
    assert found.since == T0


def test_a_start_from_the_rooms_own_clock_first_keeps_the_alarm_on_through_the_gap() -> None:
    """The room's thermometer ran out first, so VT's one "start" came before the outdoor clock
    was past the delay (VT's "or"; no second "start" follows, fact 3), the room at the safety
    rate. The warning, on since half the delay, goes on through the minutes before the outdoor
    clock is past the delay, and after (the plan's first test; read so: the early warning was on
    and nothing ended it)."""
    day = Day()
    day.look(T0, room())
    on = [counts(day.look(T0 + at, room())) for at in range(60, 3000, 60)]
    assert on[: int(DELAY / 2 / 60) - 1] == [False] * (int(DELAY / 2 / 60) - 1)
    day.cut(room())  # VT's "start", at 50 minutes
    low = room(duty=0.1)
    for at in range(3000, int(3 * HOUR), 60):
        assert counts(day.look(T0 + at, low)) is True, at


# --- cut: VT's "start" came for the room ------------------------------------------------------


def start_then_look(seconds: float, *, gone: bool) -> OutdoorSilence:
    """The room at a duty below its minimum (no early warning), VT's "start" given at the
    first look, looked at again ``seconds`` after the sensor's last value."""
    low = room(duty=0.1, sensor_gone=gone)
    day = Day()
    day.look(T0, room(duty=0.1, sensor_gone=False))  # gone only at the look judged: never early
    day.cut(low)
    return day.look(T0 + seconds, low)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(DELAY - 1.0, False), (DELAY, False), (DELAY + 1.0, True), (10 * HOUR, True)],
    ids=["just_under", "at_the_delay", "one_second_past", "much_later"],
)
def test_cut_with_the_sensor_gone_counts_one_second_past_the_delay(
    seconds: float, expected: bool
) -> None:
    finding = start_then_look(seconds, gone=True)
    assert counts(finding) is expected
    if expected:
        assert finding.rooms == (A,)
        assert finding.held == (A,)
        assert finding.sensors == (SENSOR,)
        assert finding.since == T0


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (DELAY + 1.0, False),
        (STILL_SHARE * DELAY - 1.0, False),
        (STILL_SHARE * DELAY, False),
        (STILL_SHARE * DELAY + 1.0, True),
        (6 * HOUR, True),
    ],
    ids=["past_the_delay", "just_under_1.5", "at_1.5", "one_second_past_1.5", "much_later"],
)
def test_cut_with_the_sensor_still_reading_waits_for_one_and_a_half_times_the_delay(
    seconds: float, expected: bool
) -> None:
    assert counts(start_then_look(seconds, gone=False)) is expected


@pytest.mark.parametrize("gone", [True, False], ids=["gone", "reads"])
def test_a_sensor_standing_still_with_no_start_is_no_alarm(gone: bool) -> None:
    """VT has not cut: a steady sensor — fog, a mild night — is no warning, however old its
    clock, and a gone one is past the early window."""
    day = Day()
    low = room(duty=0.1, sensor_gone=gone)
    day.look(T0, low)
    for hours in (2, 6, 24):
        assert counts(day.look(T0 + hours * HOUR, low)) is False


@pytest.mark.parametrize(
    ("gone", "seconds", "expected"),
    [(True, DELAY + 1.0, True), (False, 1.2 * DELAY, False), (False, 1.6 * DELAY, True)],
    ids=["gone", "reads_under_1.5", "reads_past_1.5"],
)
def test_a_room_off_with_vts_safety_reason_counts_as_cut_without_a_start(
    gone: bool, seconds: float, expected: bool
) -> None:
    """D6: the plugin was reloaded and missed VT's "start": a room off with VT's own safety
    reason (a safety rate of 0) counts as cut, by the same times."""
    off = room(sensor_gone=gone, heating=False, duty=0.0, off_by_safety=True)
    assert counts(gone_for(Day(), seconds, off)) is expected


def test_a_start_is_forgotten_when_the_outdoor_clock_moves() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert counts(day.look(T0 + 2 * HOUR, low)) is True
    new_value = replace(low, outdoor_at=T0 + 2 * HOUR + 30.0, sensor_gone=False)
    ended = day.look(T0 + 2 * HOUR + 31.0, new_value)
    assert counts(ended) is False  # at once, with the new value
    assert A not in day.watch.cuts
    # The sensor goes quiet again with no new start: nothing comes back by itself.
    again = replace(low, outdoor_at=new_value.outdoor_at)
    assert counts(day.look(T0 + 6 * HOUR, again)) is False


def test_a_start_is_forgotten_when_vt_hands_over_a_new_thermostat() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert day.watch.cuts[A] == CutMark(1, T0)
    assert counts(day.look(T0 + 2 * HOUR, low)) is True
    reloaded = replace(low, thermostat=2)
    assert counts(day.look(T0 + 2 * HOUR + 60.0, reloaded)) is False
    assert A not in day.watch.cuts


def test_cut_started_marks_the_thermostat_and_the_outdoor_clock_it_came_with() -> None:
    watch = cut_started(SafetyWatch(), room(thermostat=7, outdoor_at=T0 + 5.0))
    assert watch.cuts == {A: CutMark(7, T0 + 5.0)}
    assert watch.gone_since == {}


def test_cut_started_twice_is_one_mark_and_a_new_thermostat_replaces_it() -> None:
    once = cut_started(SafetyWatch(), room())
    twice = cut_started(once, room())
    assert twice.cuts == once.cuts
    other = cut_started(twice, room(thermostat=2, outdoor_at=T0 + 9.0))
    assert other.cuts == {A: CutMark(2, T0 + 9.0)}


def test_cut_started_for_two_rooms_keeps_each() -> None:
    watch = cut_started(cut_started(SafetyWatch(), room(A)), room(B, outdoor_at=T0 + 1.0))
    assert watch.cuts == {A: CutMark(1, T0), B: CutMark(1, T0 + 1.0)}


def test_cut_started_does_not_change_the_watch_it_is_given() -> None:
    before = SafetyWatch()
    cut_started(before, room())
    assert before == SafetyWatch()


@pytest.mark.parametrize("clock", [None, float("nan"), float("inf")], ids=["none", "nan", "inf"])
def test_cut_started_for_a_room_whose_clock_cannot_be_read_marks_nothing(
    clock: float | None,
) -> None:
    """Negative: VT's "start" came, but there is no outdoor clock to keep: no mark, no crash."""
    watch = cut_started(SafetyWatch(), room(outdoor_at=clock))
    assert watch.cuts == {}
    assert counts(follow(watch, [room(outdoor_at=clock)], T0 + 5 * HOUR)[1]) is False


def test_the_end_is_at_once_with_a_new_outdoor_value() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert counts(day.look(T0 + 3 * HOUR, low)) is True
    back = replace(low, outdoor_at=T0 + 3 * HOUR + 1.0, sensor_gone=False)
    assert counts(day.look(T0 + 3 * HOUR + 2.0, back)) is False


def test_vts_end_is_not_used_a_cut_room_that_heats_again_still_counts() -> None:
    """At a safety rate of 0 VT's "end" comes at every other check: the room is off, then heats
    for a cycle, then is cut again. Nothing ends the warning but a new outdoor value."""
    day = Day()
    cut_low = room(duty=0.0, heating=False, off_by_safety=True)
    heats = room(duty=0.6)  # between two checks: VT ended its safety mode, the room heats
    day.look(T0, heats)
    for step in range(0, 14):
        at = T0 + DELAY + 120.0 + step * 5 * MINUTE
        one = cut_low if step % 2 == 0 else heats
        day.cut(heats)  # VT's "start" each time it begins again
        found = day.look(at, one)
        assert found.rooms == (A,), step
        assert found.held == (A,), step
        assert found.since == T0


def test_a_safety_rate_of_zero_with_a_minimum_of_zero_the_room_off_all_the_time_counts() -> None:
    off = room(duty=0.0, minimum=0.0, heating=False, off_by_safety=True)
    day = Day()
    day.look(T0, off)
    assert counts(day.look(T0 + 100.0, off)) is False  # the clock is not past the delay
    found = day.look(T0 + DELAY + 1.0, off)
    assert found.rooms == (A,)
    assert found.held == (A,)


# --- rooms that do not count ------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [{"judged": False}, {"heating": False}, {"heating": False, "duty": None}],
    ids=["over_climates", "window_open_or_user_off_or_cooling", "off_without_a_duty"],
)
def test_a_room_that_is_not_judged_or_is_off_for_another_reason_does_not_count(
    changes: dict[str, object],
) -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    off = replace(low, **changes)
    found = day.look(T0 + 3 * HOUR, off)
    assert found.rooms == ()
    assert found.held == ()
    assert found.sensors == ()
    assert found.since is None


def test_a_room_over_climates_never_counts_gone_started_or_old() -> None:
    day = Day()
    climate = room(judged=False)
    day.look(T0, climate)
    day.cut(climate)
    assert counts(day.look(T0 + 5 * HOUR, climate)) is False
    assert counts(day.look(T0 + DELAY / 2, climate)) is False


def test_a_window_opened_while_cut_then_closed_counts_again_the_start_is_kept() -> None:
    """The room does not count while it is off for another reason than VT's safety; the start
    is kept, so after the window closes — also between two checks of VT, with no new "start" —
    it counts again."""
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert counts(day.look(T0 + 2 * HOUR, low)) is True
    window = replace(low, heating=False, duty=0.0)
    assert counts(day.look(T0 + 2 * HOUR + 60.0, window)) is False
    assert A in day.watch.cuts
    assert counts(day.look(T0 + 2 * HOUR + 120.0, window)) is False
    assert counts(day.look(T0 + 2 * HOUR + 180.0, low)) is True


def test_power_shedding_keeps_the_room_cut() -> None:
    """VT's power preset: the room still heats by mode, its duty 0."""
    day = Day()
    day.look(T0, room())
    day.cut(room())
    shedding = room(duty=0.0)
    assert day.look(T0 + 2 * HOUR, shedding).rooms == (A,)


def test_the_user_switching_the_room_off_stops_it_counting_and_on_again_counts_it() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert counts(day.look(T0 + 2 * HOUR, low)) is True
    assert counts(day.look(T0 + 2 * HOUR + 30.0, replace(low, heating=False, duty=None))) is False
    assert counts(day.look(T0 + 2 * HOUR + 60.0, low)) is True


def test_early_a_room_cooling_or_off_is_no_warning() -> None:
    assert not counts(gone_for(Day(), DELAY / 2, room(heating=False)))
    assert not counts(gone_for(Day(), DELAY / 2, room(judged=False)))


# --- the finding over several rooms and sensors ----------------------------------------------


def test_the_finding_is_sorted_and_names_each_sensor_once() -> None:
    day = Day()
    rooms = [room(B), room(A), room(C)]
    day.look(T0, *rooms)
    found = day.look(T0 + DELAY / 2, *rooms)
    assert found.rooms == (A, B, C)
    assert found.sensors == (SENSOR,)
    assert found.held == ()


def test_the_oldest_outdoor_clock_among_the_rooms_that_count() -> None:
    day = Day()
    rooms = [room(A, outdoor_at=T0 + 10.0), room(B, outdoor_at=T0), room(C, outdoor_at=T0 - 99.0)]
    # C's clock is the oldest, but it heats at a duty under its minimum: it does not count.
    rooms[2] = replace(rooms[2], duty=0.1)
    day.look(T0 + 10.0, *rooms)
    found = day.look(T0 + 10.0 + DELAY / 2, *rooms)
    assert found.rooms == (A, B)
    assert found.since == T0


def test_two_sensors_one_gone_names_only_its_rooms() -> None:
    day = Day()
    dead = room(A, sensor="sensor.out_dead")
    live = room(B, sensor="sensor.out_live", sensor_gone=False, outdoor_at=T0 + 100.0)
    day.look(T0, dead, live)
    found = day.look(T0 + DELAY / 2, dead, live)
    assert found.rooms == (A,)
    assert found.sensors == ("sensor.out_dead",)


def test_two_sensors_both_gone_are_both_named_sorted() -> None:
    day = Day()
    one = room(A, sensor="sensor.out_b")
    two = room(B, sensor="sensor.out_a")
    day.look(T0, one, two)
    found = day.look(T0 + DELAY / 2, one, two)
    assert found.rooms == (A, B)
    assert found.sensors == ("sensor.out_a", "sensor.out_b")


def test_a_room_early_and_another_cut_are_told_apart_in_held() -> None:
    day = Day()
    early = room(A)
    cut = room(B, duty=0.1)
    day.look(T0, early, cut)
    day.cut(cut)
    found = day.look(T0 + DELAY + 1.0, early, cut)
    assert found.rooms == (A, B)
    assert found.held == (B,)


def test_one_room_reloaded_while_another_is_cut_the_alarm_stays_on() -> None:
    day = Day()
    cut = room(A, duty=0.1)
    other = room(B, duty=0.1)
    day.look(T0, cut, other)
    day.cut(cut)
    day.cut(other)
    assert day.look(T0 + 2 * HOUR, cut, other).rooms == (A, B)
    # B is reloaded: a new thermostat, its clock set to "now" (the sensor is gone: unavailable).
    now = T0 + 2 * HOUR + 60.0
    reloaded = replace(other, thermostat=2, outdoor_at=now)
    found = day.look(now, cut, reloaded)
    assert found.rooms == (A,)
    assert found.held == (A,)
    assert B not in day.watch.cuts


def test_vt_reloaded_with_the_sensor_still_gone_is_off_and_on_again_at_half_the_delay() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert counts(day.look(T0 + 2 * HOUR, low)) is True
    reload_at = T0 + 2 * HOUR + 60.0
    fresh = room(thermostat=2, outdoor_at=reload_at)  # a new thermostat, its clocks at "now"
    assert counts(day.look(reload_at, fresh)) is False
    assert counts(day.look(reload_at + DELAY / 2 - 1.0, fresh)) is False
    assert counts(day.look(reload_at + DELAY / 2, fresh)) is True


def test_vt_reloaded_with_the_sensor_standing_still_and_acting_at_its_first_check_is_on() -> None:
    """The sensor reads: the reloaded room takes the state's own, old time (fact 5), VT cuts it
    at its first check — its "start" — and the clock is far past 1.5 times the delay."""
    day = Day()
    old = T0 - 2 * HOUR
    standing = room(thermostat=2, outdoor_at=old, sensor_gone=False, duty=0.1)
    assert counts(day.look(T0, standing)) is False  # no start yet
    day.cut(standing)
    found = day.look(T0 + 30.0, standing)
    assert found.rooms == (A,)
    assert found.held == (A,)
    assert found.since == old


# --- a weather service, a summer day, an evening ----------------------------------------------


@pytest.mark.parametrize("period_min", [55, 58, 60, 62, 64])
def test_a_weather_service_that_refreshes_every_55_to_64_minutes_never_warns(
    period_min: int,
) -> None:
    """The sensor reads, a new value each ``period_min`` minutes; VT cuts the room each time its
    clock passes the delay (60 minutes) — a "start" — and the new value ends it: no alarm in
    eight hours, though the room is cut over and over."""
    day = Day()
    period = period_min * MINUTE
    outdoor_at = T0
    for at in range(0, int(8 * HOUR), 60):
        now = T0 + at
        while now - outdoor_at >= period:
            outdoor_at += period
        one = room(sensor_gone=False, outdoor_at=outdoor_at, duty=0.6)
        if now - outdoor_at > DELAY and one.outdoor_at not in {
            mark.outdoor_at for mark in day.watch.cuts.values()
        }:
            day.cut(one)  # VT's "start" at its check, past the delay
        found = day.look(now, one)
        assert counts(found) is False, (period_min, at)


def test_gone_with_every_room_at_zero_on_a_summer_day_is_no_alarm() -> None:
    day = Day()
    idle = room(duty=0.0, heating=True)
    day.look(T0, idle)
    for hours in (0.5, 1, 2, 6, 12):
        assert counts(day.look(T0 + hours * HOUR, idle)) is False


def test_gone_in_the_evening_with_demand_only_in_the_morning_is_on_with_vts_start() -> None:
    day = Day()
    idle = room(duty=0.0, heating=True)
    day.look(T0, idle)
    assert counts(day.look(T0 + 10 * HOUR, idle)) is False
    wants = room(duty=0.8)
    # The demand is back, VT has not checked yet: the early window is long over.
    assert counts(day.look(T0 + 10 * HOUR + 30.0, wants)) is False
    day.cut(wants)  # VT's check: its "start"
    found = day.look(T0 + 10 * HOUR + 60.0, wants)
    assert found.rooms == (A,)
    assert found.held == (A,)


# --- the finding where nothing can be read ----------------------------------------------------


def test_no_room_at_all_is_not_judged() -> None:
    watch, found = follow(SafetyWatch(), [], T0)
    assert found == OutdoorSilence(judged=False)
    assert watch == SafetyWatch()


def test_rooms_none_of_which_can_be_read_are_not_judged() -> None:
    unreadable = [room(A, outdoor_at=None), room(B, outdoor_at=float("nan"))]
    _, found = follow(SafetyWatch(), unreadable, T0 + HOUR)
    assert found.judged is False
    assert found.rooms == ()


def test_one_readable_room_among_unreadable_ones_is_judged() -> None:
    mixed = [room(A, outdoor_at=None), room(B, sensor_gone=False, duty=0.1)]
    _, found = follow(SafetyWatch(), mixed, T0 + HOUR)
    assert found.judged is True
    assert found.rooms == ()


def test_a_finding_with_nothing_to_tell_has_empty_tuples_and_no_time() -> None:
    _, found = follow(SafetyWatch(), [room(sensor_gone=False, duty=0.1)], T0)
    assert found == OutdoorSilence(judged=True, rooms=(), held=(), sensors=(), since=None)


# --- the watch --------------------------------------------------------------------------------


def test_follow_does_not_change_the_watch_it_is_given() -> None:
    watch = cut_started(SafetyWatch(), room())
    cuts, gone = dict(watch.cuts), dict(watch.gone_since)
    follow(watch, [room()], T0 + 3 * HOUR)
    follow(watch, [room(sensor_gone=False, outdoor_at=T0 + 5.0)], T0 + 3 * HOUR)
    assert (dict(watch.cuts), dict(watch.gone_since)) == (cuts, gone)


def test_a_room_removed_or_renamed_while_cut_is_no_more_named_and_forgotten() -> None:
    day = Day()
    low = room(duty=0.1)
    day.look(T0, low)
    day.cut(low)
    assert day.look(T0 + 2 * HOUR, low).rooms == (A,)
    renamed = replace(low, entity_id="climate.renamed")
    found = day.look(T0 + 2 * HOUR + 60.0, renamed)
    assert found.rooms == ()
    assert A not in day.watch.cuts
    # It cannot come back by its old name from a mark it no longer has.
    assert day.look(T0 + 2 * HOUR + 120.0, low).rooms == ()


def test_a_sensor_no_room_names_any_more_is_forgotten() -> None:
    day = Day()
    day.look(T0, room())
    assert SENSOR in day.watch.gone_since
    day.look(T0 + 60.0, room(sensor="sensor.other"))
    assert SENSOR not in day.watch.gone_since
    day.look(T0 + 120.0)
    assert dict(day.watch.gone_since) == {}


def test_a_sensor_that_reads_again_is_forgotten_as_gone() -> None:
    day = Day()
    day.look(T0, room())
    day.look(T0 + 60.0, room(sensor_gone=False))
    assert SENSOR not in day.watch.gone_since


def test_gone_since_is_the_first_look_that_saw_it_gone_and_is_kept() -> None:
    day = Day()
    day.look(T0 + 10.0, room())
    day.look(T0 + 500.0, room())
    assert day.watch.gone_since[SENSOR] == T0 + 10.0


# --- wrong input: each leaves the room out and raises no alarm -------------------------------


def fires(**changes: object) -> bool:
    """The early scenario that is on with valid input (half the delay), with ``changes``."""
    return counts(gone_for(Day(), DELAY / 2, room(**changes)))


def cut_fires(**changes: object) -> bool:
    """The cut scenario that is on with valid input (a start, 2 hours past), with ``changes``."""
    low = room(duty=0.1, **changes)
    day = Day()
    day.look(T0, low)
    day.cut(low)
    return counts(day.look(T0 + 2 * HOUR, low))


def test_the_scenarios_fire_with_valid_input() -> None:
    assert fires() is True
    assert cut_fires() is True


NOT_A_CLOCK = [None, float("nan"), float("inf"), float("-inf")]


@pytest.mark.parametrize("clock", NOT_A_CLOCK, ids=["none", "nan", "inf", "minus_inf"])
def test_an_outdoor_clock_that_cannot_be_read_leaves_the_room_out(clock: float | None) -> None:
    assert fires(outdoor_at=clock) is False
    assert cut_fires(outdoor_at=clock) is False


def test_an_outdoor_clock_in_the_future_counts_as_now() -> None:
    """Its age is 0: no early warning, and no cut is past its delay."""
    ahead = T0 + 10 * HOUR
    day = Day()
    one = room(outdoor_at=ahead)
    day.look(T0, one)
    day.cut(one)
    for at in (T0 + DELAY / 2, T0 + 2 * HOUR, ahead):
        assert counts(day.look(at, one)) is False


@pytest.mark.parametrize(
    "delay",
    [None, 0.0, -60.0, float("nan"), float("-inf")],
    ids=["none", "0", "neg", "nan", "-inf"],
)
def test_a_delay_missing_zero_negative_or_not_a_number_leaves_the_room_out(
    delay: float | None,
) -> None:
    """VT checks nothing with no delay: no default of 60 minutes is made up for it."""
    assert fires(delay_s=delay) is False
    assert cut_fires(delay_s=delay) is False


@pytest.mark.parametrize("minimum", [float("nan"), 1.5, 2.0], ids=["nan", "above_1", "2"])
def test_a_minimum_not_a_number_or_above_one_gives_no_early_warning(minimum: float) -> None:
    assert fires(minimum=minimum) is False


@pytest.mark.parametrize("cycle", [float("nan"), -300.0, float("-inf")], ids=["nan", "neg", "-inf"])
def test_a_cycle_that_is_not_a_length_gives_no_warning_long_past_the_delay(cycle: float) -> None:
    """Whatever the window's end, hours past the delay the early warning is over — and it did not
    crash getting there."""
    day = Day()
    day.look(T0, room(cycle_s=cycle))
    assert counts(day.look(T0 + 3 * DELAY, room(cycle_s=cycle))) is False


def test_a_sensor_not_named_is_never_named_in_the_finding() -> None:
    day = Day()
    nameless = room(sensor=None, sensor_gone=False, duty=0.1)
    day.look(T0, nameless)
    day.cut(nameless)
    found = day.look(T0 + 5 * HOUR, nameless)
    assert all(isinstance(name, str) for name in found.sensors)
    # A gone sensor with no name is a contradiction: the more cautious reading is no warning.
    assert counts(gone_for(Day(), DELAY / 2, room(sensor=None))) is False


def test_a_room_given_twice_is_counted_once() -> None:
    day = Day()
    day.look(T0, room(), room())
    found = day.look(T0 + DELAY / 2, room(), room())
    assert found.rooms == (A,)
    assert found.sensors == (SENSOR,)


def test_a_room_that_heats_and_is_off_by_safety_at_once_does_not_crash_and_counts_when_cut() -> (
    None
):
    day = Day()
    odd = room(heating=True, off_by_safety=True, duty=0.0)
    day.look(T0, odd)
    found = day.look(T0 + DELAY + 1.0, odd)
    assert found.rooms in ((A,), ())  # contradictory input: no crash is the assertion
    assert found.judged is True


def test_rooms_may_come_as_any_iterable() -> None:
    def generate() -> Iterable[SafetyRoom]:
        yield room(A)
        yield room(B)

    _, found = follow(SafetyWatch(), generate(), T0)
    assert found.judged is True


def test_a_clock_set_back_is_no_crash_and_no_alarm_and_the_rule_recovers() -> None:
    day = Day()
    day.look(T0, room())
    assert counts(day.look(T0 + 3000.0, room())) is True
    assert counts(day.look(T0 - 5 * HOUR, room())) is False  # now before the outdoor clock
    assert counts(day.look(T0 + 100.0, room())) is False
    assert counts(day.look(T0 + 2 * HOUR, room())) is False  # past the window, no start
    low = room(duty=0.1)
    day.cut(low)
    assert counts(day.look(T0 + 2 * HOUR + 60.0, low)) is True


@pytest.mark.parametrize("bad", [float("nan"), float("inf")], ids=["nan", "inf"])
def test_a_now_that_is_no_number_does_not_poison_the_watch(bad: float) -> None:
    day = Day()
    day.look(T0, room())
    day.look(bad, room())  # no crash
    assert counts(day.look(T0 + 100.0, room())) is False
    assert counts(day.look(T0 + DELAY / 2, room())) is True


# --- the alarm the finding becomes (core.alarms.outdoor_silent) -------------------------------

NOW = T0 + 5 * HOUR


def test_the_alarm_is_on_as_a_warning_while_a_room_counts_with_the_oldest_clock() -> None:
    finding = OutdoorSilence(True, (A,), (), (SENSOR,), T0)
    alarm = outdoor_silent(finding, NOW, None)
    assert (alarm.kind, alarm.active, alarm.level) == (
        AlarmKind.OUTDOOR_SILENT,
        True,
        Level.WARNING,
    )
    assert alarm.since == T0
    assert alarm.known_at == NOW


def test_the_alarm_is_off_where_the_rooms_are_judged_and_none_counts() -> None:
    alarm = outdoor_silent(OutdoorSilence(True), NOW, None)
    assert (alarm.active, alarm.level, alarm.reason) == (False, None, None)
    assert alarm.known_at == NOW


def test_the_alarm_is_unknown_where_no_room_can_be_read() -> None:
    alarm = outdoor_silent(OutdoorSilence(False), NOW, None)
    assert (alarm.active, alarm.reason) == (None, NO_ZONE_DATA)


def test_the_alarm_is_unknown_where_the_look_itself_failed() -> None:
    alarm = outdoor_silent(None, NOW, None)
    assert (alarm.active, alarm.reason) == (None, UNKNOWN_INPUT)


@pytest.mark.parametrize("silence", [None, OutdoorSilence(False)], ids=["failed", "unreadable"])
def test_a_look_that_cannot_judge_holds_the_last_state_for_an_hour_then_unknown(
    silence: OutdoorSilence | None,
) -> None:
    """S-16, as every alarm: held through the gap, never "OK" for want of data."""
    on = outdoor_silent(OutdoorSilence(True, (A,), (A,), (SENSOR,), T0), NOW, None)
    held = outdoor_silent(silence, NOW + UNKNOWN_HOLD_S - 1.0, on)
    assert (held.active, held.reason) == (True, HELD)
    over = outdoor_silent(silence, NOW + UNKNOWN_HOLD_S, on)
    assert over.active is None
    assert over.reason in (NO_ZONE_DATA, UNKNOWN_INPUT)


def test_a_warning_that_was_off_stays_off_while_held_and_is_never_on_for_want_of_data() -> None:
    off = outdoor_silent(OutdoorSilence(True), NOW, None)
    held = outdoor_silent(None, NOW + 600.0, off)
    assert held.active is False
