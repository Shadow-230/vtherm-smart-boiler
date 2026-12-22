"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R1, W33-D13): the outdoor
cut-off's three stored options as control reads them — their defaults, bounds and the 9 °C return
floor with its tolerance, and what a value that cannot be used does.

The parser never raises on them and never stops control: a missing key or none is its default, the
switch off ignores the hidden values, and a value of the wrong type, NaN, out of range or past the
floor leaves the cut-off off with the status ``invalid``, whatever the outdoor reading. The tests
read the parsed option the way control does, through ``follow_cutoff``, so they do not depend on
how the parser keeps the problem.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.control_config import parse_control
from custom_components.vtherm_smart_boiler.core.curve import OutdoorSource, OutdoorState
from custom_components.vtherm_smart_boiler.core.guards import WriteType
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import (
    CutoffState,
    CutoffStatus,
    follow_cutoff,
)
from tests.integration.cutoff_support import BAND, SWITCH, TEMPERATURE

MAIN = Circuit("main", unmixed_underfloor=False)
RADIATORS = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,), (Zone("climate.a", "main"),))
HELPER = "input_boolean.vt_central_boiler"
OTGW = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 1.0},
    "vt_boiler_helper": HELPER,
}
NOW = 1_000_000.0


def parsed(**keys: Any) -> Any:
    """The cut-off option of a control section holding ``keys`` (a key given as ``None`` is
    stored as none)."""
    options = parse_control(OTGW | keys, RADIATORS, 65.0)
    assert options.configured
    return options.loop.control.outdoor_cutoff


def outcome(**keys: Any) -> CutoffState:
    """What the parsed option does at one step with a warm live reading (35 °C, far above any
    threshold) — control's view of it: holding, off, or invalid."""
    outdoor = OutdoorState(
        average=35.0,
        effective=35.0,
        source=OutdoorSource.SENSOR,
        updated_at=NOW,
        current=35.0,
    )
    return follow_cutoff(CutoffState(), parsed(**keys), outdoor, False, NOW, NOW)


# --- the defaults ---------------------------------------------------------------------------


def test_no_key_stored_is_on_at_20_with_a_band_of_1() -> None:
    """R1: "on at 20 °C with 1 K" is applied where the stored options are read, so an entry from
    before W33 — none of the keys — has the cut-off on."""
    cutoff = parsed()
    assert cutoff is not None
    assert (cutoff.on, cutoff.threshold, cutoff.band) == (True, 20.0, 1.0)
    state = outcome()
    assert state.status is CutoffStatus.HOLDING
    assert state.holding
    assert (state.threshold, state.band) == (20.0, 1.0)


@pytest.mark.parametrize("key", [SWITCH, TEMPERATURE, BAND])
def test_a_key_stored_as_none_is_its_default(key: str) -> None:
    cutoff = parsed(**{key: None})
    assert (cutoff.on, cutoff.threshold, cutoff.band) == (True, 20.0, 1.0)
    assert outcome(**{key: None}).status is CutoffStatus.HOLDING


def test_stored_values_are_read() -> None:
    cutoff = parsed(**{SWITCH: True, TEMPERATURE: 25.0, BAND: 2.0})
    assert (cutoff.on, cutoff.threshold, cutoff.band) == (True, 25.0, 2.0)


def test_the_option_is_not_read_from_the_removed_summer_threshold() -> None:
    """0.2.1 removed ``summer_threshold``; the new option has keys of its own, and a stray old
    key is never read as the threshold."""
    cutoff = parsed(summer_threshold=16)
    assert (cutoff.threshold, cutoff.band) == (20.0, 1.0)


def test_a_control_section_that_is_not_configured_reads_no_cutoff() -> None:
    """Monitoring only: no write path, so no control loop to hold anything — the keys are kept
    in the options, unused."""
    options = parse_control({SWITCH: True, TEMPERATURE: 25.0, BAND: 1.0}, RADIATORS, None)
    assert not options.configured


# --- the bounds and the floor ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("temperature", "band"),
    [
        (10.0, 1.0),  # the bottom: heating returns at 9.0, the floor itself
        (30.0, 3.0),  # the top
        (11.0, 2.0),  # returns at 9.0
        (30.0, 0.5),
        (10.5, 1.5),  # returns at 9.0
        (20.3, 1.2),  # off the 0.5 step: a °F answer stores such values, never unusable for it
        (10.56, 1.56),  # 51 °F with a band of 2.8 °F, stored in °C: 9.00 after rounding
    ],
)
def test_a_value_within_the_bounds_and_the_floor_is_usable(temperature: float, band: float) -> None:
    state = outcome(**{TEMPERATURE: temperature, BAND: band})
    assert state.status is CutoffStatus.HOLDING
    assert (state.threshold, state.band) == (temperature, band)


@pytest.mark.parametrize(
    ("temperature", "band"),
    [
        (9.9, 1.0),  # below the range's bottom
        (9.5, 0.5),
        (30.5, 1.0),  # above its top
        (31.0, 1.0),
        (20.0, 0.4),  # the band below its range
        (20.0, 0.0),
        (20.0, -1.0),
        (20.0, 3.1),  # above it
        (20.0, 4.0),
        (10.0, 1.5),  # past the floor: heating would return at 8.5
        (10.0, 3.0),
    ],
)
def test_a_value_outside_the_bounds_or_past_the_floor_is_unusable(
    temperature: float, band: float
) -> None:
    """W33-D13: the cut-off off, control not stopped, the status ``invalid``."""
    state = outcome(**{TEMPERATURE: temperature, BAND: band})
    assert state.status is CutoffStatus.INVALID
    assert not state.holding


def test_the_floor_itself_is_usable() -> None:
    """12 °C with 3 K returns at exactly 9 °C: not past the floor."""
    assert outcome(**{TEMPERATURE: 12.0, BAND: 3.0}).status is CutoffStatus.HOLDING


@pytest.mark.parametrize(
    ("temperature", "band", "usable"),
    [
        (10.505, 1.5, True),  # 9.005 above the floor
        (10.495, 1.5, True),  # 8.995: 0.005 under — inside the tolerance of two roundings
        (10.48, 1.5, False),  # 8.98: 0.02 under — refused
        (10.0, 1.005, True),  # 8.995 again, by the band
        (10.0, 1.02, False),  # 8.98
    ],
)
def test_the_floor_is_compared_with_a_tolerance(
    temperature: float, band: float, usable: bool
) -> None:
    """R1, "the floor in °F": two values stored rounded to two decimals, each off by up to 0.005,
    so the return point may land 0.005 under 9 °C and still be usable; 0.02 under is not."""
    status = outcome(**{TEMPERATURE: temperature, BAND: band}).status
    assert (status is not CutoffStatus.INVALID) is usable


# --- the wrong, the missing and the mixed-up ------------------------------------------------

WRONG = [
    "warm",
    "",
    [20],
    {"v": 20},
    True,  # a flag is no number
    False,
    math.nan,
    math.inf,
    -math.inf,
]


@pytest.mark.parametrize("value", WRONG, ids=repr)
def test_a_threshold_of_the_wrong_type_or_not_finite_is_unusable(value: Any) -> None:
    state = outcome(**{TEMPERATURE: value})
    assert (state.status, state.holding) == (CutoffStatus.INVALID, False)


@pytest.mark.parametrize("value", WRONG, ids=repr)
def test_a_band_of_the_wrong_type_or_not_finite_is_unusable(value: Any) -> None:
    state = outcome(**{BAND: value})
    assert (state.status, state.holding) == (CutoffStatus.INVALID, False)


@pytest.mark.parametrize("value", ["yes", "false", 1, 0, [True], {"on": True}, math.nan])
def test_a_switch_of_the_wrong_type_is_unusable_never_read_as_true_or_false(value: Any) -> None:
    """A stored "false" as text or a number is not a yes or no: not read as either — the cut-off
    off for it, the repair issue naming it, control runs."""
    state = outcome(**{SWITCH: value})
    assert (state.status, state.holding) == (CutoffStatus.INVALID, False)


def test_a_swapped_pair_is_unusable() -> None:
    """The band's value in the threshold's key and the other way round."""
    state = outcome(**{TEMPERATURE: 1.0, BAND: 20.0})
    assert (state.status, state.holding) == (CutoffStatus.INVALID, False)


def test_an_unusable_value_does_not_stop_control_from_parsing() -> None:
    """The parser never raises on it and the rest of the section is read as it was."""
    options = parse_control(OTGW | {TEMPERATURE: "warm", BAND: math.nan}, RADIATORS, 65.0)
    assert options.configured
    assert options.write_type is WriteType.EXPIRING
    assert options.loop.ch_writes


# --- the switch off -------------------------------------------------------------------------


def test_the_switch_off_never_holds() -> None:
    state = outcome(**{SWITCH: False})
    assert (state.status, state.holding) == (CutoffStatus.OFF, False)


@pytest.mark.parametrize(
    ("temperature", "band"),
    [(25.0, 2.0), (5.0, 9.0), (math.nan, "x"), ("warm", None), (10.0, 3.0), (99.0, -1.0)],
    ids=repr,
)
def test_the_switch_off_keeps_the_hidden_values_unchecked(temperature: Any, band: Any) -> None:
    """R1: the hidden threshold and band are kept but neither checked nor refused, in the form or
    in the store — a pair past the floor or of the wrong type behind a switch off is no problem."""
    state = outcome(**{SWITCH: False, TEMPERATURE: temperature, BAND: band})
    assert (state.status, state.holding) == (CutoffStatus.OFF, False)


def test_the_same_pair_is_unusable_once_the_switch_is_on() -> None:
    """The check is the switch's, not the pair's: with the switch on, 10 °C with 3 K is past the
    floor."""
    assert outcome(**{SWITCH: True, TEMPERATURE: 10.0, BAND: 3.0}).status is CutoffStatus.INVALID
