"""I28.1: a circuit behind a mixing valve the plugin runs, as the options store it and control
reads it — its settings, its entities, the blockers that refuse what is missing or mixed up."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import (
    CIRCUITS,
    ConfigError,
    EntryConfig,
)
from custom_components.vtherm_smart_boiler.control_config import (
    MIXING_ENTITY_IN_TWO_ROLES,
    MIXING_FLOOR_LIMITER,
    MIXING_INCOMPLETE,
    MIXING_ON_RELAY,
    MixingOptions,
    config_blockers,
    house_emitters,
    mixing_blockers,
    mixing_circuit,
    mixing_margin_short,
    parse_control,
    with_rooms_curve,
)
from custom_components.vtherm_smart_boiler.core.curve import (
    DEFAULT_SLOPE_UNDERFLOOR,
    DEFAULT_TIME_CONSTANT_S,
    UNDERFLOOR_TIME_CONSTANT_S,
    curve_of,
)
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    CircuitControl,
    EmitterType,
    Installation,
    MixingDrive,
    MixingTarget,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal

HELPER = "input_boolean.vt_central_boiler"
OTGW = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 1.2},
    "vt_boiler_helper": HELPER,
}
RELAY = {
    "write_path": "relay",
    "relay_entity": "switch.boiler_relay",
    "relay_is_separate_contact": True,
    "vt_boiler_helper": HELPER,
}
RADIATORS = Circuit("main", unmixed_underfloor=False)
FLOOR = Circuit(
    "floor",
    CircuitControl.MIXING_VALVE,
    max_flow=40.0,
    mixing_target=MixingTarget.CURVE,
    mixing_slope=0.4,
    mixing_shift=1.0,
    mixing_drive=MixingDrive.POSITION,
    floor_limiter=True,
)
HOUSE = Installation(
    Boiler(BoilerClass.FLOW_SETPOINT),
    (RADIATORS, FLOOR),
    (
        Zone("climate.living", "main"),
        Zone("climate.bath", "floor", EmitterType.UNDERFLOOR),
    ),
)
SENSORS = {"floor": "sensor.floor_mixed"}
DRIVES = {"floor": "valve.floor_mixer"}


def parsed(data: dict[str, Any] = OTGW, installation: Installation = HOUSE, **kw: Any):
    kw.setdefault("mixing_sensors", SENSORS)
    kw.setdefault("mixing_drives", DRIVES)
    return parse_control(data, installation, None, **kw)


def test_a_mixing_circuit_is_read_with_its_own_curve_and_rooms() -> None:
    control = parsed()
    [mixed] = control.loop.control.mixing
    assert mixed.circuit_id == "floor"
    assert mixed.maximum == 40.0
    assert mixed.target_mode is MixingTarget.CURVE
    assert mixed.curve == curve_of(0.4, 1.0)
    assert mixed.drive is MixingDrive.POSITION
    assert mixed.zones == frozenset({"climate.bath"})
    assert not mixed.every_room
    # I28.2: one outdoor mean for the house — a floor anywhere makes it 12 hours, for the
    # radiators' curve too
    assert control.loop.control.outdoor_time_constant_s == UNDERFLOOR_TIME_CONSTANT_S
    assert control.loop.control.elsewhere_zones == frozenset({"climate.living"})
    assert control.mixing == (
        MixingOptions("floor", "sensor.floor_mixed", MixingDrive.POSITION, DRIVES["floor"], True),
    )
    assert config_blockers(control, HOUSE) == []


def test_a_mixing_valve_does_not_block_control_but_a_second_unanswered_straight_circuit_does() -> (
    None
):
    """W32 (steps 7 to 9): a second straight circuit is refused for want of its answer
    (``circuits_water_not_answered``), no longer as ``one_direct_circuit_only``; the boiler's own
    mixing has the gateway's own reason (step 10)."""
    assert "one_direct_circuit_only" not in config_blockers(parsed(), HOUSE)
    assert "circuits_water_not_answered" not in config_blockers(parsed(), HOUSE)
    two = replace(HOUSE, circuits=(RADIATORS, Circuit("other", unmixed_underfloor=False), FLOOR))
    found = config_blockers(parsed(installation=two), two)
    assert "circuits_water_not_answered" in found
    assert "one_direct_circuit_only" not in found
    boiler_mixed = replace(
        HOUSE, circuits=(RADIATORS, FLOOR, Circuit("ch2", CircuitControl.THROUGH_BOILER))
    )
    blockers = config_blockers(parsed(installation=boiler_mixed), boiler_mixed)
    assert blockers == ["second_circuit_gateway_faulty"]


def test_a_fixed_target() -> None:
    fixed = replace(FLOOR, mixing_target=MixingTarget.FIXED, mixing_temperature=32.0)
    circuit = mixing_circuit(fixed, replace(HOUSE, circuits=(RADIATORS, fixed)))
    assert circuit is not None
    assert circuit.fixed == 32.0
    assert circuit.curve is None
    assert circuit.target(-20.0) == 32.0


def test_a_curve_without_a_slope_stored_runs_on_the_underfloor_default() -> None:
    bare = replace(FLOOR, mixing_slope=None, mixing_shift=None)
    circuit = mixing_circuit(bare, replace(HOUSE, circuits=(RADIATORS, bare)))
    assert circuit is not None
    assert circuit.curve == curve_of(DEFAULT_SLOPE_UNDERFLOOR, 0.0)


@pytest.mark.parametrize(
    "missing",
    [
        {"max_flow": None},
        {"mixing_target": None},
        {"mixing_drive": None},
        {"mixing_target": MixingTarget.FIXED, "mixing_temperature": None},
    ],
)
def test_a_setting_missing_blocks_control(missing: dict[str, Any]) -> None:
    broken = replace(FLOOR, **missing)
    house = replace(HOUSE, circuits=(RADIATORS, broken))
    assert mixing_circuit(broken, house) is None
    control = parsed(installation=house)
    assert control.loop.control.mixing == ()
    assert MIXING_INCOMPLETE in config_blockers(control, house)


@pytest.mark.parametrize(
    ("sensors", "drives"),
    [({}, DRIVES), (SENSORS, {}), ({"floor": ""}, DRIVES)],
)
def test_an_entity_missing_blocks_control(sensors: dict, drives: dict) -> None:
    control = parsed(mixing_sensors=sensors, mixing_drives=drives)
    assert control.loop.control.mixing == ()
    assert MIXING_INCOMPLETE in config_blockers(control, HOUSE)


def test_other_circuits_are_no_mixing_circuit() -> None:
    assert mixing_circuit(RADIATORS, HOUSE) is None


@pytest.mark.parametrize(
    ("sensor", "drive"),
    [
        ("valve.floor_mixer", "valve.floor_mixer"),  # the sensor is the drive
        ("sensor.boiler_flow", "valve.floor_mixer"),  # the mixed water is the boiler's flow
        ("sensor.floor_mixed", "sensor.otgw_control_setpoint"),  # control's read-back
        ("sensor.floor_mixed", "climate.bath"),  # a room: VT's thermostat as the valve
    ],
)
def test_an_entity_in_two_roles_blocks_control(sensor: str, drive: str) -> None:
    control = parsed(mixing_sensors={"floor": sensor}, mixing_drives={"floor": drive})
    signals = {Signal.FLOW: "sensor.boiler_flow"}
    assert MIXING_ENTITY_IN_TWO_ROLES in config_blockers(control, HOUSE, signals=signals)


def test_two_circuits_naming_the_same_valve_or_sensor_block_control() -> None:
    other = replace(FLOOR, circuit_id="hall")
    house = replace(HOUSE, circuits=(RADIATORS, FLOOR, other))
    for sensors, drives in (
        ({"floor": "sensor.a", "hall": "sensor.a"}, {"floor": "valve.a", "hall": "valve.b"}),
        ({"floor": "sensor.a", "hall": "sensor.b"}, {"floor": "valve.a", "hall": "valve.a"}),
    ):
        control = parsed(installation=house, mixing_sensors=sensors, mixing_drives=drives)
        assert mixing_blockers(control, house) == [MIXING_ENTITY_IN_TWO_ROLES]
    fine = parsed(
        installation=house,
        mixing_sensors={"floor": "sensor.a", "hall": "sensor.b"},
        mixing_drives={"floor": "valve.a", "hall": "valve.b"},
    )
    assert mixing_blockers(fine, house) == []


def test_the_relay_path_takes_no_mixing_valve() -> None:
    on_off = replace(HOUSE, boiler=Boiler(BoilerClass.ON_OFF))
    control = parsed(RELAY, on_off)
    assert control.loop.control.mixing == ()
    assert MIXING_ON_RELAY in config_blockers(control, on_off)


def test_the_house_s_rooms_now_set_its_one_time_constant() -> None:
    """I28.2: a floor anywhere in the house — on the mixed circuit here — makes the house's mean
    12 hours; with no floor left, 3 hours; with no room now, as configured."""
    control = parsed()
    radiators_now = replace(
        HOUSE,
        zones=(Zone("climate.living", "main"), Zone("climate.bath", "floor")),
    )
    moved = with_rooms_curve(control, radiators_now).loop.control
    assert moved.outdoor_time_constant_s == DEFAULT_TIME_CONSTANT_S
    assert with_rooms_curve(control, HOUSE) is control
    assert with_rooms_curve(control, replace(HOUSE, zones=())) is control
    assert house_emitters(HOUSE) == {EmitterType.RADIATOR, EmitterType.UNDERFLOOR}


def test_one_circuit_behind_a_mixing_valve_takes_every_room() -> None:
    only = replace(FLOOR, circuit_id="main")
    house = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (only,),
        (Zone("climate.bath", "main", EmitterType.UNDERFLOOR),),
    )
    control = parsed(
        installation=house,
        mixing_sensors={"main": "sensor.floor_mixed"},
        mixing_drives={"main": "valve.floor_mixer"},
    )
    [mixed] = control.loop.control.mixing
    assert mixed.every_room
    assert control.loop.control.elsewhere_zones == frozenset()
    assert config_blockers(control, house) == []


# --- the options as stored ------------------------------------------------------------------


def options(circuit: dict[str, Any]) -> dict[str, Any]:
    return {
        CIRCUITS: [
            {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"},
            {"id": "floor", **circuit},
        ]
    }


STORED = {
    "control": "mixing_valve",
    "max_flow": 40.0,
    "flow_entity": "sensor.floor_mixed",
    "mixing_target": "curve",
    "mixing_slope": 0.4,
    "mixing_shift": 1.0,
    "mixing_drive": "position",
    "mixing_valve_entity": "valve.floor_mixer",
    # the other drive's entity, kept from before: never read
    "mixing_target_entity": "number.floor_target",
}


def test_the_options_store_a_mixing_circuit() -> None:
    config = EntryConfig.from_options(options(STORED))
    circuit = config.installation.circuit("floor")
    assert circuit is not None
    assert circuit.control is CircuitControl.MIXING_VALVE
    assert circuit.mixing_target is MixingTarget.CURVE
    assert (circuit.mixing_slope, circuit.mixing_shift) == (0.4, 1.0)
    assert circuit.mixing_drive is MixingDrive.POSITION
    assert config.mixing_drive_entities == {"floor": "valve.floor_mixer"}
    assert config.circuit_flow_entities == {"floor": "sensor.floor_mixed"}
    assert "valve.floor_mixer" in config.entities_beside_control


def test_another_circuit_keeps_its_mixing_settings_unread() -> None:
    config = EntryConfig.from_options(options({**STORED, "control": "separate"}))
    circuit = config.installation.circuit("floor")
    assert circuit is not None
    assert circuit.mixing_target is None
    assert circuit.mixing_drive is None
    assert config.mixing_drive_entities == {}


@pytest.mark.parametrize("key", ["mixing_target", "mixing_drive"])
@pytest.mark.parametrize("raw", ["later_value", 3, None])
def test_an_answer_this_version_does_not_know_is_no_answer(key: str, raw: object) -> None:
    config = EntryConfig.from_options(options({**STORED, key: raw}))
    circuit = config.installation.circuit("floor")
    assert circuit is not None
    assert getattr(circuit, key) is None


@pytest.mark.parametrize(
    ("key", "raw"),
    [
        ("mixing_slope", 9.0),
        ("mixing_slope", float("nan")),
        ("mixing_shift", -40.0),
        ("mixing_temperature", 95.0),
        ("mixing_temperature", "warm"),
        ("mixing_temperature", True),
    ],
)
def test_a_stored_number_out_of_its_bounds_is_refused(key: str, raw: object) -> None:
    with pytest.raises(ConfigError, match="invalid_circuit"):
        EntryConfig.from_options(options({**STORED, key: raw}))


def test_an_entry_stored_before_keeps_its_circuits_as_they_are() -> None:
    """The migration leaves stored entries as they are: nothing of I28 is added to them."""
    before = {
        CIRCUITS: [
            {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"},
            {"id": "floor", "control": "separate", "max_flow": 40.0, "needed_temperature": 35},
        ]
    }
    config = EntryConfig.from_options(before)
    assert all(c.mixing_target is None for c in config.installation.circuits)
    assert config.mixing_drive_entities == {}


def test_a_floor_without_its_safety_limiter_confirmed_blocks_control() -> None:
    """EN 1264-4 §4.2.2.5.1: a floor behind the valve needs its own safety limiter, independent
    of the control — not confirmed, control is blocked; radiators behind it need none."""
    unconfirmed = replace(FLOOR, floor_limiter=False)
    house = replace(HOUSE, circuits=(RADIATORS, unconfirmed))
    control = parsed(installation=house)
    assert control.mixing[0].limiter_missing
    assert mixing_blockers(control, house) == [MIXING_FLOOR_LIMITER]
    radiators = replace(
        house, zones=(Zone("climate.living", "main"), Zone("climate.bath", "floor"))
    )
    assert mixing_blockers(parsed(installation=radiators), radiators) == []


def test_the_margin_check_names_a_floor_the_boiler_cannot_serve() -> None:
    """Wolf's rule: the boiler's water's cap at least the mixed circuit's maximum plus 5 K."""
    low = replace(HOUSE, circuits=(replace(RADIATORS, max_flow=43.0), FLOOR))
    assert mixing_margin_short(parsed(installation=low)) == [("floor", 40.0, 45.0, 43.0)]
    assert mixing_margin_short(parsed()) == []
    boiler = parse_control(OTGW, HOUSE, 44.0, mixing_sensors=SENSORS, mixing_drives=DRIVES)
    assert mixing_margin_short(boiler) == [("floor", 40.0, 45.0, 44.0)]


# --- W32, step 5a: the excess, a field of the circuit -------------------------------------------


@pytest.mark.parametrize(
    ("excess", "short"),
    [
        (0.0, []),
        (3.0, []),  # 40 + 3 is the very cap
        (3.5, [("floor", 40.0, 43.5, 43.0)]),
        (None, [("floor", 40.0, 45.0, 43.0)]),  # nothing stored: 5 K
        (20.0, [("floor", 40.0, 60.0, 43.0)]),
    ],
)
def test_the_margin_check_takes_the_circuit_s_own_excess(
    excess: float | None, short: list[tuple[str, float, float, float]]
) -> None:
    floor = replace(FLOOR, water_excess=excess)
    low = replace(HOUSE, circuits=(replace(RADIATORS, max_flow=43.0), floor))
    assert mixing_margin_short(parsed(installation=low)) == short


def stored_excess(circuit: dict[str, Any]) -> float:
    """The excess control runs the circuit with, read from the options as stored."""
    config = EntryConfig.from_options(options(circuit))
    found = config.installation.circuit("floor")
    assert found is not None
    control = parsed(
        installation=config.installation,
        mixing_sensors=config.circuit_flow_entities,
        mixing_drives=config.mixing_drive_entities,
    )
    [mixed] = control.loop.control.mixing
    return mixed.excess


@pytest.mark.parametrize("excess", [0, 0.5, 5, 12.5, 20])
def test_a_stored_excess_is_read(excess: float) -> None:
    assert stored_excess({**STORED, "water_excess": excess}) == float(excess)


def test_an_entry_from_before_keeps_the_5_k_it_had() -> None:
    assert "water_excess" not in STORED
    assert stored_excess(STORED) == 5.0
    assert stored_excess({**STORED, "water_excess": None}) == 5.0
    assert stored_excess({**STORED, "water_excess": ""}) == 5.0


@pytest.mark.parametrize(
    "raw", [-0.5, 20.5, 500, float("nan"), float("inf"), "nan", "warm", True, False, [10], {"k": 1}]
)
def test_a_stored_excess_that_cannot_be_used_is_5_k_and_the_entry_runs(raw: object) -> None:
    assert stored_excess({**STORED, "water_excess": raw}) == 5.0


@pytest.mark.parametrize("raw", [10.0, 99.0, "warm"])
@pytest.mark.parametrize("control", ["separate", "passive_fixed", "through_boiler"])
def test_an_excess_left_on_a_circuit_of_another_kind_does_nothing(control: str, raw: Any) -> None:
    """Until steps 8 to 10 only a mixing valve the plugin runs has the field."""
    circuit = {**STORED, "control": control, "water_excess": raw}
    if control == "passive_fixed":
        circuit["fixed_temperature"] = 35
    config = EntryConfig.from_options(options(circuit))
    assert parsed(installation=config.installation).loop.control.mixing == ()


def test_each_circuit_is_read_with_its_own_excess() -> None:
    mixing = {**STORED, "zones": ["climate.bath"], "water_excess": 0}
    found = options(mixing)
    found[CIRCUITS].append(
        {**mixing, "id": "hall", "zones": ["climate.hall"], "flow_entity": "sensor.hall_mixed",
         "mixing_valve_entity": "valve.hall_mixer", "water_excess": 12}
    )  # fmt: skip
    config = EntryConfig.from_options(found)
    control = parsed(
        installation=config.installation,
        mixing_sensors=config.circuit_flow_entities,
        mixing_drives=config.mixing_drive_entities,
    )
    assert {m.circuit_id: m.excess for m in control.loop.control.mixing} == {
        "floor": 0.0,
        "hall": 12.0,
    }
