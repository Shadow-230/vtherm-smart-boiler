"""W61 ("Possible before a regular VT 14"; ``docs/en/development/plans/plan-w61-enough-flow.md``):
the real VT, not a stand-in — the pinned one, 13.0.2 — asks no central boiler decider, so the
plugin's guard of open valves is not offered on it (``boiler_decider.vt_asks_decider`` is false),
and ``vtherm_api``'s own refusal, "not supported", is what it says.

Written from the plan, not from the code. The early warning's newest VT (``VENDOR_VERSIONS_PINNED``
"0") may ask one: there only that the question is answered without an error is checked.
"""

from __future__ import annotations

import os

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from vtherm_api.central_boiler import CentralBoilerDeciderNotSupportedError
from vtherm_api.vtherm_api import VThermAPI

from custom_components.vtherm_smart_boiler.boiler_decider import vt_asks_decider
from custom_components.vtherm_smart_boiler.const import VT_DOMAIN

from .conftest import requires_vendor
from .test_vendor import room_and_boiler, setup, vt_thermostat

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

PINNED = os.environ.get("VENDOR_VERSIONS_PINNED", "1") != "0"


async def started_vt(hass: HomeAssistant) -> None:
    """The plugin and a real VT thermostat, through Home Assistant's start."""
    entry = await room_and_boiler(hass)
    hass.set_state(CoreState.starting)
    await setup(hass, entry)
    await setup(hass, vt_thermostat())
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()


async def test_the_real_vt_asks_no_decider(hass: HomeAssistant) -> None:
    await started_vt(hass)
    assert VT_DOMAIN in hass.config.components
    answer = vt_asks_decider(hass)
    assert isinstance(answer, bool)
    if PINNED:
        assert answer is False


async def test_the_real_vt_refuses_the_request_as_not_supported(hass: HomeAssistant) -> None:
    """What the answer rests on: the public interface of ``vtherm_api`` 0.15.0 and VT 13.0.2."""
    await started_vt(hass)
    api = VThermAPI.get_vtherm_api(hass)
    if not hasattr(api, "request_central_boiler_decision"):
        pytest.skip("this vtherm_api has no central boiler decider")
    if not PINNED:
        return
    with pytest.raises(CentralBoilerDeciderNotSupportedError):
        api.request_central_boiler_decision()


async def test_asking_changes_nothing_in_the_real_vt(hass: HomeAssistant) -> None:
    """The question is asked at each opening of the form: the room and VT's state as before."""
    await started_vt(hass)
    before = {s.entity_id: s.state for s in hass.states.async_all("climate")}
    for _ in range(3):
        vt_asks_decider(hass)
    await hass.async_block_till_done()
    assert {s.entity_id: s.state for s in hass.states.async_all("climate")} == before
