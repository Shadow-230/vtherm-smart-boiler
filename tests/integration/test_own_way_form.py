"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, R8, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-wave2.md``, 4.3): a circuit run by other automation that
asks by an entity has the tick "Has its own way for the water" (``own_way``), off at first, under
its request entity — on every VT —, and with the tick the optional entity "Its way is open"
(``own_way_entity``: a ``binary_sensor``, ``switch``, ``input_boolean`` or ``valve``). Unticked or
hidden, what is stored stays, unused. An entity the options name is followed when it is renamed and
named when it is removed.

Written from the plan and the contract, not from the code.
"""

# ruff: noqa: F811
from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from . import control_chain
from .harness import FakeBoiler, FakeZones
from .test_config_flow import (
    circuits_of,
    create_entry,
    entities,  # noqa: F401
    open_circuit,
    options_step,
)
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OWN_WAY = "own_way"
OWN_WAY_ENTITY = "own_way_entity"
ASKS = "input_boolean.tank_asks"
WAY = "binary_sensor.tank_way"
ALLOWED = ["binary_sensor", "switch", "input_boolean", "valve"]
OTHER_DOMAINS = ["sensor", "number", "input_number", "light", "climate", "select", "weather"]


def fields(result: dict[str, Any]) -> set[str]:
    return {str(marker) for marker in result["data_schema"].schema}


async def separate(hass: HomeAssistant, entry_id: str, **answers: Any) -> dict[str, Any]:
    """The circuit's form with its type answered "other automation" (the type reveals its
    fields), then ``answers`` given — each as the form shows it, shown again as it reveals more."""
    result = await open_circuit(hass, entry_id)
    manager = hass.config_entries.options
    if control_chain.form_values(result).get("control") != "separate":
        result = await manager.async_configure(
            result["flow_id"], control_chain.form_values(result) | {"control": "separate"}
        )
    given: set[str] = set()
    while result["type"] is FlowResultType.FORM and not result.get("errors"):
        now = (set(answers) & fields(result)) - given
        if not now:  # nothing more to answer: the form as it stands
            break
        given |= now
        sent = control_chain.form_values(result) | {key: answers[key] for key in now}
        result = await manager.async_configure(result["flow_id"], sent)
    return result


async def saved_circuit(
    hass: HomeAssistant, entry_id: str, **answers: Any
) -> tuple[bool, dict[str, Any]]:
    """Whether the circuit's form took ``answers`` and saved them, and the last answer."""
    manager = hass.config_entries.options
    try:
        result = await separate(hass, entry_id, **answers)
        for _ in range(3):
            if result["type"] is FlowResultType.FORM and not result.get("errors"):
                result = await manager.async_configure(
                    result["flow_id"], control_chain.form_values(result) | answers
                )
    except InvalidData:
        for flow in manager.async_progress():
            manager.async_abort(flow["flow_id"])
        return False, {}
    if result["type"] is FlowResultType.MENU:
        result = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        for flow in manager.async_progress():
            manager.async_abort(flow["flow_id"])
        return False, result
    await hass.async_block_till_done()
    return True, result


# --- shown and hidden -------------------------------------------------------------------------


async def test_the_tick_is_hidden_until_the_circuit_is_run_by_other_automation(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry_id = await create_entry(hass, entities, "simple")
    result = await open_circuit(hass, entry_id)
    assert not {OWN_WAY, OWN_WAY_ENTITY} & fields(result)
    abort(hass)


async def test_the_tick_is_hidden_until_a_request_entity_is_given(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    result = await separate(hass, entry_id)
    assert "request_entity" in fields(result)
    assert OWN_WAY not in fields(result)
    assert OWN_WAY_ENTITY not in fields(result)
    abort(hass)


async def test_the_tick_shows_off_once_a_request_entity_is_given(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    result = await separate(hass, entry_id, request_entity=ASKS)
    assert OWN_WAY in fields(result)
    assert control_chain.form_values(result)[OWN_WAY] is False  # off at first
    assert OWN_WAY_ENTITY not in fields(result)  # the entity waits for the tick
    abort(hass)


async def test_the_ticks_entity_is_shown_once_it_is_ticked(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    result = await separate(hass, entry_id, request_entity=ASKS, **{OWN_WAY: True})
    assert {OWN_WAY, OWN_WAY_ENTITY} <= fields(result)
    assert control_chain.form_values(result)[OWN_WAY] is True
    abort(hass)


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_tick_is_on_both_levels(
    hass: HomeAssistant, entities: dict[str, str], level: str
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, level)
    result = await separate(hass, entry_id, request_entity=ASKS)
    assert OWN_WAY in fields(result)
    abort(hass)


# --- saving ----------------------------------------------------------------------------


async def test_ticked_with_an_entity_both_are_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    hass.states.async_set(WAY, "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, _ = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: WAY}
    )
    assert taken
    circuit = circuits_of(hass, entry_id)[0]
    assert circuit["request_entity"] == ASKS
    assert circuit[OWN_WAY] is True
    assert circuit[OWN_WAY_ENTITY] == WAY


async def test_ticked_without_an_entity_stores_the_tick_alone(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, _ = await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: True})
    assert taken
    circuit = circuits_of(hass, entry_id)[0]
    assert circuit[OWN_WAY] is True
    assert not circuit.get(OWN_WAY_ENTITY)


async def test_unticked_the_entity_stored_stays_and_is_not_asked(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Unticked or hidden: the entity stored stays, unused — the user may tick it again later."""
    hass.states.async_set(ASKS, "off")
    hass.states.async_set(WAY, "off")
    entry_id = await create_entry(hass, entities, "simple")
    assert (
        await saved_circuit(
            hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: WAY}
        )
    )[0]
    taken, _ = await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: False})
    assert taken
    circuit = circuits_of(hass, entry_id)[0]
    assert circuit[OWN_WAY] is False
    assert circuit[OWN_WAY_ENTITY] == WAY
    result = await open_circuit(hass, entry_id)
    assert OWN_WAY in fields(result)
    assert OWN_WAY_ENTITY not in fields(result)
    abort(hass)


async def test_the_tick_and_entity_stored_are_shown_as_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    hass.states.async_set(WAY, "off")
    entry_id = await create_entry(hass, entities, "simple")
    await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: WAY})
    result = await open_circuit(hass, entry_id)
    values = control_chain.form_values(result)
    assert values["control"] == "separate"
    assert values[OWN_WAY] is True
    assert values[OWN_WAY_ENTITY] == WAY
    abort(hass)


async def test_the_circuit_saved_unchanged_changes_nothing(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    hass.states.async_set(WAY, "off")
    entry_id = await create_entry(hass, entities, "simple")
    await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: WAY})
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    before = copy.deepcopy(dict(entry.options))
    taken, _ = await saved_circuit(hass, entry_id)
    assert taken
    assert dict(entry.options) == before


async def test_a_circuit_of_another_type_keeps_the_tick_and_entity_hidden_and_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    hass.states.async_set(WAY, "off")
    entry_id = await create_entry(hass, entities, "simple")
    await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: WAY})
    result = await open_circuit(hass, entry_id)
    manager = hass.config_entries.options
    result = await manager.async_configure(
        result["flow_id"], control_chain.form_values(result) | {"control": "unmixed_shared"}
    )
    assert not {OWN_WAY, OWN_WAY_ENTITY} & fields(result)
    result = await manager.async_configure(
        result["flow_id"], control_chain.form_values(result) | {"unmixed_underfloor": "no"}
    )
    assert result["type"] is FlowResultType.MENU, result
    await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    circuit = circuits_of(hass, entry_id)[0]
    assert circuit["control"] == "unmixed_shared"
    assert (circuit[OWN_WAY], circuit[OWN_WAY_ENTITY]) == (True, WAY)


# --- every allowed kind, and what is not ----------------------------------------------------------


@pytest.mark.parametrize("domain", ALLOWED)
async def test_an_entity_of_every_allowed_domain_is_taken(
    hass: HomeAssistant, entities: dict[str, str], domain: str
) -> None:
    hass.states.async_set(ASKS, "off")
    way = f"{domain}.tank_way"
    hass.states.async_set(way, "closed" if domain == "valve" else "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, result = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: way}
    )
    assert taken, result.get("errors")
    assert circuits_of(hass, entry_id)[0][OWN_WAY_ENTITY] == way


@pytest.mark.parametrize("domain", OTHER_DOMAINS)
async def test_an_entity_of_another_domain_is_refused_on_its_field(
    hass: HomeAssistant, entities: dict[str, str], domain: str
) -> None:
    hass.states.async_set(ASKS, "off")
    way = f"{domain}.tank_way"
    hass.states.async_set(way, "off")
    entry_id = await create_entry(hass, entities, "simple")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    before = copy.deepcopy(dict(entry.options))
    taken, result = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: way}
    )
    assert not taken
    if result:  # the form's own refusal names the field; Home Assistant's check of the entity
        assert OWN_WAY_ENTITY in result["errors"]  # needs no form
    assert dict(entry.options) == before


@pytest.mark.parametrize("wrong", ["not an entity", "binary_sensor", "", 5, ["binary_sensor.x"]])
async def test_an_entity_that_is_no_entity_id_is_refused_or_taken_as_none(
    hass: HomeAssistant, entities: dict[str, str], wrong: Any
) -> None:
    """Wrong input: text that is no ID, a number, a list: never stored as the way's entity."""
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, _ = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: wrong}
    )
    circuit = circuits_of(hass, entry_id)[0]
    if taken:
        assert not circuit.get(OWN_WAY_ENTITY)
    else:
        assert circuit.get(OWN_WAY_ENTITY) in (None, "")


async def test_the_same_entity_as_the_request_is_no_crash(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Mixed up: its way is open read from the entity that asks. The form answers as it
    decides — refused on the field or taken —, and never raises."""
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, result = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: ASKS}
    )
    if not taken and result:
        assert OWN_WAY_ENTITY in result["errors"]


async def test_a_way_that_is_the_boilers_own_signal_is_refused_or_taken_without_a_crash(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    taken, result = await saved_circuit(
        hass, entry_id, request_entity=ASKS, **{OWN_WAY: True, OWN_WAY_ENTITY: entities["flame"]}
    )
    if not taken and result:
        assert OWN_WAY_ENTITY in result["errors"]


@pytest.mark.parametrize("wrong", ["yes", "on", 1, [True], {}, None])
async def test_a_tick_that_is_no_boolean_is_never_stored_as_it_came(
    hass: HomeAssistant, entities: dict[str, str], wrong: Any
) -> None:
    """Wrong type: the form refuses it, or stores a real yes/no — never the odd value."""
    hass.states.async_set(ASKS, "off")
    entry_id = await create_entry(hass, entities, "simple")
    await saved_circuit(hass, entry_id, request_entity=ASKS, **{OWN_WAY: wrong})
    stored = circuits_of(hass, entry_id)[0].get(OWN_WAY, False)
    assert stored is True or stored is False


# --- renamed and removed ---------------------------------------------------------------


def tank_house(hass: HomeAssistant, zones: FakeZones, *, ticked: bool = True) -> Any:
    """Two circuits: the rooms', and a tank's, run by other automation, with a way entity the
    entity registry knows."""
    registry = er.async_get(hass)
    way = registry.async_get_or_create(
        "binary_sensor", "test", "tank_way", suggested_object_id="tank_way"
    )
    hass.states.async_set(way.entity_id, "off")
    hass.states.async_set(ASKS, "off")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    living = zones.add("living")
    circuits = [
        {"id": "main", "convectors": [living]},
        {
            "id": "tank",
            "control": "separate",
            "request_entity": ASKS,
            "zones": [],
            OWN_WAY: ticked,
            OWN_WAY_ENTITY: way.entity_id,
        },
    ]
    return entry_for(boiler, zones, circuits=circuits), way.entity_id


@pytest.mark.parametrize("ticked", [True, False])
async def test_a_renamed_way_entity_is_followed_into_the_options(
    hass: HomeAssistant, zones: FakeZones, ticked: bool
) -> None:
    entry, way = tank_house(hass, zones, ticked=ticked)
    await setup(hass, entry)
    er.async_get(hass).async_update_entity(way, new_entity_id="binary_sensor.tank_valve_open")
    await hass.async_block_till_done()
    tank = next(c for c in entry.options["circuits"] if c["id"] == "tank")
    assert tank[OWN_WAY_ENTITY] == "binary_sensor.tank_valve_open"
    assert tank[OWN_WAY] is ticked
    assert tank["request_entity"] == ASKS
    assert entry.state is ConfigEntryState.LOADED


async def test_a_removed_way_entity_is_named_in_a_repair_issue_and_the_plugin_goes_on(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    entry, way = tank_house(hass, zones)
    await setup(hass, entry)
    registry = er.async_get(hass)
    registry.async_remove(way)
    hass.states.async_remove(way)
    await hass.async_block_till_done()
    found = ir.async_get(hass).async_get_issue(DOMAIN, f"entity_removed_{entry.entry_id}_{way}")
    assert found is not None
    assert found.translation_key == "entity_removed"
    placeholders = found.translation_placeholders or {}
    assert placeholders["entity"] == way
    assert OWN_WAY_ENTITY in placeholders["field"]
    assert entry.state is ConfigEntryState.LOADED


async def test_an_entity_kept_unused_is_named_when_removed_too(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    entry, way = tank_house(hass, zones, ticked=False)
    await setup(hass, entry)
    registry = er.async_get(hass)
    registry.async_remove(way)
    hass.states.async_remove(way)
    await hass.async_block_till_done()
    issue_id = f"entity_removed_{entry.entry_id}_{way}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None


async def test_the_way_entity_absent_from_the_states_is_no_crash_at_setup(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Missing: the entity has no state at all (not yet loaded): the entry sets up."""
    entry, way = tank_house(hass, zones)
    hass.states.async_remove(way)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED


def abort(hass: HomeAssistant) -> None:
    manager = hass.config_entries.options
    for flow in manager.async_progress():
        manager.async_abort(flow["flow_id"])


# Used only to keep the two helpers of the setup's options in one import.
_ = options_step
