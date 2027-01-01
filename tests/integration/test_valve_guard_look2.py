"""W61.13: the fixes after the second look, in Home Assistant at control's level
(``research/2026-12-31-plan-w61/fixes-5-second-look.md``, points 2 and 4; the plan's R6, R8 and
"Restart, unload, crash").

Written from the fixes' list and the plan, not from the code:

- 2. A tank's burn kept through a restart goes on while the tank's request cannot be read yet (its
  entity unavailable), for ten minutes at most; "off" turns it off at once, "on" keeps it. A kept
  "off" starts nothing.
- 4. A store that says "off" kept and the rooms heated starts nothing in a house with no second
  circuit.

Point 1 (a mixing valve the plugin runs) and point 7 (the comfort correction, not offered to users
now) are tested in ``tests/core/test_controller_valve_guard_look2.py`` only: their rigs here would
need the whole mixing set-up for what ``decide`` shows as well.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CoreState

from .test_control import (
    FLOOR_ASKS,
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
)
from .test_valve_guard_restart import restart
from .valve_guard_house import (
    MINUTE,
    PATHS,
    House,
    asking,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)


def wrote_off(house: House) -> bool:
    """Whether the boiler was ever written "off" since the start."""
    calls = house.record()
    if house.path == "relay":
        return False in calls
    return ("ch", False) in calls


async def tank_house(
    rig: Rig, path: str, relay: FakeRelay, request: str, *, heating: bool = True
) -> House:
    """Home Assistant starting, the rooms' valves at 30 of 50 (the guard holds them), the tank's
    request as ``request`` reads, control resuming what the last run left: the tank's burn
    (``heating``) or its "off"."""
    valve_room(rig, "living", 30)
    rig.hass.states.async_set(FLOOR_ASKS, request)
    return await restart(rig, path, relay, heating=heating, rooms=False, tank=True)


# --- 2. the tank's request cannot be read yet --------------------------------------------------


@both_paths
async def test_a_tanks_burn_goes_on_through_a_request_not_read_yet_and_writes_no_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 2: the tank's entity is unavailable for a minute after the restart, then reads "on":
    the burn goes on all along — not one "off" is written —, the rooms stay held."""
    house = await tank_house(rig, path, relay, STATE_UNAVAILABLE)
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    steps = await house.run(15 * MINUTE)
    assert all(step.heats for step in steps)
    assert house.held().state == "on"
    assert not wrote_off(house)


@both_paths
async def test_a_tanks_burn_is_off_at_once_when_the_request_reads_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 2: unread for a minute, then "off": the burn goes on to that step and is off at it —
    heating off, the rooms held."""
    house = await tank_house(rig, path, relay, STATE_UNAVAILABLE)
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(30)
    assert not house.heats()
    assert house.told("reason") == "valves_too_closed"
    await house.run(5 * MINUTE)
    assert not house.heats()


@both_paths
async def test_a_tanks_burn_is_off_ten_minutes_after_the_start_where_the_request_stays_unread(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 2: the entity never comes back: the burn goes on for the ten minutes after the first
    step and no longer (Home Assistant still starting)."""
    house = await tank_house(rig, path, relay, STATE_UNAVAILABLE)
    steps = await house.run(8 * MINUTE)
    assert all(step.heats for step in steps)
    await house.run(5 * MINUTE)
    assert not house.heats()


@both_paths
async def test_a_kept_off_starts_nothing_while_the_tanks_request_is_unread(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 2, negative: the last command was "off": an unread request, then one reading "on",
    start nothing in the recognition period — nothing is asked of the boiler."""
    house = await tank_house(rig, path, relay, STATE_UNAVAILABLE, heating=False)
    mark = house.mark()
    await house.run(5 * MINUTE)
    assert not house.lit(mark, handed_back=True)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await house.run(4 * MINUTE)
    assert not house.lit(mark, handed_back=True)


# --- 4. a contradictory store -----------------------------------------------------------------


@both_paths
@pytest.mark.parametrize("percent", [0, 30, 40])
async def test_a_kept_off_with_the_rooms_flag_true_starts_nothing_below_x(
    rig: Rig, relay: FakeRelay, path: str, percent: int
) -> None:
    """Point 4: the store says the rooms were heated, yet the command kept is "off": in a house with
    no second circuit nothing starts at 0, 30 or 40 of 50, in the period or after it, and the
    rooms are held."""
    valve_room(rig, "living", percent)
    house = await restart(rig, path, relay, heating=False, rooms=True, tank=False)
    mark = house.mark()
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    await house.run(15 * MINUTE)
    assert not house.lit(mark, handed_back=True)
    assert house.held().state == "on"


@both_paths
async def test_a_kept_off_with_the_rooms_flag_true_starts_at_x_as_any_start_does(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 4: no block either: with the valves at 60 the rooms start by the ordinary rule once
    the period is over."""
    valve_room(rig, "living", 60)
    house = await restart(rig, path, relay, heating=False, rooms=True, tank=False)
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    assert await house.heats_within(12 * MINUTE) is not None
