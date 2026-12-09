"""I19.10, the testing session's list §3, item 11: the plugin's actions called with wrong or
missing data, and "heat hot water now" for an entry that does not run. Each is refused with a clear
error — Home Assistant's own for data its schema refuses, the plugin's in the user's words for
an entry that does not run — and nothing is written to the boiler or its hot water."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import probatio as vol
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceNotFound, ServiceValidationError

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import Rig, rig, start  # noqa: F401
from .test_hot_water_request import Tank, set_up, tank, tank_entry  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

WRONG_SWITCH = {
    "missing": {},
    "nothing": {"enabled": None},
    "text": {"enabled": "maybe"},
    "list": {"enabled": [True]},
    "mapping": {"enabled": {"on": True}},
    "unknown_key": {"enabled": True, "force": True},
}


@pytest.mark.parametrize("on", [True, False], ids=["control_on", "control_off"])
@pytest.mark.parametrize("data", WRONG_SWITCH.values(), ids=WRONG_SWITCH)
async def test_switching_control_with_wrong_data_is_refused_and_changes_nothing(
    rig: Rig, on: bool, data: dict[str, Any]
) -> None:
    """``set_control`` with its field missing, of the wrong type, or with a field it does not
    know: Home Assistant refuses it by the action's schema before the plugin sees it. Control
    stays as it was, and nothing more is written to the boiler than its keep-alives."""
    assert rig.spy is not None
    await start(rig)
    await rig.switch(on)
    await rig.advance(30)
    count = len(rig.gateway.calls)
    with pytest.raises(vol.Invalid):
        await rig.hass.services.async_call(
            DOMAIN, "set_control", data, blocking=True, context=rig.spy.own
        )
    await rig.hass.async_block_till_done()
    assert len(rig.gateway.calls) == count
    assert (rig.state("binary_sensor", "control").state == "on") is on


WRONG_HEAT_NOW: dict[str, dict[str, Any]] = {
    "earlier_field": {"config_entry_id": "x"},
    "nothing": {"config_entry_id": None},
    "list": {"minutes": [5]},
    "mapping": {"entry": {"id": "x"}},
}


@pytest.mark.parametrize("data", WRONG_HEAT_NOW.values(), ids=WRONG_HEAT_NOW)
async def test_heat_now_with_any_field_is_refused_and_asks_nothing(
    hass: HomeAssistant, tank: Tank, data: dict[str, Any]
) -> None:
    """I22: ``heat_hot_water_now`` takes no field — an earlier version's entry included: refused
    by the action's schema; no request, nothing written."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "heat_hot_water_now", data, blocking=True)
    assert not entry.runtime_data.hot_water_request.state.on
    assert tank.written == []
    assert tank.foreign == []


async def test_heat_now_for_an_entry_that_does_not_run_is_refused_in_the_users_words(
    hass: HomeAssistant, tank: Tank
) -> None:
    """ "Heat hot water now" while the plugin's entry is not running: refused with the plugin's
    reason, nothing asked or written."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    try:
        with pytest.raises(ServiceValidationError) as raised:
            await hass.services.async_call(DOMAIN, "heat_hot_water_now", {}, blocking=True)
    finally:
        entry.mock_state(hass, ConfigEntryState.LOADED)
    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "hot_water_request_not_running"
    assert not entry.runtime_data.hot_water_request.state.on
    assert tank.written == []


async def test_the_actions_of_an_unloaded_entry_are_gone(hass: HomeAssistant, tank: Tank) -> None:
    """Once the entry is unloaded its actions go with it: a call is refused by Home Assistant as
    an action that does not exist, and nothing is written."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    calls = {"heat_hot_water_now": {}, "set_control": {"enabled": True}}
    for service, data in calls.items():
        with pytest.raises(ServiceNotFound):
            await hass.services.async_call(DOMAIN, service, data, blocking=True, context=Context())
    assert tank.written == []
