"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R40, R41): ``held_open`` in the
answers the page reads — a room's own (``zone``) and each room of the installation's circuits
(``installation``): whether a valve of the room is held open for the boiler's pump, or is being
closed by the plugin. Not a valve an earlier run left that nobody has judged yet. Written from the
plan and the contract, not from the code.

What the writer of the valves shows (``ValveWriter.shown``) is given by the test: how a hold begins
and ends has tests of its own. Asking writes nothing, to the boiler or to a valve."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Literal

import pytest

import custom_components.vtherm_smart_boiler as plugin
from custom_components.vtherm_smart_boiler.binary_sensor import HeldValveSensor
from custom_components.vtherm_smart_boiler.control import ControlUnit
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import HeldShown, HeldValve, ValveWriter

from .test_calling_emitters import split_room_options
from .test_control import (  # the rig fixture comes with them
    Rig,
    rig,  # noqa: F401
)
from .test_websocket import Client, connect
from .test_zone_command import ask, running, vt_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SINCE = 1_790_000_000.0


def held(
    room_id: str,
    state: Literal["held", "closing", "left"] = "held",
    *,
    valve: str = "number.valve_a",
    stuck: bool = False,
) -> HeldValve:
    """A valve as the writer shows it; one being closed has the cause its hold ended for."""
    cause = Cause.PUMP_STOPPED if state == "closing" else None
    return HeldValve(room_id, valve, state, SINCE, cause, stuck)


def show(monkeypatch: pytest.MonkeyPatch, *valves: HeldValve, calls_too: bool = False) -> None:
    """The writer shows these valves from now on. The rooms held are those of them, as the writer
    counts them for the call: not one whose valve did not close in time, which is the alarm's, and
    none with ``calls_too``: VT has another valve of the room open, so the room takes heat all the
    same."""
    rooms = frozenset(
        valve.room_id for valve in valves if valve.state != "left" and not valve.stuck
    )
    counted = frozenset() if calls_too else rooms
    monkeypatch.setattr(ValveWriter, "shown", property(lambda _self: HeldShown(valves)))
    monkeypatch.setattr(ValveWriter, "held_rooms", property(lambda _self: counted))


async def held_open_by_room(client: Client) -> dict[str, bool]:
    """Each room of the installation's answer with its ``held_open``."""
    reply = await client.ask("installation")
    assert reply["success"] is True, reply
    zones = [zone for circuit in reply["result"]["circuits"] for zone in circuit["zones"]]
    assert zones
    assert all(set(zone) == {"entity_id", "emitter", "held_open"} for zone in zones)
    return {zone["entity_id"]: zone["held_open"] for zone in zones}


@pytest.mark.parametrize(
    ("state", "stuck", "told"),
    [
        ("held", False, True),
        ("closing", False, True),
        ("closing", True, False),
        ("left", False, False),
    ],
)
async def test_a_rooms_valve_held_or_being_closed_is_told_in_both_answers(
    rig: Rig,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    state: Literal["held", "closing", "left"],
    stuck: bool,
    told: bool,
) -> None:
    """Held, and being closed: told. Not closed in time: not told, as that is the alarm's and the
    room calls again. Left by an earlier run and not judged yet: not told, as VT may have opened it
    meanwhile. The other room is never named for it."""
    bedroom = rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=40)
    living = rig.zones.entities["living"]
    ids = {room: vt_entry(rig.hass, room) for room in (living, bedroom)}
    await running(rig)
    show(monkeypatch, held(living, state, stuck=stuck))
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)

    view = await ask(client, ids[living])
    assert view["held_open"] is told
    assert view["calling"] is (not told)  # a held valve is no call (R40)
    other = await ask(client, ids[bedroom])
    assert (other["held_open"], other["calling"]) == (False, True)
    assert await held_open_by_room(client) == {living: told, bedroom: False}


async def test_no_valve_held_is_told_as_such(rig: Rig, hass_ws_client: Any) -> None:
    """The writer as it is, with the option off: no room has a held valve."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)
    assert (await ask(client, thermostat))["held_open"] is False
    assert await held_open_by_room(client) == {living: False}


async def test_the_answers_follow_the_writer_as_a_hold_ends(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Held, being closed, closed: each question is answered as the writer shows it then, not as
    it stood at an earlier answer."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)
    for shown, told in (
        ((held(living),), True),
        ((held(living, "closing"),), True),
        ((), False),
        ((held(living),), True),
    ):
        show(monkeypatch, *shown)
        assert (await ask(client, thermostat))["held_open"] is told
        assert await held_open_by_room(client) == {living: told}


async def test_a_room_with_another_valve_vt_opened_calls_all_the_same(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One valve of the room is held, VT has another open: the room takes heat, so it calls; the
    page shows the call, and may still know of the held valve."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    show(monkeypatch, held(living), calls_too=True)
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    view = await ask(client, thermostat)
    assert (view["calling"], view["held_open"]) == (True, True)


async def test_two_valves_of_a_room_one_left_one_held(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    left = held(living, "left", valve="number.valve_b")
    show(monkeypatch, left, held(living))
    client = await connect(rig.hass, hass_ws_client)
    assert (await ask(client, thermostat))["held_open"] is True
    show(monkeypatch, left)
    assert (await ask(client, thermostat))["held_open"] is False


async def test_a_thermostat_that_is_no_room_has_no_held_valve(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outside VT's central boiler, a parent, one the plugin cannot match: false, whatever the
    writer shows — a note on a room that left the boiler meanwhile — and never a room of the
    installation's answer."""
    living = rig.zones.entities["living"]
    garage = rig.zones.add("garage")
    rig.zones.configure("garage", used_by_controls_central_boiler=False)
    kitchen = rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living],
    )
    roles = {
        "outside": vt_entry(rig.hass, garage),
        "parent": vt_entry(rig.hass, kitchen),
        "unknown": vt_entry(rig.hass, None, "central"),
    }
    await running(rig)
    show(monkeypatch, held(garage), held(kitchen, valve="number.valve_b"), held("climate.gone"))
    client = await connect(rig.hass, hass_ws_client)
    for role, vt_entry_id in roles.items():
        view = await ask(client, vt_entry_id)
        assert (view["role"], view["held_open"]) == (role, False)
    assert await held_open_by_room(client) == {living: False}


async def test_a_room_on_two_circuits_is_told_on_each(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A room on two circuits by its devices: the answer says it of the room wherever it stands
    (the page then draws it on neither circuit)."""
    living = rig.zones.entities["living"]
    await running(rig, split_room_options(rig, floor_room=False))
    show(monkeypatch, held(living))
    client = await connect(rig.hass, hass_ws_client)
    circuits = (await client.ask("installation"))["result"]["circuits"]
    told = {circuit["id"]: circuit["zones"] for circuit in circuits}
    assert set(told) == {"main", "floor"}
    for zones in told.values():
        assert [(zone["entity_id"], zone["held_open"]) for zone in zones] == [(living, True)]


async def test_a_writer_that_raises_leaves_the_rest_of_both_answers(
    rig: Rig,
    hass_ws_client: Any,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The writer cannot say: no room is told as held, the rest of each answer is as before, the
    log says so, and nothing is written to the boiler for having been asked."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)
    zone_before = await ask(client, thermostat)
    installation_before = (await client.ask("installation"))["result"]
    written = list(rig.gateway.calls)

    def broken(_self: ValveWriter) -> HeldShown:
        raise RuntimeError("the writer broke")

    monkeypatch.setattr(ValveWriter, "shown", property(broken))
    with caplog.at_level(logging.ERROR):
        assert await ask(client, thermostat) == zone_before
        assert (await client.ask("installation"))["result"] == installation_before
    assert any("the writer broke" in (record.exc_text or "") for record in caplog.records)
    caplog.clear()
    assert rig.gateway.calls == written


async def test_asking_writes_nothing_while_a_valve_is_held(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both commands only read: no call to the boiler, and no service called at all, so none to a
    valve."""
    living = rig.zones.entities["living"]
    thermostat = vt_entry(rig.hass, living)
    await running(rig)
    show(monkeypatch, held(living))
    client = await connect(rig.hass, hass_ws_client)
    written, services = list(rig.gateway.calls), list(rig.services)
    await ask(client, thermostat)
    await held_open_by_room(client)
    await rig.hass.async_block_till_done()
    assert (rig.gateway.calls, rig.services) == (written, services)


async def test_the_sensors_rooms_are_named_as_the_page_names_them(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page follows "Valve held open" by the names in its ``rooms`` and finds each room by the
    installation's ``room_names``: the two must be the same words, also for a room named after the
    parent that drives it. One left by an earlier run does not turn the sensor on."""
    bedroom = rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living = rig.zones.entities["living"]
    rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living],
    )
    monkeypatch.setattr(ControlUnit, "holds_valves", property(lambda _self: True))
    show(monkeypatch, held(living), held(bedroom, "left", valve="number.valve_b"))
    await running(rig)
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    sensor = rig.hass.states.get(view["entities"]["valve_held"])
    assert sensor is not None
    assert sensor.state == "on"
    assert sensor.attributes["rooms"] == [view["room_names"][living]] == ["fake kitchen"]
    assert view["room_names"][bedroom] not in sensor.attributes["rooms"]

    show(monkeypatch, held(bedroom, "left", valve="number.valve_b"))
    await rig.advance(60)
    sensor = rig.hass.states.get(view["entities"]["valve_held"])
    assert sensor is not None
    assert (sensor.state, sensor.attributes["rooms"]) == ("off", [])


async def test_the_sensor_names_the_held_rooms_thermostats(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``zones``: the thermostats of the held valves, each once, in the order the writer shows
    them; two under one parent are one name in ``rooms`` and two here. Not one left by an earlier
    run; an empty list while nothing is held."""
    living = rig.zones.entities["living"]
    bedroom = rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    hall = rig.zones.add("hall", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living, bedroom],
    )
    monkeypatch.setattr(ControlUnit, "holds_valves", property(lambda _self: True))
    show(monkeypatch)
    await running(rig)

    def told() -> tuple[str, list[str], list[str]]:
        sensor = rig.state("binary_sensor", "valve_held")
        return sensor.state, sensor.attributes["zones"], sensor.attributes["rooms"]

    assert told() == ("off", [], [])
    show(
        monkeypatch,
        held(living, valve="number.valve_b"),
        held(bedroom, "closing", valve="number.valve_a"),
        held(living, valve="number.valve_c"),
        held(hall, "left", valve="number.valve_d"),
    )
    await rig.advance(60)
    assert told() == ("on", [living, bedroom], ["fake kitchen"])
    show(monkeypatch, held(hall, "left", valve="number.valve_d"))
    await rig.advance(60)
    assert told() == ("off", [], [])


def test_the_held_thermostats_are_kept_out_of_the_recorder() -> None:
    """Only the list for the page; the rooms, the valves and since when are kept."""
    assert HeldValveSensor._unrecorded_attributes == {"zones"}


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_every_attribute_of_the_sensor_has_its_name(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    """In both languages, and no name for an attribute the sensor does not have."""
    monkeypatch.setattr(ControlUnit, "holds_valves", property(lambda _self: True))
    await running(rig)
    assert rig.entry is not None
    sensor = HeldValveSensor(rig.entry.runtime_data)
    path = Path(plugin.__file__).parent / "translations" / f"{language}.json"
    entity = json.loads(path.read_text("utf-8"))["entity"]["binary_sensor"]["valve_held"]
    names = {key: texts["name"].strip() for key, texts in entity["state_attributes"].items()}
    assert set(names) == set(sensor.extra_state_attributes)
    assert all(names.values())
    assert len(set(names.values())) == len(names)
