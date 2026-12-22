"""W31.2 (``plan-w31-boiler-now.md``, D2 b): the kinds of device that call, per circuit.

``ControlStatus.calling_emitters`` — pairs of a circuit and its sorted kinds, in the order of
``calling_circuits`` — and the recorded attribute ``calling_emitters`` of **Calling for heat**,
a dict ``{circuit id: [kinds]}``: ``floor`` (a calling room wholly on the circuit, underfloor),
``radiator`` (wholly on it, radiator or convector) and ``unknown`` (a calling room on more than
one circuit: which of its devices is open is not known). A display attribute: nothing in
control's decisions reads it.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import contextlib
import json
import sys
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    heating_on,
    options,
    rig,  # noqa: F401
    set_up,
    start,
    with_circuit,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FLOOR_CIRCUIT = {"id": "floor", "control": "passive_fixed", "fixed_temperature": 35}


def call(rig: Rig, *rooms: str) -> None:
    """The rooms call for heat now."""
    for room in rooms:
        rig.zones.set(room, hvac_action="heating", valve_open_percent=60, on_percent=0.6)


def rest(rig: Rig, *rooms: str) -> None:
    """The rooms do not call."""
    for room in rooms:
        rig.zones.set(room, hvac_action="idle", valve_open_percent=0, on_percent=0.0)


def circuits_options(rig: Rig, *circuits: dict[str, Any]) -> dict[str, Any]:
    """The options with exactly these circuits, as written, in this order."""
    return options(rig.zones) | {"circuits": [dict(c) for c in circuits]}


def calling_now(rig: Rig) -> tuple[list[str], Any]:
    """The circuits the rooms calling are on, and the kinds per circuit, as the sensor shows."""
    count = rig.state("sensor", "demand_count")
    return count.attributes["calling_circuits"], count.attributes["calling_emitters"]


def status_emitters(rig: Rig) -> Any:
    assert rig.entry is not None
    return rig.entry.runtime_data.control.status.calling_emitters


def consistent(rig: Rig) -> None:
    """Whatever the rooms do: the emitters name the circuits calling, in the same order, each
    with its kinds sorted and each once, from the three the page knows; the status holds tuples
    only, the sensor a dict of lists."""
    circuits, shown = calling_now(rig)
    status = status_emitters(rig)
    assert isinstance(shown, dict)
    assert isinstance(status, tuple)
    assert list(shown) == circuits == [circuit for circuit, _ in status]
    for (_circuit, kinds), pair in zip(shown.items(), status, strict=True):
        assert isinstance(pair, tuple)
        assert isinstance(pair[0], str)
        assert isinstance(pair[1], tuple)
        assert isinstance(kinds, list)
        assert kinds == list(pair[1]) == sorted(set(kinds))
        assert kinds
        assert set(kinds) <= {"floor", "radiator", "unknown"}
    json.dumps(shown)  # the recorder keeps it as JSON


# --- What the plan promises --------------------------------------------------------------------


async def test_a_radiator_room_calling_shows_radiator_on_its_circuit(rig: Rig) -> None:
    """One radiator room open — a room the circuit lists with no emitter list is a radiator.
    The status holds pairs, the sensor a dict of lists."""
    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})
    assert status_emitters(rig) == (("main", ("radiator",)),)
    consistent(rig)


async def test_a_convector_room_calling_shows_radiator(rig: Rig) -> None:
    """A convector is a radiator to the drawing's two branches."""
    living = rig.zones.entities["living"]
    await set_up(rig, add_entry(rig, with_circuit(rig, {"convectors": [living]})))
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})
    consistent(rig)


async def test_a_floor_room_calling_shows_floor(rig: Rig) -> None:
    rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {"zones": [bedroom], "underfloor": [bedroom]}
    rest(rig, "living")
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor"]})
    assert status_emitters(rig) == (("floor", ("floor",)),)
    consistent(rig)


async def test_a_floor_and_a_radiator_room_on_one_circuit_show_both_sorted(rig: Rig) -> None:
    """Two kinds on one circuit, both calling: ``["floor", "radiator"]`` — sorted; a second
    radiator room and a convector there add nothing (each kind once)."""
    for room in ("bedroom", "office", "hall"):
        rig.zones.add(room, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    office, hall = rig.zones.entities["office"], rig.zones.entities["hall"]
    mixed = FLOOR_CIRCUIT | {
        "zones": [bedroom, office, hall, living],
        "underfloor": [bedroom],
        "convectors": [hall],
    }
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": []}, mixed))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor", "radiator"]})
    assert status_emitters(rig) == (("floor", ("floor", "radiator")),)
    consistent(rig)
    rest(rig, "bedroom")  # only the radiators and the convector are left calling
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["radiator"]})
    rest(rig, "office", "hall", "living")
    call(rig, "bedroom")
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor"]})
    consistent(rig)


def split_room_options(rig: Rig, *, floor_room: bool) -> dict[str, Any]:
    """The living room split across two circuits by its devices — a radiator on ``main``, a loop
    on ``floor`` — and, with ``floor_room``, a bedroom wholly on ``floor`` with underfloor
    heating."""
    living = rig.zones.entities["living"]
    main = STRAIGHT_CIRCUIT | {"zones": [living], "devices": {living: ["switch.radiator"]}}
    loop = FLOOR_CIRCUIT | {
        "zones": [living],
        "underfloor": [living],
        "devices": {living: ["switch.loop"]},
    }
    if floor_room:
        bedroom = rig.zones.entities["bedroom"]
        loop = loop | {"zones": [bedroom, living], "underfloor": [bedroom, living]}
    return circuits_options(rig, loop, main)


async def test_a_room_split_across_two_circuits_calling_is_unknown_on_both(rig: Rig) -> None:
    """Which of its devices is open is not known, so both circuits name ``unknown`` — not the
    emitter its device on each circuit would give (the loop is underfloor)."""
    await set_up(rig, add_entry(rig, split_room_options(rig, floor_room=False)))
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (
        ["floor", "main"],
        {"floor": ["unknown"], "main": ["unknown"]},
    )
    assert status_emitters(rig) == (("floor", ("unknown",)), ("main", ("unknown",)))
    consistent(rig)


async def test_a_split_room_and_a_floor_room_on_one_circuit_show_floor_and_unknown(
    rig: Rig,
) -> None:
    """The floor room wholly on the circuit gives ``floor``, the split room ``unknown``: the
    plan's ``{A: ["floor", "unknown"], B: ["unknown"]}``. The floor room resting leaves
    ``unknown`` alone; the split room resting leaves ``floor``."""
    rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, split_room_options(rig, floor_room=True)))
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (
        ["floor", "main"],
        {"floor": ["floor", "unknown"], "main": ["unknown"]},
    )
    consistent(rig)
    rest(rig, "bedroom")
    await rig.advance(20)
    assert calling_now(rig) == (
        ["floor", "main"],
        {"floor": ["unknown"], "main": ["unknown"]},
    )
    rest(rig, "living")
    call(rig, "bedroom")
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor"]})
    consistent(rig)


async def test_the_circuits_come_in_the_order_calling_circuits_names_them(rig: Rig) -> None:
    """The pairs follow ``calling_circuits`` — the installation's order, not the order the rooms
    began to call."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {"zones": [bedroom], "underfloor": [bedroom]}
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})
    call(rig, "bedroom")
    await rig.advance(20)
    circuits, shown = calling_now(rig)
    assert circuits == ["main", "floor"]
    assert list(shown.items()) == [("main", ["radiator"]), ("floor", ["floor"])]
    consistent(rig)


async def test_a_room_that_stops_calling_takes_its_circuit_out(rig: Rig) -> None:
    """Rooms calling, then not: the circuit is absent from the dict, and nothing stays of a
    kind a room no longer asks with."""
    rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {"zones": [bedroom], "underfloor": [bedroom]}
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig)[1] == {"main": ["radiator"], "floor": ["floor"]}
    rest(rig, "living")
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor"]})
    rest(rig, "bedroom")
    await rig.advance(20)
    assert calling_now(rig) == ([], {})
    assert status_emitters(rig) == ()
    consistent(rig)
    call(rig, "living")
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})  # it comes back, no leftover
    consistent(rig)


async def test_calling_emitters_are_recorded_not_left_out_of_the_history(rig: Rig) -> None:
    """The page replays the last 24 h from it: it must not be among the unrecorded attributes
    (``calling_zones`` is); the recorder keeps what is JSON."""
    from custom_components.vtherm_smart_boiler.sensor import DemandCountSensor

    assert "calling_emitters" not in DemandCountSensor._unrecorded_attributes
    assert DemandCountSensor._unrecorded_attributes == frozenset({"calling_zones"})
    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    count = rig.state("sensor", "demand_count")
    assert type(count.attributes["calling_emitters"]) is dict
    assert all(type(kinds) is list for kinds in count.attributes["calling_emitters"].values())


# --- Missing, wrong and mixed-up input ---------------------------------------------------------


async def test_no_room_known_gives_no_emitters(rig: Rig) -> None:
    """No zone known (the only room unavailable from the start): the count is unknown, the dict
    empty — an empty dict, not a missing attribute and not ``None``."""
    rig.zones.set("living", "unavailable", current_temperature=None)
    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    count = rig.state("sensor", "demand_count")
    assert count.state == "unknown"
    assert count.attributes["calling_circuits"] == []
    assert count.attributes["calling_emitters"] == {}
    assert status_emitters(rig) == ()


async def test_a_room_calling_on_no_circuit_is_left_out(rig: Rig) -> None:
    """A room that calls and that no circuit lists — a room added to VT, not yet on a circuit:
    no circuit is named, so no kind is invented for it, and the rooms of the circuits are as
    they were."""
    rig.zones.add("den", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {"zones": [bedroom], "underfloor": [bedroom]}
    rest(rig, "living")
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    count = rig.state("sensor", "demand_count")
    assert count.attributes["calling_zones"] == [rig.zones.entities["den"]]
    assert calling_now(rig) == ([], {})
    call(rig, "bedroom")
    await rig.advance(20)
    assert calling_now(rig) == (["floor"], {"floor": ["floor"]})
    consistent(rig)


async def test_a_circuit_listing_a_room_vt_does_not_hand_over_names_nothing(rig: Rig) -> None:
    """A circuit lists a room VT does not hand over (renamed, removed): it is no zone now — no
    kind comes of it, whichever emitter the circuit lists it with."""
    rig.zones.add("bedroom", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {
        "zones": [bedroom, "climate.not_there"],
        "underfloor": [bedroom, "climate.not_there"],
    }
    entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})
    consistent(rig)


async def test_control_switched_off_calls_no_emitters(rig: Rig) -> None:
    """Control off: whatever the rooms do, the emitters name only the circuits ``calling_circuits``
    names — the same ones, in the same order — before it is switched on, while it is on, and
    after it is switched off again."""
    await start(rig)
    await rig.advance(20)
    consistent(rig)
    await rig.switch(True)
    await rig.advance(20)
    assert calling_now(rig) == (["main"], {"main": ["radiator"]})
    await rig.switch(False)
    await rig.advance(30)
    consistent(rig)


async def test_monitoring_only_has_no_calling_sensor_and_no_emitters(rig: Rig) -> None:
    """ "Monitoring only" stores no write path: control is not configured, so the sensor that
    carries the attribute is not created; nothing crashes and nothing is written."""
    monitored = options(rig.zones)
    monitored.pop("control")
    entry = add_entry(rig, monitored)
    await set_up(rig, entry)
    await rig.advance(60)
    registry = er.async_get(rig.hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_demand_count") is None
    assert rig.gateway.calls == []


def asked_by_the_call_shown() -> bool:
    """Whether ``Installation.with_rooms`` is called by control's ``_call_shown`` — the one place
    the tests below feed a made-up installation, leaving the set-up and every other reader of the
    options alone."""
    frame = sys._getframe(2)
    for _ in range(4):  # a helper the step may call it through
        if frame.f_code.co_name == "_call_shown":
            return True
        if frame.f_back is None:
            return False
        frame = frame.f_back
    return False


@pytest.mark.parametrize(
    "case",
    ["no circuits and no rooms", "no rooms", "ghost circuit", "twice on one circuit"],
)
async def test_an_installation_that_cannot_place_the_rooms_names_no_kind(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Wrong and missing installation data at ``_call_shown``'s input: an empty installation, one
    without rooms, a room on a circuit that is no circuit of the installation, a room listed
    three times on one circuit. No crash, no kind for what cannot be placed, each kind once, and
    the heating call goes on as it does without the attribute."""
    from custom_components.vtherm_smart_boiler.core.installation import (
        EmitterType,
        Installation,
        Zone,
    )

    made = Installation.with_rooms

    def with_rooms(self: Installation, rooms: Any) -> Installation:
        resolved = made(self, rooms)
        if not asked_by_the_call_shown():
            return resolved
        living = rig.zones.entities["living"]
        if case == "no circuits and no rooms":
            return replace(resolved, circuits=(), zones=())
        if case == "no rooms":
            return replace(resolved, zones=())
        if case == "ghost circuit":
            return replace(resolved, zones=(Zone(living, "nowhere", EmitterType.RADIATOR),))
        zone = Zone(living, "main", EmitterType.UNDERFLOOR)
        return replace(resolved, zones=(zone, zone, zone))

    monkeypatch.setattr(Installation, "with_rooms", with_rooms)
    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    circuits, shown = calling_now(rig)
    if case == "twice on one circuit":
        assert (circuits, shown) == (["main"], {"main": ["floor"]})  # once, not three times
    else:
        assert (circuits, shown) == ([], {})
    consistent(rig)
    assert heating_on(rig) is True  # the call and its writes do not depend on the attribute
    assert ("ch", True) in rig.gateway.calls


async def test_a_zone_with_no_emitter_type_does_not_break_the_attribute(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zone whose emitter is missing (``None``, as a hand-built installation could hold): no
    crash, no write changed; whatever kind it gets is one of the three the page knows, or it is
    left out."""
    from custom_components.vtherm_smart_boiler.core.installation import Installation, Zone

    made = Installation.with_rooms

    def with_rooms(self: Installation, rooms: Any) -> Installation:
        resolved = made(self, rooms)
        if not asked_by_the_call_shown():
            return resolved
        zones = tuple(Zone(z.zone_id, z.circuit_id, None) for z in resolved.zones)  # type: ignore[arg-type]
        return replace(resolved, zones=zones)

    monkeypatch.setattr(Installation, "with_rooms", with_rooms)
    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.state("sensor", "demand_count").state == "1"
    shown = calling_now(rig)[1]
    assert set(shown) <= {"main"}
    assert all(set(kinds) <= {"floor", "radiator", "unknown"} for kinds in shown.values())
    assert heating_on(rig) is True
    assert ("ch", True) in rig.gateway.calls


async def test_options_with_no_circuits_name_no_emitters_and_do_not_crash(rig: Rig) -> None:
    """The options hold no circuits at all (a hand edit, or an entry from before circuits): no
    crash; where the sensor is made, its emitters name only the circuits ``calling_circuits``
    names — none can be named here — and control's switching on may be refused, as today."""
    from homeassistant.exceptions import HomeAssistantError

    bare = options(rig.zones)
    bare["circuits"] = []
    entry = add_entry(rig, bare)
    await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.entry = entry
    with contextlib.suppress(HomeAssistantError):  # refused: nothing to call with
        await rig.switch(True)
    await rig.advance(40)
    registry = er.async_get(rig.hass)
    if registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_demand_count"):
        circuits, shown = calling_now(rig)
        assert isinstance(shown, dict)
        assert set(shown) == set(circuits)
        assert status_emitters(rig) == tuple((c, tuple(k)) for c, k in shown.items())


# --- Control's decisions are not changed -------------------------------------------------------


async def test_the_calls_written_to_the_boiler_do_not_depend_on_the_kinds(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing in control's decisions changes: a house with a floor and a radiator room calls
    the boiler the same — the same calls, control state and heating command — with the attribute
    computed and with it left empty by force."""
    from custom_components.vtherm_smart_boiler import control as control_module

    rig.zones.add("bedroom", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    living, bedroom = rig.zones.entities["living"], rig.zones.entities["bedroom"]
    floor = FLOOR_CIRCUIT | {"zones": [bedroom], "underfloor": [bedroom]}

    async def run() -> tuple[list[tuple[str, Any]], str, bool | None, Any]:
        rig.gateway.calls.clear()
        entry = add_entry(rig, circuits_options(rig, STRAIGHT_CIRCUIT | {"zones": [living]}, floor))
        await set_up(rig, entry)
        await rig.switch(True)
        await rig.advance(120)
        result = (
            list(rig.gateway.calls),
            rig.state("sensor", "control_state").state,
            heating_on(rig),
            status_emitters(rig),
        )
        await rig.hass.config_entries.async_unload(entry.entry_id)
        await rig.hass.async_block_till_done()
        return result

    with_kinds = await run()
    assert with_kinds[3] == (("main", ("radiator",)), ("floor", ("floor",)))
    assert with_kinds[0], "control wrote nothing: the scenario shows nothing"
    real = control_module.ControlUnit._call_shown

    def without_kinds(self: Any, now: float, zones: Any, decision: Any) -> dict[str, Any]:
        shown = real(self, now, zones, decision)
        shown.pop("calling_emitters", None)
        return shown

    monkeypatch.setattr(control_module.ControlUnit, "_call_shown", without_kinds)
    without = await run()
    assert without[3] == ()
    assert without[:3] == with_kinds[:3]


async def test_diagnostics_hold_the_calling_emitters_as_pairs_and_redact_as_before(
    rig: Rig,
) -> None:
    """The dump of the control status carries ``calling_emitters`` as pairs of a circuit and
    its kinds; the room's entity stays out of it, as before. The dump's redactor turns every
    tuple of the status into a list (as for ``calling_circuits``), so the pairs are lists."""
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await start(rig)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    status = result["control"]["status"]
    assert status["calling_emitters"] == [["main", ["radiator"]]]
    assert status["calling_circuits"] == ["main"]
    assert rig.zones.entities["living"] not in json.dumps(result)
