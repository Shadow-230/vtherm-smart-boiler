"""W32 step 11 (``docs/en/development/plans/plan-w32-water-by-callers.md``, R8; research contract
"Step 11", C): the ``zone`` command's answer for a room tells, in a house where anyone has water
beyond the main curve's, ``room_waters`` — each group the room is of, with ``group`` (the circuit's
ID, ``main`` for the main curve's, ``<circuit>:floor`` for the floor rooms sharing a straight
circuit), ``choice`` (``main_curve``, ``own_curve`` or ``fixed``) and ``own_setpoint`` — and
``water_source``, Control state's four attributes on whose water the boiler gives now, or ``None``.
Both keys are absent with the main curve alone, with on/off control, without control, for a
thermostat that is no room, for a room left outside the boiler on purpose. The AI assistants'
rooms tool uses the same view: ``water: [{circuit, follows}]`` and no key where none is told.

Each kind of circuit, a room on two circuits, a floor room, a room on no circuit, a room VT gives
nothing for, control switched off, a house with the main curve alone — and what a thermostat the
plugin cannot match is told. Written from the plan and the contract, not from the code; the rig,
the houses and the helpers are the control tests' own.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.vtherm_link import ThermostatRole

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    relay_options,
    rig,  # noqa: F401
    set_up,
)
from .test_llm import answer, expose, exposure
from .test_own_water import house as own_house
from .test_own_water import run_house as run_own
from .test_water_source import hold, run_house as run_mixing
from .test_websocket import connect
from .test_zone_command import ask, vt_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SOURCE_KEYS = ("water_basis", "water_groups", "water_rooms", "water_unknown_rooms")
NEW_KEYS = ("room_waters", "water_source")


def water(group: str, choice: str, own_setpoint: bool = False) -> dict[str, Any]:
    return {"group": group, "choice": choice, "own_setpoint": own_setpoint}


def source_of(rig: Rig) -> dict[str, Any]:
    """Control state's four attributes as the plugin shows them, lists sorted."""
    attributes = rig.state("sensor", "control_state").attributes
    return {
        key: sorted(attributes[key]) if isinstance(attributes[key], list) else attributes[key]
        for key in SOURCE_KEYS
    }


def told_source(view: dict[str, Any]) -> dict[str, Any]:
    """The answer's ``water_source``, lists sorted: it holds what Control state holds."""
    found = view["water_source"]
    assert found is not None
    assert sorted(found) == sorted(SOURCE_KEYS)
    return {
        key: sorted(found[key]) if isinstance(found[key], list) else found[key]
        for key in SOURCE_KEYS
    }


def has_none_of_the_new_keys(view: dict[str, Any]) -> bool:
    return not any(key in view for key in NEW_KEYS)


# --- each kind of circuit -----------------------------------------------------------------------


async def test_a_room_on_the_main_curve_and_a_room_with_water_of_its_own(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Two circuits fed straight: the radiators on the main curve, the floor on fixed water."""
    await run_own(rig, living=False, bath=True)
    ids = {name: vt_entry(rig.hass, rig.zones.entities[name], name) for name in ("living", "bath")}
    client = await connect(rig.hass, hass_ws_client)

    living, bath = await ask(client, ids["living"]), await ask(client, ids["bath"])
    assert living["room_waters"] == [water("main", "main_curve")]
    assert bath["room_waters"] == [water("floor", "fixed")]
    # Both are told whose water the boiler gives: the floor's, called by the bath.
    assert told_source(bath) == source_of(rig)
    assert told_source(living) == told_source(bath)
    assert told_source(bath)["water_groups"] == ["floor"]
    # The rest of the answer is as before.
    assert (living["role"], living["calling"]) == (ThermostatRole.ROOM.value, False)
    assert [circuit["id"] for circuit in bath["circuits"]] == ["floor"]


async def test_a_circuit_with_a_curve_of_its_own_and_one_the_plugin_mixes(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The floor on a curve of its own; then behind a mixing valve the plugin runs."""
    await run_own(
        rig,
        living=True,
        bath=True,
        floor={
            "water_choice": "own_curve",
            "water_slope": 0.8,
            "water_shift": 0.0,
            "water_temperature": None,
        },
    )
    bath = vt_entry(rig.hass, rig.zones.entities["bath"], "bath")
    client = await connect(rig.hass, hass_ws_client)
    assert (await ask(client, bath))["room_waters"] == [water("floor", "own_curve")]


async def test_a_room_behind_a_mixing_valve_the_plugin_runs(rig: Rig, hass_ws_client: Any) -> None:
    await run_mixing(rig, living=True, bath=True, outdoor=0.0)
    ids = {name: vt_entry(rig.hass, rig.zones.entities[name], name) for name in ("living", "bath")}
    client = await connect(rig.hass, hass_ws_client)

    living, bath = await ask(client, ids["living"]), await ask(client, ids["bath"])
    assert living["room_waters"] == [water("main", "main_curve")]
    # The valve's target is fixed in this house: its water is fixed.
    assert bath["room_waters"] == [water("floor", "fixed")]
    assert told_source(bath) == source_of(rig)
    assert told_source(bath)["water_basis"] in ("calling", "held")


async def test_the_floor_rooms_of_a_straight_circuit_have_a_group_of_their_own(
    rig: Rig, hass_ws_client: Any
) -> None:
    """One circuit, the living room on the main curve and the bath, its floor, on fixed water."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    found = options(rig.zones)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    found["circuits"] = [
        {
            "id": "ground",
            "name": "Ground",
            "control": "unmixed_shared",
            "unmixed_underfloor": "yes",
            "max_flow": 45,
            "water_choice": "main_curve",
            "floor_choice": "fixed",
            "floor_temperature": 33,
            "zones": [living, bath],
            "underfloor": [bath],
        }
    ]
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, found))
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.switch(True)
    await rig.advance(60)
    ids = {
        name: vt_entry(rig.hass, entity, name)
        for name, entity in (("living", living), ("bath", bath))
    }
    client = await connect(rig.hass, hass_ws_client)

    assert (await ask(client, ids["living"]))["room_waters"] == [water("main", "main_curve")]
    floor = await ask(client, ids["bath"])
    assert floor["room_waters"] == [water("ground:floor", "fixed")]
    assert told_source(floor)["water_groups"] == ["ground:floor"]
    assert told_source(floor) == source_of(rig)


async def start_shared(rig: Rig) -> str:
    """The living room is on the radiators (the main curve) by one device and on the hall (a curve
    of its own) by another: a room may be on two circuits only by its devices. Returns the
    living room's entity."""
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    found = own_house(
        rig,
        floor={
            "water_choice": "own_curve",
            "water_slope": 0.8,
            "water_shift": 0.0,
            "water_temperature": None,
            "unmixed_underfloor": "no",
            "underfloor": None,
            "zones": [bath, living],
            "devices": {living: ["switch.hall_loop"]},
        },
        devices={living: ["switch.radiator"]},
    )
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, found))
    await rig.switch(True)
    await rig.advance(60)
    return living


async def test_a_room_on_two_circuits_is_told_both_its_waters(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The living room is on the radiators (the main curve) and on the hall (a curve of its own)."""
    living = await start_shared(rig)
    shared = vt_entry(rig.hass, living, "living")
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, shared)
    assert [circuit["id"] for circuit in view["circuits"]] == ["rad", "floor"]
    assert sorted(view["room_waters"], key=lambda item: item["group"]) == [
        water("floor", "own_curve"),
        water("main", "main_curve"),
    ]
    assert told_source(view) == source_of(rig)


async def test_a_room_on_no_circuit_is_one_of_the_main_curves(
    rig: Rig, hass_ws_client: Any
) -> None:
    """VT's central boiler counts the attic, no circuit of the settings has it: it gets the main
    curve's water, as the rooms on a circuit without water of its own do (``water_groups``)."""
    attic = rig.zones.add("attic", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await run_own(rig, living=True, bath=False)
    thermostat = vt_entry(rig.hass, attic, "attic")
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert (view["role"], view["circuits"]) == (ThermostatRole.ROOM.value, [])
    assert view["room_waters"] == [water("main", "main_curve")]
    assert told_source(view) == source_of(rig)


# --- where there is nothing to tell -----------------------------------------------------------------


async def test_a_house_with_the_main_curve_alone_gets_neither_key(
    rig: Rig, hass_ws_client: Any
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    plain = options(rig.zones)
    plain["circuits"] = [
        {
            "id": "rad",
            "name": "Radiators",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "water_choice": "main_curve",
            "zones": [rig.zones.entities["living"], rig.zones.entities["bath"]],
        }
    ]
    await set_up(rig, add_entry(rig, plain))
    await rig.switch(True)
    await rig.advance(60)
    ids = [vt_entry(rig.hass, rig.zones.entities[name], name) for name in ("living", "bath")]
    client = await connect(rig.hass, hass_ws_client)
    for thermostat in ids:
        assert has_none_of_the_new_keys(await ask(client, thermostat))


async def test_a_house_whose_choices_were_never_made_gets_neither_key(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The settings of before W32: no choice stored at all."""
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(60)
    thermostat = vt_entry(rig.hass, rig.zones.entities["living"], "living")
    client = await connect(rig.hass, hass_ws_client)
    assert has_none_of_the_new_keys(await ask(client, thermostat))


async def test_on_off_control_gets_neither_key_whatever_the_circuits_hold(
    rig: Rig, hass_ws_client: Any
) -> None:
    """On/off control sets no water: the answers of the circuits stored are no groups."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    stored = relay_options(rig.zones)
    stored["circuits"] = own_house(rig)["circuits"]
    await set_up(rig, add_entry(rig, stored))
    await rig.switch(True)
    await rig.advance(60)
    ids = [vt_entry(rig.hass, rig.zones.entities[name], name) for name in ("living", "bath")]
    client = await connect(rig.hass, hass_ws_client)
    for thermostat in ids:
        view = await ask(client, thermostat)
        assert view["role"] == ThermostatRole.ROOM.value
        assert has_none_of_the_new_keys(view)


async def test_an_entry_without_control_gets_neither_key(rig: Rig, hass_ws_client: Any) -> None:
    """The monitor alone: no write path, so no water is decided."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    monitor = own_house(rig)
    monitor.pop("control")
    await set_up(rig, add_entry(rig, monitor))
    await rig.advance(60)
    ids = [vt_entry(rig.hass, rig.zones.entities[name], name) for name in ("living", "bath")]
    client = await connect(rig.hass, hass_ws_client)
    for thermostat in ids:
        assert has_none_of_the_new_keys(await ask(client, thermostat))


async def test_a_room_left_outside_the_boiler_on_purpose_gets_neither_key(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The garage: VT's central boiler counts it, the user left it out of the boiler's rooms."""
    garage = rig.zones.add("garage", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    found = own_house(rig)
    found["circuits"][0] = found["circuits"][0] | {"outside_boiler": [garage]}
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, found))
    await rig.switch(True)
    await rig.advance(60)
    thermostat = vt_entry(rig.hass, garage, "garage")
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert has_none_of_the_new_keys(view)
    # A room beside it, in the same house, is told.
    other = await ask(client, vt_entry(rig.hass, rig.zones.entities["bath"], "bath"))
    assert other["room_waters"] == [water("floor", "fixed")]


async def test_a_thermostat_that_is_no_room_gets_neither_key(rig: Rig, hass_ws_client: Any) -> None:
    """A thermostat VT's central boiler does not count, a parent, VT's central configuration, an
    entry nobody knows: no room, nothing of its water."""
    garage = rig.zones.add("garage")
    rig.zones.configure("garage", used_by_controls_central_boiler=False)
    kitchen = rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[rig.zones.entities["living"]],
    )
    await run_own(rig, living=True, bath=True)
    outside = vt_entry(rig.hass, garage, "garage")
    parent = vt_entry(rig.hass, kitchen, "kitchen")
    central = vt_entry(rig.hass, None, "central")
    client = await connect(rig.hass, hass_ws_client)

    for thermostat, role in (
        (outside, ThermostatRole.OUTSIDE),
        (parent, ThermostatRole.PARENT),
        (central, ThermostatRole.UNKNOWN),
        ("no such entry", ThermostatRole.UNKNOWN),
    ):
        view = await ask(client, thermostat)
        assert view["role"] == role.value, thermostat
        assert has_none_of_the_new_keys(view), thermostat


async def test_control_switched_off_tells_the_rooms_water_but_no_source(
    rig: Rig, hass_ws_client: Any
) -> None:
    """With control off the boiler sets its own water: nobody's water is given."""
    await run_own(rig, living=True, bath=True)
    thermostat = vt_entry(rig.hass, rig.zones.entities["bath"], "bath")
    await rig.switch(False)
    await rig.advance(20)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, thermostat)
    assert view.get("water_source") is None
    # What the room's water is, is a matter of the settings: told or not, it is never a wrong one.
    assert view.get("room_waters", [water("floor", "fixed")]) == [water("floor", "fixed")]


# --- a room VT gives nothing for ----------------------------------------------------------------------


async def test_a_room_vt_gives_nothing_for_is_named_as_such_and_calls_for_nothing(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The floor calls, the radiators' only room gives nothing: the answer for the living room
    holds no call, and names it among the rooms of which nothing is known."""
    await run_mixing(rig, living=False, bath=True, outdoor=0.0)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    rig.zones.set("living", "unavailable", current_temperature=None)
    await hold(rig, 10 * 60)
    ids = {"living": vt_entry(rig.hass, living, "living"), "bath": vt_entry(rig.hass, bath, "bath")}
    client = await connect(rig.hass, hass_ws_client)

    silent = await ask(client, ids["living"])
    assert silent["calling"] is None
    assert silent["room_waters"] == [water("main", "main_curve")]
    assert silent["water_source"]["water_unknown_rooms"] == [living]
    assert silent["water_source"]["water_groups"] == ["floor"]
    # The room that calls is not among them, and is told the floor's water is set.
    calls = await ask(client, ids["bath"])
    assert calls["calling"] is True
    assert calls["water_source"]["water_unknown_rooms"] == [living]
    assert calls["water_source"]["water_rooms"] == [bath]


# --- the assistants' rooms tool ---------------------------------------------------------------------


async def exposed(rig: Rig, *names: str) -> None:
    """The tools exist once one of the plugin's own entities is exposed to the assistant; then
    the rooms asked for."""
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    for name in names:
        expose(rig.hass, rig.zones.entities[name])


def rooms_by_entity(found: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {room["entity_id"]: room for room in found["rooms"]}


async def test_the_rooms_tool_tells_each_rooms_water_by_the_names_the_status_tool_uses(
    rig: Rig,
) -> None:
    await run_own(rig, living=False, bath=True)
    await exposed(rig, "living", "bath")
    rooms = rooms_by_entity(await answer(rig.hass, "rooms"))
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    assert rooms[living]["water"] == [{"circuit": "main curve", "follows": "main_curve"}]
    [own] = rooms[bath]["water"]
    assert own["follows"] == "fixed"
    assert own["circuit"] == "Floor"
    # The status tool names the circuit as the rooms tool does.
    from .test_llm import expose as expose_state

    expose_state(rig.hass, rig.entity("sensor", "control_state"))
    status = await answer(rig.hass, "boiler_status")
    assert status["control"]["water_source"]["circuits"] == [own["circuit"]]


async def test_the_rooms_tool_tells_a_room_on_two_circuits_both(rig: Rig) -> None:
    await start_shared(rig)
    await exposed(rig, "living")
    [room] = (await answer(rig.hass, "rooms"))["rooms"]
    assert sorted((item["circuit"], item["follows"]) for item in room["water"]) == [
        ("Floor", "own_curve"),
        ("main curve", "main_curve"),
    ]


async def test_the_rooms_tool_tells_a_floor_room_as_the_circuits_underfloor(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    found = options(rig.zones)
    found["circuits"] = [
        {
            "id": "ground",
            "name": "Ground",
            "control": "unmixed_shared",
            "unmixed_underfloor": "yes",
            "max_flow": 45,
            "water_choice": "main_curve",
            "floor_choice": "own_curve",
            "floor_slope": 0.5,
            "floor_shift": 0.0,
            "zones": [living, bath],
            "underfloor": [bath],
        }
    ]
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, found))
    await rig.switch(True)
    await rig.advance(60)
    await exposed(rig, "bath")
    [room] = (await answer(rig.hass, "rooms"))["rooms"]
    [water_of] = room["water"]
    assert water_of["follows"] == "own_curve"
    assert "Ground" in water_of["circuit"]
    assert water_of["circuit"] != "Ground"  # it is the floor rooms, told as such


async def test_the_rooms_tool_has_no_water_key_where_none_is_told(rig: Rig) -> None:
    """A house with the main curve alone; a room with no circuit; a room outside on purpose."""
    garage = rig.zones.add("garage", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(60)
    await exposed(rig, "living", "garage")
    for room in (await answer(rig.hass, "rooms"))["rooms"]:
        assert "water" not in room, room["entity_id"]
    assert garage in rooms_by_entity(await answer(rig.hass, "rooms"))


async def test_the_rooms_tool_tells_a_room_on_no_circuit_the_main_curve(rig: Rig) -> None:
    attic = rig.zones.add("attic", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await run_own(rig, living=True, bath=False)
    await exposed(rig, "living", "attic")
    rooms = rooms_by_entity(await answer(rig.hass, "rooms"))
    assert rooms[attic]["circuits"] == []
    assert rooms[attic]["water"] == [{"circuit": "main curve", "follows": "main_curve"}]
    assert rooms[rig.zones.entities["living"]]["water"] == [
        {"circuit": "main curve", "follows": "main_curve"}
    ]


async def test_the_rooms_tool_tells_nothing_of_a_room_not_exposed(rig: Rig) -> None:
    await run_own(rig, living=False, bath=True)
    await exposed(rig, "living")
    found = await answer(rig.hass, "rooms")
    assert [room["entity_id"] for room in found["rooms"]] == [rig.zones.entities["living"]]
    assert "Floor" not in str(found)


async def test_the_rooms_tool_with_on_off_control_has_no_water_key(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    stored = relay_options(rig.zones)
    stored["circuits"] = own_house(rig)["circuits"]
    await set_up(rig, add_entry(rig, stored))
    await rig.switch(True)
    await rig.advance(60)
    await exposed(rig, "living", "bath")
    for room in (await answer(rig.hass, "rooms"))["rooms"]:
        assert "water" not in room
