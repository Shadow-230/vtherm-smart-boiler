"""W32 (R8): whose water the boiler gives now — the group whose need sets the boiler's water, its
rooms, and whether they call, are held after their last call, or nobody calls. Only told to the
user; it decides nothing.

``HouseWaters`` is the same for the past: whose water a house has, and whether it was a given
group's water throughout a stretch of the history (``History.water``). What the plugin says of the
main curve, the lowest water or a long burn is judged only from the hours of that water. Pure
logic."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .series import Series

# The group of the main curve: every room that is on no circuit with water of its own.
MAIN_GROUP = "main"
# In the history, in place of a group: control did not hold the boiler, whose own curve or another
# device set the water. No circuit's id begins so.
DEVICE_WATER = "*device"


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


@dataclass(frozen=True, slots=True)
class HouseWaters:
    """Whose water a house has by its settings now. ``groups``: the ids of the groups, one in a
    house where everyone shares a water; ``rooms``: each group's rooms, ``rest`` the group that
    also has the rooms no group lists."""

    groups: tuple[str, ...] = (MAIN_GROUP,)
    rooms: tuple[frozenset[str], ...] = (frozenset(),)
    rest: str | None = MAIN_GROUP

    @property
    def several(self) -> bool:
        """Whether there is more than one water: only then does anything say whose it means."""
        return len(self.groups) > 1

    def has(self, group: str, zone_id: str) -> bool:
        """Whether the room is the group's: listed by it, or — ``rest`` — by none."""
        listed = [g for g, rooms in zip(self.groups, self.rooms, strict=True) if zone_id in rooms]
        return group in listed or (not listed and group == self.rest)

    def given(self, water: Series[tuple[str, ...]], holder: str, start: float, end: float) -> bool:
        """Whether the water was ``holder``'s — a group's, or ``DEVICE_WATER`` — throughout
        ``[start, end)``, by the history's ``water``: with several waters a moment not known is
        not its. A house with one water counts every moment but those known to be the water of a
        circuit the settings no longer have."""
        values = [segment.value for segment in water.segments(start, end)]
        if self.several:
            return bool(values) and all(value is not None and holder in value for value in values)
        kept = {DEVICE_WATER, *self.groups}
        return all(not value or not kept.isdisjoint(value) for value in values)


ONE_WATER = HouseWaters()
