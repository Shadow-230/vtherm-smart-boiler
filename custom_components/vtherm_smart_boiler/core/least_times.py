"""The least pause after heating (W4): the bounds, the option and its check.

Only what the settings need; the rest of this module is written beside it (the pause's state and
its rule). Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# The pause's bounds and its start value, minutes. The plugin's own, provisional (K4).
PAUSE_MIN_MIN, PAUSE_MAX_MIN, PAUSE_DEFAULT_MIN = 3, 10, 5

_EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class PauseConfig:
    """The option as control reads it: the pause in minutes. Never raises: a value that cannot be
    used is kept as it is, and ``pause_problem`` names it."""

    on: bool = True
    minutes: float | None = PAUSE_DEFAULT_MIN


def pause_problem(minutes: object) -> bool:
    """Whether the pause cannot be used: no finite number (a flag, NaN, ±inf, text, none) or one
    outside the bounds. Only the bounds count, never the step. The form and the stored value's
    reader share it."""
    if isinstance(minutes, bool) or not isinstance(minutes, int | float):
        return True
    try:
        number = float(minutes)
    except OverflowError:  # an integer too large for a float
        return True
    if not math.isfinite(number):
        return True
    return not (PAUSE_MIN_MIN - _EPSILON <= number <= PAUSE_MAX_MIN + _EPSILON)
