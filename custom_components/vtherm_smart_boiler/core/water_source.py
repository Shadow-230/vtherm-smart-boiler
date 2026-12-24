"""W32 (R8): whose water the boiler gives now — the group whose need sets the boiler's water, its
rooms, and whether they call, are held after their last call, or nobody calls. Only told to the
user; it decides nothing. Pure logic."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# The group of the main curve: every room that is on no circuit with water of its own.
MAIN_GROUP = "main"


class WaterBasis(StrEnum):
    """Why a group sets the boiler's water."""

    CALLING = "calling"  # one of its rooms, or its circuit's own request, calls now
    HELD = "held"  # none calls; the hold after its last call still runs
    NOBODY = "nobody"  # no group calls or is held: the water waits


@dataclass(frozen=True, slots=True)
class WaterSource:
    """``groups``: the ids of the groups with the highest need — a circuit's id, or
    ``MAIN_GROUP`` —, in the settings' order; empty for ``NOBODY``. ``rooms``: their rooms that
    call now, or — held — that called last. ``unknown_rooms``: every room of which VT gives
    nothing now, whatever its group."""

    basis: WaterBasis
    groups: tuple[str, ...] = ()
    rooms: tuple[str, ...] = ()
    unknown_rooms: tuple[str, ...] = ()
