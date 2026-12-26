"""F40 (the J4 run on ``qas`` 634eb54): two temperature sensors told their °C value as °F.

The "Building heating threshold" (``heating_threshold``) and "Minimum flow temperature for mild
weather" (``lowest_water_suggestion``) keep their value in °C and carry the temperature device
class; with Home Assistant in °F the state must be the converted value (15 °C reads 59 °F, not
15 °F), in metric it stays as it is, and a sensor with no value stays unknown, with no crash.
The rigs are the building tests' and the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM, UnitSystem

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES, FakeBoiler, analyse_now
from .test_building import DAY, measured, stored
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    short_burns,
    suggestion_sensor,
)
from .test_setup import entity_id, entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

NOW = datetime(2026, 2, 1, tzinfo=UTC)
SYSTEMS = [
    pytest.param(US_CUSTOMARY_SYSTEM, "°F", id="fahrenheit"),
    pytest.param(METRIC_SYSTEM, "°C", id="celsius"),
]


def shown(celsius: float, unit: str) -> float:
    """A temperature in °C as Home Assistant should show it in ``unit``."""
    return celsius * 9 / 5 + 32 if unit == "°F" else celsius


async def threshold_state(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    system: UnitSystem,
    stored_threshold: tuple[float, float] | None,
) -> State:
    """The heating threshold sensor's state with Home Assistant in ``system``; the measured
    threshold and its confidence, or none (then the class default stays in use)."""
    hass.config.units = system
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    if stored_threshold is not None:
        value, confidence = stored_threshold
        hass_storage[f"{DOMAIN}.{entry.entry_id}"] = stored(
            entry,
            measured={"heating_threshold": measured(value, confidence, NOW.timestamp() - DAY)},
        )
    await setup(hass, entry)
    state = hass.states.get(entity_id(hass, entry, "sensor", "heating_threshold"))
    assert state is not None
    return state


@pytest.mark.parametrize(("system", "unit"), SYSTEMS)
async def test_the_default_heating_threshold_is_converted_to_home_assistants_unit(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    system: UnitSystem,
    unit: str,
) -> None:
    """A threshold in use at the class default of 15 °C reads 59 °F in °F, and 15 °C in metric
    — never 15 °F."""
    state = await threshold_state(hass, hass_storage, freezer, system, None)
    assert state.attributes["unit_of_measurement"] == unit
    assert state.attributes["source"] == "default"
    assert float(state.state) == pytest.approx(shown(15.0, unit), abs=0.05)


@pytest.mark.parametrize(("system", "unit"), SYSTEMS)
async def test_a_measured_heating_threshold_is_converted_and_agrees_with_its_attribute(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    system: UnitSystem,
    unit: str,
) -> None:
    """A measured 17.5 °C reads 63.5 °F in °F; the state and the ``measured`` attribute are
    the same temperature in the same unit (the attribute was already converted)."""
    state = await threshold_state(hass, hass_storage, freezer, system, (17.5, 0.6))
    assert state.attributes["unit_of_measurement"] == unit
    assert state.attributes["source"] == "measured"
    assert float(state.state) == pytest.approx(shown(17.5, unit), abs=0.05)
    assert float(state.state) == pytest.approx(state.attributes["measured"], abs=0.05)


async def test_a_heating_threshold_is_never_the_celsius_figure_under_a_fahrenheit_label(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """The J4 finding itself: a °C value told as °F. In °F the figure is far from the °C one."""
    state = await threshold_state(hass, hass_storage, freezer, US_CUSTOMARY_SYSTEM, (17.5, 0.6))
    assert state.attributes["unit_of_measurement"] == "°F"
    assert float(state.state) != 17.5
    assert float(state.state) > 60.0  # a house heats below 17.5 °C, not 17.5 °F


# --- the lowest-water suggestion ----------------------------------------------------------------

SETPOINT = 38.0  # the lowest setpoint the boiler showed; thirty short burns suggest it + 2 K


async def started_with_burns(rig: Rig, system: UnitSystem) -> None:
    """Control off, the CH setpoint signal mapped, thirty short burns at ``SETPOINT`` and twenty
    long ones 10 K warmer (W53: a mostly short band alone is "short everywhere"): the suggestion
    is the band's upper edge, ``SETPOINT`` + 2 K, 40 °C."""
    rig.hass.config.units = system
    entry_options = options(rig.zones)
    entry_options["signals"] = entry_options["signals"] | {
        "ch_setpoint": BOILER_ENTITIES[Signal.CH_SETPOINT]
    }
    await set_up(rig, add_entry(rig, entry_options))
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    short_burns(
        coordinator,
        dt_util.utcnow().timestamp(),
        SETPOINT,
        read_back=False,
        then=(SETPOINT + 10.0, 620.0, 20),
    )
    await analyse_now(coordinator)


@pytest.mark.parametrize(("system", "unit"), SYSTEMS)
async def test_the_lowest_water_suggestion_is_converted_to_home_assistants_unit(
    rig: Rig, system: UnitSystem, unit: str
) -> None:
    """A suggestion of 40 °C reads 104 °F in °F and 40 °C in metric; its reference attribute
    (38 °C) is in the same unit."""
    await started_with_burns(rig, system)
    state = suggestion_sensor(rig)
    assert state.attributes["state"] == "suggestion"
    assert state.attributes["unit_of_measurement"] == unit
    assert float(state.state) == pytest.approx(shown(40.0, unit), abs=0.05)
    assert state.attributes["reference"] == pytest.approx(shown(SETPOINT, unit), abs=0.05)


async def test_a_suggestion_in_fahrenheit_is_not_the_celsius_figure_under_a_fahrenheit_label(
    rig: Rig,
) -> None:
    """The J4 finding itself: 40 °C told as 40 °F."""
    await started_with_burns(rig, US_CUSTOMARY_SYSTEM)
    state = suggestion_sensor(rig)
    assert float(state.state) != 40.0
    assert float(state.state) == pytest.approx(104.0, abs=0.05)


@pytest.mark.parametrize(("system", "unit"), SYSTEMS)
async def test_without_a_suggestion_the_sensor_is_unknown_in_either_system(
    rig: Rig, system: UnitSystem, unit: str
) -> None:
    """No short burns, no suggestion: unknown, not a number, not a crash, in either unit."""
    rig.hass.config.units = system
    entry_options = options(rig.zones)
    entry_options["signals"] = entry_options["signals"] | {
        "ch_setpoint": BOILER_ENTITIES[Signal.CH_SETPOINT]
    }
    await set_up(rig, add_entry(rig, entry_options))
    assert rig.entry is not None
    await analyse_now(rig.entry.runtime_data)
    state = suggestion_sensor(rig)
    assert state.state == "unknown"
    assert state.attributes["unit_of_measurement"] == unit
    registered = er.async_get(rig.hass).async_get(state.entity_id)
    assert registered is not None  # the entity stays; only its value is missing
