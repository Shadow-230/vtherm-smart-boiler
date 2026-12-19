"""J4's T1, L66 (J4 on qas bcea18fc): what the plugin shows with Home Assistant in °F — its own
temperature sensors, "Control mode"'s cut-off texts, and a settings save in °F as its journal
keeps it. Pure, so that the offline tests hold these checks and the in-process T1
(``tests/integration/test_j4_units.py``) runs them against the plugin. Each function returns what
is wrong, in words; nothing means all is well.

Home Assistant converts a sensor that declares °C with the temperature device class (F40). Once
the plugin's entry reloads after a switch of units (any settings save, control switched on), Home
Assistant pins the unit the sensor had (the entity registry's ``sensor.private``
``suggested_unit_of_measurement``) and the sensor keeps it — through every later switch, until a
switch with ``update_units``. A T1 that has run once has pinned the plugin's sensors to °C (L67, J4
on qas 2cea1d3), so each sensor is judged in the unit Home Assistant shows it in by its own order
(``shown_unit``): the user's own unit, else the pinned one, else the unit system's — and its value
must be its °C value in that unit, never F40's °C number taken as the system's unit. T1 reads them
after the switch, before its own saves reload the entry: once each shows its new unit, or — where a
sensor's unit does not change (``unchanged``), so that nothing shows it has written — once the
whole write interval has passed.

The journal keeps a changed setting in the plugin's own unit (°C, K); the page shows it in Home
Assistant's (O9, ``frontend/src/journal.ts``, tested there). What J4 checks is that a value
entered in °F is stored and journaled in °C, and that a field shown unchanged keeps its stored
value (``units.shown_value``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TEMPERATURE = "temperature"
CELSIUS = "°C"
FAHRENHEIT = "°F"
KELVIN = "K"
# Home Assistant shows a sensor in the new unit at its next write, not at the switch. The plugin
# writes all its sensors at each refresh, every 30 s (`const.TICK_SECONDS`; control's more often
# while control runs); T1 allows its analysis' 5 minutes (`const.SUMMARY_SECONDS`) to be safe.
WRITTEN_WITHIN_S = 330.0
# The analysis' two sensors ("Building heating threshold", "Minimum flow temperature for mild
# weather") change at most once a day: read before and after the switch, at most that far apart,
# each must show its °C value converted within ``TOLERANCE_F`` (in °C or K, the same span), which
# F40's error (15 °C shown as 15 °F, or pinned to °C as −9.44 °C) never does. Control's follow each
# step, so they are only asked to read nearer their converted value than F40's.
SLOW = frozenset({"heating_threshold", "lowest_water_suggestion"})
TOLERANCE_F = 3.0
# The entity registry's options: the user's own unit, and the unit Home Assistant pinned.
SENSOR_OPTIONS = "sensor"
PINNED_OPTIONS = "sensor.private"
USER_UNIT = "unit_of_measurement"
PINNED_UNIT = "suggested_unit_of_measurement"

# "Control mode"'s cut-off texts in °F (W33, O8): as the fields show them — the threshold's
# default and bounds, the band's, and the 9 °C floor (`config_flow.cutoff_placeholders`).
CUTOFF_TEXTS_F: dict[str, str] = {
    "cutoff_floor": "48.2 °F",
    "cutoff_default": "68 °F",
    "cutoff_min": "50 °F",
    "cutoff_max": "86 °F",
    "cutoff_band_default": "2 °F",
    "cutoff_band_min": "1 °F",
    "cutoff_band_max": "5 °F",
}

# The save in °F: the threshold entered at 70 °F is stored in °C to two decimals; the band, shown
# unchanged (1 K as 2 °F), keeps its stored 1 K, never 2 °F taken back as 1.11 K; 68 °F puts the
# default back.
THRESHOLD = "outdoor_cutoff_temperature"  # the form's field
THRESHOLD_FIELD = f"control.{THRESHOLD}"  # the journal's
BAND_FIELD = "control.outdoor_cutoff_band"
ENTERED_F = 70.0
ENTERED_C = 21.11
DEFAULT_F = 68.0
DEFAULT_C = 20.0
BAND_K = 1.0
STORED_SLACK = 0.005  # two decimals


def temperatures(
    states: Mapping[str, Mapping[str, Any]], own: Mapping[str, str]
) -> dict[str, tuple[str, str | None]]:
    """The plugin's own temperature sensors by key (``own``: key → entity ID), each with its
    state and unit as Home Assistant shows them."""
    found: dict[str, tuple[str, str | None]] = {}
    for key, entity_id in own.items():
        if not str(entity_id).startswith("sensor."):
            continue
        state = states.get(entity_id) or {}
        attributes = state.get("attributes") or {}
        if attributes.get("device_class") != TEMPERATURE:
            continue
        unit = attributes.get("unit_of_measurement")
        found[key] = (str(state.get("state")), unit if isinstance(unit, str) else None)
    return found


def _number(text: object) -> float | None:
    try:
        value = float(str(text))
    except ValueError:
        return None
    return value if value == value and abs(value) != float("inf") else None


def to_celsius(value: float | None, unit: str | None) -> float | None:
    """A temperature in ``unit`` (°C, °F or K) in °C; ``None`` for another unit or no value."""
    if value is None:
        return None
    if unit == CELSIUS:
        return value
    if unit == FAHRENHEIT:
        return (value - 32) * 5 / 9
    if unit == KELVIN:
        return value - 273.15
    return None


def from_celsius(value: float | None, unit: str | None) -> float | None:
    """A temperature in °C in ``unit`` (°C, °F or K); ``None`` for another unit or no value."""
    if value is None:
        return None
    if unit == CELSIUS:
        return value
    if unit == FAHRENHEIT:
        return value * 9 / 5 + 32
    if unit == KELVIN:
        return value + 273.15
    return None


def shown_unit(options: Mapping[str, Any] | None, system_unit: str) -> str:
    """The unit Home Assistant shows a temperature sensor in, by its own order: the user's own
    unit (the registry's ``sensor`` options), else the unit it pinned (``sensor.private``
    ``suggested_unit_of_measurement``), else the unit system's."""
    found = options if isinstance(options, Mapping) else {}
    for section, key in ((SENSOR_OPTIONS, USER_UNIT), (PINNED_OPTIONS, PINNED_UNIT)):
        part = found.get(section)
        unit = part.get(key) if isinstance(part, Mapping) else None
        if isinstance(unit, str) and unit:
            return unit
    return system_unit


def expected_units(
    own: Mapping[str, str], registry: Mapping[str, Mapping[str, Any]], system_unit: str
) -> dict[str, str]:
    """Each of the plugin's own entities by key (``own``: key → entity ID) with the unit Home
    Assistant shows it in (``shown_unit``), from its registry options (``registry``: entity ID →
    options; an entity not in it shows the unit system's)."""
    return {
        key: shown_unit(registry.get(str(entity_id)), system_unit) for key, entity_id in own.items()
    }


def pinned(expected: Mapping[str, str], keys: Sequence[str], system_unit: str) -> dict[str, str]:
    """Those of ``keys`` that Home Assistant shows in another unit than the system's."""
    return {key: expected[key] for key in keys if expected.get(key, system_unit) != system_unit}


def unchanged(
    before: Mapping[str, tuple[str, str | None]],
    expected: Mapping[str, str],
    keys: Sequence[str],
    system_unit: str,
) -> list[str]:
    """Those of ``keys`` whose unit before the switch is the one Home Assistant shows them in
    after it (``expected``; the system's where it names none): a write after the switch changes
    nothing that shows, so only the whole write interval proves one happened."""
    return [
        key for key in keys if key in before and before[key][1] == expected.get(key, system_unit)
    ]


def judged_by_unit(
    before: Mapping[str, tuple[str, str | None]], after: Mapping[str, tuple[str, str | None]]
) -> list[str]:
    """Those of ``after`` without a number before or after the switch (``unknown`` with control
    off, a value not computed yet): ``sensor_problems`` judges them by their unit only."""
    return [
        key
        for key, (state, _unit) in sorted(after.items())
        if _number(state) is None or key not in before or _number(before[key][0]) is None
    ]


def sensor_problems(
    before: Mapping[str, tuple[str, str | None]],
    after: Mapping[str, tuple[str, str | None]],
    expected: Mapping[str, str] | None = None,
    system_unit: str = FAHRENHEIT,
) -> list[str]:
    """The plugin's temperature sensors after the switch to ``system_unit`` (``after``) against
    the same read just before (``before``): each in the unit Home Assistant shows it in
    (``expected``, by key; the system's where it names none). A number read both times: its value
    before, in °C, shown in that unit — a ``SLOW`` one within ``TOLERANCE_F``, any other nearer
    that than F40's value (the °C number declared in the system's unit and converted by Home
    Assistant). One without a number, or in a unit that is no temperature's, is judged by its unit
    only; one read before and gone after is a problem."""
    if not after:
        return ["no temperature sensor of the plugin's found"]
    units = expected or {}
    problems = [f"{key} gone after the switch" for key in sorted(set(before) - set(after))]
    for key, (state, unit) in sorted(after.items()):
        want = units.get(key, system_unit)
        if unit != want:
            problems.append(f"{key} in {unit}: {state}, {want} expected")
            continue
        was = before.get(key)
        old = None if was is None else to_celsius(_number(was[0]), was[1])
        new = _number(state)
        right = from_celsius(old, want)
        if old is None or new is None or right is None:
            continue
        wrong = from_celsius(to_celsius(old, system_unit), want)
        tolerance = TOLERANCE_F if want == FAHRENHEIT else TOLERANCE_F * 5 / 9
        if key in SLOW:
            if abs(new - right) > tolerance:
                problems.append(
                    f"{key} {new} {want}, {right:.2f} {want} expected from {old:.2f} °C"
                )
        elif (
            wrong is not None and abs(wrong - right) > 1e-9 and abs(new - right) >= abs(new - wrong)
        ):
            problems.append(f"{key} {new} {want}, nearer F40's {wrong:.2f} than {right:.2f} {want}")
    return problems


def cutoff_text_problems(placeholders: Mapping[str, Any] | None) -> list[str]:
    """ "Control mode"'s cut-off texts in °F, each as ``CUTOFF_TEXTS_F`` has it."""
    found = placeholders or {}
    return [
        f"{key} {found.get(key)!r}, {text!r} expected"
        for key, text in CUTOFF_TEXTS_F.items()
        if found.get(key) != text
    ]


def saved_changes(entries: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """The fields the journal's settings entries name, each with its last change (``field``,
    ``before``, ``after``, ``unit``), oldest entry first."""
    changes: dict[str, Mapping[str, Any]] = {}
    for entry in entries:
        if entry.get("kind") != "settings":
            continue
        for change in entry.get("changes") or []:
            if isinstance(change, Mapping) and isinstance(change.get("field"), str):
                changes[change["field"]] = change
    return changes


def save_problems(entries: Sequence[Mapping[str, Any]], stored_c: float) -> list[str]:
    """A save in °F as the journal keeps it (``entries``: since the save): the threshold stored at
    ``stored_c`` in °C, with the unit °C; the band, shown unchanged, not changed — or, where it
    was not stored before, stored at its 1 K, with the unit K."""
    changes = saved_changes(entries)
    problems: list[str] = []
    threshold = changes.get(THRESHOLD_FIELD)
    if threshold is None:
        problems.append(f"no journal entry for {THRESHOLD_FIELD}: {sorted(changes)}")
    else:
        after = _number(threshold.get("after"))
        if after is None or abs(after - stored_c) > STORED_SLACK:
            problems.append(
                f"{THRESHOLD_FIELD} stored {threshold.get('after')!r}, {stored_c} expected"
            )
        if threshold.get("unit") != CELSIUS:
            problems.append(f"{THRESHOLD_FIELD} in {threshold.get('unit')!r}, °C expected")
    band = changes.get(BAND_FIELD)
    if band is not None:
        after = _number(band.get("after"))
        if band.get("before") is not None or after is None or abs(after - BAND_K) > STORED_SLACK:
            problems.append(
                f"{BAND_FIELD} changed {band.get('before')!r} → {band.get('after')!r}, "
                "shown unchanged"
            )
        if band.get("unit") != KELVIN:
            problems.append(f"{BAND_FIELD} in {band.get('unit')!r}, K expected")
    return problems
