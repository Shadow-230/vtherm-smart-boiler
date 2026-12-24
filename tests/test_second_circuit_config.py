"""W32, step 10 (R6.3), the settings side: a circuit "mixed through the boiler" as the options store
it, as control reads it, and what refuses it — each connection that cannot set it with its own
reason, on EMS-ESP the question of the boiler's control unit, two such circuits, an entity missing,
of the wrong kind or given twice, a floor without its highest water, water not chosen. Written from
the plan ("What stays refused", R6.3) and the interface sheet, not from the code.

The options are written by hand here, as a hand edit or an earlier version's would leave them.
"""

from __future__ import annotations

import copy
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import (
    EntryConfig,
    named_entities,
    rename_entity,
)
from custom_components.vtherm_smart_boiler.config_flow import options_blockers
from custom_components.vtherm_smart_boiler.control import RUNTIME_BLOCKERS
from custom_components.vtherm_smart_boiler.control_config import (
    CONFIG_BLOCKERS,
    circuit_blockers,
    config_blockers,
)
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Installation,
    SecondDevice,
)
from custom_components.vtherm_smart_boiler.core.water import Mixer, WaterChoice
from custom_components.vtherm_smart_boiler.websocket_api import asks_excess, own_water_view

TRANSLATIONS = Path(__file__).resolve().parents[1] / (
    "custom_components/vtherm_smart_boiler/translations"
)
HELPER = "input_boolean.vt_central_boiler"
SECOND, SWITCH = "number.ch2_flow", "switch.ch2"
PRESENT, ACTIVE = "binary_sensor.ch2_present", "binary_sensor.ch2_active"
READ_BACK = "sensor.ch2_flow_shown"

STRAIGHT = {
    "id": "rad",
    "name": "Upstairs",
    "control": "unmixed_shared",
    "unmixed_underfloor": "no",
    "zones": ["climate.living"],
}
# A circuit the boiler mixes with a floor on it, answered in full for both devices.
FLOOR = {
    "id": "floor",
    "name": "Ground floor",
    "control": "through_boiler",
    "zones": ["climate.bath"],
    "underfloor": ["climate.bath"],
    "max_flow": 40,
    "water_choice": "fixed",
    "water_temperature": 32,
    "second_setpoint": SECOND,
    "second_switch": SWITCH,
}
ON_ESPHOME = {"second_present": PRESENT, "second_active": ACTIVE}
ON_EMS_ESP = {"boiler_controls_circuit": "no"}
ENTITY = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_flow",
    "write_type": "held",
    "hand_back": "value",
    "hand_back_value": 50,
    "hand_back_value_effect": "own_control",
    "confirmed_entity": "sensor.boiler_flow_setpoint",
    "topology": "virtual",
}
CONTROL: dict[str, dict[str, Any]] = {
    "esphome": ENTITY
    | {"ch_entity": "switch.ch_enable", "ch_write_type": "held", "esphome_safe_start": True},
    "ems_esp": ENTITY
    | {"write_type": "expiring", "hand_back": "timeout", "confirmed_entity": "number.boiler_flow"},
    "opentherm_gw": {
        "write_path": "opentherm_gw",
        "gateway_id": "otgw",
        "confirmed_entity": "sensor.otgw_control_setpoint",
        "topology": "gateway_standalone",
        "thermostat_kind": "none",
    },
    "otgw_mqtt": {
        "write_path": "otgw_mqtt",
        "mqtt_top": "OTGW",
        "mqtt_node": "otgw",
        "confirmed_entity": "sensor.otgw_control_setpoint",
        "topology": "gateway_standalone",
        "thermostat_kind": "none",
    },
    # DIYLess, and any other number the user picks.
    "other_entity": ENTITY | {"ch_entity": "switch.ch_enable", "ch_write_type": "held"},
    "boiler_module": ENTITY | {"ch_entity": "switch.ch_enable", "ch_write_type": "held"},
    "relay": {
        "write_path": "relay",
        "relay_entity": "switch.boiler_relay",
        "relay_is_separate_contact": True,
    },
}
GATEWAY = "second_circuit_gateway_faulty"
NOT_SETTABLE = "second_circuit_not_settable"
NOT_ANSWERED = "second_circuit_control_unit_not_answered"
CONTROL_UNIT = "second_circuit_control_unit"
TWO = "second_circuit_two"
ENTITIES = "second_circuit_entities"
WITHOUT_MAX = "second_circuit_without_max_flow"
NOT_PRESENT = "second_circuit_not_present"
FLOOR_NOT_SAID = "second_circuit_floor_not_answered"
INCOMPLETE = "circuit_water_incomplete"
SECOND_BLOCKERS = {
    GATEWAY, NOT_SETTABLE, NOT_ANSWERED, CONTROL_UNIT, TWO, ENTITIES, WITHOUT_MAX, FLOOR_NOT_SAID,
}  # fmt: skip


def house(connection: str, *circuits: dict[str, Any], **control: Any) -> dict[str, Any]:
    """The options of a house on ``connection``: the radiators on circuit 1, then ``circuits``."""
    return {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "boiler": {
            "class": "on_off" if connection == "relay" else "flow_setpoint",
            "dhw": "combi",
            "connection": connection,
            "control_mode": "on_off" if connection == "relay" else "full",
        },
        "circuits": [copy.deepcopy(c) for c in (STRAIGHT, *circuits)],
        "control": CONTROL[connection]
        | {"curve": {"slope": 1.2}, "vt_boiler_helper": HELPER}
        | control,
    }


def floor(connection: str, **changes: Any) -> dict[str, Any]:
    """The second circuit answered for ``connection``; ``None`` in ``changes`` drops a field."""
    own = {"esphome": ON_ESPHOME, "ems_esp": ON_EMS_ESP}.get(connection, {})
    return {k: v for k, v in (FLOOR | own | changes).items() if v is not None}


def complete(connection: str, **changes: Any) -> dict[str, Any]:
    return house(connection, floor(connection, **changes))


def blockers(options: dict[str, Any]) -> list[str]:
    found = options_blockers(options)
    assert found is not None
    return found


def second_of(options: dict[str, Any]):
    return EntryConfig.from_options(options).control.second


BOTH = pytest.mark.parametrize("connection", ["esphome", "ems_esp"])


# --- what works ---


@BOTH
def test_a_complete_circuit_is_refused_by_nothing_and_read_for_its_device(connection: str) -> None:
    options = complete(connection)
    assert blockers(options) == []
    second = second_of(options)
    assert second is not None
    assert second.circuit_id == "floor"
    assert second.device is SecondDevice(connection)
    assert (second.setpoint, second.switch, second.maximum) == (SECOND, SWITCH, 40.0)
    assert second.pump_with_setpoint is True  # not answered: the cautious one
    expected = (PRESENT, ACTIVE) if connection == "esphome" else (None, None)
    assert (second.present, second.active) == expected


def test_over_esphome_the_read_back_may_be_a_sensor_or_the_number_itself() -> None:
    for read_back in (None, READ_BACK, SECOND):
        options = complete("esphome", second_read_back=read_back)
        assert blockers(options) == []
        second = second_of(options)
        assert second is not None
        assert second.read_back == read_back


def test_on_ems_esp_what_esphome_alone_reads_is_never_read() -> None:
    options = complete(
        "ems_esp", second_present=PRESENT, second_active=ACTIVE, second_read_back=READ_BACK
    )
    assert blockers(options) == []
    second = second_of(options)
    assert second is not None
    assert (second.present, second.active, second.read_back) == (None, None, None)


def test_without_a_floor_it_needs_no_highest_water_and_may_take_the_main_curve() -> None:
    """Said so: no room of it is marked underfloor, and "no" to the question of a floor."""
    radiators = {"underfloor": None, "max_flow": None, "water_choice": "main_curve"}
    for connection in ("esphome", "ems_esp"):
        options = complete(connection, unmixed_underfloor="no", **radiators)
        assert blockers(options) == []
        second = second_of(options)
        assert second is not None
        assert second.maximum is None


# --- a floor VT does not mark ---


@BOTH
@pytest.mark.parametrize("answer", [None, "", "maybe", "No", False, True, 0, ["no"], math.nan])
def test_not_said_whether_it_feeds_a_floor_is_refused_and_names_the_circuit(
    connection: str, answer: Any
) -> None:
    """The reason of its own, with or without rooms and a highest water: loops may have no room in
    VT, and a wrong guess would send them a radiator's water."""
    for rooms in (["climate.bath"], []):
        options = complete(connection, underfloor=None, zones=rooms, unmixed_underfloor=answer)
        assert blockers(options) == [FLOOR_NOT_SAID]
        assert EntryConfig.from_options(options).blocker_circuits(FLOOR_NOT_SAID) == "Ground floor"


@BOTH
def test_a_floor_said_with_no_room_marked_needs_what_a_marked_one_needs(connection: str) -> None:
    said = {"underfloor": None, "unmixed_underfloor": "yes"}
    options = complete(connection, **said)
    assert blockers(options) == []
    second = second_of(options)
    assert second is not None
    assert second.maximum == 40.0
    assert blockers(complete(connection, **said, max_flow=None)) == [WITHOUT_MAX]
    assert INCOMPLETE in blockers(complete(connection, **said, water_choice="main_curve"))


@BOTH
@pytest.mark.parametrize("answer", ["no", None, "maybe"])
def test_a_room_marked_underfloor_is_a_floor_whatever_the_answer(
    connection: str, answer: Any
) -> None:
    """The two contradicting each other: the cautious one counts."""
    assert blockers(complete(connection, unmixed_underfloor=answer)) == []
    without = complete(connection, unmixed_underfloor=answer, max_flow=None)
    assert blockers(without) == [WITHOUT_MAX]
    main = complete(connection, unmixed_underfloor=answer, water_choice="main_curve")
    assert INCOMPLETE in blockers(main)


def test_on_ems_esp_a_circuit_of_the_control_unit_is_not_asked_of_a_floor() -> None:
    for answer, blocker in (("yes", CONTROL_UNIT), (None, NOT_ANSWERED)):
        options = complete("ems_esp", underfloor=None, boiler_controls_circuit=answer)
        assert blockers(options) == [blocker]


def test_over_esphome_its_water_is_a_value_of_its_own_and_on_ems_esp_the_boiler_s_to_ask_for() -> (
    None
):
    for connection, own in (("esphome", True), ("ems_esp", False)):
        control = EntryConfig.from_options(complete(connection)).control.loop.control
        [group] = control.own_water
        assert group.mixer is Mixer.BOILER
        assert group.own_setpoint is own
        assert (group.choice, group.fixed, group.highest) == (WaterChoice.FIXED, 32.0, 40.0)
        assert group.zones == frozenset({"climate.bath"})
        # The floor's highest water never caps circuit 1 before the boiler's own mixer.
        assert control.circuit_max is None or control.circuit_max > 40.0


@pytest.mark.parametrize(("stored", "excess"), [(None, 5.0), (0, 0.0), (8, 8.0)])
def test_on_ems_esp_the_excess_is_the_circuit_s_own_or_5(stored: Any, excess: float) -> None:
    options = complete("ems_esp", water_excess=stored)
    [group] = EntryConfig.from_options(options).control.loop.control.own_water
    assert group.excess == excess
    assert group.takes_excess is True


@pytest.mark.parametrize("wrong", [-1, 99, "warm", math.nan, True, [5]])
def test_a_stored_excess_that_cannot_be_used_is_the_first_value(wrong: Any) -> None:
    [group] = EntryConfig.from_options(
        complete("ems_esp", water_excess=wrong)
    ).control.loop.control.own_water
    assert group.excess == 5.0


def test_over_esphome_a_stored_excess_is_never_in_force() -> None:
    config = EntryConfig.from_options(complete("esphome", water_excess=15))
    [group] = config.control.loop.control.own_water
    assert group.takes_excess is False
    circuit = config.installation.circuits[1]
    assert asks_excess(circuit, config.control) is False
    view = own_water_view(circuit, config.installation, asks_excess(circuit, config.control))
    assert "water_excess" not in view  # the page shows none either
    ems = EntryConfig.from_options(complete("ems_esp", water_excess=15))
    assert asks_excess(ems.installation.circuits[1], ems.control) is True


@pytest.mark.parametrize(
    ("answer", "with_setpoint"),
    [("yes", True), ("no", False), (None, True), ("No", True), ("", True), (False, True)],
)
def test_the_pump_s_question_unanswered_or_unknown_is_yes(answer: Any, with_setpoint: bool) -> None:
    second = second_of(complete("ems_esp", second_pump_with_setpoint=answer))
    assert second is not None
    assert second.pump_with_setpoint is with_setpoint


# --- what each connection says ---


@pytest.mark.parametrize(
    ("connection", "blocker"),
    [
        ("opentherm_gw", GATEWAY),
        ("otgw_mqtt", GATEWAY),
        ("other_entity", NOT_SETTABLE),  # DIYLess, or a number the user picks
        ("boiler_module", NOT_SETTABLE),
        ("relay", NOT_SETTABLE),
    ],
)
@pytest.mark.parametrize("answered", [True, False])
def test_a_connection_that_cannot_set_it_says_so_and_nothing_else_of_it(
    connection: str, blocker: str, answered: bool
) -> None:
    second = floor("esphome") if answered else {"id": "floor", "control": "through_boiler"}
    options = house(connection, second | {"name": "Ground floor", "zones": ["climate.bath"]})
    found = blockers(options)
    assert found == [blocker]
    assert second_of(options) is None  # nothing is ever set through it
    config = EntryConfig.from_options(options)
    assert config.blocker_circuits(blocker) == "Ground floor"


@pytest.mark.parametrize(
    ("answer", "blocker"),
    [
        (None, NOT_ANSWERED),
        ("", NOT_ANSWERED),
        ("maybe", NOT_ANSWERED),
        ("No", NOT_ANSWERED),
        (False, NOT_ANSWERED),
        (["no"], NOT_ANSWERED),
        ("yes", CONTROL_UNIT),
    ],
)
def test_on_ems_esp_the_control_unit_unanswered_or_yes_is_refused(
    answer: Any, blocker: str
) -> None:
    options = complete("ems_esp", boiler_controls_circuit=answer)
    assert blockers(options) == [blocker]
    assert second_of(options) is None


def test_a_control_unit_that_runs_it_asks_no_water_of_it() -> None:
    options = house(
        "ems_esp",
        {"id": "floor", "control": "through_boiler", "zones": ["climate.bath"]}
        | {"boiler_controls_circuit": "yes", "underfloor": ["climate.bath"]},
    )
    assert INCOMPLETE not in blockers(options)
    assert CONTROL_UNIT in blockers(options)


def test_esphome_never_asks_of_a_control_unit() -> None:
    for answer in (None, "yes", "maybe"):
        assert blockers(complete("esphome", boiler_controls_circuit=answer)) == []


# --- partial and mixed-up answers ---


@BOTH
def test_two_such_circuits_are_refused_and_both_named(connection: str) -> None:
    other = floor(connection, id="hall", name="Hall", zones=["climate.hall"], underfloor=None)
    other |= {"second_setpoint": "number.ch3_flow", "second_switch": "switch.ch3"}
    options = house(connection, floor(connection), other)
    assert TWO in blockers(options)
    assert second_of(options) is None  # neither is set
    config = EntryConfig.from_options(options)
    assert config.blocker_circuits(TWO) == "Ground floor, Hall"


@pytest.mark.parametrize(
    ("connection", "missing"),
    [
        ("esphome", "second_setpoint"),
        ("esphome", "second_switch"),
        ("esphome", "second_present"),
        ("esphome", "second_active"),
        ("ems_esp", "second_setpoint"),
        ("ems_esp", "second_switch"),
    ],
)
def test_an_entity_missing_is_refused(connection: str, missing: str) -> None:
    for empty in (None, "", 7, ["number.x"]):
        options = complete(connection, **{missing: empty})
        assert blockers(options) == [ENTITIES], empty
        assert second_of(options) is None


@pytest.mark.parametrize(
    ("connection", "field", "wrong"),
    [
        ("esphome", "second_setpoint", "sensor.ch2_flow"),
        ("esphome", "second_setpoint", "climate.bath"),
        ("ems_esp", "second_setpoint", SWITCH),
        ("esphome", "second_switch", "number.ch2_enable"),
        ("ems_esp", "second_switch", "binary_sensor.pump"),
        ("esphome", "second_present", "sensor.ch2_present"),
        ("esphome", "second_active", "number.ch2_active"),
        ("esphome", "second_active", "no entity id"),
    ],
)
def test_an_entity_of_the_wrong_kind_is_refused(connection: str, field: str, wrong: str) -> None:
    options = complete(connection, **{field: wrong})
    assert ENTITIES in blockers(options)
    assert second_of(options) is None


def test_the_setpoint_and_the_switch_mixed_up_are_refused() -> None:
    for connection in ("esphome", "ems_esp"):
        options = complete(connection, second_setpoint=SWITCH, second_switch=SECOND)
        assert ENTITIES in blockers(options)
        assert second_of(options) is None


@pytest.mark.parametrize(
    "twice",
    [
        {"second_present": ACTIVE},
        {"second_active": SWITCH},
        {"second_present": SWITCH},
        {"second_read_back": SWITCH},
        {"second_read_back": ACTIVE},
    ],
)
def test_one_entity_in_two_fields_is_refused(twice: dict[str, str]) -> None:
    options = complete("esphome", **twice)
    assert ENTITIES in blockers(options)
    assert second_of(options) is None


@pytest.mark.parametrize(
    ("connection", "changes"),
    [
        ("esphome", {"second_setpoint": "number.boiler_flow"}),  # circuit 1's own setpoint
        ("ems_esp", {"second_setpoint": "number.boiler_flow"}),
        ("esphome", {"second_switch": "switch.ch_enable"}),  # circuit 1's heating switch
        ("esphome", {"second_read_back": "sensor.boiler_flow_setpoint"}),  # its read-back
        ("esphome", {"second_read_back": "sensor.flow"}),  # the boiler's flow
        ("esphome", {"second_active": "binary_sensor.flame"}),  # a boiler signal
    ],
)
def test_an_entity_of_another_role_is_refused(connection: str, changes: dict[str, str]) -> None:
    """Never circuit 2's water into circuit 1's setpoint, nor the reverse."""
    assert ENTITIES in blockers(complete(connection, **changes))


@pytest.mark.parametrize("key", ["flow_entity", "return_entity"])
def test_a_read_back_that_is_another_circuit_s_sensor_is_refused(key: str) -> None:
    """The form refuses it; a hand edit brings it in all the same. A sensor that measures another
    circuit's water never shows this circuit's setpoint."""
    options = complete("esphome", second_read_back="sensor.upstairs_water")
    options["circuits"][0] = options["circuits"][0] | {key: "sensor.upstairs_water"}
    assert ENTITIES in blockers(options)


@pytest.mark.parametrize("key", ["flow_entity", "return_entity"])
def test_a_read_back_that_is_the_circuit_s_own_sensor_is_refused(key: str) -> None:
    """The water measured there is not the setpoint its device holds."""
    options = complete("esphome", second_read_back="sensor.floor_water")
    options["circuits"][1] = options["circuits"][1] | {key: "sensor.floor_water"}
    assert ENTITIES in blockers(options)
    options["circuits"][1] = options["circuits"][1] | {key: "sensor.floor_other"}
    assert blockers(options) == []


def test_sensors_of_the_circuits_beside_the_read_back_block_nothing() -> None:
    """Each circuit with a flow and a return sensor of its own, none of them the read-back."""
    options = complete("esphome", second_read_back=READ_BACK)
    for number, circuit in enumerate(options["circuits"]):
        circuit |= {"flow_entity": f"sensor.f{number}", "return_entity": f"sensor.r{number}"}
    assert blockers(options) == []


@pytest.mark.parametrize("connection", ["esphome", "ems_esp", "opentherm_gw", "other_entity"])
def test_a_return_sensor_that_circuit_1_reads_back_too_blocks_nothing_as_before(
    connection: str,
) -> None:
    """Only circuit 2's read-back is refused as a circuit's return sensor: a house that runs today
    with its boiler's read-back there goes on running, with a second circuit or without."""
    options = house(connection)
    read_back = options["control"]["confirmed_entity"]
    options["circuits"][0]["return_entity"] = read_back
    assert blockers(options) == []
    if connection in ("esphome", "ems_esp"):
        options = complete(connection)
        options["circuits"][0]["return_entity"] = options["control"]["confirmed_entity"]
        assert blockers(options) == []


def test_a_return_sensor_that_is_a_signal_too_blocks_nothing_as_before() -> None:
    options = complete("esphome", second_read_back=READ_BACK)
    options["signals"]["return"] = "sensor.back"
    options["circuits"][0]["return_entity"] = "sensor.back"
    assert blockers(options) == []


@pytest.mark.parametrize("number", [0, 1, 2])
def test_every_circuit_s_return_sensor_is_refused_as_the_second_s_read_back_by_name(
    number: int,
) -> None:
    """Circuit 1's, its own and a third circuit's; the blocker names the circuit concerned."""
    other = {"id": "hall", "name": "Hall", "control": "separate", "zones": ["climate.hall"]}
    options = house("esphome", floor("esphome", second_read_back="sensor.back"), other)
    options["circuits"][number]["return_entity"] = "sensor.back"
    assert ENTITIES in blockers(options)
    assert "read_back_in_another_role" not in blockers(options)
    config = EntryConfig.from_options(options)
    assert "Ground floor" in config.blocker_circuits(ENTITIES)


def test_return_sensors_given_to_the_rules_concern_the_second_circuit_alone() -> None:
    config = EntryConfig.from_options(complete("esphome", second_read_back=READ_BACK))

    def found(*returns: str) -> list[str]:
        return config_blockers(
            config.control, config.installation, signals=config.signals, returns=returns
        )

    assert found() == []
    # Circuit 1's read-back and heating switch, a boiler signal, a sensor nobody else names.
    assert found("sensor.boiler_flow_setpoint", "switch.ch_enable", "sensor.flow", "sensor.x") == []
    assert found(READ_BACK) == [ENTITIES]


def test_on_ems_esp_a_read_back_left_from_esphome_blocks_no_other_circuit_s_sensor() -> None:
    """It is never read there, so it is nobody's."""
    options = complete("ems_esp", second_read_back="sensor.upstairs_water")
    options["circuits"][0] = options["circuits"][0] | {"flow_entity": "sensor.upstairs_water"}
    assert blockers(options) == []


def test_an_entity_another_circuit_is_driven_through_is_refused() -> None:
    mixing = {
        "id": "hall",
        "control": "mixing_valve",
        "zones": ["climate.hall"],
        "max_flow": 45,
        "flow_entity": "sensor.hall_mixed",
        "mixing_target": "fixed",
        "mixing_temperature": 35,
        "mixing_drive": "target",
        "mixing_target_entity": SECOND,
    }
    assert ENTITIES in blockers(house("esphome", floor("esphome"), mixing))


@BOTH
def test_a_floor_without_its_highest_water_is_refused(connection: str) -> None:
    options = complete(connection, max_flow=None)
    assert blockers(options) == [WITHOUT_MAX]


@BOTH
@pytest.mark.parametrize(
    "water",
    [
        {"water_choice": None},
        {"water_choice": "lukewarm"},
        {"water_temperature": None},
        {"water_choice": "own_curve"},  # no slope; the temperature beside it does not help
        {"water_choice": "main_curve"},  # the radiators' water for a floor
    ],
)
def test_water_not_chosen_in_full_is_refused(connection: str, water: dict[str, Any]) -> None:
    options = complete(connection, **water)
    found = blockers(options)
    assert INCOMPLETE in found
    assert EntryConfig.from_options(options).blocker_circuits(INCOMPLETE) == "Ground floor"


def test_a_house_whose_only_circuit_is_this_one_works() -> None:
    options = complete("esphome")
    options["circuits"] = [options["circuits"][1] | {"id": "only"}]
    assert blockers(options) == []


def test_the_circuit_beside_two_straight_unanswered_ones_says_both_reasons() -> None:
    second = STRAIGHT | {"id": "b", "name": "B", "zones": ["climate.b"]}
    found = blockers(house("opentherm_gw", second, floor("esphome")))
    assert {GATEWAY, "circuits_water_not_answered"} <= set(found)


# --- the connection changed, the kind changed ---


def test_a_changed_connection_keeps_the_fields_and_the_blocker_tells() -> None:
    options = complete("esphome")
    for connection, blocker in (("opentherm_gw", GATEWAY), ("ems_esp", NOT_ANSWERED)):
        moved = house(connection) | {"circuits": copy.deepcopy(options["circuits"])}
        assert blockers(moved) == [blocker]
        assert moved["circuits"] == options["circuits"]
        back = house("esphome") | {"circuits": moved["circuits"]}
        assert blockers(back) == []


def test_the_fields_of_a_circuit_of_another_kind_are_never_read_and_name_nothing() -> None:
    options = complete("esphome", boiler_controls_circuit="yes")
    options["circuits"][1] |= {"control": "separate"}
    config = EntryConfig.from_options(options)
    circuit = config.installation.circuits[1]
    assert circuit.second_setpoint is None
    assert circuit.boiler_controls is None
    assert config.control.second is None
    named = named_entities(options)
    assert SECOND not in named
    assert rename_entity(options, SECOND, "number.renamed") == options


def test_a_renamed_entity_is_followed_in_each_field() -> None:
    options = complete("esphome", second_read_back=READ_BACK)
    fields = {
        "second_setpoint": SECOND,
        "second_switch": SWITCH,
        "second_present": PRESENT,
        "second_active": ACTIVE,
        "second_read_back": READ_BACK,
    }
    for field, entity in fields.items():
        assert named_entities(options)[entity] == (f"circuits.floor.{field}",)
        renamed = rename_entity(options, entity, "number.renamed")
        assert renamed["circuits"][1][field] == "number.renamed"
        assert {k: v for k, v in renamed["circuits"][1].items() if k != field} == {
            k: v for k, v in options["circuits"][1].items() if k != field
        }


# --- the texts ---


def _exceptions(language: str) -> dict[str, Any]:
    path = TRANSLATIONS / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))["exceptions"]


@pytest.mark.parametrize("language", ["en", "pl"])
def test_each_refusal_has_a_text_of_its_own_that_names_the_circuit(language: str) -> None:
    texts = _exceptions(language)
    found = {b: texts[f"blocked_{b}"]["message"] for b in SECOND_BLOCKERS}
    assert len(set(found.values())) == len(found)
    for blocker, text in found.items():
        assert "{circuits}" in text, blocker


def test_the_refusals_say_what_lifts_them() -> None:
    texts = _exceptions("en")
    gateway = texts[f"blocked_{GATEWAY}"]["message"]
    assert re.search(r"firmware", gateway)
    assert re.search(r"later version of the plugin", gateway)
    assert "AA=8" not in gateway  # not asked for before the plugin can use it
    settable = texts[f"blocked_{NOT_SETTABLE}"]["message"]
    assert "ESPHome" in settable
    assert "EMS-ESP" in settable
    unit = texts[f"blocked_{CONTROL_UNIT}"]["message"]
    assert "Controlled by other automation" in unit


def test_the_reasons_are_listed_and_one_direct_circuit_only_is_for_no_circuit() -> None:
    assert set(CONFIG_BLOCKERS) >= SECOND_BLOCKERS
    # A boiler that says it has no such circuit is no reason against the others (R6.3): that word
    # blocks nothing, and has no text of a refusal.
    assert NOT_PRESENT not in {*CONFIG_BLOCKERS, *RUNTIME_BLOCKERS}
    assert f"blocked_{NOT_PRESENT}" not in _exceptions("en")
    empty = Installation(Boiler(BoilerClass.FLOW_SETPOINT), ())
    assert circuit_blockers(empty) == {"one_direct_circuit_only": ()}
    config = EntryConfig.from_options(complete("opentherm_gw"))
    assert "one_direct_circuit_only" not in circuit_blockers(config.installation, config.control)
