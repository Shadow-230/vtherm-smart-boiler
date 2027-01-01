"""W61, the wait the form advises with relays
(``research/2026-12-31-plan-w61/fixes-8-opening-time.md``, "After the critique", point 1): the
opening time T plus 7 minutes, rounded up to whole minutes, at least 10
(``WAIT_DEFAULT_RELAY_MIN``), at most 15 (``WAIT_MAX_MIN``). The 7 is the gap the start values
leave (a wait of 10 beside an opening time of 3). ``advised_wait_min(opening_s)`` is pure and
takes the time that counts, in seconds.

Written from the decision, not from the code.
"""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.valve_guard import (
    OPENING_DEFAULT_MIN,
    WAIT_DEFAULT_RELAY_MIN,
    WAIT_MAX_MIN,
    advised_wait_min,
    opening_time_s,
)

MIN = 60.0


def _id(value: object) -> str:
    return f"{type(value).__name__}-{str(value)[:10]}"


def test_the_seven_minutes_are_the_gap_of_the_start_values_not_written_anew() -> None:
    assert WAIT_DEFAULT_RELAY_MIN - OPENING_DEFAULT_MIN == 7


@pytest.mark.parametrize(
    ("opening_s", "advised"),
    [
        (0, 10),
        (60, 10),
        (120, 10),
        (150, 10),  # 2.5 + 7 = 9.5: the floor of 10 holds
        (180, 10),  # 3 + 7: the start values' own pair
        (181, 11),  # a second over: rounded up
        (210, 11),  # half a minute: 10.5 up to 11
        (240, 11),
        (241, 12),
        (270, 12),  # 11.5 up to 12
        (300, 12),
        (330, 13),  # 12.5 up to 13
        (360, 13),
        (420, 14),
        (450, 15),  # 14.5 up to 15
        (480, 15),
        (540, 15),
        (600, 15),  # the field's end: the top of the wait's range
        (3600, 15),  # nothing above the field's end
    ],
)
def test_the_advised_wait_table(opening_s: float, advised: int) -> None:
    assert advised_wait_min(opening_s) == advised


@pytest.mark.parametrize(
    ("minutes", "advised"), [(0, 10), (3, 10), (4, 11), (5, 12), (8, 15), (10, 15)]
)
def test_the_tables_rows_in_whole_minutes(minutes: int, advised: int) -> None:
    assert advised_wait_min(minutes * MIN) == advised


def test_both_bounds_and_whole_minutes_everywhere() -> None:
    previous = 0.0
    for tenth in range(0, 1300):
        seconds = tenth * 6.0  # every 6 seconds, 0 to 130 minutes
        advised = advised_wait_min(seconds)
        assert WAIT_DEFAULT_RELAY_MIN <= advised <= WAIT_MAX_MIN, seconds
        assert float(advised).is_integer(), seconds
        assert advised >= previous, seconds  # a longer time never advises a shorter wait
        previous = advised


def test_between_three_and_eight_minutes_the_wait_is_seven_to_eight_minutes_above_the_time() -> (
    None
):
    for seconds in range(181, 480, 7):
        gap = advised_wait_min(float(seconds)) - seconds / MIN
        assert 7.0 <= gap < 8.0, seconds


@pytest.mark.parametrize(
    "bad",
    [
        None,
        True,
        False,
        "180",
        "",
        [],
        {},
        math.nan,
        math.inf,
        -math.inf,
        -1,
        -600,
        10**400,
        -(10**400),
    ],
    ids=_id,
)
def test_wrong_input_never_raises_and_stays_in_the_range(bad: object) -> None:
    """Wrong type, range or size: no crash, and a whole number of minutes inside 10 to 15 —
    never a wait below the floor, never above the field's end."""
    advised = advised_wait_min(bad)  # type: ignore[arg-type]
    assert WAIT_DEFAULT_RELAY_MIN <= advised <= WAIT_MAX_MIN
    assert float(advised).is_integer()


@pytest.mark.parametrize("bad", [None, math.nan, -1, -600, "180", True, [], {}], ids=_id)
def test_an_unknown_or_negative_time_advises_the_floor(bad: object) -> None:
    """No time that can be used counts as none: the cautious start value, 10."""
    assert advised_wait_min(bad) == WAIT_DEFAULT_RELAY_MIN  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("vt", "own", "advised"),
    [
        (None, 3, 10),
        (60, 3, 10),
        (240, 3, 11),
        (270, 3, 12),
        (600, 3, 12),  # VT's delay counts 5 minutes at most
        (600, 8, 15),
        (120, 0, 10),
        (0, 0, 10),
        (None, 10, 15),
    ],
)
def test_the_advised_wait_follows_the_time_that_counts(vt: object, own: int, advised: int) -> None:
    """Fed with ``opening_time_s``, the time of both sides: the longer of VT's delay (5 minutes
    at most) and the field."""
    assert advised_wait_min(opening_time_s(vt, own)) == advised
