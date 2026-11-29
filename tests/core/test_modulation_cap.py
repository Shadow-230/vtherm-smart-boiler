"""What is left of the modulation cap (I14.3): the release's read-back."""

from __future__ import annotations

from custom_components.vtherm_smart_boiler.core.modulation_cap import (
    READ_BACK_TOLERANCE_PCT,
    READ_BACK_WAIT_S,
    RELEASED_PCT,
    read_back_shows,
)


def test_the_provisional_values() -> None:
    assert (RELEASED_PCT, READ_BACK_TOLERANCE_PCT, READ_BACK_WAIT_S) == (100.0, 1.0, 120.0)


def test_the_read_back() -> None:
    assert read_back_shows(None, 50) is None
    assert read_back_shows(50.0, 50) is True
    assert read_back_shows(51.0, 50) is True
    assert read_back_shows(52.0, 50) is False
    assert read_back_shows(100.0, 100) is True
