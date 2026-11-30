"""Unit conversion to the units the core uses: °C, bar, kW — a boiler's electric power in W. No
Home Assistant imports, so the history importer can use it too."""

from __future__ import annotations

from collections.abc import Callable

from .core.signals import SIGNAL_SPECS, Signal, SignalKind

_TEMPERATURE: dict[str, Callable[[float], float]] = {
    "°C": lambda v: v,
    "C": lambda v: v,
    "°F": lambda v: (v - 32.0) * 5.0 / 9.0,
    "F": lambda v: (v - 32.0) * 5.0 / 9.0,
    "K": lambda v: v - 273.15,
}
_FROM_CELSIUS: dict[str, Callable[[float], float]] = {
    "°C": lambda v: v,
    "C": lambda v: v,
    "°F": lambda v: v * 9.0 / 5.0 + 32.0,
    "F": lambda v: v * 9.0 / 5.0 + 32.0,
    "K": lambda v: v + 273.15,
}
# I14.20: a difference of temperatures by its scale alone — 5 °F apart is 2.8 K, never −15 °C.
_DIFFERENCE: dict[str, float] = {
    "K": 1.0,
    "°C": 1.0,
    "C": 1.0,
    "°F": 5.0 / 9.0,
    "F": 5.0 / 9.0,
}
# Every pressure unit Home Assistant knows (2026.9), in bar.
_PRESSURE: dict[str, float] = {
    "bar": 1.0,
    "cbar": 0.01,
    "mbar": 0.001,
    "hPa": 0.001,
    "kPa": 0.01,
    "Pa": 0.00001,
    "mPa": 0.00000001,
    "mmHg": 0.00133322387415,
    "inHg": 0.0338638866667,
    "inH₂O": 0.00249088908333,
    "psi": 0.0689475729317,
}
# Every power unit Home Assistant knows (2026.9), in kW.
_POWER: dict[str, float] = {
    "mW": 0.000001,
    "W": 0.001,
    "kW": 1.0,
    "MW": 1000.0,
    "GW": 1_000_000.0,
    "TW": 1_000_000_000.0,
    "BTU/h": 0.000293071070172,
}


def _unit(unit: object, default: str | None) -> str | None:
    """An entity's unit as a lookup key: none (or empty) is ``default``; a unit that is not text
    (a malformed attribute) is unknown (PB-41)."""
    if unit is None or unit == "":
        return default
    return unit if isinstance(unit, str) else None


def unitless_temperature(system_unit: object) -> str | None:
    """I14.2: the unit taken for a temperature entity that states none — °C where Home
    Assistant runs in °C, where devices and templates alike give °C; none (the value unknown)
    where it runs in °F: a device's own °C (an OTGW, EMS-ESP) and a template's °F cannot be told
    apart, and a wrong guess moves the water by tens of degrees."""
    return "°C" if system_unit in ("°C", "C") else None


def temperature_to_celsius(value: float, unit: object, unitless: str | None = "°C") -> float | None:
    """``None`` for an unknown unit; no unit is taken as ``unitless`` (``unitless_temperature``),
    unknown where that is ``None``."""
    convert = _TEMPERATURE.get(_unit(unit, unitless) or "")
    return None if convert is None else convert(value)


def celsius_to(value: float, unit: object, unitless: str | None = "°C") -> float | None:
    """A °C value in an entity's unit, for writing; ``None`` for an unknown unit; no unit is
    taken as ``unitless``, as on reading."""
    convert = _FROM_CELSIUS.get(_unit(unit, unitless) or "")
    return None if convert is None else convert(value)


def temperature_unit_known(unit: object, unitless: str | None = "°C") -> bool:
    return (_unit(unit, unitless) or "") in _FROM_CELSIUS


def difference_to_kelvin(value: float, unit: object, unitless: str | None = "°C") -> float | None:
    """I14.20: a difference of temperatures in kelvin; ``None`` for an unknown unit; no unit is
    taken as ``unitless``, as a temperature is."""
    factor = _DIFFERENCE.get(_unit(unit, unitless) or "")
    return None if factor is None else value * factor


def pressure_to_bar(value: float, unit: object) -> float | None:
    factor = _PRESSURE.get(_unit(unit, "bar") or "")
    return None if factor is None else value * factor


def power_to_kw(value: float, unit: object) -> float | None:
    factor = _POWER.get(_unit(unit, "W") or "")
    return None if factor is None else value * factor


def parse_number(state: object) -> float | None:
    """A finite number from a state or attribute; ``None`` for 'unavailable', text or NaN."""
    if isinstance(state, bool):
        return None
    if not isinstance(state, int | float | str):
        return None
    try:
        number = float(state)
    except ValueError, OverflowError:
        # Text, or an integer beyond a float (PB-41).
        return None
    return number if number == number and abs(number) != float("inf") else None


def parse_binary(state: object) -> bool | None:
    """'on' / 'off' (or a bool) to a bool; anything else is unknown."""
    if isinstance(state, bool):
        return state
    if state == "on":
        return True
    if state == "off":
        return False
    return None


def signal_value(
    signal: Signal,
    state: object,
    unit: object,
    *,
    zero_is_unknown: bool = False,
    unitless: str | None = "°C",
) -> float | bool | None:
    """A boiler signal's value from an entity state, in core units and within the plausible
    range; ``None`` when unknown, unavailable, in an unknown unit or implausible.
    ``zero_is_unknown``: the entity is the OpenTherm Gateway's, whose pressure and measured
    temperatures read 0 after a reset until a real reading (P-17, PB-21) — decided from the
    registries at setup; from any other source 0 is a reading. ``unitless``: the unit of a
    temperature without one (``unitless_temperature``, I14.2)."""
    spec = SIGNAL_SPECS[signal]
    if spec.kind is SignalKind.BINARY:
        return parse_binary(state)
    number = parse_number(state)
    if number is None:
        return None
    if spec.kind is SignalKind.TEMPERATURE:
        converted = temperature_to_celsius(number, unit, unitless)
    elif spec.kind is SignalKind.TEMPERATURE_DIFFERENCE:
        converted = difference_to_kelvin(number, unit, unitless)
    elif spec.kind is SignalKind.PRESSURE:
        converted = pressure_to_bar(number, unit)
    elif spec.kind is SignalKind.POWER:
        kw = power_to_kw(number, unit)
        converted = None if kw is None else kw * 1000.0
    else:
        converted = number
    if converted is None or not spec.plausible(converted):
        return None
    if spec.gateway_zero_unknown and converted == 0.0 and zero_is_unknown:
        # An OpenTherm Gateway reports 0 until a real reading after each reset (L3).
        return None
    if signal is Signal.GAS_METER and converted == 0.0:
        # A cumulative meter at 0 for a moment (its value not known yet after a restart) would
        # count its whole reading again when it comes back.
        return None
    return converted
