"""W62: a zone's way for the water, as the low-flow warning reads it — pure rules.

The warning asks whether any room lets water through. A valve tells it by its own opening, a
relay by whether it is on. Never read by control, the choice of the water or the analyses: they
keep reading VT's share (``ZoneState.valve_open``, ``ZoneState.on_percent``).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from .readings import ZONE_OPEN

_UNREADABLE = frozenset({"unavailable", "unknown"})
_DEFAULT_MAX = 100.0  # a valve entity that gives no ``max``: percent


def _number(value: object) -> float | None:
    """A finite number from a number or its text; ``None`` for anything else (a bool included)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None
    return number if math.isfinite(number) else None


def valve_reading(state: object, maximum: object) -> float | None:
    """A valve entity's opening, 0 (shut) to 1 (open): its state text over its ``max`` attribute
    (100 where it gives none, no finite number, a bool, or not above 0). ``None`` where the
    state is unavailable, unknown, no number, below 0 or above the maximum."""
    if not isinstance(state, str) or state in _UNREADABLE:
        return None
    opening = _number(state)
    top = _number(maximum)
    if top is None or top <= 0.0:
        top = _DEFAULT_MAX
    if opening is None or opening < 0.0 or opening > top:
        return None
    return opening / top


def widest_valve(openings: Sequence[float | None]) -> float | None:
    """The widest of a zone's valves, 0 to 1. With one not known, only an opening above
    ``ZONE_OPEN`` on another counts (an open one settles it whatever the lost one does); else
    ``None``. ``None`` for no valve at all."""
    known = [opening for opening in openings if opening is not None]
    if not known:
        return None
    widest = max(known)
    if len(known) < len(openings) and widest <= ZONE_OPEN:
        return None
    return widest


def relay_path(
    active: bool | None, started: bool, states: Sequence[str | None], inverted: bool
) -> float | None:
    """A relay zone's way, 1 (open) or 0 (closed). Open while VT says a device is active
    (``active``, which VT knows inverted). Closed only where VT has started the thermostat,
    says none is active, and every relay it drives reads its own "off" ("on" where
    ``inverted``): VT says "none active" also of a relay it cannot read. Else ``None``."""
    if active is True:
        return 1.0
    if not (started and active is False and states):
        return None
    off = "on" if inverted else "off"
    return 0.0 if all(state == off for state in states) else None
