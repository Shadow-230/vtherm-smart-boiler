"""Unit conversion and state parsing shared by the integration and the importer."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.signals import SIGNAL_SPECS, Signal, SignalKind
from custom_components.vtherm_smart_boiler.units import (
    celsius_to,
    parse_binary,
    parse_number,
    power_to_kw,
    pressure_to_bar,
    signal_value,
    temperature_to_celsius,
    temperature_unit_known,
    unitless_temperature,
)


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [(20.0, "°C", 20.0), (68.0, "°F", 20.0), (293.15, "K", 20.0), (20.0, None, 20.0)],
)
def test_temperature(value: float, unit: str | None, expected: float) -> None:
    assert temperature_to_celsius(value, unit) == pytest.approx(expected)


def test_unknown_units_give_none() -> None:
    assert temperature_to_celsius(20.0, "furlong") is None
    assert pressure_to_bar(1.0, "atm-ish") is None
    assert power_to_kw(1.0, "hp") is None


def test_pressure_and_power() -> None:
    assert pressure_to_bar(150.0, "kPa") == pytest.approx(1.5)
    assert pressure_to_bar(21.75, "psi") == pytest.approx(1.4996, rel=1e-3)
    assert pressure_to_bar(1.5, None) == 1.5
    assert power_to_kw(1500.0, "W") == pytest.approx(1.5)
    assert power_to_kw(1500.0, None) == pytest.approx(1.5)


@pytest.mark.parametrize(
    ("state", "expected"),
    [("21.5", 21.5), (3, 3.0), ("unavailable", None), ("nan", None), ("inf", None), (True, None)],
)
def test_parse_number(state: object, expected: float | None) -> None:
    assert parse_number(state) == expected


@pytest.mark.parametrize(
    ("state", "expected"),
    [("on", True), ("off", False), (True, True), ("unknown", None), (1, None)],
)
def test_parse_binary(state: object, expected: bool | None) -> None:
    assert parse_binary(state) is expected


@pytest.mark.parametrize(
    ("signal", "state", "unit", "expected"),
    [
        (Signal.FLAME, "on", None, True),
        (Signal.FLOW, "113.0", "°F", pytest.approx(45.0)),
        (Signal.FLOW, "45", "furlong", None),
        (Signal.FLOW, "150", "°C", None),  # implausible
        (Signal.PRESSURE, "150", "kPa", pytest.approx(1.5)),
        (Signal.MODULATION, "37", "%", 37.0),
        (Signal.GAS_METER, "1234.5", "m³", 1234.5),
        (Signal.RETURN, "unavailable", "°C", None),
    ],
)
def test_signal_value(signal: Signal, state: str, unit: str | None, expected: object) -> None:
    assert signal_value(signal, state, unit) == expected


@pytest.mark.parametrize(
    ("unit", "expected"), [("°C", 45.0), ("°F", 113.0), ("K", 318.15), (None, 45.0)]
)
def test_a_setpoint_in_the_entitys_unit(unit: str | None, expected: float) -> None:
    """P11: a number takes its value in its own unit: 45 °C goes to a °F entity as 113."""
    assert celsius_to(45.0, unit) == pytest.approx(expected)
    assert celsius_to(45.0, "furlong") is None


@pytest.mark.parametrize(
    ("value", "unit"),
    [
        (150_000_000.0, "mPa"),
        (150_000.0, "Pa"),
        (1_500.0, "hPa"),
        (150.0, "kPa"),
        (1.5, "bar"),
        (150.0, "cbar"),
        (1_500.0, "mbar"),
        (1_125.09, "mmHg"),
        (44.2945, "inHg"),
        (602.2, "inH₂O"),
        (21.7557, "psi"),
    ],
)
def test_every_home_assistant_pressure_unit(value: float, unit: str) -> None:
    """P67: a pressure sensor in any unit Home Assistant knows is read, not left unavailable."""
    assert pressure_to_bar(value, unit) == pytest.approx(1.5, rel=1e-3)


@pytest.mark.parametrize(
    ("value", "unit"), [(1_500_000.0, "mW"), (0.0015, "MW"), (5_118.2, "BTU/h")]
)
def test_every_home_assistant_power_unit(value: float, unit: str) -> None:
    assert power_to_kw(value, unit) == pytest.approx(1.5, rel=1e-3)


def test_a_pressure_of_zero_is_unknown_only_from_the_gateway() -> None:
    """P-17, the review's question 8: an OpenTherm Gateway reports 0 bar after a reset until a
    real reading (L3) — from it, 0 is unknown. From any other source 0 bar is a reading: a
    sensor that falls to 0, or an empty system, must show (an "add water" notification)."""
    assert signal_value(Signal.PRESSURE, "0", "bar", zero_is_unknown=True) is None
    assert signal_value(Signal.PRESSURE, "0.0", "bar", zero_is_unknown=True) is None
    assert signal_value(Signal.PRESSURE, "1.2", "bar", zero_is_unknown=True) == 1.2
    assert signal_value(Signal.PRESSURE, "0", "bar") == 0.0
    assert signal_value(Signal.PRESSURE, "0.0", "kPa") == 0.0
    assert signal_value(Signal.PRESSURE, "-0.1", "bar") is None  # below the plausible range
    assert signal_value(Signal.CH_SETPOINT, "0", "°C", zero_is_unknown=True) == 0.0


@pytest.mark.parametrize(
    "signal", [Signal.FLOW, Signal.RETURN, Signal.FLUE_GAS, Signal.OUTDOOR, Signal.ROOM_TEMPERATURE]
)
def test_a_gateway_temperature_of_zero_is_unknown(signal: Signal) -> None:
    """PB-21: opentherm_gw shows 0 after a PIC reset, and for good where the boiler never
    answers the ID — from it, 0 °C is unknown (no outdoor 0 °C into the degree-days, no
    condensing 100 %); from another source it is a reading."""
    assert signal_value(signal, "0", "°C", zero_is_unknown=True) is None
    assert signal_value(signal, "0.0", "°C", zero_is_unknown=True) is None
    assert signal_value(signal, "21.5", "°C", zero_is_unknown=True) == 21.5
    assert signal_value(signal, "0", "°C") == 0.0
    assert signal_value(signal, None, "°C", zero_is_unknown=True) is None


@pytest.mark.parametrize("signal", [Signal.FAILED_IGNITIONS, Signal.FLAME_LOSSES])
def test_a_gateway_counter_at_zero_is_a_reading(signal: Signal) -> None:
    """A boiler's ignition count at 0 is a true count, from a gateway too (the owner's ID 114,
    2026-11-30): it was read as unknown, which left the signal unavailable and counted as a
    signal problem for good."""
    assert signal_value(signal, "0", None, zero_is_unknown=True) == 0.0
    assert signal_value(signal, "57", None, zero_is_unknown=True) == 57.0
    assert signal_value(signal, "unavailable", None, zero_is_unknown=True) is None


def test_a_gas_meter_at_zero_is_unknown() -> None:
    """A7: a cumulative meter reading 0 for a moment — before its value is known after a
    restart — would count its whole reading again when it comes back: the gas of years at once."""
    assert signal_value(Signal.GAS_METER, "0", "m³") is None
    assert signal_value(Signal.GAS_METER, "0.0", "m³") is None
    assert signal_value(Signal.GAS_METER, "0.1", "m³") == 0.1  # a new meter counting up
    assert signal_value(Signal.GAS_METER, "5000.4", "m³") == 5000.4


@pytest.mark.parametrize("unit", [["°C"], {"unit": "°C"}, 3])
def test_a_unit_that_is_not_text_is_unknown(unit: object) -> None:
    """PB-41: a malformed unit on one mapped entity reads as unknown, never raises."""
    assert temperature_to_celsius(20.0, unit) is None
    assert celsius_to(20.0, unit) is None
    assert pressure_to_bar(1.0, unit) is None
    assert power_to_kw(1.0, unit) is None
    assert signal_value(Signal.FLOW, "50", unit) is None


def test_a_number_too_large_for_a_float_is_unknown() -> None:
    """PB-41: an integer above 1e308 is not a reading."""
    assert parse_number(10**400) is None
    assert parse_number(-(10**400)) is None
    assert parse_number("1e400") is None


def test_no_unit_is_celsius_only_where_home_assistant_runs_in_celsius() -> None:
    """I14.2: a temperature entity without a unit is °C in a Home Assistant in °C; in one in °F
    it is unknown — a device's own °C and a template's °F cannot be told apart — for reading,
    writing and the unit check alike. A stated unit is converted either way."""
    assert unitless_temperature("°C") == "°C"
    assert unitless_temperature("°F") is None
    assert unitless_temperature(None) is None
    fahrenheit = unitless_temperature("°F")
    assert temperature_to_celsius(50.0, None, fahrenheit) is None
    assert temperature_to_celsius(50.0, "", fahrenheit) is None
    assert temperature_to_celsius(122.0, "°F", fahrenheit) == pytest.approx(50.0)
    assert temperature_to_celsius(50.0, None, unitless_temperature("°C")) == 50.0
    assert celsius_to(50.0, None, fahrenheit) is None
    assert not temperature_unit_known(None, fahrenheit)
    assert temperature_unit_known(None)
    assert signal_value(Signal.FLOW, "50", None, unitless=fahrenheit) is None
    assert signal_value(Signal.FLOW, "50", None) == 50.0
    assert signal_value(Signal.FLAME, "on", None, unitless=fahrenheit) is True


def test_a_difference_of_temperatures_is_converted_by_its_scale_alone() -> None:
    """I14.20: the boiler's hot-water switch-on difference — 9 °F apart is 5 K, never a
    temperature of −12.8 °C; no unit is read as a temperature's is; EMS-ESP's negative value
    kept, a value beyond 30 K implausible."""
    from custom_components.vtherm_smart_boiler.units import difference_to_kelvin

    assert difference_to_kelvin(9.0, "°F") == pytest.approx(5.0)
    assert difference_to_kelvin(5.0, "K") == 5.0
    assert difference_to_kelvin(5.0, None) == 5.0
    assert difference_to_kelvin(5.0, None, unitless_temperature("°F")) is None
    assert difference_to_kelvin(5.0, "furlong") is None
    assert signal_value(Signal.DHW_HYSTERESIS, "-5", "°C") == -5.0
    assert signal_value(Signal.DHW_HYSTERESIS, "40", "°C") is None


# --- I14.13: Home Assistant's own unit ---------------------------------------------------------


def test_the_system_unit_is_fahrenheit_or_celsius() -> None:
    from custom_components.vtherm_smart_boiler.units import system_unit

    assert system_unit("°F") == system_unit("F") == "°F"
    assert system_unit("°C") == system_unit(None) == system_unit("K") == "°C"


@pytest.mark.parametrize(
    ("unit", "value", "fahrenheit", "shown"),
    [
        ("°C", 20.0, 68.0, "°F"),
        ("K", 5.0, 9.0, "°F"),
        ("K/min", 1.0, 1.8, "°F/min"),
        ("K·d", 10.0, 18.0, "°F·d"),
        ("kW/K", 0.36, 0.2, "kW/°F"),
        ("/K·d", 1.8, 1.0, "/°F·d"),
        ("/K", 0.18, 0.1, "/°F"),
        ("min", 5.0, 5.0, "min"),
    ],
)
def test_each_kind_is_converted_by_its_own_rule(
    unit: str, value: float, fahrenheit: float, shown: str
) -> None:
    """A temperature as a temperature, a difference by the scale, per kelvin by the inverse;
    in °C nothing but the unit's name, K shown as °C; any other unit as it is."""
    from custom_components.vtherm_smart_boiler.units import from_shown, shown_unit, to_shown

    assert to_shown(value, unit, "°F") == pytest.approx(fahrenheit)
    assert from_shown(fahrenheit, unit, "°F") == pytest.approx(value)
    assert to_shown(value, unit, "°C") == from_shown(value, unit, "°C") == value
    assert shown_unit(unit, "°F") == shown
    assert "K" not in shown_unit(unit, "°C").replace("kW", "")


def test_the_fall_rate_in_fahrenheit_takes_tenths_from_0_2_to_18_and_back_inside_its_bounds() -> (
    None
):
    """W55: the fall's rate (0.1 to 10 K a minute, step 0.1) shown in °F a minute: 0.2 to 18, every
    value shown stored back inside 0.1 to 10; in °C as it is; the journal names it in K/min."""
    from custom_components.vtherm_smart_boiler.units import shown_bounds, shown_step, stored_value

    assert shown_step(0.1, "K/min", "°F") == 0.1
    assert shown_bounds(0.1, 10.0, "K/min", "°F", 0.1) == (0.2, 18.0)
    assert shown_bounds(0.1, 10.0, "K/min", "°C", 0.1) == (0.1, 10.0)
    for shown in (0.2, 1.8, 18.0):
        stored = stored_value(shown, "K/min", "°F", (0.1, 10.0))
        assert 0.1 <= stored <= 10.0
    assert stored_value(18.0, "K/min", "°F", (0.1, 10.0)) == pytest.approx(10.0)


def test_a_form_in_fahrenheit_takes_whole_degrees_inside_its_bounds() -> None:
    """Bounds inside the plugin's own on the step; a value shown on it and inside them; one
    entered stored to two decimals and kept inside the plugin's bounds. In °C, and for any other
    unit, nothing changes."""
    from custom_components.vtherm_smart_boiler.units import (
        shown_bounds,
        shown_step,
        shown_value,
        stored_value,
    )

    assert shown_step(0.5, "°C", "°F") == shown_step(1, "K", "°F") == 1.0
    assert shown_step(0.1, "K/min", "°F") == 0.1
    assert shown_step(0.5, "°C", "°C") == 0.5
    assert shown_step(0.05, "min", "°F") == shown_step(0.05, None, "°F") == 0.05
    assert shown_bounds(20, 95, "°C", "°F", 1.0) == (68.0, 203.0)
    assert shown_bounds(0.5, 10, "K", "°F", 1.0) == (1.0, 18.0)
    assert shown_bounds(0.1, 10, "K/min", "°F", 0.1) == (0.2, 18.0)
    assert shown_bounds(-15, 15, "K", "°F", 1.0) == (-27.0, 27.0)
    assert shown_bounds(10, 50, "°C", "°C", 0.5) == (10, 50)
    assert shown_value(22.5, "°C", "°F", 1.0, (50.0, 122.0)) == 72.0
    assert shown_value(0.5, "K", "°F", 1.0, (1.0, 18.0)) == 1.0
    assert shown_value(22.5, "°C", "°C", 0.5, (10.0, 50.0)) == 22.5
    assert stored_value(73, "°C", "°F", (10.0, 50.0)) == 22.78
    assert stored_value(0.1, "K/min", "°F", (0.1, 10.0)) == 0.1  # inside the plugin's bounds
    assert stored_value(22.5, "°C", "°C", (10.0, 50.0)) == 22.5


def test_a_degree_as_a_text() -> None:
    from custom_components.vtherm_smart_boiler.units import (
        format_difference,
        format_temperature,
        number_text,
    )

    assert format_temperature(45.0, "°C") == "45 °C"
    assert format_temperature(45.0, "°F") == "113 °F"
    assert format_temperature(-15.0, "°C") == "−15 °C"
    assert format_temperature(-17.8, "°F", 0) == "0 °F"
    assert format_difference(3.0, "°F") == "5.4 °F"
    assert format_difference(0.15, "°C", 2) == "0.15 °C"
    assert number_text(-0.01) == "0"


# --- I19.10: every signal's plausible range at both bounds, as an entity's state ---------------

# A unit each kind of signal is read in; none changes the number.
_KIND_UNIT: dict[SignalKind, str | None] = {
    SignalKind.TEMPERATURE: "°C",
    SignalKind.TEMPERATURE_DIFFERENCE: "K",
    SignalKind.PERCENT: "%",
    SignalKind.PRESSURE: "bar",
    SignalKind.COUNTER: None,
    SignalKind.POWER: "W",
}
_MEASURED = [s for s, spec in SIGNAL_SPECS.items() if spec.kind is not SignalKind.BINARY]


@pytest.mark.parametrize("signal", _MEASURED, ids=str)
def test_a_state_on_a_bound_is_read_and_one_just_past_it_is_unknown(signal: Signal) -> None:
    """Each signal read from an entity's state, the outdoor temperature among them: a state on
    either bound gives its value, a tenth past it gives nothing — taken as unknown, never
    clamped to the bound. The gas meter's 0 is unknown for its own reason
    (``test_a_gas_meter_at_zero_is_unknown``)."""
    spec = SIGNAL_SPECS[signal]
    unit = _KIND_UNIT[spec.kind]
    assert spec.low is not None
    for value in (spec.low, spec.high):
        if value is None or (signal is Signal.GAS_METER and value == 0.0):
            continue
        assert signal_value(signal, str(value), unit) == pytest.approx(value)
    assert signal_value(signal, str(spec.low - 0.1), unit) is None
    if spec.high is not None:
        assert signal_value(signal, str(spec.high + 0.1), unit) is None


@pytest.mark.parametrize("signal", _MEASURED, ids=str)
@pytest.mark.parametrize(
    "state", ["nan", "NaN", "inf", "-inf", "Infinity", float("nan"), float("inf")], ids=str
)
def test_a_state_of_nan_or_infinity_is_unknown(signal: Signal, state: object) -> None:
    assert signal_value(signal, state, _KIND_UNIT[SIGNAL_SPECS[signal].kind]) is None


@pytest.mark.parametrize(
    ("state", "unit"),
    [("80", "°C"), ("-80", "°C"), ("60.1", "°C"), ("-60.1", "°C"), ("176", "°F"), ("353.15", "K")],
)
def test_an_outdoor_reading_past_its_bounds_is_unknown_in_any_unit(state: str, unit: str) -> None:
    """80 °C outside, however it is written, is a broken or sunlit sensor: unknown, so the curve
    never reads it; 60 °C and −60 °C, the bounds, are still readings."""
    assert signal_value(Signal.OUTDOOR, state, unit) is None
    assert signal_value(Signal.OUTDOOR, "60", "°C") == 60.0
    assert signal_value(Signal.OUTDOOR, "-60", "°C") == -60.0
