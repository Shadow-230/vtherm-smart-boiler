"""W32, step 10 (R6.3), the circuit's form: a circuit "Mixed through the boiler" — what is asked by
connection, what an answer in part, wrong or mixed up gets, and what a changed connection keeps.
Written from the plan (R6.3, "What stays refused", "After the approval") and the interface sheet,
not from the code: a wrong answer is refused on its own field and never stored."""

# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from custom_components.vtherm_smart_boiler import config_flow as flow

from .test_config_flow import (  # the entities fixture comes with them
    entities,  # noqa: F401
    options_step,
)
from .test_config_flow_water import (
    answer,
    circuit_of,
    default,
    entry_with,
    field,
    open_circuit,
    options_of,
    peek,
    saved,
    shown,
    walk,
)
from .test_config_flow_water import house as gateway_house

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ESPHOME, EMS_ESP = "esphome", "ems_esp"
BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
WATER2, SWITCH2 = "number.ch2_flow", "switch.ch2"
PRESENT, ACTIVE, SHOWN = "binary_sensor.ch2_present", "binary_sensor.ch2_active", "sensor.ch2_shown"
BOILER_FLOW, BOILER_CH = "number.boiler_flow", "switch.ch_enable"

ESPHOME_FIELDS = {
    "water_choice",
    "second_setpoint",
    "second_switch",
    "second_present",
    "second_active",
    "second_read_back",
}
EMS_ESP_FIELDS = {"water_choice", "second_setpoint", "second_switch", "second_pump_with_setpoint"}
QUESTIONS = ESPHOME_FIELDS | EMS_ESP_FIELDS | {"boiler_controls_circuit", "water_excess"}

CONTROL: dict[str, dict[str, Any]] = {
    ESPHOME: {
        "write_path": "entity",
        "setpoint_entity": BOILER_FLOW,
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
        "confirmed_entity": BOILER_FLOW,
        "topology": "virtual",
        "ch_entity": BOILER_CH,
        "ch_write_type": "held",
        "esphome_safe_start": True,
    },
    EMS_ESP: {
        "write_path": "entity",
        "setpoint_entity": BOILER_FLOW,
        "write_type": "expiring",
        "hand_back": "timeout",
        "confirmed_entity": BOILER_FLOW,
        "topology": "virtual",
    },
}
KEPT_CONTROL = ("curve", "vt_boiler_helper")

# The form's answers in full, by connection; the floor's room is the bedroom.
ANSWERS: dict[str, dict[str, Any]] = {
    ESPHOME: {
        "control": "through_boiler",
        "max_flow": 40,
        "water_choice": "fixed",
        "water_temperature": 32,
        "second_setpoint": WATER2,
        "second_switch": SWITCH2,
        "second_present": PRESENT,
        "second_active": ACTIVE,
    },
    EMS_ESP: {
        "control": "through_boiler",
        "max_flow": 40,
        "boiler_controls_circuit": "no",
        "water_choice": "fixed",
        "water_temperature": 32,
        "second_setpoint": WATER2,
        "second_switch": SWITCH2,
        "second_pump_with_setpoint": "no",
        "water_excess": 5,
    },
}


def house(
    entities: dict[str, str], connection: str, *, floor: bool = True, **circuit: Any
) -> dict[str, Any]:
    """Radiators on circuit 1, and a circuit the boiler mixes with only its kind entered."""
    second = {"control": "through_boiler"} | circuit
    if floor:
        second["underfloor"] = [entities["bedroom"]]
    options = gateway_house(
        entities, {"control": "unmixed_shared", "unmixed_underfloor": "no"}, second
    )
    if connection in CONTROL:
        kept = {key: options["control"][key] for key in KEPT_CONTROL}
        options["control"] = copy.deepcopy(CONTROL[connection]) | kept
    options["boiler"] = {**options["boiler"], "connection": connection, "control_mode": "full"}
    return options


def rooms_of(entities: dict[str, str], floor: bool = True) -> dict[str, Any]:
    bedroom = [entities["bedroom"]]
    return {"zones": bedroom, "underfloor": bedroom if floor else []}


@pytest.fixture(autouse=True)
def _devices(hass: HomeAssistant) -> None:
    range_ = {"unit_of_measurement": "°C", "min": 5, "max": 80, "step": 1}
    for number in (WATER2, BOILER_FLOW, "number.other"):
        hass.states.async_set(number, "30", range_)
    for on_off in (SWITCH2, BOILER_CH, PRESENT, ACTIVE):
        hass.states.async_set(on_off, "on")
    hass.states.async_set(SHOWN, "30", {"unit_of_measurement": "°C", "device_class": "temperature"})


async def answered(
    hass: HomeAssistant,
    entities: dict[str, str],
    connection: str,
    *,
    floor: bool = True,
    leave: tuple[str, ...] = (),
    **changes: Any,
) -> tuple[str, dict[str, Any]]:
    """The circuit's form answered in full but for ``leave``, with ``changes``."""
    entry_id = await entry_with(hass, house(entities, connection, floor=floor))
    data = ANSWERS[connection] | rooms_of(entities, floor) | changes
    data = {key: value for key, value in data.items() if key not in leave}
    form = await open_circuit(hass, entry_id, 2)
    return entry_id, await walk(hass, form, data)


async def refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str, on: str, error: str, **kw: Any
) -> dict[str, Any]:
    """The answer is refused on its field with its own text, and nothing of it is stored."""
    entry_id, result = await answered(hass, entities, connection, **kw)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {on: error}
    assert set(circuit_of(hass, entry_id, 2)) == {"id", "control", "zones", "underfloor"} - (
        set() if kw.get("floor", True) else {"underfloor"}
    )
    return result


# --- what is asked, by connection ---


def test_over_esphome_the_circuit_s_entities_and_what_the_boiler_says_are_asked(
    entities: dict[str, str],
) -> None:
    form = peek(entities, house(entities, ESPHOME), 2)
    assert QUESTIONS & shown(form) == ESPHOME_FIELDS  # no excess: the boiler adds its own
    assert all(default(form, key) is None for key in ESPHOME_FIELDS)


def test_on_ems_esp_the_boiler_s_control_unit_is_asked_first(entities: dict[str, str]) -> None:
    form = peek(entities, house(entities, EMS_ESP), 2)
    assert QUESTIONS & shown(form) == {"boiler_controls_circuit"}
    assert default(form, "boiler_controls_circuit") is None  # never answered for the user


def test_on_ems_esp_a_control_unit_of_the_boiler_ends_the_questions(
    entities: dict[str, str],
) -> None:
    options = house(entities, EMS_ESP)
    form = peek(entities, options, 2, {"boiler_controls_circuit": "yes"})
    assert QUESTIONS & shown(form) == {"boiler_controls_circuit"}


def test_on_ems_esp_without_a_control_unit_the_module_is_asked(entities: dict[str, str]) -> None:
    options = house(entities, EMS_ESP)
    form = peek(entities, options, 2, {"boiler_controls_circuit": "no"})
    assert QUESTIONS & shown(form) == EMS_ESP_FIELDS | {"boiler_controls_circuit"}
    assert default(form, "second_pump_with_setpoint") == "yes"  # the cautious one
    form = peek(entities, options, 2, {"boiler_controls_circuit": "no", "water_choice": "fixed"})
    assert {"water_temperature", "water_excess"} <= shown(form)
    assert default(form, "water_excess") == 5


@pytest.mark.parametrize(
    "connection", ["opentherm_gw", "otgw_mqtt", "other_entity", "boiler_module", "read_only"]
)
def test_a_connection_that_cannot_set_the_circuit_asks_nothing_of_it(
    entities: dict[str, str], connection: str
) -> None:
    assert not QUESTIONS & shown(peek(entities, house(entities, connection), 2))


@BOTH
@pytest.mark.parametrize("kind", ["unmixed_shared", "passive_fixed", "separate", "mixing_valve"])
def test_a_circuit_of_another_kind_asks_nothing_of_it(
    entities: dict[str, str], connection: str, kind: str
) -> None:
    form = peek(entities, house(entities, connection), 2, {"control": kind})
    asked = QUESTIONS - {"water_choice", "water_excess"}  # those have questions of their own
    assert not asked & shown(form)


@BOTH
def test_monitoring_only_asks_nothing_of_it(entities: dict[str, str], connection: str) -> None:
    options = house(entities, connection)
    options["boiler"]["control_mode"] = "monitor"
    assert not QUESTIONS & shown(peek(entities, options, 2))


@BOTH
def test_a_floor_is_offered_no_main_curve_and_its_highest_water_is_suggested(
    entities: dict[str, str], connection: str
) -> None:
    """The main curve is the radiators'; 45 °C is mastic asphalt's limit, the lower of the two."""
    first = {"boiler_controls_circuit": "no"}

    def choices(form: dict[str, Any]) -> list[str]:
        for marker, selector in form["data_schema"].schema.items():
            if str(marker) == "water_choice":
                return [o if isinstance(o, str) else o["value"] for o in selector.config["options"]]
        raise KeyError("water_choice")

    with_floor = peek(entities, house(entities, connection), 2, first)
    assert set(choices(with_floor)) == {"own_curve", "fixed"}
    assert default(with_floor, "max_flow") == 45
    without = peek(entities, house(entities, connection, floor=False), 2, first)
    assert "main_curve" in choices(without)


# --- the answer in full ---


@BOTH
async def test_a_full_answer_is_stored_and_lets_control_run(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    entry_id, result = await answered(hass, entities, connection)
    for _ in range(2):  # a floor's own water is warned of once, and confirmed
        if result["type"] is FlowResultType.FORM:
            assert set(result["errors"].values()) <= {"floor_own_water"}
            result = await answer(hass, result, ANSWERS[connection] | rooms_of(entities))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    stored = circuit_of(hass, entry_id, 2)
    assert {k: stored[k] for k in ANSWERS[connection]} == ANSWERS[connection]
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert flow.options_blockers(entry.options) == []


# --- answers in part ---


@BOTH
@pytest.mark.parametrize("missing", ["second_setpoint", "second_switch"])
async def test_an_entity_left_empty_is_asked_for(
    hass: HomeAssistant, entities: dict[str, str], connection: str, missing: str
) -> None:
    await refused(hass, entities, connection, missing, "second_entity_needed", leave=(missing,))


@pytest.mark.parametrize("missing", ["second_present", "second_active"])
async def test_over_esphome_what_the_boiler_says_of_the_circuit_is_needed(
    hass: HomeAssistant, entities: dict[str, str], missing: str
) -> None:
    await refused(hass, entities, ESPHOME, missing, "second_entity_needed", leave=(missing,))


@BOTH
async def test_a_water_not_chosen_is_asked_for(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    await refused(
        hass, entities, connection, "water_choice", "second_water_missing", leave=("water_choice",)
    )


@BOTH
async def test_a_fixed_water_without_its_temperature_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    await refused(
        hass,
        entities,
        connection,
        "water_temperature",
        "water_temperature_missing",
        leave=("water_temperature",),
    )


@BOTH
async def test_a_floor_without_its_highest_water_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    await refused(
        hass, entities, connection, "max_flow", "max_flow_needed_for_second", leave=("max_flow",)
    )


# --- a floor VT does not mark ("Fix 10", point 8) ---

FLOOR = "unmixed_underfloor"


def test_whether_it_feeds_a_floor_is_asked_where_the_circuit_can_be_set(
    entities: dict[str, str],
) -> None:
    """Never answered for the user; on EMS-ESP once no control unit of the boiler runs it."""
    form = peek(entities, house(entities, ESPHOME, floor=False), 2)
    assert FLOOR in shown(form)
    assert default(form, FLOOR) is None
    options = house(entities, EMS_ESP, floor=False)
    assert FLOOR not in shown(peek(entities, options, 2))
    assert FLOOR not in shown(peek(entities, options, 2, {"boiler_controls_circuit": "yes"}))
    form = peek(entities, options, 2, {"boiler_controls_circuit": "no"})
    assert FLOOR in shown(form)
    assert default(form, FLOOR) is None


@BOTH
async def test_a_floor_not_said_is_asked_for_on_its_own_field(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    await refused(hass, entities, connection, FLOOR, "second_floor_answer_missing", floor=False)


@BOTH
async def test_said_to_feed_no_floor_it_may_have_the_main_curve_and_no_highest_water(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    entry_id, result = await answered(
        hass,
        entities,
        connection,
        floor=False,
        leave=("max_flow", "water_temperature"),
        water_choice="main_curve",
        **{FLOOR: "no"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    stored = circuit_of(hass, entry_id, 2)
    assert (stored[FLOOR], stored["water_choice"]) == ("no", "main_curve")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert flow.options_blockers(entry.options) == []


@BOTH
async def test_said_to_feed_a_floor_with_no_room_marked_needs_its_highest_water(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    await refused(
        hass,
        entities,
        connection,
        "max_flow",
        "max_flow_needed_for_second",
        floor=False,
        leave=("max_flow",),
        **{FLOOR: "yes"},
    )


@BOTH
async def test_said_to_feed_a_floor_with_no_room_marked_never_gets_the_main_curve(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    """The radiators' water, sent past the form or left from an earlier "no"."""
    try:
        entry_id, result = await answered(
            hass,
            entities,
            connection,
            floor=False,
            leave=("water_temperature",),
            water_choice="main_curve",
            **{FLOOR: "yes"},
        )
    except InvalidData:
        return
    assert result["type"] is FlowResultType.FORM
    assert "water_choice" in result["errors"]
    assert "water_choice" not in circuit_of(hass, entry_id, 2)


@BOTH
@pytest.mark.parametrize("wrong", ["maybe", "", True, 1, None, ["no"]])
async def test_an_answer_of_the_floor_that_is_neither_yes_nor_no_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str, wrong: Any
) -> None:
    with pytest.raises(InvalidData):
        await answered(hass, entities, connection, floor=False, **{FLOOR: wrong})


# --- wrong and mixed-up answers ---


@BOTH
@pytest.mark.parametrize(
    ("key", "entity"),
    [
        ("second_setpoint", "sensor.ch2_shown"),
        ("second_setpoint", "switch.ch2"),
        ("second_switch", "number.ch2_flow"),
        ("second_switch", "binary_sensor.ch2_active"),
        ("second_setpoint", "not an entity"),
        ("second_switch", 5),
    ],
)
async def test_an_entity_of_the_wrong_kind_never_reaches_control(
    hass: HomeAssistant, entities: dict[str, str], connection: str, key: str, entity: Any
) -> None:
    """The form offers the right kind alone; Home Assistant itself lets an answer sent past it
    through, so then the form refuses it, or control stays blocked for it."""
    try:
        entry_id, result = await answered(hass, entities, connection, **{key: entity})
    except InvalidData:
        return
    assert result["type"] is FlowResultType.FORM  # refused, or asked first as it blocks control
    if not result.get("errors"):
        assert result["step_id"] == "confirm_blocking"
    assert key not in circuit_of(hass, entry_id, 2)
    given = ANSWERS[connection] | rooms_of(entities) | {key: entity}
    options = house(entities, connection, **given)
    assert "second_circuit_entities" in flow.options_blockers(options)


@BOTH
@pytest.mark.parametrize("wrong", ["maybe", "", True, 1])
async def test_an_answer_that_is_none_of_the_answers_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str, wrong: Any
) -> None:
    key = "water_choice" if connection == ESPHOME else "boiler_controls_circuit"
    with pytest.raises(InvalidData):
        await answered(hass, entities, connection, **{key: wrong})


@BOTH
@pytest.mark.parametrize("wrong", [float("nan"), "warm", -5, 500])
async def test_a_water_out_of_its_bounds_or_no_number_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str, wrong: Any
) -> None:
    try:
        entry_id, result = await answered(hass, entities, connection, water_temperature=wrong)
    except InvalidData:
        return
    assert result["type"] is FlowResultType.FORM
    assert "water_temperature" in result["errors"]
    assert "water_temperature" not in circuit_of(hass, entry_id, 2)


@pytest.mark.parametrize(
    ("connection", "on", "entity", "error"),
    [
        # Circuit 1's own setpoint, which it reads back too.
        (ESPHOME, "second_setpoint", BOILER_FLOW, "read_back_in_another_role"),
        (EMS_ESP, "second_setpoint", BOILER_FLOW, "read_back_in_another_role"),
        (ESPHOME, "second_switch", BOILER_CH, "second_entity_twice"),
    ],
)
async def test_an_entity_control_uses_already_is_refused(
    hass: HomeAssistant,
    entities: dict[str, str],
    connection: str,
    on: str,
    entity: str,
    error: str,
) -> None:
    await refused(hass, entities, connection, on, error, **{on: entity})


@pytest.mark.parametrize(
    ("on", "changes"),
    [
        ("second_active", {"second_active": PRESENT}),
        ("second_present", {"second_present": SWITCH2}),
        ("second_active", {"second_active": SWITCH2}),
    ],
)
async def test_over_esphome_one_entity_picked_for_two_answers_is_refused(
    hass: HomeAssistant, entities: dict[str, str], on: str, changes: dict[str, Any]
) -> None:
    await refused(hass, entities, ESPHOME, on, "second_entity_twice", **changes)


async def test_over_esphome_the_boiler_s_own_flow_sensor_is_no_read_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    await refused(
        hass,
        entities,
        ESPHOME,
        "second_read_back",
        "second_entity_twice",
        second_read_back=entities["flow"],
    )


async def test_over_esphome_the_setpoint_may_read_itself_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    for read_back in (WATER2, SHOWN):
        _entry, result = await answered(hass, entities, ESPHOME, second_read_back=read_back)
        assert "second_read_back" not in (result.get("errors") or {})


READS = pytest.mark.parametrize("key", ["flow_entity", "return_entity"])


def _sensor(hass: HomeAssistant, name: str) -> str:
    hass.states.async_set(
        entity := f"sensor.{name}",
        "30",
        {"unit_of_measurement": "°C", "device_class": "temperature"},
    )
    return entity


@READS
@pytest.mark.parametrize("whose", [1, 2, 3])
async def test_a_circuit_s_own_sensor_is_refused_as_the_second_s_read_back(
    hass: HomeAssistant, entities: dict[str, str], key: str, whose: int
) -> None:
    """Circuit 2 saved last: circuit 1's sensors, its own and a third circuit's are measured water,
    never the setpoint its device holds."""
    options = house(entities, ESPHOME)
    options["circuits"].append({"id": "c3", "control": "separate", "zones": []})
    options["circuits"][whose - 1][key] = SHOWN
    entry_id = await entry_with(hass, options)
    form = await open_circuit(hass, entry_id, 2)
    answers = ANSWERS[ESPHOME] | rooms_of(entities) | {"second_read_back": SHOWN}
    if whose == 2:
        answers[key] = SHOWN
    result = await walk(hass, form, answers)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"second_read_back": "second_entity_twice"}
    assert "second_read_back" not in circuit_of(hass, entry_id, 2)


@READS
async def test_a_circuit_saved_later_with_the_second_s_read_back_is_refused(
    hass: HomeAssistant, entities: dict[str, str], key: str
) -> None:
    """The other order: circuit 2 stands, and circuit 1 names its read-back."""
    options = house(entities, ESPHOME, **ANSWERS[ESPHOME], second_read_back=SHOWN)
    entry_id = await entry_with(hass, options)
    form = await open_circuit(hass, entry_id, 1)
    result = await walk(hass, form, circuit_of(hass, entry_id, 1) | {key: SHOWN})
    assert result["type"] is FlowResultType.FORM
    error = "second_entity_twice" if key == "flow_entity" else "circuit_return_twice"
    assert result["errors"] == {key: error}
    assert key not in circuit_of(hass, entry_id, 1)


@READS
@pytest.mark.parametrize("why", ["own", "ems_esp", "other_kind", "not_settable"])
async def test_a_sensor_no_second_circuit_is_read_through_may_be_circuit_1_s(
    hass: HomeAssistant, entities: dict[str, str], key: str, why: str
) -> None:
    """Refused only where the plugin reads circuit 2 back there: not a sensor of circuit 1's own,
    nor a read-back left in the options of another connection or another kind of circuit."""
    connection = {"ems_esp": EMS_ESP, "not_settable": "opentherm_gw"}.get(why, ESPHOME)
    stored = ANSWERS[ESPHOME if why != "ems_esp" else EMS_ESP] | {"second_read_back": SHOWN}
    if why == "other_kind":
        stored |= {"control": "separate"}
    options = house(entities, connection, **stored)
    entry_id = await entry_with(hass, options)
    picked = _sensor(hass, "upstairs") if why == "own" else SHOWN
    form = await open_circuit(hass, entry_id, 1)
    result = await walk(hass, form, circuit_of(hass, entry_id, 1) | {key: picked})
    assert not result.get("errors")
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 1)[key] == picked


@BOTH
async def test_an_entity_another_circuit_uses_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    options = house(entities, connection)
    options["circuits"].append(
        {"id": "c3", "control": "separate", "zones": [], "request_entity": SWITCH2}
    )
    entry_id = await entry_with(hass, options)
    form = await open_circuit(hass, entry_id, 2)
    result = await walk(hass, form, ANSWERS[connection] | rooms_of(entities))
    assert result["errors"] == {"second_switch": "second_entity_twice"}


DAMAGED = pytest.mark.parametrize(
    "damaged", ["circuit", None, 7, 3.5, True, ["flow_entity"], []], ids=repr
)


@BOTH
@DAMAGED
async def test_a_damaged_circuit_in_the_options_never_reaches_the_circuit_checks_through_the_form(
    hass: HomeAssistant, entities: dict[str, str], connection: str, damaged: Any
) -> None:
    """Damaged options (a stored circuit that is no mapping) never reach the two checks through
    the form: the window edits the whole circuits section from empty (``options_to_edit``), so the
    menu offers the first circuit only and its form opens with no crash. Nothing is stored until
    the user saves. This is why the checks' skipping of such a circuit is tested by a direct
    call, below."""
    options = house(entities, connection)
    options["circuits"].append(damaged)
    entry_id = await entry_with(hass, options)
    menu = await hass.config_entries.options.async_init(entry_id)
    assert "circuit_1" in menu["menu_options"]
    assert "circuit_2" not in menu["menu_options"]
    form = await open_circuit(hass, entry_id, 1)
    assert form["type"] is FlowResultType.FORM
    assert options_of(hass, entry_id) == options


@pytest.mark.parametrize("damaged", ["circuit", None, 7, 3.5, True, ["flow_entity"], []], ids=repr)
async def test_the_two_checks_called_on_damaged_options_skip_the_damaged_circuit(
    hass: HomeAssistant, entities: dict[str, str], damaged: Any
) -> None:
    """Called directly, with the damaged entry first among the others: the checks neither crash
    nor find a clash of their own, and the sound circuit after it is still judged."""
    options = house(entities, ESPHOME)
    second = {"id": "c2", "control": "through_boiler", **ANSWERS[ESPHOME], **rooms_of(entities)}
    sound = {"id": "c3", "control": "separate", "zones": [], "request_entity": SWITCH2}
    assert flow.circuit_second_error(hass, options, second, [damaged]) == {}
    assert flow.circuit_second_error(hass, options, second, [damaged, sound]) == {
        "second_switch": "second_entity_twice"
    }
    reader = {"id": "c1", "control": "unmixed_shared", "flow_entity": SHOWN, "zones": []}
    other = second | {"second_read_back": SHOWN}
    shown_fields = {"flow_entity", "return_entity"}
    assert flow.circuit_reads_second_error(options, reader, [damaged], shown_fields) == {}
    assert flow.circuit_reads_second_error(options, reader, [damaged, other], shown_fields) == {
        "flow_entity": "second_entity_twice"
    }


@BOTH
@pytest.mark.parametrize(
    "attributes",
    [
        {"unit_of_measurement": "°C", "min": 45, "max": 80, "step": 1},  # never low enough
        {"unit_of_measurement": "%", "min": 0, "max": 100, "step": 1},
        {"unit_of_measurement": "bar", "min": 0, "max": 100, "step": 1},
    ],
)
async def test_a_setpoint_that_cannot_take_the_circuit_s_water_is_refused(
    hass: HomeAssistant, entities: dict[str, str], connection: str, attributes: dict[str, Any]
) -> None:
    hass.states.async_set(WATER2, "50", attributes)
    await refused(hass, entities, connection, "second_setpoint", "mixing_target_cannot_take")


@pytest.mark.parametrize("wrong", ["perhaps", None, 1])
async def test_on_ems_esp_the_pump_s_question_takes_yes_or_no_only(
    hass: HomeAssistant, entities: dict[str, str], wrong: Any
) -> None:
    with pytest.raises(InvalidData):
        await answered(hass, entities, EMS_ESP, second_pump_with_setpoint=wrong)


@pytest.mark.parametrize("wrong", ["perhaps", 1, [], None])
def test_a_stored_pump_answer_that_is_none_shows_the_cautious_one(
    entities: dict[str, str], wrong: Any
) -> None:
    options = house(
        entities, EMS_ESP, boiler_controls_circuit="no", second_pump_with_setpoint=wrong
    )
    assert default(peek(entities, options, 2), "second_pump_with_setpoint") == "yes"


def test_the_excess_stays_within_its_bounds(entities: dict[str, str]) -> None:
    options = house(entities, EMS_ESP, boiler_controls_circuit="no", water_choice="own_curve")
    bounds = field(peek(entities, options, 2), "water_excess")
    assert bounds["min"] >= 0
    assert bounds["max"] <= 30


# --- the connection changed ---


@BOTH
@pytest.mark.parametrize("to", ["opentherm_gw", "other_entity", ESPHOME, EMS_ESP])
async def test_a_changed_connection_keeps_what_was_entered(
    hass: HomeAssistant, entities: dict[str, str], connection: str, to: str
) -> None:
    """Nothing is dropped silently: the circuit's form of the new connection leaves the fields it
    does not ask as they were, and the blocker tells."""
    answers = ANSWERS[connection] | rooms_of(entities)
    stored = {k: v for k, v in answers.items() if k not in ("control", "zones", "underfloor")}
    entry_id = await entry_with(hass, house(entities, to, **stored))
    form = await open_circuit(hass, entry_id, 2)
    given = {key: value for key in shown(form) if (value := default(form, key)) is not None}
    result = await options_step(hass, form, given | rooms_of(entities))
    for _ in range(3):
        if result["type"] is not FlowResultType.FORM:
            break
        if "data_schema" in result and result["data_schema"] and not result.get("errors"):
            given |= {k: v for k in shown(result) if (v := default(result, k)) is not None}
        result = await options_step(
            hass, result, {k: v for k, v in given.items() if k in shown(result)}
        )
    kept = circuit_of(hass, entry_id, 2)
    assert {key: kept.get(key) for key in stored} == stored


@BOTH
async def test_another_kind_chosen_reads_none_of_its_entities(
    hass: HomeAssistant, entities: dict[str, str], connection: str
) -> None:
    """The entities entered for the boiler's mixer are not the straight circuit's: another circuit
    may pick them, and control is not blocked for them."""
    answers = ANSWERS[connection] | rooms_of(entities) | {"control": "unmixed_shared"}
    stored = {k: v for k, v in answers.items() if k not in ("zones", "underfloor")}
    stored |= {"unmixed_underfloor": "yes"}
    options = house(entities, connection, **stored)
    assert not [b for b in flow.options_blockers(options) if b.startswith("second_circuit")]
