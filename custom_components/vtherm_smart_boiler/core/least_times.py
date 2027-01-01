"""The least pause after heating: once the plugin has turned heating off, nothing starts again
before the pause is over (W4).

For boilers that start often. Off unless the user switches it on. This module only works out
where the pause stands, at every control step, control on or off (``follow_pause``); control
applies it (``core.controller``). Hot water is not touched, and the pause goes on counting under
it. The rules, by ``docs/en/development/plans/plan-w61-enough-flow.md`` (the owner's yes of
2027-01-01):

1. The option off, or none given, holds nothing (``off``); one that cannot be used
   (``pause_problem``) holds nothing either (``invalid``).
2. It counts from the step at which the plugin turned heating off, for whatever reason, not from
   the flame going out (R15). Control says which step that was; a hand-back is none.
3. It never stops a burn (R16): while the plugin heats it holds nothing (``free``), and the stop
   before that burn is forgotten.
4. It lasts as many minutes as the option says now: a change of them in a pause acts at once.
5. One stop gives one pause, never longer than set. A stop later than now — the wall clock set
   back, a stored moment from the future — counts from the step that found it; a pause that is
   over stays over.

Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum

MINUTE = 60.0
# The pause, minutes. Boilers' own waits after a burn are 2.5 to 5 minutes from the factory with
# most makers (the plan's fact 33); rooms with fan convectors cool in a few minutes, hence the top.
# The bounds and the start value are the plugin's own, provisional (K4).
PAUSE_MIN_MIN, PAUSE_MAX_MIN, PAUSE_DEFAULT_MIN = 3, 10, 5


class PauseStatus(StrEnum):
    OFF = "off"  # no option, or the option off
    INVALID = "invalid"  # a stored value cannot be used: holds nothing
    FREE = "free"  # holds nothing: heating goes on, or may start
    PAUSING = "pausing"  # nothing starts until the pause is over


@dataclass(frozen=True, slots=True)
class PauseConfig:
    """The option as control reads it. Never raises: a value that cannot be used is kept as it is,
    and ``pause_problem`` finds it."""

    on: bool = True
    minutes: float | None = PAUSE_DEFAULT_MIN


@dataclass(frozen=True, slots=True)
class PauseState:
    """The pause after a step: its status; when the plugin last turned heating off (never later
    than the step; ``None`` while it heats, with the option off and where no stop is known); and
    when the pause ends, only while it runs. ``given``: that stop as it was given, to tell one
    later than now seen again (rule 5)."""

    status: PauseStatus = PauseStatus.OFF
    stopped_at: float | None = None
    until: float | None = None
    given: float | None = field(default=None, compare=False, repr=False)

    @property
    def pausing(self) -> bool:
        return self.status is PauseStatus.PAUSING


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def pause_problem(minutes: object) -> bool:
    """Whether the pause's length cannot be used: missing, no finite number, or out of bounds.
    Only the bounds count, never the step. The form and the stored value's reader share it."""
    number = _finite(minutes)
    return number is None or not PAUSE_MIN_MIN <= number <= PAUSE_MAX_MIN


def follow_pause(
    previous: PauseState,
    config: PauseConfig | None,
    now: float,
    *,
    heating: bool,
    stopped_at: float | None,
) -> PauseState:
    """The pause after this step (the module's rules): from the ``previous`` state, the option
    (``config``; ``None``: off), whether the plugin asks the boiler for any heat (``heating``), and
    when it last turned heating off (``stopped_at``; ``None``, or no finite number: no stop is
    known, so nothing is waited for). Never raises."""
    if config is None or not config.on:
        return PauseState(PauseStatus.OFF)
    minutes = _finite(config.minutes)
    if minutes is None or pause_problem(minutes):
        return PauseState(PauseStatus.INVALID)
    given = _finite(stopped_at)
    if heating or given is None:
        return PauseState(PauseStatus.FREE)
    stop, known = min(given, now), previous.stopped_at
    if known is not None and given in (known, previous.given):  # the same stop, seen again
        stop = min(known, now)
        if previous.status is PauseStatus.FREE:  # rule 5: its pause is over
            return PauseState(PauseStatus.FREE, stop, given=given)
    until = stop + minutes * MINUTE
    if now < until:
        return PauseState(PauseStatus.PAUSING, stop, until, given)
    return PauseState(PauseStatus.FREE, stop, given=given)
