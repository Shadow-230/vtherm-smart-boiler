"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``): what the tests of a room too small
to heat alone share, in Home Assistant — the two settings' names, the one code, a made-up house: a
living room on a valve in percent and a bathroom on one relay, which the user marked.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.helpers import entity_registry as er

from .test_control import FakeRelay, Rig
from .valve_guard_house import House, open_house, relay_room, valve_room

SMALL_ROOMS = "valve_guard_small_rooms"
# W67: the rooms that keep the limits near freezing (stored), and the form's field for them, which
# is ticked the other way round (the rooms that ignore the limits). The tick W66 had is gone.
FROST_KEPT = "valve_guard_frost_kept"
FROST_ROOMS = "valve_guard_frost_rooms"
SMALL_KEYS = (SMALL_ROOMS, FROST_KEPT)
WAIT_REASON = "small_rooms_wait"
NEVER = "valve_guard_small_rooms_never"

# A room lifts the limits below 7 °C, until it has 9 °C (the owner, 2027-01-01).
FROST, FROST_OVER = 7.0, 9.0


def small_stored(rig: Rig) -> dict[str, Any]:
    """The two settings as the options hold them (one never written is absent)."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {key: control[key] for key in SMALL_KEYS if key in control}


def climates(rig: Rig, *rooms: str) -> list[str]:
    """The thermostats of these rooms, as the list stores them."""
    return [rig.zones.entities[room] for room in rooms]


async def small_house(
    rig: Rig,
    path: str = "water",
    relay: FakeRelay | None = None,
    *,
    opening: Any = 0,
    marked: Any = ("bath",),
    kept: tuple[str, ...] = (),
    more: Callable[[], None] | None = None,
    **settings: Any,
) -> House:
    """The living room's valve at ``opening``, asking for nothing; the bathroom's relay on and
    calling. ``marked``: the rooms on the list, or, no tuple, the stored value as it is; ``kept``:
    the rooms that keep the limits near freezing (W67), as room names, none at first, so every room
    lifts them; ``more`` adds rooms before the plugin is set up."""
    if "living" not in rig.zones.thermostats or not rig.zones.thermostats["living"].settings.get(
        "underlying_entity_ids"
    ):
        valve_room(rig, "living", opening, asks=False)
    if "bath" not in rig.zones.entities:
        relay_room(rig, "bath", "on")
    if more is not None:
        more()
    stored = climates(rig, *marked) if isinstance(marked, tuple) else marked
    keeping = {FROST_KEPT: climates(rig, *kept)} if kept else {}
    return await open_house(rig, path, relay, **{SMALL_ROOMS: stored} | keeping | settings)


async def rename_room(rig: Rig, room: str, new: str) -> None:
    """The user gives the room's thermostat another entity ID: its state moves, and VT hands it
    over under the new one."""
    old = rig.zones.entities[room]
    state = rig.hass.states.get(old)
    assert state is not None
    rig.zones.stop(room)
    rig.hass.states.async_remove(old)
    er.async_get(rig.hass).async_update_entity(old, new_entity_id=new)
    rig.hass.states.async_set(new, state.state, state.attributes)
    rig.zones.entities[room] = new
    rig.zones.thermostats[room].entity_id = new
    rig.zones.hand(room)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def remove_room(rig: Rig, room: str) -> str:
    """The user deletes the room's thermostat in VT. Returns the entity ID it had."""
    entity = rig.zones.entities.pop(room)
    rig.zones.stop(room)
    rig.zones.thermostats.pop(room)
    rig.zones.last.pop(room, None)
    er.async_get(rig.hass).async_remove(entity)
    rig.hass.states.async_remove(entity)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return entity
