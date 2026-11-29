"""The hot-water setpoint (I14.18): the owner's one exception to "nothing written to the
boiler's persistent memory" (decision 7 of 2026-11-29).

A boiler or its gateway may keep the hot-water setpoint (OpenTherm ID 56) in memory that wears
with writes — the OTGW stores every ``SW=`` in its EEPROM, and some boilers keep it in flash
(``research/2026-11-29-i14-dhw-and-otgw-facts.md``). So the plugin writes it only when a person
or an automation changes it — never from a loop, never again on its own, never at a restart —
and at most ``WRITES_PER_DAY`` times in any 24 hours; a write over that is refused. The value
stays within the boiler's own bounds (ID 48) where they are read, within the device's on a
writable entity, else within ``FALLBACK_BOUNDS``. Where the boiler's setpoint is read back, a
value that does not follow is shown as not confirmed.

Every number here is provisional, K4. No Home Assistant imports.
"""

from __future__ import annotations

from collections.abc import Iterable

WRITES_PER_DAY = 10
WINDOW_S = 24 * 3600.0
# Where neither the boiler's bounds nor the device's are known: a common range for stored hot
# water — no scalding setting above it, none that starves the tap below it.
FALLBACK_BOUNDS = (35.0, 65.0)
# Plausible bounds for a hot-water setpoint, in °C: anything outside is a reading gone wrong.
PLAUSIBLE = (10.0, 90.0)
# The read-back shows the value written within this, once it has had this long to report.
READ_BACK_TOLERANCE_K = 0.5
READ_BACK_WAIT_S = 120.0


def recent_writes(writes: Iterable[float], now: float) -> tuple[float, ...]:
    """The writes that count against the limit at ``now``: those of the last 24 hours, and any
    stamped later than ``now`` — a clock set back does not give writes back."""
    return tuple(sorted(t for t in writes if now - t < WINDOW_S))


def writes_left(writes: Iterable[float], now: float) -> int:
    """How many writes the limit still allows at ``now``."""
    return max(0, WRITES_PER_DAY - len(recent_writes(writes, now)))


def _plausible(value: float | None) -> bool:
    return value is not None and PLAUSIBLE[0] <= value <= PLAUSIBLE[1]


def setpoint_bounds(
    boiler: tuple[float | None, float | None],
    device: tuple[float | None, float | None] = (None, None),
) -> tuple[float, float]:
    """The range the setpoint may take: the boiler's own bounds (ID 48) and the device's (a
    writable entity's minimum and maximum), each taken where read and plausible, the narrower
    of both; ``FALLBACK_BOUNDS`` where neither gives a range."""
    lows = [v for v in (boiler[0], device[0]) if v is not None and _plausible(v)]
    highs = [v for v in (boiler[1], device[1]) if v is not None and _plausible(v)]
    low = max(lows) if lows else None
    high = min(highs) if highs else None
    if low is None or high is None or low >= high:
        return FALLBACK_BOUNDS
    return (low, high)


def confirmed(
    shown: float | None, written: float | None, written_at: float | None, now: float
) -> bool | None:
    """Whether the read-back shows the last value written: ``True`` once it does; ``False``
    where it does not ``READ_BACK_WAIT_S`` after the write; ``None`` with nothing to judge — no
    write in this run, no read-back, or still within the wait."""
    if written is None or written_at is None or shown is None:
        return None
    if abs(shown - written) <= READ_BACK_TOLERANCE_K:
        return True
    return False if now - written_at >= READ_BACK_WAIT_S else None
