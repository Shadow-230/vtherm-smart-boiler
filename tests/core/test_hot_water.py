"""The hot-water setpoint's rules (I14.18): the write limit, the bounds, the read-back."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.hot_water import (
    FALLBACK_BOUNDS,
    READ_BACK_WAIT_S,
    WINDOW_S,
    WRITES_PER_DAY,
    confirmed,
    recent_writes,
    setpoint_bounds,
    writes_left,
)

T = 1_000_000.0


def test_the_provisional_values() -> None:
    assert (WRITES_PER_DAY, WINDOW_S, FALLBACK_BOUNDS, READ_BACK_WAIT_S) == (
        10,
        86400.0,
        (35.0, 65.0),
        120.0,
    )


def test_at_most_ten_writes_in_any_24_hours() -> None:
    """The limit counts the writes of the last 24 hours; the oldest frees its place once a day
    has passed since it."""
    writes = [T + 60.0 * n for n in range(WRITES_PER_DAY)]
    now = writes[-1] + 1
    assert writes_left(writes, now) == 0
    assert writes_left(writes[:-1], now) == 1
    assert writes_left(writes, T + WINDOW_S - 1) == 0
    assert writes_left(writes, T + WINDOW_S) == 1  # the first write is a day old
    assert writes_left([], T) == WRITES_PER_DAY


def test_a_clock_set_back_gives_no_writes_back() -> None:
    """Writes stamped after ``now`` (the clock set back) still count."""
    writes = [T + 3600.0] * WRITES_PER_DAY
    assert recent_writes(writes, T) == tuple(writes)
    assert writes_left(writes, T) == 0


@pytest.mark.parametrize(
    ("boiler", "device", "expected"),
    [
        ((40.0, 60.0), (None, None), (40.0, 60.0)),  # the boiler's own bounds
        ((None, None), (30.0, 70.0), (30.0, 70.0)),  # a writable entity's own
        ((40.0, 65.0), (30.0, 60.0), (40.0, 60.0)),  # both: the narrower
        ((None, None), (None, None), FALLBACK_BOUNDS),  # nothing read
        ((0.0, 0.0), (None, None), FALLBACK_BOUNDS),  # a gateway reset: zeros
        ((60.0, 40.0), (None, None), FALLBACK_BOUNDS),  # out of order
        ((40.0, None), (None, None), FALLBACK_BOUNDS),  # half a range
        ((40.0, 127.0), (None, None), FALLBACK_BOUNDS),  # an implausible maximum
    ],
)
def test_the_bounds(
    boiler: tuple[float | None, float | None],
    device: tuple[float | None, float | None],
    expected: tuple[float, float],
) -> None:
    assert setpoint_bounds(boiler, device) == expected


def test_the_read_back() -> None:
    """Shown once the read-back follows; not shown after the wait; nothing to judge without a
    write in this run or a read-back."""
    assert confirmed(55.0, 55.0, T, T) is True
    assert confirmed(55.4, 55.0, T, T) is True
    assert confirmed(50.0, 55.0, T, T + 60) is None  # still within the wait
    assert confirmed(50.0, 55.0, T, T + READ_BACK_WAIT_S) is False
    assert confirmed(None, 55.0, T, T + 600) is None
    assert confirmed(50.0, None, None, T) is None
