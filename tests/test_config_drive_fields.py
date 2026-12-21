"""W42 (``plan-w42-mixing-hand-back.md``, added after the code's critique): of a circuit's two
drive fields only the one its drive uses counts as named. The other, hidden in the form, is not
followed in a rename, raises no "entity gone" notice and bars no other field from that entity; a
circuit without the plugin's mixing valve that still stores both has neither count."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import named_entities, rename_entity

USED_VALVE = "valve.used_mixer"
USED_TARGET = "number.used_target"
HIDDEN_VALVE = "valve.old_mixer"
HIDDEN_TARGET = "number.old_target"


def circuit(drive: str, **more: Any) -> dict[str, Any]:
    """A mixing circuit that still stores both drive fields, as the form leaves a hidden one."""
    return {
        "id": "floor",
        "control": "mixing_valve",
        "max_flow": 40.0,
        "flow_entity": "sensor.floor_mixed",
        "mixing_target": "fixed",
        "mixing_temperature": 30.0,
        "mixing_drive": drive,
        "mixing_valve_entity": USED_VALVE if drive == "position" else HIDDEN_VALVE,
        "mixing_target_entity": USED_TARGET if drive == "target" else HIDDEN_TARGET,
    } | more


def options_of(*circuits: dict[str, Any]) -> dict[str, Any]:
    return {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "circuits": list(circuits),
    }


def test_a_position_valve_names_its_valve_field_only() -> None:
    named = named_entities(options_of(circuit("position")))
    assert named[USED_VALVE] == ("circuits.floor.mixing_valve_entity",)
    assert HIDDEN_TARGET not in named


def test_a_controller_names_its_target_field_only() -> None:
    named = named_entities(options_of(circuit("target")))
    assert named[USED_TARGET] == ("circuits.floor.mixing_target_entity",)
    assert HIDDEN_VALVE not in named


@pytest.mark.parametrize(
    ("drive", "used", "hidden"),
    [("position", USED_VALVE, HIDDEN_TARGET), ("target", USED_TARGET, HIDDEN_VALVE)],
)
def test_a_rename_of_the_hidden_one_is_not_followed_and_the_used_one_is(
    drive: str, used: str, hidden: str
) -> None:
    options = options_of(circuit(drive))
    before = copy.deepcopy(options)
    assert rename_entity(options, hidden, "number.renamed") == options  # nothing changed
    assert options == before  # the stored options are never touched
    renamed = rename_entity(options, used, "number.renamed")
    [found] = renamed["circuits"]
    field = "mixing_valve_entity" if drive == "position" else "mixing_target_entity"
    other = "mixing_target_entity" if drive == "position" else "mixing_valve_entity"
    assert found[field] == "number.renamed"
    assert found[other] == hidden  # the hidden one stays as stored


@pytest.mark.parametrize("control", ["unmixed_shared", "through_boiler", "separate", None])
@pytest.mark.parametrize("drive", ["position", "target"])
def test_a_circuit_without_the_plugin_s_mixing_valve_names_neither_field(
    control: str | None, drive: str
) -> None:
    stored = circuit(drive)
    if control is None:
        del stored["control"]
    else:
        stored["control"] = control
    options = options_of(stored)
    named = named_entities(options)
    for entity in (USED_VALVE, USED_TARGET, HIDDEN_VALVE, HIDDEN_TARGET):
        assert entity not in named, entity
        assert rename_entity(options, entity, "number.renamed") == options, entity


def test_the_other_fields_of_such_a_circuit_are_still_named() -> None:
    """Only the two drive fields are in question: the circuit's own sensor is named as before."""
    named = named_entities(options_of(circuit("position", control="separate")))
    assert named["sensor.floor_mixed"] == ("circuits.floor.flow_entity",)


def test_two_circuits_each_name_their_own_used_field() -> None:
    wall = circuit("target", id="wall") | {"mixing_target_entity": "number.wall_target"}
    named = named_entities(options_of(circuit("position"), wall))
    assert named[USED_VALVE] == ("circuits.floor.mixing_valve_entity",)
    assert named["number.wall_target"] == ("circuits.wall.mixing_target_entity",)
    assert HIDDEN_TARGET not in named
    assert HIDDEN_VALVE not in named


def test_the_same_entity_in_the_used_field_of_one_and_the_hidden_one_of_another() -> None:
    """A hidden field naming the entity another circuit uses: only the used one counts."""
    first = circuit("position")
    second = circuit("target", id="wall") | {"mixing_valve_entity": USED_VALVE}
    named = named_entities(options_of(first, second))
    assert named[USED_VALVE] == ("circuits.floor.mixing_valve_entity",)


@pytest.mark.parametrize("drive", [None, 5, "", "gremlins", ["position"], True])
def test_a_drive_of_another_shape_is_no_crash(drive: Any) -> None:
    options = options_of(circuit("position") | {"mixing_drive": drive})
    named_entities(options)  # whatever it reads, it does not raise
    rename_entity(options, USED_VALVE, "number.renamed")
    rename_entity(options, HIDDEN_TARGET, "number.renamed")


@pytest.mark.parametrize("circuits", ["text", 5, [None], [5], [{"control": "mixing_valve"}]])
def test_a_circuit_of_another_shape_is_no_crash(circuits: Any) -> None:
    options = {"signals": {"flame": "binary_sensor.flame"}, "circuits": circuits}
    assert named_entities(options)["binary_sensor.flame"] == ("signals.flame",)
    rename_entity(options, USED_VALVE, "number.renamed")
