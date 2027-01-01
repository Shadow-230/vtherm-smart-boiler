"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, R8, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-wave2.md``, sections 1 and 4.1): a circuit run by other
automation that asks by an entity may be ticked "Has its own way for the water" (``own_way``) and
may name an entity "Its way is open" (``own_way_entity``) — as the options store them, as control
reads them, and what a wrong or mixed-up stored value does.

Written from the plan and the contract, not from the code. The tick counts only where the circuit
asks by an entity; the entity only with the tick. A tick that is no yes or no is no tick (a log
line, no crash); an entity stored without the tick stays, unused, and is still followed in a
rename. Nothing here may raise.
"""

from __future__ import annotations

import copy
import logging
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import (
    OWN_WAY,
    OWN_WAY_ENTITY,
    EntryConfig,
    named_entities,
    rename_entity,
)
from custom_components.vtherm_smart_boiler.config_flow import options_blockers

CONTROL = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 1.0},
    "vt_boiler_helper": "input_boolean.vt_central_boiler",
}
WAY = "binary_sensor.tank_valve_open"
ASKS = "binary_sensor.tank_asks"


def house(*circuits: dict[str, Any], control: dict[str, Any] | None = None) -> dict[str, Any]:
    main = {"id": "main", "zones": ["climate.a"], "unmixed_underfloor": "no"}
    return {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "boiler": {"class": "flow_setpoint"},
        "circuits": [main, *circuits],
        "control": CONTROL if control is None else control,
    }


def tank(**item: Any) -> dict[str, Any]:
    """A circuit run by other automation that asks by an entity, with ``item`` over it."""
    return {"id": "tank", "control": "separate", "request_entity": ASKS, "zones": []} | item


def read(*circuits: dict[str, Any]) -> EntryConfig:
    return EntryConfig.from_options(house(*circuits))


def other(config: EntryConfig, circuit_id: str = "tank") -> Any:
    (found,) = [
        o for o in config.control.loop.control.other_automation if o.circuit_id == circuit_id
    ]
    return found


# --- the keys -------------------------------------------------------------------------------------


def test_the_two_keys_are_the_plans() -> None:
    assert OWN_WAY == "own_way"
    assert OWN_WAY_ENTITY == "own_way_entity"


# --- ticked, and the entity -----------------------------------------------------------------------


def test_nothing_stored_is_not_ticked_and_has_no_entity() -> None:
    """An entry from before W61: no tick, no entity — the circuit is held as the rooms are."""
    config = read(tank())
    found = other(config)
    assert found.requests is True
    assert found.own_way is False
    assert found.way_told is False
    assert config.circuit_way_entities == {}
    assert config.installation.circuits[1].own_way is False


def test_ticked_without_an_entity_has_its_own_way_and_no_entity_to_tell_it() -> None:
    config = read(tank(**{OWN_WAY: True}))
    found = other(config)
    assert (found.own_way, found.way_told) == (True, False)
    assert config.circuit_way_entities == {}
    assert config.installation.circuits[1].own_way is True


def test_ticked_with_an_entity_names_it_and_is_told_by_it() -> None:
    config = read(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}))
    found = other(config)
    assert (found.own_way, found.way_told) == (True, True)
    assert config.circuit_way_entities == {"tank": WAY}


def test_the_entity_is_followed_and_named_beside_the_circuits_other_entities() -> None:
    """Lists of ``config.py``: the entities the entry follows, and those beside control (a
    read-back may not be one)."""
    config = read(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}))
    assert WAY in config.watched_entities
    assert ASKS in config.watched_entities
    assert WAY in config.entities_beside_control


@pytest.mark.parametrize("stored", [False, None])
def test_an_entity_stored_without_the_tick_stays_and_is_unused(stored: Any) -> None:
    """ "Unticked or hidden: the entity stored stays, unused": no way entity for control, not
    followed for changes — and the options keep it."""
    item = tank(**{OWN_WAY: stored, OWN_WAY_ENTITY: WAY})
    config = read(item)
    found = other(config)
    assert (found.own_way, found.way_told) == (False, False)
    assert config.circuit_way_entities == {}
    assert WAY not in config.watched_entities
    assert item[OWN_WAY_ENTITY] == WAY


def test_an_entity_stored_with_no_tick_key_at_all_is_unused() -> None:
    config = read(tank(**{OWN_WAY_ENTITY: WAY}))
    found = other(config)
    assert (found.own_way, found.way_told) == (False, False)
    assert config.circuit_way_entities == {}


@pytest.mark.parametrize("entity", ["", None, [], {}])
def test_an_entity_left_empty_is_no_entity(entity: Any) -> None:
    """Missing input: the tick stands, and nothing names a way."""
    config = read(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: entity}))
    found = other(config)
    assert found.own_way is True
    assert found.way_told is False
    assert config.circuit_way_entities == {}


@pytest.mark.parametrize("entity", [5, ["binary_sensor.x"], True])
def test_an_entity_that_is_no_entity_id_still_makes_the_request_wait(entity: Any) -> None:
    """Wrong input, a hand edit: the way is to be checked and cannot be read, so the circuit does
    not pass the guard unseen — the more cautious reading, as of an entity that is gone."""
    config = read(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: entity}))
    found = other(config)
    assert found.own_way is True
    assert found.way_told is True
    assert set(config.circuit_way_entities) == {found.circuit_id}


# --- a tick that is no yes or no ------------------------------------------------------------------


@pytest.mark.parametrize(
    "stored", ["yes", "true", "on", "no", "false", 1, 0, 2.5, [True], {"a": 1}]
)
def test_a_tick_that_is_no_yes_or_no_is_no_tick_and_no_crash(
    stored: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """A stored "true" as text or a number is not a yes or no: not read as either. The circuit is
    held as the rooms are — the more cautious choice —, its entity unused, a line in the log."""
    caplog.set_level(logging.DEBUG)
    config = read(tank(**{OWN_WAY: stored, OWN_WAY_ENTITY: WAY}))
    found = other(config)
    assert (found.own_way, found.way_told) == (False, False)
    assert config.circuit_way_entities == {}
    assert config.installation.circuits[1].own_way is False
    told = [
        r
        for r in caplog.records
        if r.name.startswith("custom_components.vtherm_smart_boiler")
        and "own" in r.getMessage().lower()
    ]
    assert told  # a line in the log says the tick was not read


# --- where the tick counts ------------------------------------------------------------------------


def test_a_tick_on_a_circuit_that_asks_only_through_its_rooms_does_not_pass() -> None:
    """R8: "a circuit that asks only through its rooms has no tick and does not pass": the tick
    stored there, and an entity with it, are kept and unused."""
    item = tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}) | {"zones": ["climate.b"]}
    del item["request_entity"]
    config = read(item)
    found = other(config)
    assert found.requests is False
    assert not (found.requests and found.own_way)
    assert found.way_told is False
    assert config.circuit_way_entities == {}
    assert WAY not in config.watched_entities


@pytest.mark.parametrize(
    "kind", [{"control": "unmixed_shared"}, {"control": "passive_fixed", "fixed_temperature": 40}]
)
def test_a_tick_on_another_kind_of_circuit_is_kept_and_unused(kind: dict[str, Any]) -> None:
    item = {"id": "fixed", "zones": ["climate.b"], OWN_WAY: True, OWN_WAY_ENTITY: WAY} | kind
    config = read(item)
    assert config.circuit_way_entities == {}
    assert [o.circuit_id for o in config.control.loop.control.other_automation] == []
    assert WAY not in config.watched_entities


def test_two_circuits_each_their_own_tick_and_entity() -> None:
    fan = "binary_sensor.fan_way"
    config = read(
        tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}),
        tank(
            id="fan",
            request_entity="binary_sensor.fan_asks",
            **{OWN_WAY: True, OWN_WAY_ENTITY: fan},
        ),
        tank(id="pool", request_entity="binary_sensor.pool_asks"),
    )
    assert config.circuit_way_entities == {"tank": WAY, "fan": fan}
    assert other(config, "tank").way_told is True
    assert other(config, "fan").way_told is True
    assert (other(config, "pool").own_way, other(config, "pool").way_told) == (False, False)


def test_the_same_entity_as_the_request_is_read_without_a_crash() -> None:
    """Mixed up: the way's entity equal to the circuit's request entity. What the form answers is
    the form's; the stored value reads as it stands, never raises."""
    config = read(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: ASKS}))
    assert config.circuit_way_entities == {"tank": ASKS}


def test_the_entity_of_another_circuit_is_read_as_stored_for_each() -> None:
    both = read(
        tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}),
        tank(
            id="fan",
            request_entity="binary_sensor.fan_asks",
            **{OWN_WAY: True, OWN_WAY_ENTITY: WAY},
        ),
    )
    assert both.circuit_way_entities == {"tank": WAY, "fan": WAY}


# --- rename and removal ---------------------------------------------------------------------------


def test_the_entity_is_found_with_its_field() -> None:
    """A removal names the entity with the field it sat in."""
    found = named_entities(house(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY})))
    assert found[WAY] == (f"circuits.tank.{OWN_WAY_ENTITY}",)
    assert found[ASKS] == ("circuits.tank.request_entity",)


def test_a_renamed_entity_is_replaced_in_the_options() -> None:
    options = house(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}))
    before = copy.deepcopy(options)
    renamed = rename_entity(options, WAY, "binary_sensor.tank_valve_opened")
    assert options == before  # the stored options are not touched
    assert renamed["circuits"][1][OWN_WAY_ENTITY] == "binary_sensor.tank_valve_opened"
    assert renamed["circuits"][1]["request_entity"] == ASKS
    assert WAY not in named_entities(renamed)
    config = EntryConfig.from_options(renamed)
    assert config.circuit_way_entities == {"tank": "binary_sensor.tank_valve_opened"}


def test_an_entity_kept_unused_is_followed_in_a_rename_too() -> None:
    """Ticked again later, it is the renamed one."""
    options = house(tank(**{OWN_WAY: False, OWN_WAY_ENTITY: WAY}))
    renamed = rename_entity(options, WAY, "binary_sensor.other")
    assert renamed["circuits"][1][OWN_WAY_ENTITY] == "binary_sensor.other"


def test_renaming_the_request_leaves_the_way_and_the_other_way_round() -> None:
    options = house(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}))
    renamed = rename_entity(options, ASKS, "binary_sensor.new_asks")
    assert renamed["circuits"][1][OWN_WAY_ENTITY] == WAY
    assert renamed["circuits"][1]["request_entity"] == "binary_sensor.new_asks"


@pytest.mark.parametrize(
    "broken",
    [
        {"circuits": [{"id": "tank", OWN_WAY_ENTITY: None}]},
        {"circuits": [{"id": "tank", OWN_WAY_ENTITY: 5}]},
        {"circuits": [{"id": "tank", OWN_WAY_ENTITY: ""}]},
        {"circuits": [{OWN_WAY_ENTITY: WAY}]},  # no ID
        {"circuits": "tank"},
    ],
    ids=repr,
)
def test_options_of_another_shape_name_what_they_can_and_never_raise(
    broken: dict[str, Any],
) -> None:
    found = named_entities(broken)
    assert set(found) <= {WAY}
    assert rename_entity(broken, WAY, "binary_sensor.b") is not None


# --- the entity is no read-back -------------------------------------------------------------------


@pytest.mark.parametrize("read_back", ["confirmed_entity", "ch_confirmed_entity"])
def test_a_read_back_named_as_the_ways_entity_blocks_control(read_back: str) -> None:
    """I19.6: what the options name in another role is never a read-back — the new entity is one
    of them."""
    own = house(
        tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}),
        control=CONTROL | {read_back: "sensor.own_read_back"},
    )
    assert "read_back_in_another_role" not in (options_blockers(own) or [])
    clash = house(tank(**{OWN_WAY: True, OWN_WAY_ENTITY: WAY}), control=CONTROL | {read_back: WAY})
    assert "read_back_in_another_role" in (options_blockers(clash) or [])
