"""I28.1 through the forms: a circuit behind a mixing valve the plugin runs — its fields revealed by
its type, what it needs and what it refuses mixed up (the negative cases of I28.7), the floor's
own safety limiter and its highest water."""

# ruff: noqa: F811

from __future__ import annotations

import contextlib
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.core.installation import CircuitControl

from . import test_config_flow_water as water
from .test_config_flow import (  # the entities fixture comes with them
    built_on,
    circuits_of,
    create_entry,
    entities,  # noqa: F401
    open_circuit,
    options_step,
    start_setup,
)
from .test_settings_ws import answers, item_of, read, save, settings_client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MIXED = "sensor.floor_mixed"
TARGET = "number.floor_target"
VALVE = "valve.floor_mixer"
POSITION = "number.floor_position"


def _devices(hass: HomeAssistant) -> None:
    """The mixing valve's entities: the mixed water's sensor, a controller's target (A), a valve
    and a position number (B)."""
    hass.states.async_set(
        MIXED, "29.5", {"unit_of_measurement": "°C", "device_class": "temperature"}
    )
    hass.states.async_set(
        TARGET, "35", {"unit_of_measurement": "°C", "min": 10, "max": 60, "step": 0.5}
    )
    hass.states.async_set(VALVE, "open", {"current_position": 30, "supported_features": 15})
    hass.states.async_set(
        POSITION, "30", {"unit_of_measurement": "%", "min": 0, "max": 100, "step": 1}
    )


def shown(result: dict[str, Any]) -> set[str]:
    return {str(marker) for marker in result["data_schema"].schema}


def default(result: dict[str, Any], key: str) -> Any:
    for marker in result["data_schema"].schema:
        if str(marker) == key:
            return flow.marker_value(marker)
    raise KeyError(key)


async def fill(hass: HomeAssistant, result: dict[str, Any], answer: dict[str, Any]) -> dict:
    """The circuit's form answered as a user would: its type first, then the fields each answer
    reveals, until the form shows nothing new — an error, or the save."""
    result = await options_step(hass, result, {"control": answer["control"]})
    for _ in range(4):
        fields = shown(result)
        result = await options_step(hass, result, {k: v for k, v in answer.items() if k in fields})
        if result.get("type") is not FlowResultType.FORM or result.get("errors"):
            return result
        if shown(result) <= fields:
            return result
    raise AssertionError("the form kept revealing fields")


BASE = {"control": "mixing_valve", "max_flow": 40}


async def test_its_type_reveals_its_fields_with_cautious_defaults(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """At the simple level too: the mixed water's sensor, what its water follows — a curve of its
    own by default, its slope and shift set on the Boiler page (I28.9) —, its drive — a
    controller's target by default — and that drive's entity; the other drive's entity once the
    drive changes."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert "mixing_target" not in shown(result)
    result = await options_step(hass, result, {"control": "mixing_valve"})
    assert {
        "flow_entity",
        "mixing_target",
        "mixing_drive",
        "mixing_target_entity",
    } <= shown(result)
    assert not {"mixing_slope", "mixing_shift"} & shown(result)  # the page's (I28.9)
    assert "mixing_temperature" not in shown(result)
    assert "mixing_valve_entity" not in shown(result)
    assert "floor_limiter" not in shown(result)  # no room marked underfloor
    assert default(result, "mixing_target") == "curve"
    assert default(result, "mixing_drive") == "target"
    answer = {**BASE, "mixing_target": "fixed", "mixing_drive": "position"}
    result = await options_step(hass, result, answer)
    assert {"mixing_temperature", "mixing_valve_entity"} <= shown(result)
    assert not {"mixing_slope", "mixing_target_entity"} & shown(result)


@pytest.mark.parametrize(
    ("answer", "errors"),
    [
        ({"control": "mixing_valve"}, {"max_flow": "max_flow_needed_for_mixing"}),
        (BASE, {"flow_entity": "mixing_sensor_needed"}),
        (
            BASE | {"flow_entity": MIXED, "mixing_target": "fixed"},
            {"mixing_temperature": "mixing_temperature_missing"},
        ),
        (BASE | {"flow_entity": MIXED}, {"mixing_target_entity": "mixing_entity_needed"}),
        # the boiler's own flow as the mixed water: swapped
        (
            BASE | {"flow_entity": "boiler_flow", "mixing_target_entity": TARGET},
            {"flow_entity": "mixing_sensor_is_boiler_flow"},
        ),
        # VT's thermostat as the controller: a room
        (
            BASE | {"flow_entity": MIXED, "mixing_target_entity": "living"},
            {"mixing_target_entity": "mixing_entity_twice"},
        ),
        # a sensor as the valve: the form's filter refuses it
        (
            BASE | {"flow_entity": MIXED, "mixing_drive": "position", "mixing_valve_entity": MIXED},
            {"mixing_valve_entity": "entity_not_suitable"},
        ),
    ],
)
async def test_what_it_needs_and_what_it_refuses(
    hass: HomeAssistant, entities: dict[str, str], answer: dict[str, Any], errors: dict
) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    named = {"boiler_flow": entities["flow"], "living": entities["living"]}
    answer = {k: named.get(v, v) if isinstance(v, str) else v for k, v in answer.items()}
    result = await fill(hass, result, answer)
    assert result["errors"] == errors


@pytest.mark.parametrize(
    ("state", "attributes"),
    [
        ("35", {"unit_of_measurement": "°C", "min": 45, "max": 80}),  # nothing at or below 40
        ("35", {"unit_of_measurement": "%", "min": 0, "max": 100}),  # no temperature
    ],
)
async def test_a_target_entity_that_cannot_take_the_range_is_refused(
    hass: HomeAssistant, entities: dict[str, str], state: str, attributes: dict
) -> None:
    _devices(hass)
    hass.states.async_set(TARGET, state, attributes)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    answer = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}
    result = await fill(hass, result, answer)
    assert result["errors"] == {"mixing_target_entity": "mixing_target_cannot_take"}


@pytest.mark.parametrize(
    ("entity", "state", "attributes"),
    [
        (VALVE, "open", {"current_position": 30, "supported_features": 3}),  # open/close only
        (VALVE, "open", {}),  # no features told
        (POSITION, "30", {"unit_of_measurement": "%", "min": 10, "max": 100}),
        (POSITION, "30", {"unit_of_measurement": "%", "min": 0, "max": 90}),
        (POSITION, "30", {"unit_of_measurement": "°C", "min": 0, "max": 100}),
        (POSITION, "30", {"unit_of_measurement": "%"}),  # its range not told
    ],
)
async def test_a_valve_that_cannot_take_a_position_is_refused(
    hass: HomeAssistant, entities: dict[str, str], entity: str, state: str, attributes: dict
) -> None:
    _devices(hass)
    hass.states.async_set(entity, state, attributes)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    answer = BASE | {"flow_entity": MIXED, "mixing_drive": "position"}
    result = await fill(hass, result, answer | {"mixing_valve_entity": entity})
    assert result["errors"] == {"mixing_valve_entity": "mixing_valve_cannot_take"}


@pytest.mark.parametrize("entity", [VALVE, POSITION])
async def test_a_valve_driven_circuit_is_saved(
    hass: HomeAssistant, entities: dict[str, str], entity: str
) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    answer = BASE | {"flow_entity": MIXED, "mixing_drive": "position"}
    result = await fill(hass, result, answer | {"mixing_valve_entity": entity})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    [circuit] = circuits_of(hass, entry_id)
    assert circuit["mixing_valve_entity"] == entity
    assert circuit["mixing_drive"] == "position"
    # No room yet: the radiators' slope, the warmer where in doubt (I14.12, the owner 2026-12-10);
    # no shift stored — 0 until the page changes it (I28.9).
    assert circuit["mixing_slope"] == 1.2
    assert "mixing_shift" not in circuit


async def test_a_controller_driven_fixed_circuit_is_saved_and_read(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    answer = BASE | {"flow_entity": MIXED, "mixing_target": "fixed"}
    answer |= {"mixing_temperature": 32, "mixing_target_entity": TARGET}
    result = await fill(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options
    [circuit] = options["circuits"]
    assert circuit | {} == circuit | {
        "control": "mixing_valve",
        "max_flow": 40,
        "flow_entity": MIXED,
        "mixing_target": "fixed",
        "mixing_temperature": 32,
        "mixing_drive": "target",
        "mixing_target_entity": TARGET,
    }
    config = EntryConfig.from_options(options)
    [read] = config.installation.circuits
    assert read.control is CircuitControl.MIXING_VALVE
    assert read.mixing_temperature == 32
    assert config.mixing_drive_entities == {read.circuit_id: TARGET}


async def test_a_floor_on_it_asks_its_safety_limiter_and_offers_the_asphalt_limit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """EN 1264-4: a floor behind the valve asks its own safety limiter; without it the save
    goes, and control is blocked by it. Its highest water is offered at the mastic asphalt's
    limit; above 55 °C it is confirmed, as an unmixed floor's (I22.18)."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    floor = {
        "control": "mixing_valve",
        "flow_entity": MIXED,
        "underfloor": [entities["living"]],
    }
    result = await options_step(hass, result, {"control": "mixing_valve"})
    result = await options_step(hass, result, floor)
    assert "floor_limiter" in shown(result)
    assert default(result, "floor_limiter") is False
    assert default(result, "max_flow") == flow.MIXING_FLOOR_MAX_C
    hot = floor | {"max_flow": 60, "mixing_target_entity": TARGET, "floor_limiter": False}
    result = await options_step(hass, result, hot)
    assert result["errors"] == {"max_flow": "max_flow_hot_floor"}
    result = await options_step(hass, result, hot | {"max_flow": 45})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    options = hass.config_entries.async_get_entry(entry_id).options
    [circuit] = options["circuits"]
    assert circuit["floor_limiter"] is False
    [read] = EntryConfig.from_options(options).installation.circuits
    assert read.floor_limiter is False
    # confirmed: kept as answered
    result = await open_circuit(hass, entry_id)
    result = await options_step(hass, result, hot | {"max_flow": 45, "floor_limiter": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert circuits_of(hass, entry_id)[0]["floor_limiter"] is True


def test_the_mixing_checks_read_every_other_circuit(hass: HomeAssistant) -> None:
    """The other circuits' entities, each field and their rooms: a drive or a sensor one of
    them names is refused; one of another shape is passed over."""
    _devices(hass)
    circuit = {
        "control": "mixing_valve",
        "max_flow": 40,
        "flow_entity": MIXED,
        "mixing_target_entity": TARGET,
    }
    assert flow.circuit_mixing_error(hass, {}, circuit, ["broken", {}]) == {}
    for field in ("flow_entity", "request_entity", "needed_entity", "mixing_valve_entity"):
        other = {field: TARGET}
        assert flow.circuit_mixing_error(hass, {}, circuit, [other]) == {
            "mixing_target_entity": "mixing_entity_twice"
        }
    other = {"flow_entity": MIXED}
    assert flow.circuit_mixing_error(hass, {}, circuit, [other]) == {
        "flow_entity": "mixing_entity_twice"
    }
    rooms = {"zones": [TARGET]}
    assert flow.circuit_mixing_error(hass, {}, circuit, [rooms]) == {
        "mixing_target_entity": "mixing_entity_twice"
    }
    own = circuit | {"zones": [MIXED]}
    assert flow.circuit_mixing_error(hass, {}, own, []) == {"flow_entity": "mixing_entity_twice"}
    signals = {"signals": {"return": TARGET}}
    assert flow.circuit_mixing_error(hass, signals, circuit, []) == {
        "mixing_target_entity": "mixing_entity_twice"
    }
    assert flow.circuit_mixing_error(hass, {}, {"control": "separate"}, []) == {}
    missing = circuit | {"mixing_target_entity": "number.gone"}
    assert flow.circuit_mixing_error(hass, {}, missing, []) == {
        "mixing_target_entity": "mixing_target_cannot_take"
    }


def test_the_screeds_limits_are_named_in_home_assistant_s_unit() -> None:
    texts = flow.hot_floor_placeholders("°F")
    assert texts["screed_max"] == "131 °F"
    assert texts["asphalt_max"] == "113 °F"
    assert flow.hot_floor_placeholders("°C")["asphalt_max"] == "45 °C"


def test_a_mixing_circuits_slope_left_empty_comes_from_its_rooms() -> None:
    """I28.1 (the owner, 2026-12-10): the main curve's rule — 0.5 where every room is underfloor,
    else 1.2 (radiators, convectors, a mix, or no room yet); a slope given stays."""
    floor = {"zones": ["climate.a", "climate.b"], "underfloor": ["climate.a", "climate.b"]}
    mixed = {"zones": ["climate.a", "climate.b"], "underfloor": ["climate.a"]}
    convectors = {"zones": ["climate.a"], "convectors": ["climate.a"]}
    assert flow.mixing_slope_default(floor) == 0.5
    assert flow.mixing_slope_default(mixed) == 1.2
    assert flow.mixing_slope_default(convectors) == 1.2
    assert flow.mixing_slope_default({}) == 1.2
    assert flow.mixing_slope_default({"zones": "climate.a", "underfloor": "climate.a"}) == 0.5
    answer = {"control": "mixing_valve", "max_flow": 40}
    # The slope is stored by ``with_own_slopes``, over the rooms the circuit feeds.
    assert "mixing_slope" not in flow.circuit_from_input(answer | floor, "floor")
    stored = flow.with_own_slopes(flow.circuit_from_input(answer, "floor") | floor, floor["zones"])
    assert stored["mixing_slope"] == 0.5
    mixed_in = flow.with_own_slopes(
        flow.circuit_from_input(answer, "floor") | mixed, mixed["zones"]
    )
    assert mixed_in["mixing_slope"] == 1.2
    given = flow.circuit_from_input(answer | {"mixing_slope": 0.8}, "floor") | floor
    assert flow.with_own_slopes(given, floor["zones"])["mixing_slope"] == 0.8  # stays
    fixed = flow.circuit_from_input(
        answer | {"mixing_target": "fixed", "mixing_temperature": 30}, "floor"
    )
    assert "mixing_slope" not in flow.with_own_slopes(fixed | floor, floor["zones"])


# --- I30: every circuit has a supply and a return (the owner, 2026-12-11) ---------------------

RETURN = "sensor.floor_return"


def _return_sensor(hass: HomeAssistant) -> None:
    hass.states.async_set(
        RETURN, "26.0", {"unit_of_measurement": "°C", "device_class": "temperature"}
    )


@pytest.mark.parametrize(
    "control", ["unmixed_shared", "mixing_valve", "passive_fixed", "through_boiler", "separate"]
)
async def test_every_circuit_asks_its_flow_and_return(
    hass: HomeAssistant, entities: dict[str, str], control: str
) -> None:
    """At the simple level too, every circuit asks its own flow and return sensors (the owner,
    2026-12-11: whoever has them can add them) — one fed straight from the boiler too, whose water
    behind a buffer or a separator is not the boiler's."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert {"flow_entity", "return_entity"} <= shown(result)  # straight from the boiler
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert {"flow_entity", "return_entity"} <= flow.circuit_fields(
        entry.options, {"control": control}
    )


async def test_a_circuit_s_return_is_saved_and_read(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    _devices(hass)
    _return_sensor(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    answer = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET, "return_entity": RETURN}
    result = await fill(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    [circuit] = circuits_of(hass, entry_id)
    assert circuit["return_entity"] == RETURN
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    config = EntryConfig.from_options(dict(entry.options))
    assert config.circuit_return_entities == {circuit["id"]: RETURN}
    # Control never reads it: not among the entities the plugin follows.
    assert RETURN not in config.watched_entities


@pytest.mark.parametrize(
    ("picked", "error"),
    [
        (MIXED, "circuit_return_is_flow"),  # the circuit's own flow sensor
        ("boiler_flow", "circuit_return_is_boiler"),  # the boiler's own flow
        (TARGET, "entity_not_suitable"),  # no temperature sensor: the form's filter refuses it
        ("living", "entity_not_suitable"),  # a room: no sensor at all
    ],
)
async def test_a_circuit_s_return_mixed_up_is_refused(
    hass: HomeAssistant, entities: dict[str, str], picked: str, error: str
) -> None:
    """Wrong or mixed up: refused by name, nothing saved."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    named = {
        "boiler_flow": entities["flow"],
        "boiler_return": entities["return"],
        "living": entities["living"],
    }
    answer = BASE | {
        "flow_entity": MIXED,
        "mixing_target_entity": TARGET,
        "return_entity": named.get(picked, picked),
    }
    result = await fill(hass, result, answer)
    assert result["errors"] == {"return_entity": error}
    assert circuits_of(hass, entry_id) == [] or all(
        "return_entity" not in c for c in circuits_of(hass, entry_id)
    )


def test_the_boiler_s_flow_as_a_circuit_s_own_is_refused(hass: HomeAssistant) -> None:
    """Left empty, a straight circuit's flow is the boiler's: the boiler's own signal picked as
    the circuit's is refused, on any circuit but a mixing valve the plugin runs (its own check)."""
    boiler = {"signals": {"flow": "sensor.boiler_flow"}}
    for control in ("unmixed_shared", "passive_fixed"):
        circuit = {"control": control, "flow_entity": "sensor.boiler_flow"}
        assert flow.circuit_return_error(hass, boiler, circuit, []) == {
            "flow_entity": "circuit_flow_is_boiler"
        }
    own = {"control": "unmixed_shared", "flow_entity": "sensor.after_buffer"}
    assert flow.circuit_return_error(hass, boiler, own, []) == {}


def test_another_circuit_s_sensor_as_a_return_is_refused(hass: HomeAssistant) -> None:
    """Another circuit's flow or return, or this circuit's valve: one entity in two roles."""
    circuit = {"control": "passive_fixed", "flow_entity": MIXED, "return_entity": "sensor.x"}
    other = {"control": "mixing_valve", "flow_entity": "sensor.y", "return_entity": "sensor.x"}
    assert flow.circuit_return_error(hass, {}, circuit, [other]) == {
        "return_entity": "circuit_return_twice"
    }
    valve = {**circuit, "return_entity": VALVE, "mixing_valve_entity": VALVE}
    assert flow.circuit_return_error(hass, {}, valve, []) == {
        "return_entity": "circuit_return_twice"
    }
    assert flow.circuit_return_error(hass, {}, {**circuit, "return_entity": None}, []) == {}
    # Another circuit stored in a shape the form does not read is passed over, not a crash.
    assert flow.circuit_return_error(hass, {}, circuit, ["circuit_9", None]) == {}
    # The boiler's own return, wherever it is mapped: a straight circuit's, never this one's.
    boiler = {"signals": {"return": "sensor.boiler_return", "flow": "sensor.boiler_flow"}}
    back = {**circuit, "return_entity": "sensor.boiler_return"}
    assert flow.circuit_return_error(hass, boiler, back, []) == {
        "return_entity": "circuit_return_is_boiler"
    }


# --- W32, step 5a: the excess, how much warmer the boiler's water is than the circuit's ---------

EXCESS = "water_excess"
READY = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}


def field(result: dict[str, Any], key: str) -> dict[str, Any]:
    """A number field's own bounds, step and unit, as the form shows them."""
    for marker, selector in result["data_schema"].schema.items():
        if str(marker) == key:
            return {
                k: selector.config.get(k) for k in ("min", "max", "step", "unit_of_measurement")
            }
    raise KeyError(key)


def read_excess(hass: HomeAssistant, entry_id: str) -> float | None:
    """The first circuit's excess, as the options are read."""
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    return EntryConfig.from_options(dict(entry.options)).installation.circuits[0].water_excess


async def saved(hass: HomeAssistant, entry_id: str, answer: dict[str, Any]) -> None:
    result = await fill(hass, await open_circuit(hass, entry_id), answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_the_excess_is_offered_behind_a_mixing_valve_with_5_k(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """At the simple level too, once the circuit's type is the valve the plugin runs."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert EXCESS not in shown(result)
    result = await options_step(hass, result, {"control": "mixing_valve"})
    assert default(result, EXCESS) == 5
    found = field(result, EXCESS)
    assert (found["min"], found["max"], found["step"]) == (0, 20, 0.5)


@pytest.mark.parametrize("control", ["unmixed_shared", "through_boiler"])
def test_a_circuit_without_a_mixer_offers_no_excess(control: str) -> None:
    """W32 (steps 7 to 9): the kinds that have the field are listed in one place
    (``core.mixing.EXCESS_FIRST_K``); a circuit fed straight, or one the boiler mixes, has none."""
    assert EXCESS not in flow.circuit_fields({}, {"control": control})
    assert EXCESS in flow.circuit_fields({}, {"control": "mixing_valve"})


def test_a_fixed_valve_offers_the_excess_with_10_k_as_its_first_value() -> None:
    """Offered once the circuit has water of its own: nothing is added to the main curve."""
    valve = {"control": "passive_fixed"}
    assert EXCESS not in flow.circuit_fields({}, valve)
    assert EXCESS not in flow.circuit_fields({}, valve | {"water_choice": "main_curve"})
    assert EXCESS in flow.circuit_fields({}, valve | {"water_choice": "own_curve"})
    assert flow.excess_first(valve) is None  # no water of its own: nothing is added
    assert flow.excess_first(valve | {"water_choice": "main_curve"}) is None
    assert flow.excess_first(valve | {"water_choice": "own_curve"}) == 10.0
    assert flow.excess_first(valve | {"water_choice": "fixed"}) == 10.0
    assert flow.excess_first({"control": "mixing_valve"}) == 5.0


@pytest.mark.parametrize("answer", [{}, {"has_mixer": "no"}, {"has_mixer": "maybe"}])
def test_other_automation_offers_the_excess_only_once_it_has_a_mixer(
    answer: dict[str, Any],
) -> None:
    """R3 of the plan: behind a mixer another controller runs "yes, once the user says that it has
    a mixer" — before, or with "no", nothing is added, so the form has no such field. (The form's
    own question is a later task; until it asks, the field is not offered for this kind.)"""
    assert EXCESS not in flow.circuit_fields({}, {"control": "separate", **answer})


@pytest.mark.parametrize("excess", [0, 0.5, 5, 12.5, 20])
async def test_the_excess_is_saved_read_and_shown_again(
    hass: HomeAssistant, entities: dict[str, str], excess: float
) -> None:
    """0 too: a value of its own, never taken for an empty field."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY | {EXCESS: excess})
    assert circuits_of(hass, entry_id)[0][EXCESS] == excess
    assert read_excess(hass, entry_id) == excess
    result = await open_circuit(hass, entry_id)
    assert default(result, EXCESS) == excess


async def test_an_excess_left_out_is_5_k(hass: HomeAssistant, entities: dict[str, str]) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY)
    assert read_excess(hass, entry_id) in (None, 5.0)  # nothing stored is 5 K to control
    assert default(await open_circuit(hass, entry_id), EXCESS) == 5


async def test_nan_answered_in_the_form_never_becomes_the_excess(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Home Assistant's number box takes NaN, which is neither below its lowest nor above its
    highest: refused by the form, or read as 5 K — never used."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY)
    with contextlib.suppress(InvalidData):
        await fill(hass, await open_circuit(hass, entry_id), READY | {EXCESS: "nan"})
    await hass.async_block_till_done()
    assert read_excess(hass, entry_id) in (None, 5.0)


@pytest.mark.parametrize("wrong", [-0.5, 20.5, 500, "warm", [5]])
async def test_an_excess_out_of_its_bounds_or_no_number_is_refused(
    hass: HomeAssistant, entities: dict[str, str], wrong: Any
) -> None:
    """By the form itself or by its own check; nothing is saved either way."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    before = dict(hass.config_entries.async_get_entry(entry_id).options)
    result = await open_circuit(hass, entry_id)
    try:
        result = await fill(hass, result, READY | {EXCESS: wrong})
        refused = set(result.get("errors") or {})
    except InvalidData as err:
        refused = {str(key) for key in err.schema_errors}
    assert refused == {EXCESS}
    await hass.async_block_till_done()
    assert dict(hass.config_entries.async_get_entry(entry_id).options) == before


async def test_the_excess_is_a_difference_in_fahrenheit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """5 K is 9 °F, not 41; saved as shown it stays 5 K, and 18 °F are 10 K."""
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY | {EXCESS: 5})
    hass.config.units = US_CUSTOMARY_SYSTEM
    result = await open_circuit(hass, entry_id)
    assert default(result, EXCESS) == 9
    assert field(result, EXCESS) == {"min": 0, "max": 36, "step": 1, "unit_of_measurement": "°F"}
    answer = READY | {"max_flow": 104, EXCESS: 9}
    result = await options_step(hass, result, answer)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert read_excess(hass, entry_id) == 5
    result = await options_step(hass, await open_circuit(hass, entry_id), answer | {EXCESS: 18})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert read_excess(hass, entry_id) == pytest.approx(10.0)


def test_each_circuit_stores_its_own_excess() -> None:
    fields = {"control", "max_flow", EXCESS}
    answer = {"control": "mixing_valve", "max_flow": 40}
    first = flow.circuit_from_input(answer | {EXCESS: 0}, "circuit_1", {}, fields)
    second = flow.circuit_from_input(answer | {EXCESS: 12.5}, "circuit_2", {}, fields)
    assert (first[EXCESS], second[EXCESS]) == (0, 12.5)


async def _on_the_page(hass: HomeAssistant, client: Any, change: Any) -> dict[str, Any]:
    """The circuit's form as the page's settings show it, the excess changed, sent to be saved."""
    form = item_of(await read(client, language="en"), "circuit_1")["forms"][0]
    assert EXCESS in {shown_field["name"] for shown_field in form["fields"]}
    edit = {"circuit_1": {"circuit": answers(form, **{EXCESS: change})}}
    result = await save(client, language="en", sections=edit)
    await hass.async_block_till_done()
    return result


async def test_the_excess_is_saved_from_the_pages_settings(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY)
    client = await settings_client(hass, hass_ws_client)
    assert await _on_the_page(hass, client, 12.5) == {"saved": True}
    assert read_excess(hass, entry_id) == 12.5
    assert await _on_the_page(hass, client, 0) == {"saved": True}
    assert read_excess(hass, entry_id) == 0


@pytest.mark.parametrize("wrong", [-1, 25, "warm", [5], {"k": 5}])
async def test_a_wrong_excess_from_the_page_is_refused_at_its_field(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str], wrong: Any
) -> None:
    _devices(hass)
    entry_id = await create_entry(hass, entities, "simple")
    await saved(hass, entry_id, READY | {EXCESS: 8})
    client = await settings_client(hass, hass_ws_client)
    result = await _on_the_page(hass, client, wrong)
    assert result["saved"] is False
    assert (result["stop"]["kind"], result["stop"]["item"]) == ("errors", "circuit_1")
    assert set(result["stop"]["form"]["errors"]) == {EXCESS}
    assert read_excess(hass, entry_id) == 8


# --- a floor behind the valve that keeps a steep curve is told of once (the owner, 2026-12-30) -

STEEP = "floor_slope_kept"


def _floor_circuit(entities: dict[str, str], **more: Any) -> dict[str, Any]:
    """The second circuit's answers: a valve the plugin runs, its only room — the bedroom —
    marked underfloor, its own safety limiter confirmed (else a step of its own follows)."""
    room = entities["bedroom"]
    answer = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}
    return answer | {"zones": [room], "underfloor": [room], "floor_limiter": True} | more


def _radiator_circuit(entities: dict[str, str], slope: Any = 1.2, **more: Any) -> dict[str, Any]:
    """As it stood stored before: the same room on radiators, the curve with ``slope``."""
    stored = _floor_circuit(entities, **more)
    stored.pop("underfloor")
    stored.pop("floor_limiter")
    if slope is not None:
        stored["mixing_slope"] = slope
    return stored


async def _open_second(
    hass: HomeAssistant, entities: dict[str, str], stored: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """The second circuit's form of a house whose first circuit is a straight one."""
    _devices(hass)
    entry_id = await water.entry_with(hass, water.house(entities, water.STRAIGHT, stored))
    return entry_id, await water.open_circuit(hass, entry_id, 2)


@pytest.mark.parametrize(
    ("slope", "told"), [(1.2, "1.2"), (0.65, "0.65"), (0.6, None), (0.5, None), (0.3, None)]
)
async def test_a_circuit_that_became_a_floor_keeps_its_slope_and_is_told_above_0_6(
    hass: HomeAssistant, entities: dict[str, str], slope: float, told: str | None
) -> None:
    """The warning names the slope on the field of the marked rooms; it is no refusal — the same
    answers go in — and the slope stored is never changed by it. At 0.6 or below: not given."""
    entry_id, result = await _open_second(hass, entities, _radiator_circuit(entities, slope))
    before = water.options_of(hass, entry_id)
    answers = _floor_circuit(entities)
    result = await water.walk(hass, result, answers)
    if told is not None:
        assert result["errors"] == {"underfloor": STEEP}
        assert result["description_placeholders"]["kept_slope"] == told
        assert water.options_of(hass, entry_id) == before  # nothing is saved by the warning
        result = await water.answer(hass, result, answers)
    await water.saved(hass, result)
    saved = water.circuit_of(hass, entry_id, 2)
    assert saved["mixing_slope"] == slope
    # Kept with the slope it was told for; no steep floor, nothing to keep.
    assert saved.get("floor_slope_confirmed") == (slope if told else None)


async def test_a_fixed_water_changed_back_to_the_curve_on_a_floor_is_told_of_its_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    fixed = {"mixing_target": "fixed", "mixing_temperature": 32}
    stored = _floor_circuit(entities, **fixed) | {"mixing_slope": 1.2}
    entry_id, result = await _open_second(hass, entities, stored)
    answers = _floor_circuit(entities, **fixed)
    await water.saved(hass, await water.walk(hass, result, answers))  # fixed: no word of it
    result = await water.open_circuit(hass, entry_id, 2)
    answers = _floor_circuit(entities, mixing_target="curve")
    result = await water.walk(hass, result, answers)
    assert result["errors"] == {"underfloor": STEEP}
    assert result["description_placeholders"]["kept_slope"] == "1.2"
    await water.saved(hass, await water.answer(hass, result, answers))
    assert water.circuit_of(hass, entry_id, 2)["mixing_slope"] == 1.2


_ABSENT = object()


@pytest.mark.parametrize(
    "confirmed",
    [_ABSENT, 1.2, 0.9, "1.2", float("nan"), None, [1.2]],
    ids=["no key", "this slope", "another slope", "text", "nan", "none", "list"],
)
async def test_a_floor_that_was_one_before_is_told_once_unless_it_was_confirmed(
    hass: HomeAssistant, entities: dict[str, str], confirmed: Any
) -> None:
    """A steep floor stored without its confirmation is told once at its next save and stored with
    it; the save after that, with an unrelated change, says nothing. A confirmation of another
    slope, or of a wrong type, counts as none: told once, no crash, the right number stored."""
    stored = _floor_circuit(entities) | {"mixing_slope": 1.2}
    if confirmed is not _ABSENT:
        stored |= {"floor_slope_confirmed": confirmed}
    entry_id, result = await _open_second(hass, entities, stored)
    if confirmed != 1.2:
        result = await water.walk(hass, result, _floor_circuit(entities, max_flow=42))
        assert result["errors"] == {"underfloor": STEEP}
        assert result["description_placeholders"]["kept_slope"] == "1.2"
        result = await water.answer(hass, result, _floor_circuit(entities, max_flow=42))
        await water.saved(hass, result)
        result = await water.open_circuit(hass, entry_id, 2)
    await water.saved(hass, await water.walk(hass, result, _floor_circuit(entities, max_flow=43)))
    saved = water.circuit_of(hass, entry_id, 2)
    assert (saved["max_flow"], saved["mixing_slope"]) == (43, 1.2)
    assert saved["floor_slope_confirmed"] == 1.2  # a number, whatever stood before


async def test_a_floor_slope_changed_on_the_page_is_told_again_with_the_new_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    stored = _floor_circuit(entities) | {"mixing_slope": 0.9, "floor_slope_confirmed": 1.2}
    entry_id, result = await _open_second(hass, entities, stored)
    result = await water.walk(hass, result, _floor_circuit(entities))
    assert result["errors"] == {"underfloor": STEEP}
    assert result["description_placeholders"]["kept_slope"] == "0.9"
    await water.saved(hass, await water.answer(hass, result, _floor_circuit(entities)))
    saved = water.circuit_of(hass, entry_id, 2)
    assert (saved["mixing_slope"], saved["floor_slope_confirmed"]) == (0.9, 0.9)


@pytest.mark.parametrize(
    ("slope", "floor"), [(0.6, True), (0.5, True), (1.2, False)], ids=["0.6", "0.5", "radiators"]
)
async def test_no_confirmation_is_left_where_there_is_no_steep_floor(
    hass: HomeAssistant, entities: dict[str, str], slope: float, floor: bool
) -> None:
    """A slope of 0.6 or below, or a circuit that is no floor's any more: the save leaves no
    ``floor_slope_confirmed`` behind, the slope as it was."""
    stored = _floor_circuit(entities) | {"mixing_slope": slope, "floor_slope_confirmed": 1.2}
    entry_id, result = await _open_second(hass, entities, stored)
    answers = _floor_circuit(entities)
    if not floor:
        answers |= {"underfloor": []}  # the mark taken away
    await water.saved(hass, await water.walk(hass, result, answers))
    saved = water.circuit_of(hass, entry_id, 2)
    assert "floor_slope_confirmed" not in saved
    assert saved["mixing_slope"] == slope


async def test_a_circuit_with_only_some_rooms_underfloor_is_not_told_of_the_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The only circuit feeds every room: one marked, the other not — not a floor's circuit."""
    _devices(hass)
    stored = _radiator_circuit(entities) | {"zones": []}
    entry_id = await water.entry_with(hass, water.house(entities, stored))
    result = await water.open_circuit(hass, entry_id)
    answers = _floor_circuit(entities)  # the bedroom alone marked; the living room is not
    await water.saved(hass, await water.walk(hass, result, answers))
    assert water.circuit_of(hass, entry_id)["mixing_slope"] == 1.2


@pytest.mark.parametrize(
    ("slope", "refused"),
    [
        (None, False),  # missing: filled at the save, 0.5 for a floor that lists its rooms
        ("1.2", False),  # text: no number, so no word of it; the save goes
        (float("nan"), True),
        (True, True),
        ([1.2], True),
        ({"k": 1.2}, True),
    ],
    ids=["missing", "text", "nan", "bool", "list", "dict"],
)
async def test_a_slope_that_is_missing_or_no_number_is_never_told_of_and_nothing_crashes(
    hass: HomeAssistant, entities: dict[str, str], slope: Any, refused: bool
) -> None:
    """No number, never the warning: the save goes, or the check of the stored circuit refuses it
    by name (``invalid_circuit``), nothing written. No confirmation is left behind."""
    stored = _radiator_circuit(entities, slope)
    entry_id, result = await _open_second(hass, entities, stored)
    before = water.options_of(hass, entry_id)
    result = await water.walk(hass, result, _floor_circuit(entities))
    if refused:
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_circuit"}  # not the warning, not a crash
        assert water.options_of(hass, entry_id) == before
        return
    await water.saved(hass, result)
    saved = water.circuit_of(hass, entry_id, 2)
    assert "floor_slope_confirmed" not in saved
    if slope is None:
        assert saved["mixing_slope"] == 0.5


@pytest.mark.parametrize(("marked", "slope"), [(2, 0.5), (1, 1.2)], ids=["every room", "one"])
async def test_the_only_circuit_starts_its_curve_from_every_room_of_the_house(
    hass: HomeAssistant, entities: dict[str, str], marked: int, slope: float
) -> None:
    """It lists no rooms, every room is on it: its curve starts from underfloor heating's 0.5
    where every room is marked underfloor — no warning then, the slope is the floor's — else 1.2."""
    _devices(hass)
    entry_id = await water.entry_with(hass, water.house(entities, {"control": "unmixed_shared"}))
    result = await water.open_circuit(hass, entry_id)
    rooms = [entities["living"], entities["bedroom"]][:marked]
    answers = _floor_circuit(entities) | {"underfloor": rooms}
    await water.saved(hass, await water.walk(hass, result, answers))
    saved = water.circuit_of(hass, entry_id)
    assert saved["mixing_slope"] == slope
    assert "floor_slope_confirmed" not in saved


async def test_the_only_circuit_that_stored_1_2_on_radiators_is_told_when_every_room_is_a_floor(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A slope already stored is never changed: the rooms marked underfloor afterwards are told
    of the steep curve, once; the slope stays and is kept confirmed."""
    _devices(hass)
    stored = _radiator_circuit(entities) | {"zones": []}
    entry_id = await water.entry_with(hass, water.house(entities, stored))
    result = await water.open_circuit(hass, entry_id)
    answers = _floor_circuit(entities) | {"underfloor": [entities["living"], entities["bedroom"]]}
    result = await water.walk(hass, result, answers)
    assert result["errors"] == {"underfloor": STEEP}
    assert result["description_placeholders"]["kept_slope"] == "1.2"
    await water.saved(hass, await water.answer(hass, result, answers))
    saved = water.circuit_of(hass, entry_id)
    assert (saved["mixing_slope"], saved["floor_slope_confirmed"]) == (1.2, 1.2)


async def test_the_first_circuit_left_with_the_floor_room_alone_is_told_of_its_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The only circuit, one room on radiators and one underfloor, slope 1.2: no word. A second
    circuit that takes the radiator room leaves the first the floor room alone — its next save
    tells the steep curve."""
    _devices(hass)
    living, bedroom = entities["living"], entities["bedroom"]
    stored = _radiator_circuit(entities) | {"zones": []}
    entry_id = await water.entry_with(hass, water.house(entities, stored))
    result = await water.open_circuit(hass, entry_id)
    mixed = _floor_circuit(entities) | {"underfloor": [living]}  # the bedroom on radiators
    await water.saved(hass, await water.walk(hass, result, mixed))
    assert "floor_slope_confirmed" not in water.circuit_of(hass, entry_id)
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await options_step(hass, menu, {"next_step_id": "add_circuit"})
    added = water.STRAIGHT | {"zones": [bedroom], "water_choice": "main_curve"}
    await water.saved(hass, await water.walk(hass, result, added))
    first = water.circuit_of(hass, entry_id)
    assert (first["zones"], first["mixing_slope"]) == ([living], 1.2)
    result = await water.open_circuit(hass, entry_id)
    answers = _floor_circuit(entities, zones=[living], underfloor=[living])
    result = await water.walk(hass, result, answers)
    assert result["errors"] == {"underfloor": STEEP}
    await water.saved(hass, await water.answer(hass, result, answers))
    assert water.circuit_of(hass, entry_id)["floor_slope_confirmed"] == 1.2


@pytest.mark.parametrize(
    ("by_devices", "whole", "slope"),
    [
        (["switch.living_loop"], [], 0.5),  # a device of a floor room alone
        (["switch.living_loop"], ["bedroom"], 0.5),  # beside a floor room picked whole
        (["switch.living_radiator"], ["bedroom"], 1.2),  # a device of a radiator room beside it
    ],
    ids=["device of a floor", "devices and a whole floor", "a radiator's device beside a floor"],
)
async def test_a_circuit_fed_by_single_devices_starts_its_curve_from_those_rooms(
    hass: HomeAssistant, entities: dict[str, str], by_devices: list, whole: list, slope: float
) -> None:
    """Single devices of a room: the room counts as fed, marked underfloor or not as the lists
    say; the slope is 0.5 only where every room fed is a floor, else 1.2."""
    _devices(hass)
    living = entities["living"]
    built_on(hass, living, "switch.living_radiator", "switch.living_loop")
    marked = [entities[name] for name in whole]
    if "switch.living_loop" in by_devices:
        marked.append(living)  # the room is marked by name: a floor loop
    stored = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET, "zones": []}
    options = water.house(entities, water.STRAIGHT | {"zones": []}, stored)
    entry_id = await water.entry_with(hass, options)
    result = await water.open_circuit(hass, entry_id, 2)
    answers = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET, "floor_limiter": True}
    answers |= {"zones": [entities[name] for name in whole], "devices": by_devices}
    answers |= {"underfloor": marked}
    await water.saved(hass, await water.walk(hass, result, answers))  # no warning: it starts so
    assert water.circuit_of(hass, entry_id, 2)["mixing_slope"] == slope


@pytest.mark.parametrize("kind", ["other automation", "straight", "valve"])
async def test_a_mix_of_floor_and_radiators_on_a_curve_of_1_2_is_told_to_other_automation_only(
    hass: HomeAssistant, entities: dict[str, str], kind: str
) -> None:
    """Run by other automation, the curve starts from the underfloor slope with any floor on the
    circuit: a floor and radiators together on 1.2 are told. A straight circuit or a valve takes
    its rooms' mix, so 1.2 is its own there: no word."""
    _devices(hass)
    both = [entities["living"], entities["bedroom"]]
    rooms = {"zones": both, "underfloor": both[:1]}
    if kind == "other automation":
        answers = water.OTHER | water.OWN | {"has_mixer": "yes", "max_flow": 45} | rooms
    elif kind == "straight":
        answers = water.STRAIGHT | water.OWN | {"floor_choice": "main_curve"} | rooms
    else:
        answers = _floor_circuit(entities) | rooms
    steep = {"mixing_slope": 1.2} if kind == "valve" else {"water_slope": 1.2}
    first = water.STRAIGHT | {"zones": []}
    options = water.house(
        entities, first, {k: v for k, v in answers.items() if k != "underfloor"} | steep
    )
    entry_id = await water.entry_with(hass, options)
    result = await water.walk(hass, await water.open_circuit(hass, entry_id, 2), answers)
    errors = result.get("errors") or {}
    if kind == "other automation":
        assert errors.get("underfloor") == STEEP, errors
        assert result["description_placeholders"]["kept_slope"] == "1.2"
    else:
        assert STEEP not in errors.values(), errors


async def test_an_underfloor_mark_taken_away_in_the_save_that_makes_the_valve_counts_no_more(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """From a straight circuit with a floor to a valve with the mark taken away: radiators, 1.2."""
    _devices(hass)
    room = entities["bedroom"]
    floor = water.STRAIGHT | {"zones": [room], "underfloor": [room], "max_flow": 45}
    entry_id = await water.entry_with(hass, water.house(entities, water.STRAIGHT, floor))
    result = await water.open_circuit(hass, entry_id, 2)
    answers = _floor_circuit(entities) | {"underfloor": []}
    await water.saved(hass, await water.walk(hass, result, answers))
    saved = water.circuit_of(hass, entry_id, 2)
    assert (saved["control"], saved["mixing_slope"]) == ("mixing_valve", 1.2)
    assert not saved.get("underfloor")


async def test_the_setup_wizard_takes_the_only_circuit_while_no_room_is_handed_over(
    hass: HomeAssistant, entities: dict[str, str], zones: Any
) -> None:
    """A first setup: VT hands its thermostats over only once the entry is set up, so the only
    circuit knows no room. Behind a valve it is taken with no error and no warning (the slope
    is stored by the first save that knows its rooms, below). The setup's later sections are
    not answered here, so the entry itself is not made."""
    _devices(hass)
    zones.withdraw()
    configure = hass.config_entries.flow.async_configure
    result = await start_setup(hass, "other_entity", "full")
    result = await configure(result["flow_id"], {"name": "Boiler", "level": "advanced"})
    for item, answer in (
        ("interface", {"topology": "virtual"}),
        ("heating", {"flame": entities["flame"], "flow": entities["flow"]}),
    ):
        result = await configure(result["flow_id"], {"next_step_id": item})
        result = await configure(result["flow_id"], answer)
        assert not result.get("errors"), result
    result = await configure(result["flow_id"], {"next_step_id": "circuit_1"})
    assert result["step_id"] == "circuit"
    answers = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}
    result = await configure(result["flow_id"], {"control": "mixing_valve"})
    assert "underfloor" not in shown(result) or not result["data_schema"].schema
    for _ in range(3):
        fields = shown(result)
        given = {k: v for k, v in answers.items() if k in fields}
        result = await configure(result["flow_id"], given)
        if result.get("errors") or result["type"] is not FlowResultType.FORM:
            break
    assert not result.get("errors"), result
    assert result["type"] is FlowResultType.MENU, result  # no word of a slope, no refusal


@pytest.mark.parametrize(("marked", "slope"), [(2, 0.5), (1, 1.2)], ids=["every room", "one"])
async def test_the_slope_is_stored_by_the_first_save_that_knows_the_rooms(
    hass: HomeAssistant, entities: dict[str, str], zones: Any, marked: int, slope: float
) -> None:
    """The only circuit behind a valve, saved while no room is handed over: no slope, no
    confirmation, no warning. Once VT hands its rooms over, the first save of its form stores it:
    0.5 where every room is marked underfloor, else 1.2 — and no word of a steep slope."""
    _devices(hass)
    stored = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}
    entry_id = await water.entry_with(hass, water.house(entities, stored | {"zones": []}))
    zones.withdraw()
    result = await water.open_circuit(hass, entry_id)
    await water.saved(hass, await water.walk(hass, result, stored))
    first = water.circuit_of(hass, entry_id)
    assert not {"mixing_slope", "floor_slope_confirmed"} & set(first)
    zones.hand_over()
    rooms = [entities["living"], entities["bedroom"]][:marked]
    answers = stored | {"underfloor": rooms, "floor_limiter": True}
    result = await water.open_circuit(hass, entry_id)
    await water.saved(hass, await water.walk(hass, result, answers))
    second = water.circuit_of(hass, entry_id)
    assert second["mixing_slope"] == slope
    assert "floor_slope_confirmed" not in second


async def test_the_only_circuit_that_started_at_0_5_keeps_it_when_a_radiator_room_comes(
    hass: HomeAssistant, entities: dict[str, str], zones: Any
) -> None:
    """A slope stored is never changed: VT hands a third room over later, on radiators, and the
    form saved again keeps 0.5 — and tells nothing, the circuit being a mix now."""
    _devices(hass)
    stored = BASE | {"flow_entity": MIXED, "mixing_target_entity": TARGET}
    entry_id = await water.entry_with(hass, water.house(entities, stored | {"zones": []}))
    both = [entities["living"], entities["bedroom"]]
    answers = stored | {"underfloor": both, "floor_limiter": True}
    result = await water.open_circuit(hass, entry_id)
    await water.saved(hass, await water.walk(hass, result, answers))
    assert water.circuit_of(hass, entry_id)["mixing_slope"] == 0.5
    zones.add("kitchen")
    result = await water.open_circuit(hass, entry_id)
    await water.saved(hass, await water.walk(hass, result, answers))
    assert water.circuit_of(hass, entry_id)["mixing_slope"] == 0.5


@pytest.mark.parametrize(
    ("circuit", "default"),
    [
        ({"underfloor": ["a"]}, None),  # the only circuit: its rooms are not named
        ({"underfloor": ["a"], "devices": {"a": ["switch.x"]}, "zones": ["a"]}, 0.5),  # devices
        (
            {"underfloor": ["a"], "devices": {"a": ["switch.x"]}, "zones": ["a", "b"]},
            1.2,  # single devices of a floor room, and a radiator room
        ),
        ({}, 1.2),  # the only circuit, no floor marked
        ({"zones": ["a", "b"], "underfloor": ["a", "b"]}, 0.5),  # lists its rooms, all floor
        ({"zones": ["a", "b"], "underfloor": ["a"]}, 1.2),  # floor and radiators
        ({"zones": ["a"], "convectors": ["a"]}, 1.2),
    ],
    ids=[
        "only circuit, floor",
        "single devices, floor",
        "single devices, mix",
        "only circuit",
        "all floor",
        "mix",
        "convectors",
    ],
)
def test_the_slope_told_as_the_default_is_the_rooms_where_the_circuit_lists_them(
    circuit: dict[str, Any], default: float | None
) -> None:
    """For the assistants' settings tool: a circuit that lists its rooms — one fed by single
    devices lists theirs too — gets its rooms' slope; only the only circuit (no rooms listed)
    with a floor marked has none, and so no "differs": whether radiators share the curve is not
    known."""
    setting = next(s for s in flow.SETTINGS if s.field == "circuits.mixing_slope")
    assert setting.default_for({"id": "c", "control": "mixing_valve"} | circuit) == default
    assert setting.default_for("not a circuit") is None  # options of another shape: no crash


def test_with_no_room_known_a_valve_gets_no_slope_and_one_stored_stays() -> None:
    """``with_own_slopes`` with nothing fed: no slope for a valve on its curve — control and the
    page run it on 1.2 meanwhile —; one stored is kept; a fixed water has none."""
    valve = {"control": "mixing_valve", "max_flow": 40}
    assert "mixing_slope" not in flow.with_own_slopes(valve, [])
    assert flow.with_own_slopes(valve | {"mixing_slope": 1.2}, [])["mixing_slope"] == 1.2
    assert flow.with_own_slopes(valve | {"mixing_slope": 0.5}, ["climate.a"])["mixing_slope"] == 0.5
    fixed = valve | {"mixing_target": "fixed", "mixing_temperature": 30}
    assert "mixing_slope" not in flow.with_own_slopes(fixed, ["climate.a"])
    assert flow.with_own_slopes(valve, ["climate.a"])["mixing_slope"] == 1.2
    assert flow.with_own_slopes(valve | {"underfloor": ["climate.a"]}, ["climate.a"]) | {} == (
        valve | {"underfloor": ["climate.a"], "mixing_slope": 0.5}
    )


async def test_a_valve_changed_to_another_type_and_back_keeps_its_stored_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    stored = _radiator_circuit(entities, 0.8)
    entry_id, result = await _open_second(hass, entities, stored)
    other = water.FIXED_VALVE | {"zones": [entities["bedroom"]]}
    await water.saved(hass, await water.walk(hass, result, other))
    assert water.circuit_of(hass, entry_id, 2)["control"] == "passive_fixed"
    result = await water.open_circuit(hass, entry_id, 2)
    await water.saved(hass, await water.walk(hass, result, _radiator_circuit(entities, 0.8)))
    back = water.circuit_of(hass, entry_id, 2)
    assert (back["control"], back["mixing_slope"]) == ("mixing_valve", 0.8)
