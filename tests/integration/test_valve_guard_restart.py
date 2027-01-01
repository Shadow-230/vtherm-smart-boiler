"""W61.13: the fixes after the control critique, in Home Assistant at control's level
(``research/2026-12-31-plan-w61/fixes-1-control.md``, points 1 to 5; the plan's R2, R5, R6, R11,
R19, R20, "Who wins" and "Restart, unload, crash").

Written from the fixes' list and the plan, not from the code:

- 1. What the last burn was for is stored at once and kept across a restart and a save of the
  settings: the second circuit alone is a burn for the rooms, a passing tank's is none.
- 3. No lock and no alarm where VT is gone for half an hour in summer.
- 4. VT's delay last told is the guard's opening time only; I23 and the diagnostics read none.
- 5. The gap of "Gives no heat" after a hold ends within a minute.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import CoreState
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import section_as_migrated
from custom_components.vtherm_smart_boiler.vtherm_link import (
    VThermLink,
    register_thermostat,
    unregister_thermostat,
)

from .guard_support import DEFAULTS, KEYS, NUMBERS, SWITCH
from .harness import FakeVtThermostat, vt_central_settings
from .second_circuit_support import (
    EMS_ESP,
    ESPHOME,
    SWITCH2,
    WATER2,
    devices,
    held,
    room,
    second_options,
    second_state,
    to,
)
from .test_control import (
    FLOOR_ASKS,
    START,
    FakeRelay,
    Rig,
    add_current_entry,
    control_key,
    not_started,
    only_saves_made_at_once,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
    set_up,
)
from .valve_guard_house import (
    MINUTE,
    NOT_KNOWN,
    TOO_CLOSED,
    House,
    asking,
    lose,
    obeying_vt,
    open_house,
    quiet,
    relay_room,
    relay_says,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR = 60 * MINUTE
BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
TEN_MINUTES = 10 * MINUTE


def stored_command(hass_storage: dict[str, Any], rig: Rig) -> Any:
    """The last command as the control store holds it."""
    assert rig.entry is not None
    return hass_storage[control_key(rig.entry)]["data"].get("last_command")


def burn_of(rig: Rig, *, heating: bool, rooms: bool | None, relays: bool = False) -> Any:
    """The control store of a run that was cut off in a burn: its last command with the flag of what
    the burn was for (``None``: a store from before the flag)."""

    def write(entry: MockConfigEntry) -> None:
        command: dict[str, Any] = {
            "heating": heating,
            "setpoint": None if relays or not heating else 45.0,
            "at": START.timestamp(),
        }
        if rooms is not None:
            command["rooms"] = rooms
        seed_stores(
            rig.storage,
            entry,
            {
                "enabled": True,
                "controlling": True,
                "last_command": command,
                "taken_with": copy.deepcopy(dict(entry.options["control"])),
            },
            "0.2.2",
        )

    return write


# --- 1. the second circuit alone ----------------------------------------------------------------


def guard_keys(**changes: Any) -> dict[str, Any]:
    """The guard on with its usual numbers (X 50, Y 25, T 3, W 2), ``changes`` laid over."""
    return {SWITCH: True, "valve_guard_start": 50, "valve_guard_stop": 25,
            "valve_guard_opening_min": 3, "valve_guard_wait_min": 2} | changes  # fmt: skip


async def second_house(
    rig: Rig,
    connection: str,
    *,
    bath: Any = 80,
    living: Any = 0,
    stored: Any = None,
    starting: bool = False,
    **control: Any,
) -> House:
    """The radiators upstairs and the floor on the second circuit, the guard on, control switched
    on. ``stored``: writes the control store an earlier run left (and the entry is set up while
    Home Assistant starts, VT's rooms not started yet, with ``starting``)."""
    if starting:
        rig.hass.set_state(CoreState.starting)
    devices(rig)
    rig.zones.give_valves("bath", bath)
    rig.zones.give_valves("living", living)
    if starting:
        for name in ("living", "bath"):
            not_started(rig, name)
    entry_options = second_options(rig, connection)
    entry_options["control"] = section_as_migrated(entry_options["control"] | guard_keys(**control))
    entry = add_current_entry(rig, entry_options)
    if stored is not None:
        stored(entry)
    await set_up(rig, entry)
    house = House(rig, "water")
    if not starting:
        await rig.switch(True)
    return house


async def floor_calls(rig: Rig) -> None:
    """The floor's room calls, the radiators' is satisfied; VT's helper follows."""
    room(rig, "living", False)
    room(rig, "bath", True)


def second_is_on(rig: Rig) -> bool:
    return second_state(rig)["phase"] == "heating"


@BOTH
async def test_the_second_circuit_alone_stores_its_burn_as_one_for_the_rooms_at_once(
    rig: Rig, connection: str, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 2, 4: the floor alone heats (circuit 1 is not enabled): the last command is stored
    at once, and it says the rooms were heated."""
    house = await second_house(rig, connection)
    only_saves_made_at_once(rig, monkeypatch)
    await floor_calls(rig)
    await house.run(5 * MINUTE)
    assert second_is_on(rig)
    command = stored_command(hass_storage, rig)
    assert command is not None
    assert command["rooms"] is True
