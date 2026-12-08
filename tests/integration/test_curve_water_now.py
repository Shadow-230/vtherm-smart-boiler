"""I20.9 (the owner's request and decision of 2026-12-06): the sensor "Curve water now" — the water
the plugin's curve gives at the outdoor temperature control uses now, between the lowest and the
highest water, control on or off. With control off it is a preview to set beside the boiler's own
water on one chart; "Control flow setpoint" stays unknown, Control state's ``target`` empty."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control import ControlStatus
from custom_components.vtherm_smart_boiler.control_config import ControlOptions, WritePath
from custom_components.vtherm_smart_boiler.core.curve import CURVE_BEND, DEFAULT_SLOPE, curve_of
from custom_components.vtherm_smart_boiler.core.curve_view import curve_water
from custom_components.vtherm_smart_boiler.sensor import (
    CurveWaterNowSensor,
    curve_water_attributes,
    curve_water_now,
)

from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    LOWEST,
    OUTDOOR,
    Rig,
    add_current_entry,
    issue,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEY = "curve_water_now"
# Mild weather and a curve shifted down: the curve's own water below any lowest water.
MILD = 19.0
LOW_CURVE = {"slope": 1.0, "shift": -5.0}


def shown(rig: Rig) -> Any:
    return rig.state("sensor", KEY)


def curve_value(rig: Rig) -> float:
    """The water ``core.curve_view.curve_water`` gives at the outdoor temperature control uses
    now, for the curve and limits the entry runs on."""
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    loop = control.options.loop.control
    outdoor = control.status.outdoor_effective
    assert outdoor is not None
    lowest = not control.options.lowest_water_stand_in
    return curve_water(
        loop.curve, loop.limits, loop.circuit_max, loop.boiler_max, outdoor, lowest=lowest
    )


async def test_with_control_off_it_shows_the_curves_water_as_a_preview(rig: Rig) -> None:
    """Monitoring: the curve's water at the outdoor temperature control uses now, with what it
    rests on; a preview only. "Control flow setpoint" stays unknown and Control state's
    ``target`` empty: the preview never fills them."""
    await start(rig)
    await rig.advance(60)
    state = shown(rig)
    assert float(state.state) == round(curve_value(rig), 1) == EXPECTED
    assert state.attributes["unit_of_measurement"] == "°C"
    assert state.attributes["device_class"] == "temperature"
    assert state.attributes["state_class"] == "measurement"
    assert {
        key: state.attributes[key]
        for key in (
            "slope",
            "shift",
            "exponent",
            "lowest_water",
            "highest_water",
            "outdoor",
            "outdoor_source",
            "drives_boiler",
        )
    } == {
        "slope": 1.0,
        "shift": 0.0,
        "exponent": CURVE_BEND,
        "lowest_water": LOWEST,
        "highest_water": 70.0,
        "outdoor": OUTDOOR,
        "outdoor_source": "sensor",
        "drives_boiler": False,
    }
    # I22 (the owner's decision of 2026-12-08): the comfort correction, not offered, is not shown.
    assert "comfort_correction" not in state.attributes
    assert rig.state("sensor", "control_setpoint").state == "unknown"
    assert rig.state("sensor", "control_state").attributes["target"] is None
    rig.outdoor = OUTDOOR - 6.0  # a cold snap is followed at once, control off
    await rig.advance(60)
    assert float(shown(rig).state) == round(curve_of(1.0, 0.0).flow(OUTDOOR - 6.0), 1)
    assert rig.state("sensor", "control_setpoint").state == "unknown"


async def test_it_drives_the_boiler_only_while_control_is_on(rig: Rig) -> None:
    await start(rig)
    await rig.advance(60)
    assert shown(rig).attributes["drives_boiler"] is False
    await rig.switch(True)
    await rig.advance(60)
    assert shown(rig).attributes["drives_boiler"] is True
    assert float(shown(rig).state) == round(curve_value(rig), 1)
    await rig.switch(False)
    await rig.advance(60)
    assert shown(rig).attributes["drives_boiler"] is False


@pytest.mark.parametrize(
    ("outdoor", "curve", "limit"),
    [(MILD, LOW_CURVE, "lowest_water"), (-20.0, {"slope": 3.0}, "highest_water")],
)
async def test_it_is_held_at_the_lowest_and_the_highest_water(
    rig: Rig, outdoor: float, curve: dict[str, float], limit: str
) -> None:
    rig.outdoor = outdoor
    await start(rig, curve=curve)
    await rig.advance(60)
    state = shown(rig)
    raw = curve_of(curve["slope"], curve.get("shift", 0.0)).flow(outdoor)
    assert raw < LOWEST if limit == "lowest_water" else raw > 70.0
    assert float(state.state) == state.attributes[limit] == round(curve_value(rig), 1)


async def test_without_a_lowest_water_entered_nothing_holds_it_up(rig: Rig) -> None:
    """The owner's decision of 2026-11-30: a standard boiler without its manual's lowest water —
    control waits on a stand-in — shows the curve's own water, never the stand-in, and no
    lowest water."""
    rig.outdoor = MILD
    entry_options = options(rig.zones, curve=LOW_CURVE)
    entry_options["boiler"] = {**entry_options["boiler"], "technology": "standard"}
    await set_up(rig, add_current_entry(rig, entry_options))  # as stored now: no migration
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.options.lowest_water_stand_in
    await rig.advance(60)
    state = shown(rig)
    assert float(state.state) == round(curve_of(1.0, -5.0).flow(MILD), 1)
    assert float(state.state) < rig.entry.runtime_data.control.options.loop.control.limits.hard_min
    assert state.attributes["lowest_water"] is None


async def test_in_fahrenheit_the_value_and_its_temperatures_are_converted(rig: Rig) -> None:
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await start(rig)
    await rig.advance(60)
    state = shown(rig)
    assert state.attributes["unit_of_measurement"] == "°F"
    assert float(state.state) == pytest.approx(EXPECTED * 1.8 + 32.0, abs=0.1)
    assert state.attributes["lowest_water"] == round(LOWEST * 1.8 + 32.0, 1)
    assert state.attributes["highest_water"] == 158.0
    assert state.attributes["outdoor"] == round(OUTDOOR * 1.8 + 32.0, 1)
    assert state.attributes["shift"] == 0.0  # a difference: no 32 added
    assert state.attributes["slope"] == 1.0  # a ratio: the same in either unit


async def test_a_control_section_without_a_curve_runs_on_the_default(rig: Rig) -> None:
    """As control does: the default slope, never an error."""
    entry_options = options(rig.zones)
    del entry_options["control"]["curve"]
    await set_up(rig, add_current_entry(rig, entry_options))
    await rig.advance(60)
    assert shown(rig).attributes["slope"] == DEFAULT_SLOPE
    assert float(shown(rig).state) == round(curve_of(DEFAULT_SLOPE, 0.0).flow(OUTDOOR), 1)


@pytest.mark.parametrize("curve", [{"slope": "steep"}, {"slope": math.nan}, "steep"])
async def test_a_curve_that_cannot_be_read_makes_no_sensor(rig: Rig, curve: Any) -> None:
    """Control stays off with its repair issue: no sensor, no crash."""
    broken = options(rig.zones, curve=curve)
    await set_up(rig, add_current_entry(rig, broken))
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    assert issue(rig, "control_options_invalid") is not None
    registry = er.async_get(rig.hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{rig.entry.entry_id}_{KEY}") is None


# The value and its attributes alone, from options and a status as control gives them.
CONFIGURED = ControlOptions(write_path=WritePath.OPENTHERM_GW)


@pytest.mark.parametrize("outdoor", [None, math.nan, math.inf, -math.inf])
def test_an_outdoor_temperature_not_known_gives_no_value(outdoor: float | None) -> None:
    assert curve_water_now(CONFIGURED, outdoor) is None
    status = ControlStatus(configured=True, outdoor_effective=outdoor)
    attributes = curve_water_attributes(CONFIGURED, status, drives_boiler=False)
    assert attributes["outdoor"] is None
    assert attributes["slope"] is not None  # the curve is still known


def test_no_curve_without_control_or_with_a_relay() -> None:
    """No control section — no curve to read; a relay switches heating on and off only."""
    loop = CONFIGURED.loop
    relay = replace(
        CONFIGURED,
        write_path=WritePath.RELAY,
        loop=replace(loop, control=replace(loop.control, on_off=True)),
    )
    status = ControlStatus(configured=True, outdoor_effective=OUTDOOR)
    for control in (ControlOptions(), relay):
        assert curve_water_now(control, OUTDOOR) is None
        attributes = curve_water_attributes(control, status, drives_boiler=False)
        for key in ("slope", "shift", "exponent", "lowest_water", "highest_water"):
            assert attributes[key] is None, key
    assert curve_water_now(CONFIGURED, OUTDOOR) is not None


@pytest.mark.parametrize("correction", [0.0, 3.0, math.nan])
def test_the_comfort_correction_is_not_shown_while_it_is_not_offered(correction: float) -> None:
    """I22 (the owner's decision of 2026-12-08): not offered in this version, the comfort
    correction is not among the attributes, whatever the status holds."""
    status = ControlStatus(configured=True, outdoor_effective=OUTDOOR, correction=correction)
    attributes = curve_water_attributes(CONFIGURED, status, drives_boiler=True)
    assert "comfort_correction" not in attributes


@pytest.mark.usefixtures("comfort_correction_offered")  # I22: where it is offered again
@pytest.mark.parametrize("correction", [math.nan, math.inf])
def test_a_comfort_correction_not_known_is_empty_and_never_in_the_value(
    correction: float,
) -> None:
    status = ControlStatus(configured=True, outdoor_effective=OUTDOOR, correction=correction)
    attributes = curve_water_attributes(CONFIGURED, status, drives_boiler=True)
    assert attributes["comfort_correction"] is None
    with_one = replace(status, correction=3.0)
    shown_one = curve_water_attributes(CONFIGURED, with_one, drives_boiler=True)
    assert shown_one["comfort_correction"] == 3.0
    assert curve_water_now(CONFIGURED, OUTDOOR) == curve_water(
        CONFIGURED.loop.control.curve, CONFIGURED.loop.control.limits, None, None, OUTDOOR
    )


def test_what_changes_at_every_step_stays_out_of_the_recorder() -> None:
    """P33: the outdoor temperature and the correction change at nearly every step; the curve,
    its limits and whether it drives the boiler change only with the settings or the switch."""
    assert CurveWaterNowSensor._unrecorded_attributes == {"outdoor", "comfort_correction"}
