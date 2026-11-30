"""Hot water as the boiler runs it (I14.20, the owner's decision of 2026-11-30).

The boiler heats hot water by its own logic, with its own setpoint and switch-on difference: a
tank is charged from when it falls that far below the setpoint until it reaches it, and while it
charges the rooms get nothing where hot water has priority. The plugin writes nothing for hot
water; it only shows how the boiler behaves, from the boiler's own "hot water active" and the
hot-water temperature (a tank's, or a combi's outlet), each picked by the user.

A charge is a run of "hot water active": it ends where the boiler stops it, or where the signal
goes unknown — an end not seen —, and a run known again after unknown has no start seen. The
start difference is what the charges show of the switch-on difference where the boiler does not
report it (OpenTherm has no ID for it): across the last charges seen to start, how far below the
setpoint the tank was then — their median, a reading that can be a minute old: approximate.
Each value here is provisional (K4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from .series import Series

# A reading can be a minute old (a gateway's, the owner's report): the tank at a charge's end is
# read that much later, never past now.
LAG_S = 60.0
# The start difference needs this many charges, and reads the last so many of them.
MIN_CHARGES = 3
CHARGES_COUNTED = 10
# A tank this far below its setpoint when a charge begins was not charged by the difference
# (refilled, or set much higher for a while): left out, as a tank above it is.
MAX_START_DIFFERENCE_K = 30.0


@dataclass(frozen=True, slots=True)
class Charge:
    """One run of the boiler heating hot water; ``end`` ``None`` while it runs. ``start_seen``:
    hot water was known off just before; ``end_seen``: known off just after (not unknown). The
    hot-water temperature at its start and at its end, where known."""

    start: float
    end: float | None
    start_seen: bool
    end_seen: bool
    temperature_start: float | None
    temperature_end: float | None

    def seconds(self, now: float) -> float:
        """How long it ran — so far, while it runs."""
        return (now if self.end is None else self.end) - self.start


@dataclass(frozen=True, slots=True)
class ChargeTotals:
    """The charges within a stretch of time, and the seconds of them within it."""

    count: int
    seconds: float


@dataclass(frozen=True, slots=True)
class StartDifference:
    """How far below its setpoint the tank was when the boiler began a charge: the median of
    ``charges`` charges, in kelvin."""

    kelvin: float
    charges: int


def charges(
    active: Series[bool], temperature: Series[float] | None, start: float, end: float
) -> list[Charge]:
    """The charges within ``[start, end)``, ``end`` being now, in time order: one still running at
    ``end`` has no end, one running at ``start`` began before it, unseen."""
    found: list[Charge] = []
    began: float | None = None
    seen = False
    before: bool | None = None
    for segment in active.segments(start, end):
        on = segment.value is True
        if on and began is None:
            began, seen = segment.start, before is False
        elif not on and began is not None:
            found.append(_charge(temperature, began, segment.start, seen, segment.value, end))
            began = None
        before = segment.value
    if began is not None:
        found.append(_charge(temperature, began, None, seen, None, end))
    return found


def _charge(
    temperature: Series[float] | None,
    start: float,
    end: float | None,
    start_seen: bool,
    after: bool | None,
    now: float,
) -> Charge:
    at_start = temperature.value_at(start) if temperature is not None else None
    at_end = (
        temperature.value_at(min(end + LAG_S, now))
        if temperature is not None and end is not None
        else None
    )
    return Charge(start, end, start_seen, after is False, at_start, at_end)


def last_finished(found: Sequence[Charge]) -> Charge | None:
    """The last charge that ended; ``None`` before any."""
    return next((charge for charge in reversed(found) if charge.end is not None), None)


def ongoing(found: Sequence[Charge]) -> Charge | None:
    """The charge running now; ``None`` while none runs."""
    return found[-1] if found and found[-1].end is None else None


def charge_totals(found: Sequence[Charge], since: float, now: float) -> ChargeTotals:
    """The charges that run within ``[since, now]`` and their time within it: today's, from
    midnight."""
    count = 0
    seconds = 0.0
    for charge in found:
        stop = now if charge.end is None else charge.end
        if stop < since or charge.start > now:
            continue
        count += 1
        seconds += max(0.0, min(stop, now) - max(charge.start, since))
    return ChargeTotals(count, seconds)


def start_difference(
    found: Sequence[Charge], setpoint: Series[float] | None
) -> StartDifference | None:
    """The start difference of the last ``CHARGES_COUNTED`` charges (``found`` in time order)
    that can show it — seen to start, the tank and the setpoint known then, the tank below the
    setpoint by at most ``MAX_START_DIFFERENCE_K`` —; ``None`` with fewer than
    ``MIN_CHARGES``, or without the setpoint."""
    if setpoint is None:
        return None
    differences: list[float] = []
    for charge in found:
        target = setpoint.value_at(charge.start)
        if not charge.start_seen or target is None or charge.temperature_start is None:
            continue
        difference = target - charge.temperature_start
        if 0.0 <= difference <= MAX_START_DIFFERENCE_K:
            differences.append(difference)
    counted = differences[-CHARGES_COUNTED:]
    if len(counted) < MIN_CHARGES:
        return None
    return StartDifference(median(counted), len(counted))


def switch_on_difference(value: float | None) -> float | None:
    """The boiler's own switch-on difference as a size: EMS-ESP gives it below the setpoint as a
    negative number, other sources as a positive one."""
    return None if value is None else abs(value)
