"""W40, rule 1: with no weather reading, the curve takes the colder of the stand-in (the held
value or the day's mean) and the fresh reading of a sensor kept as reading too warm. The stand-in
is kept apart and never lowered by that sensor."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.curve import (
    DEFAULT_HOLD_S,
    OutdoorSource,
    OutdoorState,
    update_outdoor,
)

HOLD = DEFAULT_HOLD_S
DAY_MEAN = 2.0


def sensed(value: float = 5.0) -> OutdoorState:
    """A state fed by a live sensor at time 0: the effective value is ``value``."""
    return update_outdoor(OutdoorState(), value, None, 0.0)


def held(warm_sensor: float | None, value: float = 5.0, now: float = 600.0) -> OutdoorState:
    """The step after the sensor was lost, within the hold."""
    return update_outdoor(sensed(value), None, None, now, warm_sensor=warm_sensor)


def averaged(warm_sensor: float | None = None) -> OutdoorState:
    """The step past the hold: the day's mean stands in."""
    return update_outdoor(
        sensed(), None, None, HOLD + 60.0, day_mean=DAY_MEAN, warm_sensor=warm_sensor
    )


# 1. The colder one wins, the stand-in is kept apart.


def test_held_value_gives_way_to_a_colder_warm_sensor() -> None:
    """Within the hold the curve follows the colder sensor; source and time stay the stand-in's."""
    plain = held(None)
    state = held(-4.0)
    assert state.effective == -4.0
    assert state.stand_in == 5.0
    assert state.standing == 5.0
    assert state.source is OutdoorSource.HELD
    assert state.updated_at == plain.updated_at == 0.0
    assert state.average == plain.average
    assert state.current == plain.current


def test_day_mean_gives_way_to_a_colder_warm_sensor() -> None:
    """On the day's mean the colder sensor is followed; the mean is kept as the stand-in."""
    state = averaged(-6.0)
    assert state.effective == -6.0
    assert state.stand_in == DAY_MEAN
    assert state.standing == DAY_MEAN
    assert state.source is OutdoorSource.AVERAGE
    assert state.updated_at == averaged().updated_at


def test_standing_is_the_effective_value_where_no_stand_in_is_kept() -> None:
    """The property is the effective value alone, with no stand-in kept apart."""
    plain = held(None)
    assert plain.stand_in is None
    assert plain.standing == plain.effective == 5.0


# 2. No ratchet.


@pytest.mark.parametrize("warmer", [5.5, 9.0, 30.0, None])
def test_a_warmer_or_missing_sensor_puts_the_curve_back_on_the_stand_in(
    warmer: float | None,
) -> None:
    """The next step with the sensor warmer (or gone): exactly the stand-in, not the lowest seen."""
    cold = held(-4.0)
    back = update_outdoor(cold, None, None, 1200.0, warm_sensor=warmer)
    assert back.effective == 5.0
    assert back.stand_in is None
    assert back.source is OutdoorSource.HELD
    assert back.updated_at == 0.0


def test_colder_then_warmer_readings_return_to_exactly_the_stand_in_each_time() -> None:
    """Many steps, the sensor up and down: the effective value is the colder of the two, always
    measured against the same stand-in."""
    state = sensed()
    for step, (warm, expected) in enumerate(
        [(-4.0, -4.0), (8.0, 5.0), (-9.0, -9.0), (-1.0, -1.0), (5.0, 5.0), (None, 5.0)], 1
    ):
        state = update_outdoor(state, None, None, step * 300.0, warm_sensor=warm)
        assert state.effective == expected
        assert state.standing == 5.0
        assert state.source is OutdoorSource.HELD
        assert state.updated_at == 0.0


def test_day_mean_has_no_ratchet_either() -> None:
    """On the day's mean too: back on the mean once the sensor reads warmer."""
    cold = averaged(-6.0)
    now = HOLD + 120.0
    back = update_outdoor(cold, None, None, now, day_mean=DAY_MEAN, warm_sensor=7.0)
    assert back.effective == DAY_MEAN
    assert back.stand_in is None
    assert back.source is OutdoorSource.AVERAGE


def test_a_restart_stores_the_stand_in_not_the_sensor() -> None:
    """What is kept across a restart is ``standing``: a state rebuilt from it goes back to it."""
    cold = held(-4.0)
    stored = replace(cold, effective=cold.standing, stand_in=None)
    back = update_outdoor(stored, None, None, 1200.0, warm_sensor=None)
    assert back.effective == 5.0
    assert back.source is OutdoorSource.HELD
    colder = update_outdoor(stored, None, None, 1200.0, warm_sensor=-2.0)
    assert colder.effective == -2.0
    assert colder.standing == 5.0


def test_the_hold_is_counted_from_the_stand_in_and_the_sensor_does_not_move_it() -> None:
    """A sensor that wins every step does not extend the hour: past it, the day's mean."""
    state = sensed()
    for now in (600.0, 1800.0, HOLD - 10.0):
        state = update_outdoor(state, None, None, now, day_mean=DAY_MEAN, warm_sensor=-4.0)
        assert state.source is OutdoorSource.HELD
        assert state.updated_at == 0.0
        assert state.standing == 5.0
    past = update_outdoor(state, None, None, HOLD + 10.0, day_mean=DAY_MEAN, warm_sensor=-4.0)
    assert past.source is OutdoorSource.AVERAGE
    assert past.standing == DAY_MEAN
    assert past.effective == -4.0
    mean_only = update_outdoor(state, None, None, HOLD + 10.0, day_mean=DAY_MEAN)
    assert mean_only.effective == DAY_MEAN
    assert mean_only.source is OutdoorSource.AVERAGE


def test_past_the_hold_with_a_warmer_sensor_the_day_mean_stands() -> None:
    """Past the hold, a sensor warmer than the mean changes nothing."""
    assert averaged(9.0) == averaged(None)
    assert averaged(9.0).stand_in is None


# 3. Equal values.


def test_a_sensor_equal_to_the_stand_in_changes_nothing() -> None:
    """Equal is not colder: no stand-in is kept apart."""
    assert held(5.0) == held(None)
    assert held(5.0).stand_in is None
    assert averaged(DAY_MEAN) == averaged(None)
    assert averaged(DAY_MEAN).stand_in is None


# 4. Wrong, missing and contradictory input.


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, None])
def test_a_warm_sensor_that_cannot_be_used_leaves_the_state_as_without_it(
    bad: float | None,
) -> None:
    """NaN, either infinity or no reading: the state is exactly as with no warm sensor."""
    assert held(bad) == held(None)
    assert averaged(bad) == averaged(None)
    assert held(bad).stand_in is None


def test_the_cold_day_value_is_not_changed_by_the_sensor() -> None:
    """No mean yet and the hold over: no effective value, and a sensor cannot give one."""
    for warm in (-30.0, 0.0, 30.0, math.nan, None):
        state = update_outdoor(sensed(), None, None, HOLD + 60.0, warm_sensor=warm)
        assert state.effective is None
        assert state.source is OutdoorSource.COLD_DAY
        assert state.stand_in is None
        assert state == update_outdoor(sensed(), None, None, HOLD + 60.0)


def test_cold_day_stays_after_a_state_that_kept_a_stand_in() -> None:
    """The hold ends on a state that kept a stand-in, with no mean: the cold-day value."""
    cold = held(-4.0)
    state = update_outdoor(cold, None, None, HOLD + 60.0, warm_sensor=-8.0)
    assert state.effective is None
    assert state.source is OutdoorSource.COLD_DAY
    assert state.stand_in is None


@pytest.mark.parametrize("warm", [-20.0, 30.0])
def test_a_live_sensor_reading_ignores_the_warm_sensor(warm: float) -> None:
    """A fresh sensor reading wins over the warm one, colder or warmer."""
    previous = sensed(3.0)
    plain = update_outdoor(previous, 6.0, 1.0, 600.0)
    assert update_outdoor(previous, 6.0, 1.0, 600.0, warm_sensor=warm) == plain
    assert plain.source is OutdoorSource.SENSOR
    assert plain.stand_in is None


@pytest.mark.parametrize("warm", [-20.0, 30.0])
def test_a_weather_reading_ignores_the_warm_sensor(warm: float) -> None:
    """With a weather reading the warm sensor is not used by this path."""
    previous = held(-4.0)
    plain = update_outdoor(previous, None, 1.0, 600.0)
    assert update_outdoor(previous, None, 1.0, 600.0, warm_sensor=warm) == plain
    assert plain.source is OutdoorSource.WEATHER
    assert plain.stand_in is None


def test_a_live_reading_clears_a_kept_stand_in() -> None:
    """A real reading comes back: nothing of the old stand-in stays."""
    state = update_outdoor(held(-4.0), 4.0, None, 1200.0, warm_sensor=-10.0)
    assert state.source is OutdoorSource.SENSOR
    assert state.stand_in is None
    assert state.effective is not None
    assert state.effective <= 4.0


# 5. A previous state that holds a stand-in.


def test_the_next_stand_in_is_the_previous_stand_in_not_the_lower_effective_value() -> None:
    """The sensor won last step; with no warm sensor now, the hold goes on from the stand-in."""
    cold = held(-4.0)
    assert cold.effective == -4.0
    nxt = update_outdoor(cold, None, None, 1200.0)
    assert nxt.effective == 5.0
    assert nxt.source is OutdoorSource.HELD


def test_a_day_mean_stand_in_is_kept_through_a_step_without_the_sensor() -> None:
    """On the mean, a step where the sensor is gone puts the curve back on the mean."""
    cold = averaged(-6.0)
    nxt = update_outdoor(cold, None, None, HOLD + 600.0, day_mean=DAY_MEAN)
    assert nxt.effective == DAY_MEAN
    assert nxt.source is OutdoorSource.AVERAGE
    assert nxt.stand_in is None


def test_a_stand_in_kept_apart_survives_a_still_colder_sensor() -> None:
    """A still colder sensor lowers the effective value but never the kept stand-in."""
    state = held(-4.0)
    state = update_outdoor(state, None, None, 1200.0, warm_sensor=-12.0)
    assert state.effective == -12.0
    assert state.stand_in == 5.0
    state = update_outdoor(state, None, None, 1800.0, warm_sensor=-1.0)
    assert state.effective == -1.0
    assert state.stand_in == 5.0
