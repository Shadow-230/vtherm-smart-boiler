"""I19.5: a circuit's request on for a day without a break (the owner's decision of 2026-12-06).

A circuit run by other automation asks for heat through an entity of its own
(``core.circuit_requests``): while it reads on, the boiler heats for that circuit and its water
stays at its need, whatever VT says. An entity stuck on — an automation that never turns its
helper off, or an entity picked that means something else — keeps the boiler heating for nobody.
Control does not change: a circuit may really ask for a whole day in hard frost, and taking its
heat away is the risk the plugin does not take. A warning names the circuit and its entity once
it has read on for longer than ``STUCK_REQUEST_S`` without a break, and stays until it reads off.

A run is read as a hot-water signal's (``core.stuck_draw.run_start``): it starts at the first "on"
after the last "off"; a stretch unknown or unavailable is no break; its start comes from the
plugin's history of the entity, so a restart does not start it again.
"""

from __future__ import annotations

from typing import Any

from .series import Series
from .stuck_draw import HOUR, run_start, signal_on

# A day: longer than any request the plugin can tell from a real one (the owner's decision of
# 2026-12-06).
STUCK_REQUEST_S = 24 * HOUR


def request_stuck(series: Series[Any], reading: bool | None, now: float) -> bool:
    """The request reads on now (``reading``) and has read on without a break for longer than
    ``STUCK_REQUEST_S``, by its history (``series``: every change, with what it read; a value
    other than on or off is unknown — no break)."""
    if reading is not True:
        return False
    start = run_start((series,), signal_on, now)
    return start is not None and now - start > STUCK_REQUEST_S
