"""W64.5 (``docs/en/development/plans/plan-w64-boiler-pause.md``): the simulator's action
``set_lockout`` takes an optional field ``pump_stands`` — whether the boiler's pump stands in the
restart wait (``BoilerProfile.pump_stands_in_wait``, test-only, off by default). Left out, the
pump runs in the wait, as on every profile; wrong values are refused and change nothing."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant

from .test_boiler_sim import scenario, setup_sim

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def boiler(hass: HomeAssistant) -> Any:
    return hass.data["boiler_sim"].sim.plant.boiler


async def test_the_profile_stands_no_pump_in_the_wait_until_told(
    hass: HomeAssistant, freezer
) -> None:
    await setup_sim(hass, freezer, gateway=False)
    assert boiler(hass).pump_stands_in_wait is False
    await scenario(hass, "set_lockout", seconds=180)
    assert boiler(hass).pump_stands_in_wait is False  # the field left out: as before


async def test_the_field_sets_and_clears_the_option_and_the_lockout_goes_with_it(
    hass: HomeAssistant, freezer
) -> None:
    await setup_sim(hass, freezer, gateway=False)
    await scenario(hass, "set_lockout", seconds=600, pump_stands=True)
    assert boiler(hass).anti_cycle_s == 600.0
    assert boiler(hass).pump_stands_in_wait is True
    await scenario(hass, "set_lockout", seconds=0, pump_stands=False)
    assert boiler(hass).anti_cycle_s == 0.0
    assert boiler(hass).pump_stands_in_wait is False


async def test_a_lockout_set_without_the_field_puts_the_profiles_own_pump_back(
    hass: HomeAssistant, freezer
) -> None:
    """J4 puts a boiler's own lockout back with only ``seconds``: the pump goes back with it, so
    that no later scenario runs on a pump that stands."""
    await setup_sim(hass, freezer, gateway=False)
    await scenario(hass, "set_lockout", seconds=1200, pump_stands=True)
    await scenario(hass, "set_lockout", seconds=180)
    assert boiler(hass).anti_cycle_s == 180.0
    assert boiler(hass).pump_stands_in_wait is False


@pytest.mark.parametrize("wrong", ["banana", [True], {"on": True}, None, "maybe"])
async def test_a_pump_stands_that_is_no_yes_or_no_is_refused_and_changes_nothing(
    hass: HomeAssistant, freezer, wrong: Any
) -> None:
    await setup_sim(hass, freezer, gateway=False)
    before = boiler(hass)
    with pytest.raises(vol.Invalid):
        await scenario(hass, "set_lockout", seconds=900, pump_stands=wrong)
    assert boiler(hass) == before  # not even the lockout was changed


@pytest.mark.parametrize("seconds", ["soon", -1, 3601, None, [60]])
async def test_a_wrong_lockout_with_the_field_is_refused_whole(
    hass: HomeAssistant, freezer, seconds: Any
) -> None:
    await setup_sim(hass, freezer, gateway=False)
    before = boiler(hass)
    with pytest.raises(vol.Invalid):
        await scenario(hass, "set_lockout", seconds=seconds, pump_stands=True)
    assert boiler(hass) == before


async def test_an_unknown_field_is_still_refused(hass: HomeAssistant, freezer) -> None:
    await setup_sim(hass, freezer, gateway=False)
    with pytest.raises(vol.Invalid):
        await scenario(hass, "set_lockout", seconds=60, pump_stands_in_wait=True)


async def test_another_boiler_fitted_later_is_a_fresh_profile(hass: HomeAssistant, freezer) -> None:
    """``set_boiler`` fits another profile, whose option is off — as every profile's is."""
    await setup_sim(hass, freezer, gateway=False)
    await scenario(hass, "set_lockout", seconds=600, pump_stands=True)
    await scenario(hass, "set_boiler", profile="short_cycling")
    assert boiler(hass).pump_stands_in_wait is False
