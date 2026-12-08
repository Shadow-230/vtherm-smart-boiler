"""I19.11: plausibility warnings — flow and return swapped, an indoor sensor picked as outdoor
(``core.plausibility``). Warnings only: nothing here reaches control."""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.guards import DRAW_QUIET_S
from custom_components.vtherm_smart_boiler.core.plausibility import (
    COVERAGE,
    HEATING_BASE_C,
    HEATING_CALL_S,
    INDOOR_WINDOW_S,
    INSIDE_SHARE,
    ROOMS_BAND_K,
    SENSOR_TOLERANCE_K,
    SWAP_MARGIN_K,
    SWAP_START_S,
    SWAP_STRETCH_S,
    SWAP_WINDOW_S,
    WEATHER_DEVIATION_K,
    IndoorCheck,
    SwapCheck,
    check_indoor,
    check_swap,
    indoor_gone,
    indoor_warned,
    swap_gone,
    swap_warned,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signal_check import DEFAULT_MAX_DEVIATION_K

MINUTE = 60.0
HOUR = 3600.0
DAY = 86400.0
NOW = 10 * DAY
WRONG = [math.nan, math.inf, -math.inf, "45", True, None]


def series(*samples: tuple[float, Any]) -> Series[Any]:
    return Series(samples)


def heating(start: float, end: float, kind: BurnKind = BurnKind.CH) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start, end, True, True), kind, 1.0)


def test_the_values_and_where_they_come_from() -> None:
    """The margin beyond two boiler sensors of ±2 °C; the start's quiet time, the stretch and
    the window; the indoor band, base, share, call and the plugin's own deviation threshold."""
    assert SENSOR_TOLERANCE_K == 2.0
    assert SWAP_MARGIN_K == 5.0 > 2 * SENSOR_TOLERANCE_K
    assert SWAP_START_S == 10 * MINUTE
    assert SWAP_STRETCH_S == HOUR
    assert SWAP_WINDOW_S == INDOOR_WINDOW_S == DAY
    assert COVERAGE == 0.9
    assert INSIDE_SHARE == 0.95
    assert ROOMS_BAND_K == 3.0
    assert HEATING_BASE_C == 15.5
    assert HEATING_CALL_S == 6 * HOUR
    assert WEATHER_DEVIATION_K == DEFAULT_MAX_DEVIATION_K == 6.0


# --- flow and return swapped ----------------------------------------------------------------

START = NOW - 3 * HOUR  # the burn's ignition


def swap(
    burns: list[ClassifiedBurn],
    flow: Series[Any] | None = None,
    back: Series[Any] | None = None,
    now: float = NOW,
    **signals: Series[Any],
) -> SwapCheck:
    """The return 10 K above the flow from well before the burns, unless given."""
    return check_swap(
        flow if flow is not None else series((START - DAY, 40.0)),
        back if back is not None else series((START - DAY, 50.0)),
        burns,
        now,
        **signals,
    )


@pytest.mark.parametrize(
    ("judged", "swapped"),
    [(SWAP_STRETCH_S - MINUTE, False), (SWAP_STRETCH_S, False), (SWAP_STRETCH_S + MINUTE, True)],
    ids=["59min", "exactly_1h", "61min"],
)
def test_the_return_above_the_flow_for_longer_than_the_stretch_is_swapped(
    judged: float, swapped: bool
) -> None:
    """The burn's first 10 min are not judged: only what follows counts."""
    check = swap([heating(START, START + SWAP_START_S + judged)])
    assert check.swapped_s == judged
    assert check.judged_s == judged
    assert check.swapped is swapped
    assert not check.broken


@pytest.mark.parametrize(
    ("above", "counted"),
    [(SWAP_MARGIN_K - 0.1, False), (SWAP_MARGIN_K, False), (SWAP_MARGIN_K + 0.1, True)],
    ids=["4.9K", "exactly_5K", "5.1K"],
)
def test_only_a_return_above_the_flow_by_more_than_the_margin_counts(
    above: float, counted: bool
) -> None:
    """Two boiler sensors of ±2 °C may differ by 4 K with no real difference."""
    check = swap([heating(START, START + 2 * HOUR)], back=series((START - DAY, 40.0 + above)))
    assert check.swapped is counted
    assert check.swapped_s == (2 * HOUR - SWAP_START_S if counted else 0.0)
    assert not check.broken


@pytest.mark.parametrize(
    ("below", "broken"),
    [(SWAP_MARGIN_K, False), (SWAP_MARGIN_K + 0.1, True)],
    ids=["flow_5K_above", "flow_5.1K_above"],
)
def test_the_flow_above_the_return_by_more_than_the_margin_breaks_the_run(
    below: float, broken: bool
) -> None:
    """Swapped for 50 min, then a minute the right way round, then 50 min swapped again: the
    first part counts only where no break came after it."""
    burn = heating(START, START + SWAP_START_S + 101 * MINUTE)
    middle = START + SWAP_START_S + 50 * MINUTE
    back = series((START - DAY, 50.0), (middle, 40.0 - below), (middle + MINUTE, 50.0))
    check = swap([burn], back=back)
    assert check.broken is broken
    assert check.swapped_s == (50 * MINUTE if broken else 100 * MINUTE)
    assert check.swapped is not broken


def test_the_burns_of_the_day_add_up() -> None:
    """Three heating burns of 35 min — 25 min judged each — make 75 min; two make 50."""
    burns = [heating(START + i * HOUR, START + i * HOUR + 35 * MINUTE) for i in range(3)]
    assert swap(burns[:2]).swapped_s == 50 * MINUTE
    assert swap(burns[:2]).swapped is False
    assert swap(burns).swapped_s == 75 * MINUTE
    assert swap(burns).swapped is True


def test_a_start_is_not_judged() -> None:
    """Burns of 10 min — all start — judge nothing, however many."""
    first = START - 20 * HOUR
    burns = [heating(first + i * HOUR, first + i * HOUR + SWAP_START_S) for i in range(20)]
    check = swap(burns)
    assert check == SwapCheck(0.0, False, 0.0)


@pytest.mark.parametrize("kind", [BurnKind.DHW, BurnKind.UNKNOWN], ids=["hot_water", "unknown"])
def test_a_burn_not_classed_as_heating_is_not_judged(kind: BurnKind) -> None:
    assert swap([heating(START, START + 2 * HOUR, kind)]) == SwapCheck()


def test_a_hot_water_draw_and_the_quiet_after_it_are_not_judged() -> None:
    """Hot water active on for 20 min in the burn: those 20 min and the 2 min after are not
    judged; unknown for 10 min: not judged either."""
    burn = heating(START, START + SWAP_START_S + 90 * MINUTE)
    draw_at = START + SWAP_START_S + 30 * MINUTE
    dhw = series(
        (START - DAY, False),
        (draw_at, True),
        (draw_at + 20 * MINUTE, False),
        (draw_at + 40 * MINUTE, None),
        (draw_at + 50 * MINUTE, False),
    )
    check = swap([burn], dhw=dhw)
    assert check.swapped_s == 90 * MINUTE - 20 * MINUTE - DRAW_QUIET_S - 10 * MINUTE
    assert check.swapped is False  # 58 min


def test_a_draw_just_before_the_judged_part_keeps_its_quiet_time() -> None:
    burn = heating(START, START + SWAP_START_S + 90 * MINUTE)
    dhw = series((START - DAY, False), (START, True), (START + SWAP_START_S - MINUTE, False))
    check = swap([burn], dhw=dhw)
    assert check.swapped_s == 90 * MINUTE - (DRAW_QUIET_S - MINUTE)


def test_without_hot_water_active_heating_active_off_is_a_draw() -> None:
    """Heating active off for 20 min: not judged, nor 2 min after; unknown not judged."""
    burn = heating(START, START + SWAP_START_S + 90 * MINUTE)
    off_at = START + SWAP_START_S + 30 * MINUTE
    ch = series((START - DAY, True), (off_at, False), (off_at + 20 * MINUTE, True))
    check = swap([burn], heating=ch)
    assert check.swapped_s == 90 * MINUTE - 20 * MINUTE - DRAW_QUIET_S
    assert swap([burn], heating=series((START - DAY, None))) == SwapCheck()


def test_hot_water_active_decides_over_heating_active() -> None:
    burn = heating(START, START + SWAP_START_S + 90 * MINUTE)
    check = swap([burn], dhw=series((START - DAY, False)), heating=series((START - DAY, False)))
    assert check.swapped_s == 90 * MINUTE


@pytest.mark.parametrize("value", WRONG, ids=["nan", "inf", "-inf", "text", "bool", "unknown"])
@pytest.mark.parametrize("which", ["flow", "return"])
def test_a_reading_that_is_not_a_temperature_is_not_judged(which: str, value: Any) -> None:
    burn = heating(START, START + 2 * HOUR)
    wrong = series((START - DAY, value))
    check = swap([burn], **{"flow" if which == "flow" else "back": wrong})
    assert check == SwapCheck()


@pytest.mark.parametrize("value", [math.nan, "off", 0, 1.0], ids=["nan", "text", "zero", "one"])
def test_a_hot_water_flag_that_is_not_a_flag_cannot_tell(value: Any) -> None:
    burn = heating(START, START + 2 * HOUR)
    assert swap([burn], dhw=series((START - DAY, value))) == SwapCheck()


def test_an_unknown_stretch_is_no_break() -> None:
    """Flow unknown for 30 min in the middle: neither counted nor a break."""
    burn = heating(START, START + SWAP_START_S + 2 * HOUR)
    gap = START + SWAP_START_S + 30 * MINUTE
    flow = series((START - DAY, 40.0), (gap, None), (gap + 30 * MINUTE, 40.0))
    check = swap([burn], flow=flow)
    assert check.swapped_s == 90 * MINUTE
    assert not check.broken


def test_only_the_last_day_counts() -> None:
    """A burn before the window is not judged; one across its edge only from the edge on."""
    old = heating(NOW - 2 * DAY, NOW - 2 * DAY + 3 * HOUR)
    assert swap([old]) == SwapCheck()
    across = heating(NOW - DAY - HOUR, NOW - DAY + 30 * MINUTE)
    assert swap([across]).swapped_s == 30 * MINUTE


def test_a_burn_still_running_counts_up_to_now() -> None:
    burn = heating(NOW - SWAP_START_S - 30 * MINUTE, NOW + HOUR)
    assert swap([burn]).swapped_s == 30 * MINUTE


def test_too_short_a_history_judges_nothing() -> None:
    """The readings begin after the burn: nothing known, nothing judged."""
    burn = heating(START, START + 2 * HOUR)
    late = START + 2 * HOUR
    assert swap([burn], flow=series((late, 40.0)), back=series((late, 50.0))) == SwapCheck()


def test_a_healthy_burn_is_never_swapped() -> None:
    """The flow 10 K above the return, the return above it only in the first minutes."""
    burn = heating(START, START + 3 * HOUR)
    flow = series((START - DAY, 30.0), (START + 2 * MINUTE, 45.0), (START + 5 * MINUTE, 55.0))
    back = series((START - DAY, 40.0), (START + 5 * MINUTE, 45.0))
    check = swap([burn], flow=flow, back=back)
    assert check.swapped_s == 0.0
    assert check.broken
    assert check.judged_s == 3 * HOUR - SWAP_START_S


def test_the_swap_warning_stays_until_a_break() -> None:
    swapped = SwapCheck(SWAP_STRETCH_S + 1.0)
    assert swap_warned(False, swapped)
    assert swap_warned(True, SwapCheck(0.0))  # nothing judged lately: kept
    assert not swap_warned(False, SwapCheck(0.0))
    assert not swap_warned(True, SwapCheck(0.0, broken=True))
    assert swap_warned(True, SwapCheck(SWAP_STRETCH_S + 1.0, broken=True))  # again after it
    assert not swap_warned(True, None)  # no longer mapped


def test_the_swap_is_judged_gone_only_by_a_break_or_its_signals_unmapped() -> None:
    """I24.1: the warning goes only once the check judges it gone — a break, or a signal no
    longer mapped; a day that cannot tell judges nothing, so a warning an earlier version left is
    not deleted by it."""
    assert swap_gone(None)
    assert swap_gone(SwapCheck(0.0, broken=True))
    assert not swap_gone(SwapCheck(0.0))  # nothing judged: cannot tell
    assert not swap_gone(SwapCheck(SWAP_STRETCH_S + 1.0))
    assert not swap_gone(SwapCheck(SWAP_STRETCH_S + 1.0, broken=True))  # swapped again after it


# --- an indoor sensor picked as outdoor -----------------------------------------------------

DAY_START = NOW - INDOOR_WINDOW_S


def indoor(
    sensor: Series[Any] | None = None,
    rooms: list[Series[Any]] | None = None,
    weather: Series[Any] | None = None,
    demand: Series[Any] | None = None,
) -> IndoorCheck:
    """By default: the sensor at 21 °C, two rooms at 20 and 22, the house calling 8 h."""
    return check_indoor(
        sensor if sensor is not None else series((DAY_START - HOUR, 21.0)),
        rooms
        if rooms is not None
        else [series((DAY_START - HOUR, 20.0)), series((DAY_START - HOUR, 22.0))],
        NOW,
        weather=weather,
        demand=demand if demand is not None else calling(8 * HOUR),
    )


def calling(seconds: float) -> Series[bool]:
    return series((DAY_START - HOUR, False), (NOW - seconds, True))


def test_a_sensor_reading_like_the_rooms_while_the_house_calls_is_indoors() -> None:
    check = indoor()
    assert check == IndoorCheck(True, 21.0, 21.0)
    assert indoor_warned(False, check)


def test_one_following_the_rooms_is_indoors() -> None:
    """The sensor follows a night setback with the rooms, 2 K under them."""
    setback = [(DAY_START - HOUR, 18.0), (NOW - 16 * HOUR, 21.0), (NOW - 2 * HOUR, 18.0)]
    room = series(*setback)
    sensor = series(*((t, v - 2.0) for t, v in setback))
    assert indoor(sensor, [room]).indoor is True


@pytest.mark.parametrize(
    ("offset", "inside"),
    [(ROOMS_BAND_K, True), (ROOMS_BAND_K + 0.1, False), (-ROOMS_BAND_K, True)],
    ids=["3K_above", "3.1K_above", "3K_below"],
)
def test_the_band_is_three_kelvin_around_the_rooms_mean(offset: float, inside: bool) -> None:
    check = indoor(series((DAY_START - HOUR, 21.0 + offset)))
    assert check.indoor is inside


@pytest.mark.parametrize(
    ("reading", "inside"), [(HEATING_BASE_C, True), (HEATING_BASE_C - 0.1, False)]
)
def test_a_reading_below_the_heating_base_is_outdoors(reading: float, inside: bool) -> None:
    """Rooms kept at 17 °C: a reading of 15.4 °C is within 3 K of them, but below the
    15.5 °C base a house may need heat with a real outdoor reading."""
    rooms = [series((DAY_START - HOUR, 17.0))]
    check = indoor(series((DAY_START - HOUR, reading)), rooms)
    assert check.indoor is inside


@pytest.mark.parametrize(
    ("outside_s", "indoor_now"),
    [(0.05 * DAY, True), (0.05 * DAY + MINUTE, False)],
    ids=["5pc_outside", "over_5pc_outside"],
)
def test_an_airing_may_take_it_out_of_the_band_for_a_twentieth_of_the_day(
    outside_s: float, indoor_now: bool | None
) -> None:
    sensor = series((DAY_START - HOUR, 21.0), (NOW - outside_s, 12.0))
    assert indoor(sensor).indoor is indoor_now


def test_a_real_outdoor_sensor_leaves_the_band_at_night() -> None:
    """A mild day, 9 to 19 °C, the house calling all day: not indoors."""
    sensor = series(*((DAY_START + h * HOUR, 14.0 + 5.0 * math.cos(h / 4.0)) for h in range(25)))
    check = indoor(sensor, demand=calling(DAY))
    assert check.indoor is False
    assert not indoor_warned(True, check)


@pytest.mark.parametrize(
    ("called", "indoor_now"),
    [(HEATING_CALL_S - MINUTE, None), (HEATING_CALL_S, True)],
    ids=["5h59", "6h"],
)
def test_without_weather_the_house_must_have_called_a_quarter_of_the_day(
    called: float, indoor_now: bool | None
) -> None:
    assert indoor(demand=calling(called)).indoor is indoor_now


def test_without_the_house_calling_it_cannot_tell() -> None:
    """Summer: no heat called, or the call unknown — an open warning stays."""
    for demand in (series((DAY_START - HOUR, False)), series((DAY_START - HOUR, None))):
        check = indoor(demand=demand)
        assert check.indoor is None
        assert indoor_warned(True, check)
        assert not indoor_warned(False, check)
    unknown = check_indoor(
        series((DAY_START - HOUR, 21.0)), [series((DAY_START - HOUR, 20.0))], NOW
    )
    assert unknown.indoor is None


@pytest.mark.parametrize(
    ("weather", "indoor_now"),
    [(21.0 - WEATHER_DEVIATION_K, False), (21.0 - WEATHER_DEVIATION_K - 0.1, True)],
    ids=["6K_colder", "6.1K_colder"],
)
def test_with_weather_a_large_lasting_difference_decides(weather: float, indoor_now: bool) -> None:
    """The weather entity known all day decides, whatever the house called for."""
    check = indoor(weather=series((DAY_START - HOUR, weather)), demand=series())
    assert check.indoor is indoor_now
    assert check.by_weather
    assert check.weather_mean == pytest.approx(weather)


def test_a_weather_entity_warmer_by_as_much_decides_too() -> None:
    check = indoor(weather=series((DAY_START - HOUR, 30.0)))
    assert check.indoor is True
    assert check.by_weather


def test_a_weather_entity_known_too_little_leaves_the_house_to_decide() -> None:
    """Known 89 % of the day: the rule without weather."""
    weather = series((DAY_START - HOUR, None), (DAY_START + 0.11 * DAY, 0.0))
    check = indoor(weather=weather)
    assert check.indoor is True
    assert not check.by_weather
    assert indoor(weather=weather, demand=calling(HOUR)).indoor is None


@pytest.mark.parametrize(("known", "decided"), [(0.89, False), (0.9, True)], ids=["89pc", "90pc"])
def test_the_sensor_and_the_rooms_must_be_known_for_most_of_the_day(
    known: float, decided: bool
) -> None:
    sensor = series((DAY_START - HOUR, None), (NOW - known * DAY, 21.0))
    assert (indoor(sensor).indoor is True) is decided
    rooms = [series((DAY_START - HOUR, None), (NOW - known * DAY, 21.0))]
    assert (indoor(rooms=rooms).indoor is True) is decided


def test_too_short_a_history_cannot_tell() -> None:
    sensor = series((NOW - 21 * HOUR, 21.0))  # 87.5 % of the day
    assert indoor(sensor) == IndoorCheck(None)
    assert indoor(rooms=[]) == IndoorCheck(None)


@pytest.mark.parametrize("value", WRONG, ids=["nan", "inf", "-inf", "text", "bool", "unknown"])
def test_a_reading_that_is_not_a_temperature_is_unknown(value: Any) -> None:
    assert indoor(series((DAY_START - HOUR, value))).indoor is None
    rooms = [series((DAY_START - HOUR, value))]
    assert indoor(rooms=rooms).indoor is None
    weather = series((DAY_START - HOUR, value))
    check = indoor(weather=weather)
    assert check.indoor is True
    assert not check.by_weather  # the weather unknown: the house decides


def test_a_room_unknown_beside_a_known_one_leaves_the_known_one() -> None:
    rooms = [series((DAY_START - HOUR, None)), series((DAY_START - HOUR, 21.0))]
    assert indoor(rooms=rooms).indoor is True


def test_the_indoor_warning_stays_while_unknown() -> None:
    assert indoor_warned(False, IndoorCheck(True))
    assert indoor_warned(True, IndoorCheck(None))
    assert not indoor_warned(True, IndoorCheck(False))
    assert not indoor_warned(True, None)


def test_the_indoor_sensor_is_judged_gone_only_once_it_reads_outdoors() -> None:
    """I24.1: gone once the check finds the sensor outdoors, or it is no longer mapped; a day
    that cannot tell judges nothing."""
    assert indoor_gone(None)
    assert indoor_gone(IndoorCheck(False))
    assert not indoor_gone(IndoorCheck(None))
    assert not indoor_gone(IndoorCheck(True))
