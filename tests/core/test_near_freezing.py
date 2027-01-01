"""W67: which rooms are near freezing, and which of them may lift the limits
(``core/near_freezing.py``), pure.

Written from ``docs/en/development/plans/plan-w67-limits-near-freezing.md`` (F1, F2's first half and
the "Interfaces"), never from the code. A room begins to be near freezing at a real reading below
7 °C and stops at 9 °C or more; only a real reading says either — fresh, plausible and trusted, or
measured by VT less than an hour ago; with none, what was known stays for an hour since the last
one. The watches are followed for every room, those that keep the limits too; the rooms that may
lift the limits are the near ones that ask, are not outside the boiler and are not on the list.
Whether their own way is open is the guard's to judge (``test_valve_guard_near_freezing.py``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.near_freezing import (
    FROST_BELOW,
    FROST_RELEASE,
    FrostWatch,
    follow_near_freezing,
    lifting_rooms,
    told_near,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardConfig, GuardRoom

from .test_valve_guard import CFG, HOUR, MIN, T0, room, valve

MAX_AGE_S = 900.0
NEAR, NOT_NEAR = True, False

type Watches = Mapping[str, FrostWatch]


def zone(temperature: Any, now: float, zone_id: str = "cold", **kw: Any) -> ZoneState:
    """A room VT has started, read now and trusted; ``room_sensor_lost=True``: not trusted."""
    kw.setdefault("reported_at", now)
    kw.setdefault("heating_enabled", True)
    return ZoneState(zone_id, temperature=temperature, **kw)


def follow(
    previous: Watches,
    zones: Sequence[ZoneState],
    now: float,
    *,
    option: GuardConfig | None = CFG,
    max_age_s: float | None = MAX_AGE_S,
) -> dict[str, FrostWatch]:
    return follow_near_freezing(previous, option, zones, now, max_age_s=max_age_s)


def near(watches: Watches, zone_id: str = "cold") -> bool:
    return watches[zone_id].near


def only(*rooms: str) -> dict[str, FrostWatch]:
    return {name: FrostWatch(near=True, read_at=T0 - 60.0) for name in rooms}


# --- the numbers ---------------------------------------------------------------------------------


def test_the_numbers_are_the_plans() -> None:
    assert (FROST_BELOW, FROST_RELEASE) == (7.0, 9.0)
    assert FrostWatch() == FrostWatch(near=False, read_at=None)
    assert FrostWatch().near is False
    assert FrostWatch().read_at is None


# --- F1: the edges, up and down ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("temperature", "expected"),
    [
        (-30.0, NEAR),
        (0.0, NEAR),
        (6.9, NEAR),
        (7.0, NOT_NEAR),  # equal is equal: 7.0 is not below
        (7.1, NOT_NEAR),
        (8.0, NOT_NEAR),  # a start at 8 °C: nothing known before, so not near
        (8.9, NOT_NEAR),
        (9.0, NOT_NEAR),
        (20.0, NOT_NEAR),
        (45.0, NOT_NEAR),
    ],
)
def test_from_nothing_known_only_a_reading_below_7_is_near(temperature, expected) -> None:
    watches = follow({}, [zone(temperature, T0)], T0)
    assert near(watches) is expected
    assert watches["cold"].read_at == T0  # a real reading, read now


def test_up_and_down_a_room_is_near_from_below_7_until_9() -> None:
    """Between 7 and 9 °C it stays as it was, the way it got there."""
    temperatures = [
        (6.9, NEAR),
        (7.0, NEAR),
        (7.1, NEAR),
        (8.9, NEAR),
        (9.0, NOT_NEAR),
        (8.9, NOT_NEAR),
        (7.1, NOT_NEAR),
        (7.0, NOT_NEAR),
        (6.9, NEAR),
        (9.5, NOT_NEAR),
        (6.0, NEAR),
    ]
    watches: Watches = {}
    for index, (temperature, expected) in enumerate(temperatures):
        now = T0 + 10.0 * index
        watches = follow(watches, [zone(temperature, now)], now)
        assert near(watches) is expected, (index, temperature)


def test_a_reading_turned_from_fahrenheit_with_its_floating_point_is_not_below_7_or_9() -> None:
    """Equal is equal: 44.6 °F and 48.2 °F are 7 and 9 °C."""
    dust = 1e-12
    assert near(follow({}, [zone(7.0 - dust, T0)], T0)) is NOT_NEAR
    assert near(follow(only("cold"), [zone(9.0 - dust, T0)], T0)) is NOT_NEAR


# --- F1: a reading that is real ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("minutes", "expected"), [(0, NEAR), (10, NEAR), (59, NEAR), (60, NOT_NEAR), (61, NOT_NEAR)]
)
def test_a_reading_not_trusted_counts_while_vt_measured_it_less_than_an_hour_ago(
    minutes, expected
) -> None:
    """A restart or a short safety mode does not hide a cold room: 6 °C, VT measured it then, and
    nothing known before. An hour or more ago is no real reading: nothing is known."""
    lost = {"room_sensor_lost": True, "temperature_at": T0 - minutes * MIN}
    assert near(follow({}, [zone(6.0, T0, **lost)], T0)) is expected


def test_a_reading_not_trusted_and_measured_less_than_an_hour_ago_says_9_as_well() -> None:
    lost = {"room_sensor_lost": True, "temperature_at": T0 - 10 * MIN}
    assert near(follow(only("cold"), [zone(9.0, T0, **lost)], T0)) is NOT_NEAR
    assert near(follow(only("cold"), [zone(8.0, T0, **lost)], T0)) is NEAR


@pytest.mark.parametrize("measured", [None, T0 - 3 * HOUR, T0 - HOUR])
def test_a_reading_not_trusted_and_not_measured_lately_is_no_reading(measured) -> None:
    """Not 6 °C and not 9 °C: a room whose thermometer is not trusted and whose last measurement
    is old says nothing; with nothing known before it is not near."""
    lost = {"room_sensor_lost": True, "temperature_at": measured}
    assert near(follow({}, [zone(6.0, T0, **lost)], T0)) is NOT_NEAR
    held = follow(only("cold"), [zone(9.5, T0, **lost)], T0)
    assert near(held) is NEAR  # nothing says 9 °C: what was known stays, for an hour


def test_a_reading_not_fresh_is_no_reading() -> None:
    """Read more than ``max_age_s`` ago: no reading now; without a longest age it is fresh."""
    stale = {"reported_at": T0 - MAX_AGE_S - 1.0}
    assert near(follow({}, [zone(3.0, T0, **stale)], T0)) is NOT_NEAR
    assert near(follow(only("cold"), [zone(20.0, T0, **stale)], T0)) is NEAR
    assert near(follow({}, [zone(3.0, T0, **stale)], T0, max_age_s=None)) is NEAR
    never = {"reported_at": None}
    assert near(follow({}, [zone(3.0, T0, **never)], T0, max_age_s=None)) is NOT_NEAR


JUNK = [
    pytest.param(None, id="no temperature"),
    pytest.param(math.nan, id="no number"),
    pytest.param(math.inf, id="infinite"),
    pytest.param(-math.inf, id="minus infinite"),
    pytest.param(-31.0, id="-31, a broken sensor"),
    pytest.param(46.0, id="46, a broken sensor"),
    pytest.param(1000.0, id="1000"),
    pytest.param(True, id="a flag"),
    pytest.param("3.0", id="a text"),
    pytest.param(10**400, id="an integer too large"),
]


@pytest.mark.parametrize("temperature", JUNK)
def test_a_reading_that_is_no_room_temperature_is_no_reading(temperature) -> None:
    """From nothing known it is not near; what was known stays for the hour; and it never says 9."""
    assert near(follow({}, [zone(temperature, T0)], T0)) is NOT_NEAR
    assert near(follow(only("cold"), [zone(temperature, T0)], T0)) is NEAR


@pytest.mark.parametrize("temperature", [-30.0, 45.0])
def test_the_plausible_range_is_taken_whole(temperature) -> None:
    """−30 and 45 °C are readings (−30 is near, 45 ends it)."""
    assert near(follow({}, [zone(temperature, T0)], T0)) is (temperature < 7.0)


# --- F1: the hour --------------------------------------------------------------------------------


def test_with_no_reading_what_was_known_stays_for_an_hour_since_the_last_one() -> None:
    """Near at 3 °C at T0, then the thermometer is gone: near up to 3599 s, not from 3600 s."""
    watches = follow({}, [zone(3.0, T0)], T0)
    gone = {"temperature": None}
    for passed in (10.0, 1800.0, HOUR - 1.0):
        watches = follow(watches, [zone(gone["temperature"], T0 + passed)], T0 + passed)
        assert near(watches) is NEAR, passed
    watches = follow(watches, [zone(None, T0 + HOUR)], T0 + HOUR)
    assert near(watches) is NOT_NEAR
    watches = follow(watches, [zone(None, T0 + HOUR + 1.0)], T0 + HOUR + 1.0)
    assert near(watches) is NOT_NEAR


def test_the_hour_is_counted_from_the_last_real_reading_not_from_the_first_silence() -> None:
    """A real reading in between starts it anew."""
    watches = follow({}, [zone(3.0, T0)], T0)
    watches = follow(watches, [zone(None, T0 + 3000.0)], T0 + 3000.0)
    watches = follow(watches, [zone(4.0, T0 + 3010.0)], T0 + 3010.0)
    for passed in (3010.0 + 10.0, 3010.0 + HOUR - 1.0):
        watches = follow(watches, [zone(None, T0 + passed)], T0 + passed)
        assert near(watches) is NEAR, passed
    watches = follow(watches, [zone(None, T0 + 3010.0 + HOUR)], T0 + 3010.0 + HOUR)
    assert near(watches) is NOT_NEAR


def test_after_the_hour_a_reading_between_7_and_9_does_not_bring_the_room_back() -> None:
    """Nothing is known then: 8 °C is not near, only a reading below 7 begins it."""
    watches = follow(only("cold"), [zone(None, T0 + HOUR)], T0 + HOUR)
    watches = follow(watches, [zone(8.0, T0 + HOUR + 10.0)], T0 + HOUR + 10.0)
    assert near(watches) is NOT_NEAR
    watches = follow(watches, [zone(6.9, T0 + HOUR + 20.0)], T0 + HOUR + 20.0)
    assert near(watches) is NEAR


def test_the_thermometer_that_is_gone_for_an_hour_of_measurement_gives_it_back() -> None:
    """A thermometer that turns unavailable while VT's last measurement was at T0: the reading
    still counts for the hour VT measured it, and after it the limits are not held off any more."""
    watches = follow({}, [zone(3.0, T0)], T0)
    for passed in range(60, int(HOUR) - 59, 60):
        lost = {"room_sensor_lost": True, "temperature_at": T0}
        watches = follow(watches, [zone(3.0, T0 + passed, **lost)], T0 + passed)
        assert near(watches) is NEAR, passed
    for passed in range(int(HOUR) + 60, int(HOUR) + 121, 60):
        lost = {"room_sensor_lost": True, "temperature_at": T0}
        watches = follow(watches, [zone(3.0, T0 + passed, **lost)], T0 + passed)
    assert near(watches) is NOT_NEAR


def test_the_clock_set_back_counts_from_now() -> None:
    """A time later than now counts as now: the hour is never longer than an hour, and never ends
    at once."""
    future = {"cold": FrostWatch(near=True, read_at=T0 + 5 * HOUR)}
    watches = follow(future, [zone(None, T0)], T0)
    assert near(watches) is NEAR
    for passed in (10.0, HOUR - 1.0):
        watches = follow(watches, [zone(None, T0 + passed)], T0 + passed)
        assert near(watches) is NEAR, passed
    watches = follow(watches, [zone(None, T0 + HOUR)], T0 + HOUR)
    assert near(watches) is NOT_NEAR


def test_a_start_at_6_degrees_with_the_measurement_older_than_the_start_is_near() -> None:
    """After a restart VT has not measured since the plugin began: not trusted, but measured ten
    minutes before — a cold room is not hidden."""
    restarted = zone(6.0, T0, room_sensor_lost=True, temperature_at=T0 - 10 * MIN)
    assert near(follow({}, [restarted], T0)) is NEAR


# --- F1: rooms, the option ---------------------------------------------------------------------


def test_a_room_not_among_the_zones_keeps_its_watch_for_its_hour_and_is_then_dropped() -> None:
    before = {"gone": FrostWatch(near=True, read_at=T0 - 100.0)}
    assert near(follow(before, [], T0), "gone") is NEAR
    assert near(follow(before, [], T0 + HOUR - 101.0), "gone") is NEAR
    assert "gone" not in follow(before, [], T0 + HOUR)
    assert "gone" not in follow(before, [], T0 + 2 * HOUR)


def test_no_zone_at_all_and_nothing_known_gives_nothing_near() -> None:
    assert not any(watch.near for watch in follow({}, [], T0).values())


def test_every_room_is_followed_the_ones_that_keep_the_limits_too() -> None:
    """The diagnostics tell them all."""
    option = replace(CFG, frost_kept=("garage",))
    zones = [zone(3.0, T0, "garage"), zone(3.0, T0, "cold"), zone(20.0, T0, "hall")]
    watches = follow({}, zones, T0, option=option)
    assert {name: watch.near for name, watch in watches.items()} == {
        "garage": NEAR,
        "cold": NEAR,
        "hall": NOT_NEAR,
    }


def test_each_room_has_its_own_watch() -> None:
    zones = [zone(3.0, T0, "a"), zone(9.0, T0, "b"), zone(8.0, T0, "c")]
    watches = follow({"b": FrostWatch(near=True, read_at=T0 - 1.0)}, zones, T0)
    assert [near(watches, name) for name in "abc"] == [NEAR, NOT_NEAR, NOT_NEAR]


@pytest.mark.parametrize(
    "option",
    [
        None,
        replace(CFG, on=False),
        replace(CFG, start=math.nan),
        replace(CFG, start=10.0),
        replace(CFG, stop=CFG.start),
        replace(CFG, wait_min=0),
        replace(CFG, opening_min="3"),
    ],
    ids=["none", "off", "start nan", "start low", "stop as start", "wait zero", "opening a text"],
)
def test_with_the_limit_off_or_unusable_nothing_is_followed_and_nothing_lifts(option) -> None:
    zones = [zone(3.0, T0)]
    assert follow(only("cold"), zones, T0, option=option) == {}
    rooms = [room("cold", valve("cold-v", 10))]
    assert lifting_rooms(only("cold"), option, rooms) == ()


# --- same now twice, never raises ----------------------------------------------------------------


@pytest.mark.parametrize("temperature", [None, 3.0, 6.9, 7.0, 8.0, 9.0, 20.0, math.nan, "x"])
@pytest.mark.parametrize("before", [{}, only("cold"), {"cold": FrostWatch(False, T0 - HOUR)}])
@pytest.mark.parametrize("extra", [{}, {"room_sensor_lost": True, "temperature_at": T0 - MIN}])
def test_the_same_now_twice_gives_the_same_answer(temperature, before, extra) -> None:
    """Control judges a step that ends a burn twice."""
    zones = [zone(temperature, T0, **extra)]
    once = follow(before, zones, T0)
    assert follow(once, zones, T0) == once


@pytest.mark.parametrize("now", [0.0, -1.0, T0, 1e12])
def test_nothing_raises_whatever_the_clock_the_reading_or_the_watch(now: float) -> None:
    futures = {"cold": FrostWatch(near=True, read_at=now + 10 * MIN)}
    pasts = {"cold": FrostWatch(near=True, read_at=now - 10 * HOUR)}
    unseen = {"cold": FrostWatch(near=False, read_at=None)}
    odd = {"cold": FrostWatch(near=True, read_at=math.nan)}
    for param in JUNK:
        for before in ({}, futures, pasts, unseen, odd):
            found = follow(before, [zone(param.values[0], now)], now)
            assert set(found) <= {"cold"}
    for temperature in (None, 3.0, 8.0, 20.0):
        for before in ({}, futures, pasts, unseen):
            found = follow(before, [zone(temperature, now)], now)
            assert set(found) == {"cold"}


# --- F2, first half: the rooms that may lift the limits ------------------------------------------


def rooms_of(*specs: tuple[str, dict[str, Any]]) -> list[GuardRoom]:
    return [room(name, valve(f"{name}-v", 10), **kw) for name, kw in specs]


def lifting(watches: Watches, rooms: Sequence[GuardRoom], option: GuardConfig | None = CFG):
    return lifting_rooms(watches, option, rooms)


def test_a_room_near_freezing_that_asks_may_lift_the_limits() -> None:
    assert lifting(only("cold"), rooms_of(("cold", {"asks": True}))) == ("cold",)


def test_a_room_that_does_not_ask_lifts_nothing() -> None:
    assert lifting(only("cold"), rooms_of(("cold", {"asks": False}))) == ()


def test_a_room_outside_the_boiler_on_purpose_lifts_nothing() -> None:
    rooms = rooms_of(("cold", {"asks": True, "outside": True}))
    assert lifting(only("cold"), rooms) == ()


def test_a_room_on_the_list_lifts_nothing() -> None:
    option = replace(CFG, frost_kept=("garage",))
    watches = only("garage", "cold")
    rooms = rooms_of(("garage", {"asks": True}), ("cold", {"asks": True}))
    assert lifting(watches, rooms, option) == ("cold",)
    assert lifting(watches, rooms) == ("cold", "garage")  # the list is what keeps it back


def test_a_room_not_near_freezing_lifts_nothing() -> None:
    """Two rooms of which one is back at 9 °C: the other alone."""
    watches = {
        "a": FrostWatch(near=True, read_at=T0),
        "b": FrostWatch(near=False, read_at=T0),
    }
    rooms = rooms_of(("a", {"asks": True}), ("b", {"asks": True}))
    assert lifting(watches, rooms) == ("a",)
    assert lifting({"a": watches["b"], "b": watches["b"]}, rooms) == ()


def test_a_room_with_no_watch_or_no_room_lifts_nothing() -> None:
    rooms = rooms_of(("cold", {"asks": True}))
    assert lifting({}, rooms) == ()
    assert lifting(only("ghost"), rooms) == ()  # a watch of a room the guard does not know
    assert lifting(only("cold"), []) == ()


def test_the_rooms_come_sorted_and_the_answer_is_a_tuple() -> None:
    names = ("wc", "bath", "attic", "cellar")
    rooms = rooms_of(*((name, {"asks": True}) for name in names))
    found = lifting(only(*names), rooms)
    assert isinstance(found, tuple)
    assert found == tuple(sorted(names))


def test_a_room_on_two_circuits_is_named_as_itself() -> None:
    """One room in two entries of the guard's rooms: it is one room to lift the limits."""
    rooms = [
        room("cold", valve("cold-v", 10), circuit="floor"),
        *rooms_of(("cold", {"asks": True})),
    ]
    assert set(lifting(only("cold"), rooms)) == {"cold"}


def test_the_same_answer_twice() -> None:
    rooms = rooms_of(("a", {"asks": True}), ("b", {"asks": False}))
    assert lifting(only("a", "b"), rooms) == lifting(only("a", "b"), rooms)


# --- a measurement dated later than now ----------------------------------------------------------


def test_a_measurement_dated_later_than_now_tells_nothing_where_not_trusted() -> None:
    """VT measured 6 °C at a time five hours later than now (a clock set back), the thermometer
    then lost: the measurement is no reading, so nothing is known from nothing, and a room that was
    near stays near for an hour at most since its last real reading."""
    future = {"room_sensor_lost": True, "temperature_at": T0 + 5 * HOUR}
    assert near(follow({}, [zone(6.0, T0, **future)], T0)) is NOT_NEAR
    watches = follow({}, [zone(3.0, T0)], T0)
    assert near(watches) is NEAR
    for passed in (60.0, 30 * MIN, HOUR - 1.0):
        watches = follow(watches, [zone(6.0, T0 + passed, **future)], T0 + passed)
        assert near(watches) is NEAR, passed
    watches = follow(watches, [zone(6.0, T0 + HOUR, **future)], T0 + HOUR)
    assert near(watches) is NOT_NEAR
    watches = follow(watches, [zone(6.0, T0 + 2 * HOUR, **future)], T0 + 2 * HOUR)
    assert near(watches) is NOT_NEAR  # never revived by the dated-later measurement


def test_a_measurement_dated_later_than_now_does_not_say_9_either() -> None:
    future = {"room_sensor_lost": True, "temperature_at": T0 + 5 * HOUR}
    assert near(follow(only("cold"), [zone(9.5, T0, **future)], T0)) is NEAR


# --- told_near: what is told of each room --------------------------------------------------------


def test_told_near_tells_near_not_near_and_not_known() -> None:
    watches = {
        "cold": FrostWatch(near=True, read_at=T0 - 10 * MIN),
        "warm": FrostWatch(near=False, read_at=T0 - 10 * MIN),
        "gone": FrostWatch(near=True, read_at=T0 - 2 * HOUR),
        "never": FrostWatch(),
    }
    assert told_near(watches, T0) == {"cold": True, "warm": False, "gone": None, "never": None}


@pytest.mark.parametrize(
    ("age", "known"),
    [(0.0, True), (HOUR - 1.0, True), (HOUR, False), (HOUR + 1.0, False), (-5 * HOUR, True)],
)
def test_told_near_knows_the_room_for_less_than_an_hour_since_its_last_reading(age, known) -> None:
    """At exactly an hour it is no longer known (as for the limits); a reading dated later than now
    counts as now."""
    assert told_near({"cold": FrostWatch(True, T0 - age)}, T0) == {"cold": True if known else None}
    assert told_near({"cold": FrostWatch(False, T0 - age)}, T0) == {
        "cold": False if known else None
    }


@pytest.mark.parametrize("read_at", [None, math.nan])
def test_told_near_knows_nothing_of_a_wrong_time(read_at) -> None:
    assert told_near({"cold": FrostWatch(True, read_at)}, T0) == {"cold": None}


def test_told_near_of_no_rooms_is_nothing_and_the_same_twice() -> None:
    assert told_near({}, T0) == {}
    watches = {"cold": FrostWatch(True, T0 - MIN)}
    assert told_near(watches, T0) == told_near(watches, T0)
