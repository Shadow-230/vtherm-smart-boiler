"""J4's T1 in °F, L66 (``devenv/j4/fahrenheit.py``, ``walk.options_texts``): the pure checks of
what the plugin shows with Home Assistant in US customary units — its temperature sensors, the
cut-off texts of "Control mode", and a save as the journal keeps it. Offline: nothing connects
anywhere. Their parity with the plugin is tested here too, so the runner cannot drift from it."""

from __future__ import annotations

import ast
import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import config_flow, const, control_config, sensor, units

J4 = Path(__file__).resolve().parents[1] / "devenv" / "j4"


def _module(name: str) -> ModuleType:
    """A pure module of the runner, by its file (its ``lib`` reads the test instances' access
    data, so the others are not loaded)."""
    spec = importlib.util.spec_from_file_location(f"j4_{name}", J4 / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fahrenheit = _module("fahrenheit")
walk = _module("walk")

C, F = "°C", "°F"


# --- temperatures: the plugin's own temperature sensors, read from the states ---------------


def _state(state: str, unit: Any, device_class: Any = "temperature") -> dict[str, Any]:
    return {
        "state": state,
        "attributes": {"unit_of_measurement": unit, "device_class": device_class},
    }


def test_temperatures_picks_only_the_own_temperature_sensors() -> None:
    states = {
        "sensor.a": _state("15.0", C),
        "sensor.b": _state("40", F),
        "sensor.power": _state("3", "W", "power"),  # another device class
        "binary_sensor.c": _state("on", None, "temperature"),  # another domain
        "sensor.not_ours": _state("1", C),  # in no key of ours
    }
    own = {"a": "sensor.a", "b": "sensor.b", "p": "sensor.power", "c": "binary_sensor.c"}
    assert fahrenheit.temperatures(states, own) == {"a": ("15.0", C), "b": ("40", F)}


def test_temperatures_skips_what_is_missing_or_has_no_class() -> None:
    states: dict[str, Any] = {
        "sensor.bare": {"state": "1"},  # no attributes at all
        "sensor.none": {"state": "1", "attributes": None},
        "sensor.nodevclass": {"state": "1", "attributes": {"unit_of_measurement": C}},
    }
    own = {
        "gone": "sensor.gone",  # not in the states
        "bare": "sensor.bare",
        "none": "sensor.none",
        "nodevclass": "sensor.nodevclass",
    }
    assert fahrenheit.temperatures(states, own) == {}


def test_temperatures_takes_a_non_string_unit_as_none() -> None:
    states = {"sensor.a": _state("1", 5), "sensor.b": _state("2", None)}
    assert fahrenheit.temperatures(states, {"a": "sensor.a", "b": "sensor.b"}) == {
        "a": ("1", None),
        "b": ("2", None),
    }


def test_temperatures_of_nothing_is_nothing() -> None:
    assert fahrenheit.temperatures({}, {}) == {}
    assert fahrenheit.temperatures({"sensor.a": _state("1", C)}, {}) == {}


# --- sensor_problems ---------------------------------------------------------------------------


def test_sensor_problems_none_found_after_the_switch_is_a_problem() -> None:
    assert fahrenheit.sensor_problems({"a": ("15", C)}, {})
    assert fahrenheit.sensor_problems({}, {})


def test_sensor_problems_a_sensor_still_in_celsius_is_a_problem() -> None:
    problems = fahrenheit.sensor_problems({"a": ("15.0", C)}, {"a": ("15.0", C)})
    assert len(problems) == 1
    assert "a" in problems[0]
    assert C in problems[0]


def test_sensor_problems_no_unit_is_a_problem() -> None:
    assert fahrenheit.sensor_problems({"a": ("15", C)}, {"a": ("59", None)})


def test_sensor_problems_f40_a_celsius_number_declared_in_fahrenheit() -> None:
    """F40: 15 °C told as 15 °F, not 59 °F."""
    problems = fahrenheit.sensor_problems({"a": ("15", C)}, {"a": ("15.0", F)})
    assert len(problems) == 1
    assert "a" in problems[0]


SLOW = "heating_threshold"  # one of the analysis' two sensors: converted within the tolerance
FAST = "control_setpoint"  # any other key: only nearer its converted value than its °C number


def test_slow_are_the_plugin_s_own_temperature_sensors() -> None:
    """Every key held to the tolerance is a temperature-class sensor of the plugin's."""
    temperature = {
        d.key
        for d in sensor.BOILER_SENSORS
        if d.device_class == sensor.SensorDeviceClass.TEMPERATURE
    }
    assert fahrenheit.SLOW
    assert fahrenheit.SLOW <= temperature
    assert SLOW in fahrenheit.SLOW
    assert FAST not in fahrenheit.SLOW


def test_sensor_problems_converted_within_the_tolerance_is_fine() -> None:
    tolerance = fahrenheit.TOLERANCE_F
    before = {SLOW: ("15", C)}
    assert fahrenheit.sensor_problems(before, {SLOW: ("59.0", F)}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{59.0 + tolerance}", F)}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{59.0 - tolerance}", F)}) == []


def test_sensor_problems_just_beyond_the_tolerance_is_a_problem() -> None:
    beyond = fahrenheit.TOLERANCE_F + 0.1
    before = {SLOW: ("15", C)}
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{59.0 + beyond}", F)})
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{59.0 - beyond}", F)})


def test_sensor_problems_another_key_is_not_held_to_the_tolerance() -> None:
    """The same drift that fails a slow sensor passes a control one: it follows each step."""
    drift = {FAST: ("15", C)}, {FAST: (f"{59.0 + fahrenheit.TOLERANCE_F + 0.1}", F)}
    assert fahrenheit.sensor_problems(*drift) == []
    assert fahrenheit.sensor_problems({SLOW: drift[0][FAST]}, {SLOW: drift[1][FAST]})


def test_sensor_problems_control_moved_several_kelvin_is_fine_in_fahrenheit() -> None:
    # 40 °C before; 45 °C by the time it is read in °F: 113 °F, nearer 104 °F than 40.
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("113.0", F)}) == []
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("95.0", F)}) == []
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("140.0", F)}) == []


def test_sensor_problems_control_left_as_its_celsius_number_is_a_problem() -> None:
    """F40: 40 °C told as 40 °F."""
    problems = fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("40.0", F)})
    assert len(problems) == 1
    assert problems[0].startswith(FAST)
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("45.0", F)})  # nearer 40 than 104


def test_sensor_problems_control_exactly_between_the_two_is_a_problem() -> None:
    # 15 °C: 15 and 59 °F, the midpoint 37 °F: not nearer the converted value.
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("37.0", F)})
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("37.1", F)}) == []
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("36.9", F)})


def test_sensor_problems_control_below_minus_forty_is_judged_by_the_same_rule() -> None:
    """Below -40 °C the converted number is the lower of the two: the rule is about nearness,
    not order. -50 °C is -58 °F, the midpoint -54."""
    before = {FAST: ("-50", C)}
    assert fahrenheit.sensor_problems(before, {FAST: ("-58.0", F)}) == []
    assert fahrenheit.sensor_problems(before, {FAST: ("-56.0", F)}) == []
    assert fahrenheit.sensor_problems(before, {FAST: ("-50.0", F)})  # F40
    assert fahrenheit.sensor_problems(before, {FAST: ("-54.0", F)})  # the midpoint
    assert fahrenheit.sensor_problems(before, {FAST: ("-52.0", F)})  # nearer -50
    assert fahrenheit.sensor_problems(before, {FAST: ("-60.0", F)}) == []  # past it, still nearer


def test_sensor_problems_slow_below_minus_forty_converts_within_the_tolerance() -> None:
    before = {SLOW: ("-50", C)}
    assert fahrenheit.sensor_problems(before, {SLOW: ("-58.0", F)}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: ("-50.0", F)})


def test_sensor_problems_negative_celsius_converts_too() -> None:
    assert fahrenheit.sensor_problems({"a": ("-5", C)}, {"a": ("23.0", F)}) == []
    assert fahrenheit.sensor_problems({"a": ("-5", C)}, {"a": ("-5.0", F)})


@pytest.mark.parametrize("text", ["unknown", "unavailable", "nan", "inf", "-inf", "", "none"])
def test_sensor_problems_no_number_after_is_judged_by_its_unit_only(text: str) -> None:
    assert fahrenheit.sensor_problems({"a": ("15", C)}, {"a": (text, F)}) == []
    assert fahrenheit.sensor_problems({"a": ("15", C)}, {"a": (text, C)})


@pytest.mark.parametrize("text", ["unknown", "unavailable", "nan", "inf", "-inf", "", "none"])
def test_sensor_problems_no_number_before_is_judged_by_its_unit_only(text: str) -> None:
    assert fahrenheit.sensor_problems({"a": (text, C)}, {"a": ("59.0", F)}) == []
    assert fahrenheit.sensor_problems({"a": (text, C)}, {"a": ("59.0", C)})


def test_sensor_problems_a_new_sensor_is_judged_by_its_unit_only() -> None:
    assert fahrenheit.sensor_problems({}, {"a": ("999", F)}) == []
    assert fahrenheit.sensor_problems({"b": ("15", C)}, {"a": ("999", F)}) == [
        "b gone after the switch"
    ]
    assert fahrenheit.sensor_problems({}, {"a": ("5", C)})


def test_sensor_problems_a_sensor_gone_after_the_switch_is_told_once_by_name() -> None:
    before = {"a": ("15", C), "b": ("20", C), "c": ("10", C)}
    after = {"a": ("15.0", F), "c": ("50.0", F)}  # a in °C taken as °F (F40), b gone
    problems = fahrenheit.sensor_problems(before, after)
    assert problems.count("b gone after the switch") == 1
    assert len(problems) == 2  # beside a's own
    assert any(p.startswith("a ") and "gone" not in p for p in problems)


def test_sensor_problems_a_gone_sensor_is_a_problem_beside_the_others_that_are_right() -> None:
    before = {"a": ("15", C), "b": ("20", C)}
    assert fahrenheit.sensor_problems(before, {"a": ("59.0", F)}) == ["b gone after the switch"]


def test_sensor_problems_nothing_before_reports_none_gone() -> None:
    assert fahrenheit.sensor_problems({}, {"a": ("59.0", F)}) == []


def test_sensor_problems_one_already_in_fahrenheit_before_is_judged_by_its_unit_only() -> None:
    assert fahrenheit.sensor_problems({"a": ("59", F)}, {"a": ("999", F)}) == []
    assert fahrenheit.sensor_problems({"a": ("15", None)}, {"a": ("999", F)}) == []


def test_sensor_problems_reports_each_wrong_sensor_once() -> None:
    before = {"a": ("15", C), "b": ("20", C), "c": ("10", C)}
    after = {"a": ("59.0", F), "b": ("20.0", C), "c": ("10.0", F)}
    problems = fahrenheit.sensor_problems(before, after)
    assert len(problems) == 2
    assert "b" in problems[0] or "b" in problems[1]
    assert any(p.startswith("c ") for p in problems)


# --- L67: to_celsius, from_celsius, shown_unit, expected_units, pinned ------------------------

K = "K"
PIN = "sensor.private"
PINNED_C = {PIN: {"suggested_unit_of_measurement": C}}


@pytest.mark.parametrize(
    ("value", "unit", "celsius"),
    [
        (15.0, C, 15.0),
        (59.0, F, 15.0),
        (32.0, F, 0.0),
        (-40.0, F, -40.0),
        (288.15, K, 15.0),
        (0.0, K, -273.15),
        (-5.0, C, -5.0),
    ],
)
def test_celsius_conversions_each_unit_both_ways(value: float, unit: str, celsius: float) -> None:
    assert fahrenheit.to_celsius(value, unit) == pytest.approx(celsius)
    assert fahrenheit.from_celsius(celsius, unit) == pytest.approx(value)


@pytest.mark.parametrize("unit", [C, F, K])
@pytest.mark.parametrize("value", [-273.15, -40.0, 0.0, 15.0, 100.0])
def test_celsius_conversions_round_trip(unit: str, value: float) -> None:
    there = fahrenheit.from_celsius(value, unit)
    assert there is not None
    assert fahrenheit.to_celsius(there, unit) == pytest.approx(value)


@pytest.mark.parametrize("unit", [C, F, K, "W", "", None])
def test_celsius_conversions_of_no_value_are_none(unit: Any) -> None:
    assert fahrenheit.to_celsius(None, unit) is None
    assert fahrenheit.from_celsius(None, unit) is None


@pytest.mark.parametrize("unit", ["W", "°R", "c", "°c", "k", "celsius", "", None, 5])
def test_celsius_conversions_in_another_unit_are_none(unit: Any) -> None:
    assert fahrenheit.to_celsius(15.0, unit) is None
    assert fahrenheit.from_celsius(15.0, unit) is None


def test_shown_unit_the_users_own_wins_over_the_pin() -> None:
    options = {
        "sensor": {"unit_of_measurement": K},
        PIN: {"suggested_unit_of_measurement": C},
    }
    assert fahrenheit.shown_unit(options, F) == K


def test_shown_unit_the_pin_wins_over_the_system() -> None:
    assert fahrenheit.shown_unit(PINNED_C, F) == C
    assert fahrenheit.shown_unit(PINNED_C, C) == C
    assert fahrenheit.shown_unit({PIN: {"suggested_unit_of_measurement": F}}, C) == F


def test_shown_unit_none_is_the_systems() -> None:
    assert fahrenheit.shown_unit({}, F) == F
    assert fahrenheit.shown_unit({}, C) == C
    assert fahrenheit.shown_unit({"other": {"unit_of_measurement": K}}, F) == F


@pytest.mark.parametrize("options", [None, "text", ["sensor"], 5, 1.5, True, ()])
def test_shown_unit_options_that_are_no_mapping_are_the_systems(options: Any) -> None:
    assert fahrenheit.shown_unit(options, F) == F


@pytest.mark.parametrize(
    "options",
    [
        {"sensor": "K", PIN: "°C"},
        {"sensor": None, PIN: None},
        {"sensor": ["unit_of_measurement"], PIN: [1, 2]},
        {"sensor": 5, PIN: 5.5},
    ],
)
def test_shown_unit_sections_that_are_no_mappings_are_ignored(options: Any) -> None:
    assert fahrenheit.shown_unit(options, F) == F


@pytest.mark.parametrize("bad", ["", None, 5, 1.5, True, ["K"], {"K": 1}])
def test_shown_unit_an_empty_or_non_string_unit_is_ignored(bad: Any) -> None:
    assert fahrenheit.shown_unit({"sensor": {"unit_of_measurement": bad}}, F) == F
    assert fahrenheit.shown_unit({PIN: {"suggested_unit_of_measurement": bad}}, F) == F
    # a bad user's unit lets the pin through, a bad pin leaves the user's
    options = {"sensor": {"unit_of_measurement": bad}, PIN: {"suggested_unit_of_measurement": C}}
    assert fahrenheit.shown_unit(options, F) == C
    options = {"sensor": {"unit_of_measurement": K}, PIN: {"suggested_unit_of_measurement": bad}}
    assert fahrenheit.shown_unit(options, F) == K


def test_shown_unit_a_pin_under_the_wrong_key_is_not_read() -> None:
    """The pin is ``sensor.private``'s, the user's unit ``sensor``'s: swapped, neither counts."""
    swapped = {
        "sensor": {"suggested_unit_of_measurement": C},
        PIN: {"unit_of_measurement": K},
    }
    assert fahrenheit.shown_unit(swapped, F) == F


def test_expected_units_each_key_with_the_unit_it_is_shown_in() -> None:
    own = {"a": "sensor.a", "b": "sensor.b", "c": "sensor.c"}
    registry = {
        "sensor.a": PINNED_C,
        "sensor.b": {"sensor": {"unit_of_measurement": K}},
        "sensor.c": {},
    }
    assert fahrenheit.expected_units(own, registry, F) == {"a": C, "b": K, "c": F}


def test_expected_units_an_entity_missing_from_the_registry_is_shown_in_the_systems() -> None:
    own = {"a": "sensor.a", "b": "sensor.gone"}
    assert fahrenheit.expected_units(own, {"sensor.a": PINNED_C}, F) == {"a": C, "b": F}
    assert fahrenheit.expected_units(own, {}, C) == {"a": C, "b": C}
    assert fahrenheit.expected_units({}, {"sensor.a": PINNED_C}, F) == {}


def test_expected_units_options_of_none_are_the_systems() -> None:
    assert fahrenheit.expected_units({"a": "sensor.a"}, {"sensor.a": None}, F) == {"a": F}  # type: ignore[dict-item]


def test_expected_units_another_entity_s_pin_is_not_taken() -> None:
    """Mixed up: the registry holds the pin of another entity than the key's."""
    own = {"a": "sensor.a", "b": "sensor.b"}
    assert fahrenheit.expected_units(own, {"sensor.b": PINNED_C}, F) == {"a": F, "b": C}


def test_pinned_only_the_keys_shown_in_another_unit_than_the_systems() -> None:
    expected = {"a": C, "b": F, "c": K}
    assert fahrenheit.pinned(expected, ["a", "b", "c"], F) == {"a": C, "c": K}
    assert fahrenheit.pinned(expected, ["a", "b", "c"], C) == {"b": F, "c": K}
    assert fahrenheit.pinned({"a": F}, ["a"], F) == {}


def test_pinned_a_key_absent_from_expected_is_not_pinned() -> None:
    assert fahrenheit.pinned({"a": C}, ["a", "z"], F) == {"a": C}
    assert fahrenheit.pinned({}, ["a"], F) == {}
    assert fahrenheit.pinned({"a": C}, [], F) == {}


def test_pinned_keys_not_asked_for_are_left_out() -> None:
    assert fahrenheit.pinned({"a": C, "b": C}, ["b"], F) == {"b": C}


# --- unchanged, judged_by_unit (L67) ----------------------------------------------------------


def test_unchanged_pinned_to_celsius_in_a_metric_system_is_unchanged() -> None:
    """Metric before, then US customary: the sensor pinned to °C shows °C before and after."""
    assert fahrenheit.unchanged({"a": ("15", C)}, {"a": C}, ["a"], F) == ["a"]


def test_unchanged_the_users_own_fahrenheit_is_unchanged() -> None:
    assert fahrenheit.unchanged({"a": ("59", F)}, {"a": F}, ["a"], F) == ["a"]
    assert fahrenheit.unchanged({"a": ("59", F)}, {"a": F}, ["a"], C) == ["a"]  # back to metric


def test_unchanged_celsius_before_and_fahrenheit_after_is_not_unchanged() -> None:
    assert fahrenheit.unchanged({"a": ("15", C)}, {"a": F}, ["a"], F) == []
    assert fahrenheit.unchanged({"a": ("15", C)}, {}, ["a"], F) == []


def test_unchanged_a_key_not_in_before_is_not_unchanged() -> None:
    assert fahrenheit.unchanged({}, {"a": C}, ["a"], F) == []
    assert fahrenheit.unchanged({"b": ("15", C)}, {"a": C}, ["a"], F) == []


def test_unchanged_a_key_absent_from_expected_is_judged_against_the_system_unit() -> None:
    assert fahrenheit.unchanged({"a": ("59", F)}, {}, ["a"], F) == ["a"]
    assert fahrenheit.unchanged({"a": ("15", C)}, {}, ["a"], F) == []
    assert fahrenheit.unchanged({"a": ("15", C)}, {}, ["a"], C) == ["a"]
    assert fahrenheit.unchanged({"a": ("15", C)}, {"other": F}, ["a"], C) == ["a"]


def test_unchanged_only_the_keys_asked_for_in_their_order() -> None:
    before = {"a": ("15", C), "b": ("15", C), "c": ("59", F)}
    expected = {"a": C, "b": C, "c": F}
    assert fahrenheit.unchanged(before, expected, ["c", "a"], F) == ["c", "a"]
    assert fahrenheit.unchanged(before, expected, [], F) == []


@pytest.mark.parametrize("unit", [None, "", "W", "kW"])
def test_unchanged_a_before_unit_that_is_none_of_the_expected_is_not_unchanged(unit: Any) -> None:
    assert fahrenheit.unchanged({"a": ("15", unit)}, {"a": C}, ["a"], F) == []


def test_unchanged_the_unit_must_be_the_same_not_only_the_value() -> None:
    """Mixed up: °F before where °C is expected after (and the reverse) changes."""
    assert fahrenheit.unchanged({"a": ("59", F)}, {"a": C}, ["a"], C) == []
    assert fahrenheit.unchanged({"a": ("15", C)}, {"a": K}, ["a"], C) == []


@pytest.mark.parametrize("text", ["unknown", "unavailable", "nan", "inf", "", "none"])
def test_judged_by_unit_no_number_after_or_before_is_listed(text: str) -> None:
    assert fahrenheit.judged_by_unit({"a": ("15", C)}, {"a": (text, F)}) == ["a"]
    assert fahrenheit.judged_by_unit({"a": (text, C)}, {"a": ("59.0", F)}) == ["a"]


def test_judged_by_unit_a_key_missing_from_before_is_listed() -> None:
    assert fahrenheit.judged_by_unit({}, {"a": ("59.0", F)}) == ["a"]
    assert fahrenheit.judged_by_unit({"b": ("15", C)}, {"a": ("59.0", F)}) == ["a"]


def test_judged_by_unit_both_numbers_present_is_not_listed() -> None:
    assert fahrenheit.judged_by_unit({"a": ("15", C)}, {"a": ("59.0", F)}) == []
    assert fahrenheit.judged_by_unit({"a": ("15", C)}, {"a": ("-5", C)}) == []
    assert fahrenheit.judged_by_unit({}, {}) == []


def test_judged_by_unit_a_sensor_gone_after_is_not_listed() -> None:
    """Only the sensors read after are listed; one gone is ``sensor_problems``'s."""
    assert fahrenheit.judged_by_unit({"a": ("15", C)}, {}) == []


def test_judged_by_unit_is_sorted_by_key() -> None:
    before = {"c": ("15", C), "a": ("unknown", C), "b": ("15", C), "d": ("15", C)}
    after = {
        "d": ("unknown", F),
        "c": ("59.0", F),
        "b": ("nan", F),
        "a": ("59.0", F),
        "z": ("1", F),
    }
    assert fahrenheit.judged_by_unit(before, after) == ["a", "b", "d", "z"]


def test_judged_by_unit_agrees_with_what_sensor_problems_judges_by_unit_only() -> None:
    """A sensor listed is judged by its unit only: any value in the right unit passes."""
    before = {"a": ("unknown", C), "b": ("15", C)}
    after = {"a": ("999", F), "b": ("unavailable", F), "c": ("999", F)}
    assert fahrenheit.judged_by_unit(before, after) == ["a", "b", "c"]
    assert fahrenheit.sensor_problems(before, after) == []


# --- sensor_problems with the unit Home Assistant shows (L67) ---------------------------------

PINNED = {SLOW: C, FAST: C}


def test_sensor_problems_pinned_to_celsius_the_right_value_is_fine() -> None:
    before = {SLOW: ("15", C), FAST: ("40", C)}
    after = {SLOW: ("15.0", C), FAST: ("40.0", C)}
    assert fahrenheit.sensor_problems(before, after, PINNED) == []


def test_sensor_problems_pinned_to_celsius_f40_s_value_is_a_problem() -> None:
    """F40 on a pinned sensor: 15 declared as °F, Home Assistant shows it as −9.44 °C."""
    before = {SLOW: ("15", C), FAST: ("15", C)}
    after = {SLOW: ("-9.44", C), FAST: ("-9.44", C)}
    problems = fahrenheit.sensor_problems(before, after, PINNED)
    assert len(problems) == 2
    assert any(p.startswith(f"{SLOW} ") for p in problems)
    assert any(p.startswith(f"{FAST} ") and "F40" in p for p in problems)
    for key in (SLOW, FAST):
        assert fahrenheit.sensor_problems({key: ("15", C)}, {key: ("-9.44", C)}, PINNED)


def test_sensor_problems_pinned_to_celsius_control_may_have_moved() -> None:
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("45.0", C)}, PINNED) == []
    assert fahrenheit.sensor_problems({FAST: ("40", C)}, {FAST: ("35.0", C)}, PINNED) == []


def test_sensor_problems_shown_in_fahrenheit_where_celsius_is_expected_names_both() -> None:
    problems = fahrenheit.sensor_problems({"a": ("15", C)}, {"a": ("59.0", F)}, {"a": C})
    assert len(problems) == 1
    assert "a" in problems[0]
    assert F in problems[0]
    assert C in problems[0]


def test_sensor_problems_shown_in_celsius_where_fahrenheit_is_expected_names_both() -> None:
    problems = fahrenheit.sensor_problems({"a": ("15", C)}, {"a": ("15.0", C)}, {"a": F})
    assert len(problems) == 1
    assert C in problems[0]
    assert F in problems[0]


def test_sensor_problems_a_key_not_in_expected_is_expected_in_the_systems_unit() -> None:
    before = {"a": ("15", C), "b": ("15", C)}
    after = {"a": ("15.0", C), "b": ("59.0", F)}
    assert fahrenheit.sensor_problems(before, after, {"a": C}) == []
    assert fahrenheit.sensor_problems(before, after, {}) != []  # a in °C, °F expected
    assert fahrenheit.sensor_problems(before, after, None) == fahrenheit.sensor_problems(
        before, after, {}
    )


def test_sensor_problems_one_pinned_and_one_not_each_in_its_own_unit() -> None:
    before = {SLOW: ("15", C), FAST: ("40", C)}
    after = {SLOW: ("15.0", C), FAST: ("104.0", F)}
    assert fahrenheit.sensor_problems(before, after, {SLOW: C, FAST: F}) == []
    # the units swapped between the two: both are wrong
    assert len(fahrenheit.sensor_problems(before, after, {SLOW: F, FAST: C})) == 2


def test_sensor_problems_a_users_unit_in_kelvin_the_right_value_is_fine() -> None:
    before = {SLOW: ("15", C), FAST: ("40", C)}
    after = {SLOW: ("288.15", K), FAST: ("313.15", K)}
    assert fahrenheit.sensor_problems(before, after, {SLOW: K, FAST: K}) == []


def test_sensor_problems_a_users_unit_in_kelvin_the_wrong_value_is_a_problem() -> None:
    expected = {SLOW: K, FAST: K}
    # the °C number taken as K (nothing converted), and F40's −9.44 °C as K
    assert fahrenheit.sensor_problems({SLOW: ("15", C)}, {SLOW: ("15.0", K)}, expected)
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("15.0", K)}, expected)
    assert fahrenheit.sensor_problems({SLOW: ("15", C)}, {SLOW: ("263.71", K)}, expected)
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("263.71", K)}, expected)
    assert fahrenheit.sensor_problems({FAST: ("15", C)}, {FAST: ("288.15", C)}, expected)  # unit


def test_sensor_problems_a_before_read_in_fahrenheit_is_converted_from_its_unit() -> None:
    """Metric system, the sensor pinned to °F: its before-read 59 °F is 15 °C."""
    expected = {SLOW: F, FAST: F}
    before = {SLOW: ("59.0", F), FAST: ("104.0", F)}
    after = {SLOW: ("59.0", F), FAST: ("104.0", F)}
    assert fahrenheit.sensor_problems(before, after, expected, C) == []
    assert fahrenheit.sensor_problems(before, {SLOW: ("70.0", F), FAST: ("104.0", F)}, expected, C)
    # in °C after, where °F is expected: a unit problem, not a number's
    assert fahrenheit.sensor_problems(before, {SLOW: ("15.0", C)}, {SLOW: F}, C)


def test_sensor_problems_a_before_read_in_fahrenheit_back_to_celsius() -> None:
    before = {SLOW: ("59.0", F), FAST: ("104.0", F)}
    expected = {SLOW: C, FAST: C}
    assert (
        fahrenheit.sensor_problems(before, {SLOW: ("15.0", C), FAST: ("40.0", C)}, expected, C)
        == []
    )
    # 59 left as 59 °C
    assert fahrenheit.sensor_problems(before, {SLOW: ("59.0", C)}, {SLOW: C}, C)


def test_sensor_problems_a_before_read_in_kelvin_is_converted_from_its_unit() -> None:
    before = {SLOW: ("288.15", K)}
    assert fahrenheit.sensor_problems(before, {SLOW: ("15.0", C)}, {SLOW: C}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: ("59.0", F)}, {SLOW: F}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: ("288.15", C)}, {SLOW: C})


CELSIUS_TOLERANCE = fahrenheit.TOLERANCE_F * 5 / 9


@pytest.mark.parametrize(("unit", "right"), [(C, 15.0), (K, 288.15)])
def test_sensor_problems_tolerance_in_celsius_and_kelvin_is_the_same_span(
    unit: str, right: float
) -> None:
    expected = {SLOW: unit}
    before = {SLOW: ("15", C)}
    inside = CELSIUS_TOLERANCE - 1e-6
    beyond = CELSIUS_TOLERANCE + 1e-3
    assert abs(CELSIUS_TOLERANCE - 5 / 3) < 1e-12
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{right}", unit)}, expected) == []
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{right + inside}", unit)}, expected) == []
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{right - inside}", unit)}, expected) == []
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{right + beyond}", unit)}, expected)
    assert fahrenheit.sensor_problems(before, {SLOW: (f"{right - beyond}", unit)}, expected)


def test_sensor_problems_the_fahrenheit_tolerance_is_not_taken_for_celsius() -> None:
    """3 degrees off is within the tolerance in °F, beyond it in °C."""
    before = {SLOW: ("15", C)}
    assert fahrenheit.sensor_problems(before, {SLOW: ("62.0", F)}, {SLOW: F}) == []
    assert fahrenheit.sensor_problems(before, {SLOW: ("18.0", C)}, {SLOW: C})
    assert fahrenheit.sensor_problems(before, {SLOW: ("291.15", K)}, {SLOW: K})


def test_sensor_problems_without_a_switch_f40_s_value_is_the_right_one() -> None:
    """System in °C: the °C number declared in °C is the right value, so no control key is a
    problem by that rule (its own unit is still judged); a slow one is held to the tolerance."""
    before = {SLOW: ("15", C), FAST: ("40", C)}
    after = {SLOW: ("15.0", C), FAST: ("40.0", C)}
    assert fahrenheit.sensor_problems(before, after, system_unit=C) == []
    assert (
        fahrenheit.sensor_problems(before, {FAST: ("99.0", C), SLOW: ("15.0", C)}, system_unit=C)
        == []
    )
    assert fahrenheit.sensor_problems(before, {SLOW: ("99.0", C), FAST: ("40.0", C)}, system_unit=C)
    assert fahrenheit.sensor_problems(before, {FAST: ("40.0", F), SLOW: ("15.0", C)}, system_unit=C)


def test_sensor_problems_no_number_or_no_temperature_unit_is_judged_by_its_unit_only() -> None:
    expected = {"a": "W", "b": C, "c": C}
    before = {"a": ("15", C), "b": ("15", "W"), "c": ("unavailable", C)}
    after = {"a": ("5", "W"), "b": ("999", C), "c": ("999", C)}
    assert fahrenheit.sensor_problems(before, after, expected) == []
    assert fahrenheit.sensor_problems(before, {**after, "a": ("5", C)}, expected)


def test_sensor_problems_a_sensor_gone_after_the_switch_is_a_problem_with_expected_too() -> None:
    before = {"a": ("15", C), "b": ("20", C)}
    after = {"a": ("15.0", C)}
    problems = fahrenheit.sensor_problems(before, after, {"a": C, "b": C})
    assert problems == ["b gone after the switch"]
    assert fahrenheit.sensor_problems(before, {}, {"a": C, "b": C})  # none at all


def test_sensor_problems_expected_of_another_keys_is_left_alone() -> None:
    """Mixed up: ``expected`` names a key the sensors have not — nothing is judged by it."""
    assert fahrenheit.sensor_problems({"a": ("15", C)}, {"a": ("59.0", F)}, {"z": C}) == []


# --- cutoff_text_problems ---------------------------------------------------------------------


def test_cutoff_texts_as_expected_are_fine() -> None:
    assert fahrenheit.cutoff_text_problems(dict(fahrenheit.CUTOFF_TEXTS_F)) == []


@pytest.mark.parametrize("given", [None, {}])
def test_cutoff_texts_missing_are_seven_problems(given: Any) -> None:
    assert len(fahrenheit.CUTOFF_TEXTS_F) == 7
    assert len(fahrenheit.cutoff_text_problems(given)) == 7


def test_cutoff_texts_one_wrong_is_that_one_only() -> None:
    given = dict(fahrenheit.CUTOFF_TEXTS_F) | {"cutoff_default": "20 °C"}
    problems = fahrenheit.cutoff_text_problems(given)
    assert len(problems) == 1
    assert "cutoff_default" in problems[0]
    assert "20 °C" in problems[0]


def test_cutoff_texts_all_in_celsius_are_all_wrong() -> None:
    celsius = config_flow.cutoff_placeholders(C)
    assert len(fahrenheit.cutoff_text_problems(celsius)) == 7


def test_cutoff_texts_one_missing_key_is_that_one_only() -> None:
    given = dict(fahrenheit.CUTOFF_TEXTS_F)
    del given["cutoff_floor"]
    problems = fahrenheit.cutoff_text_problems(given)
    assert len(problems) == 1
    assert "cutoff_floor" in problems[0]


def test_cutoff_texts_a_non_string_value_is_wrong() -> None:
    given = dict(fahrenheit.CUTOFF_TEXTS_F) | {"cutoff_min": 50}
    assert len(fahrenheit.cutoff_text_problems(given)) == 1


def test_cutoff_texts_extra_keys_are_ignored() -> None:
    given = dict(fahrenheit.CUTOFF_TEXTS_F) | {"something": "else", "name": "x"}
    assert fahrenheit.cutoff_text_problems(given) == []


# --- saved_changes and save_problems ------------------------------------------------------------

T, B = fahrenheit.THRESHOLD_FIELD, fahrenheit.BAND_FIELD


def _entry(*changes: Any, kind: str = "settings") -> dict[str, Any]:
    return {"kind": kind, "changes": list(changes)}


def _change(field: str, before: Any, after: Any, unit: Any = None) -> dict[str, Any]:
    return {"field": field, "before": before, "after": after, "unit": unit}


def test_saved_changes_ignores_entries_of_other_kinds() -> None:
    entries = [_entry(_change(T, 20, 21.11, C), kind="control"), {"kind": "start"}, {}]
    assert fahrenheit.saved_changes(entries) == {}


def test_saved_changes_ignores_malformed_changes() -> None:
    good = _change(T, 20.0, 21.11, C)
    entries = [
        _entry("text", 5, None, ["field"], {"before": 1}, {"field": 7}, {"field": None}, good),
        {"kind": "settings"},  # no changes
        {"kind": "settings", "changes": None},
    ]
    assert fahrenheit.saved_changes(entries) == {T: good}


def test_saved_changes_the_last_change_of_a_field_wins() -> None:
    first, second = _change(T, 20.0, 21.11, C), _change(T, 21.11, 20.0, C)
    other = _change(B, None, 1.0, "K")
    result = fahrenheit.saved_changes([_entry(first, other), _entry(second)])
    assert result == {T: second, B: other}


def test_saved_changes_of_nothing_is_nothing() -> None:
    assert fahrenheit.saved_changes([]) == {}


def _saved(after: Any = 21.11, unit: Any = C, band: Any = ...) -> list[dict[str, Any]]:
    changes = [_change(T, 20.0, after, unit)]
    if band is not ...:
        changes.append(band)
    return [_entry(*changes)]


def test_save_problems_a_right_save_is_fine() -> None:
    assert fahrenheit.save_problems(_saved(), 21.11) == []
    assert fahrenheit.save_problems(_saved(after=20.0), 20.0) == []


def test_save_problems_within_the_slack_is_fine() -> None:
    assert fahrenheit.save_problems(_saved(after=21.114), 21.11) == []
    assert fahrenheit.save_problems(_saved(after=21.106), 21.11) == []


def test_save_problems_the_threshold_missing_is_a_problem() -> None:
    assert fahrenheit.save_problems([], 21.11)
    assert fahrenheit.save_problems([_entry(_change("control.other", 1, 2, C))], 21.11)
    assert fahrenheit.save_problems([_entry(_change(T, 1, 2, C), kind="control")], 21.11)


def test_save_problems_a_threshold_off_by_more_than_the_slack_is_a_problem() -> None:
    assert fahrenheit.save_problems(_saved(after=21.12), 21.11)
    assert fahrenheit.save_problems(_saved(after=21.1), 21.11)
    assert fahrenheit.save_problems(_saved(after=70.0), 21.11)  # the °F number as it was typed


@pytest.mark.parametrize("after", [None, "x", "", "nan", "inf", [], {}])
def test_save_problems_a_non_numeric_threshold_is_a_problem(after: Any) -> None:
    assert fahrenheit.save_problems(_saved(after=after), 21.11)


@pytest.mark.parametrize("unit", [F, None, "K", ""])
def test_save_problems_the_threshold_not_in_celsius_is_a_problem(unit: Any) -> None:
    problems = fahrenheit.save_problems(_saved(unit=unit), 21.11)
    assert len(problems) == 1


def test_save_problems_the_band_absent_is_fine() -> None:
    assert fahrenheit.save_problems(_saved(), 21.11) == []


def test_save_problems_the_band_stored_for_the_first_time_at_one_kelvin_is_fine() -> None:
    band = _change(B, None, 1.0, "K")
    assert fahrenheit.save_problems(_saved(band=band), 21.11) == []


def test_save_problems_the_band_taken_back_from_fahrenheit_is_a_problem() -> None:
    """2 °F shown unchanged and taken back as 1.11 K."""
    band = _change(B, None, 1.11, "K")
    assert fahrenheit.save_problems(_saved(band=band), 21.11)
    band = _change(B, 1.0, 1.11, "K")
    assert fahrenheit.save_problems(_saved(band=band), 21.11)


def test_save_problems_a_band_changed_from_a_stored_value_is_a_problem() -> None:
    """Shown unchanged means no change: one with a value before it is one."""
    assert fahrenheit.save_problems(_saved(band=_change(B, 1.0, 1.0, "K")), 21.11)
    assert fahrenheit.save_problems(_saved(band=_change(B, 1.5, 1.0, "K")), 21.11)


@pytest.mark.parametrize("unit", [C, F, None])
def test_save_problems_the_band_not_in_kelvin_is_a_problem(unit: Any) -> None:
    assert fahrenheit.save_problems(_saved(band=_change(B, None, 1.0, unit)), 21.11)


@pytest.mark.parametrize("after", [None, "x", "nan", [], 2.0])
def test_save_problems_a_wrong_band_value_is_a_problem(after: Any) -> None:
    assert fahrenheit.save_problems(_saved(band=_change(B, None, after, "K")), 21.11)


def test_save_problems_both_wrong_are_both_told() -> None:
    problems = fahrenheit.save_problems(
        _saved(after=70.0, unit=F, band=_change(B, None, 1.11, C)), 21.11
    )
    assert len(problems) == 4


def test_save_problems_the_last_change_of_the_field_is_the_one_judged() -> None:
    entries = [
        _entry(_change(T, 20.0, 70.0, C)),  # an earlier save, put right by the next
        _entry(_change(T, 70.0, 21.11, C)),
    ]
    assert fahrenheit.save_problems(entries, 21.11) == []
    assert fahrenheit.save_problems(list(reversed(entries)), 21.11)


# --- parity with the plugin -------------------------------------------------------------------


def test_the_cutoff_texts_are_the_plugin_s_in_fahrenheit() -> None:
    texts = config_flow.cutoff_placeholders(F)
    assert len(fahrenheit.CUTOFF_TEXTS_F) == 7
    assert set(fahrenheit.CUTOFF_TEXTS_F) == set(texts)
    assert fahrenheit.CUTOFF_TEXTS_F == {k: texts[k] for k in fahrenheit.CUTOFF_TEXTS_F}


def test_the_journal_s_fields_and_units_are_the_plugin_s() -> None:
    assert config_flow.SETTING_UNITS[fahrenheit.THRESHOLD_FIELD] == fahrenheit.CELSIUS == C
    assert config_flow.SETTING_UNITS[fahrenheit.BAND_FIELD] == fahrenheit.KELVIN == "K"


def test_the_threshold_key_is_the_plugin_s() -> None:
    assert fahrenheit.THRESHOLD == control_config.OUTDOOR_CUTOFF_TEMPERATURE
    assert fahrenheit.THRESHOLD_FIELD == f"control.{control_config.OUTDOOR_CUTOFF_TEMPERATURE}"
    assert fahrenheit.BAND_FIELD == f"control.{control_config.OUTDOOR_CUTOFF_BAND}"


def test_the_cutoff_scenarios_name_the_same_threshold() -> None:
    """``devenv/j4/cutoff.py`` imports the runner (and so its access data): its source is read."""
    tree = ast.parse((J4 / "cutoff.py").read_text(encoding="utf-8"))
    assigned = {
        node.targets[0].id: node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }
    assert assigned["THRESHOLD"].value == fahrenheit.THRESHOLD  # type: ignore[attr-defined]


def test_the_entered_and_default_values_are_what_the_plugin_stores() -> None:
    bounds = control_config.CUTOFF_BOUNDS[control_config.OUTDOOR_CUTOFF_TEMPERATURE]
    assert units.stored_value(fahrenheit.ENTERED_F, C, F, bounds) == fahrenheit.ENTERED_C
    assert units.stored_value(fahrenheit.DEFAULT_F, C, F, bounds) == fahrenheit.DEFAULT_C
    assert fahrenheit.DEFAULT_C == control_config.CUTOFF_DEFAULTS[fahrenheit.THRESHOLD]
    assert bounds[0] < fahrenheit.ENTERED_C < bounds[1]


def test_the_band_kept_is_the_plugin_s_default() -> None:
    assert fahrenheit.BAND_K == control_config.CUTOFF_DEFAULTS[control_config.OUTDOOR_CUTOFF_BAND]
    # 1 K shown as 2 °F, and 2 °F taken back is not 1 K: what "kept" protects.
    bounds = control_config.CUTOFF_BOUNDS[control_config.OUTDOOR_CUTOFF_BAND]
    assert units.stored_value(2.0, "K", F, bounds) != fahrenheit.BAND_K


def test_the_plugin_s_temperature_sensors_are_written_within_the_wait() -> None:
    """The temperature sensors declare °C and are written at the analysis tick, the longer of
    the plugin's ticks; T1's wait covers it, with room."""
    assert const.SUMMARY_SECONDS >= max(const.TICK_SECONDS, const.CONTROL_TICK_SECONDS)
    assert fahrenheit.WRITTEN_WITHIN_S > const.SUMMARY_SECONDS
    assert fahrenheit.WRITTEN_WITHIN_S <= 2 * const.SUMMARY_SECONDS
    described = [
        d for d in sensor.BOILER_SENSORS if d.device_class == sensor.SensorDeviceClass.TEMPERATURE
    ]
    assert described
    assert all(d.native_unit_of_measurement == C for d in described)


def test_the_tolerance_is_narrow_enough_to_find_f40() -> None:
    """F40 tells a °C number as °F: its distance from the right one is 0.8 times the number plus
    32, beyond the tolerance wherever the sensors read (above about -35 °C)."""
    assert 0 < fahrenheit.TOLERANCE_F < 10
    for celsius in (-20.0, 5.0, 15.0, 30.0):
        assert abs(celsius * 9 / 5 + 32 - celsius) > fahrenheit.TOLERANCE_F


# --- walk.options_texts -----------------------------------------------------------------------


class Stub:
    """A ``rest`` that answers a menu, then a step, and records every call."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, str, Any]] = []

    async def __call__(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        self.calls.append((method, path, body))
        if method == "DELETE":
            return 200, {}
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return 200, answer


def _menu(*items: str, kind: str = "menu") -> dict[str, Any]:
    return {"flow_id": "f1", "type": kind, "menu_options": list(items)}


def _read(stub: Stub) -> Any:
    return asyncio.run(walk.options_texts(stub, "entry1", "mode"))


def _closed(stub: Stub) -> bool:
    return stub.calls[-1] == ("DELETE", f"{walk.FLOW}/f1", None)


def test_options_texts_returns_the_form_s_placeholders_and_closes_the_flow() -> None:
    stub = Stub(_menu("mode", "other"), {"type": "form", "description_placeholders": {"a": "1 °F"}})
    assert _read(stub) == {"a": "1 °F"}
    assert stub.calls[0][:2] == ("POST", walk.FLOW)
    assert stub.calls[0][2]["handler"] == "entry1"
    assert stub.calls[1] == ("POST", f"{walk.FLOW}/f1", {"next_step_id": "mode"})
    assert len(stub.calls) == 3
    assert _closed(stub)


def test_options_texts_a_form_without_placeholders_is_an_empty_dict() -> None:
    for form in ({"type": "form"}, {"type": "form", "description_placeholders": None}):
        stub = Stub(_menu("mode"), form)
        assert _read(stub) == {}
        assert _closed(stub)


def test_options_texts_the_item_not_in_the_menu_is_none_and_nothing_is_opened() -> None:
    stub = Stub(_menu("other"))
    assert _read(stub) is None
    assert [c[0] for c in stub.calls] == ["POST", "DELETE"]


def test_options_texts_an_empty_or_missing_menu_is_none() -> None:
    for first in (
        _menu(),
        {"flow_id": "f1", "type": "menu"},
        {"flow_id": "f1", "type": "menu", "menu_options": None},
    ):
        stub = Stub(first)
        assert _read(stub) is None
        assert _closed(stub)


def test_options_texts_a_first_step_that_is_no_menu_is_none() -> None:
    stub = Stub({"flow_id": "f1", "type": "form", "menu_options": ["mode"]})
    assert _read(stub) is None
    assert [c[0] for c in stub.calls] == ["POST", "DELETE"]


@pytest.mark.parametrize("kind", ["abort", "create_entry", "menu", "external", None])
def test_options_texts_a_step_that_answers_no_form_is_none(kind: Any) -> None:
    stub = Stub(_menu("mode"), {"type": kind, "description_placeholders": {"a": "x"}})
    assert _read(stub) is None
    assert _closed(stub)


def test_options_texts_closes_the_flow_when_the_step_raises() -> None:
    stub = Stub(_menu("mode"), RuntimeError("boom"))
    with pytest.raises(RuntimeError, match="boom"):
        _read(stub)
    assert _closed(stub)


def test_options_texts_returns_a_copy() -> None:
    placeholders = {"a": "1 °F"}
    stub = Stub(_menu("mode"), {"type": "form", "description_placeholders": placeholders})
    result = _read(stub)
    assert result == placeholders
    assert result is not placeholders
