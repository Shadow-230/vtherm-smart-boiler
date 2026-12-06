"""I19.5: a circuit's request read on for a day without a break gives a warning; control is not
changed (``core.stuck_request``)."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.stuck_draw import still_warned
from custom_components.vtherm_smart_boiler.core.stuck_request import (
    STUCK_REQUEST_S,
    request_stuck,
)

MINUTE = 60.0
HOUR = 3600.0
ON_AT = 1_000_000.0


def series(*samples: tuple[float, Any]) -> Series[Any]:
    return Series(samples)


def test_the_owners_threshold_is_a_day() -> None:
    assert STUCK_REQUEST_S == 24 * HOUR


@pytest.mark.parametrize(
    ("on_for", "stuck"),
    [(23 * HOUR + 59 * MINUTE, False), (24 * HOUR, False), (24 * HOUR + MINUTE, True)],
    ids=["23h59", "exactly_24h", "24h01"],
)
def test_a_request_on_for_longer_than_a_day_is_stuck(on_for: float, stuck: bool) -> None:
    history = series((ON_AT - HOUR, False), (ON_AT, True))
    assert request_stuck(history, True, ON_AT + on_for) is stuck


def test_one_off_ends_the_run() -> None:
    """A request that went off once, even for a minute, starts again at its next "on"."""
    history = series((ON_AT, True), (ON_AT + 20 * HOUR, False), (ON_AT + 20 * HOUR + MINUTE, True))
    now = ON_AT + 30 * HOUR
    assert not request_stuck(history, True, now)
    assert request_stuck(history, True, ON_AT + 20 * HOUR + MINUTE + STUCK_REQUEST_S + 1.0)


@pytest.mark.parametrize(
    "gap", [None, "unavailable", 3, "on"], ids=["unknown", "text", "number", "on_as_text"]
)
def test_an_unknown_stretch_is_no_break(gap: Any) -> None:
    """Missing and wrong: a stretch unavailable, unknown or of another type is no break — an
    entity that drops out now and then is still caught."""
    history = series((ON_AT, True), (ON_AT + 10 * HOUR, gap), (ON_AT + 11 * HOUR, True))
    assert request_stuck(history, True, ON_AT + STUCK_REQUEST_S + 1.0)


@pytest.mark.parametrize("reading", [None, False], ids=["unknown", "off"])
def test_no_warning_rises_unless_it_reads_on_now(reading: bool | None) -> None:
    """Missing: unreadable now, the request asks nothing (I8), and no warning rises; off now,
    it is not stuck."""
    history = series((ON_AT, True))
    assert not request_stuck(history, reading, ON_AT + 2 * STUCK_REQUEST_S)


def test_an_empty_history_is_not_stuck() -> None:
    """Missing: nothing recorded yet — no start known, no warning."""
    assert not request_stuck(Series(), True, ON_AT)


def test_a_history_that_never_read_on_is_not_stuck() -> None:
    """Contradictory: on now, but the history only ever read off or unknown — no run known yet."""
    history = series((ON_AT, False), (ON_AT + HOUR, None))
    assert not request_stuck(history, True, ON_AT + 2 * STUCK_REQUEST_S)


def test_a_clock_set_back_reads_only_the_past() -> None:
    """Mixed up: the clock set back before the run's start — nothing after now is read, so no
    run lasts longer than it has."""
    history = series((ON_AT, True))
    assert not request_stuck(history, True, ON_AT - HOUR)


@pytest.mark.parametrize(
    ("shown", "stuck", "reading", "kept"),
    [
        (False, True, True, True),  # raised
        (True, False, None, True),  # unknown keeps it
        (True, False, True, True),  # on keeps it
        (True, False, False, False),  # off clears it
        (False, False, True, False),  # never raised
    ],
)
def test_the_warning_stays_until_the_request_reads_off(
    shown: bool, stuck: bool, reading: bool | None, kept: bool
) -> None:
    assert still_warned(shown, stuck, reading, False) is kept
