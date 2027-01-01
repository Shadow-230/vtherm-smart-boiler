"""The reason there is no heat, for whoever reads it (the owner, 2027-01-01).

"Heating held" is one general way to read why the plugin holds heat back: an automation or any
plugin may read it, none has to register. So it is there wherever control is set up, whatever holds
are switched on, under a unique ID that stays; and what the three sensors say while the plugin does
not control is what the user guide promises their readers (4.16).
"""

# The fixtures are imported by name: each test's parameter of that name is the fixture pytest
# hands it.
# ruff: noqa: F811
from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (  # the fixtures come with them
    FakeRelay,
    Rig,
    options,
    relay,  # noqa: F401
    rig,  # noqa: F401
    set_up,
    without_control,
)
from .valve_guard_house import MINUTE, PATHS, open_house, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

READ_BY_OTHERS = ("heating_held", "boiler_called", "no_heat")


def entity_of(rig: Rig, entry: MockConfigEntry, key: str) -> str | None:
    """The sensor as another plugin finds it: by the integration and the unique ID alone."""
    return er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize(
    "holds",
    [
        {"guard": None, "cutoff": False},
        {"guard": False, "cutoff": False},
        {"guard": False, "cutoff": True},
        {"guard": True, "cutoff": False},
        {"guard": False, "cutoff": False, "least_pause": True},
    ],
    ids=["none_stored", "all_off", "cutoff", "limit", "pause"],
)
async def test_the_reasons_can_be_read_whatever_holds_are_switched_on(
    rig: Rig, relay: FakeRelay, path: str, holds: dict[str, Any]
) -> None:
    """Every house with control set up has the three sensors, found by their unique IDs, also where
    the plugin has nothing to hold heat back with: then "Heating held" is off and gives no reason,
    while the boiler heats."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, **holds)
    await house.run(MINUTE)
    assert rig.entry is not None
    for key in READ_BY_OTHERS:
        assert entity_of(rig, rig.entry, key) is not None, key
    assert house.heats()
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("may_start") is True


async def test_with_control_off_nothing_is_held_and_the_two_others_do_not_say_off(
    rig: Rig,
) -> None:
    """The guide's rule for control off: "Heating held" is off, as the plugin holds nothing back;
    "Heat call" is unknown and says why; "Gives no heat" is unavailable. Neither of these two may
    read as "off"."""
    valve_room(rig, "living", 20)
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.held().state == "on"  # too few valves open
    await rig.switch(False)
    await house.run(MINUTE)
    assert house.held().state == "off"
    assert house.told("reason") is None
    call = rig.state("binary_sensor", "boiler_called")
    assert call.state == "unknown"
    assert call.attributes["call_reason"] == "not_controlling"
    assert rig.state("binary_sensor", "no_heat").state == "unavailable"


async def test_monitoring_alone_has_none_of_them(rig: Rig) -> None:
    """Without control the plugin holds nothing and cannot tell: no sensor, rather than one that
    always says "off"."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    await set_up(rig, entry)
    for key in READ_BY_OTHERS:
        assert entity_of(rig, entry, key) is None, key
