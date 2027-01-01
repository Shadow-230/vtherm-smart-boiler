"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``): what the tests of the
assistants' tools and of what is told of lifted limits share — a made-up house in which a cold
room, on a valve that lets a little water through, asks for heat beside a room whose valve is
shut and asks for nothing: the sum of the openings is 10 %, short of the 50 % a start needs.
"""

from __future__ import annotations

from typing import Any

from .test_control import Rig
from .test_llm import expose, exposure
from .test_valve_guard_assistants import status
from .valve_guard_house import House, asking, open_house, valve_room

BATH = "climate.fake_bath"
COLD = 5.0  # below 7 °C


def found_in(node: Any, key: str) -> list[Any]:
    """Every value the answer holds under ``key``, wherever it stands."""
    found: list[Any] = []
    if isinstance(node, dict):
        for name, child in node.items():
            if name == key:
                found.append(child)
            found.extend(found_in(child, key))
    elif isinstance(node, list):
        for child in node:
            found.extend(found_in(child, key))
    return found


async def lifted_house(
    rig: Rig,
    *,
    show_bath: bool,
    guard: Any = True,
    bypass: bool = False,
    cold: float | None = COLD,
    opening: int = 10,
    dhw: str | None = None,
    hot_water_signal: bool = True,
    **settings: Any,
) -> House:
    """The cold bathroom asks, its valve at ``opening`` %, the living room's valve shut and quiet;
    control on, its "Control state" exposed to the assistant, the bathroom's thermostat too where
    ``show_bath``. ``guard``: the limit's switch as stored (``None``: none stored)."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "bath", opening)
    asking(rig, "bath", 1.0, current_temperature=cold, temperature=20.0)

    def change(entry_options: dict[str, Any]) -> None:
        if bypass:
            entry_options["boiler"] = {**entry_options["boiler"], "bypass": True}
        if dhw is not None:  # a boiler that heats hot water too (``storage`` or ``combi``)
            entry_options["boiler"] = {**entry_options["boiler"], "dhw": dhw}
        if not hot_water_signal:
            from custom_components.vtherm_smart_boiler.core.signals import Signal

            entry_options["signals"] = {
                name: entity
                for name, entity in entry_options["signals"].items()
                if name != Signal.DHW_ACTIVE.value
            }

    house = await open_house(rig, "water", None, guard=guard, change=change, **settings)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    if show_bath:
        expose(rig.hass, rig.zones.entities["bath"])
    return house


async def warm_up(rig: Rig) -> None:
    await rig.advance(60)


async def status_of(rig: Rig) -> dict[str, Any]:
    return await status(rig)


async def guard_of(rig: Rig) -> dict[str, Any]:
    """The status tool's ``control.valve_guard``, whatever keys it holds (``guard`` of the limit's
    own tests asks for an exact set, which W67 widens)."""
    found = (await status(rig))["control"]["valve_guard"]
    assert isinstance(found, dict)
    return dict(found)
