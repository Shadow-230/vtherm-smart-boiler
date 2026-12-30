"""W32, steps 7 to 9, the circuit's form: which water each circuit gets (the plan
``plan-w32-water-by-callers.md``: "What is built", R2 to R4, Q2 point 1, "After the approval"). The
choice is asked for every kind of circuit but a mixing valve the plugin runs, a floor's own water
on a straight circuit it shares, the excess of the boiler's water where a mixer stands; an answer
in part, wrong or mixed up is refused and never stored."""

# ruff: noqa: F811

from __future__ import annotations

import contextlib
import copy
import json
import math
from pathlib import Path
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.curve import DEFAULT_SLOPE, DEFAULT_SLOPE_UNDERFLOOR

from .test_config_flow import (  # the entities fixture comes with them
    controlled_options,
    entities,  # noqa: F401
    options_step,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

WATER = {"water_choice", "water_temperature", "has_mixer", "water_excess"}
FLOOR = {"floor_choice", "floor_temperature"}
STRAIGHT = {"control": "unmixed_shared", "unmixed_underfloor": "no"}
FLOOR_ON_IT = {"unmixed_underfloor": "yes"}  # the user said so, as the floor rooms mark it
FIXED_VALVE = {"control": "passive_fixed", "fixed_temperature": 40}
OTHER = {"control": "separate"}
NO_FLOOR = {"has_mixer": "no", "unmixed_underfloor": "no"}  # no mixer, no underfloor loops
FLOOR_OWN_WATER = {"water_choice": "floor_own_water"}  # each by the field it is about
FLOOR_ROOMS_WATER = {"floor_choice": "floor_own_water"}
HOT_FLOOR = {"max_flow": "max_flow_hot_floor"}


def house(
    entities: dict[str, str], *circuits: dict[str, Any], mode: str | None = None, path: str = ""
) -> dict[str, Any]:
    """Control allowed (the gateway's path) and the given circuits, each with its rooms — the
    first the living room, the second the bedroom — unless it names its own."""
    options = controlled_options(entities) | {"level": "advanced"}
    rooms = (entities["living"], entities["bedroom"])
    options["circuits"] = [
        {"id": f"c{number + 1}", "zones": [rooms[number % 2]], **circuit}
        for number, circuit in enumerate(circuits)
    ]
    if mode:  # monitoring only
        options["boiler"] = {**options["boiler"], "control_mode": mode}
    if path:  # the relay: no water temperature exists
        options["control"] = {"write_path": path}
        options["boiler"] = {**options["boiler"], "class": "on_off", "connection": path}
    return options


def shared(entities: dict[str, str], *, second: dict[str, Any] | None = None) -> dict[str, Any]:
    """Two straight circuits, the first with both rooms and the living room marked underfloor,
    the second without rooms: the floor shares its circuit with the bedroom's radiator."""
    both = [entities["living"], entities["bedroom"]]
    first = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    return house(entities, first, STRAIGHT | {"zones": []} | (second or {}))


async def entry_with(hass: HomeAssistant, options: dict[str, Any]) -> str:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    return entry.entry_id


async def open_circuit(hass: HomeAssistant, entry_id: str, number: int = 1) -> dict[str, Any]:
    menu = await hass.config_entries.options.async_init(entry_id)
    return await options_step(hass, menu, {"next_step_id": f"circuit_{number}"})


def peek(
    entities: dict[str, str], options: dict[str, Any], number: int, answers: dict | None = None
) -> dict[str, Any]:
    """The circuit's form as the flow builds it for the answers so far, without answering it —
    an answer that reveals nothing more would save."""
    circuits = options["circuits"]
    view = flow.circuit_form_view(circuits[number - 1])
    schema = flow.circuit_schema(
        options,
        view,
        answers,
        removable=len(circuits) > 1,
        rooms=[entities["living"], entities["bedroom"]],
        every_room=len(circuits) <= 1,
    )
    return {"data_schema": schema}


def shown(result: dict[str, Any]) -> set[str]:
    return {str(marker) for marker in result["data_schema"].schema}


def default(result: dict[str, Any], key: str) -> Any:
    for marker in result["data_schema"].schema:
        if str(marker) == key:
            return flow.marker_value(marker)
    raise KeyError(key)


def field(result: dict[str, Any], key: str) -> dict[str, Any]:
    for marker, selector in result["data_schema"].schema.items():
        if str(marker) == key:
            return {
                k: selector.config.get(k) for k in ("min", "max", "step", "unit_of_measurement")
            }
    raise KeyError(key)


def options_of(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    return dict(entry.options)


def circuit_of(hass: HomeAssistant, entry_id: str, number: int = 1) -> dict[str, Any]:
    return options_of(hass, entry_id)["circuits"][number - 1]


async def answer(hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]) -> dict:
    """One answer, only the fields the form shows (a field shows where it can work)."""
    data = {k: v for k, v in data.items() if k in shown(result)}
    return await options_step(hass, result, data)


async def walk(hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any]) -> dict:
    """The form answered as a user does: each answer reveals fields, answered again, until the
    form shows nothing new — an error, a warning or the save."""
    for _ in range(6):
        before = shown(result)
        result = await answer(hass, result, data)
        if result.get("type") is not FlowResultType.FORM or result.get("errors"):
            return result
        if shown(result) <= before:
            return result
    raise AssertionError("the form kept revealing fields")


async def confirmed(
    hass: HomeAssistant, result: dict[str, Any], data: dict[str, Any], *warnings: dict
) -> dict:
    """The warnings the form gives one after another, each a warning and no refusal: the same
    answer given again goes on."""
    for warning in warnings:
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == warning
        result = await answer(hass, result, data)
    return result


async def saved(hass: HomeAssistant, result: dict[str, Any]) -> None:
    assert result["type"] is FlowResultType.CREATE_ENTRY, (
        result.get("errors"),
        sorted(shown(result)) if "data_schema" in result else result.get("step_id"),
        result.get("description_placeholders"),
    )
    await hass.async_block_till_done()


# --- which circuit is asked what ------------------------------------------------------------


def test_a_straight_circuit_beside_another_asks_its_water(entities: dict[str, str]) -> None:
    """Layouts 2, 12, 13: the choice of the three answers, with no answer at first — an empty
    question switches nothing on; a temperature only for a fixed water; the excess never."""
    options = house(entities, STRAIGHT, STRAIGHT)
    form = peek(entities, options, 2)
    assert "water_choice" in shown(form)
    assert not {"water_temperature", "has_mixer", "water_excess"} & shown(form)
    assert default(form, "water_choice") is None
    for choice in ("main_curve", "own_curve"):
        form = peek(entities, options, 2, {"water_choice": choice})
        assert not {"water_temperature", "water_excess"} & shown(form), choice
    form = peek(entities, options, 2, {"water_choice": "fixed"})
    assert "water_temperature" in shown(form)
    assert "water_excess" not in shown(form)  # no mixer on a straight circuit
    assert not {"slope", "shift", "water_slope", "water_shift"} & shown(form)  # the page's


def test_the_only_straight_circuit_has_the_boilers_curve_and_is_asked_nothing(
    entities: dict[str, str],
) -> None:
    form = peek(entities, house(entities, STRAIGHT), 1)
    assert not (WATER | FLOOR) & shown(form)  # no room marked underfloor


def test_the_floor_rooms_beside_others_are_asked_their_own_water(entities: dict[str, str]) -> None:
    """Layout 1, and the shared circuit of a house with more: the rooms marked underfloor that
    share the circuit with others have a question of their own — the choice, the temperature of a
    fixed one; none where every room of the circuit is underfloor, or where none is."""
    both = [entities["living"], entities["bedroom"]]
    options = house(entities, STRAIGHT | {"zones": both}, STRAIGHT | {"zones": []})
    assert "floor_choice" not in shown(peek(entities, options, 1))  # none marked
    marked = {"zones": both, "underfloor": [both[0]]}
    form = peek(entities, options, 1, marked)
    assert "floor_choice" in shown(form)
    assert default(form, "floor_choice") is None
    assert "floor_temperature" not in shown(form)
    form = peek(entities, options, 1, marked | {"floor_choice": "fixed"})
    assert "floor_temperature" in shown(form)
    assert "water_excess" not in shown(form)
    order = [str(marker) for marker in form["data_schema"].schema]
    start = order.index("underfloor")  # the floor's rooms, their water, then the convectors
    assert order[start : start + 4] == [
        "underfloor",
        "floor_choice",
        "floor_temperature",
        "convectors",
    ]
    form = peek(entities, options, 1, {"zones": both, "underfloor": both, "floor_choice": "fixed"})
    assert not FLOOR & shown(form)  # every room is the floor: the circuit's own water
    assert "water_choice" in shown(form)


def test_the_only_circuit_with_a_floor_beside_other_rooms_asks_the_floors_water(
    entities: dict[str, str],
) -> None:
    """Layout 1 itself: one circuit, radiators and a floor — every room is on it."""
    options = house(entities, STRAIGHT | {"zones": [], "underfloor": [entities["living"]]})
    form = peek(entities, options, 1)
    assert "floor_choice" in shown(form)
    assert "water_choice" not in shown(form)


@pytest.mark.parametrize("case", ["monitor", "relay"])
@pytest.mark.parametrize("circuit", [STRAIGHT, FIXED_VALVE, OTHER])
def test_monitoring_only_and_a_relay_ask_no_water(
    entities: dict[str, str], circuit: dict[str, Any], case: str
) -> None:
    """No control, or an on/off boiler: no water temperature exists to give."""
    kwargs = {"mode": "monitor"} if case == "monitor" else {"path": "relay"}
    both = [entities["living"], entities["bedroom"]]
    options = house(
        entities,
        circuit | {"zones": both, "underfloor": [both[0]]},
        STRAIGHT | {"zones": []},
        **kwargs,
    )
    form = peek(entities, options, 1, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert not (WATER | FLOOR) & shown(form)


def test_a_mixing_valve_the_plugin_runs_keeps_its_own_settings(entities: dict[str, str]) -> None:
    """Its curve or temperature is its own already: no choice, no mixer question; its excess
    starts at 5 K."""
    options = house(entities, STRAIGHT, {"control": "mixing_valve"})
    form = peek(entities, options, 2, {"water_choice": "own_curve", "has_mixer": "yes"})
    assert not (WATER | FLOOR) & shown(form) - {"water_excess"}
    assert default(form, "water_excess") == 5


def test_a_circuit_the_boiler_mixes_is_asked_no_water(entities: dict[str, str]) -> None:
    options = house(entities, STRAIGHT, {"control": "through_boiler"})
    form = peek(entities, options, 2, {"water_choice": "own_curve", "has_mixer": "yes"})
    assert not (WATER | FLOOR) & shown(form)


# --- a fixed thermostatic valve: the excess begins at 10 K ----------------------------------


def test_a_fixed_valve_asks_its_water_and_its_excess_begins_at_10(entities: dict[str, str]) -> None:
    options = house(entities, STRAIGHT, FIXED_VALVE)
    form = peek(entities, options, 2)
    assert "water_choice" in shown(form)
    assert "water_excess" not in shown(form)  # nothing added to the main curve
    form = peek(entities, options, 2, {"water_choice": "main_curve"})
    assert "water_excess" not in shown(form)
    form = peek(entities, options, 2, {"water_choice": "own_curve"})
    assert default(form, "water_excess") == 10
    assert field(form, "water_excess") == {
        "min": 0,
        "max": 20,
        "step": 0.5,
        "unit_of_measurement": "K",
    }
    assert "water_temperature" not in shown(form)
    form = peek(entities, options, 2, {"water_choice": "fixed"})
    assert {"water_temperature", "water_excess"} <= shown(form)
    assert default(form, "water_excess") == 10


async def test_an_excess_given_for_a_fixed_valve_is_saved_and_shown_again(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await entry_with(hass, house(entities, STRAIGHT, FIXED_VALVE))
    answers = FIXED_VALVE | {"water_choice": "own_curve", "water_excess": 12.5}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert (stored["water_choice"], stored["water_excess"]) == ("own_curve", 12.5)
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_excess") == 12.5
    assert default(result, "water_choice") == "own_curve"
    [_, read] = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert read.water_excess == 12.5


async def test_a_choice_of_the_main_curve_needs_nothing_else(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    answers = STRAIGHT | {"water_choice": "main_curve"}
    await saved(hass, await walk(hass, await open_circuit(hass, entry_id, 2), answers))
    stored = circuit_of(hass, entry_id, 2)
    assert stored["water_choice"] == "main_curve"
    assert not {"water_slope", "water_shift", "water_temperature", "water_excess"} & set(stored)
    assert not {"floor_choice", "floor_slope"} & set(stored)


# --- a circuit of other automation: the mixer first -----------------------------------------


def test_other_automation_is_asked_its_mixer_first(entities: dict[str, str]) -> None:
    """Until the mixer is answered all stands as before: the need entered is asked, no water
    choice; answered, the choice and, behind a mixer, the excess at 5 K — none without one."""
    options = house(entities, STRAIGHT, OTHER)
    form = peek(entities, options, 2)
    assert "has_mixer" in shown(form)
    assert default(form, "has_mixer") is None
    assert "needed_temperature" in shown(form)
    assert not {"water_choice", "water_excess"} & shown(form)
    form = peek(entities, options, 2, {"has_mixer": "no"})
    assert "water_choice" in shown(form)
    assert "needed_temperature" not in shown(form)  # the water of its own takes its place
    form = peek(entities, options, 2, {"has_mixer": "no", "water_choice": "own_curve"})
    assert "water_excess" not in shown(form)  # a pump alone adds nothing
    form = peek(entities, options, 2, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert default(form, "water_excess") == 5
    form = peek(entities, options, 2, {"has_mixer": "yes", "water_choice": "main_curve"})
    assert "water_excess" not in shown(form)


def test_the_need_read_from_an_entity_is_still_asked(entities: dict[str, str]) -> None:
    """A need read from an entity goes on as before — exact, nothing added: its field stays."""
    options = house(entities, STRAIGHT, OTHER)
    form = peek(entities, options, 2, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert {"request_entity", "needed_entity"} <= shown(form)


async def test_a_need_entered_before_is_offered_as_the_fixed_temperature(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R2: one value, not two — "Water temperature needed" is shown as the fixed water, kept on
    the user's yes."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER | {"needed_temperature": 50}))
    result = await open_circuit(hass, entry_id, 2)
    answers = OTHER | NO_FLOOR | {"water_choice": "fixed"}
    result = await answer(hass, result, answers)  # the mixer's answer reveals the choice
    result = await answer(hass, result, answers)  # the choice reveals the temperature
    assert default(result, "water_temperature") == 50  # suggested, not yet stored
    assert "water_temperature" not in circuit_of(hass, entry_id, 2)
    result = await answer(hass, result, answers | {"water_temperature": 50})
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert (stored["water_choice"], stored["water_temperature"]) == ("fixed", 50)


async def test_a_need_of_75_is_offered_as_the_fixed_water_of_other_automation(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A fixed water of other automation takes what its need took, 20 to 90 °C: a need of 75 °C is
    suggested as it is, and kept on the user's yes. Of every other kind a fixed water stays 20
    to 70 °C."""
    options = house(entities, STRAIGHT, OTHER | {"needed_temperature": 75})
    entry_id = await entry_with(hass, options)
    answers = OTHER | NO_FLOOR | {"water_choice": "fixed"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    assert result["errors"] == {"water_temperature": "water_temperature_missing"}
    assert default(result, "water_temperature") == 75
    assert options_of(hass, entry_id) == options
    bounds = field(result, "water_temperature")
    assert (bounds["min"], bounds["max"]) == (20, 90)
    result = await answer(hass, result, answers | {"water_temperature": 75})
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_temperature"] == 75


async def test_a_need_beyond_what_its_kind_takes_is_not_offered(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The same need on a circuit that is no other automation's (the kind was changed): above its
    70 °C, it is not suggested — the field stays empty, the choice cannot be saved without a
    temperature in bounds. And the fixed water of other automation stops at 90 °C."""
    options = house(entities, STRAIGHT, STRAIGHT | {"needed_temperature": 75})
    entry_id = await entry_with(hass, options)
    answers = STRAIGHT | {"water_choice": "fixed"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    assert result["errors"] == {"water_temperature": "water_temperature_missing"}
    assert default(result, "water_temperature") is None
    assert field(result, "water_temperature")["max"] == 70
    assert options_of(hass, entry_id) == options
    heated = house(
        entities, STRAIGHT, OTHER | {"needed_temperature": 95}
    )  # as a hand edit leaves it
    form = peek(entities, heated, 2, OTHER | NO_FLOOR | {"water_choice": "fixed"})
    assert default(form, "water_temperature") is None
    assert field(form, "water_temperature")["max"] == 90


# --- answers in part, wrong or mixed up: refused, never stored --------------------------------


async def test_a_fixed_water_without_its_temperature_is_refused_and_nothing_is_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    entry_id = await entry_with(hass, options)
    result = await open_circuit(hass, entry_id, 2)
    result = await walk(hass, result, STRAIGHT | {"water_choice": "fixed"})
    assert result["errors"] == {"water_temperature": "water_temperature_missing"}
    assert options_of(hass, entry_id) == options


async def test_a_mixer_answered_without_the_water_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    result = await walk(hass, await open_circuit(hass, entry_id, 2), OTHER | {"has_mixer": "yes"})
    assert result["errors"] == {"water_choice": "water_choice_missing"}
    assert options_of(hass, entry_id) == options


async def test_a_floor_on_other_automation_needs_water_of_its_own_and_without_a_mixer_its_limit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.4: a floor there gets the main curve only by mistake — refused; with no mixer its highest
    water temperature is required, and it caps the boiler."""
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    result = await open_circuit(hass, entry_id, 2)
    answers = floor | {"has_mixer": "no", "water_choice": "main_curve"}
    result = await walk(hass, result, answers)
    assert result["errors"] == {"water_choice": "floor_needs_own_water"}
    answers |= {"water_choice": "own_curve"}
    result = await answer(hass, result, answers)
    assert result["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    assert options_of(hass, entry_id) == options
    # A mixer behind it protects the floor: its highest water is not required.
    result = await answer(hass, result, answers | {"has_mixer": "yes"})  # reveals the excess
    result = await answer(hass, result, answers | {"has_mixer": "yes"})
    assert result["errors"] == FLOOR_OWN_WATER


@pytest.mark.parametrize(
    ("key", "wrong"),
    [
        ("water_temperature", 19.5),
        ("water_temperature", 70.5),
        ("water_temperature", -40),
        ("water_temperature", "hot"),
        ("water_temperature", [45]),
        ("water_choice", "warm"),
        ("water_choice", "mixed"),
        ("water_choice", ["fixed"]),
        ("water_excess", -0.5),
        ("water_excess", 20.5),
        ("water_excess", "much"),
    ],
)
async def test_a_wrong_answer_is_refused_by_the_form_and_nothing_is_stored(
    hass: HomeAssistant, entities: dict[str, str], key: str, wrong: Any
) -> None:
    """A number out of the bounds, no number, a choice this version does not offer: by the form's
    own field — never stored."""
    options = house(entities, STRAIGHT, FIXED_VALVE)
    entry_id = await entry_with(hass, options)
    result = await open_circuit(hass, entry_id, 2)
    answers = FIXED_VALVE | {"water_choice": "fixed", "water_temperature": 40}
    result = await answer(hass, result, answers)  # reveals the temperature and the excess
    with pytest.raises(InvalidData) as err:
        await answer(hass, result, answers | {key: wrong})
    assert {str(name) for name in err.value.schema_errors} == {key}
    await hass.async_block_till_done()
    assert options_of(hass, entry_id) == options


@pytest.mark.parametrize("key", ["water_temperature", "water_excess"])
async def test_nan_answered_in_the_form_is_never_stored(
    hass: HomeAssistant, entities: dict[str, str], key: str
) -> None:
    """Home Assistant's number box takes NaN, neither below its lowest nor above its highest:
    refused, or left out — never kept as a temperature or an excess."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, FIXED_VALVE))
    answers = FIXED_VALVE | {"water_choice": "fixed", "water_temperature": 40}
    result = await open_circuit(hass, entry_id, 2)
    result = await answer(hass, result, answers)  # reveals the temperature and the excess
    with contextlib.suppress(InvalidData):
        await answer(hass, result, answers | {key: "nan"})
    await hass.async_block_till_done()
    stored = circuit_of(hass, entry_id, 2)
    assert not (
        isinstance(stored.get("water_temperature"), float)
        and math.isnan(stored["water_temperature"])
    )
    # What is stored is read as its kind's first value at worst, and never as NaN.
    [_, read] = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert read.water_excess in (None, 10.0)


async def test_a_mixer_answer_this_version_does_not_know_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    result = await open_circuit(hass, entry_id, 2)
    for wrong in ("maybe", True, 1, "dont_know"):
        with pytest.raises(InvalidData):
            await answer(hass, result, OTHER | {"has_mixer": wrong})
    assert options_of(hass, entry_id) == options


def test_a_stored_answer_this_version_does_not_know_is_asked_again(
    entities: dict[str, str],
) -> None:
    """A hand edit or a later version's value: the form shows no answer, never the odd one."""
    odd = OTHER | {"water_choice": "tepid", "has_mixer": "perhaps"}
    form = peek(entities, house(entities, STRAIGHT, odd), 2)
    assert default(form, "has_mixer") is None
    assert "water_choice" not in shown(form)  # not asked before the mixer is
    odd = STRAIGHT | {"water_choice": "tepid"}
    assert default(peek(entities, house(entities, STRAIGHT, odd), 2), "water_choice") is None


async def test_a_choice_cleared_is_no_answer_and_the_stored_one_does_not_come_back(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The user empties the question: the circuit has no answer again — a house of two straight
    circuits is blocked until the answer comes, and the save that would stop control is asked
    first, naming the circuit."""
    kept = STRAIGHT | {"water_choice": "own_curve", "water_slope": 1.0}
    options = house(entities, kept, kept)
    entry_id = await entry_with(hass, options)
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_choice") == "own_curve"
    result = await answer(hass, result, STRAIGHT)  # the field left out: cleared
    assert result["step_id"] == "confirm_blocking"
    assert "still open: 2)" in result["description_placeholders"]["first"]  # the circuit named
    result = await options_step(hass, result, {"save_anyway": True})
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2).get("water_choice") is None
    assert circuit_of(hass, entry_id, 1)["water_choice"] == "own_curve"
    reread = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert [c.water_choice for c in reread][1] is None


# --- the excess's first value, and when the kind or the mixer changes ----------------------


async def test_a_kind_changed_drops_the_excess_of_the_kind_before(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A mixing valve's 3 K never stands before a fixed valve unasked, nor a fixed valve's 14 K
    behind a mixer: the new kind starts from its own first value."""
    mixing = {"control": "mixing_valve", "water_excess": 3}
    entry_id = await entry_with(hass, house(entities, STRAIGHT, mixing))
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_excess") == 3  # the stored one, while the kind is the same
    own = FIXED_VALVE | {"water_choice": "own_curve"}
    result = await answer(hass, result, own)  # the kind changed: its choice is asked
    result = await answer(hass, result, own)  # the choice reveals its excess
    assert default(result, "water_excess") == 10  # not 3
    result = await answer(hass, result, own | {"water_excess": 14})
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_excess"] == 14
    # And on to another automation's circuit with a mixer: 5, not 14.
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_excess") == 14
    mixed = OTHER | {"has_mixer": "yes", "water_choice": "own_curve"}
    result = await answer(hass, result, mixed)
    result = await answer(hass, result, mixed)
    assert default(result, "water_excess") == 5
    result = await answer(hass, result, mixed)
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_excess"] == 5


async def test_the_mixer_answered_the_other_way_drops_the_excess(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    mixed = OTHER | {"has_mixer": "yes", "water_choice": "own_curve", "water_excess": 8}
    entry_id = await entry_with(hass, house(entities, STRAIGHT, mixed))
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_excess") == 8
    result = await walk(hass, result, mixed | NO_FLOOR)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored.get("water_excess") is None  # a pump alone adds nothing
    assert stored["has_mixer"] == "no"
    [_, read] = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert read.water_excess is None


async def test_a_circuit_that_is_no_longer_other_automation_keeps_nothing_of_its_mixer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Contradictory by a change of kind: a mixer's answer and its excess belong to a circuit run
    by other automation; saved as a straight circuit, neither stands beside it."""
    mixed = OTHER | {"has_mixer": "yes", "water_choice": "own_curve", "water_excess": 8}
    answered = STRAIGHT | {"water_choice": "main_curve"}
    entry_id = await entry_with(hass, house(entities, answered, mixed))
    answers = STRAIGHT | {"water_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["control"] == "unmixed_shared"
    assert "water_excess" not in stored  # the old kind's excess goes at the change
    # What the form keeps of another kind's answers is never read: no mixer, no excess.
    [_, read] = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert (read.has_mixer, read.water_excess) == (None, None)


async def test_the_excess_is_a_difference_in_fahrenheit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """10 K is 18 °F, not 50; saved as shown it stays 10 K."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, FIXED_VALVE))
    hass.config.units = US_CUSTOMARY_SYSTEM
    own = FIXED_VALVE | {"fixed_temperature": 104, "water_choice": "own_curve"}
    result = await open_circuit(hass, entry_id, 2)
    result = await answer(hass, result, own)  # the choice reveals its excess
    assert default(result, "water_excess") == 18
    assert field(result, "water_excess") == {
        "min": 0,
        "max": 36,
        "step": 1,
        "unit_of_measurement": "°F",
    }
    await saved(hass, await answer(hass, result, own))
    assert circuit_of(hass, entry_id, 2)["water_excess"] == pytest.approx(10.0)
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_excess") == pytest.approx(18.0)


# --- the floor's own water: stale answers, the warnings -------------------------------------


async def test_a_floors_water_that_no_longer_applies_is_cleared_at_the_save(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Its rooms no longer share the circuit with others: the floor's old answer would stand
    beside the circuit's own water — it goes."""
    stale = {
        "floor_choice": "own_curve",
        "floor_slope": 0.5,
        "floor_shift": 1.0,
        "floor_temperature": 30,
    }
    options = shared(entities)
    options["circuits"][0] |= stale
    entry_id = await entry_with(hass, options)
    result = await open_circuit(hass, entry_id)
    assert default(result, "floor_choice") == "own_curve"
    # No room marked underfloor now:
    both = options["circuits"][0]["zones"]
    result = await walk(hass, result, STRAIGHT | {"zones": both, "underfloor": [], "max_flow": 45})
    await saved(hass, result)
    assert not set(stale) & set(circuit_of(hass, entry_id))


async def test_a_floors_water_is_cleared_when_every_room_of_the_circuit_is_the_floor(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Every room marked underfloor: they no longer share it with others; the circuit's own
    water counts, and the old floor answer is no answer."""
    options = shared(entities)
    options["circuits"][0] |= {"floor_choice": "own_curve", "floor_slope": 0.5}
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    answers = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": both, "max_flow": 45}
    answers |= {"water_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    result = await confirmed(hass, result, answers, FLOOR_OWN_WATER)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id)
    assert stored["water_choice"] == "own_curve"
    assert not {"floor_choice", "floor_slope"} & set(stored)


async def test_a_floors_water_is_cleared_when_the_circuit_changes_kind(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = shared(entities)
    options["circuits"][0] |= {"floor_choice": "own_curve", "floor_slope": 0.5}
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    valve = FIXED_VALVE | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    own = valve | {"water_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id), own)
    result = await confirmed(hass, result, own, FLOOR_OWN_WATER)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id)
    assert stored["control"] == "passive_fixed"
    assert not {"floor_choice", "floor_slope", "floor_shift", "floor_temperature"} & set(stored)


async def test_a_floor_given_water_of_its_own_is_told_once_what_must_protect_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.3 and Q2 point 1: a safety limiter that works without the control and without power;
    the lowest water now in force, in the user's unit; a covering that must not see the water
    swing. A warning, not a refusal: the same answer again is saved, and a save that changes
    nothing of it does not say it again."""
    options = shared(entities)
    options["control"]["hard_min"] = 35
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    answers = floor | {"floor_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    assert result["errors"] == FLOOR_ROOMS_WATER
    assert result["description_placeholders"]["lowest_water"] == "35 °C"
    assert "floor_choice" not in circuit_of(hass, entry_id)  # nothing stored by the warning
    fixed = floor | {"floor_choice": "fixed", "floor_temperature": 32}
    result = await answer(hass, result, fixed)  # another answer: reveals its temperature
    result = await answer(hass, result, fixed)
    assert result["errors"] == FLOOR_ROOMS_WATER  # and is said again for it
    await saved(hass, await answer(hass, result, fixed))
    stored = circuit_of(hass, entry_id)
    assert (stored["floor_choice"], stored["floor_temperature"]) == ("fixed", 32)
    # The same again, nothing of the floor's water changed: not said again.
    result = await walk(hass, await open_circuit(hass, entry_id), fixed)
    await saved(hass, result)


async def test_the_warning_names_the_lowest_water_in_fahrenheit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = shared(entities)
    options["control"]["hard_min"] = 35
    entry_id = await entry_with(hass, options)
    hass.config.units = US_CUSTOMARY_SYSTEM
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 113}
    result = await walk(
        hass, await open_circuit(hass, entry_id), floor | {"floor_choice": "own_curve"}
    )
    assert result["errors"] == FLOOR_ROOMS_WATER
    assert result["description_placeholders"]["lowest_water"] == "95 °F"  # 35 °C


async def test_the_warning_names_the_lowest_water_in_force_where_none_is_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Q2 point 1: the user is sent to check "Lowest water temperature" — where none is entered the
    water held to is the plugin's own default, never an empty dash."""
    options = shared(entities)
    assert "hard_min" not in options["control"]
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    result = await walk(
        hass, await open_circuit(hass, entry_id), floor | {"floor_choice": "own_curve"}
    )
    assert result["errors"] == FLOOR_ROOMS_WATER
    assert result["description_placeholders"]["lowest_water"] != "—"
    assert "°C" in result["description_placeholders"]["lowest_water"]


async def test_an_unmixed_floors_highest_water_above_55_is_warned_of_once_and_confirmable(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.6: a warning with no refusal — for the new layouts as for the old: a floor on a circuit
    of other automation without a mixer; the floor's own water is told first, once; then the
    heat; the same answer again goes on, and the value is kept."""
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    answers = floor | {"has_mixer": "no", "water_choice": "own_curve", "max_flow": 60}
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER))
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    assert result["errors"] == FLOOR_OWN_WATER | HOT_FLOOR  # both at once: one confirmation
    assert result["description_placeholders"]["hot_floor"] == "55 °C"
    assert "max_flow" not in circuit_of(hass, entry_id, 2)
    lowered = answers | {"max_flow": 54}  # no heat warning; the floor's water was told already
    result = await answer(hass, result, lowered)
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["max_flow"] == 54
    # Saved before, the floor's water is not told again; the heat is, for the new value.
    again = answers | {"max_flow": 58}  # still under the alarm that went with the 54
    result = await answer(hass, await open_circuit(hass, entry_id, 2), again)
    assert result["errors"] == HOT_FLOOR
    await saved(hass, await answer(hass, result, again))
    assert circuit_of(hass, entry_id, 2)["max_flow"] == 58


async def test_a_shared_floors_own_curve_and_70_degrees_are_kept_with_one_confirmation(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The owner, 2026-12-26: both warnings at once, each by its field; the same answers again are
    saved, and saved again without a word — until a value changes."""
    both = [entities["living"], entities["bedroom"]]
    entry_id = await entry_with(hass, house(entities, STRAIGHT | {"zones": both}))
    answers = STRAIGHT | FLOOR_ON_IT | {"underfloor": [both[0]], "max_flow": 70}
    answers |= {"floor_choice": "own_curve"}
    before = circuit_of(hass, entry_id)
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    assert result["errors"] == FLOOR_ROOMS_WATER | HOT_FLOOR
    assert circuit_of(hass, entry_id) == before
    await saved(hass, await answer(hass, result, answers))
    stored = circuit_of(hass, entry_id)
    assert (stored["max_flow"], stored["floor_choice"]) == (70, "own_curve")
    await saved(hass, await walk(hass, await open_circuit(hass, entry_id), answers))
    hotter = answers | {"max_flow": 72}
    result = await walk(hass, await open_circuit(hass, entry_id), hotter)
    assert result["errors"] == HOT_FLOOR  # the new value alone
    await saved(hass, await answer(hass, result, hotter))


async def test_a_mixer_behind_the_floor_has_no_heat_warning(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    answers = floor | {"has_mixer": "yes", "water_choice": "own_curve", "max_flow": 60}
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER))
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    result = await confirmed(hass, result, answers, FLOOR_OWN_WATER)
    await saved(hass, result)


# --- the curve's slope is pre-filled, the curve itself is the page's --------------------------


async def test_an_own_curve_starts_from_its_rooms_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Radiators 1.2: stored once at the save, so a later change of its rooms never moves its
    water; the shift stays unset (0) until the page sets it."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    answers = STRAIGHT | {"water_choice": "own_curve"}
    await saved(hass, await walk(hass, await open_circuit(hass, entry_id, 2), answers))
    stored = circuit_of(hass, entry_id, 2)
    assert stored["water_slope"] == DEFAULT_SLOPE
    assert stored.get("water_shift") in (None, 0, 0.0)
    assert not {"water_temperature", "water_excess"} & set(stored)


async def test_an_own_curve_of_a_floor_circuit_starts_from_the_floors_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Every room of the circuit underfloor: 0.5."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    zone = entities["bedroom"]
    answers = STRAIGHT | {"water_choice": "own_curve", "zones": [zone], "underfloor": [zone]}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    result = await confirmed(
        hass, result, answers, *([FLOOR_OWN_WATER] if result.get("errors") else [])
    )
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_slope"] == DEFAULT_SLOPE_UNDERFLOOR


async def test_an_own_curve_of_a_straight_circuit_said_to_feed_a_floor_starts_from_the_floors_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Said to feed underfloor loops, no room marked with an emitter: the radiators' slope would
    send a floor too hot water, so the curve starts from underfloor heating's, 0.5."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    answers = STRAIGHT | FLOOR_ON_IT | {"water_choice": "own_curve", "max_flow": 45}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    result = await confirmed(hass, result, answers, FLOOR_OWN_WATER)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["unmixed_underfloor"] == "yes"
    assert not stored.get("underfloor")
    assert not stored.get("convectors")
    assert stored["water_slope"] == DEFAULT_SLOPE_UNDERFLOOR == 0.5


async def test_an_own_curve_of_a_circuit_with_a_room_marked_as_convector_takes_the_rooms_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A room marked with an emitter: the rooms' slope is taken, even where the user said floor
    loops too — a convector is no floor, so the radiators' 1.2."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    zone = entities["bedroom"]
    answers = (
        STRAIGHT
        | FLOOR_ON_IT
        | {"water_choice": "own_curve", "max_flow": 45, "zones": [zone], "convectors": [zone]}
    )
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    result = await confirmed(hass, result, answers, FLOOR_OWN_WATER)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["convectors"] == [zone]
    assert stored["water_slope"] == DEFAULT_SLOPE == 1.2


@pytest.mark.parametrize(
    ("circuit", "expected"),
    [
        (STRAIGHT | FLOOR_ON_IT, DEFAULT_SLOPE_UNDERFLOOR),  # said, none marked: the floor's
        (STRAIGHT | FLOOR_ON_IT | {"convectors": ["a"]}, DEFAULT_SLOPE),  # marked: the rooms'
        (STRAIGHT | {"unmixed_underfloor": "no"}, DEFAULT_SLOPE),
        (STRAIGHT | {"unmixed_underfloor": None}, DEFAULT_SLOPE),  # not said
        (STRAIGHT, DEFAULT_SLOPE),
        (STRAIGHT | {"unmixed_underfloor": True}, DEFAULT_SLOPE),  # no "yes" at all
    ],
)
def test_the_slope_a_straight_circuits_own_curve_starts_from(
    circuit: dict[str, Any], expected: float
) -> None:
    """Called directly: the answer and the rooms' marks the slope depends on, the rest as the
    form leaves it."""
    assert flow.own_slope_default(circuit | {"zones": ["a"]}, ["a"]) == expected


async def test_a_slope_the_page_set_stays(hass: HomeAssistant, entities: dict[str, str]) -> None:
    options = house(
        entities, STRAIGHT, STRAIGHT | {"water_choice": "own_curve", "water_slope": 0.8}
    )
    entry_id = await entry_with(hass, options)
    answers = STRAIGHT | {"water_choice": "own_curve"}
    await saved(hass, await walk(hass, await open_circuit(hass, entry_id, 2), answers))
    assert circuit_of(hass, entry_id, 2)["water_slope"] == 0.8


async def test_the_floor_rooms_curve_starts_from_the_plugins_usual_slope_for_floors(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = shared(entities)
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    answers = floor | {"floor_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    await saved(hass, await confirmed(hass, result, answers, FLOOR_ROOMS_WATER))
    stored = circuit_of(hass, entry_id)
    assert stored["floor_slope"] == DEFAULT_SLOPE_UNDERFLOOR
    assert "water_slope" not in stored  # the circuit itself keeps the main curve


# --- a floor on a curve of its own that keeps a steep slope is told of once -------------------

STEEP = "floor_slope_kept"
OWN = {"water_choice": "own_curve"}
YES_FLOOR = STRAIGHT | FLOOR_ON_IT | OWN | {"max_flow": 45}  # the circuit's answers, a floor now


async def _steep_second(
    hass: HomeAssistant, entities: dict[str, str], stored: dict[str, Any], **kwargs: Any
) -> tuple[str, dict[str, Any]]:
    entry_id = await entry_with(hass, house(entities, STRAIGHT, stored, **kwargs))
    return entry_id, await open_circuit(hass, entry_id, 2)


@pytest.mark.parametrize(
    ("slope", "told"), [(1.2, "1.2"), (0.65, "0.65"), (0.6, None), (0.5, None)]
)
async def test_a_straight_circuit_that_became_a_floor_keeps_its_slope_and_is_told_above_0_6(
    hass: HomeAssistant, entities: dict[str, str], slope: float, told: str | None
) -> None:
    """On "underfloor loops: yes" where no room is marked; beside the floor's own-water warning,
    and one confirmation keeps both. The slope is never changed; 0.6 is not told, 0.65 is."""
    stored = STRAIGHT | OWN | {"water_slope": slope}
    entry_id, result = await _steep_second(hass, entities, stored)
    result = await walk(hass, result, YES_FLOOR)
    expected = {"water_choice": "floor_own_water"} | ({"unmixed_underfloor": STEEP} if told else {})
    assert result["errors"] == expected
    assert result["description_placeholders"]["kept_slope"] == (told or "-")
    assert circuit_of(hass, entry_id, 2) == house(entities, STRAIGHT, stored)["circuits"][1]
    await saved(hass, await answer(hass, result, YES_FLOOR))
    assert circuit_of(hass, entry_id, 2)["water_slope"] == slope


async def test_a_hot_floor_a_floors_own_water_and_a_steep_slope_are_told_at_once(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    stored = STRAIGHT | OWN | {"water_slope": 1.2}
    entry_id, result = await _steep_second(hass, entities, stored)
    hot = YES_FLOOR | {"max_flow": 60}
    result = await walk(hass, result, hot)
    assert result["errors"] == {
        "water_choice": "floor_own_water",
        "max_flow": "max_flow_hot_floor",
        "unmixed_underfloor": STEEP,
    }
    await saved(hass, await answer(hass, result, hot))
    assert circuit_of(hass, entry_id, 2)["water_slope"] == 1.2


@pytest.mark.parametrize(
    ("kwargs", "answers", "errors"),
    [
        ({}, YES_FLOOR | {"water_choice": "fixed", "water_temperature": 35}, {"water_choice"}),
        ({}, YES_FLOOR | {"water_choice": "main_curve"}, set()),  # saved as before
        ({"mode": "monitor"}, YES_FLOOR, set()),  # monitoring only: no water is asked
        ({"path": "relay"}, YES_FLOOR, set()),  # the relay: no water temperature exists
    ],
    ids=["fixed water", "main curve", "monitoring only", "relay"],
)
async def test_no_slope_is_told_of_where_the_curve_is_not_the_circuits_own(
    hass: HomeAssistant,
    entities: dict[str, str],
    kwargs: dict[str, Any],
    answers: dict[str, Any],
    errors: set[str],
) -> None:
    stored = STRAIGHT | OWN | {"water_slope": 1.2}
    entry_id, result = await _steep_second(hass, entities, stored, **kwargs)
    result = await walk(hass, result, answers)
    assert STEEP not in (result.get("errors") or {}).values()
    assert set(result.get("errors") or {}) == errors
    assert circuit_of(hass, entry_id, 2).get("water_slope") == 1.2  # nothing changed it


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
    stored = YES_FLOOR | {"water_slope": 1.2}
    if confirmed is not _ABSENT:
        stored |= {"floor_slope_confirmed": confirmed}
    entry_id, result = await _steep_second(hass, entities, stored)
    if confirmed != 1.2:
        result = await walk(hass, result, YES_FLOOR | {"max_flow": 50})
        assert result["errors"] == {"unmixed_underfloor": STEEP}
        assert result["description_placeholders"]["kept_slope"] == "1.2"
        await saved(hass, await answer(hass, result, YES_FLOOR | {"max_flow": 50}))
        result = await open_circuit(hass, entry_id, 2)
    await saved(hass, await walk(hass, result, YES_FLOOR | {"max_flow": 51}))
    stored = circuit_of(hass, entry_id, 2)
    assert (stored["max_flow"], stored["water_slope"]) == (51, 1.2)
    assert stored["floor_slope_confirmed"] == 1.2


async def test_a_floor_slope_changed_on_the_page_is_told_again_with_the_new_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    stored = YES_FLOOR | {"water_slope": 0.9, "floor_slope_confirmed": 1.2}
    entry_id, result = await _steep_second(hass, entities, stored)
    result = await walk(hass, result, YES_FLOOR)
    assert result["errors"] == {"unmixed_underfloor": STEEP}
    assert result["description_placeholders"]["kept_slope"] == "0.9"
    await saved(hass, await answer(hass, result, YES_FLOOR))
    saved_circuit = circuit_of(hass, entry_id, 2)
    assert (saved_circuit["water_slope"], saved_circuit["floor_slope_confirmed"]) == (0.9, 0.9)


@pytest.mark.parametrize(
    ("slope", "floor"), [(0.6, True), (0.5, True), (1.2, False)], ids=["0.6", "0.5", "no floor"]
)
async def test_no_confirmation_is_left_where_there_is_no_steep_floor(
    hass: HomeAssistant, entities: dict[str, str], slope: float, floor: bool
) -> None:
    """A slope of 0.6 or below, or a circuit that is no floor's any more: the save leaves no
    ``floor_slope_confirmed`` behind, the slope as it was."""
    stored = YES_FLOOR | {"water_slope": slope, "floor_slope_confirmed": 1.2}
    entry_id, result = await _steep_second(hass, entities, stored)
    answers = YES_FLOOR if floor else STRAIGHT | OWN | {"max_flow": 45}
    result = await walk(hass, result, answers)
    if result["type"] is FlowResultType.FORM:  # a floor's own water is asked, as the form does
        result = await answer(hass, result, answers)
    await saved(hass, result)
    saved_circuit = circuit_of(hass, entry_id, 2)
    assert "floor_slope_confirmed" not in saved_circuit
    assert saved_circuit["water_slope"] == slope


@pytest.mark.parametrize(
    ("slope", "refused"),
    [(None, False), ("1.2", False), (float("nan"), True), (True, True), ([1.2], True)],
    ids=["missing", "text", "nan", "bool", "list"],
)
async def test_a_water_slope_missing_or_no_number_is_never_told_of_and_nothing_crashes(
    hass: HomeAssistant, entities: dict[str, str], slope: Any, refused: bool
) -> None:
    """Missing: filled at the save, 0.5 for a floor. No number: no word of the slope, and the
    save goes or the check of the stored circuit refuses it by name, nothing written."""
    stored = STRAIGHT | OWN | ({} if slope is None else {"water_slope": slope})
    entry_id, result = await _steep_second(hass, entities, stored)
    before = options_of(hass, entry_id)
    result = await walk(hass, result, YES_FLOOR)
    assert result["errors"] == {"water_choice": "floor_own_water"}
    result = await answer(hass, result, YES_FLOOR)
    if refused:
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_circuit"}
        assert options_of(hass, entry_id) == before
        return
    await saved(hass, result)
    assert "floor_slope_confirmed" not in circuit_of(hass, entry_id, 2)
    if slope is None:
        assert circuit_of(hass, entry_id, 2)["water_slope"] == DEFAULT_SLOPE_UNDERFLOOR


async def test_a_floor_saved_while_the_plugin_only_monitors_is_told_once_control_is_allowed(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Monitoring only asks no water: the circuit made a floor then gets no word and keeps no
    confirmation; once control is allowed the next save of its form tells the steep curve."""
    stored = STRAIGHT | OWN | {"water_slope": 1.2}
    entry_id, result = await _steep_second(hass, entities, stored, mode="monitor")
    await saved(hass, await walk(hass, result, YES_FLOOR))
    assert "floor_slope_confirmed" not in circuit_of(hass, entry_id, 2)
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    boiler = {k: v for k, v in entry.options["boiler"].items() if k != "control_mode"}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    result = await walk(hass, await open_circuit(hass, entry_id, 2), YES_FLOOR)
    assert result["errors"]["unmixed_underfloor"] == STEEP
    await saved(hass, await answer(hass, result, YES_FLOOR))
    assert circuit_of(hass, entry_id, 2)["floor_slope_confirmed"] == 1.2


@pytest.mark.parametrize("mixer", ["no", "yes"])
async def test_other_automation_with_a_floor_is_told_of_its_steep_slope(
    hass: HomeAssistant, entities: dict[str, str], mixer: str
) -> None:
    """Run by other automation: no mixer and underfloor loops said, or a mixer and a room marked
    underfloor — the warning stands on the field the answer is."""
    zone = entities["bedroom"]
    stored = OTHER | OWN | {"has_mixer": mixer, "water_slope": 1.2, "unmixed_underfloor": "no"}
    answers = OTHER | OWN | {"has_mixer": mixer, "max_flow": 45}
    if mixer == "no":
        answers |= FLOOR_ON_IT
        field = "unmixed_underfloor"
    else:
        answers |= {"underfloor": [zone]}
        field = "underfloor"
    entry_id, result = await _steep_second(hass, entities, stored)
    result = await walk(hass, result, answers)
    assert result["errors"].get(field) == STEEP, result["errors"]
    assert result["description_placeholders"]["kept_slope"] == "1.2"
    for _ in range(3):  # whichever warnings stand beside it, one confirmation keeps them all
        if result["type"] is FlowResultType.CREATE_ENTRY:
            break
        result = await answer(hass, result, answers)
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_slope"] == 1.2


# --- other automation without a mixer: does it feed underfloor loops? -----------------------


def test_the_floor_question_comes_after_the_mixers_no_and_nowhere_else(
    entities: dict[str, str],
) -> None:
    """Asked of a circuit of other automation once it has no mixer — the water behind it is not
    mixed down. Not before the mixer is answered, not behind a mixer. A room marked underfloor
    answers it for itself (it is then not required). Its highest water is always asked after
    "no"."""
    options = house(entities, STRAIGHT, OTHER)
    assert "unmixed_underfloor" not in shown(peek(entities, options, 2))
    assert "unmixed_underfloor" not in shown(peek(entities, options, 2, {"has_mixer": "yes"}))
    form = peek(entities, options, 2, {"has_mixer": "no"})
    assert {"unmixed_underfloor", "max_flow"} <= shown(form)
    assert default(form, "unmixed_underfloor") is None  # asked, never assumed
    assert flow_options(form, "unmixed_underfloor") == ["yes", "no"]  # no "I don't know"
    form = peek(entities, options, 2, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert "unmixed_underfloor" not in shown(form)
    marked = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    form = peek(entities, house(entities, STRAIGHT, marked), 2, marked | {"has_mixer": "no"})
    assert "max_flow" in shown(form)
    # A room marked underfloor answers it: left empty, the question is not refused for it.
    assert flow.circuit_water_error(
        options, OTHER | {"has_mixer": "no", "water_choice": "own_curve"}, ()
    ) == {"unmixed_underfloor": "underfloor_answer_missing"}
    assert (
        flow.circuit_water_error(
            options, marked | {"has_mixer": "no", "water_choice": "own_curve", "max_flow": 45}, ()
        )
        == {}
    )


def flow_options(form: dict[str, Any], key: str) -> list[str]:
    """The options of a select field of the form."""
    for marker, selector in form["data_schema"].schema.items():
        if str(marker) == key:
            return list(selector.config["options"])
    raise KeyError(key)


async def test_the_floor_question_left_empty_is_refused_and_nothing_is_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    answers = OTHER | {"has_mixer": "no", "water_choice": "main_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    assert result["errors"] == {"unmixed_underfloor": "underfloor_answer_missing"}
    assert options_of(hass, entry_id) == options
    for wrong in ("maybe", "dont_know", True, ["yes"]):  # "I don't know" is not offered
        with pytest.raises(InvalidData):
            await answer(hass, result, answers | {"unmixed_underfloor": wrong})
    assert options_of(hass, entry_id) == options


async def test_a_floor_said_to_be_fed_needs_water_of_its_own_and_its_highest_water(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """ "Yes": the main curve is the radiators' — refused; the highest water is required, as for a
    marked floor; the curve starts from underfloor heating's slope, 0.5, and the floor's water is
    told once. Nothing is stored before the save."""
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    base = OTHER | {"has_mixer": "no", "unmixed_underfloor": "yes"}
    result = await walk(
        hass, await open_circuit(hass, entry_id, 2), base | {"water_choice": "main_curve"}
    )
    assert result["errors"] == {"water_choice": "floor_needs_own_water"}
    own = base | {"water_choice": "own_curve"}
    result = await answer(hass, result, own)
    assert result["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    assert options_of(hass, entry_id) == options
    result = await answer(hass, result, own | {"max_flow": 45})
    result = await confirmed(hass, result, own | {"max_flow": 45}, FLOOR_OWN_WATER)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["unmixed_underfloor"] == "yes"
    assert stored["max_flow"] == 45
    assert stored["water_slope"] == DEFAULT_SLOPE_UNDERFLOOR == 0.5
    [_, read] = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert read.max_flow == 45


async def test_a_fixed_water_of_a_floor_said_to_be_fed_is_kept_and_needs_its_highest_water(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER))
    base = OTHER | {"has_mixer": "no", "unmixed_underfloor": "yes", "water_choice": "fixed"}
    result = await walk(
        hass, await open_circuit(hass, entry_id, 2), base | {"water_temperature": 35}
    )
    assert result["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    answers = base | {"water_temperature": 35, "max_flow": 40}
    result = await confirmed(hass, await answer(hass, result, answers), answers, FLOOR_OWN_WATER)
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_temperature"] == 35


async def test_without_a_floor_the_highest_water_is_optional_and_stored_when_entered(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """ "No": the field is shown with its effect, and may stay empty — then nothing caps the boiler
    for this circuit (the page and the controller's tests say what an empty field means)."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER))
    answers = OTHER | NO_FLOOR | {"water_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert (stored["unmixed_underfloor"], "max_flow" in stored) == ("no", False)
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers | {"max_flow": 48})
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["max_flow"] == 48


def test_a_stored_mixer_and_water_without_the_floors_answer_block_control(
    entities: dict[str, str],
) -> None:
    """A house saved before the question: the circuit is blocked until it is answered; its form
    asks it with no answer shown. Answered either way, or with a mixer, it blocks nothing."""
    stored = OTHER | {"has_mixer": "no", "water_choice": "main_curve"}
    options = house(entities, STRAIGHT | {"water_choice": "main_curve"}, stored)
    assert "underfloor_not_answered" in (flow.options_blockers(options) or [])
    assert default(peek(entities, options, 2), "unmixed_underfloor") is None
    for kept in (
        stored | {"unmixed_underfloor": "no"},
        OTHER | {"has_mixer": "yes", "water_choice": "main_curve"},
        OTHER | {"has_mixer": "no"},  # the water not answered: not asked yet
    ):
        found = flow.options_blockers(
            house(entities, STRAIGHT | {"water_choice": "main_curve"}, kept)
        )
        assert "underfloor_not_answered" not in (found or [])


async def test_a_circuit_with_its_floor_answered_saves_with_no_question_more(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The stored "no" is shown again, and the same answer saves at once: nothing blocks."""
    answered = OTHER | NO_FLOOR | {"water_choice": "main_curve"}
    entry_id = await entry_with(
        hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, answered)
    )
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "unmixed_underfloor") == "no"
    result = await answer(hass, result, answered)
    await saved(hass, result)  # an answered circuit saves with no question
    assert circuit_of(hass, entry_id, 2)["unmixed_underfloor"] == "no"


# --- the water temperature's bounds, by kind ---------------------------------------------------


def test_the_fixed_water_of_other_automation_goes_to_90_and_the_others_to_70(
    entities: dict[str, str],
) -> None:
    other = OTHER | NO_FLOOR | {"water_choice": "fixed"}
    straight = STRAIGHT | {"water_choice": "fixed"}
    valve = FIXED_VALVE | {"water_choice": "fixed"}
    for circuit, high in ((other, 90), (straight, 70), (valve, 70)):
        options = house(entities, STRAIGHT, circuit)
        found = field(peek(entities, options, 2, circuit), "water_temperature")
        assert (found["min"], found["max"]) == (20, high), circuit["control"]


async def test_the_bounds_hold_in_the_form_at_both_ends(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """90 is taken by other automation, 91 and 19 are not; 71 is not taken by the others."""
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    other = OTHER | NO_FLOOR | {"water_choice": "fixed"}
    for value in (91, 19, 150):
        result = await walk(hass, await open_circuit(hass, entry_id, 2), other)  # asks its water
        with pytest.raises(InvalidData):
            await answer(hass, result, other | {"water_temperature": value})
        await hass.async_block_till_done()
    assert options_of(hass, entry_id) == options
    for value in (85, 90):
        result = await walk(hass, await open_circuit(hass, entry_id, 2), other)
        await saved(hass, await answer(hass, result, other | {"water_temperature": value}))
        assert circuit_of(hass, entry_id, 2)["water_temperature"] == value
    # The others stop at 70.
    straight = STRAIGHT | {"water_choice": "fixed"}
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    result = await walk(hass, await open_circuit(hass, entry_id, 2), straight)
    with pytest.raises(InvalidData):
        await answer(hass, result, straight | {"water_temperature": 71})
    await saved(hass, await answer(hass, result, straight | {"water_temperature": 70}))


async def test_the_bounds_are_in_the_users_unit_by_kind(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """194 °F (90 °C) for other automation, 158 °F (70 °C) for the others; 176 °F is 80 °C."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, OTHER))
    hass.config.units = US_CUSTOMARY_SYSTEM
    other = OTHER | NO_FLOOR | {"water_choice": "fixed"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), other)
    found = field(result, "water_temperature")
    assert (found["min"], found["max"], found["unit_of_measurement"]) == (68, 194, "°F")
    await saved(hass, await answer(hass, result, other | {"water_temperature": 176}))
    assert circuit_of(hass, entry_id, 2)["water_temperature"] == pytest.approx(80.0)
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    straight = STRAIGHT | {"water_choice": "fixed"}
    result = await answer(hass, await open_circuit(hass, entry_id, 2), straight)
    assert field(result, "water_temperature")["max"] == 158
    with pytest.raises(InvalidData):
        await answer(hass, result, straight | {"water_temperature": 176})


async def test_a_kind_changed_drops_a_fixed_water_too_high_for_the_new_kind(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Other automation's fixed 85 °C, the circuit now a straight one: 85 is out of its 20 to 70
    and is not offered, nor kept — the water is asked again and nothing is stored meanwhile."""
    hot = OTHER | NO_FLOOR | {"water_choice": "fixed", "water_temperature": 85}
    first = STRAIGHT | {"water_choice": "main_curve"}  # answered: nothing else blocks the save
    options = house(entities, first, hot)
    entry_id = await entry_with(hass, options)
    answers = STRAIGHT | {"water_choice": "fixed"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), answers)
    assert default(result, "water_temperature") is None
    assert result["errors"] == {"water_temperature": "water_temperature_missing"}
    assert options_of(hass, entry_id) == options
    result = await answer(hass, result, answers | {"water_temperature": 60})
    await saved(hass, result)
    assert circuit_of(hass, entry_id, 2)["water_temperature"] == 60
    # The same fixed water within the new kind's bounds stays offered.
    fair = OTHER | NO_FLOOR | {"water_choice": "fixed", "water_temperature": 65}
    result = await walk(
        hass,
        await open_circuit(hass, await entry_with(hass, house(entities, first, fair)), 2),
        answers,
    )
    assert default(result, "water_temperature") == 65


# --- the answers a change of kind or of the mixer leaves hidden --------------------------------


async def test_the_floor_and_water_answers_go_with_the_mixer_that_is_no_more(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """No mixer, a floor said to be fed: now a mixer is behind it. The floor question is no more
    asked, and its old "yes" is not kept — it would feed a floor nobody can see. Control reads
    the saved circuit with no refusal."""
    before = OTHER | {
        "has_mixer": "no",
        "unmixed_underfloor": "yes",
        "water_choice": "own_curve",
        "water_slope": 0.5,
        "max_flow": 45,
    }
    entry_id = await entry_with(
        hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, before)
    )
    mixed = OTHER | {"has_mixer": "yes", "water_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), mixed)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["has_mixer"] == "yes"
    assert "unmixed_underfloor" not in stored
    options = options_of(hass, entry_id)
    assert "underfloor_not_answered" not in (flow.options_blockers(options) or [])
    [_, read] = EntryConfig.from_options(options).installation.circuits
    assert read.has_mixer is True


async def test_the_answers_of_other_automation_go_when_the_circuit_changes_kind(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Other automation's mixer, floor and fixed water, the circuit now a fixed thermostatic
    valve: its mixer and its floor answer are no more asked and none stands beside the new
    kind; control does not refuse what the form accepted."""
    before = OTHER | {
        "has_mixer": "no",
        "unmixed_underfloor": "yes",
        "water_choice": "own_curve",
        "water_slope": 0.5,
        "max_flow": 45,
    }
    entry_id = await entry_with(
        hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, before)
    )
    valve = FIXED_VALVE | {"water_choice": "main_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id, 2), valve)
    await saved(hass, result)
    stored = circuit_of(hass, entry_id, 2)
    assert stored["control"] == "passive_fixed"
    assert not {"has_mixer", "unmixed_underfloor"} & set(stored)
    options = options_of(hass, entry_id)
    assert "underfloor_not_answered" not in (flow.options_blockers(options) or [])
    [_, read] = EntryConfig.from_options(options).installation.circuits
    assert (read.has_mixer, read.water_choice.value) == (None, "main_curve")


# --- not a number: refused in every new field, never stored ------------------------------------

NOT_FINITE = [float("nan"), float("inf"), float("-inf"), "nan", "inf", "-inf"]


@pytest.mark.parametrize("wrong", NOT_FINITE, ids=repr)
@pytest.mark.parametrize("key", ["water_temperature", "water_excess"])
async def test_a_value_that_is_no_number_is_refused_in_the_valves_form(
    hass: HomeAssistant, entities: dict[str, str], key: str, wrong: Any
) -> None:
    options = house(entities, STRAIGHT, FIXED_VALVE)
    entry_id = await entry_with(hass, options)
    answers = FIXED_VALVE | {"water_choice": "fixed", "water_temperature": 40}
    result = await answer(hass, await open_circuit(hass, entry_id, 2), answers)
    with pytest.raises(InvalidData) as err:
        await answer(hass, result, answers | {key: wrong})
    assert {str(name) for name in err.value.schema_errors} == {key}
    await hass.async_block_till_done()
    assert options_of(hass, entry_id) == options


@pytest.mark.parametrize("wrong", NOT_FINITE, ids=repr)
@pytest.mark.parametrize("key", ["water_temperature", "max_flow"])
async def test_a_value_that_is_no_number_is_refused_in_the_form_of_other_automation(
    hass: HomeAssistant, entities: dict[str, str], key: str, wrong: Any
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry_id = await entry_with(hass, options)
    answers = OTHER | NO_FLOOR | {"water_choice": "fixed", "water_temperature": 50, "max_flow": 60}
    asked = {k: v for k, v in answers.items() if k != "water_temperature"}  # stops, asking it
    result = await walk(hass, await open_circuit(hass, entry_id, 2), asked)
    assert "max_flow" in shown(result)
    with pytest.raises(InvalidData) as err:
        await answer(hass, result, answers | {key: wrong})
    assert {str(name) for name in err.value.schema_errors} == {key}
    await hass.async_block_till_done()
    assert options_of(hass, entry_id) == options


@pytest.mark.parametrize("wrong", NOT_FINITE, ids=repr)
@pytest.mark.parametrize("key", ["floor_temperature", "max_flow"])
async def test_a_value_that_is_no_number_is_refused_in_the_floors_form(
    hass: HomeAssistant, entities: dict[str, str], key: str, wrong: Any
) -> None:
    options = shared(entities)
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    answers = floor | {"floor_choice": "fixed", "floor_temperature": 32}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    assert "floor_temperature" in shown(result)
    with pytest.raises(InvalidData) as err:
        await answer(hass, result, answers | {key: wrong})
    assert {str(name) for name in err.value.schema_errors} == {key}
    await hass.async_block_till_done()
    assert options_of(hass, entry_id) == options


# --- the floor's warning: once for a choice ---------------------------------------------------


async def test_the_floors_warning_is_not_said_again_when_only_another_field_changes(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Asked once per choice: after it, a change of the highest water saves at once; a different
    choice is told again (the choice's own test is above)."""
    options = shared(entities)
    options["control"]["hard_min"] = 35
    entry_id = await entry_with(hass, options)
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 45}
    answers = floor | {"floor_choice": "own_curve"}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    assert result["errors"] == FLOOR_ROOMS_WATER
    assert result["description_placeholders"]["lowest_water"] == "35 °C"  # the lowest in force
    await saved(hass, await answer(hass, result, answers | {"max_flow": 50}))
    assert circuit_of(hass, entry_id)["max_flow"] == 50


# --- Fahrenheit -------------------------------------------------------------------------------


async def test_a_fixed_temperature_is_asked_and_stored_in_the_users_unit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The form shows °F with the bounds converted; 104 °F is stored as 40 °C and shown again as
    104; 60 °F (16 °C) is below the lowest it takes and refused."""
    entry_id = await entry_with(hass, house(entities, STRAIGHT, STRAIGHT))
    hass.config.units = US_CUSTOMARY_SYSTEM
    answers = STRAIGHT | {"water_choice": "fixed"}
    result = await answer(hass, await open_circuit(hass, entry_id, 2), answers)
    found = field(result, "water_temperature")
    assert (found["min"], found["max"], found["unit_of_measurement"]) == (68, 158, "°F")
    with pytest.raises(InvalidData):
        await answer(hass, result, answers | {"water_temperature": 60})
    assert "water_choice" not in circuit_of(hass, entry_id, 2)
    await saved(hass, await answer(hass, result, answers | {"water_temperature": 104}))
    assert circuit_of(hass, entry_id, 2)["water_temperature"] == pytest.approx(40.0)
    result = await open_circuit(hass, entry_id, 2)
    assert default(result, "water_temperature") == pytest.approx(104.0)


async def test_a_floors_fixed_temperature_is_in_the_users_unit_too(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = shared(entities)
    entry_id = await entry_with(hass, options)
    hass.config.units = US_CUSTOMARY_SYSTEM
    both = options["circuits"][0]["zones"]
    floor = STRAIGHT | FLOOR_ON_IT | {"zones": both, "underfloor": [both[0]], "max_flow": 113}
    answers = floor | {"floor_choice": "fixed", "floor_temperature": 86}
    result = await walk(hass, await open_circuit(hass, entry_id), answers)
    await saved(hass, await confirmed(hass, result, answers, FLOOR_ROOMS_WATER))
    stored = circuit_of(hass, entry_id)
    assert stored["floor_temperature"] == pytest.approx(30.0)
    assert stored["max_flow"] == pytest.approx(45.0)


# --- an answer unchanged on the house of one stored before ------------------------------------


async def test_a_value_that_merely_stands_switches_nothing_on(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A temperature or a need left in the settings by an earlier version or a hand edit is no
    choice: the form shows no choice, and saving it unchanged stores none."""
    stands = STRAIGHT | {"water_temperature": 45, "water_slope": 0.9, "floor_temperature": 33}
    options = house(entities, stands, STRAIGHT)
    entry_id = await entry_with(hass, options)
    form = peek(entities, options, 1)
    assert default(form, "water_choice") is None
    result = await walk(hass, await open_circuit(hass, entry_id), stands)
    await saved(hass, result)
    assert circuit_of(hass, entry_id).get("water_choice") is None
    reread = EntryConfig.from_options(options_of(hass, entry_id)).installation.circuits
    assert reread[0].water_choice is None


# --- the texts of the plan's points -----------------------------------------------------------

TRANSLATIONS = Path(flow.__file__).parent / "translations"


def _texts(language: str = "en") -> dict[str, Any]:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))


def test_the_forms_say_what_the_plan_asks_them_to() -> None:
    """R4.3 a limiter that works without the control and without power; R4.6 the 55 °C a floor
    without a mixer may have and the mastic asphalt's limit, a warning that refuses nothing; R4.8
    the heat exchanger's difference and its own limiter; R4.9 a return-limiter loop is no mixing
    valve; Q2 point 1 the lowest water temperature in force — each as a placeholder where it is a
    number, in the options' form."""
    options = _texts()["options"]
    steps, errors = options["step"]["circuit"], options["error"]
    assert "without this control and without power" in errors["floor_own_water"]
    assert "{lowest_water}" in errors["floor_own_water"]
    assert "Submit again" in errors["floor_own_water"]  # a warning, not a refusal
    assert "{hot_floor}" in errors["max_flow_hot_floor"]
    assert "submit again" in errors["max_flow_hot_floor"]
    max_flow = steps["data_description"]["max_flow"]
    assert all(word in max_flow for word in ("{screed_max}", "{asphalt_max}"))
    assert all(word in max_flow for word in ("heat exchanger", "limiter"))
    control = steps["data_description"]["control"]
    assert all(word in control for word in ("RTL", "straight from the boiler"))
    assert "mixer" in steps["data_description"]["has_mixer"]
    floor = steps["data_description"]["floor_choice"]
    assert all(word in floor for word in ("return limiter", "mixer set by hand"))
    other = _texts("pl")["options"]  # the same placeholders in the other language
    assert "{lowest_water}" in other["error"]["floor_own_water"]
    assert "{hot_floor}" in other["error"]["max_flow_hot_floor"]
    assert "{screed_max}" in other["step"]["circuit"]["data_description"]["max_flow"]


def test_the_options_the_tests_build_are_not_the_ones_the_flow_changes() -> None:
    """The helper's own check: a house built twice is two houses."""
    first = house(
        {"living": "climate.a", "bedroom": "climate.b", "flame": "x", "flow": "y"}, STRAIGHT
    )
    second = copy.deepcopy(first)
    second["circuits"][0]["control"] = "separate"
    assert first["circuits"][0]["control"] == "unmixed_shared"


# --- W55, "The fall's own rate": the field of the part "Boiler water temperature" ----------------

FALL = "fall_k_per_min"
MAIN_CURVE = {"id": "main", "control": "unmixed_shared", "water_choice": "main_curve"}
OWN_FLOOR = {
    "id": "floor",
    "control": "unmixed_shared",
    "unmixed_underfloor": "yes",
    "max_flow": 40,
    "water_choice": "fixed",
    "water_temperature": 30,
}
OWN_VALVE = {
    "id": "valve",
    "control": "passive_fixed",
    "fixed_temperature": 35,
    "water_choice": "fixed",
    "water_temperature": 30,  # a fixed choice without its temperature builds no group
}
OWN_OTHER = {
    "id": "other",
    "control": "separate",
    "has_mixer": "yes",
    "water_choice": "fixed",
    "water_temperature": 30,
}
FALL_SHOWN = {
    "a floor of its own water": [MAIN_CURVE, OWN_FLOOR],
    "a fixed valve of its own water": [MAIN_CURVE, OWN_VALVE],
    "other automation answered for": [MAIN_CURVE, OWN_OTHER],
    "a circuit behind a mixing valve the plugin runs": [
        MAIN_CURVE,
        {"id": "mix", "control": "mixing_valve"},
    ],
}
FALL_HIDDEN = {
    "one circuit": [{"id": "main"}],
    "the main curve everywhere": [MAIN_CURVE, MAIN_CURVE | {"id": "second"}],
}
SECOND_CIRCUIT = {
    "id": "ch2",
    "control": "through_boiler",
    "water_choice": "fixed",
    "water_temperature": 33,
}


def curve_options(
    circuits: list[dict[str, Any]], connection: str | None = None, **control: Any
) -> dict[str, Any]:
    control = {"write_path": "opentherm_gw"} | control  # with none the part has only its caps
    options: dict[str, Any] = {"level": "advanced", "circuits": circuits, "control": control}
    if connection is not None:
        options["boiler"] = {"connection": connection}
    return options


def curve_form(
    circuits: list[dict[str, Any]], connection: str | None = None, **control: Any
) -> Any:
    return flow.control_curve_schema(curve_options(circuits, connection, **control))


def fall_marker(schema: Any) -> Any:
    return next((m for m in schema.schema if str(m) == FALL), None)


@pytest.mark.parametrize("where", list(FALL_SHOWN))
def test_the_fall_rate_is_asked_where_a_circuit_has_water_of_its_own(where: str) -> None:
    schema = curve_form(FALL_SHOWN[where])
    marker = fall_marker(schema)
    assert marker is not None
    config = schema.schema[marker].config
    assert (config["min"], config["max"], config["step"]) == (0.1, 10, 0.1)
    assert isinstance(marker, vol.Optional)  # empty is allowed: the ramp's rate
    assert schema({"hard_min": 25}).get(FALL) is None  # nothing entered, nothing stored


@pytest.mark.parametrize("where", list(FALL_HIDDEN))
def test_the_fall_rate_is_not_asked_where_no_circuit_has_water_of_its_own(where: str) -> None:
    assert fall_marker(curve_form(FALL_HIDDEN[where])) is None


def test_the_fall_rate_is_not_asked_on_a_relay_whatever_the_circuits() -> None:
    relay = curve_form(FALL_SHOWN["a floor of its own water"], write_path="relay")
    assert fall_marker(relay) is None


def test_the_fall_rate_is_not_asked_for_a_second_circuit_the_boiler_mixes_over_esphome_alone() -> (
    None
):
    """Its water is a value of its own, not the boiler's; over EMS-ESP the circuit is a mixed one
    beside the main curve's and the field is asked."""
    circuits = [MAIN_CURVE, SECOND_CIRCUIT]
    assert fall_marker(curve_form(circuits, "esphome")) is None
    assert fall_marker(curve_form(circuits, "ems_esp")) is not None


WRONG_STORED = ["fast", "", "4 K", 0, 0.0, -1, 99, 10.1, math.nan, math.inf, True, [4]]


@pytest.mark.parametrize("wrong", WRONG_STORED)
def test_a_wrong_stored_fall_rate_shows_the_field_offered_empty(wrong: object) -> None:
    """Control is off for it (its repair), so the form must still ask it: to be entered again or
    left empty."""
    marker = fall_marker(curve_form(FALL_SHOWN["a floor of its own water"], **{FALL: wrong}))
    assert marker is not None
    assert marker.description is None  # nothing suggested


@pytest.mark.parametrize("value", [0.1, 4.5, 10])
def test_a_good_stored_fall_rate_is_offered_back(value: float) -> None:
    marker = fall_marker(curve_form(FALL_SHOWN["a floor of its own water"], **{FALL: value}))
    assert marker.description == {"suggested_value": value}


@pytest.mark.parametrize("wrong", [*WRONG_STORED, 4.0])
def test_saving_the_fall_rate_empty_removes_the_key(wrong: object) -> None:
    options = curve_options(FALL_SHOWN["a floor of its own water"], **{FALL: wrong})
    flow.apply_control_curve(options, {"hard_min": 25})
    assert FALL not in options["control"]
    assert options["control"]["hard_min"] == 25
    emptied = curve_options(FALL_SHOWN["a floor of its own water"], **{FALL: 4.0})
    flow.apply_control_curve(emptied, {"hard_min": 25, FALL: ""})
    assert FALL not in emptied["control"]


@pytest.mark.parametrize("wrong", WRONG_STORED)
def test_saving_a_new_fall_rate_replaces_a_wrong_stored_one(wrong: object) -> None:
    options = curve_options(FALL_SHOWN["a floor of its own water"], **{FALL: wrong})
    flow.apply_control_curve(options, {"hard_min": 25, FALL: 2.5})
    assert options["control"][FALL] == 2.5


@pytest.mark.parametrize("stored", [4.0, "fast", math.nan, 0, 99])
@pytest.mark.parametrize("where", list(FALL_HIDDEN))
def test_a_stored_fall_rate_that_is_hidden_survives_a_save_of_the_form(
    where: str, stored: object
) -> None:
    options = curve_options(FALL_HIDDEN[where], **{FALL: stored})
    assert fall_marker(flow.control_curve_schema(options)) is None
    flow.apply_control_curve(options, {"hard_min": 25})
    assert repr(options["control"][FALL]) == repr(stored)  # kept as stored, not read, not judged
    flow.apply_control_curve(options, {"hard_min": 25, FALL: 7.0})  # a stray answer: not taken
    assert repr(options["control"][FALL]) == repr(stored)


def test_a_stored_fall_rate_on_a_relay_or_over_esphome_alone_survives_a_save() -> None:
    relay = curve_options(FALL_SHOWN["a floor of its own water"], write_path="relay", **{FALL: 4.0})
    flow.apply_control_curve(relay, {"hard_min": 25})
    assert relay["control"][FALL] == 4.0
    esphome = curve_options([MAIN_CURVE, SECOND_CIRCUIT], "esphome", **{FALL: "fast"})
    flow.apply_control_curve(esphome, {"hard_min": 25})
    assert esphome["control"][FALL] == "fast"


@pytest.mark.parametrize("value", [0.1, 0.5, 1, 4.5, 10])
def test_a_fall_rate_in_bounds_is_taken(value: float) -> None:
    taken = curve_form(FALL_SHOWN["a floor of its own water"])({"hard_min": 25, FALL: value})
    assert taken[FALL] == value


@pytest.mark.parametrize(
    "wrong",
    [0, 0.0, -1, -0.1, 0.09, 10.1, 100, "fast", "", "4 K", math.nan, math.inf, -math.inf, [4]],
)
def test_a_fall_rate_out_of_bounds_or_no_number_is_refused(wrong: object) -> None:
    schema = curve_form(FALL_SHOWN["a floor of its own water"])
    with pytest.raises(vol.Invalid):
        schema({"hard_min": 25, FALL: wrong})


def test_the_fall_rate_is_a_setting_of_the_part_without_a_default_or_a_reset() -> None:
    """The journal names its unit (K/min) and the part it is set in; restoring the defaults
    leaves it as it is (the plan: not in ``CONTROL_ADVANCED_KEYS``)."""
    assert FALL not in flow.CONTROL_ADVANCED_KEYS
    setting = flow.SETTING_BY_FIELD[f"control.{FALL}"]
    assert (setting.step, setting.unit, setting.default) == ("control_curve", "K/min", None)
    assert flow.SETTING_UNITS[f"control.{FALL}"] == "K/min"
