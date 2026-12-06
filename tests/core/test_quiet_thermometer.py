"""I19.5: a room thermometer quiet for longer than VT's own safety delay — named where the
plugin judges the room (I20.7, ``core.quiet_thermometer``); the room still counts everywhere
(``core.zones.room_trusted``)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.quiet_thermometer import (
    VT_SAFETY_DELAY_MIN,
    quiet_rooms,
    safety_delay_s,
    thermometer_quiet,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zones import room_trusted

MEASURED = 10_000.0  # VT's last measurement of the room, epoch seconds
MINUTE = 60.0
DELAY = 30.0  # the thermostat's own safety delay in VT, minutes


def quiet(age: float, delay: object = DELAY) -> bool:
    return thermometer_quiet(
        measured_at=MEASURED, now=MEASURED + age, delay_s=safety_delay_s(delay)
    )


def test_vts_default_safety_delay_is_vts_own() -> None:
    """VT 10.6.5 offers 60 minutes for a new thermostat's safety delay (``config_schema.py``)."""
    assert VT_SAFETY_DELAY_MIN == 60.0


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (0.0, False),
        (DELAY * MINUTE - 1.0, False),
        (DELAY * MINUTE, False),
        (DELAY * MINUTE + 1.0, True),
    ],
    ids=["just_measured", "just_under", "at_the_delay", "just_over"],
)
def test_a_measurement_older_than_vts_safety_delay_is_quiet(age: float, expected: bool) -> None:
    """VT's own rule: older than the delay — not at it."""
    assert quiet(age) is expected


@pytest.mark.parametrize(
    "delay",
    [None, "30", True, -5, float("nan"), float("inf"), float("-inf"), [30], {"min": 30}],
    ids=["missing", "text", "bool", "negative", "nan", "inf", "minus_inf", "list", "mapping"],
)
def test_a_delay_not_known_is_vts_default(delay: object) -> None:
    """Negative: a delay missing, of another type, negative or not finite is not known: VT's
    own default of 60 minutes stands, never no check at all."""
    assert safety_delay_s(delay) == VT_SAFETY_DELAY_MIN * MINUTE
    assert not quiet(VT_SAFETY_DELAY_MIN * MINUTE, delay)
    assert quiet(VT_SAFETY_DELAY_MIN * MINUTE + 1.0, delay)


@pytest.mark.parametrize(
    ("delay", "seconds"), [(0, 0.0), (15, 900.0), (1440, 86_400.0), (2.5, 150.0)]
)
def test_the_thermostats_own_delay_is_taken_in_minutes(delay: float, seconds: float) -> None:
    """The user's own setting, whatever it is — 0 included, which VT's form takes too: then any
    age at all is too old, as VT's own rule has it."""
    assert safety_delay_s(delay) == seconds
    assert quiet(seconds + 1.0, delay)
    assert not quiet(seconds, delay)


def test_a_measurement_time_not_known_is_not_judged() -> None:
    """Missing: no measurement time, no warning."""
    assert not thermometer_quiet(measured_at=None, now=MEASURED, delay_s=0.0)


@pytest.mark.parametrize(
    ("measured_at", "now"),
    [
        (float("nan"), MEASURED),
        (float("inf"), MEASURED),
        (MEASURED, float("nan")),
        (MEASURED, float("inf")),
    ],
    ids=["time_nan", "time_inf", "now_nan", "now_inf"],
)
def test_a_time_that_cannot_be_read_is_quiet(measured_at: float, now: float) -> None:
    """Wrong: a measurement time or a clock that is not a finite number cannot be checked."""
    assert thermometer_quiet(measured_at=measured_at, now=now, delay_s=safety_delay_s(DELAY))


@pytest.mark.parametrize(
    ("ahead", "expected"),
    [(MINUTE, False), (DELAY * MINUTE, False), (DELAY * MINUTE + 1.0, True), (86_400.0, True)],
    ids=["a_minute", "the_delay", "past_the_delay", "a_day"],
)
def test_a_measurement_stamped_ahead_of_the_clock(ahead: float, expected: bool) -> None:
    """Mixed up: the clock set back after VT measured — the measurement ahead of now. Within the
    delay it is fresh; further ahead it cannot be checked."""
    assert quiet(-ahead) is expected


def test_a_clock_that_jumped_ahead_ages_the_measurement() -> None:
    """Mixed up: the clock jumped ahead past the delay — quiet until VT measures again."""
    assert quiet(DELAY * MINUTE + 3600.0)
    assert not quiet(0.0)  # measured again


def test_a_quiet_room_is_still_trusted() -> None:
    """The owner's choice of 2026-12-06: a flat reading may be a saturated room — the one that
    must raise the water —, so its age never leaves it out; only VT's safety mode, a lost
    thermometer and the start rule do."""
    a_day_ago = MEASURED - 86_400.0
    assert room_trusted(
        safety=False, thermometer_lost=False, measured_at=a_day_ago, started_at=a_day_ago - 1.0
    )


def test_the_quiet_rooms_with_how_long_ago_vt_measured_them() -> None:
    """I20.7: the rooms whose thermometer is quiet, each by its own thermostat's delay, with how
    long ago VT measured it. Not named: a fresh one, one never measured, and one whose delay is
    not read (no thermostat settings handed over). A measurement too far ahead of the clock is
    named without an age: that cannot be told."""
    now = MEASURED + 2 * 3600.0
    zones = [
        ZoneState("quiet", temperature_at=MEASURED, safety_delay_s=30 * MINUTE),
        ZoneState("own_delay", temperature_at=MEASURED, safety_delay_s=3 * 3600.0),
        ZoneState("fresh", temperature_at=now - MINUTE, safety_delay_s=30 * MINUTE),
        ZoneState("never", temperature_at=None, safety_delay_s=30 * MINUTE),
        ZoneState("not_read", temperature_at=MEASURED, safety_delay_s=None),
        ZoneState("ahead", temperature_at=now + 3600.0, safety_delay_s=30 * MINUTE),
    ]
    assert quiet_rooms(zones, now) == {"quiet": 2 * 3600.0, "ahead": None}
