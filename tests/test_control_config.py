"""Control options and the configuration blockers."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.control_config import (
    CONFIRMATION_BLOCKERS,
    DEVICE_FILE_NOT_CHECKED,
    ESPHOME_SAFE_START,
    PATH_SAFETY,
    PATH_WRITING,
    ROUTE_ALIASES,
    AlarmReaction,
    Connection,
    ConnectionForm,
    ControlMode,
    HandBack,
    Suggestions,
    Topology,
    WritePath,
    boiler_class_for,
    comfort_correction_offered,
    config_blockers,
    connection_abilities,
    connection_form,
    connection_modes,
    connection_suggested_by,
    connection_topologies,
    connection_write_path,
    control_safety,
    control_writing,
    fixed_keys,
    form_from_file,
    hand_back_route,
    heating_writes,
    offered_connections,
    options_taken_with,
    parse_control,
    shown_as,
    technology_missing,
    use_device_files,
    with_correction_off,
    with_default_slope,
    with_rooms_curve,
)
from custom_components.vtherm_smart_boiler.core.curve import HOUR, curve_of
from custom_components.vtherm_smart_boiler.core.guards import WriteType
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    BoilerTechnology,
    Circuit,
    CircuitControl,
    EmitterType,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.limits import LowestWaterRule
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.water import WaterChoice

# The circuit straight from the boiler, feeding no underfloor without a mixer (I14.1).
MAIN = Circuit("main", unmixed_underfloor=False)
RADIATORS = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,), (Zone("climate.a", "main"),))
# I14.11: the curve as boiler makers set it — 55 °C at −15 °C from the 20 °C reference.
CURVE = {"slope": 1.0}
HELPER = "input_boolean.vt_central_boiler"  # I12: the helper VT's central boiler switches
OTGW = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",  # nothing on the gateway's thermostat terminals (decision 1)
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}
# A gateway with an OpenTherm thermostat on its terminals.
WITH_THERMOSTAT = {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
# X8: an on/off boiler switched through a relay, the separate-contact tick given (answer G).
ON_OFF = Installation(Boiler(BoilerClass.ON_OFF), (MAIN,), (Zone("climate.a", "main"),))
RELAY = {
    "write_path": "relay",
    "relay_entity": "switch.boiler_relay",
    "relay_is_separate_contact": True,
    "vt_boiler_helper": HELPER,
}


def test_no_write_path_means_not_configured() -> None:
    options = parse_control({}, RADIATORS, None)
    assert not options.configured
    assert config_blockers(options, RADIATORS) == ["no_write_path"]


def test_otgw_defaults_are_cautious() -> None:
    options = parse_control(OTGW, RADIATORS, 65.0)
    assert options.write_path is WritePath.OPENTHERM_GW
    assert options.write_type is WriteType.EXPIRING  # CS must be repeated
    assert options.loop.ch_writes
    control = options.loop.control
    assert control.curve.design_flow == 55.0
    assert control.curve.exponent == 1.2  # I14.11: the fixed mild bend, whatever the rooms
    assert control.boiler_max == 65.0
    assert control.limits.hard_min == 20.0  # the lowest water temperature (decision 2)
    assert options.reaction("outside_change") is AlarmReaction.HAND_BACK
    assert options.reaction("pressure_low") is AlarmReaction.INFO
    assert config_blockers(options, RADIATORS) == []


ENTITY = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_flow",
    "write_type": "held",
    "hand_back": "value",
    "hand_back_value": 0,
    "hand_back_value_effect": "own_control",
    "confirmed_entity": "sensor.boiler_flow_setpoint",
    "topology": "virtual",
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}
# The entity path with the virtual topology and answer F's tick "the boiler has its own room
# controller".
TICKED = ENTITY | {"hand_back": "timeout", "write_type": "expiring", "own_room_controller": True}


def test_entity_path_with_a_held_setpoint() -> None:
    options = parse_control(ENTITY, RADIATORS, None)
    assert options.write_type is WriteType.HELD
    assert not options.loop.ch_writes  # no heating switch: "off" is a low setpoint
    assert options.hand_back is HandBack.VALUE
    assert options.entities == ("number.boiler_flow", "sensor.boiler_flow_setpoint")
    # Decision 11: without a heating switch control is blocked until K4 lifts it.
    assert config_blockers(options, RADIATORS) == ["no_heating_switch"]


@pytest.mark.parametrize("write_type", ["persistent", "unknown"])
def test_nothing_goes_to_the_boilers_persistent_memory(write_type: str) -> None:
    """A setpoint the boiler stores, or might, keeps control off: it is never written."""
    options = parse_control(ENTITY | {"write_type": write_type}, RADIATORS, None)
    assert config_blockers(options, RADIATORS) == ["write_type_not_supported", "no_heating_switch"]
    assert not options.loop.setpoint_guard.writable
    default = parse_control({k: v for k, v in ENTITY.items() if k != "write_type"}, RADIATORS, None)
    assert default.write_type is WriteType.UNKNOWN
    assert "write_type_not_supported" in config_blockers(default, RADIATORS)


def test_underfloor_exponent_and_circuit_cap() -> None:
    installation = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main", max_flow=40.0),),
        (Zone("climate.a", "main", EmitterType.UNDERFLOOR),),
    )
    options = parse_control(OTGW, installation, None)
    assert options.loop.control.curve.exponent == 1.2  # I14.11: the rooms no longer bend it
    assert options.loop.control.circuit_max == 40.0
    assert options.loop.control.outdoor_time_constant_s == 12 * HOUR  # I13.8


# I13.8: one circuit, one room listed with underfloor heating.
ONE_FLOOR = Installation(
    Boiler(BoilerClass.FLOW_SETPOINT),
    (Circuit("main", max_flow=40.0),),
    (Zone("climate.floor", "main", EmitterType.UNDERFLOOR),),
)


@pytest.mark.parametrize(
    ("rooms", "hours"),
    [
        (["climate.floor", "climate.bed"], 12),  # the floor among the rooms: its water too
        (["climate.bed"], 3),  # the floor not handed over now: radiators only
        ([], 12),  # no room now (VT reloading): as configured, no jump
    ],
    ids=["floor_and_radiator", "radiator_only", "no_room_now"],
)
def test_the_outdoor_mean_follows_the_floors_on_the_curves_circuit(
    rooms: list[str], hours: int
) -> None:
    """I13.8: the curve's circuit with an underfloor room takes the 12-hour outdoor mean, read
    from the rooms VT hands over; without a floor, 3 hours. With no room now, the stored rooms'
    value stays. The rooms never bend the curve (I14.11)."""
    options = parse_control(OTGW | {"curve": CURVE}, ONE_FLOOR, None)
    assert options.loop.control.outdoor_time_constant_s == 12 * HOUR  # the stored rooms
    now = with_rooms_curve(options, ONE_FLOOR.with_rooms(rooms)).loop.control
    assert now.outdoor_time_constant_s == hours * HOUR
    assert now.curve == options.loop.control.curve
    unset = parse_control({}, ONE_FLOOR, None)
    assert with_rooms_curve(unset, ONE_FLOOR.with_rooms(rooms)) is unset


@pytest.mark.parametrize(
    "floor",
    [
        Circuit("floor", CircuitControl.PASSIVE_FIXED, fixed_temperature=35.0),
        Circuit("floor", CircuitControl.SEPARATE),
    ],
    ids=["fixed_valve", "other_automation"],
)
def test_a_floor_anywhere_puts_the_house_on_the_twelve_hour_mean(floor: Circuit) -> None:
    """I28.2 (the owner's decision of 2026-12-09, replacing I13.8's per-circuit reading): the
    makers damp the outdoor temperature once, for the building — a floor behind a mixer or a
    fixed valve puts the house, and so the radiators' curve too, on the 12-hour mean."""
    installation = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("radiators"), floor),
        (Zone("climate.a", "radiators"), Zone("climate.f", "floor", EmitterType.UNDERFLOOR)),
    )
    options = parse_control(OTGW, installation, None)
    assert options.loop.control.outdoor_time_constant_s == 12 * HOUR
    rooms = installation.with_rooms(["climate.a", "climate.f"])
    assert with_rooms_curve(options, rooms) is options
    radiators = installation.with_rooms(["climate.a"])
    assert with_rooms_curve(options, radiators).loop.control.outdoor_time_constant_s == 3 * HOUR


@pytest.mark.parametrize(
    ("changes", "blocker"),
    [
        ({"write_path": "entity"}, "no_setpoint_entity"),
        ({"write_path": "entity", "setpoint_entity": "number.x"}, "no_hand_back"),
        (
            {"write_path": "entity", "setpoint_entity": "number.x", "hand_back": "switch"},
            "no_hand_back",
        ),
        ({"gateway_id": ""}, "no_gateway"),
        ({"write_path": "otgw_mqtt"}, "no_mqtt_topic"),
        ({"confirmed_entity": ""}, "no_confirmed_setpoint"),
        ({"topology": ""}, "no_topology"),
    ],
)
def test_blockers(changes: dict, blocker: str) -> None:
    options = parse_control(OTGW | changes, RADIATORS, None)
    assert blocker in config_blockers(options, RADIATORS)


def test_one_direct_circuit_only_and_underfloor_needs_a_cap() -> None:
    """I8 (decision F6): any number fed straight from the boiler, behind a fixed valve or run by
    other automation. W32 (steps 7 to 9): two or more straight circuits are no longer refused as
    such — only until each says what its water is (``circuits_water_not_answered``,
    tests/test_own_water_config.py). Step 10: a circuit the boiler mixes has reasons of its own by
    connection (tests/test_second_circuit_config.py), the gateway's here;
    ``one_direct_circuit_only`` stays for a house without a circuit."""
    blocked = [
        (Circuit("a"), Circuit("b", CircuitControl.THROUGH_BOILER)),  # one the boiler mixes
        (Circuit("a", CircuitControl.THROUGH_BOILER),),
        (Circuit("a"), Circuit("b"), Circuit("c", CircuitControl.THROUGH_BOILER)),
    ]
    for circuits in blocked:
        layout = Installation(Boiler(BoilerClass.FLOW_SETPOINT), circuits)
        found = config_blockers(parse_control(OTGW, layout, None), layout)
        assert "second_circuit_gateway_faulty" in found
        assert "one_direct_circuit_only" not in found
    none = Installation(Boiler(BoilerClass.FLOW_SETPOINT), ())
    assert "one_direct_circuit_only" in config_blockers(parse_control(OTGW, none, None), none)
    # Two straight circuits: refused, with the reason of the question, until both answer.
    two = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("a"), Circuit("b")))
    found = config_blockers(parse_control(OTGW, two, None), two)
    assert "circuits_water_not_answered" in found
    assert "one_direct_circuit_only" not in found
    answered = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (
            Circuit("a", water_choice=WaterChoice.MAIN, unmixed_underfloor=False),
            Circuit("b", water_choice=WaterChoice.MAIN, unmixed_underfloor=False),
        ),
    )
    found = config_blockers(parse_control(OTGW, answered, None), answered)
    assert "circuits_water_not_answered" not in found
    assert "one_direct_circuit_only" not in found
    allowed = [
        (Circuit("a"), Circuit("b", CircuitControl.SEPARATE)),
        (Circuit("a", CircuitControl.SEPARATE),),
        (Circuit("a"), Circuit("b", CircuitControl.PASSIVE_FIXED, 35.0)),
    ]
    for circuits in allowed:
        layout = Installation(Boiler(BoilerClass.FLOW_SETPOINT), circuits)
        assert "one_direct_circuit_only" not in config_blockers(
            parse_control(OTGW, layout, None), layout
        )
    floor = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main"),),
        (Zone("climate.a", "main", EmitterType.UNDERFLOOR),),
    )
    assert "underfloor_without_max_flow" in config_blockers(parse_control(OTGW, floor, None), floor)


def test_topologies() -> None:
    """I8 (decision B7): every topology allows control — a gateway that only listens is the
    control mode "monitoring only", no topology."""
    assert {topology.value for topology in Topology} == {
        "gateway_standalone",
        "gateway_with_thermostat",
        "virtual",
    }
    for topology in Topology:
        options = parse_control(OTGW | {"topology": topology.value}, RADIATORS, None)
        assert "no_topology" not in config_blockers(options, RADIATORS)


def test_control_needs_a_boiler_it_can_control() -> None:
    """R1: a water-temperature path needs a flow-setpoint boiler, the relay an on/off one; the
    other classes are monitored only."""
    for boiler_class in BoilerClass:
        installation = Installation(Boiler(boiler_class), (Circuit("main"),))
        blockers = config_blockers(parse_control(OTGW, installation, None), installation)
        no_control = boiler_class in (BoilerClass.CURVE_ONLY, BoilerClass.READ_ONLY)
        assert ("boiler_class_no_control" in blockers) is no_control
        assert ("path_not_for_boiler_class" in blockers) is (boiler_class is BoilerClass.ON_OFF)
        assert "boiler_not_flow_setpoint" not in blockers


def test_every_blocker_is_listed() -> None:
    from custom_components.vtherm_smart_boiler.control_config import CONFIG_BLOCKERS

    found: set[str] = set()
    cases = [
        ({}, RADIATORS),
        (OTGW | {"write_path": "entity", "curve": {}, "topology": ""}, RADIATORS),
        (OTGW | {"gateway_id": "", "confirmed_entity": ""}, RADIATORS),
        (OTGW | {"write_path": "otgw_mqtt"}, RADIATORS),
        (
            OTGW | {"write_path": "entity", "setpoint_entity": "number.x", "hand_back": "timeout"},
            RADIATORS,
        ),
    ]
    two = Installation(Boiler(BoilerClass.READ_ONLY), (Circuit("a"), Circuit("b")))
    # W32: two straight circuits unanswered; an own curve without its slope; no circuit at all; a
    # circuit the boiler mixes has its reasons by connection, below.
    no_circuit = Installation(Boiler(BoilerClass.FLOW_SETPOINT), ())
    mixed_by_boiler = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("a"), Circuit("b", CircuitControl.THROUGH_BOILER)),
        (Zone("climate.b", "b", EmitterType.UNDERFLOOR),),
    )
    incomplete = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("a", water_choice=WaterChoice.CURVE, unmixed_underfloor=False),),
        (Zone("climate.a", "a"),),
    )
    floor = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main"),),
        (Zone("climate.a", "main", EmitterType.UNDERFLOOR),),
    )
    no_zones = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
    cases += [
        (OTGW, two),
        (OTGW, no_circuit),
        (OTGW, mixed_by_boiler),
        (OTGW, incomplete),
        (OTGW, floor),
        (OTGW, no_zones),
        (OTGW | {"vt_boiler_helper": None}, RADIATORS),
        (ENTITY | {"off_setpoint": 30}, RADIATORS),
        (ENTITY | {"hand_back": "switch", "hand_back_entity": "switch.external"}, RADIATORS),
        (ENTITY | {"hand_back_value": 75}, RADIATORS),
        (ENTITY | {"hand_back_value": 10}, RADIATORS),
        # X5: one entity in two roles; a topology the path cannot use; the curve's checks.
        (ENTITY | {"ch_entity": "number.boiler_flow"}, RADIATORS),
        (OTGW | {"topology": "virtual"}, RADIATORS),
        (
            OTGW | {"curve": {"slope": 0.2}, "hard_min": 30},
            RADIATORS,
        ),
        # X6: what is wired to the gateway's thermostat terminals (decision 1).
        (OTGW | {"thermostat_kind": "on_off"}, RADIATORS),
        (OTGW | {"thermostat_kind": "unknown"}, RADIATORS),
        (_without_kind(OTGW), RADIATORS),
        (OTGW | {"thermostat_kind": "opentherm"}, RADIATORS),
        # PB-70: what the form refuses, for options that bypass it.
        (OTGW | {"thermostat_setpoint_entity": OTGW["confirmed_entity"]}, RADIATORS),
        (OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "OTGW/#", "mqtt_node": "x"}, RADIATORS),
        # I19.6: a read-back that is an entity the options name in another role.
        (OTGW | {"restart_entity": OTGW["confirmed_entity"]}, RADIATORS),
    ]
    for data, installation in cases:
        found |= set(config_blockers(parse_control(data, RADIATORS, None), installation))
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    shared = {Signal.RETURN: Signal.FLOW}
    found |= set(config_blockers(parse_control(OTGW, RADIATORS, None), RADIATORS, shared))
    # I19.2: an entity control writes or reads is one of the user's hot-water controls.
    hot_water = (OTGW["confirmed_entity"],)
    found |= set(
        config_blockers(parse_control(OTGW, RADIATORS, None), RADIATORS, hot_water=hot_water)
    )
    # PB-26: the lowest water temperature above the boiler's maximum.
    found |= set(
        config_blockers(parse_control(OTGW | {"hard_min": 45}, RADIATORS, 40.0), RADIATORS)
    )
    # X8: the relay path, and flame and flow optional for the entry.
    found |= set(config_blockers(parse_control(OTGW, RADIATORS, None), RADIATORS, signals=()))
    for data, installation in (
        (RELAY, ON_OFF),
        (RELAY, RADIATORS),
        ({"write_path": "relay"}, ON_OFF),
        (RELAY | {"relay_entity": "input_boolean.x"}, ON_OFF),
        (RELAY | {"relay_is_separate_contact": False}, ON_OFF),
        (RELAY | {"restart_entity": "switch.boiler_relay"}, ON_OFF),
        (RELAY, Installation(Boiler(BoilerClass.READ_ONLY), (Circuit("main"),))),
    ):
        found |= set(config_blockers(parse_control(data, installation, None), installation))
    # I6.1 (decision 6): monitoring only.
    for mode in (ControlMode.MONITOR,):
        control = parse_control(OTGW, RADIATORS, None, control_mode=mode)
        found |= set(config_blockers(control, RADIATORS))
    # I6.2 (decisions 2, 3): what the connection asks of the control section.
    for data, connection in (
        (OTGW, Connection.ESPHOME),
        (ENTITY | {"topology": "gateway_with_thermostat"}, Connection.EMS_ESP),
        (ENTITY, Connection.ESPHOME),
    ):
        control = parse_control(data, RADIATORS, None, connection=connection)
        found |= set(config_blockers(control, RADIATORS))
    # The owner's decision of 2026-11-30: a standard boiler without its manual's lowest water;
    # one stored as "not condensing" before the technology was asked.
    for rule in (LowestWaterRule(BoilerTechnology.STANDARD), LowestWaterRule(None)):
        control = parse_control(OTGW, RADIATORS, None, lowest_water=rule)
        found |= set(config_blockers(control, RADIATORS))
    # W32, step 10: a circuit the boiler mixes — on a connection that cannot set it; on EMS-ESP two
    # of them at once, one not saying of a control unit, without entities and with a floor without
    # its highest water, the other run by a control unit.
    found |= set(config_blockers(parse_control(ENTITY, mixed_by_boiler, None), mixed_by_boiler))
    unit = Circuit("c", CircuitControl.THROUGH_BOILER, boiler_controls=True)
    two_mixed = replace(mixed_by_boiler, circuits=(*mixed_by_boiler.circuits, unit))
    control = parse_control(ENTITY, two_mixed, None, connection=Connection.EMS_ESP)
    found |= set(config_blockers(control, two_mixed))
    # Its "fix 10": one with no room marked underfloor, not said whether it feeds a floor.
    not_said = replace(mixed_by_boiler, zones=(Zone("climate.b", "b"),))
    control = parse_control(ENTITY, not_said, None, connection=Connection.ESPHOME)
    found |= set(config_blockers(control, not_said))
    # T4: no checked device file gives the connection (each test starts with the shipped ones).
    use_device_files({})
    control = parse_control(OTGW, RADIATORS, None, connection=Connection.OPENTHERM_GW)
    found |= set(config_blockers(control, RADIATORS))
    # I28.1: a mixing valve the plugin runs — incomplete, an entity in two roles, on the relay, a
    # floor on it without its safety limiter confirmed.
    mixed = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (MAIN, Circuit("floor", CircuitControl.MIXING_VALVE)),
        (Zone("climate.a", "main"), Zone("climate.f", "floor", EmitterType.UNDERFLOOR)),
    )
    two_roles = {"mixing_sensors": {"floor": "x.a"}, "mixing_drives": {"floor": "x.a"}}
    found |= set(config_blockers(parse_control(OTGW, mixed, None, **two_roles), mixed))
    found |= set(config_blockers(parse_control(RELAY, mixed, None), mixed))
    assert found == set(CONFIG_BLOCKERS)


FROM_MANUAL = "lowest_water_from_manual"
NOT_ANSWERED = "boiler_technology_not_answered"


@pytest.mark.parametrize(
    ("technology", "stored", "lowest", "blocker"),
    [
        # A condensing boiler, as before: 20 °C where none is stored, a stored one as it is.
        ("condensing", {}, 20.0, None),
        ("condensing", {"hard_min": 15}, 15.0, None),
        # A low-temperature boiler: 40 °C where none is stored; a value entered for it stands.
        ("low_temperature", {}, 40.0, None),
        ("low_temperature", {"hard_min": 38, "hard_min_for": "low_temperature"}, 38.0, None),
        # One kept from a condensing answer stands in, never lowered, but control waits.
        ("low_temperature", {"hard_min": 20, "hard_min_for": "condensing"}, 20.0, FROM_MANUAL),
        ("low_temperature", {"hard_min": 25}, 25.0, FROM_MANUAL),
        # A standard boiler: no default — its manual's value, entered for it.
        ("standard", {}, 20.0, FROM_MANUAL),
        ("standard", {"hard_min": 60, "hard_min_for": "standard"}, 60.0, None),
        ("standard", {"hard_min": 60, "hard_min_for": "low_temperature"}, 60.0, FROM_MANUAL),
        # An entry stored as "not condensing" before the question: control waits for the
        # technology and the manual's value (the owner's decision of 2026-11-30); what it
        # stored stands in, never lowered.
        (None, {"hard_min": 25}, 25.0, NOT_ANSWERED),
        (None, {}, 20.0, NOT_ANSWERED),
    ],
)
def test_the_lowest_water_follows_the_boilers_technology(
    technology: str | None, stored: dict[str, Any], lowest: float, blocker: str | None
) -> None:
    """The owner's decision of 2026-11-30 ("we update according to the publications"): the
    lowest water temperature's default by the boiler's technology — condensing 20 °C,
    low-temperature 40 °C (EU Directive 92/42), standard none (its manual's; ASHRAE G36: 68 °C).
    A stored value is never lowered nor dropped; a low-temperature or standard boiler runs only
    on one entered for it. Blocked, the condensing default stands in, unused but by an owed
    hand-back's first part."""
    rule = LowestWaterRule(None if technology is None else BoilerTechnology(technology))
    control = parse_control(OTGW | stored, RADIATORS, None, lowest_water=rule)
    assert control.loop.control.limits.hard_min == lowest
    blockers = config_blockers(control, RADIATORS)
    found = [key for key in (FROM_MANUAL, NOT_ANSWERED) if key in blockers]
    assert found == ([] if blocker is None else [blocker])
    if blocker is not None:  # the stand-in judges no curve
        assert "hard_min_not_below_design_flow" not in blockers
    assert technology_missing(control) is (blocker == NOT_ANSWERED)


def test_an_unanswered_technology_holds_only_water_temperature_control() -> None:
    """The relay sets no water temperature, and monitoring only is no control: neither waits
    for the technology."""
    unanswered = LowestWaterRule(None)
    relay = parse_control(RELAY, ON_OFF, None, lowest_water=unanswered)
    assert NOT_ANSWERED not in config_blockers(relay, ON_OFF)
    assert not technology_missing(relay)
    monitor = parse_control(
        OTGW, RADIATORS, None, lowest_water=unanswered, control_mode=ControlMode.MONITOR
    )
    assert config_blockers(monitor, RADIATORS) == ["control_mode_monitor"]
    assert not technology_missing(monitor)
    assert not technology_missing(parse_control({}, RADIATORS, None, lowest_water=unanswered))


def test_the_relay_needs_no_lowest_water() -> None:
    """The relay sets no water temperature: a standard boiler on it is never blocked for one."""
    rule = LowestWaterRule(BoilerTechnology.STANDARD)
    control = parse_control(RELAY, ON_OFF, None, lowest_water=rule)
    assert "lowest_water_from_manual" not in config_blockers(control, ON_OFF)


def test_the_lowest_water_reaches_75_c_for_a_standard_boilers_manual() -> None:
    """A standard boiler's manual may ask for 55–70 °C (ASHRAE G36: 68 °C): the bound is 75 °C,
    50 °C before; above it the section is refused."""
    rule = LowestWaterRule(BoilerTechnology.STANDARD)
    entered = {"hard_min": 68, "hard_min_for": "standard"}
    control = parse_control(OTGW | entered, RADIATORS, None, lowest_water=rule)
    assert control.loop.control.limits.hard_min == 68.0
    with pytest.raises(ValueError, match="hard_min"):
        parse_control(OTGW | {"hard_min": 76}, RADIATORS, None)


@pytest.mark.parametrize(
    ("changes", "effect"),
    [
        ({"topology": "gateway_with_thermostat"}, "thermostat_takes_over"),
        ({"topology": "gateway_standalone"}, "heating_stops"),
        ({"topology": "virtual"}, "device_decides"),
        ({"topology": ""}, None),
    ],
)
def test_hand_back_effect_follows_the_topology(changes: dict, effect: str | None) -> None:
    from custom_components.vtherm_smart_boiler.control_config import hand_back_effect

    result = hand_back_effect(parse_control(OTGW | changes, RADIATORS, None))
    assert (None if result is None else result.value) == effect


@pytest.mark.parametrize(
    ("ch_write_type", "switched"),
    [("expiring", True), ("held", True), ("persistent", False), ("unknown", False), (None, False)],
)
def test_a_heating_switch_only_with_writes_that_do_not_wear(
    ch_write_type: str | None, switched: bool
) -> None:
    """The heating switch declares its own write type; one the boiler may store is left alone
    and "off" goes as a low setpoint instead."""
    data = ENTITY | {"ch_entity": "switch.ch"}
    if ch_write_type is not None:
        data["ch_write_type"] = ch_write_type
    options = parse_control(data, RADIATORS, None)
    assert options.loop.ch_writes is switched
    # Decision 11: a heating switch left alone is no heating switch — control is blocked.
    assert config_blockers(options, RADIATORS) == ([] if switched else ["no_heating_switch"])


@pytest.mark.parametrize(
    ("write_type", "blocked"),
    [("expiring", False), ("held", True), ("persistent", True), ("unknown", True)],
)
def test_a_timeout_hand_back_needs_writes_that_lapse(write_type: str, blocked: bool) -> None:
    data = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": write_type,
        "hand_back": "timeout",
        "confirmed_entity": "sensor.flow_setpoint",
        "topology": "virtual",
        "curve": CURVE,
    }
    blockers = config_blockers(parse_control(data, RADIATORS, None), RADIATORS)
    # A value that never lapses would stay with the boiler for good.
    assert ("timeout_needs_expiring_writes" in blockers) is blocked


@pytest.mark.parametrize(
    ("stored", "timeout_s", "logged"),
    [
        (5, 300.0, False),
        (60, 3600.0, False),
        (1, 60.0, False),
        ("30", 1800.0, False),
        (None, 60.0, False),  # an entry from before the field: the shortest, 1 min
        ("", 60.0, False),
        (0, 60.0, True),  # outside 1 to 60 min (a hand edit): the shortest
        (61, 60.0, True),
        (-5, 60.0, True),
        (float("nan"), 60.0, True),
        ("soon", 60.0, True),
        (True, 60.0, True),
    ],
)
def test_the_devices_timeout_is_read_cautiously(
    stored: object, timeout_s: float, logged: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Decision 5 (SB-04): the timeout hand-back's device timeout, asked in minutes; missing,
    out of range or not a number, the shortest — "hand-back failed" rather too early than too
    late. Only a given value outside the bounds is logged."""
    data = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "expiring",
        "hand_back": "timeout",
        "confirmed_entity": "sensor.flow_setpoint",
        "topology": "virtual",
        "curve": CURVE,
    }
    if stored is not None:
        data["hand_back_timeout_min"] = stored
    assert parse_control(data, RADIATORS, None).hand_back_timeout_s == timeout_s
    assert ("outside 1 to 60 min" in caplog.text) is logged
    caplog.clear()
    other = parse_control(ENTITY | {"hand_back_timeout_min": 0}, RADIATORS, None)
    assert other.hand_back_timeout_s == 60.0  # another method: not used, and not logged
    assert "outside 1 to 60 min" not in caplog.text


@pytest.mark.parametrize("path", ["opentherm_gw", "otgw_mqtt"])
def test_the_otgw_heating_override_is_held(path: str) -> None:
    """The PIC keeps ``CH=`` until ``CH=1`` or a reset, so heating on/off is held — sent on a
    change and when the gateway returns (X1's rule) — while ``CS`` lapses unless repeated within
    a minute. Not persistent: nothing is stored, so the heating switch stays in use. It lives in
    the PIC's RAM, so it is refreshed with every ``CS`` keep-alive (provisional, K4) rather than
    every 5 minutes: a reset nothing traces loses "heating off" for 30 s at most."""
    from custom_components.vtherm_smart_boiler.control_config import OTGW_CH_REFRESH_S

    data = OTGW | {"write_path": path, "mqtt_top": "OTGW", "mqtt_node": "otgw"}
    otgw = parse_control(data, RADIATORS, None)
    assert otgw.write_type is WriteType.EXPIRING
    assert otgw.loop.setpoint_guard.write_type is WriteType.EXPIRING
    assert otgw.ch_write_type is WriteType.HELD
    assert otgw.loop.switch_guard.write_type is WriteType.HELD
    assert OTGW_CH_REFRESH_S == otgw.loop.setpoint_guard.keepalive_s == 30.0
    assert otgw.loop.switch_guard.refresh_s == OTGW_CH_REFRESH_S
    assert otgw.loop.switch_guard.writable
    assert otgw.loop.ch_writes
    # Stored write types are the entity path's: never taken on a gateway path.
    stored = parse_control(data | {"ch_write_type": "expiring"}, RADIATORS, None)
    assert stored.loop.switch_guard.write_type is WriteType.HELD
    assert stored.loop.switch_guard.refresh_s == OTGW_CH_REFRESH_S


def _run_off(data: dict, seconds: float) -> list[tuple[float, object, object]]:
    """Control steps every 10 s with no zone asking for heat — "off" commanded — and no
    read-back: what each step writes, as (time, setpoint write, heating write)."""
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler.core.controller import ControlInputs
    from custom_components.vtherm_smart_boiler.core.loop import LoopState, loop_step
    from custom_components.vtherm_smart_boiler.core.readings import ZoneState

    loop = parse_control(data, RADIATORS, None).loop
    loop = replace(loop, control=replace(loop.control, ramp_k_per_min=None))  # a steady value
    state, writes, t = LoopState(), [], 0.0
    while t <= seconds:
        zone = ZoneState("climate.a", 20.0, 21.0, True, reported_at=t, valve_open=0.0)
        inputs = ControlInputs(
            now=t, dhw=False, enabled=True, zones=(zone,), outdoor_sensor=5.0, flame=False
        )
        state, out = loop_step(state, inputs, None, loop)
        writes.append((t, out.setpoint, out.heating))
        t += 10.0
    return writes


@pytest.mark.parametrize("path", ["opentherm_gw", "otgw_mqtt"])
def test_on_the_gateway_heating_off_goes_out_with_every_keep_alive(path: str) -> None:
    """Follow-up to X6 (provisional, K4): with "off" commanded on either OTGW path, ``CH=0``
    goes out with every ``CS`` keep-alive — every 30 s — not only every 5 minutes; nothing else
    is written in between."""
    from custom_components.vtherm_smart_boiler.core.guards import WriteKind

    data = OTGW | {"write_path": path, "mqtt_top": "OTGW", "mqtt_node": "otgw"}
    writes = _run_off(data, 600.0)
    _t, first_setpoint, first_heating = writes[0]
    assert first_setpoint is not None
    assert first_setpoint.kind is WriteKind.CHANGE
    assert first_heating is not None
    assert first_heating.value == 0.0  # "off": CH=0
    keep_alives = [(t, h) for t, sp, h in writes[1:] if sp is not None]
    assert [t for t, _h in keep_alives] == [30.0 * k for k in range(1, 21)]  # CS every 30 s
    for t, heating in keep_alives:
        assert heating is not None, t
        assert (heating.value, heating.kind) == (0.0, WriteKind.KEEPALIVE), t
    assert all(h is None for t, sp, h in writes[1:] if sp is None)  # nothing in between


def test_an_entity_paths_held_switch_still_refreshes_every_5_minutes() -> None:
    """Negative: on the entity path a heating switch declared held keeps X1's refresh, every 5
    minutes, even beside a setpoint entity kept alive every 30 s — only the OTGW's CH= goes with
    the keep-alive."""
    from custom_components.vtherm_smart_boiler.core.guards import HELD_REFRESH_S, WriteKind

    data = ENTITY | {"write_type": "expiring", "ch_entity": "switch.ch", "ch_write_type": "held"}
    entity = parse_control(data, RADIATORS, None)
    assert entity.loop.switch_guard.refresh_s == HELD_REFRESH_S == 300.0
    writes = _run_off(data, 600.0)
    keep_alives = [t for t, sp, _h in writes[1:] if sp is not None]
    assert keep_alives == [30.0 * k for k in range(1, 21)]  # the setpoint's, every 30 s
    refreshes = [(t, h) for t, _sp, h in writes[1:] if h is not None]
    assert [t for t, _h in refreshes] == [300.0, 600.0]
    assert all((h.value, h.kind) == (0.0, WriteKind.KEEPALIVE) for _t, h in refreshes)


def test_the_entity_paths_heating_switch_follows_its_declared_write_type() -> None:
    held = parse_control(
        ENTITY | {"ch_entity": "switch.ch", "ch_write_type": "held"}, RADIATORS, None
    )
    assert held.loop.switch_guard.write_type is WriteType.HELD  # the device keeps it: no repeat
    expiring = parse_control(
        ENTITY | {"ch_entity": "switch.ch", "ch_write_type": "expiring"}, RADIATORS, None
    )
    assert expiring.loop.switch_guard.write_type is WriteType.EXPIRING


def test_heating_on_off_is_judged_only_with_an_echo() -> None:
    """Without an echo heating on/off is never judged, only shown unverified; with one it falls
    under the one-rewrite rule, as a two-valued target."""
    assert not parse_control(OTGW, RADIATORS, None).loop.switch_guard.read_back
    echoed = parse_control(OTGW | {"ch_confirmed_entity": "binary_sensor.ch"}, RADIATORS, None)
    assert echoed.loop.switch_guard.read_back
    assert echoed.loop.switch_guard.two_valued
    assert "binary_sensor.ch" in echoed.entities


@pytest.mark.parametrize("missing", ["hand_back_value", "hand_back_value_effect"])
def test_a_value_hand_back_is_declared_with_its_effect(missing: str) -> None:
    """0 means "no heat" on one device and "own control" on another: neither the value nor what
    it does is ever assumed."""
    options = parse_control({k: v for k, v in ENTITY.items() if k != missing}, RADIATORS, None)
    assert "no_hand_back" in config_blockers(options, RADIATORS)


@pytest.mark.parametrize(
    ("effect", "shown"),
    [("own_control", "own_control_resumes"), ("heating_stops", "heating_stops")],
)
def test_the_declared_effect_is_what_the_switch_shows(effect: str, shown: str) -> None:
    from custom_components.vtherm_smart_boiler.control_config import hand_back_effect

    options = parse_control(ENTITY | {"hand_back_value_effect": effect}, RADIATORS, None)
    assert options.hand_back_value == 0.0
    result = hand_back_effect(options)
    assert result is not None
    assert result.value == shown


def test_frequent_starts_are_information_only() -> None:
    """Nothing the plugin counts may hold heating against VT: the starts alarm never hands
    back, whatever an older configuration says."""
    options = parse_control(
        OTGW | {"alarm_reactions": {"frequent_starts": "hand_back"}}, RADIATORS, None
    )
    assert options.reaction("frequent_starts") is AlarmReaction.INFO


def test_vts_helper_must_be_an_input_boolean() -> None:
    """I12: VT's central boiler decides through a helper the user picks: none, or one of another
    kind, is a blocker naming it; an ``input_boolean`` is read as stored, and its renames are
    followed."""
    from custom_components.vtherm_smart_boiler.control_config import ENTITY_KEYS, VT_HELPER

    assert parse_control(OTGW, RADIATORS, None).vt_boiler_helper == HELPER
    assert config_blockers(parse_control(OTGW, RADIATORS, None), RADIATORS) == []
    for helper in (None, "", "switch.boiler", "input_boolean.", "input_boolean"):
        options = parse_control(OTGW | {"vt_boiler_helper": helper}, RADIATORS, None)
        assert config_blockers(options, RADIATORS) == ["no_vt_boiler_helper"], helper
    assert VT_HELPER in ENTITY_KEYS


def test_the_demand_settings_moved_are_named_with_their_values() -> None:
    """I12's migration: a count above 1, a power or opening threshold, a delay above 0 — each as
    stored, the others "-"; the defaults and a section of another shape name nothing; the
    section without them is what is left."""
    from custom_components.vtherm_smart_boiler.control_config import (
        vt_settings_set,
        without_vt_settings,
    )

    assert vt_settings_set(OTGW | {"count_threshold": 1, "activation_delay_s": 0}) == {}
    assert vt_settings_set(["count_threshold", 3]) == {}
    assert vt_settings_set({"count_threshold": 3, "opening_threshold": "x"}) == {
        "count": "3",
        "power": "-",
        "opening": "-",
        "delay": "-",
    }
    assert vt_settings_set({"power_threshold_kw": 1.5, "opening_threshold": 30}) == {
        "count": "-",
        "power": "1.5",
        "opening": "30",
        "delay": "-",
    }
    stored = OTGW | {"count_by": "devices", "power_threshold_kw": None}
    assert without_vt_settings(stored) == OTGW
    assert without_vt_settings(OTGW) is OTGW
    assert without_vt_settings(None) is None


def test_the_learning_pauses_setting_goes_and_a_session_compares_as_migrated() -> None:
    """I12.9 (minor version 23): the learning pauses setting leaves the control section; a
    section of another shape, or one without it, is left as it is; and the options a stored
    session took the boiler with are read without it, so a restart after the update compares
    like with like (no hand-back for a setting that went)."""
    from custom_components.vtherm_smart_boiler.control_config import (
        section_as_migrated,
        without_learning_pauses,
    )

    assert without_learning_pauses(OTGW | {"learning_pauses": True}) == OTGW
    assert without_learning_pauses(OTGW) is OTGW
    assert without_learning_pauses(None) is None
    assert without_learning_pauses(["learning_pauses"]) == ["learning_pauses"]
    assert section_as_migrated(OTGW | {"learning_pauses": False}) == section_as_migrated(OTGW)
    assert not hasattr(parse_control(OTGW, RADIATORS, None), "learning_pauses")


def test_the_frost_settings_go_and_a_session_compares_as_migrated() -> None:
    """I12.10 (minor version 24): frost protection is VT's — the frost settings leave the control
    section; a section of another shape, or one without them, is left as it is; and the options
    a stored session took the boiler with are read without them, so a restart after the update
    compares like with like (no hand-back for settings that went)."""
    from custom_components.vtherm_smart_boiler.control_config import (
        FROST_REMOVED,
        section_as_migrated,
        without_frost,
    )

    frost = {"frost_limit": 4.0, "frost_release": 6.0, "frost_zone": "climate.a"}
    assert set(frost) == set(FROST_REMOVED)
    assert without_frost(OTGW | frost) == OTGW
    assert without_frost(OTGW | {"frost_zone": "climate.a"}) == OTGW
    assert without_frost(OTGW) is OTGW
    assert without_frost(None) is None
    assert without_frost(["frost_limit"]) == ["frost_limit"]
    assert section_as_migrated(OTGW | frost) == section_as_migrated(OTGW)
    assert not hasattr(parse_control(OTGW | frost, RADIATORS, None).loop.control, "frost")


@pytest.mark.parametrize(("off", "blocked"), [(24.5, True), (24.0, False), (25.0, True)])
def test_off_must_be_at_least_1k_below_the_hard_minimum(off: float, blocked: bool) -> None:
    """P-43 (decided): "off" as a low setpoint at least 1 K below the lowest water temperature,
    or the boiler would not see a change — the guard's 0.5 K tolerance could not tell them
    apart."""
    options = parse_control(ENTITY | {"off_setpoint": off, "hard_min": 25}, RADIATORS, None)
    assert ("off_setpoint_not_below_hard_min" in config_blockers(options, RADIATORS)) is blocked


def test_the_new_options_are_read_with_cautious_defaults() -> None:
    """X1: the thermostat's own request and the restart indicator are read (both none by
    default) and belong to what control reads. W32 (R1, R7): the return by itself is gone from
    the options, and ``thermostat_setpoint_entity`` stays."""
    options = parse_control(ENTITY, RADIATORS, None)
    assert options.thermostat_setpoint_entity is None
    assert options.restart_entity is None
    extra = {
        "thermostat_setpoint_entity": "sensor.thermostat_setpoint",
        "restart_entity": "sensor.uptime",
    }
    options = parse_control(ENTITY | extra, RADIATORS, None)
    assert options.thermostat_setpoint_entity == "sensor.thermostat_setpoint"
    assert {"sensor.thermostat_setpoint", "sensor.uptime"} <= set(options.entities)
    assert options.reaction("heating_off_ignored").value == "hand_back"  # fixed (answer O)


@pytest.mark.parametrize(
    ("stored", "limit"),
    [
        ({"comfort_correction": True}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": 5.0}, 5.0),  # kept, not read
        ({"comfort_correction": "true"}, 3.0),
        ({"comfort_correction": 1}, 3.0),
        ({"comfort_correction": None}, 3.0),
        ({"comfort_correction": {"on": True}}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": 99.0}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": 0.0}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": float("nan")}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": float("inf")}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": "three"}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": ""}, 3.0),
        ({"comfort_correction": True, "comfort_correction_max_k": True}, 3.0),
    ],
)
def test_the_comfort_correction_is_off_whatever_is_stored(stored: dict, limit: float) -> None:
    """I22 (the owner's decision of 2026-12-08): the comfort correction is not offered in this
    version. Whatever a section stores for it — on, of the wrong type, with a limit out of range
    or no number — control runs with it off, takes no blocker for it and does not crash; the
    limit is kept where the form would take it, never read."""
    assert not comfort_correction_offered()
    for section in (OTGW, ENTITY):
        options = parse_control(section | stored, RADIATORS, 65.0)
        assert options.configured
        control = options.loop.control
        assert not control.comfort_correction
        assert control.correction_max_k == limit
        bare = parse_control(section, RADIATORS, 65.0)
        assert config_blockers(options, RADIATORS) == config_blockers(bare, RADIATORS)


@pytest.mark.usefixtures("comfort_correction_offered")
def test_offered_the_comfort_correction_follows_its_option() -> None:
    """Where it is offered (a later re-enable, the owner's decision): on as stored, with its
    limit; a stored tick or limit the form would not take leaves control out (PB-24)."""
    stored = {"comfort_correction": True, "comfort_correction_max_k": 5.0}
    control = parse_control(OTGW | stored, RADIATORS, 65.0).loop.control
    assert (control.comfort_correction, control.correction_max_k) == (True, 5.0)
    relay = parse_control(RELAY | {"comfort_correction": True}, ON_OFF, None)
    assert not relay.loop.control.comfort_correction  # the relay sets no water (R5)
    with pytest.raises(ValueError, match="comfort_correction"):
        parse_control(OTGW | {"comfort_correction": "true"}, RADIATORS, 65.0)
    with pytest.raises(ValueError, match="comfort_correction_max_k"):
        parse_control(OTGW | {"comfort_correction_max_k": 99.0}, RADIATORS, 65.0)


@pytest.mark.parametrize(
    ("section", "expected"),
    [
        ({"comfort_correction": True, "comfort_correction_max_k": 5.0}, False),
        ({"comfort_correction": "true", "comfort_correction_max_k": 99.0}, False),
        ({"comfort_correction": 1}, False),
        ({"comfort_correction": None}, False),
        ({"comfort_correction": False}, False),
    ],
)
def test_the_entry_migration_stores_the_correction_off(section: dict, expected: bool) -> None:
    """I22 (minor version 34): a section storing the correction as anything but off stores it
    off; everything else — its limit among it — stays as stored."""
    migrated = with_correction_off(OTGW | section)
    assert migrated["comfort_correction"] is expected
    assert {k: v for k, v in migrated.items() if k != "comfort_correction"} == {
        k: v for k, v in (OTGW | section).items() if k != "comfort_correction"
    }


@pytest.mark.parametrize("section", [OTGW, {}, None, ["opentherm_gw"], "opentherm_gw"])
def test_the_entry_migration_leaves_a_section_without_the_answer(section: Any) -> None:
    """Negative: no answer stored, or a section of another shape — left for the reader."""
    assert with_correction_off(section) == section


@pytest.mark.usefixtures("comfort_correction_offered")
def test_the_entry_migration_leaves_the_correction_where_it_is_offered() -> None:
    """A later re-enable (the owner's decision): the migration stores nothing off then."""
    section = OTGW | {"comfort_correction": True, "comfort_correction_max_k": 5.0}
    assert with_correction_off(section) == section


def test_off_as_a_low_setpoint_must_be_below_the_hard_minimum() -> None:
    """Else "off" would heat; with a heating switch the low setpoint is not used for "off"."""
    options = parse_control(ENTITY | {"off_setpoint": 30}, RADIATORS, None)
    assert config_blockers(options, RADIATORS) == [
        "no_heating_switch",  # decision 11; the check stays for when K4 lifts it
        "off_setpoint_not_below_hard_min",
    ]
    otgw = parse_control(OTGW | {"off_setpoint": 30}, RADIATORS, None)
    assert config_blockers(otgw, RADIATORS) == []


def test_a_passive_fixed_circuit_sets_no_floor_and_its_valve_guards_its_maximum() -> None:
    """The user's decision of 2026-10-14 (replacing S-42's setting plus 5 K): a fixed valve sets
    no lower bound — the boiler follows its curve; its own maximum is the valve's to keep — the
    boiler's water is capped by the circuits fed straight from it, the default where there is
    none."""
    fixed = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main", CircuitControl.PASSIVE_FIXED, 40.0, 55.0),),
        (Zone("climate.a", "main"),),
    )
    control = parse_control(OTGW, fixed, None).loop.control
    assert not hasattr(control, "circuit_floor")
    assert control.other_automation == ()
    assert control.circuit_max == 70.0


def test_the_circuits_set_the_caps_floors_needs_and_the_curves_zones() -> None:
    """I8 (decision F6): the straight circuit's maximum caps the water; a fixed valve sets no
    floor (2026-10-14); a circuit run by other automation holds its need while it asks, with its
    request entity where it has one; the curve reads the straight circuit's zones."""
    layout = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (
            Circuit("rads", max_flow=65.0),
            Circuit("hall", CircuitControl.PASSIVE_FIXED, 35.0),
            Circuit("bath", CircuitControl.PASSIVE_FIXED, 40.0),
            Circuit("floor", CircuitControl.SEPARATE, needed=33.0),
        ),
        (
            Zone("climate.a", "rads"),
            Zone("climate.b", "floor", EmitterType.UNDERFLOOR),
        ),
    )
    control = parse_control(OTGW, layout, None, requests=("floor",)).loop.control
    assert control.circuit_max == 65.0
    (mixer,) = control.other_automation
    assert (mixer.circuit_id, mixer.zones, mixer.requests, mixer.needed) == (
        "floor",
        frozenset({"climate.b"}),
        True,
        33.0,
    )
    assert control.curve_zones == frozenset({"climate.a"})
    # I8.8b, I12.7: a zone the mixer's circuit feeds in part is one of its zones — it asks in
    # it whenever it wants heat (``vtherm_api`` does not tell which devices VT has on).
    split = replace(
        layout,
        zones=(
            Zone("climate.a", "rads", devices=frozenset({"switch.radiator"})),
            Zone("climate.a", "floor", devices=frozenset({"switch.loop"})),
        ),
    )
    (mixer,) = parse_control(OTGW, split, None).loop.control.other_automation
    assert mixer.zones == frozenset({"climate.a"})
    single = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
    assert parse_control(OTGW, single, None).loop.control.curve_zones is None


# --- V5: the safe hand-back's options -----------------------------------------------------------


@pytest.mark.parametrize(
    ("write_type", "blocked"),
    [
        ("expiring", False),
        ("held", False),
        ("persistent", True),
        ("unknown", True),
        (None, True),  # no migration: an entry without it is blocked until declared
        ("", True),
    ],
)
def test_an_external_switch_of_unknown_write_type_blocks_control(
    write_type: str | None, blocked: bool
) -> None:
    """P-40: the external-control switch declares its write type like every other target; one
    the boiler may store is never written, so control is blocked with it."""
    data = ENTITY | {"hand_back": "switch", "hand_back_entity": "switch.external"}
    if write_type is not None:
        data["hand_back_entity_write_type"] = write_type
    options = parse_control(data, RADIATORS, None)
    expected = WriteType(write_type) if write_type else WriteType.UNKNOWN
    assert options.hand_back_entity_write_type is expected
    blockers = config_blockers(options, RADIATORS)
    assert ("hand_back_switch_not_writable" in blockers) is blocked
    # Not asked of the other methods.
    value = parse_control(ENTITY | {"hand_back_entity_write_type": "persistent"}, RADIATORS, None)
    assert "hand_back_switch_not_writable" not in config_blockers(value, RADIATORS)


@pytest.mark.parametrize(
    ("value", "circuit_max", "boiler_max", "blocked"),
    [
        (70.0, None, None, False),  # at the hard maximum (default 70 °C)
        (70.5, None, None, True),
        (45.0, 40.0, None, True),  # the circuit's maximum
        (40.0, 40.0, None, False),
        (62.0, None, 60.0, True),  # the boiler's maximum
        (0.0, 40.0, 60.0, False),  # exempt from the hard minimum only
    ],
)
def test_a_hand_back_value_above_the_maximum_blocks_control(
    value: float, circuit_max: float | None, boiler_max: float | None, blocked: bool
) -> None:
    """S-21: the hand-back value is exempt only from the lowest water temperature; above the
    highest the boiler, the circuit or the plugin allows it blocks control, and it is never
    clamped. Without a circuit maximum only the hard and the boiler maximum bound it."""
    from custom_components.vtherm_smart_boiler.control_config import hand_back_value_problems

    installation = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main", max_flow=circuit_max),),
        (Zone("climate.a", "main"),),
    )
    options = parse_control(ENTITY | {"hand_back_value": value}, installation, boiler_max)
    assert options.hand_back_value == value  # never clamped
    blockers = config_blockers(options, installation)
    assert ("hand_back_value_above_max" in blockers) is blocked
    assert ("hand_back_value_above_max" in hand_back_value_problems(options)) is blocked


@pytest.mark.parametrize(
    ("changes", "blocked"),
    [
        ({"hand_back_value": 10.0}, True),  # "off" at 10 °C: within 0.5 K
        ({"hand_back_value": 10.5}, True),
        ({"hand_back_value": 10.6}, False),
        ({"hand_back_value": 9.5}, True),
        ({"hand_back_value": 10.0, "hand_back_value_effect": "heating_stops"}, False),
        ({"hand_back_value": 10.0, "ch_entity": "switch.ch", "ch_write_type": "held"}, False),
        # A heating switch the boiler may store is not used: "off" goes as a low setpoint.
        ({"hand_back_value": 10.0, "ch_entity": "switch.ch", "ch_write_type": "unknown"}, True),
        ({"hand_back": "timeout", "write_type": "expiring"}, False),
    ],
)
def test_off_near_an_own_control_hand_back_value_blocks_control(
    changes: dict, blocked: bool
) -> None:
    """S-49: "off" sent as a low setpoint within 0.5 K of a hand-back value declared "the
    device's own control resumes" would hand the boiler back instead of stopping heating."""
    from custom_components.vtherm_smart_boiler.control_config import hand_back_value_problems

    options = parse_control(ENTITY | changes, RADIATORS, None)
    assert options.loop.off_setpoint == 10.0
    blockers = config_blockers(options, RADIATORS)
    assert ("off_setpoint_near_hand_back_value" in blockers) is blocked
    assert ("off_setpoint_near_hand_back_value" in hand_back_value_problems(options)) is blocked


@pytest.mark.parametrize(
    ("changes", "on"),
    [
        ({"topology": "gateway_with_thermostat", "hand_back": "switch"}, True),
        ({"topology": "gateway_standalone", "hand_back": "switch"}, False),
        ({"topology": "virtual", "hand_back": "timeout"}, True),  # the device decides
        ({"hand_back_value_effect": "own_control"}, True),
        ({"hand_back_value_effect": "heating_stops"}, False),
        ({"topology": "", "hand_back": "timeout"}, True),  # unknown: never off by itself
    ],
)
def test_heating_goes_back_on_where_the_boiler_returns_to_its_own_control(
    changes: dict, on: bool
) -> None:
    """S-27: the hand-back's heating part follows its effect — on where a thermostat or the
    boiler's own control takes over, left as it is where the hand-back stops heating."""
    from custom_components.vtherm_smart_boiler.control_config import hand_back_heating_on

    options = parse_control(ENTITY | changes, RADIATORS, None)
    assert hand_back_heating_on(options) is on


# --- V7: an outside change always steps aside (S-11); who keeps frost protection (S-57) ----------


@pytest.mark.parametrize(
    "reactions",
    [
        {"outside_change": "info"},  # stored by 0.2.1's form
        {"outside_change": "hand_back"},
        {"outside_change": "no longer a reaction"},  # a hand edit: neutralised, not refused
        {"outside_change": None},
        {},
        None,
    ],
)
def test_an_outside_change_always_hands_back_whatever_is_stored(reactions: object) -> None:
    """S-11 (decision 6, the user's answer H): another controller always makes the plugin step
    aside — there is no reaction to choose, and a stored "information" is neutralised."""
    data = OTGW | {"alarm_reactions": reactions}
    options = parse_control(data, RADIATORS, None)
    assert options.reaction("outside_change") is AlarmReaction.HAND_BACK
    assert "outside_change" not in options.alarm_reactions
    assert config_blockers(options, RADIATORS) == []


# --- Y1: decision 7's allow-list (S-30, S-62) ---------------------------------------------------

# Every alarm but those decision 7 lets hand back, each stored as "hand back" — as 0.2.1's form,
# an older version or a hand edit could leave them.
NOT_ALLOWED = (
    "pressure_low",
    "pressure_high",
    "flue_gas_high",
    "frequent_starts",
    "unstable_ignition",
    "pressure_falling",
    "flue_gas_rising",
    "hysteresis_drift",
    "low_flow",
    "circuit_too_hot",
    "write_failed",
    "hand_back_failed",
    "zone_unknown",
    "frost_not_warming",
    "correction_at_limit",
    "outdoor_sensor_suspect",
    "handed_back_in_frost",
    "commands_lost",
    "confirmation_missing",
    "no_zone_known",
    "demand_criterion_no_data",
    "relay_unreachable",
    "boiler_not_responding",
    "an alarm this version does not know",
)
ALWAYS = ("control_error", "boiler_link_lost", "outside_change", "monitor_failed")
# The plugin can no longer switch heating off: "off" ignored from the start (answer O), or a
# relay's "off" no longer taken in the session (decision 6 of 0.2.3); or it cannot make the boiler
# heat: "on" ignored from the start (decision 4 of 0.2.3).
OFF_NOT_TAKEN = ("heating_off_ignored", "relay_off_not_taken", "heating_on_ignored")


@pytest.mark.parametrize("data", [OTGW, OTGW | WITH_THERMOSTAT, ENTITY])
def test_only_allow_listed_alarms_may_hand_back(data: dict) -> None:
    """Decision 7: an allow-list in the code. A stored "hand back" for any other alarm — low
    pressure, a failed write, an alarm this version does not know — gives information, whatever
    the hand-back's effect; it is not even kept. Always: an internal error, the lost boiler link,
    another controller, the monitor failing, heating off or on ignored from the start (answer O;
    decision 4 of 0.2.3), a relay's "off" no longer taken in the session (decision 6 of 0.2.3)."""
    from custom_components.vtherm_smart_boiler.control_config import (
        ALWAYS_HAND_BACK_ALARMS,
        OPTIONAL_HAND_BACK_ALARMS,
    )

    assert set(ALWAYS) | set(OFF_NOT_TAKEN) == ALWAYS_HAND_BACK_ALARMS
    assert OPTIONAL_HAND_BACK_ALARMS == {"write_ignored"}
    stored = dict.fromkeys(NOT_ALLOWED, "hand_back")
    options = parse_control(data | {"alarm_reactions": stored}, RADIATORS, None)
    for alarm in NOT_ALLOWED:
        assert options.reaction(alarm) is AlarmReaction.INFO, alarm
    for alarm in (*ALWAYS, *OFF_NOT_TAKEN):
        assert options.reaction(alarm) is AlarmReaction.HAND_BACK, alarm
    assert options.alarm_reactions == {}
    assert options.reaction("pressure_low") is AlarmReaction.INFO  # the default too


def test_a_relay_never_hands_back_for_its_link() -> None:
    """X8: a relay out of reach informs ("relay unreachable"); the lost boiler link hands back
    only on the setpoint paths."""
    options = parse_control(RELAY | {"alarm_reactions": {"boiler_link_lost": "info"}}, ON_OFF, None)
    assert options.reaction("boiler_link_lost") is AlarmReaction.INFO
    assert options.reaction("relay_unreachable") is AlarmReaction.INFO
    for alarm in ("control_error", "outside_change", "monitor_failed", *OFF_NOT_TAKEN):
        assert options.reaction(alarm) is AlarmReaction.HAND_BACK, alarm


def test_own_control_resumes_is_its_own_effect() -> None:
    """Y1 rule 2: a hand-back value declared "own control", or answer F's tick on the entity
    path — the boiler's own control resumes. A gateway with an OpenTherm thermostat stays
    "thermostat takes over", a tick stored there ignored (answer M); a relay goes by its rest
    state; an undeclared virtual topology is "device decides"; stand-alone, heating stops."""
    from custom_components.vtherm_smart_boiler.control_config import (
        HandBackEffect,
        hand_back_effect,
    )

    for data, effect in (
        (ENTITY, HandBackEffect.OWN_CONTROL_RESUMES),  # a value declared "own control"
        (TICKED, HandBackEffect.OWN_CONTROL_RESUMES),  # answer F's tick
        (OTGW | WITH_THERMOSTAT, HandBackEffect.THERMOSTAT_TAKES_OVER),
        (
            OTGW | WITH_THERMOSTAT | {"own_room_controller": True},
            HandBackEffect.THERMOSTAT_TAKES_OVER,
        ),
        (
            ENTITY | {"hand_back": "timeout", "write_type": "expiring"},
            HandBackEffect.DEVICE_DECIDES,
        ),
        (OTGW, HandBackEffect.HEATING_STOPS),
        (ENTITY | {"hand_back_value_effect": "heating_stops"}, HandBackEffect.HEATING_STOPS),
    ):
        assert hand_back_effect(parse_control(data, RADIATORS, None)) is effect, data
    for rest, effect in (
        ("off", HandBackEffect.RELAY_RESTS_OFF),
        ("on", HandBackEffect.RELAY_RESTS_ON),
    ):
        for tick in (False, True):
            data = RELAY | {"relay_rest_state": rest, "own_room_controller": tick}
            assert hand_back_effect(parse_control(data, ON_OFF, None)) is effect


@pytest.mark.parametrize(
    ("data", "installation", "reaction"),
    [
        (OTGW, RADIATORS, AlarmReaction.INFO),  # stand-alone: heating would stop
        (OTGW | WITH_THERMOSTAT, RADIATORS, AlarmReaction.HAND_BACK),
        (
            OTGW | {"topology": "gateway_with_thermostat", "thermostat_kind": "on_off"},
            RADIATORS,
            AlarmReaction.INFO,  # no OpenTherm thermostat declared (control is blocked too)
        ),
        (ENTITY, RADIATORS, AlarmReaction.HAND_BACK),  # a value declared "own control"
        (TICKED, RADIATORS, AlarmReaction.HAND_BACK),  # answer F's tick
        (
            ENTITY | {"hand_back": "timeout", "write_type": "expiring"},
            RADIATORS,
            AlarmReaction.INFO,
        ),
        (ENTITY | {"hand_back_value_effect": "heating_stops"}, RADIATORS, AlarmReaction.INFO),
        (RELAY, ON_OFF, AlarmReaction.INFO),
        (RELAY | {"relay_rest_state": "on"}, ON_OFF, AlarmReaction.INFO),
        (
            RELAY | {"relay_rest_state": "on", "own_room_controller": True},
            ON_OFF,
            AlarmReaction.INFO,
        ),
    ],
)
def test_write_ignored_may_hand_back_only_where_a_thermostat_or_own_control_takes_over(
    data: dict, installation: Installation, reaction: AlarmReaction
) -> None:
    """Decision 7's one optional reaction: a write the boiler ignores hands back only where
    the user chose it and a thermostat or the boiler's own control takes over; stand-alone, with
    an undeclared effect and on the relay path — either rest state — it informs, whatever is
    stored. Without a stored choice it informs everywhere."""
    from custom_components.vtherm_smart_boiler.control_config import write_ignored_offered

    stored = data | {"alarm_reactions": {"write_ignored": "hand_back"}}
    options = parse_control(stored, installation, None)
    assert options.reaction("write_ignored") is reaction
    assert write_ignored_offered(stored) is (reaction is AlarmReaction.HAND_BACK)
    assert parse_control(data, installation, None).reaction("write_ignored") is AlarmReaction.INFO


@pytest.mark.parametrize("cause", ["heating_off_ignored", "heating_on_ignored"])
@pytest.mark.parametrize("data", [OTGW, OTGW | WITH_THERMOSTAT, ENTITY, TICKED, RELAY])
def test_heating_off_ignored_from_the_start_always_hands_back(data: dict, cause: str) -> None:
    """Answer O: the heating switch's "off" ignored from the start hands back and latches
    whatever is stored — "information" included — and whatever the effect, stand-alone
    included; so does its "on" (decision 4 of 0.2.3, SB-03). Negative: any other ignored write
    is the optional rule above — stand-alone it informs."""
    installation = ON_OFF if data is RELAY else RADIATORS
    stored = data | {"alarm_reactions": {cause: "info", "write_ignored": "hand_back"}}
    options = parse_control(stored, installation, None)
    assert options.reaction(cause) is AlarmReaction.HAND_BACK
    assert cause not in options.alarm_reactions
    if data is OTGW:
        assert options.reaction("write_ignored") is AlarmReaction.INFO


def test_the_offered_reaction_is_read_from_raw_options() -> None:
    """The form's question: offered where the hand-back returns the boiler to a thermostat or
    its own control; never for a section it cannot read."""
    from custom_components.vtherm_smart_boiler.control_config import write_ignored_offered

    assert write_ignored_offered(OTGW | WITH_THERMOSTAT)
    assert not write_ignored_offered(OTGW)
    assert not write_ignored_offered({})
    assert not write_ignored_offered({"write_path": "no such path"})
    assert not write_ignored_offered(ENTITY | {"hand_back_value_effect": "no such effect"})


@pytest.mark.parametrize(
    ("data", "after_hand_back"),
    [
        (OTGW, "boiler"),  # stand-alone: the hand-back stops heating
        (OTGW | {"topology": "gateway_with_thermostat"}, "thermostat"),
        (ENTITY | {"hand_back_value_effect": "heating_stops"}, "boiler"),
        (ENTITY | {"hand_back_value_effect": "own_control"}, "device"),
        (ENTITY | {"hand_back": "timeout", "write_type": "expiring"}, "device"),  # virtual
        (OTGW | {"topology": ""}, None),  # the effect unknown
    ],
)
def test_the_switch_says_who_keeps_frost_protection_after_a_hand_back(
    data: dict, after_hand_back: str | None
) -> None:
    """S-57: while the session controls, VT keeps frost protection through the plugin (I12.10);
    otherwise whoever the hand-back's effect leaves it with — the thermostat, the boiler's own
    (if it has one) where the hand-back stops heating, or the boiler's or the device's own
    control."""
    from custom_components.vtherm_smart_boiler.control_config import (
        FrostProtection,
        frost_protection_by,
    )

    options = parse_control(data, RADIATORS, None)
    assert frost_protection_by(options, controlling=True) is FrostProtection.VT
    shown = frost_protection_by(options, controlling=False)
    assert (None if shown is None else shown.value) == after_hand_back


# --- I12.11: no room asked of the options; the boiler's own room controller (answers F, M) ----


def test_control_asks_no_room_of_the_options() -> None:
    """I12.11: the rooms are VT's, known at run time, and VT decides whether to heat — the
    options need no room (S-04's blocker went), and none stored is no lack."""
    none = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,))
    from custom_components.vtherm_smart_boiler.control_config import CONFIG_BLOCKERS

    assert config_blockers(parse_control(OTGW, none, None), none) == []
    assert "no_zones" not in CONFIG_BLOCKERS


def test_the_own_room_controller_tick_makes_a_working_thermostat() -> None:
    """Answer F: the entity path with the virtual topology and the tick — every hand-back goes
    to the boiler's own control, and with every zone unknown the boiler is handed to it."""
    from custom_components.vtherm_smart_boiler.control_config import (
        FrostProtection,
        HandBackEffect,
        frost_protection_by,
        hand_back_effect,
        hand_back_heating_on,
        working_thermostat,
    )

    for data in (TICKED, ENTITY | {"own_room_controller": True}):
        options = parse_control(data, RADIATORS, None)
        assert options.own_room_controller
        assert hand_back_effect(options) is HandBackEffect.OWN_CONTROL_RESUMES
        assert working_thermostat(options)
        assert options.loop.control.working_thermostat
        assert hand_back_heating_on(options)  # like "device decides": the heating switch on
        assert frost_protection_by(options, controlling=False) is FrostProtection.DEVICE
        assert config_blockers(options, RADIATORS) == ["no_heating_switch"]  # decision 11


@pytest.mark.parametrize(
    "data",
    [
        ENTITY,  # a hand-back value declared "own control", without the tick
        ENTITY | {"hand_back": "timeout", "write_type": "expiring"},  # "device decides"
        TICKED | {"own_room_controller": False},
        TICKED | {"own_room_controller": "yes"},  # only a stored true ticks it
        TICKED | {"own_room_controller": None},
        {k: v for k, v in TICKED.items() if k != "own_room_controller"},  # missing: not ticked
    ],
)
def test_an_own_control_hand_back_value_without_the_tick_is_not_a_working_thermostat(
    data: dict,
) -> None:
    from custom_components.vtherm_smart_boiler.control_config import (
        HandBackEffect,
        hand_back_effect,
        working_thermostat,
    )

    options = parse_control(data, RADIATORS, None)
    # Y1: a value declared "own control" is its own effect; still no working thermostat
    # without the tick (answer F).
    expected = (
        HandBackEffect.OWN_CONTROL_RESUMES
        if data.get("hand_back") == "value"
        else HandBackEffect.DEVICE_DECIDES
    )
    assert hand_back_effect(options) is expected
    assert not working_thermostat(options)
    assert not options.loop.control.working_thermostat


def test_the_tick_on_the_relay_path_counts_only_with_rest_state_on() -> None:
    """Answer M, the rule X8 wires to the relay path: the tick counts as a working thermostat
    only where the relay rests "on" (the boiler's heat-demand contact); a relay resting "on"
    without the tick does not count, nor the tick with the rest state "off"."""
    from custom_components.vtherm_smart_boiler.control_config import relay_working_thermostat

    assert relay_working_thermostat(ticked=True, rests_on=True)
    assert not relay_working_thermostat(ticked=True, rests_on=False)
    assert not relay_working_thermostat(ticked=False, rests_on=True)
    assert not relay_working_thermostat(ticked=False, rests_on=False)


@pytest.mark.parametrize(
    ("data", "effect", "working"),
    [
        (OTGW | WITH_THERMOSTAT, "thermostat_takes_over", True),
        (OTGW, "heating_stops", False),  # stand-alone
        (OTGW | WITH_THERMOSTAT | {"write_path": "otgw_mqtt"}, "thermostat_takes_over", True),
        (TICKED | WITH_THERMOSTAT, "thermostat_takes_over", True),
        (TICKED | {"topology": "gateway_standalone"}, "heating_stops", False),
    ],
)
def test_a_tick_stored_with_a_gateway_is_ignored(data: dict, effect: str, working: bool) -> None:
    """Answer M: the tick is not offered with a gateway — the thermostat on its terminals
    already counts, and with nothing on them a hand-back stops heating anyway. A tick stored
    there (hand-edited, left from another path or topology) changes nothing."""
    from custom_components.vtherm_smart_boiler.control_config import (
        hand_back_effect,
        working_thermostat,
    )

    ticked = parse_control(data | {"own_room_controller": True}, RADIATORS, None)
    plain = parse_control(data, RADIATORS, None)
    for options in (ticked, plain):
        shown = hand_back_effect(options)
        assert shown is not None
        assert shown.value == effect
        assert working_thermostat(options) is working
        assert options.loop.control.working_thermostat is working


def test_a_tick_with_a_hand_back_value_that_stops_heating_is_ignored() -> None:
    """Refused in the form; hand-edited, the cautious reading: heating stops, no working
    thermostat."""
    from custom_components.vtherm_smart_boiler.control_config import (
        HandBackEffect,
        hand_back_effect,
        working_thermostat,
    )

    data = ENTITY | {"hand_back_value_effect": "heating_stops", "own_room_controller": True}
    options = parse_control(data, RADIATORS, None)
    assert hand_back_effect(options) is HandBackEffect.HEATING_STOPS
    assert not working_thermostat(options)


# --- X4: stored values, the circuit alarm information only (decision 10) ----------------------


@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"hard_min": ""}, "hard_min"),  # emptied by hand: no value to run on
        ({"decision_interval_min": ""}, "decision_interval_min"),
        ({"hard_max": True}, "hard_max"),
        ({"curve": ["slope", 1.0]}, "curve"),
        ({"curve": CURVE | {"shift": "inf"}}, "shift"),
        ({"curve": {"slope": 9.0}}, "slope"),  # I14.11: beyond the makers' bounds
        ({"alarm_reactions": ["write_ignored"]}, "alarm_reactions"),
        ({"hand_back_value": "nan"}, "hand_back_value"),
        ({"off_setpoint": -1}, "off_setpoint"),
    ],
)
def test_stored_control_values_the_form_would_not_take_are_refused(changes: dict, key: str) -> None:
    """PB-06, PB-24: a control value not finite, outside the form's bounds, emptied, a flag
    that is not a yes or no, or a part of another shape raises ``ValueError`` naming it."""
    with pytest.raises(ValueError, match=key):
        parse_control(OTGW | changes, RADIATORS, None)


def test_stored_control_values_left_out_take_their_defaults() -> None:
    """The negative of PB-24: values not stored (``None``) take their cautious defaults."""
    stored = dict.fromkeys(("hard_min", "hand_back_value", "curve"))
    control = parse_control(OTGW | stored | {"curve": CURVE}, RADIATORS, None).loop.control
    assert control.limits.hard_min == 20.0


def test_the_circuit_too_hot_alarm_is_information_only() -> None:
    """Decision 10: an information alarm — no hand-back, whatever an edited option says."""
    options = parse_control(
        OTGW | {"alarm_reactions": {"circuit_too_hot": "hand_back"}}, RADIATORS, None
    )
    assert options.reaction("circuit_too_hot") is AlarmReaction.INFO


# --- X5: configuration refused among the blockers (hand-edited options) --------------------------

SWITCHES = ENTITY | {
    "ch_entity": "switch.ch",
    "ch_write_type": "held",
    "hand_back": "switch",
    "hand_back_entity_write_type": "held",
}


@pytest.mark.parametrize(
    ("data", "blocked"),
    [
        (SWITCHES | {"hand_back_entity": "switch.ch"}, True),  # T-38: heating and external
        (ENTITY | {"hand_back": "switch", "hand_back_entity": "number.boiler_flow"}, True),
        (ENTITY | {"ch_entity": "number.boiler_flow", "ch_write_type": "held"}, True),
        (SWITCHES | {"hand_back_entity": "switch.external"}, False),
        (SWITCHES | {"hand_back_entity": "switch.ch", "ch_entity": ""}, False),  # left empty
        (SWITCHES | {"hand_back_entity": "switch.ch", "ch_entity": None}, False),
        (SWITCHES | {"hand_back_entity": ""}, False),  # missing: "no_hand_back", not a duplicate
        # A switch stored for another method is not used: no second role.
        (SWITCHES | {"hand_back_entity": "switch.ch", "hand_back": "value"}, False),
    ],
)
def test_a_hand_back_switch_that_is_the_heating_switch_blocks(data: dict, blocked: bool) -> None:
    """X5.1 (P-03, T-38): the heating switch, the external-control switch and the setpoint
    entity are pairwise different — one entity in two roles would be switched on and off by
    every hand-back for ever. Hand-edited options get the blocker; a role left empty or not in
    use is no duplicate."""
    from custom_components.vtherm_smart_boiler.control_config import one_entity_in_two_roles

    options = parse_control(data, RADIATORS, None)
    blockers = config_blockers(options, RADIATORS)
    assert ("hand_back_switch_is_heating_switch" in blockers) is blocked
    assert one_entity_in_two_roles(options) is blocked


@pytest.mark.parametrize(
    ("path", "topology", "blocked"),
    [
        ("opentherm_gw", "virtual", True),
        ("otgw_mqtt", "virtual", True),
        ("opentherm_gw", "gateway_standalone", False),
        ("otgw_mqtt", "gateway_with_thermostat", False),
        ("entity", "virtual", False),
        ("entity", "gateway_standalone", False),
        ("entity", "gateway_with_thermostat", False),
        ("opentherm_gw", "", False),  # "no_topology" says it
    ],
)
def test_the_topology_must_suit_the_path(path: str, topology: str, blocked: bool) -> None:
    """X5.4 (P-44): the pairing the form checks is a blocker too, from one table."""
    from custom_components.vtherm_smart_boiler.control_config import PATH_TOPOLOGIES

    assert set(PATH_TOPOLOGIES) == set(WritePath)  # every path has its topologies
    data = (
        (ENTITY | {"ch_entity": "switch.ch", "ch_write_type": "held"}) if path == "entity" else OTGW
    )
    options = parse_control(data | {"write_path": path, "topology": topology}, RADIATORS, None)
    assert ("topology_not_for_path" in config_blockers(options, RADIATORS)) is blocked


@pytest.mark.parametrize(
    ("changes", "blocked"),
    [
        ({}, True),  # no heating switch: "off" would be a low setpoint
        ({"ch_entity": ""}, True),
        ({"ch_entity": None}, True),
        ({"ch_entity": "switch.ch"}, True),  # its write type not declared: unknown
        ({"ch_entity": "switch.ch", "ch_write_type": "unknown"}, True),
        ({"ch_entity": "switch.ch", "ch_write_type": "persistent"}, True),
        ({"ch_entity": "switch.ch", "ch_write_type": "held"}, False),
        ({"ch_entity": "switch.ch", "ch_write_type": "expiring"}, False),
    ],
)
def test_control_without_a_heating_switch_is_blocked(changes: dict, blocked: bool) -> None:
    """Decision 11 (S-39): until the user lifts it at K4, control needs a heating switch the
    boiler does not store; without one, "off" would be a low setpoint, and whether that stops
    the boiler and its pump is not known — such installations get the monitor. The gateway paths
    always switch heating with CH; the block is lifted in one place."""
    from custom_components.vtherm_smart_boiler import control_config

    options = parse_control(ENTITY | changes, RADIATORS, None)
    assert ("no_heating_switch" in config_blockers(options, RADIATORS)) is blocked
    for path in ("opentherm_gw", "otgw_mqtt"):
        data = OTGW | {"write_path": path, "mqtt_top": "t", "mqtt_node": "n"}
        gateway = parse_control(data, RADIATORS, None)
        assert "no_heating_switch" not in config_blockers(gateway, RADIATORS)
    assert control_config.OFF_AS_LOW_SETPOINT_ALLOWED is False  # K4 decides


def test_the_heating_switch_block_is_lifted_in_one_place(monkeypatch: pytest.MonkeyPatch) -> None:
    from custom_components.vtherm_smart_boiler import control_config

    monkeypatch.setattr(control_config, "OFF_AS_LOW_SETPOINT_ALLOWED", True)
    assert config_blockers(parse_control(ENTITY, RADIATORS, None), RADIATORS) == []


def test_the_lowest_water_at_or_above_the_curve_is_a_blocker() -> None:
    """X5.8 (P-68; provisional, K4), I14.11: the lowest water temperature at or above the curve
    even at its design point would make the curve count for nothing. A curve steeper than the
    highest water temperature is no problem: the limits hold it, as a boiler's own limit holds
    its curve."""
    from custom_components.vtherm_smart_boiler.control_config import curve_problems

    shallow = parse_control(OTGW | {"curve": {"slope": 0.2}, "hard_min": 30}, RADIATORS, None)
    assert "hard_min_not_below_design_flow" in config_blockers(shallow, RADIATORS)  # 27 °C
    steep = parse_control(OTGW | {"curve": {"slope": 4.0}, "hard_max": 50}, RADIATORS, None)
    assert config_blockers(steep, RADIATORS) == []
    assert curve_problems(None, 25.0) == []  # nothing entered: nothing checked


def test_the_curve_defaults_pass_the_cross_field_checks() -> None:
    """Negative: a slope of 1 with the defaults passes every check. I14.12: a curve without a
    slope (a hand edit, never a save) runs on the default its rooms give — 1.2 for radiators —
    and blocks nothing."""
    assert config_blockers(parse_control(OTGW, RADIATORS, None), RADIATORS) == []
    unset = parse_control(OTGW | {"curve": {}}, RADIATORS, None)
    assert config_blockers(unset, RADIATORS) == []
    assert unset.loop.control.curve == curve_of(1.2, 0.0)


def test_the_default_slope_is_stored_where_the_curve_sets_the_water() -> None:
    """I14.12 (the owner's decision of 2026-11-30): a section that sets the water and holds no
    slope gets the default its curve's rooms give — 0.5 all underfloor, else 1.2 —, with the
    shift it holds; a slope held stays; nothing for the relay or a section with no path."""
    underfloor = frozenset({EmitterType.UNDERFLOOR})
    fresh = with_default_slope({"write_path": "opentherm_gw"}, underfloor)
    assert fresh["curve"] == {"slope": 0.5, "shift": 0.0}
    shifted = with_default_slope({"write_path": "entity", "curve": {"shift": 2.0}}, frozenset())
    assert shifted["curve"] == {"slope": 1.2, "shift": 2.0}
    odd = with_default_slope({"write_path": "otgw_mqtt", "curve": "steep"}, underfloor)
    assert odd["curve"] == {"slope": 0.5, "shift": 0.0}
    held = {"write_path": "opentherm_gw", "curve": {"slope": 0.9, "shift": 1.0}}
    assert with_default_slope(held, underfloor) == held
    for section in ({}, {"write_path": "relay"}, {"write_path": ""}):
        assert "curve" not in with_default_slope(section, underfloor), section
    # A section the parser gets without a slope (a hand edit) runs on the same default.
    floor = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (MAIN,),
        (Zone("climate.a", "main", EmitterType.UNDERFLOOR),),
    )
    assert parse_control(OTGW | {"curve": {}}, floor, None).loop.control.curve == curve_of(0.5, 0)


def test_a_passive_fixed_circuit_needs_its_temperature() -> None:
    """Negative: a thermostatic mixing valve without its temperature stays a configuration
    error — the setting tells the zones what water they get."""
    from custom_components.vtherm_smart_boiler.config import ConfigError, EntryConfig

    missing = {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "circuits": [{"id": "main", "control": "passive_fixed"}],
    }
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(missing)
    assert err.value.code == "fixed_temperature_missing"


def test_one_entity_for_two_signals_is_a_blocker() -> None:
    """X5.2: a signal dropped because its entity feeds an earlier one blocks control."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    options = parse_control(OTGW, RADIATORS, None)
    assert config_blockers(options, RADIATORS, {Signal.RETURN: Signal.FLOW}) == [
        "entity_for_two_signals"
    ]
    assert config_blockers(options, RADIATORS, {}) == []


def test_the_option_key_lists_are_one_each() -> None:
    """P-71: the writable-entity step's answers and what a hand-back goes through are listed
    once, in the control options — with what judges it (PB-09); the gateway and the MQTT topics
    among them are the "Boiler interface" item's (I8, decision D2)."""
    from custom_components.vtherm_smart_boiler import config_flow
    from custom_components.vtherm_smart_boiler.control_config import (
        HAND_BACK_KEYS,
        INTERFACE_CONTROL_KEYS,
        MQTT_TOPIC_KEYS,
        TARGET_KEYS,
    )

    assert set(HAND_BACK_KEYS) <= {*TARGET_KEYS, *INTERFACE_CONTROL_KEYS, *MQTT_TOPIC_KEYS}
    assert not set(TARGET_KEYS) & {*INTERFACE_CONTROL_KEYS, *MQTT_TOPIC_KEYS}
    assert config_flow.fixed_keys is fixed_keys
    assert config_flow.TARGET_KEYS is TARGET_KEYS
    assert not hasattr(config_flow, "ENTITY_STEP_KEYS")


@pytest.mark.parametrize(
    ("data", "writes"),
    [
        ({"write_path": "opentherm_gw"}, True),
        ({"write_path": "otgw_mqtt"}, True),
        ({"write_path": "entity", "ch_entity": "switch.ch", "ch_write_type": "held"}, True),
        ({"write_path": "entity", "ch_entity": "switch.ch", "ch_write_type": "sometimes"}, False),
        ({"write_path": "entity", "ch_entity": "switch.ch", "ch_write_type": None}, False),
        ({"write_path": "entity", "ch_write_type": "held"}, False),
    ],
)
def test_heating_writes_are_read_from_the_stored_options(data: dict, writes: bool) -> None:
    """The form's reading of whether "off" is a low setpoint (P-25): a write type this version
    does not know counts as none."""
    from custom_components.vtherm_smart_boiler.control_config import heating_writes

    assert heating_writes(data) is writes


# --- X6: what is wired to the gateway's thermostat terminals (decision 1, S-01, answer K); the
# lowest water temperature (decision 2, S-02); the wall thermostat on a gateway -------------------

GATEWAY_TOPOLOGIES = ("gateway_with_thermostat", "gateway_standalone")
# Every write path that takes a gateway topology asks the question.
GATEWAY_PATHS = {
    "opentherm_gw": OTGW,
    "otgw_mqtt": OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw"},
    "entity": ENTITY | {"ch_entity": "switch.ch", "ch_write_type": "held"},
}
KIND_BLOCKERS = {
    "thermostat_on_off",
    "thermostat_kind_unknown",
    "thermostat_kind_dont_know",
    "thermostat_kind_contradicts_topology",
}


def _kind_blockers(data: dict) -> list[str]:
    options = parse_control(data, RADIATORS, None)
    return [b for b in config_blockers(options, RADIATORS) if b in KIND_BLOCKERS]


def _without_kind(data: dict) -> dict:
    return {key: value for key, value in data.items() if key != "thermostat_kind"}


@pytest.mark.parametrize("path", sorted(GATEWAY_PATHS))
@pytest.mark.parametrize("topology", GATEWAY_TOPOLOGIES)
@pytest.mark.parametrize(
    ("kind", "blocker"),
    [
        ("on_off", "thermostat_on_off"),
        ("unknown", "thermostat_kind_dont_know"),  # its own text (PB-73)
        ("missing", "thermostat_kind_unknown"),  # an entry from before 0.2.2 (answer K)
        (None, "thermostat_kind_unknown"),
        ("", "thermostat_kind_unknown"),
        ("a kind this version does not know", "thermostat_kind_unknown"),
        (7, "thermostat_kind_unknown"),
    ],
)
def test_the_thermostat_kind_decides_whether_a_gateway_may_be_controlled(
    path: str, topology: str, kind: object, blocker: str
) -> None:
    """Decision 1 (S-01; T-07's core part): an on/off contact on the gateway's thermostat
    terminals would be masked by the gateway's ``CH=0`` after a crash while "off", so control is
    blocked for it; "I don't know", a missing answer or one that cannot be read block too — the
    parse never raises for it. The monitor is not concerned."""
    data = GATEWAY_PATHS[path] | {"topology": topology}
    data = _without_kind(data) if kind == "missing" else data | {"thermostat_kind": kind}
    assert _kind_blockers(data) == [blocker]


@pytest.mark.parametrize("path", sorted(GATEWAY_PATHS))
@pytest.mark.parametrize(
    ("topology", "kind"),
    [("gateway_with_thermostat", "opentherm"), ("gateway_standalone", "none")],
)
def test_a_kind_that_fits_the_topology_allows_control(path: str, topology: str, kind: str) -> None:
    """Negative: an OpenTherm thermostat with a thermostat, nothing stand-alone — no blocker of
    the kind, and none at all on the gateway paths."""
    data = GATEWAY_PATHS[path] | {"topology": topology, "thermostat_kind": kind}
    assert _kind_blockers(data) == []
    if path != "entity":
        assert config_blockers(parse_control(data, RADIATORS, None), RADIATORS) == []


@pytest.mark.parametrize("path", sorted(GATEWAY_PATHS))
@pytest.mark.parametrize(
    ("topology", "kind"),
    [("gateway_standalone", "opentherm"), ("gateway_with_thermostat", "none")],
)
def test_a_kind_that_contradicts_the_topology_blocks(path: str, topology: str, kind: str) -> None:
    """An OpenTherm thermostat with stand-alone, nothing with a thermostat: refused in the form,
    and a blocker for options that reach the plugin without it."""
    data = GATEWAY_PATHS[path] | {"topology": topology, "thermostat_kind": kind}
    assert _kind_blockers(data) == ["thermostat_kind_contradicts_topology"]


@pytest.mark.parametrize("kind", [None, "on_off", "unknown", "opentherm", "none", "garbage"])
def test_no_kind_is_needed_without_a_gateway_topology(kind: str | None) -> None:
    """The virtual topology (a controller on Home Assistant's side) has no thermostat terminals
    to ask about: no blocker of the kind, whatever a hand edit stored; nor with the monitor mode
    or no topology, which have their own blockers."""
    data = _without_kind(ENTITY) | {"ch_entity": "switch.ch", "ch_write_type": "held"}
    if kind is not None:
        data["thermostat_kind"] = kind
    assert _kind_blockers(data) == []
    assert config_blockers(parse_control(data, RADIATORS, None), RADIATORS) == []
    for topology, own in (("", "no_topology"),):
        blockers = config_blockers(
            parse_control(OTGW | {"topology": topology, "thermostat_kind": kind}, RADIATORS, None),
            RADIATORS,
        )
        assert own in blockers
        assert not KIND_BLOCKERS & set(blockers)


def test_the_kind_is_read_and_a_missing_answer_is_told() -> None:
    """The kind as stored; missing or unreadable, no answer (``None``) — which, on a gateway
    topology, raises the repair issue asking for it (answer K). An explicit "I don't know" is an
    answer: blocked, no issue."""
    from custom_components.vtherm_smart_boiler.control_config import (
        ThermostatKind,
        thermostat_kind_missing,
    )

    assert parse_control(OTGW, RADIATORS, None).thermostat_kind is ThermostatKind.NONE
    for stored in (None, "", "garbage", 3):
        options = parse_control(OTGW | {"thermostat_kind": stored}, RADIATORS, None)
        assert options.thermostat_kind is None
        assert thermostat_kind_missing(options)
    options = parse_control(_without_kind(OTGW), RADIATORS, None)
    assert thermostat_kind_missing(options)
    unknown = parse_control(OTGW | {"thermostat_kind": "unknown"}, RADIATORS, None)
    assert unknown.thermostat_kind is ThermostatKind.UNKNOWN
    assert not thermostat_kind_missing(unknown)
    assert not thermostat_kind_missing(parse_control(OTGW, RADIATORS, None))
    virtual = parse_control(_without_kind(ENTITY), RADIATORS, None)
    assert not thermostat_kind_missing(virtual)
    assert not thermostat_kind_missing(parse_control({}, RADIATORS, None))  # no control


@pytest.mark.parametrize(
    ("kind", "working"),
    [("opentherm", True), ("on_off", False), ("unknown", False), (None, False)],
)
def test_a_working_thermostat_on_a_gateway_is_a_declared_opentherm_one(
    kind: str | None, working: bool
) -> None:
    """Decision 3 (answers F, M): with every zone unknown the boiler goes to a working
    thermostat — on a gateway only an OpenTherm thermostat declared on its terminals."""
    from custom_components.vtherm_smart_boiler.control_config import working_thermostat

    data = OTGW | {"topology": "gateway_with_thermostat", "thermostat_kind": kind}
    options = parse_control(data, RADIATORS, None)
    assert working_thermostat(options) is working
    assert options.loop.control.working_thermostat is working


def test_the_lowest_water_temperature_defaults_to_20() -> None:
    """Decision 2 (provisional, K4): one setting, the lowest water temperature (key ``hard_min``,
    10–50 °C), default 20 °C; a value stored is kept."""
    from custom_components.vtherm_smart_boiler.control_config import CONTROL_DEFAULTS

    assert CONTROL_DEFAULTS["hard_min"] == 20.0
    parsed = parse_control(_without_kind(OTGW) | {"thermostat_kind": "none"}, RADIATORS, None)
    assert parsed.loop.control.limits.hard_min == 20.0
    for stored, read in ((None, 20.0), (25, 25.0), (30.5, 30.5)):
        options = parse_control(OTGW | {"hard_min": stored}, RADIATORS, None)
        assert options.loop.control.limits.hard_min == read


@pytest.mark.parametrize(
    ("data", "applies"),
    [
        (OTGW | WITH_THERMOSTAT, True),
        (GATEWAY_PATHS["entity"] | WITH_THERMOSTAT, True),
        (OTGW | {"topology": "gateway_with_thermostat", "thermostat_kind": "on_off"}, False),
        (OTGW | {"topology": "gateway_with_thermostat", "thermostat_kind": None}, False),
        (OTGW, False),  # stand-alone
        (ENTITY, False),  # virtual
        ({}, False),
    ],
)
def test_the_wall_thermostat_is_shown_only_for_an_opentherm_thermostat_on_a_gateway(
    data: dict, applies: bool
) -> None:
    from custom_components.vtherm_smart_boiler.control_config import wall_thermostat_applies

    assert wall_thermostat_applies(parse_control(data, RADIATORS, None)) is applies


# --- X8: on/off control through a relay (class 3) ---------------------------------------------


def test_relay_control_needs_an_on_off_boiler() -> None:
    """R1: on/off + relay + an entity — none of the path's blockers; a flow-setpoint boiler with
    the relay, or an on/off boiler with a setpoint path — ``path_not_for_boiler_class``; curve
    only and read only — ``boiler_class_no_control``."""
    assert config_blockers(parse_control(RELAY, ON_OFF, None), ON_OFF) == []
    flow = parse_control(RELAY, RADIATORS, None)
    assert config_blockers(flow, RADIATORS) == ["path_not_for_boiler_class"]
    on_off_entity = parse_control(ENTITY, ON_OFF, None)
    assert "path_not_for_boiler_class" in config_blockers(on_off_entity, ON_OFF)
    for boiler_class in (BoilerClass.CURVE_ONLY, BoilerClass.READ_ONLY):
        installation = Installation(
            Boiler(boiler_class), (Circuit("main"),), (Zone("climate.a", "main"),)
        )
        blockers = config_blockers(parse_control(RELAY, installation, None), installation)
        assert "boiler_class_no_control" in blockers
        assert "path_not_for_boiler_class" not in blockers


@pytest.mark.parametrize(
    ("entity", "blocker"),
    [
        (None, "no_relay_entity"),
        ("", "no_relay_entity"),
        ("input_boolean.x", "relay_domain_not_supported"),
        ("light.x", "relay_domain_not_supported"),
        ("switch.x", None),
        ("climate.x", None),
    ],
)
def test_a_relay_is_a_switch_or_a_climate(entity: str | None, blocker: str | None) -> None:
    """R2: a switch, or a boiler thermostat entity; never a helper, which confirms nothing."""
    data = {**RELAY, "relay_entity": entity}
    blockers = config_blockers(parse_control(data, ON_OFF, None), ON_OFF)
    assert blockers == ([] if blocker is None else [blocker])


@pytest.mark.parametrize(
    ("tick", "blocked"), [(None, True), (False, True), ("yes", True), (True, False)]
)
def test_relay_control_needs_the_separate_contact_tick(tick: object, blocked: bool) -> None:
    """Answer G: without the tick "this is a separate relay contact, not a setting stored in the
    boiler's memory", control does not start; only a clear "yes" counts."""
    data = {**RELAY, "relay_is_separate_contact": tick}
    options = parse_control(data, ON_OFF, None)
    assert options.relay.separate_contact is (not blocked)
    blockers = config_blockers(options, ON_OFF)
    assert ("relay_contact_not_confirmed" in blockers) is blocked


def test_water_temperature_control_needs_flame_and_flow() -> None:
    """R4: flame and flow are optional for the entry; control of the water temperature needs
    both mapped — the relay path needs neither."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    water = parse_control(OTGW, RADIATORS, None)
    both = frozenset({Signal.FLAME, Signal.FLOW})
    assert config_blockers(water, RADIATORS, signals=both) == []
    assert config_blockers(water, RADIATORS, signals=()) == ["no_flame_signal", "no_flow_signal"]
    assert config_blockers(water, RADIATORS, signals={Signal.FLAME}) == ["no_flow_signal"]
    assert config_blockers(water, RADIATORS, signals={Signal.FLOW}) == ["no_flame_signal"]
    for data in (ENTITY, OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "t", "mqtt_node": "n"}):
        found = config_blockers(parse_control(data, RADIATORS, None), RADIATORS, signals=())
        assert {"no_flame_signal", "no_flow_signal"} <= set(found)
    relay = parse_control(RELAY, ON_OFF, None)
    assert config_blockers(relay, ON_OFF, signals=()) == []


def test_relay_settings_have_cautious_defaults() -> None:
    """R3: unanswered, each setting takes its cautious reading — its state report "I don't
    know" (blind repeats), its state after a power cut "I don't know", a timer "I don't know",
    the repeat interval 300 s, the rest state "off", no power proof, the tick not given."""
    from custom_components.vtherm_smart_boiler.control_config import RelayOptions
    from custom_components.vtherm_smart_boiler.core.relay import (
        RelayPowerOn,
        RelayReports,
        RelayRest,
        RelayTimer,
    )

    options = parse_control({"write_path": "relay", "relay_entity": "switch.r"}, ON_OFF, None)
    relay = options.relay
    assert relay == RelayOptions(entity="switch.r")
    assert relay.reports is RelayReports.UNKNOWN
    assert relay.power_on is RelayPowerOn.UNKNOWN
    assert relay.timer is RelayTimer.UNKNOWN
    assert relay.timer_min is None
    assert relay.repeat_s == 300.0
    assert relay.rest is RelayRest.OFF
    assert relay.heats_above_w is None
    assert not relay.separate_contact
    assert not options.own_room_controller
    loop = options.loop
    assert loop.relay is not None
    assert not loop.relay.reports_state  # blind repeats
    assert loop.relay.renew_s == 300.0  # "it may have a timer": "on" repeated
    control = loop.control
    assert control.on_off
    assert control.stale_hand_back_s is None  # the link is the relay (R6)
    assert not control.comfort_correction


@pytest.mark.parametrize("length", [None, "", 0, 121, "soon"])
def test_a_declared_timer_without_its_length_is_read_as_unknown(length: object) -> None:
    from custom_components.vtherm_smart_boiler.core.relay import RelayTimer

    data = {**RELAY, "relay_off_timer": "minutes", "relay_off_timer_min": length}
    options = parse_control(data, ON_OFF, None)
    assert options.relay.timer is RelayTimer.UNKNOWN
    assert options.loop.relay is not None
    assert options.loop.relay.renew_s == 300.0
    declared = parse_control({**data, "relay_off_timer_min": 10}, ON_OFF, None)
    assert declared.relay.timer is RelayTimer.MINUTES
    assert declared.loop.relay is not None
    assert declared.loop.relay.timer_s == 600.0


def _timer_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and "switch-off timer" in record.getMessage()
    ]


@pytest.mark.parametrize("length", [5, 9, 9.9, "5", 1, 0])
def test_a_declared_timer_shorter_than_ten_minutes_is_read_as_unknown_and_logged(
    length: object, caplog: pytest.LogCaptureFixture
) -> None:
    """K4.2 (decided by the user 2026-10-03): the shortest timer the plugin takes for the relay's
    own is 10 min. A declared length below it — stored by an earlier build, or edited by hand —
    is read as "I don't know" (the cautious reading: "on" repeated, its switch-offs counted
    toward answer N), with a warning in the log naming it. 10 min itself is taken, silently."""
    from custom_components.vtherm_smart_boiler.core.relay import RelayTimer

    data = {**RELAY, "relay_off_timer": "minutes", "relay_off_timer_min": length}
    options = parse_control(data, ON_OFF, None)
    assert options.relay.timer is RelayTimer.UNKNOWN
    assert options.relay.timer_min is None
    assert options.loop.relay is not None
    assert options.loop.relay.timer is RelayTimer.UNKNOWN
    assert options.loop.relay.timer_s is None
    warnings = _timer_warnings(caplog)
    assert len(warnings) == 1
    assert repr(length) in warnings[0]
    assert "10" in warnings[0]
    caplog.clear()
    declared = parse_control({**data, "relay_off_timer_min": 10}, ON_OFF, None)
    assert declared.relay.timer is RelayTimer.MINUTES
    assert declared.loop.relay is not None
    assert declared.loop.relay.timer_s == 600.0
    assert _timer_warnings(caplog) == []


@pytest.mark.parametrize("timer", ["minutes", "unknown", "none"])
@pytest.mark.parametrize("length", ["missing", None, ""])
def test_no_timer_length_gives_no_short_timer_warning(
    timer: str, length: object, caplog: pytest.LogCaptureFixture
) -> None:
    """Negatives (K4.2): with no length stored — missing, ``None`` or empty — nothing is below
    10 min, so nothing is logged; a declared timer without its length is read as "I don't know"
    as before, and "I don't know" and "none" stay as they are."""
    from custom_components.vtherm_smart_boiler.core.relay import RelayTimer

    data = {**RELAY, "relay_off_timer": timer}
    if length != "missing":
        data["relay_off_timer_min"] = length
    options = parse_control(data, ON_OFF, None)
    expected = RelayTimer.NONE if timer == "none" else RelayTimer.UNKNOWN
    assert options.relay.timer is expected
    assert options.relay.timer_min is None
    assert _timer_warnings(caplog) == []


@pytest.mark.parametrize(
    ("raw", "read"),
    [
        (None, 300.0),
        ("", 300.0),
        (10, 10.0),
        (60, 60.0),
        (300, 300.0),
        (5, 300.0),
        (301, 300.0),
        ("x", 300.0),
    ],
)
def test_the_repeat_interval_stays_within_10_to_300_s(raw: object, read: float) -> None:
    """A hand-edited value outside 10–300 s is read as 300 s."""
    options = parse_control({**RELAY, "relay_repeat_s": raw}, ON_OFF, None)
    assert options.relay.repeat_s == read
    assert options.loop.relay is not None
    assert options.loop.relay.repeat_s == read


@pytest.mark.parametrize(
    ("rest", "effect", "heating_on", "frost_by"),
    [
        (None, "relay_rests_off", False, "boiler"),
        ("off", "relay_rests_off", False, "boiler"),
        ("on", "relay_rests_on", True, "device"),
    ],
)
def test_the_rest_state_decides_the_hand_back_effect(
    rest: str | None, effect: str, heating_on: bool, frost_by: str
) -> None:
    """R9: on the relay path the hand-back's effect is the rest state — with the tick too, which
    is read by itself there (answer M)."""
    from custom_components.vtherm_smart_boiler.control_config import (
        frost_protection_by,
        hand_back_effect,
        hand_back_heating_on,
    )

    for tick in (False, True):
        data = {**RELAY, "relay_rest_state": rest, "own_room_controller": tick}
        options = parse_control(data, ON_OFF, None)
        shown = hand_back_effect(options)
        assert shown is not None
        assert shown.value == effect
        assert hand_back_heating_on(options) is heating_on
        by = frost_protection_by(options, controlling=False)
        assert by is not None
        assert by.value == frost_by


def test_the_own_room_controller_tick_counts_on_the_relay_path_with_rest_state_on() -> None:
    """Answers F, M wired: the tick is offered on the relay path, and counts as a working
    thermostat only with the rest state "on"."""
    from custom_components.vtherm_smart_boiler.control_config import (
        own_room_controller_offered,
        working_thermostat,
    )

    assert own_room_controller_offered(WritePath.RELAY, None)
    for tick, rest, working in (
        (True, "on", True),
        (True, "off", False),
        (False, "on", False),
        (False, "off", False),
    ):
        data = {**RELAY, "own_room_controller": tick, "relay_rest_state": rest}
        options = parse_control(data, ON_OFF, None)
        assert options.own_room_controller is tick
        assert working_thermostat(options) is working
        assert options.loop.control.working_thermostat is working


def test_the_circuit_rules_do_not_apply_to_a_relay() -> None:
    """R1: the relay sets no water temperature — the circuit, curve, topology and read-back
    blockers do not apply; VT's helper does (I12)."""
    two = Installation(
        Boiler(BoilerClass.ON_OFF),
        (Circuit("a"), Circuit("b", CircuitControl.SEPARATE)),
        (Zone("climate.a", "a", EmitterType.UNDERFLOOR),),
    )
    assert config_blockers(parse_control(RELAY, two, None), two) == []
    unhelped = parse_control({**RELAY, "vt_boiler_helper": ""}, ON_OFF, None)
    assert config_blockers(unhelped, ON_OFF) == ["no_vt_boiler_helper"]
    no_zones = Installation(Boiler(BoilerClass.ON_OFF), (Circuit("main"),))
    assert config_blockers(parse_control(RELAY, no_zones, None), no_zones) == []


def test_the_relay_in_another_role_is_a_blocker() -> None:
    """R2: the relay is none of the entities the options use in another role."""
    data = {**RELAY, "restart_entity": "switch.boiler_relay"}
    assert config_blockers(parse_control(data, ON_OFF, None), ON_OFF) == ["relay_in_another_role"]
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    options = parse_control(RELAY, ON_OFF, None)
    mapped = {Signal.PUMP_RUNNING: "switch.boiler_relay"}
    assert config_blockers(options, ON_OFF, signals=mapped) == ["relay_in_another_role"]


def test_no_hand_back_for_an_ignored_write_on_the_relay_path() -> None:
    """Decision 7: the reaction to an ignored write is never offered on the relay path — stored
    ones are neutralised."""
    data = {
        **RELAY,
        "alarm_reactions": {"write_ignored": "hand_back", "pressure_low": "hand_back"},
    }
    options = parse_control(data, ON_OFF, None)
    assert options.reaction("write_ignored") is AlarmReaction.INFO
    assert options.reaction("pressure_low") is AlarmReaction.INFO  # Y1: not on the allow-list


def test_the_relay_is_named_among_the_entities_control_uses() -> None:
    from custom_components.vtherm_smart_boiler.control_config import (
        ENTITY_KEYS,
        HAND_BACK_KEYS,
        TARGET_KEYS,
        rename_in_control,
    )

    options = parse_control(RELAY, ON_OFF, None)
    assert "switch.boiler_relay" in options.entities
    assert "relay_entity" in ENTITY_KEYS
    assert {"relay_entity", "relay_rest_state"} <= set(HAND_BACK_KEYS)
    assert {
        "relay_entity",
        "relay_reports_state",
        "relay_power_on_state",
        "relay_off_timer",
        "relay_off_timer_min",
        "relay_repeat_s",
        "relay_rest_state",
        "boiler_heats_above_w",
        "relay_is_separate_contact",
        "hand_back_timeout_min",  # dropped with the write path, as every hand-back answer
    } <= set(TARGET_KEYS)
    renamed = rename_in_control(RELAY, "switch.boiler_relay", "switch.new")
    assert renamed["relay_entity"] == "switch.new"


@pytest.mark.parametrize(
    ("raw", "read"),
    [(None, None), ("", None), (9, None), (10, 10.0), (10000, 10000.0), (10001, None)],
)
def test_the_power_proof_threshold_is_read_within_its_range(
    raw: object, read: float | None
) -> None:
    options = parse_control({**RELAY, "boiler_heats_above_w": raw}, ON_OFF, None)
    assert options.relay.heats_above_w == read


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("relay_reports_state", "maybe"),
        ("relay_power_on_state", "sometimes"),
        ("relay_off_timer", "weekly"),
        ("relay_rest_state", "half"),
    ],
)
def test_a_relay_value_this_version_does_not_know_is_refused(key: str, value: str) -> None:
    """P-70: an option value this version does not know is not passed off as a known one."""
    with pytest.raises(ValueError, match="is not a valid"):
        parse_control({**RELAY, key: value}, ON_OFF, None)


def test_a_relay_not_picked_has_no_other_role() -> None:
    from custom_components.vtherm_smart_boiler.control_config import relay_in_another_role

    options = parse_control({"write_path": "relay"}, ON_OFF, None)
    assert not relay_in_another_role(options, {})


# --- P-115: the precedence of the configuration blockers, as a table ---------------------------
# Several lacks at once, and which of them the list names, in its order: the table the split of
# ``config_blockers`` must keep green.

_NO_ZONES = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,))
# I14.1: a straight circuit whose answer about underfloor without a mixer is missing.
_UNANSWERED = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
_READ_ONLY = Installation(Boiler(BoilerClass.READ_ONLY), ())
_TWO_CIRCUITS = Installation(  # two fed straight from the boiler (I8, F6)
    Boiler(BoilerClass.FLOW_SETPOINT),
    (Circuit("a"), Circuit("b")),
    (Zone("climate.a", "a"),),
)
_FLOOR = Installation(
    Boiler(BoilerClass.FLOW_SETPOINT),
    (Circuit("main"),),
    (Zone("climate.a", "main", EmitterType.UNDERFLOOR),),
)
_ON_OFF_NO_ZONES = Installation(Boiler(BoilerClass.ON_OFF), (Circuit("main"),))
_HEATING_SWITCH = {"ch_entity": "switch.heat", "ch_write_type": "held"}
# PB-26: a radiator circuit capped at 40 °C.
_CAPPED = Installation(
    Boiler(BoilerClass.FLOW_SETPOINT),
    (Circuit("main", max_flow=40.0, unmixed_underfloor=False),),
    (Zone("climate.a", "main"),),
)
_ALL_SIGNALS = None  # not given: flame and flow are not checked
_NO_SIGNALS: tuple = ()

BLOCKER_PRECEDENCE = [
    # (what the row shows, control section, installation, shared signals, signals, blockers)
    ("not configured beats every other lack", {}, _READ_ONLY, None, _NO_SIGNALS, ["no_write_path"]),
    (
        "a monitor-only class, the rest judged as usual",
        OTGW,
        _READ_ONLY,
        None,
        _ALL_SIGNALS,
        ["boiler_class_no_control", "one_direct_circuit_only"],
    ),
    (
        "the relay on a flow-setpoint boiler",
        RELAY,
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["path_not_for_boiler_class"],
    ),
    (
        "a gateway on an on/off boiler",
        OTGW,
        ON_OFF,
        None,
        _ALL_SIGNALS,
        ["path_not_for_boiler_class"],
    ),
    (
        "the relay: its own lacks and the helper's, nothing about water",
        {"write_path": "relay"},
        _ON_OFF_NO_ZONES,
        {"flow": "flame"},
        _NO_SIGNALS,
        [
            "entity_for_two_signals",
            "no_relay_entity",
            "relay_contact_not_confirmed",
            "no_vt_boiler_helper",
        ],
    ),
    (
        "the entity path with everything missing, in the list's order",
        {"write_path": "entity"},
        _UNANSWERED,
        None,
        _NO_SIGNALS,
        [
            "no_flame_signal",
            "no_flow_signal",
            "no_setpoint_entity",
            "write_type_not_supported",
            "no_heating_switch",
            "no_hand_back",
            "no_confirmed_setpoint",
            "no_topology",
            "underfloor_not_answered",
            "no_vt_boiler_helper",
        ],
    ),
    (
        "no hand-back before anything about its kind",
        ENTITY | {"hand_back": None, "write_type": "held"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["no_heating_switch", "no_hand_back"],
    ),
    (
        "a timeout hand-back with held writes",
        ENTITY | {"hand_back": "timeout", "write_type": "held"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["no_heating_switch", "timeout_needs_expiring_writes"],
    ),
    (
        "a switch hand-back the boiler may store",
        ENTITY | {"hand_back": "switch", "hand_back_entity": "switch.ext"} | _HEATING_SWITCH,
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["hand_back_switch_not_writable"],
    ),
    (
        "one entity as the hand-back and the heating switch",
        ENTITY
        | {"hand_back": "switch", "hand_back_entity": "switch.heat"}
        | {"hand_back_entity_write_type": "held"}
        | _HEATING_SWITCH,
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["hand_back_switch_is_heating_switch"],
    ),
    (
        "a hand-back value above the highest water temperature",
        ENTITY | {"hand_back_value": 75} | _HEATING_SWITCH,
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["hand_back_value_above_max"],
    ),
    (
        "a gateway lacking its id, read-back, topology and curve",
        {"write_path": "opentherm_gw"},
        RADIATORS,
        None,
        (Signal.FLAME, Signal.FLOW),
        [
            "no_gateway",
            "no_confirmed_setpoint",
            "no_topology",
            "no_vt_boiler_helper",
        ],
    ),
    (
        "the firmware's topics missing, no topology",
        {
            "write_path": "otgw_mqtt",
            "confirmed_entity": "sensor.x",
            "curve": CURVE,
            "vt_boiler_helper": HELPER,
        },
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["no_mqtt_topic", "no_topology"],
    ),
    (
        "a topology the path does not suit",
        OTGW | {"topology": "virtual"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["topology_not_for_path"],
    ),
    (
        "an on/off contact on the terminals",
        OTGW | WITH_THERMOSTAT | {"thermostat_kind": "on_off"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["thermostat_on_off"],
    ),
    (
        "the terminals' answer contradicting the topology",
        OTGW | {"thermostat_kind": "opentherm"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["thermostat_kind_contradicts_topology"],
    ),
    (
        '"I don\'t know" on the terminals',
        OTGW | {"thermostat_kind": "unknown"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["thermostat_kind_dont_know"],
    ),
    (
        "the curve's own problems only once it is entered",
        OTGW | {"curve": {"slope": 0.2}, "hard_min": 30},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["hard_min_not_below_design_flow"],
    ),
    (
        # W32: two straight circuits are refused for want of their answer, no longer as such.
        "two circuits unanswered before the underfloor rule",
        OTGW,
        _TWO_CIRCUITS,
        None,
        _ALL_SIGNALS,
        ["circuits_water_not_answered"],
    ),
    (
        # W32, step 10: the gateway's own reason; the other circuits' lacks are told beside it.
        "a circuit the boiler mixes on the gateway beside the underfloor rule",
        OTGW,
        Installation(
            Boiler(BoilerClass.FLOW_SETPOINT),
            (Circuit("a"), Circuit("b", CircuitControl.THROUGH_BOILER)),
            (Zone("climate.a", "a"),),
        ),
        None,
        _ALL_SIGNALS,
        ["second_circuit_gateway_faulty", "underfloor_not_answered"],
    ),
    (
        "underfloor without its maximum",
        OTGW,
        _FLOOR,
        None,
        _ALL_SIGNALS,
        ["underfloor_without_max_flow"],
    ),
    (
        "underfloor without a mixer not answered (I14.1)",
        OTGW,
        _UNANSWERED,
        None,
        _ALL_SIGNALS,
        ["underfloor_not_answered"],
    ),
    (
        "no helper, with no room in the options (I12.11)",
        {key: value for key, value in OTGW.items() if key != "vt_boiler_helper"},
        _NO_ZONES,
        None,
        _ALL_SIGNALS,
        ["no_vt_boiler_helper"],
    ),
    (
        "a helper that is no input_boolean",
        OTGW | {"vt_boiler_helper": "switch.boiler"},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["no_vt_boiler_helper"],
    ),
    (
        '"off" next to the lowest water temperature, without heating writes',
        ENTITY | {"off_setpoint": 19.5, "hard_min": 20},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["no_heating_switch", "off_setpoint_not_below_hard_min"],
    ),
    (
        '"off" is no setpoint with heating writes',
        ENTITY | {"off_setpoint": 19.5, "hard_min": 20} | _HEATING_SWITCH,
        RADIATORS,
        None,
        _ALL_SIGNALS,
        [],
    ),
    (
        "the lowest above the circuit's maximum",
        OTGW | {"hard_min": 45},
        _CAPPED,
        None,
        _ALL_SIGNALS,
        ["hard_min_above_max"],
    ),
    (
        "the lowest at the circuit's maximum",
        OTGW | {"hard_min": 40},
        _CAPPED,
        None,
        _ALL_SIGNALS,
        [],
    ),
    (
        "flame and flow not mapped",
        OTGW,
        RADIATORS,
        None,
        _NO_SIGNALS,
        ["no_flame_signal", "no_flow_signal"],
    ),
    (
        "one entity for two signals",
        OTGW,
        RADIATORS,
        {"flow": "flame"},
        _ALL_SIGNALS,
        ["entity_for_two_signals"],
    ),
    (
        "a read-back in another role, after the targets and before the topology (I19.6)",
        OTGW | {"topology": "", "restart_entity": OTGW["confirmed_entity"]},
        RADIATORS,
        None,
        _ALL_SIGNALS,
        ["read_back_in_another_role", "no_topology"],
    ),
    ("nothing lacking", OTGW, RADIATORS, None, (Signal.FLAME, Signal.FLOW), []),
]


@pytest.mark.parametrize(
    ("section", "installation", "shared", "signals", "expected"),
    [row[1:] for row in BLOCKER_PRECEDENCE],
    ids=[row[0] for row in BLOCKER_PRECEDENCE],
)
def test_the_precedence_of_the_configuration_blockers(
    section: dict,
    installation: Installation,
    shared: dict[str, str] | None,
    signals: tuple | None,
    expected: list[str],
) -> None:
    """P-115: exactly these blockers, in this order, for each set of lacks at once."""
    control = parse_control(section, installation, None)
    pairs = None if shared is None else {Signal(k): Signal(v) for k, v in shared.items()}
    assert config_blockers(control, installation, pairs, signals=signals) == expected


# --- SB-10 (decision 12): a setup that fails where a hand-back stops heating -----------------

# A control section this version cannot read: a write path it does not know.
UNREADABLE_SECTION = {"write_path": "carrier_pigeon"}
NOT_HEATED, MAY_NOT_BE_HEATED = "setup_failed_not_heated", "setup_failed_may_not_be_heated"
# A gateway's monitor mode from before, migrated (I8.4c): monitoring only, the section kept
# without its topology.
MONITOR = {k: v for k, v in OTGW.items() if k != "topology"}


@pytest.mark.parametrize(
    ("section", "state", "report"),
    [
        # The options' control section decides where it can be read.
        (OTGW, {"enabled": True}, NOT_HEATED),  # a gateway without a thermostat
        (OTGW, {"enabled": False}, None),  # control switched off: no heat from it either way
        (OTGW | WITH_THERMOSTAT, {"enabled": True}, None),  # the thermostat takes over
        (OTGW | {"topology": "virtual"}, {"enabled": True}, None),  # the device decides
        (RELAY, {"enabled": True}, NOT_HEATED),  # a relay resting "off"
        (RELAY | {"relay_rest_state": "on"}, {"enabled": True}, None),  # the boiler heats
        (OTGW | WITH_THERMOSTAT, {"enabled": True, "taken_with": OTGW}, None),  # options first
        # A wish never stored, one that cannot be read, a state not read at all: the cautious
        # side — only a clear "off" is off.
        (OTGW, {}, NOT_HEATED),
        (OTGW, {"enabled": None}, NOT_HEATED),
        (OTGW, {"enabled": "yes"}, NOT_HEATED),
        (OTGW, None, NOT_HEATED),
        # The options' section cannot be read: the options the control was taken with decide.
        (UNREADABLE_SECTION, {"enabled": True, "taken_with": OTGW}, NOT_HEATED),
        (UNREADABLE_SECTION, {"enabled": True, "taken_with": OTGW | WITH_THERMOSTAT}, None),
        (UNREADABLE_SECTION, {"enabled": False, "taken_with": OTGW}, None),
        # Neither tells what a hand-back does: the house may not be heated.
        (UNREADABLE_SECTION, {"enabled": True}, MAY_NOT_BE_HEATED),
        (UNREADABLE_SECTION, {"enabled": True, "taken_with": None}, MAY_NOT_BE_HEATED),
        (UNREADABLE_SECTION, {"taken_with": UNREADABLE_SECTION}, MAY_NOT_BE_HEATED),
        (UNREADABLE_SECTION, {"enabled": True, "taken_with": "damaged"}, MAY_NOT_BE_HEATED),
        (UNREADABLE_SECTION, None, MAY_NOT_BE_HEATED),
        # Monitoring only chosen, the section without its topology (a gateway's monitor mode
        # from before, I8.4c): the plugin never takes the boiler with it, so nothing where the
        # stored state shows no earlier session holding it (finding 6 of the part-1 check D);
        # one taken with other options decides; a state not read, or options taken with that
        # cannot be read, tell nothing — the cautious side.
        (MONITOR, {"enabled": True}, None),
        (MONITOR, {"enabled": True, "taken_with": None}, None),
        (MONITOR, {"enabled": True, "taken_with": OTGW}, NOT_HEATED),
        (MONITOR, {"enabled": True, "taken_with": OTGW | WITH_THERMOSTAT}, None),
        (MONITOR, {"enabled": True, "taken_with": UNREADABLE_SECTION}, MAY_NOT_BE_HEATED),
        (MONITOR, None, MAY_NOT_BE_HEATED),
        # No control section: control is not configured, so a setup that worked would not heat
        # either — whatever the last run took the boiler with.
        (None, {"enabled": True, "taken_with": OTGW}, None),
        ({"write_path": ""}, {"enabled": True, "taken_with": OTGW}, None),
    ],
)
def test_a_failed_setup_tells_of_a_house_not_heated(
    section: dict | None, state: dict | None, report: str | None
) -> None:
    from custom_components.vtherm_smart_boiler.control_config import failed_setup_report

    options: dict[str, Any] = {"signals": {}}
    if section is not None:
        options["control"] = section
    if section is MONITOR:
        options["boiler"] = {"control_mode": "monitor"}
    found = failed_setup_report(options, state)
    assert (None if found is None else found.value) == report


def test_a_failed_setup_with_options_of_another_shape_tells_nothing() -> None:
    from custom_components.vtherm_smart_boiler.control_config import failed_setup_report

    assert failed_setup_report(None, {"enabled": True, "taken_with": OTGW}) is None
    assert failed_setup_report({"control": "damaged"}, {"enabled": True}) is None


@pytest.mark.parametrize(
    ("data", "stops"),
    [
        (OTGW, True),
        (OTGW | WITH_THERMOSTAT, False),
        (RELAY, True),
        (OTGW | {"topology": "monitor_mode"}, None),  # control cannot run: no effect known
        (UNREADABLE_SECTION, None),
        ({}, None),
        (None, None),
        ("damaged", None),
    ],
)
def test_a_stored_section_tells_whether_a_hand_back_stops_heating(
    data: object, stops: bool | None
) -> None:
    """Without the installation a bare one stands in: the effect needs the section alone."""
    from custom_components.vtherm_smart_boiler.control_config import section_stops_heating

    assert section_stops_heating(data) is stops


# --- PB-09: what cannot change while a hand-back is owed, or control holds the boiler ----------


@pytest.mark.parametrize(
    ("path", "judged"),
    [
        (
            "entity",
            {
                "confirmed_entity", "ch_confirmed_entity", "write_type", "ch_write_type",
                "hand_back_timeout_min",
            },
        ),
        ("opentherm_gw", {"confirmed_entity"}),
        ("otgw_mqtt", {"confirmed_entity"}),
        ("relay", set()),
        (None, set()),  # no control stored
        ("carrier_pigeon", set()),  # a path this version does not know
    ],
)  # fmt: skip
def test_what_judges_a_release_is_fixed_on_its_path(path: str | None, judged: set[str]) -> None:
    """PB-09: beside what a hand-back goes through, what judges its release on the path; the
    lowest water temperature only while one is owed — made after a change, a hand-back writes
    the new lowest first and is judged by it."""
    from custom_components.vtherm_smart_boiler.control_config import HAND_BACK_KEYS

    holding = set(fixed_keys(path, owed=False))
    owed = set(fixed_keys(path, owed=True))
    assert holding == set(HAND_BACK_KEYS) | judged
    lowest = {"hard_min"} if judged else set()
    request = {"thermostat_setpoint_entity"} if path in ("opentherm_gw", "otgw_mqtt") else set()
    assert owed == holding | lowest | request


@pytest.mark.parametrize(
    ("path", "fixed"),
    [
        ("opentherm_gw", True), ("otgw_mqtt", True),
        ("entity", False), ("relay", False), (None, False),
    ],
)  # fmt: skip
def test_the_thermostats_request_is_fixed_while_a_gateway_hand_back_is_owed(
    path: str | None, fixed: bool
) -> None:
    """L1 of the part-2 check: on a gateway the thermostat's request confirms a hand-back
    (PB-10), so it is fixed while one is owed (PB-09). Only then: while control holds the
    boiler it may be mapped or changed. Negative: on other paths it judges nothing."""
    assert "thermostat_setpoint_entity" not in fixed_keys(path, owed=False)
    assert ("thermostat_setpoint_entity" in fixed_keys(path, owed=True)) is fixed


@pytest.mark.parametrize(
    ("data", "others", "blocker"),
    [
        (RELAY, ("switch.boiler_relay",), "relay_in_another_role"),  # a zone's stove switch
        (OTGW | {"thermostat_setpoint_entity": "sensor.otgw_control_setpoint"}, (), None),
        (OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "+"}, (), None),
        (OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "my top", "mqtt_node": "n"}, (), None),
        (OTGW | {"write_path": "otgw_mqtt", "mqtt_top": " OTGW", "mqtt_node": "n"}, (), None),
    ],
)
def test_what_the_form_refuses_blocks_options_that_bypass_it(
    data: dict, others: tuple[str, ...], blocker: str | None
) -> None:
    """PB-70: the relay named elsewhere in the options — a zone's foreign-heat switch, which the
    plugin would switch as the boiler and read back as foreign heat; the thermostat's own
    setpoint picked as the read-back; an MQTT topic level with a wildcard or a space."""
    expected = {
        "relay_in_another_role",
        "thermostat_setpoint_same_as_read_back",
        "mqtt_topic_invalid",
    }
    installation = ON_OFF if data is RELAY else RADIATORS
    control = parse_control(data, installation, None)
    found = set(config_blockers(control, installation, others=others)) & expected
    if blocker is None:
        assert len(found) == 1
    else:
        assert found == {blocker}
    # Negative: nothing named elsewhere, the read-back not the thermostat's, valid topics.
    clean = {
        k: v
        for k, v in data.items()
        if k not in ("thermostat_setpoint_entity", "mqtt_top", "mqtt_node")
    }
    if data.get("write_path") == "otgw_mqtt":
        clean |= {"mqtt_top": "OTGW", "mqtt_node": "otgw"}
    control = parse_control(clean, installation, None)
    assert not set(config_blockers(control, installation, others=())) & expected


# --- I6.1: the connection and the control mode (decisions 1, 6) -----------------------------


@pytest.mark.parametrize(
    ("mode", "section", "expected"),
    [
        # Chosen on purpose: monitoring only — the one reason, whatever else the control
        # section lacks or has.
        (ControlMode.MONITOR, {}, ["control_mode_monitor"]),
        (ControlMode.MONITOR, OTGW, ["control_mode_monitor"]),
        # Full control: judged as before.
        (ControlMode.FULL, {}, ["no_write_path"]),
        (ControlMode.FULL, OTGW, []),
        # An entry from before the panel (no mode): as before.
        (None, {}, ["no_write_path"]),
        (None, OTGW, []),
    ],
)
def test_a_control_mode_without_control_is_its_own_reason(
    mode: ControlMode | None, section: dict, expected: list[str]
) -> None:
    """I6.1 (decision 6): monitoring only keeps control off with that reason alone — a control
    section stored beside it is not run, and its lacks are not listed; with full control, or no
    answer yet, the blockers are as before."""
    control = parse_control(section, RADIATORS, None, control_mode=mode)
    assert control.control_mode is mode
    signals = (Signal.FLAME, Signal.FLOW)
    assert config_blockers(control, RADIATORS, signals=signals) == expected


def test_the_connection_is_carried_without_a_control_section() -> None:
    """I6.1: the panel's answers reach the control options even where control is not set up,
    so the reason it is off can name them."""
    control = parse_control(
        {}, RADIATORS, None, connection=Connection.ESPHOME, control_mode=ControlMode.MONITOR
    )
    assert not control.configured
    assert control.connection == Connection.ESPHOME


def test_each_connection_offers_the_modes_it_can_do() -> None:
    """I6.1 (decisions 1, 6): a relay switches on and off; a read-only integration only
    monitors; every connection that can set a water temperature offers full control and
    monitoring — "room temperature only" waits for 0.3 (I8, decision C2). Monitoring is always
    offered."""
    assert {mode.value for mode in ControlMode} == {"full", "on_off", "monitor"}
    water = (ControlMode.FULL, ControlMode.MONITOR)
    assert {connection: connection_modes(connection) for connection in offered_connections()} == {
        Connection.OPENTHERM_GW: water,
        Connection.OTGW_MQTT: water,
        Connection.ESPHOME: water,
        Connection.EMS_ESP: water,
        Connection.RELAY: (ControlMode.ON_OFF, ControlMode.MONITOR),
        Connection.OTHER_ENTITY: water,
        Connection.READ_ONLY: (ControlMode.MONITOR,),
    }


@pytest.mark.parametrize(
    ("connection", "mode", "expected"),
    [
        # What the connection can do, whatever the user wants now: a gateway that only
        # monitors is still a flow-setpoint boiler.
        (Connection.OPENTHERM_GW, ControlMode.FULL, BoilerClass.FLOW_SETPOINT),
        (Connection.OPENTHERM_GW, ControlMode.MONITOR, BoilerClass.FLOW_SETPOINT),
        (Connection.OTGW_MQTT, ControlMode.MONITOR, BoilerClass.FLOW_SETPOINT),
        (Connection.ESPHOME, ControlMode.FULL, BoilerClass.FLOW_SETPOINT),
        (Connection.EMS_ESP, ControlMode.MONITOR, BoilerClass.FLOW_SETPOINT),
        (Connection.OTHER_ENTITY, ControlMode.FULL, BoilerClass.FLOW_SETPOINT),
        # T11: the one route for an entity the user picks keeps its own class; monitoring only
        # is the mode's own rule (``config_blockers``), whatever the class.
        (Connection.OTHER_ENTITY, ControlMode.MONITOR, BoilerClass.FLOW_SETPOINT),
        (Connection.RELAY, ControlMode.ON_OFF, BoilerClass.ON_OFF),
        (Connection.RELAY, ControlMode.MONITOR, BoilerClass.ON_OFF),
        (Connection.READ_ONLY, ControlMode.MONITOR, BoilerClass.READ_ONLY),
        # Decision 5: the boiler's own module monitors by default; control only on purpose —
        # kept for the entries that stored it, no longer offered (T11).
        ("boiler_module", ControlMode.FULL, BoilerClass.FLOW_SETPOINT),
        ("boiler_module", ControlMode.MONITOR, BoilerClass.READ_ONLY),
    ],
)
def test_the_boiler_class_follows_the_connection(
    connection: str, mode: ControlMode, expected: BoilerClass
) -> None:
    """I6.1 (decision 2): the class is no longer asked; it is what the connection can do."""
    assert boiler_class_for(connection, mode) is expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("opentherm_gw", Connection.OPENTHERM_GW),
        ("otgw_mqtt", Connection.OTGW_MQTT),
        ("relay", Connection.RELAY),
        # An entity may be ESPHome, EMS-ESP or another device: not guessed (decision 12).
        ("entity", None),
        (None, None),
        ("carrier_pigeon", None),
        (3, None),
    ],
)
def test_a_stored_write_path_suggests_its_connection(path: object, expected: object) -> None:
    """I6.1 (decision 12): an entry made before the panel is offered the connection its stored
    write path names; nothing where it does not."""
    assert connection_suggested_by(path) is expected


# --- I6.2: what the connection sets (decisions 2, 3, 4) -------------------------------------


def test_each_connection_writes_through_its_path() -> None:
    """Decision 2: the write path follows the connection — the gateways their own, the relay
    its relay, every device with writable entities the entity path, a read-only integration
    none."""
    assert {
        connection: connection_write_path(connection) for connection in offered_connections()
    } == {
        Connection.OPENTHERM_GW: WritePath.OPENTHERM_GW,
        Connection.OTGW_MQTT: WritePath.OTGW_MQTT,
        Connection.ESPHOME: WritePath.ENTITY,
        Connection.EMS_ESP: WritePath.ENTITY,
        Connection.RELAY: WritePath.RELAY,
        Connection.OTHER_ENTITY: WritePath.ENTITY,
        Connection.READ_ONLY: None,
    }


# --- T4: what a connection can do comes from its device file -----------------------------


def test_the_connections_take_the_topologies_their_files_give() -> None:
    """The virtual one alone for a controller on Home Assistant's side; none for the relay and
    the read-only route; every one its write path takes for the others."""
    gateways = {Topology.GATEWAY_STANDALONE, Topology.GATEWAY_WITH_THERMOSTAT}
    assert {
        connection: connection_topologies(connection) for connection in offered_connections()
    } == {
        Connection.OPENTHERM_GW: gateways,
        Connection.OTGW_MQTT: gateways,
        Connection.ESPHOME: {Topology.VIRTUAL},
        Connection.EMS_ESP: {Topology.VIRTUAL},
        Connection.RELAY: set(),
        Connection.OTHER_ENTITY: set(Topology),
        Connection.READ_ONLY: set(),
    }


# --- T11: the boiler module's route kept as another name -----------------------------------


def test_a_route_kept_as_another_name_is_not_offered() -> None:
    """T11 (the owner's decision at S2): one route in the form for an entity the user picks —
    the boiler module's is kept only for the entries that stored it, and the first panel shows
    it as the route it names."""
    assert dict(ROUTE_ALIASES) == {"boiler_module": Connection.OTHER_ENTITY}
    assert "boiler_module" not in offered_connections()
    assert Connection.OTHER_ENTITY in offered_connections()
    assert shown_as("boiler_module") == Connection.OTHER_ENTITY
    for connection in offered_connections():
        assert shown_as(connection) == connection


def test_a_route_kept_as_another_name_runs_from_its_own_file() -> None:
    """T11: a stored boiler module does what it did, from its own checked file — the modes, the
    write path, the topologies, the form and the class by mode (decision 5: monitoring by
    default, the water set only where full control is chosen on purpose). It differs from the
    route it names only in the class and the hint, as risk 7 of the plan says."""
    route = "boiler_module"
    assert connection_modes(route) == (ControlMode.FULL, ControlMode.MONITOR)
    assert connection_write_path(route) is WritePath.ENTITY
    assert connection_topologies(route) == set(Topology)
    hint = "selector.signal_hint.options.boiler_module"
    assert connection_form(route) == ConnectionForm(hint=hint)
    assert boiler_class_for(route, ControlMode.FULL) is BoilerClass.FLOW_SETPOINT
    assert boiler_class_for(route, ControlMode.MONITOR) is BoilerClass.READ_ONLY
    for alias, named in ROUTE_ALIASES.items():
        own, target = connection_abilities(alias), connection_abilities(named)
        assert own is not None
        assert target is not None
        assert own.boiler_class != target.boiler_class
        same = replace(own.form, hint=target.form.hint)
        assert replace(own, boiler_class=target.boiler_class, form=same) == target


def test_a_route_kept_as_another_name_without_its_file_is_chosen_again() -> None:
    """T10 holds for it: where no checked file gives it, it monitors only and is not passed off
    as the route it names — the first panel asks again."""
    kept = {c: connection_abilities(c) for c in (*offered_connections(), *ROUTE_ALIASES)}
    use_device_files({c: a for c, a in kept.items() if a is not None and c != "boiler_module"})
    assert shown_as("boiler_module") == "boiler_module"
    assert connection_modes("boiler_module") == (ControlMode.MONITOR,)
    assert "boiler_module" not in offered_connections()


@pytest.fixture
def no_gateway_file() -> Any:
    """The run's files without the OpenTherm Gateway's: as if it failed its check."""
    kept = {c: connection_abilities(c) for c in offered_connections()}
    use_device_files(
        {c: a for c, a in kept.items() if a is not None and c != Connection.OPENTHERM_GW}
    )
    yield
    use_device_files({c: a for c, a in kept.items() if a is not None})


@pytest.mark.usefixtures("no_gateway_file")
def test_a_connection_no_checked_file_gives_monitors_only() -> None:
    """T4: its file failed its check, is missing, or another file gives the same route — the
    connection offers monitoring only, has no write path, takes no topology, and its class is
    not known (the one stored stays)."""
    gateway = Connection.OPENTHERM_GW
    assert connection_abilities(gateway) is None
    assert connection_modes(gateway) == (ControlMode.MONITOR,)
    assert connection_write_path(gateway) is None
    assert connection_topologies(gateway) == frozenset()
    assert boiler_class_for(gateway, ControlMode.FULL) is None
    assert connection_modes(Connection.OTGW_MQTT) == (ControlMode.FULL, ControlMode.MONITOR)


@pytest.mark.usefixtures("no_gateway_file")
@pytest.mark.parametrize(
    ("mode", "section", "expected"),
    [
        # Control set up and wanted: the one reason, whatever else the section lacks.
        (ControlMode.FULL, OTGW, [DEVICE_FILE_NOT_CHECKED]),
        (
            ControlMode.FULL,
            OTGW | {"gateway_id": "", "topology": "virtual"},
            [DEVICE_FILE_NOT_CHECKED],
        ),
        (ControlMode.FULL, {}, [DEVICE_FILE_NOT_CHECKED]),  # not set up yet
        (None, OTGW, [DEVICE_FILE_NOT_CHECKED]),
        # Monitoring only chosen on purpose: that reason first, as for any connection.
        (ControlMode.MONITOR, OTGW, ["control_mode_monitor"]),
    ],
)
def test_control_on_a_connection_no_checked_file_gives_is_blocked(
    mode: ControlMode | None, section: dict, expected: list[str]
) -> None:
    """T4: a connection no checked device file gives is blocked with its own reason — "Control
    on" is refused, and a control that held the boiler hands it back; an entry made before the
    connection question keeps its write path's own rules."""
    control = parse_control(
        section, RADIATORS, None, connection=Connection.OPENTHERM_GW, control_mode=mode
    )
    assert config_blockers(control, RADIATORS) == expected
    before = parse_control(OTGW, RADIATORS, None)  # no connection stored
    assert config_blockers(before, RADIATORS) == []


@pytest.mark.parametrize(
    ("data", "connection", "found"),
    [
        # A control section left from another connection: not run until set up again.
        (OTGW, Connection.ESPHOME, True),
        (OTGW, Connection.OTGW_MQTT, True),
        (RELAY, Connection.OTHER_ENTITY, True),
        (OTGW, Connection.OPENTHERM_GW, False),
        (ENTITY, Connection.EMS_ESP, False),
        (RELAY, Connection.RELAY, False),
        (OTGW, None, False),  # an entry from before the panel: as before
    ],
)
def test_a_control_section_the_connection_does_not_write_through_is_blocked(
    data: dict, connection: str | None, found: bool
) -> None:
    """Decision 2: the connection changed under a stored control section — control stays off
    with the reason, until the control steps are answered again."""
    installation = ON_OFF if data is RELAY else RADIATORS
    control = parse_control(data, installation, None, connection=connection)
    blockers = config_blockers(control, installation)
    assert ("connection_not_for_path" in blockers) is found


@pytest.mark.parametrize(
    ("topology", "connection", "found"),
    [
        ("virtual", Connection.ESPHOME, False),
        ("gateway_with_thermostat", Connection.ESPHOME, True),
        ("gateway_standalone", Connection.EMS_ESP, True),
        ("gateway_with_thermostat", Connection.OTHER_ENTITY, False),  # its own declaration
        ("gateway_with_thermostat", None, False),
    ],
)
def test_esphome_and_ems_esp_are_controllers_on_home_assistants_side(
    topology: str, connection: str | None, found: bool
) -> None:
    """Decision 2: an ESPHome OpenTherm master and EMS-ESP are controllers on the Home
    Assistant side — the virtual topology; a gateway topology does not fit them."""
    data = ENTITY | {"topology": topology}
    if topology != "virtual":
        data |= {"thermostat_kind": "opentherm"}
    control = parse_control(data, RADIATORS, None, connection=connection)
    assert ("topology_not_for_connection" in config_blockers(control, RADIATORS)) is found


@pytest.mark.parametrize(
    ("changes", "connection", "found"),
    [
        ({}, Connection.ESPHOME, True),
        ({"esphome_safe_start": False}, Connection.ESPHOME, True),
        ({"esphome_safe_start": "yes"}, Connection.ESPHOME, True),  # only a real tick counts
        ({"esphome_safe_start": True}, Connection.ESPHOME, False),
        ({}, Connection.OTHER_ENTITY, False),
        ({}, None, False),
    ],
)
def test_esphome_control_needs_the_safe_start_tick(
    changes: dict, connection: str | None, found: bool
) -> None:
    """Decision 3: the ESP keeps the last setpoint until it restarts, then takes its own start
    values — control needs the user's tick that those are safe and the API reboot_timeout is
    short, as the relay needs its separate-contact tick."""
    control = parse_control(ENTITY | changes, RADIATORS, None, connection=connection)
    assert control.esphome_safe_start is (changes.get("esphome_safe_start") is True)
    blockers = config_blockers(control, RADIATORS)
    assert ("esphome_start_not_confirmed" in blockers) is found


EMS_ESP = ENTITY | {"write_type": "expiring", "hand_back": "timeout"}


@pytest.mark.parametrize(
    ("changes", "connection", "lifted"),
    [
        # EMS-ESP's "Force Heating Off": setpoint 0, expiring — no heating switch needed.
        ({}, Connection.EMS_ESP, True),
        # A "held" stored earlier (another connection's) runs as the expiring type EMS-ESP's
        # file fixes: lifted all the same (the case of a held setpoint is the test below).
        ({"write_type": "held"}, Connection.EMS_ESP, True),
        # Decision 11 holds everywhere else.
        ({}, Connection.ESPHOME, False),
        ({}, Connection.OTHER_ENTITY, False),
        ({}, None, False),
    ],
)
def test_ems_esp_switches_heating_off_with_setpoint_zero(
    changes: dict, connection: str | None, lifted: bool
) -> None:
    """Decision 4 (the user, 2026-10-08): on EMS-ESP "off" is the setpoint 0, written as an
    expiring value like every setpoint on that path, with no heating switch — decision 11 lifted
    for EMS-ESP only and only with the setpoint declared expiring; elsewhere control without a
    heating switch stays blocked, and "off" keeps its own value."""
    control = parse_control(EMS_ESP | changes, RADIATORS, None, connection=connection)
    assert not control.loop.ch_writes
    assert (control.loop.off_setpoint == 0.0) is (connection == Connection.EMS_ESP)
    blockers = config_blockers(control, RADIATORS, signals=(Signal.FLAME, Signal.FLOW))
    assert ("no_heating_switch" not in blockers) is lifted
    if lifted:
        assert blockers == []


def test_ems_esp_with_a_heating_switch_uses_it() -> None:
    """Decision 4, its negative: a heating switch the boiler does not store, picked on EMS-ESP,
    switches heating as anywhere else; "off" is then no setpoint."""
    data = EMS_ESP | {"ch_entity": "switch.heat", "ch_write_type": "held"}
    control = parse_control(data, RADIATORS, None, connection=Connection.EMS_ESP)
    assert control.loop.ch_writes
    assert control.loop.off_setpoint == 10.0  # the default, unused with a switch


def _ems_esp_fixing_nothing() -> None:
    """The run's files, EMS-ESP's form fixing no write type, as a file without ``fixed`` would."""
    kept = {c: a for c in offered_connections() if (a := connection_abilities(c)) is not None}
    ems = kept[Connection.EMS_ESP]
    kept[Connection.EMS_ESP] = replace(ems, form=replace(ems.form, fixed=()))
    use_device_files(kept)


def test_off_as_setpoint_zero_needs_the_setpoint_lapsing() -> None:
    """Decision 4's condition, where no file fixes the setpoint's type: a held 0 would stay when
    Home Assistant stops, so control without a heating switch stays blocked."""
    _ems_esp_fixing_nothing()
    data = EMS_ESP | {"write_type": "held", "hand_back": "value"}
    control = parse_control(data, RADIATORS, None, connection=Connection.EMS_ESP)
    assert control.write_type is WriteType.HELD  # nothing fixed: the type stored stays
    assert "no_heating_switch" in config_blockers(control, RADIATORS)


@pytest.mark.parametrize(
    ("connection", "stored", "runs"),
    [
        # EMS-ESP fixes its setpoint as expiring: a "held" kept from "another entity" runs as
        # expiring. Its heating switch it does not fix: the type stored stays.
        (Connection.EMS_ESP, ("held", "held"), ("expiring", "held")),
        (Connection.EMS_ESP, ("expiring", "expiring"), ("expiring", "expiring")),
        # ESPHome holds both: whatever was stored, both run as held.
        (Connection.ESPHOME, ("expiring", "expiring"), ("held", "held")),
        (Connection.ESPHOME, ("unknown", "unknown"), ("held", "held")),
        # "Another entity" fixes none: the user's answers stand.
        (Connection.OTHER_ENTITY, ("held", "expiring"), ("held", "expiring")),
        # An entry stored before the connection question: as stored.
        (None, ("expiring", "held"), ("expiring", "held")),
    ],
)
def test_a_write_type_the_device_file_fixes_wins_over_the_stored_one(
    connection: str | None, stored: tuple[str, str], runs: tuple[str, str]
) -> None:
    """T5 with the bug found writing J4's N9 (T9): the form never asks a write type the
    connection's file fixes, so one stored earlier — under another connection — was kept and
    control ran with it. The file's type wins at run time, with no save; a type it does not fix
    stays as stored."""
    data = ENTITY | {
        "ch_entity": "switch.heat",
        "write_type": stored[0],
        "ch_write_type": stored[1],
    }
    control = parse_control(data, RADIATORS, None, connection=connection)
    assert (control.write_type.value, control.ch_write_type.value) == runs
    loop = control.loop
    assert (loop.setpoint_guard.write_type.value, loop.switch_guard.write_type.value) == runs
    assert heating_writes(data, connection) is (runs[1] != "unknown")


def test_ems_esp_runs_its_setpoint_as_expiring_whatever_was_stored() -> None:
    """The bug found writing J4's N9 (T9): an entry switched from "another entity" to EMS-ESP
    kept its "held" setpoint and ran with it — the timeout hand-back refused, the setpoint
    refreshed only every 5 minutes while EMS-ESP drops it after about one. Now the file's
    expiring type wins at once: repeated every 30 s, the timeout hand-back allowed."""
    data = EMS_ESP | {"write_type": "held"}
    signals = (Signal.FLAME, Signal.FLOW)
    control = parse_control(data, RADIATORS, None, connection=Connection.EMS_ESP)
    guard = control.loop.setpoint_guard
    assert (guard.write_type, guard.keepalive_s) == (WriteType.EXPIRING, 30.0)
    assert config_blockers(control, RADIATORS, signals=signals) == []
    # The same stored answers where no file fixes the type: what the bug ran with.
    _ems_esp_fixing_nothing()
    held = parse_control(data, RADIATORS, None, connection=Connection.EMS_ESP)
    guard = held.loop.setpoint_guard
    assert (guard.write_type, guard.refresh_s) == (WriteType.HELD, 300.0)
    assert "timeout_needs_expiring_writes" in config_blockers(held, RADIATORS, signals=signals)


def test_a_saved_choice_that_does_not_fit_the_fixed_type_blocks_control() -> None:
    """The other way round: a timeout hand-back saved under "another entity" with an expiring
    setpoint, the connection then ESPHome, whose values are held — control is blocked and says
    why, as the form refuses it: a held value would never go back by itself."""
    data = ENTITY | {
        "write_type": "expiring",
        "ch_entity": "switch.heat",
        "ch_write_type": "expiring",
        "hand_back": "timeout",
    }
    control = parse_control(data, RADIATORS, None, connection=Connection.ESPHOME)
    assert control.write_type is WriteType.HELD
    assert "timeout_needs_expiring_writes" in config_blockers(control, RADIATORS)


# --- T5: what the forms take from a connection's device file ------------------------------


def test_the_forms_take_their_answers_from_the_device_files() -> None:
    """The interface's own fields, the writable entity's write types — which are fixed — and its
    hand-back, the ticks to confirm, the signals step's hint and how its panels suggest the
    device's entities, and the device's known limits, as the shipped files give them. The write
    types and the hand-back are the writable entity's form's: none for a connection that writes
    another way."""
    hint = "selector.signal_hint.options."
    forms = {connection: connection_form(connection) for connection in offered_connections()}
    # The suggestions' tables are test_device_templates.py's.
    finders = {
        Connection.OPENTHERM_GW: "registry_unique_id",
        Connection.OTGW_MQTT: "mqtt_topic",
    }
    assert {c: form and form.suggest.by for c, form in forms.items()} == {
        c: finders.get(c, "none") for c in offered_connections()
    }
    echo = ("read_back_is_gateway_echo",)
    assert {c: form and replace(form, suggest=Suggestions()) for c, form in forms.items()} == {
        Connection.OPENTHERM_GW: ConnectionForm(
            ("gateway_id",), hint=f"{hint}opentherm_gw", known_limits=echo
        ),
        Connection.OTGW_MQTT: ConnectionForm(
            ("mqtt_top", "mqtt_node"), hint=f"{hint}otgw_mqtt", known_limits=echo
        ),
        Connection.ESPHOME: ConnectionForm(
            write_type=WriteType.HELD,
            ch_write_type=WriteType.HELD,
            fixed=("write_type", "ch_write_type"),
            hand_back=HandBack.VALUE,
            must_confirm=(ESPHOME_SAFE_START,),
            hint=f"{hint}esphome",
            known_limits=("low_setpoint_leaves_ch_enabled",),
        ),
        Connection.EMS_ESP: ConnectionForm(
            ("ems_esp_base",),
            write_type=WriteType.EXPIRING,
            fixed=("write_type",),
            hand_back=HandBack.TIMEOUT,
            hand_back_timeout_s=60.0,
            hint=f"{hint}ems_esp",
            # W32 (R6.5): and the one to check on one's own boiler before control is switched on
            known_limits=("setpoint_only_below_panel_setting", "may_keep_setpoint_or_ignore_off"),
        ),
        Connection.RELAY: ConnectionForm(hint=f"{hint}relay"),
        Connection.OTHER_ENTITY: ConnectionForm(hint=f"{hint}other_entity"),
        Connection.READ_ONLY: ConnectionForm(hint=f"{hint}read_only"),
    }
    assert ConnectionForm().write_type is ConnectionForm().ch_write_type is WriteType.UNKNOWN
    assert set(CONFIRMATION_BLOCKERS) == {ESPHOME_SAFE_START}


def test_the_writable_entity_form_starts_only_from_a_hand_back_it_offers() -> None:
    """A route that only monitors may name a gateway's own hand-back (the check refuses it only
    where the route controls): the form starts from none."""
    behaviour = {"hand_back": {"method": "gateway_release", "confirmed_by": "entity_read_back"}}
    route = {"control_modes": ["monitor"], "transport": {"type": "entity"}}
    assert form_from_file(behaviour, route) == ConnectionForm()


@pytest.mark.usefixtures("no_gateway_file")
def test_the_forms_take_nothing_from_a_file_that_is_not_checked() -> None:
    assert connection_form(Connection.OPENTHERM_GW) is None
    assert connection_form(Connection.OTGW_MQTT) is not None


def _with_form(connection: str, **changes: Any) -> None:
    """The run's files, the connection's form changed as its file would change it (each test
    starts again from the shipped files)."""
    kept = {c: a for c in offered_connections() if (a := connection_abilities(c)) is not None}
    abilities = kept[connection]
    kept[connection] = replace(abilities, form=replace(abilities.form, **changes))
    use_device_files(kept)


@pytest.mark.parametrize(
    ("connection", "must_confirm", "found"),
    [
        # The file no longer asks ESPHome's tick: control does not wait for it.
        (Connection.ESPHOME, (), False),
        # Another device's file asks it: control waits for it there too.
        (Connection.EMS_ESP, (ESPHOME_SAFE_START,), True),
        (Connection.OTHER_ENTITY, (ESPHOME_SAFE_START,), True),
    ],
)
def test_control_waits_for_the_ticks_the_device_file_names(
    connection: str, must_confirm: tuple[str, ...], found: bool
) -> None:
    """Decision 3, from the file (T5): each tick it names keeps control off until ticked."""
    _with_form(connection, must_confirm=must_confirm)
    control = parse_control(EMS_ESP, RADIATORS, None, connection=connection)
    assert ("esphome_start_not_confirmed" in config_blockers(control, RADIATORS)) is found
    ticked = parse_control(
        EMS_ESP | {ESPHOME_SAFE_START: True}, RADIATORS, None, connection=connection
    )
    assert "esphome_start_not_confirmed" not in config_blockers(ticked, RADIATORS)


# --- I13.7: the modulation cap ------------------------------------------------------------------

ENTITY_PATH = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_flow",
    "write_type": "expiring",
    "ch_entity": "switch.boiler_ch",
    "ch_write_type": "held",
    "hand_back": "timeout",
    "confirmed_entity": "sensor.boiler_ch_setpoint",
    "topology": "virtual",
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}


def test_the_old_cap_tick_and_value_change_nothing_and_block_nothing() -> None:
    """I14.3, kept by W18: the cap is gone — its tick and value, even stored, parse to the same
    options and the same blockers as without them."""
    stale = parse_control(
        OTGW | {"modulation_cap": True, "modulation_cap_pct": 45}, RADIATORS, None
    )
    bare = parse_control(OTGW, RADIATORS, None)
    assert stale == bare
    assert config_blockers(stale, RADIATORS) == config_blockers(bare, RADIATORS)


def test_the_module_has_no_cap_target_left() -> None:
    """W18: no entity or gateway is a "cap target" any more: the helper and the options' field
    are gone, and a cap's number entity is no entity control names."""
    from custom_components.vtherm_smart_boiler import control_config
    from custom_components.vtherm_smart_boiler.control_config import ENTITY_KEYS, ControlOptions

    assert not hasattr(control_config, "cap_target")
    assert "modulation_cap_entity" not in ENTITY_KEYS
    assert not hasattr(parse_control(ENTITY_PATH, RADIATORS, None), "modulation_cap_entity")
    assert "modulation_cap_entity" not in set(ControlOptions.__dataclass_fields__)


_CAP_ENTITY_VALUES = [
    "number.selburnpow",
    "",
    None,
    5,
    "number.boiler_flow",  # the setpoint's own entity
    "sensor.boiler_ch_setpoint",  # the setpoint's read-back
    "switch.boiler_ch",  # the heating switch
    ["number.selburnpow"],
    {"entity": "number.x"},
    True,
]


@pytest.mark.parametrize("stored", _CAP_ENTITY_VALUES)
def test_a_stored_cap_entity_parses_as_none_and_blocks_nothing(stored: Any) -> None:
    """W18-D1 (a), wrong, missing and mixed-up stored values: a ``modulation_cap_entity`` — a
    number entity, an empty text, ``None``, a number, the setpoint's own entity, its read-back,
    the heating switch, a list, a mapping, a flag — parses to the same options and the same
    blockers as without it, on the entity path, a gateway and the relay: it is read by nothing,
    so it blocks nothing."""
    for data, installation in ((ENTITY_PATH, RADIATORS), (OTGW, RADIATORS), (RELAY, ON_OFF)):
        bare = parse_control(data, installation, None)
        stale = parse_control(data | {"modulation_cap_entity": stored}, installation, None)
        assert stale == bare
        assert stale.entities == bare.entities
        assert config_blockers(stale, installation) == config_blockers(bare, installation)


def test_a_stored_cap_entity_that_is_a_hot_water_control_raises_no_clash() -> None:
    """W18-D1 (a), mixed up: the stored cap entity being one of the user's hot-water controls
    raises no ``control_entity_is_hot_water_control`` blocker — the field is no role of
    control's, so control writes nothing to it."""
    stale = parse_control(
        ENTITY_PATH | {"modulation_cap_entity": "number.dhw_setpoint"}, RADIATORS, None
    )
    bare = parse_control(ENTITY_PATH, RADIATORS, None)
    for hot_water in (("number.dhw_setpoint",), ("script.heat_now", "number.dhw_setpoint")):
        found = config_blockers(stale, RADIATORS, hot_water=hot_water)
        assert HOT_WATER_CLASH not in found
        assert found == config_blockers(bare, RADIATORS, hot_water=hot_water)


def test_a_stored_cap_entity_is_not_followed_by_a_rename() -> None:
    """P-19 (W18): a rename of the stored cap entity changes nothing in the control section — no
    options to save, nothing named to report as removed. The setpoint's own rename is followed
    all the same."""
    from custom_components.vtherm_smart_boiler.control_config import (
        map_control_entities,
        rename_in_control,
    )

    section = ENTITY_PATH | {"modulation_cap_entity": "number.selburnpow"}
    seen: list[tuple[str, str]] = []
    map_control_entities(section, lambda key, entity: seen.append((key, entity)) or entity)
    assert ("modulation_cap_entity", "number.selburnpow") not in seen
    assert "number.selburnpow" not in {entity for _key, entity in seen}
    assert rename_in_control(section, "number.selburnpow", "number.renamed") == section
    renamed = rename_in_control(section, "number.boiler_flow", "number.flow_two")
    assert renamed["setpoint_entity"] == "number.flow_two"
    assert renamed["modulation_cap_entity"] == "number.selburnpow"


SMALL_ROOMS = "valve_guard_small_rooms"


def visited(section: dict[str, Any]) -> list[tuple[str, str]]:
    """Every entity of a control section the rename and the removal look at, with its field."""
    from custom_components.vtherm_smart_boiler.control_config import map_control_entities

    seen: list[tuple[str, str]] = []
    map_control_entities(section, lambda key, entity: seen.append((key, entity)) or entity)
    return seen


def test_the_small_rooms_are_followed_by_a_rename_one_by_one() -> None:
    """W66: the list of rooms too small to heat alone: each room is visited under the list's own
    field, and a rename changes that one alone; the section given stays as it was."""
    from custom_components.vtherm_smart_boiler.control_config import rename_in_control

    section = ENTITY_PATH | {"valve_guard": True, SMALL_ROOMS: ["climate.bath", "climate.wc"]}
    assert [(SMALL_ROOMS, "climate.bath"), (SMALL_ROOMS, "climate.wc")] == [
        found for found in visited(section) if found[0] == SMALL_ROOMS
    ]
    renamed = rename_in_control(section, "climate.wc", "climate.toilet")
    assert renamed[SMALL_ROOMS] == ["climate.bath", "climate.toilet"]
    assert {k: v for k, v in renamed.items() if k != SMALL_ROOMS} == {
        k: v for k, v in section.items() if k != SMALL_ROOMS
    }
    assert section[SMALL_ROOMS] == ["climate.bath", "climate.wc"]
    assert rename_in_control(section, "climate.other", "climate.new") == section


def test_an_entry_of_the_small_rooms_that_is_no_text_stays_as_it_is() -> None:
    """W66, S5: what cannot be read is left out by the parser, never touched here."""
    from custom_components.vtherm_smart_boiler.control_config import rename_in_control

    section = ENTITY_PATH | {
        "valve_guard": True,
        SMALL_ROOMS: [None, 7, "climate.bath", {"a": 1}],
    }
    assert [found for found in visited(section) if found[0] == SMALL_ROOMS] == [
        (SMALL_ROOMS, "climate.bath")
    ]
    renamed = rename_in_control(section, "climate.bath", "climate.new")
    assert renamed[SMALL_ROOMS] == [None, 7, "climate.new", {"a": 1}]


@pytest.mark.parametrize("stored", [None, "climate.bath", 7, {"climate.bath": True}, []], ids=repr)
def test_small_rooms_that_are_no_list_name_nothing(stored: Any) -> None:
    from custom_components.vtherm_smart_boiler.control_config import rename_in_control

    section = ENTITY_PATH | {"valve_guard": True, SMALL_ROOMS: stored}
    assert not [found for found in visited(section) if found[0] == SMALL_ROOMS]
    assert rename_in_control(section, "climate.bath", "climate.new") == section


@pytest.mark.parametrize("hold", [None, False])
def test_small_rooms_hidden_with_the_hold_off_name_nothing(hold: Any) -> None:
    """As any hidden setting: not followed by a rename, no repair where the room is removed."""
    from custom_components.vtherm_smart_boiler.control_config import rename_in_control

    section = ENTITY_PATH | {"valve_guard": hold, SMALL_ROOMS: ["climate.bath"]}
    assert not [found for found in visited(section) if found[0] == SMALL_ROOMS]
    assert rename_in_control(section, "climate.bath", "climate.new") == section


@pytest.mark.parametrize(
    ("circuits", "zones", "expected"),
    [
        ((), (), 1.3),  # no circuit
        ((MAIN,), (), 1.3),  # one circuit: VT's rooms on no list are radiators
        ((MAIN,), (Zone("climate.a", "main", EmitterType.CONVECTOR),), 1.3),
        ((MAIN,), (Zone("climate.a", "main", EmitterType.UNDERFLOOR),), 1.1),
        (  # several: the straight circuit's listed rooms only
            (Circuit("b", CircuitControl.SEPARATE), MAIN),
            (
                Zone("climate.a", "main", EmitterType.CONVECTOR),
                Zone("climate.b", "b", EmitterType.UNDERFLOOR),
            ),
            1.4,
        ),
        ((Circuit("b", CircuitControl.SEPARATE), MAIN), (), 1.3),  # none listed
    ],
    ids=["none", "one", "one_convector", "one_underfloor", "several", "several_empty"],
)
def test_the_exponent_the_curve_ran_with_before(
    circuits: tuple[Circuit, ...], zones: tuple[Zone, ...], expected: float
) -> None:
    """I14.11: the exponent the migration fits a slope to, where none was entered — what the
    curve took from its rooms (I12.17): the lowest emitter on the circuit it served."""
    from custom_components.vtherm_smart_boiler.control_config import exponent_before

    assert exponent_before(circuits, zones) == expected


# --- I19.2: an entity control writes or reads is none of the user's hot-water controls -------

HOT_WATER_CLASH = "control_entity_is_hot_water_control"
_HAND_BACK_SWITCH = {
    "hand_back": "switch",
    "hand_back_entity": "switch.external",
    "hand_back_entity_write_type": "held",
}


@pytest.mark.parametrize(
    ("data", "installation", "entity"),
    [
        (ENTITY, RADIATORS, "number.boiler_flow"),  # the heating target
        (ENTITY | _HEATING_SWITCH, RADIATORS, "switch.heat"),  # the heating switch
        (ENTITY | _HEATING_SWITCH | _HAND_BACK_SWITCH, RADIATORS, "switch.external"),
        (ENTITY, RADIATORS, "sensor.boiler_flow_setpoint"),  # the setpoint's read-back
        (OTGW | {"ch_confirmed_entity": "binary_sensor.ch"}, RADIATORS, "binary_sensor.ch"),
        (
            OTGW | WITH_THERMOSTAT | {"thermostat_setpoint_entity": "number.room"},
            RADIATORS,
            "number.room",
        ),
        (OTGW | {"restart_entity": "sensor.restarts"}, RADIATORS, "sensor.restarts"),
        (RELAY, ON_OFF, "switch.boiler_relay"),
    ],
    ids=[
        "heating_target",
        "heating_switch",
        "external_control_switch",
        "read_back",
        "heating_read_back",
        "thermostat_setpoint",
        "restart",
        "relay",
    ],
)
def test_a_control_entity_that_is_a_hot_water_control_is_a_blocker(
    data: dict, installation: Installation, entity: str
) -> None:
    """I19.2 (mixed up): stored options — a hand edit, or saved before the form checked both
    ways — where an entity control writes or reads is one of the user's hot-water controls:
    control would write heating water into hot water's setpoint, or switch hot water off. A
    blocker of its own, whatever else the options lack, on every path. Negative: hot-water
    controls of their own, or none, change nothing."""
    control = parse_control(data, installation, None)
    assert entity in control.entities
    clean = config_blockers(control, installation)
    assert HOT_WATER_CLASH not in clean
    for hot_water in ((entity,), ("script.heat_now", entity), [entity, entity]):
        found = config_blockers(control, installation, hot_water=hot_water)
        assert found.count(HOT_WATER_CLASH) == 1
        assert [blocker for blocker in found if blocker != HOT_WATER_CLASH] == clean
    for hot_water in ((), ("number.dhw_setpoint", "switch.dhw", "script.heat_now"), ("",)):
        assert config_blockers(control, installation, hot_water=hot_water) == clean


def test_the_hot_water_blocker_comes_with_the_one_entity_rules() -> None:
    """I19.2, P-115: the blocker stands beside "one entity, two signals" — after the class's
    blockers, before what the path lacks. Monitoring only, or no control: the one reason, as
    before."""
    shared = {Signal.RETURN: Signal.FLOW}
    control = parse_control(ENTITY, RADIATORS, None)
    found = config_blockers(control, RADIATORS, shared, hot_water=("number.boiler_flow",))
    assert found == ["entity_for_two_signals", HOT_WATER_CLASH, "no_heating_switch"]
    relay = parse_control(RELAY | {"relay_is_separate_contact": False}, RADIATORS, None)
    found = config_blockers(relay, RADIATORS, hot_water=("switch.boiler_relay",))
    assert found == ["path_not_for_boiler_class", HOT_WATER_CLASH, "relay_contact_not_confirmed"]
    monitor = parse_control(ENTITY, RADIATORS, None, control_mode=ControlMode.MONITOR)
    assert config_blockers(monitor, RADIATORS, hot_water=("number.boiler_flow",)) == [
        "control_mode_monitor"
    ]
    nothing = parse_control({}, RADIATORS, None)
    assert config_blockers(nothing, RADIATORS, hot_water=("number.boiler_flow",)) == [
        "no_write_path"
    ]


# --- I19.6: a read-back is no entity the options name in another role --------------------------

READ_BACK_CLASH = "read_back_in_another_role"
# The entity path's setpoint read-back, and heating on/off as the boiler gets it.
SETPOINT_READ_BACK = ENTITY["confirmed_entity"]
HEATING_READ_BACK = "binary_sensor.ch_echo"
_WITH_ECHO = ENTITY | _HEATING_SWITCH | {"ch_confirmed_entity": HEATING_READ_BACK}
_GATEWAY_ECHO = OTGW | WITH_THERMOSTAT | {"ch_confirmed_entity": HEATING_READ_BACK}
# Each role of the control section a read-back may not share, with the read-back and the
# section it is stored in: the setpoint's read-back as the heating switch, the external-control
# switch, the other read-back, the restart indicator, VT's
# helper; heating on/off's as the setpoint entity, the external-control switch, the other
# read-back, the thermostat's request, the restart indicator, VT's helper. VT's thresholds come
# with the entities beside control (``EntryConfig.entities_beside_control``, in test_config).
_CONTROL_ROLES = [
    ("ch_entity", SETPOINT_READ_BACK, _WITH_ECHO),
    ("hand_back_entity", SETPOINT_READ_BACK, _WITH_ECHO | _HAND_BACK_SWITCH),
    ("ch_confirmed_entity", SETPOINT_READ_BACK, _WITH_ECHO),
    ("restart_entity", SETPOINT_READ_BACK, _WITH_ECHO),
    ("vt_boiler_helper", SETPOINT_READ_BACK, _WITH_ECHO),
    ("setpoint_entity", HEATING_READ_BACK, _WITH_ECHO),
    ("hand_back_entity", HEATING_READ_BACK, _WITH_ECHO | _HAND_BACK_SWITCH),
    ("confirmed_entity", HEATING_READ_BACK, _WITH_ECHO),
    ("thermostat_setpoint_entity", HEATING_READ_BACK, _GATEWAY_ECHO),
    ("restart_entity", HEATING_READ_BACK, _GATEWAY_ECHO),
    ("vt_boiler_helper", HEATING_READ_BACK, _GATEWAY_ECHO),
]


def _blockers_with(data: dict, **given: Any) -> list[str]:
    return config_blockers(parse_control(data, RADIATORS, None), RADIATORS, **given)


@pytest.mark.parametrize(
    ("role", "read_back", "data"),
    _CONTROL_ROLES,
    ids=[
        f"{'setpoint' if read_back == SETPOINT_READ_BACK else 'heating'}_as_{role}"
        for role, read_back, _data in _CONTROL_ROLES
    ],
)
def test_a_read_back_in_another_control_role_is_a_blocker(
    role: str, read_back: str, data: dict
) -> None:
    """I19.6 (mixed up): stored options — a hand edit, or saved before the forms checked it —
    where a read-back is also an entity of the control section in another role: control would
    judge its writes, and a hand-back's release, by that entity's value. A blocker of its own,
    once, whatever else the options lack. Negative: an entity of its own changes nothing."""
    own = _blockers_with(data | {role: "sensor.own_role"})
    assert READ_BACK_CLASH not in own
    found = _blockers_with(data | {role: read_back})
    assert found.count(READ_BACK_CLASH) == 1
    assert [blocker for blocker in found if blocker != READ_BACK_CLASH] == own


@pytest.mark.parametrize(
    ("read_back", "signal"),
    [
        (SETPOINT_READ_BACK, Signal.FLOW),
        (SETPOINT_READ_BACK, Signal.OUTDOOR),
        (SETPOINT_READ_BACK, Signal.DHW_SETPOINT),
        (HEATING_READ_BACK, Signal.FLAME),
        (HEATING_READ_BACK, Signal.CH_SETPOINT),
    ],
    ids=[
        "setpoint_as_flow",
        "setpoint_as_outdoor",
        "setpoint_as_dhw",
        "heating_as_flame",
        "heating_as_ch_setpoint",
    ],
)
def test_a_read_back_that_is_a_mapped_signal_is_a_blocker(read_back: str, signal: Signal) -> None:
    """I19.6: a read-back of the control section's own (a hand edit, taken first, I8.5b) that is
    another mapped signal's entity — the flow, the outdoor, hot water's setpoint; heating on/off's
    as the flame or the CH setpoint, which no "one entity, two signals" rule sees (heating on/off
    is no signal). Negative: the signals' own entities change nothing."""
    signals = {Signal.FLAME: "binary_sensor.flame", Signal.FLOW: "sensor.flow"}
    assert READ_BACK_CLASH not in _blockers_with(_WITH_ECHO, signals=signals)
    found = _blockers_with(_WITH_ECHO, signals=signals | {signal: read_back})
    assert found.count(READ_BACK_CLASH) == 1


@pytest.mark.parametrize("read_back", [SETPOINT_READ_BACK, HEATING_READ_BACK])
def test_a_read_back_named_beside_control_is_a_blocker(read_back: str) -> None:
    """I19.6: a read-back that is an entity the options name outside the signals and the control
    section (``EntryConfig.entities_beside_control``: a circuit's flow, request or need entity, a
    room or its device, the weather): a blocker, once, even named twice. Negative: other
    entities, an empty name, none at all."""
    clean = _blockers_with(_WITH_ECHO)
    for named in ((read_back,), ("sensor.circuit_flow", read_back), [read_back, read_back]):
        found = _blockers_with(_WITH_ECHO, named=named)
        assert found.count(READ_BACK_CLASH) == 1
        assert [blocker for blocker in found if blocker != READ_BACK_CLASH] == clean
    for named in ((), ("sensor.circuit_flow", "weather.home"), ("",)):
        assert _blockers_with(_WITH_ECHO, named=named) == clean


def test_a_read_back_may_read_its_own_target_back() -> None:
    """I19.6: what stays allowed — the setpoint entity read back itself (a number that shows what
    it holds, as EMS-ESP's ``selflowtemp``: unverified), the heating switch its own state, the
    read-back picked as its own signal ("CH setpoint"). No blocker."""
    target = ENTITY["setpoint_entity"]
    assert READ_BACK_CLASH not in _blockers_with(ENTITY | {"confirmed_entity": target})
    switch = _HEATING_SWITCH["ch_entity"]
    assert READ_BACK_CLASH not in _blockers_with(_WITH_ECHO | {"ch_confirmed_entity": switch})
    signals = {Signal.FLAME: "binary_sensor.flame", Signal.CH_SETPOINT: SETPOINT_READ_BACK}
    assert READ_BACK_CLASH not in _blockers_with(_WITH_ECHO, signals=signals)
    # The signals given without their entities, or not at all: nothing to compare.
    assert READ_BACK_CLASH not in _blockers_with(_WITH_ECHO, signals=(Signal.FLOW,))


def test_a_read_back_clash_another_rule_names_is_not_named_twice() -> None:
    """I19.6: where a more particular rule names the clash already, its blocker stands alone —
    the thermostat's request as the setpoint's read-back (PB-70), the read-back's signal dropped
    for another signal's (one entity, two signals: X5.2), a hot-water control (I19.2)."""
    thermostat = OTGW | WITH_THERMOSTAT | {"thermostat_setpoint_entity": OTGW["confirmed_entity"]}
    assert _blockers_with(thermostat) == ["thermostat_setpoint_same_as_read_back"]
    signals = {Signal.FLAME: "binary_sensor.flame", Signal.FLOW: OTGW["confirmed_entity"]}
    shared = {Signal.CH_SETPOINT: Signal.FLOW}
    control = parse_control(OTGW, RADIATORS, None)
    assert config_blockers(control, RADIATORS, shared, signals=signals) == [
        "entity_for_two_signals"
    ]
    hot_water = (OTGW["confirmed_entity"],)
    assert config_blockers(control, RADIATORS, hot_water=hot_water) == [HOT_WATER_CLASH]


def test_the_read_back_blocker_comes_after_the_targets() -> None:
    """I19.6, P-115: the blocker stands after what the writes go to and the confirmed setpoint,
    before the topology's. The relay reads no read-back (its own state is its read-back): no such
    blocker on its path. Monitoring only, or no control: the one reason, as before."""
    shared = {Signal.RETURN: Signal.FLOW}
    control = parse_control(ENTITY, RADIATORS, None)
    found = config_blockers(
        control,
        RADIATORS,
        shared,
        hot_water=("number.boiler_flow",),
        named=(SETPOINT_READ_BACK,),
    )
    assert found == [
        "entity_for_two_signals",
        HOT_WATER_CLASH,
        "no_heating_switch",
        READ_BACK_CLASH,
    ]
    no_topology = parse_control(OTGW | {"topology": ""}, RADIATORS, None)
    found = config_blockers(no_topology, RADIATORS, named=(OTGW["confirmed_entity"],))
    assert found == [READ_BACK_CLASH, "no_topology"]
    relay = parse_control(RELAY | {"confirmed_entity": "sensor.left"}, ON_OFF, None)
    assert config_blockers(relay, ON_OFF, named=("sensor.left",)) == []
    monitor = parse_control(ENTITY, RADIATORS, None, control_mode=ControlMode.MONITOR)
    assert config_blockers(monitor, RADIATORS, named=(SETPOINT_READ_BACK,)) == [
        "control_mode_monitor"
    ]


def test_the_options_taken_with_hand_back_through_their_own_route() -> None:
    """An owed hand-back goes through the options the boiler was taken with (``taken_with``):
    their write path and targets as stored — the MQTT topics and the read-backs from the
    options now only where the stored section names none —, with the connection's checked
    device file only where its route writes through that path, else the path's own safety and
    writing. What cannot be read, or controls nothing, gives nothing."""
    gateway = {"boiler": {"connection": "opentherm_gw"}}
    other = {"boiler": {"connection": "ems_esp"}, "signals": {"ch_setpoint": "sensor.now"}}
    taken = options_taken_with(OTGW, RADIATORS, gateway)
    assert taken is not None
    assert taken.connection == "opentherm_gw"
    abilities = connection_abilities("opentherm_gw")
    assert abilities is not None
    assert control_safety(taken) == abilities.safety
    # Another connection now, whose file writes through another path: the gateway path's own.
    taken = options_taken_with(OTGW, RADIATORS, other)
    assert taken is not None
    assert taken.connection is None
    assert control_safety(taken) == PATH_SAFETY[WritePath.OPENTHERM_GW]
    assert control_writing(taken) == PATH_WRITING[WritePath.OPENTHERM_GW]
    route = (WritePath.OPENTHERM_GW, "otgw", OTGW["confirmed_entity"], None)
    assert hand_back_route(taken) == route
    # A read-back stored with the section is its own; none stored: the options' now.
    bare = {key: value for key, value in OTGW.items() if key != "confirmed_entity"}
    taken = options_taken_with(bare, RADIATORS, other)
    assert taken is not None
    assert taken.confirmed_entity == "sensor.now"
    mqtt = {"write_path": "otgw_mqtt", "curve": CURVE}
    topics = {"boiler": {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}}
    taken = options_taken_with(mqtt, RADIATORS, topics)
    assert taken is not None
    assert hand_back_route(taken) == (WritePath.OTGW_MQTT, "OTGW", "otgw-1", None, None)
    taken = options_taken_with(mqtt | {"mqtt_top": "old"}, RADIATORS, topics)
    assert taken is not None
    assert hand_back_route(taken)[1] == "old"
    relay = options_taken_with(RELAY, ON_OFF, {})
    assert relay is not None
    assert hand_back_route(relay) == (WritePath.RELAY, "switch.boiler_relay")
    entity = options_taken_with(ENTITY, RADIATORS, other)
    assert entity is not None
    assert hand_back_route(entity) == (
        WritePath.ENTITY,
        "number.boiler_flow",
        None,
        None,
        ENTITY["confirmed_entity"],
        None,
    )
    unreadable = ("not options", {}, {"write_path": "no such path"}, ENTITY | {"hard_min": ""})
    for section in unreadable:
        assert options_taken_with(section, RADIATORS, other) is None, section


# --- W32 (R2): the two options of the return by itself are dropped -----------------------------

RETURN_KEYS = ("return_after_outside_change", "return_after_switch_hand_back")
# What a hand edit, an import or an older version may have stored under them: a clear true,
# a clear false, and every kind of wrong value — none of it is ever read as anything.
STORED_RETURN_VALUES = [True, False, "yes", "true", 1, 0, None, "", [True], {"on": True}, 2.5]


@pytest.mark.parametrize("value", STORED_RETURN_VALUES, ids=repr)
@pytest.mark.parametrize("key", RETURN_KEYS)
def test_the_migrated_section_drops_a_return_option_of_any_stored_value(
    key: str, value: object
) -> None:
    """W32 (minor version 36): the section as the migration leaves it holds neither key, whatever
    was stored under it — a True is never kept to be read as anything — and every other stored
    value stays as it was."""
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    stored = OTGW | {key: value}
    migrated = section_as_migrated(stored)
    assert key not in migrated
    assert migrated == section_as_migrated(OTGW)
    assert all(migrated[other] == OTGW[other] for other in OTGW if other in migrated)
    assert stored[key] is value  # the stored section itself is not changed


def test_the_migrated_section_drops_both_return_options_and_keeps_the_rest() -> None:
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    both = {"return_after_outside_change": True, "return_after_switch_hand_back": True}
    other = {"alarm_reactions": {"write_ignored": "hand_back"}, "hard_min": 31.0}
    assert section_as_migrated(OTGW | other | both) == section_as_migrated(OTGW | other)
    assert section_as_migrated(OTGW | other | both)["alarm_reactions"] == other["alarm_reactions"]
    # Idempotent: a section already migrated is read the same.
    once = section_as_migrated(OTGW | both)
    assert section_as_migrated(once) == once


@pytest.mark.parametrize(
    "section",
    [None, "gateway", ["return_after_outside_change"], 5, True, ("return_after_switch_hand_back",)],
    ids=repr,
)
def test_a_section_of_another_shape_is_left_as_it_is_by_the_return_drop(section: Any) -> None:
    """Wrong or missing input: nothing to drop from what is no mapping — it is returned as it
    came, for the reader to name; no crash."""
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    assert section_as_migrated(section) == section


def test_an_empty_section_stays_empty_under_the_return_drop() -> None:
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    assert section_as_migrated({}) == {}


@pytest.mark.parametrize("value", [True, False, "yes", 1, None], ids=repr)
@pytest.mark.parametrize("key", RETURN_KEYS)
@pytest.mark.parametrize("section", [OTGW, ENTITY, RELAY], ids=["gateway", "entity", "relay"])
def test_a_stored_return_option_is_read_as_nothing(
    section: dict[str, Any], key: str, value: object
) -> None:
    """R1/R2: the parser no longer has the options — a stored value, a True above all, changes
    nothing control is told — on every write path."""
    installation = ON_OFF if section is RELAY else RADIATORS
    options = parse_control(section | {key: value}, installation, None)
    assert not hasattr(options, key)
    assert options == parse_control(section, installation, None)


@pytest.mark.parametrize("key", RETURN_KEYS)
def test_the_options_a_session_took_the_boiler_with_are_read_without_the_return_keys(
    key: str,
) -> None:
    """R2: the control section stored with the control state (``taken_with``) is read as the
    migration leaves the options, so an update alone never makes the stored section differ from
    the options — the hand-back route and everything control reads are the same."""
    gateway = {"boiler": {"connection": "opentherm_gw"}}
    plain = options_taken_with(OTGW, RADIATORS, gateway)
    stored = options_taken_with(OTGW | {key: True}, RADIATORS, gateway)
    assert plain is not None
    assert stored is not None
    assert stored == plain
    assert hand_back_route(stored) == hand_back_route(plain)
