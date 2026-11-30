"""Unit conversion to the units the core uses: °C, bar, kW — a boiler's electric power in W —
and back to Home Assistant's own temperature unit for what the user sees and enters (I14.13). No
Home Assistant imports, so the history importer can use it too."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TypeGuard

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


# --- I14.13: Home Assistant's own unit, for what the user sees and enters --------------------
# Inside, the plugin works in °C. What it shows and asks follows Home Assistant's unit, °C or °F
# (the owner's decision 3 of 2026-11-29): a temperature converted as a temperature, a difference
# — a shift, a limit above the curve, a band — by the scale alone, a quantity per difference by
# the inverse scale. The plugin's own units name the kind; "K" is never shown.

CELSIUS = "°C"
FAHRENHEIT = "°F"
_F_PER_K = 9.0 / 5.0
# Each of the plugin's own units measured in kelvin: its shown form ({unit}: °C or °F) and the
# power of the kelvin in it — 1 for a difference, a ramp or degree-days, −1 per kelvin.
_IN_KELVIN: dict[str, tuple[str, int]] = {
    "K": ("{unit}", 1),
    "K/min": ("{unit}/min", 1),
    "K·d": ("{unit}·d", 1),
    "kW/K": ("kW/{unit}", -1),
    "/K·d": ("/{unit}·d", -1),  # gas per degree-day, after the meter's own unit
    "/K": ("/{unit}", -1),  # a change per degree
}
# Values a form keeps after a conversion from °F: two decimals, finer than a tenth of a °F.
STORED_DIGITS = 2


def system_unit(unit: object) -> str:
    """Home Assistant's temperature unit as the plugin shows it: °F where it runs in °F, else
    °C."""
    return FAHRENHEIT if unit in (FAHRENHEIT, "F") else CELSIUS


def shown_kind(unit: object) -> TypeGuard[str]:
    """Whether ``unit`` is one of the plugin's own that follow Home Assistant's: °C or one
    measured in kelvin."""
    return unit == CELSIUS or unit in _IN_KELVIN


def shown_unit(unit: str, system: str) -> str:
    """The unit shown for the plugin's own ``unit`` with Home Assistant in ``system``: a
    temperature's and a difference's alike ``system``, never K; any other unit as it is."""
    if unit == CELSIUS:
        return system
    form = _IN_KELVIN.get(unit)
    return unit if form is None else form[0].format(unit=system)


def _factor(unit: str, system: str) -> float:
    """What a value measured in kelvin is multiplied by to be shown in ``system``."""
    if system != FAHRENHEIT:
        return 1.0
    return float(_F_PER_K ** _IN_KELVIN[unit][1])


def to_shown(value: float, unit: str, system: str) -> float:
    """A value in the plugin's own ``unit`` as shown in ``system``; one in any other unit as
    it is."""
    if unit == CELSIUS:
        return value * _F_PER_K + 32.0 if system == FAHRENHEIT else value
    return value * _factor(unit, system) if unit in _IN_KELVIN else value


def from_shown(value: float, unit: str, system: str) -> float:
    """A value shown in ``system`` back in the plugin's own ``unit``: ``to_shown``'s inverse."""
    if unit == CELSIUS:
        return (value - 32.0) / _F_PER_K if system == FAHRENHEIT else value
    return value / _factor(unit, system) if unit in _IN_KELVIN else value


def shown_step(step: float, unit: str, system: str) -> float:
    """A form's step in ``system``: in °F a whole degree where °C takes half or whole degrees,
    a tenth where it takes tenths; in °C, and for any other unit, as it is."""
    if system != FAHRENHEIT or not shown_kind(unit):
        return step
    return 1.0 if step >= 0.5 else 0.1


def _on_step(value: float, step: float) -> float:
    """``value`` with the step's decimals only: three tenths as 0.3, not 0.30000000000000004."""
    return float(round(value, 0 if step >= 1 else 1))


def shown_bounds(
    low: float, high: float, unit: str, system: str, step: float
) -> tuple[float, float]:
    """A form's bounds in ``system``, on ``step`` (``shown_step``) and inside the plugin's own,
    so every value the form takes converts back within them; in °C as they are."""
    if system != FAHRENHEIT or not shown_kind(unit):
        return low, high
    tiny = 1e-9  # a bound that converts exactly stays as it is
    return (
        _on_step(math.ceil(to_shown(low, unit, system) / step - tiny) * step, step),
        _on_step(math.floor(to_shown(high, unit, system) / step + tiny) * step, step),
    )


def shown_value(
    value: float, unit: str, system: str, step: float, bounds: tuple[float, float]
) -> float:
    """A stored value as a form shows it in ``system``: on its step and inside its bounds, as
    the form's number box takes it; in °C as it is. Shown unchanged and saved, the stored value
    is kept, not this one."""
    if system != FAHRENHEIT or not shown_kind(unit):
        return value
    shown = _on_step(round(to_shown(value, unit, system) / step) * step, step)
    return min(max(shown, bounds[0]), bounds[1])


def stored_value(value: float, unit: str, system: str, bounds: tuple[float, float]) -> float:
    """A value entered in ``system`` as stored, in the plugin's own unit: to two decimals from
    °F, and inside the plugin's own ``bounds``; in °C as it is."""
    if system != FAHRENHEIT or not shown_kind(unit):
        return value
    stored = round(from_shown(value, unit, system), STORED_DIGITS)
    return min(max(stored, bounds[0]), bounds[1])


def number_text(value: float, digits: int = 1) -> str:
    """A number with at most ``digits`` decimals and no trailing zeros: "3", "5.4", "−15"."""
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text.replace("-", "−")


def format_temperature(value: float, system: str, digits: int = 1) -> str:
    """A temperature in °C as a text in ``system``: "45 °C", "113 °F"."""
    return f"{number_text(to_shown(value, CELSIUS, system), digits)} {system}"


def format_difference(value: float, system: str, digits: int = 1) -> str:
    """A difference in kelvin as a text in ``system``: "3 °C", "5.4 °F"."""
    return f"{number_text(to_shown(value, 'K', system), digits)} {system}"
