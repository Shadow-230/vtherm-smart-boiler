"""W68 guard: each value a settings form starts from is the default "Boiler settings" tells.

The tool told the wrong default for the limit's wait in a house with a relay: 2 minutes, where its
form starts from 10. Two places worked the same number out, and nothing held them together. So, in
four houses — valves only, one room with a relay, every room on a relay with no valve at all, and
valves with a relay outside the boiler on purpose — with nothing stored for the fields, every form
of every item of the options menu the house offers is opened as a user opens it
(``guards_forms.walk_forms``), and each field's start value is put beside the default the tool
tells for it. What a tick or a list reveals — the limit's numbers, the least pause's minutes — is
read as the form then shows it.

A field that cannot be compared is in one of the lists below with its reason: a form that only
suggests a value (the tool tells no default), a field the catalogue does not know, a default the
tool tells for a field the form leaves empty. A field that turns up in none of them, and a
disagreement, fail: a form or a setting added later is looked at by the walk, and a person decides.

Written from the plan and the interfaces, not from the code.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM, UnitSystem

from custom_components.vtherm_smart_boiler.config_flow import SETTINGS, Setting

from .guard_support import ALARM_ONLY, HOLD_AND_ALARM
from .guards_forms import Shown, Walk, walk_forms
from .guards_support import ask_tools, expose_all
from .test_control import Rig, add_current_entry, rig, set_up  # noqa: F401
from .valve_guard_house import relay_room, valve_room
from .valve_hold_support import house as house_options
from .valve_hold_support import regulated, vt

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# A form's choice the tool tells as the value stored.
AS_STORED = {ALARM_ONLY: False, HOLD_AND_ALARM: True}

# Forms that start from a value the tool tells no default for, by step and field: the form suggests
# a value the user is to confirm or change, or starts from what the house says, and the catalogue
# holds none. Each with why.
_IN_FORCE = (
    "shown once a choice is answered that the house has not made (a circuit with a mixing valve or "
    "of its own): the tool tells a circuit's defaults only for what is in force in it"
)
_SUGGESTED = (
    "the form suggests what the house itself says (its gateway, its signals, its rooms) and the "
    "user confirms it; the catalogue has no default of its own for it"
)
FORM_ONLY: dict[tuple[str, str], str] = {
    ("circuit", "mixing_drive"): _IN_FORCE,
    ("circuit", "mixing_target"): _IN_FORCE,
    ("circuit", "water_excess"): _IN_FORCE,
    ("connection", "connection"): _SUGGESTED,
    ("connection", "technology"): _SUGGESTED,
    ("connection", "type"): _SUGGESTED,
    ("mode", "control_mode"): "suggested by what the house can do (modes_offered); the catalogue "
    "holds no default, and the tool tells none",
}
# Fields of a form the catalogue does not list at all, by step and field, each with why.
NOT_IN_CATALOGUE: dict[tuple[str, str], str] = {
    ("level", "restore_defaults"): "a button that acts, not a setting",
    ("mode", "control_on"): "told by the tool as its own row, 'control_on', by its state",
}
# A default the tool tells for a field whose form starts empty, by step and field, each with why.
TOOL_ONLY: dict[tuple[str, str], str] = {
    ("circuit", "max_flow"): "an optional field that starts empty: where it stays so, the plugin's "
    "own highest water applies, which the tool tells as the default",
}
# Forms not walked as a house's own, with why.
NO_HOUSE_YET = {"add_circuit": "a circuit not there yet: the tool tells none of its fields"}


async def relay_outside(rig: Rig) -> dict[str, Any]:
    """Options with a relay room the user put outside the boiler on purpose."""
    found = house_options(rig, "advanced")
    found["circuits"] = [
        {**found["circuits"][0], "outside_boiler": [rig.zones.entities["kitchen"]]}
    ]
    return found


async def valves_only(rig: Rig) -> dict[str, Any]:
    regulated(rig, "living", 60)
    valve_room(rig, "bath", 0, asks=False)
    return house_options(rig, "advanced")


async def one_relay_room(rig: Rig) -> dict[str, Any]:
    relay_room(rig, "living", "off")
    return house_options(rig, "advanced")


async def mixed(rig: Rig) -> dict[str, Any]:
    regulated(rig, "living", 60)
    valve_room(rig, "bath", 0, asks=False)
    relay_room(rig, "kitchen", "off", asks=False)
    return await relay_outside(rig)


async def every_room_on_a_relay(rig: Rig) -> dict[str, Any]:
    """Every room on a relay, no valve at all."""
    relay_room(rig, "living", "off")
    relay_room(rig, "kitchen", "off", asks=False)
    relay_room(rig, "bath", "off", asks=False)
    return house_options(rig, "advanced")


HOUSES = {
    "valves_only": valves_only,
    "one_room_with_a_relay": one_relay_room,
    "every_room_on_a_relay": every_room_on_a_relay,
    "mixed_with_a_relay_outside_the_boiler": mixed,
}
SYSTEMS = {"metric": METRIC_SYSTEM, "us": US_CUSTOMARY_SYSTEM}


def place_of(form: Shown) -> int | None:
    """A circuit's place in the options, from the menu item that opened its form."""
    last = form.path[-1] if form.path else ""
    if last.startswith("circuit_") and last.removeprefix("circuit_").isdigit():
        return int(last.removeprefix("circuit_"))
    return None


def catalogue_of(form: Shown, key: str) -> list[Setting]:
    """The catalogue's settings this form's field is."""
    return [
        setting
        for setting in SETTINGS
        if setting.step == form.step and setting.field.rsplit(".", 1)[-1] == key
    ]


def told_names(setting: Setting, place: int | None) -> str:
    """The name the tool tells a setting under: a circuit's field by its place."""
    if setting.field.startswith("circuits.") and place is not None:
        return f"circuits.{place}.{setting.field.removeprefix('circuits.')}"
    return setting.field


def same(form_value: Any, told: Any, unit: Any = None) -> bool:
    """Whether a form's start value and the default the tool tells are one value: a number within
    the tool's rounding, a choice of the form as the value it stores, anything else as it is. In
    °F a form stands on whole degrees and, left as shown, keeps the exact default
    (``config_flow.answers_in_own_units``): there within half a degree."""
    if isinstance(form_value, str) and form_value in AS_STORED:
        form_value = AS_STORED[form_value]
    if isinstance(form_value, bool) or isinstance(told, bool):
        return form_value is told
    if isinstance(form_value, int | float) and isinstance(told, int | float):
        within = 0.5 if unit == "°F" else 0.01
        return abs(float(form_value) - float(told)) <= within + 1e-9
    return bool(form_value == told)


def tool_rows(answer: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every setting the tool tells, by its field: its default, and whether it is stored."""
    return {row["field"]: row for group in answer["groups"] for row in group["settings"]}


def empty(value: Any) -> bool:
    """A form that starts with nothing in a field: no value, an empty list or text."""
    return value is None or value == [] or value == ""


def compare(walk: Walk, told: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """What each form field's start value and the tool's default make of each other. A field the
    house stores shows what is stored and is no start value: left out."""
    found: dict[str, list[str]] = {
        "agree": [],
        "disagree": [],
        "stored": [],
        "form_only": [],
        "not_in_catalogue": [],
        "tool_only": [],
    }
    for form, key, value in walk.starts():
        if form.path and form.path[0] in NO_HOUSE_YET:
            continue
        where = f"{'/'.join(form.path)}:{form.step}.{key}"
        settings = catalogue_of(form, key)
        if not settings:
            found["not_in_catalogue"].append(f"{form.step}.{key}")
            continue
        rows = [told[name] for s in settings if (name := told_names(s, place_of(form))) in told]
        if any(row.get("source") != "default" for row in rows):
            found["stored"].append(where)
            continue
        if not rows:
            if not empty(value):
                found["form_only"].append(f"{form.step}.{key}")
            continue
        if empty(value):
            found["tool_only"].append(f"{form.step}.{key}")
            continue
        if any(same(value, row["default"], row["unit"]) for row in rows):
            found["agree"].append(where)
        else:
            tells = [row["default"] for row in rows]
            found["disagree"].append(f"{where}: form {value!r}, tool {tells!r}")
    return found


async def built(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, make: Any, system: UnitSystem
) -> tuple[Walk, dict[str, dict[str, Any]]]:
    vt(monkeypatch, "14.0.0")
    rig.hass.config.units = system
    options = await make(rig)
    entry = add_current_entry(rig, options)
    await set_up(rig, entry)
    await expose_all(rig)
    # A form the house's own values do not pass (the gateway's entry is no real one here) ends its
    # chain; its own fields were read before it was answered.
    walk = await walk_forms(rig)
    return walk, tool_rows((await ask_tools(rig))["settings"])


@pytest.mark.parametrize("system", list(SYSTEMS))
@pytest.mark.parametrize("house", list(HOUSES))
async def test_each_start_value_of_a_form_is_the_default_the_tool_tells(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, house: str, system: str
) -> None:
    walk, told = await built(rig, monkeypatch, HOUSES[house], SYSTEMS[system])
    found = compare(walk, told)
    problems: list[str] = []
    if found["disagree"]:
        problems.append("a form starts from one value, the tool tells another:")
        problems += found["disagree"]
    for kind, known in (
        ("form_only", FORM_ONLY),
        ("not_in_catalogue", NOT_IN_CATALOGUE),
        ("tool_only", TOOL_ONLY),
    ):
        unknown = sorted({name for name in found[kind] if tuple(name.split(".", 1)) not in known})
        if unknown:
            problems += [f"{kind}: fields with no reason listed:", *unknown]
    assert not problems, "\n".join(problems)
    assert len(found["agree"]) >= 10, found  # the walk finds the forms' fields
    # The fields of the features added since 0.3.3, which a choice reveals, are compared too.
    for field_name in ("valve_guard_wait_min", "valve_guard_start", "least_pause_min"):
        assert any(f"mode.{field_name}" in name for name in found["agree"]), field_name


@pytest.mark.parametrize(
    ("house", "wait"),
    [
        ("valves_only", 2),
        ("one_room_with_a_relay", 10),
        ("every_room_on_a_relay", 10),
        ("mixed_with_a_relay_outside_the_boiler", 10),
    ],
)
async def test_the_limits_wait_is_ten_where_a_room_has_a_relay_else_two_on_both_sides(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, house: str, wait: int
) -> None:
    """The form starts from the same wait the tool tells as its default: 10 minutes where a room
    has a relay — every room on one, with no valve at all, included —, else 2."""
    walk, told = await built(rig, monkeypatch, HOUSES[house], METRIC_SYSTEM)
    starts = [
        value
        for form, key, value in walk.starts()
        if form.step == "mode" and key == "valve_guard_wait_min"
    ]
    assert starts, "the form never showed the wait"
    assert set(starts) == {wait}
    assert told["control.valve_guard_wait_min"]["default"] == wait
