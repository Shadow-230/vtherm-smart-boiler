"""O8 (the J4 run on ``qas`` 634eb54): the outdoor cut-off's texts in Home Assistant's unit.

``cutoff_placeholders`` fills "Control mode"'s description and errors with the cut-off's default,
bounds and floor. In °F the threshold's numbers must be the ones its field shows (default 68,
bounds 50 and 86), the band's the band field's own (default 2, bounds 1 and 5 — not the exact
conversion of kelvin steps, 1.8, 0.9 and 5.4), each with the unit; the floor stays the exact
conversion of 9 °C, 48.2 °F. In °C the texts are what they were.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import re
from typing import Any

import pytest
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM, UnitSystem

from custom_components.vtherm_smart_boiler.config_flow import cutoff_placeholders

from . import control_chain
from .cutoff_support import BAND, TEMPERATURE
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_outdoor_cutoff_settings import abort_open, open_mode

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = (
    "cutoff_default",
    "cutoff_min",
    "cutoff_max",
    "cutoff_band_default",
    "cutoff_band_min",
    "cutoff_band_max",
    "cutoff_floor",
)
# (default, min, max) of the threshold and of the band, and the floor, by unit.
EXPECTED: dict[str, dict[str, Any]] = {
    "°C": {
        "threshold": (20.0, 10.0, 30.0),
        "band": (1.0, 0.5, 3.0),
        "floor": 9.0,
    },
    "°F": {
        "threshold": (68.0, 50.0, 86.0),
        "band": (2.0, 1.0, 5.0),
        "floor": 48.2,
    },
}


def parsed(text: str) -> tuple[float, str]:
    """The number and the unit of a text such as "68 °F" or "2.0 °F"; "," read as ".", the
    minus sign "−" as "-"."""
    found = re.fullmatch(r"\s*([-−]?\d+(?:[.,]\d+)?)\s*(°[CF])\s*", text)
    assert found is not None, text
    return float(found.group(1).replace(",", ".").replace("−", "-")), found.group(2)


def numbers(placeholders: dict[str, str], unit: str) -> dict[str, float]:
    """Every cut-off text's number, each checked to carry ``unit``."""
    assert set(placeholders) >= set(KEYS)
    values: dict[str, float] = {}
    for key in KEYS:
        number, found = parsed(placeholders[key])
        assert found == unit, (key, placeholders[key])
        values[key] = number
    return values


@pytest.mark.parametrize("unit", ["°C", "°F"])
def test_the_texts_carry_the_threshold_the_band_and_the_floor_in_the_unit(unit: str) -> None:
    """The threshold's default and bounds, the band's and the floor, each as the unit's own
    figures: 20 / 10–30 °C and 1 / 0.5–3 K in °C; 68 / 50–86 °F and 2 / 1–5 °F in °F."""
    found = numbers(cutoff_placeholders(unit), unit)
    expected = EXPECTED[unit]
    assert (found["cutoff_default"], found["cutoff_min"], found["cutoff_max"]) == pytest.approx(
        expected["threshold"], abs=0.05
    )
    assert (
        found["cutoff_band_default"],
        found["cutoff_band_min"],
        found["cutoff_band_max"],
    ) == pytest.approx(expected["band"], abs=0.05)
    assert found["cutoff_floor"] == pytest.approx(expected["floor"], abs=0.05)


def test_the_band_in_fahrenheit_is_not_the_exact_conversion_of_its_kelvin() -> None:
    """The J4 finding: the band's texts named 1.8, 0.9 and 5.4 °F while the field shows 2, 1
    and 5. A refusal's "from 0.9 to 5.4" would send the user to values the field rejects."""
    found = numbers(cutoff_placeholders("°F"), "°F")
    for key in ("cutoff_band_default", "cutoff_band_min", "cutoff_band_max"):
        assert found[key] not in (1.8, 0.9, 5.4), key
        assert found[key] == round(found[key]), key  # a whole number of degrees, as the field's


def test_the_floor_stays_the_exact_conversion_of_nine_celsius() -> None:
    """9 °C is 48.2 °F exactly: the floor is no field, so it is not rounded to a whole number."""
    assert numbers(cutoff_placeholders("°F"), "°F")["cutoff_floor"] == pytest.approx(48.2)
    assert numbers(cutoff_placeholders("°C"), "°C")["cutoff_floor"] == pytest.approx(9.0)


def test_the_bounds_are_ordered_and_hold_the_default_in_both_units() -> None:
    """Whatever the rounding, a default lies within its bounds and a minimum below its maximum,
    in the threshold and in the band, in either unit."""
    for unit in ("°C", "°F"):
        found = numbers(cutoff_placeholders(unit), unit)
        assert found["cutoff_min"] < found["cutoff_default"] < found["cutoff_max"], unit
        assert found["cutoff_band_min"] < found["cutoff_band_default"] < found["cutoff_band_max"]


def test_no_text_is_empty_or_a_raw_key_in_either_unit() -> None:
    """Every text is filled: none empty, none left as the key's name."""
    for unit in ("°C", "°F"):
        placeholders = cutoff_placeholders(unit)
        for key in KEYS:
            assert placeholders[key].strip(), (unit, key)
            assert key not in placeholders[key], (unit, key)


# --- through the options flow ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("system", "unit"),
    [
        pytest.param(US_CUSTOMARY_SYSTEM, "°F", id="fahrenheit"),
        pytest.param(METRIC_SYSTEM, "°C", id="celsius"),
    ],
)
async def test_the_mode_form_names_what_its_fields_show(
    rig: Rig, system: UnitSystem, unit: str
) -> None:
    """ "Control mode"'s description placeholders name the default the threshold and the band
    fields open with, in Home Assistant's unit: the text and the field never disagree."""
    rig.hass.config.units = system
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    form = await open_mode(rig)
    shown = control_chain.form_values(form)
    found = numbers(form["description_placeholders"], unit)
    assert found["cutoff_default"] == pytest.approx(shown[TEMPERATURE], abs=0.05)
    assert found["cutoff_band_default"] == pytest.approx(shown[BAND], abs=0.05)
    expected = EXPECTED[unit]
    assert found["cutoff_default"] == pytest.approx(expected["threshold"][0], abs=0.05)
    assert found["cutoff_band_default"] == pytest.approx(expected["band"][0], abs=0.05)
    abort_open(rig)
