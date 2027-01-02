"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R39, R41; the contract
``research/2026-12-31-plan-w61/contract-w9-3.md``, 3): what the assistants' tools and the
diagnostics download tell of "Keep the last valves open until the pump stops" (``llm.py``,
``diagnostics.py``).

Written from the plan and the contract, not from the code. The status tool's
``control.hold_last_valves``: whether it is on, whether it can act in this house and, where not,
each thing in its way; "not known" is ``None``, never false; the valves held now or being closed, a
room and a valve each named only where its own entity is exposed to the assistant; a note an
earlier run left is not told. The journal tool gives a hold's room only where its thermostat is
exposed. The diagnostics' ``control.valve_hold``: every note, the earlier run's too, no entity ID
anywhere in the file, also of one that is gone; a part that fails says so and breaks nothing. Every
answer goes through strict JSON.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import json_bytes

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.valve_writer import HeldShown, HeldValve, ValveWriter
from custom_components.vtherm_smart_boiler.websocket_api import own_entities

from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    relay_options,
    rig,  # noqa: F401
    set_up,
)
from .test_llm import answer, expose, exposure, settings_of, tools
from .test_websocket import monitoring
from .valve_hold_support import (
    BAD,
    NO_ROOM,
    ROOM,
    SWITCH,
    VALVE,
    bad_id,
    heats,
    held,
    house,
    notes,
    nothing_told,
    regulated,
    running,
    vt,
    vt14,  # noqa: F401
    vt_asks,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "vt14")

KEYS = {
    "on", "can_act", "cannot_act_because", "held_count", "held", "shut_late_count", "shut_late",
    "not_held_count", "not_held",
}  # fmt: skip
HELD_KEYS = {"room", "valve", "since", "closing", "did_not_close"}
GONE_ROOM, GONE_VALVE = "climate.gone_room", "number.gone_valve"
DUMP_KEYS = {"on", "vt_lets", "valves", "shut_by_us", "not_held"}
DUMPED_VALVE_KEYS = {"room", "valve", "state", "since", "cause", "did_not_close"}
NOT_CLOSED_S = 700.0  # past R39's 10 minutes


async def assisted(rig: Rig) -> None:
    """The assistant set up, with the plugin's "Control state" exposed and nothing else."""
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


async def told(rig: Rig) -> dict[str, Any]:
    """The status tool's block, through strict JSON."""
    found = await answer(rig.hass, "boiler_status")
    json.dumps(found, allow_nan=False)
    block = dict(found["control"]["hold_last_valves"])
    assert set(block) == KEYS
    assert all(set(valve) == HELD_KEYS for valve in block["held"])
    return block


async def dumped(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json_bytes(result)  # as Home Assistant writes the download: a NaN is a null there
    return dict(result)


def hold_of(result: dict[str, Any]) -> dict[str, Any]:
    found = dict(result["control"]["valve_hold"])
    assert set(found) == DUMP_KEYS
    assert all(set(valve) == DUMPED_VALVE_KEYS for valve in found["valves"])
    return found


def nothing_personal(result: dict[str, Any]) -> None:
    """No entity ID of a room or a valve, held, left or gone, anywhere in the file."""
    text = json_bytes(result).decode()
    for needle in (ROOM, VALVE, GONE_ROOM, GONE_VALVE, "fake living"):
        assert needle not in text, needle


def a_time(value: Any) -> bool:
    return isinstance(value, str) and datetime.fromisoformat(value) is not None


def note_left(storage: dict[str, Any], entry_id: str, room: str, valve: str) -> None:
    """What a run before this one stored as it held a valve open, and then fell."""
    key = f"{DOMAIN}.{entry_id}.held_valves"
    kept = {"room_id": room, "valve": valve, "closed": 0.0, "stood_at": 60.0}
    storage[key] = {"version": 1, "key": key, "data": [kept | {"closing_entity": None}]}


async def with_a_note_left(rig: Rig, room: str = ROOM, valve: str = VALVE) -> None:
    """A start after a crash in a hold: the valve still open, VT not there yet."""
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    entry = add_current_entry(rig, house(rig, **{SWITCH: True}))
    note_left(rig.storage, entry.entry_id, room, valve)
    await set_up(rig, entry)
    await rig.advance(20)


async def closing(rig: Rig) -> None:
    """A hold that has ended — a window opened — with a valve that takes no command."""
    await held(rig)
    rig.hass.states.async_set("binary_sensor.fake_living_window", "on")
    await rig.advance(30)


def told_with(rig: Rig, shown: HeldShown) -> dict[str, Any]:
    """The status tool's block with control's status showing these valves, read in one breath, so
    that nothing else of the plugin sees them."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    control = coordinator.control
    ask = plugin_llm.Ask(rig.hass, coordinator, {}, "°C", "conversation")
    before = control.status
    control._status = replace(before, held_valves=shown)
    try:
        found = plugin_llm._hold_last_valves_now(ask, control)
    finally:
        control._status = before
    json.dumps(found, allow_nan=False)
    return found


# --- the status tool: on, and whether it can act --------------------------------------------------


@pytest.mark.parametrize("value", [True, False, None])
async def test_a_house_where_it_can_act_says_so_on_or_off(rig: Rig, value: bool | None) -> None:
    regulated(rig)
    await running(rig, **({} if value is None else {SWITCH: value}))
    await assisted(rig)
    assert await told(rig) == {
        "on": value is True,
        "can_act": True,
        "cannot_act_because": [],
        "held_count": 0,
        "held": [],
        "shut_late_count": 0,
        "shut_late": [],
        "not_held_count": 0,
        "not_held": [],
    }


@pytest.mark.parametrize("bad", BAD, ids=bad_id)
async def test_a_wrong_stored_value_is_told_off_and_breaks_no_tool(rig: Rig, bad: Any) -> None:
    """Negative (wrong type, a number for a flag, NaN, a list, nothing): off, as control reads it;
    the settings tool answers too, in strict JSON."""
    regulated(rig)
    await running(rig, **{SWITCH: bad})
    await assisted(rig)
    assert (await told(rig))["on"] is False
    json.dumps(await answer(rig.hass, "settings"), allow_nan=False)


@pytest.mark.parametrize("value", [True, False])
@pytest.mark.parametrize("version", ["13.1.1", "12.1.1", "", "abc", None])
async def test_an_older_vt_or_one_not_known_is_the_one_reason(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str | None, value: bool
) -> None:
    vt(monkeypatch, version)
    regulated(rig)
    await running(rig, **{SWITCH: value})
    await assisted(rig)
    found = await told(rig)
    assert (found["on"], found["can_act"]) == (value, False)
    assert found["cannot_act_because"] == ["vt_older_than_14"]


async def test_a_bypass_is_the_one_reason(rig: Rig) -> None:
    regulated(rig)
    await running(rig, boiler={"bypass": True}, **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["bypass"])


async def test_no_flame_signal_is_the_one_reason_on_a_gateway(rig: Rig) -> None:
    regulated(rig)
    await running(rig, without=(Signal.FLAME.value,), **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["no_flame_signal"])


async def test_on_the_relay_path_no_flame_is_no_reason(rig: Rig) -> None:
    regulated(rig)
    signals = tuple(signal for signal in SIGNALS if signal is not Signal.FLAME)
    await running(rig, base=relay_options(rig.zones, signals), **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (True, [])


@pytest.mark.parametrize("kind", ["over_valve", "relay", "plain head", "other automation"])
async def test_no_fitting_valve_is_the_one_reason(rig: Rig, kind: str) -> None:
    """A valve VT does not regulate, a relay, a head that tells no opening — or a valve VT
    regulates on a circuit of other automation."""
    circuits = None
    if kind == "over_valve":
        rig.zones.give_valves("living", 60, kind="over_valve")
    elif kind == "relay":
        rig.zones.give_relays("living", ["on"])
    elif kind == "other automation":
        regulated(rig)
        circuits = [{"id": "main", "control": "separate", "request_entity": "switch.asks"}]
    await running(rig, circuits=circuits, **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["no_fitting_valve"])


async def test_a_valve_only_in_a_room_outside_the_boiler_does_not_fit(rig: Rig) -> None:
    bypass = rig.zones.add("bypass", hvac_action="idle")
    regulated(rig, "bypass")
    rig.zones.configure("bypass", used_by_controls_central_boiler=False)
    await running(rig, circuits=[STRAIGHT_CIRCUIT | {"outside_boiler": [bypass]}])
    await assisted(rig)
    assert (await told(rig))["cannot_act_because"] == ["no_fitting_valve"]


async def test_everything_in_its_way_is_told_at_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    vt(monkeypatch, "13.0.2")
    await running(rig, boiler={"bypass": True}, without=(Signal.FLAME.value,), **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert found["can_act"] is False
    assert sorted(found["cannot_act_because"]) == [
        "bypass",
        "no_fitting_valve",
        "no_flame_signal",
        "vt_older_than_14",
    ]


async def test_before_vt_has_told_a_room_it_is_not_known_never_false(rig: Rig) -> None:
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert found["can_act"] is None
    assert found["cannot_act_because"] == []
    rig.zones.hand_over()
    assert (await told(rig))["can_act"] is True


async def test_what_is_known_to_be_in_its_way_is_false_even_with_no_room_told(rig: Rig) -> None:
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig, boiler={"bypass": True})
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["bypass"])


async def test_while_vt_reloads_the_rooms_it_told_earlier_still_count(rig: Rig) -> None:
    regulated(rig)
    await running(rig)
    await rig.advance(20)
    await assisted(rig)
    assert (await told(rig))["can_act"] is True
    rig.zones.withdraw()
    assert (await told(rig))["can_act"] is True


async def test_the_only_room_with_a_valve_disabled_in_vt_leaves_no_fitting_valve(rig: Rig) -> None:
    """The only room with a valve VT regulates is disabled in VT (its climate stays in the
    registry), another room held: "no_fitting_valve", as the form notes "hold_note_no_room"; the
    same after the plugin's reload; handed over again, the valve fits."""
    from .harness import restart_entry

    regulated(rig)
    rig.zones.add("kitchen", hvac_action="idle")  # a room without a valve VT regulates
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    await assisted(rig)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (True, [])
    assert NO_ROOM not in await notes(rig)
    rig.zones.stop("living")
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["no_fitting_valve"])
    assert NO_ROOM in await notes(rig)  # what the form says of it
    assert rig.entry is not None
    await restart_entry(rig.hass, rig.entry)
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (False, ["no_fitting_valve"])
    assert NO_ROOM in await notes(rig)
    rig.zones.hand("living")
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (True, [])
    assert NO_ROOM not in await notes(rig)


async def test_while_vt_reloads_all_its_thermostats_no_fitting_valve_is_not_told(rig: Rig) -> None:
    """VT holds no thermostat at all for a while: the answer stays as it was before the reload —
    a fitting valve still fits — and "no_fitting_valve" is not told, also where a room's valve had
    been disabled before."""
    regulated(rig)
    rig.zones.add("kitchen", hvac_action="idle")
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    await assisted(rig)
    rig.zones.withdraw()
    found = await told(rig)
    assert (found["can_act"], found["cannot_act_because"]) == (True, [])
    rig.zones.hand_over()
    rig.zones.stop("living")
    assert (await told(rig))["cannot_act_because"] == ["no_fitting_valve"]
    rig.zones.withdraw()
    assert "no_fitting_valve" not in (await told(rig))["cannot_act_because"]


async def test_control_not_set_up_tells_nothing_of_it(hass: HomeAssistant) -> None:
    _boiler, entry = await monitoring(hass)
    await exposure(hass)
    expose(hass, next(iter(own_entities(hass, entry.runtime_data).values())))
    found = await answer(hass, "boiler_status")
    assert found["control"] is None


# --- the status tool: the valves held -------------------------------------------------------------


@pytest.mark.parametrize("valve_exposed", [False, True])
@pytest.mark.parametrize("room_exposed", [False, True])
async def test_a_held_valve_is_counted_and_each_name_told_only_where_its_entity_is_exposed(
    rig: Rig, room_exposed: bool, valve_exposed: bool
) -> None:
    """The room by its thermostat, the valve by its own entity: one exposed says nothing of the
    other."""
    await held(rig)
    await assisted(rig)
    expose(rig.hass, ROOM, room_exposed)
    expose(rig.hass, VALVE, valve_exposed)
    found = await told(rig)
    assert (found["on"], found["can_act"], found["held_count"]) == (True, True, 1)
    [valve] = found["held"]
    assert bool(valve["room"]) is room_exposed
    assert bool(valve["valve"]) is valve_exposed
    if not room_exposed:
        assert valve["room"] is None
        assert ROOM not in json.dumps(found)
    if not valve_exposed:
        assert valve["valve"] is None
        assert VALVE not in json.dumps(found)
    assert a_time(valve["since"])
    assert (valve["closing"], valve["did_not_close"]) == (False, False)


async def test_once_vt_opens_the_valve_nothing_is_told_as_held(rig: Rig) -> None:
    await held(rig)
    await assisted(rig)
    assert (await told(rig))["held_count"] == 1
    assert await vt_asks(rig, 60) is None
    await rig.advance(10)
    found = await told(rig)
    assert (found["held_count"], found["held"]) == (0, [])


async def test_a_valve_being_closed_and_one_that_did_not_close_are_told_so(rig: Rig) -> None:
    await closing(rig)
    await assisted(rig)
    [valve] = (await told(rig))["held"]
    assert (valve["closing"], valve["did_not_close"]) == (True, False)
    await rig.advance(NOT_CLOSED_S)
    found = await told(rig)
    assert found["held_count"] == 1
    assert (found["held"][0]["closing"], found["held"][0]["did_not_close"]) == (True, True)


async def test_a_note_an_earlier_run_left_is_not_told_as_held(rig: Rig) -> None:
    await with_a_note_left(rig)
    await assisted(rig)
    expose(rig.hass, ROOM)
    expose(rig.hass, VALVE)
    assert rig.entry is not None
    [left] = rig.entry.runtime_data.control.status.held_valves.valves
    assert left.state == "left"
    found = await told(rig)
    assert (found["held_count"], found["held"]) == (0, [])


@pytest.mark.parametrize("since", [math.nan, math.inf, -math.inf], ids=repr)
async def test_a_moment_that_is_no_number_is_told_as_none(rig: Rig, since: float) -> None:
    """Negative: never as a time, and the answer stays strict JSON."""
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(10)
    await assisted(rig)
    found = told_with(rig, HeldShown((HeldValve(ROOM, VALVE, "held", since),)))
    [valve] = found["held"]
    assert valve["since"] is None


async def test_a_held_valve_gone_from_home_assistant_is_counted_and_not_named(rig: Rig) -> None:
    """Negative (missing): neither its entity nor its room is there any more."""
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(10)
    await assisted(rig)
    gone = HeldShown((HeldValve(GONE_ROOM, GONE_VALVE, "closing", 1.8e9),))
    found = told_with(rig, gone)
    assert found["held_count"] == 1
    assert (found["held"][0]["room"], found["held"][0]["valve"]) == (None, None)
    assert "gone" not in json.dumps(found)


# --- the rooms tool: whether the plugin holds a valve of the room open ----------------------------

BATH = "climate.fake_bath"


async def held_open(rig: Rig) -> dict[str, Any]:
    """``held_open`` by room, as the rooms tool tells it, through strict JSON."""
    found = await answer(rig.hass, "rooms")
    json.dumps(found, allow_nan=False)
    return {room["entity_id"]: room["held_open"] for room in found["rooms"]}


async def both_rooms(rig: Rig) -> None:
    await assisted(rig)
    expose(rig.hass, ROOM)
    expose(rig.hass, BATH)


def writer_shows(monkeypatch: pytest.MonkeyPatch, *valves: HeldValve) -> None:
    monkeypatch.setattr(ValveWriter, "shown", property(lambda _self: HeldShown(valves)))


async def test_the_rooms_tool_says_whose_valve_is_held_and_whose_is_not(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await held(rig)
    await both_rooms(rig)
    assert await held_open(rig) == {ROOM: True, BATH: False}
    assert await vt_asks(rig, 60) is None  # VT opens it again: the valve is VT's own
    await rig.advance(10)
    assert await held_open(rig) == {ROOM: False, BATH: False}


async def test_the_rooms_tool_says_so_of_a_valve_being_closed_too(rig: Rig) -> None:
    """It still stands open, though its room does not call."""
    await closing(rig)
    await assisted(rig)
    expose(rig.hass, ROOM)
    assert await held_open(rig) == {ROOM: True}
    await rig.advance(NOT_CLOSED_S)  # and where it does not close
    assert await held_open(rig) == {ROOM: False}  # that is the alarm's from then on


@pytest.mark.parametrize("value", [None, False, True])
async def test_with_nothing_held_the_rooms_tool_says_no(rig: Rig, value: bool | None) -> None:
    await heats(rig, **({} if value is None else {SWITCH: value}))
    await assisted(rig)
    expose(rig.hass, ROOM)
    assert await held_open(rig) == {ROOM: False}


async def test_a_held_valve_of_a_room_not_exposed_is_not_told(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await held(rig)
    await assisted(rig)
    expose(rig.hass, BATH)
    expose(rig.hass, VALVE)
    found = await answer(rig.hass, "rooms")
    assert [room["entity_id"] for room in found["rooms"]] == [BATH]
    assert found["rooms"][0]["held_open"] is False
    assert ROOM not in str(found)
    assert VALVE not in str(found)


async def test_a_valve_an_earlier_run_left_is_not_known_neither_yes_nor_no(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nobody has judged yet whether it still stands open for the pump. Another valve of the same
    room that is held is known, and so is another room."""
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await heats(rig, **{SWITCH: True})
    await both_rooms(rig)
    left = HeldValve(ROOM, VALVE, "left", 1.8e9)
    writer_shows(monkeypatch, left)
    assert await held_open(rig) == {ROOM: None, BATH: False}
    writer_shows(monkeypatch, left, HeldValve(ROOM, "number.fake_living_valve_1", "held", 1.8e9))
    assert await held_open(rig) == {ROOM: True, BATH: False}
    monkeypatch.undo()


async def test_a_writer_that_fails_makes_it_not_known_and_leaves_the_rest_of_the_rooms(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative: never a "no" nobody can answer for, and the answer stays whole."""
    await held(rig)
    await assisted(rig)
    expose(rig.hass, ROOM)
    before = (await answer(rig.hass, "rooms"))["rooms"][0]

    def fails(_self: ValveWriter) -> HeldShown:
        raise RuntimeError("the writer fails")

    with monkeypatch.context() as broken:
        broken.setattr(ValveWriter, "shown", property(fails))
        [room] = (await answer(rig.hass, "rooms"))["rooms"]
    assert room == before | {"held_open": None}


async def test_a_held_valve_of_a_room_gone_from_vt_adds_no_room(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative (missing, mixed up): a note of a room VT does not know is no room of the answer."""
    await heats(rig, **{SWITCH: True})
    await assisted(rig)
    expose(rig.hass, ROOM)
    writer_shows(monkeypatch, HeldValve(GONE_ROOM, GONE_VALVE, "held", 1.8e9))
    assert await held_open(rig) == {ROOM: False}
    monkeypatch.undo()


async def test_the_rooms_tool_describes_it(rig: Rig) -> None:
    regulated(rig)
    await running(rig)
    await assisted(rig)
    description = tools(rig.hass)[f"{DOMAIN}__rooms"].description or ""
    assert "held_open" in description
    assert "null: not known" in description


# --- the other tools ------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [None, True, False])
async def test_the_settings_tool_tells_the_setting(rig: Rig, value: bool | None) -> None:
    regulated(rig)
    await running(rig, **({} if value is None else {SWITCH: value}))
    await assisted(rig)
    row = settings_of(await answer(rig.hass, "settings"))[f"control.{SWITCH}"]
    assert row["value"] is (value is True)
    assert row["default"] is False
    assert row["group"] == "mode"
    assert "Keep the last valves open until the pump stops" in row.values()


async def test_the_tools_describe_it(rig: Rig) -> None:
    regulated(rig)
    await running(rig)
    await assisted(rig)
    found = tools(rig.hass)
    status = found[f"{DOMAIN}__boiler_status"].description or ""
    for word in (SWITCH, *KEYS, *(HELD_KEYS - {"room", "valve", "since"}), "only_held_valves"):
        assert word in status, word
    for reason in ("vt_older_than_14", "bypass", "no_flame_signal", "no_fitting_valve"):
        assert reason in status, reason
    journal = found[f"{DOMAIN}__journal"].description or ""
    assert "valve_hold" in journal
    assert "valve_hold_end" in journal
    assert SWITCH in (found[f"{DOMAIN}__settings"].description or "")


@pytest.mark.parametrize("room_exposed", [False, True])
async def test_the_journal_names_a_holds_room_only_where_its_thermostat_is_exposed(
    rig: Rig, room_exposed: bool
) -> None:
    await closing(rig)
    await assisted(rig)
    expose(rig.hass, ROOM, room_exposed)
    expose(rig.hass, VALVE)  # the valve exposed says nothing of the room
    found = await answer(rig.hass, "journal", hours=1)
    json.dumps(found, allow_nan=False)
    entries = [e for e in found["entries"] if e["kind"].startswith("valve_hold")]
    assert [e["kind"] for e in entries] == ["valve_hold_end", "valve_hold"]  # newest first
    end, start = entries
    assert end["cause"] == "window"
    assert end["cause_text"]
    assert "cause" not in start
    for entry in entries:
        assert a_time(entry["time"])
        if room_exposed:
            assert entry["subject"] == ROOM
            assert entry["subject_name"]
        else:
            assert not {"subject", "subject_name"} & set(entry)
            assert ROOM not in json.dumps(entry)
            assert "fake living" not in json.dumps(entry)


async def test_stored_holds_that_cannot_be_used_never_break_the_journal_tool(rig: Rig) -> None:
    """Negative (missing and unknown parts): the room or the cause absent, a cause of a later
    version, a room that is gone."""
    regulated(rig)
    await running(rig)
    await assisted(rig)
    assert rig.entry is not None
    ask = plugin_llm.Ask(rig.hass, rig.entry.runtime_data, {}, "°C", "conversation")
    for stored in (
        {"at": 1.0, "kind": "valve_hold"},
        {"at": 1.0, "kind": "valve_hold", "subject": None},
        {"at": 1.0, "kind": "valve_hold", "subject": GONE_ROOM},
        {"at": 1.0, "kind": "valve_hold_end", "subject": GONE_ROOM},
        {"at": 1.0, "kind": "valve_hold_end", "subject": ROOM, "cause": "from_the_future"},
    ):
        entry = plugin_llm._entry(ask, stored)
        json.dumps(entry, allow_nan=False)
        assert entry["kind"] == stored["kind"]
        assert entry["text"]
        assert "subject" not in entry, stored  # none of these is exposed


# --- the diagnostics ------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [True, False, None])
async def test_the_diagnostics_tell_the_option_and_what_vt_lets(
    rig: Rig, value: bool | None
) -> None:
    regulated(rig)
    await running(rig, **({} if value is None else {SWITCH: value}))
    await rig.advance(10)
    assert hold_of(await dumped(rig)) == {
        "on": value is True,
        "vt_lets": True,
        "valves": [],
        "shut_by_us": [],
        "not_held": [],
    }


@pytest.mark.parametrize("version", ["13.0.2", "", None])
async def test_an_older_vt_is_told_apart_from_the_option(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    vt(monkeypatch, version)
    regulated(rig)
    await running(rig, **{SWITCH: True})
    found = hold_of(await dumped(rig))
    assert (found["on"], found["vt_lets"]) == (True, False)


@pytest.mark.parametrize("bad", BAD, ids=bad_id)
async def test_a_wrong_stored_value_is_dumped_as_off_and_leaves_the_file_whole(
    rig: Rig, bad: Any
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: bad})
    await rig.advance(10)
    result = await dumped(rig)
    assert hold_of(result)["on"] is False
    nothing_personal(result)


async def test_a_held_valve_is_dumped_redacted(rig: Rig) -> None:
    await held(rig)
    result = await dumped(rig)
    [valve] = hold_of(result)["valves"]
    assert valve["room"].startswith("entity_")
    assert valve["valve"].startswith("entity_")
    assert valve["room"] != valve["valve"]
    assert valve["state"] == "held"
    assert a_time(valve["since"])
    assert (valve["cause"], valve["did_not_close"]) == (None, False)
    nothing_personal(result)


async def test_a_valve_being_closed_is_dumped_with_why_and_whether_it_did_not_close(
    rig: Rig,
) -> None:
    await closing(rig)
    [valve] = hold_of(await dumped(rig))["valves"]
    assert (valve["state"], valve["cause"], valve["did_not_close"]) == ("closing", "window", False)
    await rig.advance(NOT_CLOSED_S)
    result = await dumped(rig)
    [valve] = hold_of(result)["valves"]
    assert (valve["state"], valve["did_not_close"]) == ("closing", True)
    nothing_personal(result)


async def test_a_note_of_an_earlier_run_is_dumped_too(rig: Rig) -> None:
    await with_a_note_left(rig)
    result = await dumped(rig)
    [valve] = hold_of(result)["valves"]
    assert (valve["state"], valve["did_not_close"]) == ("left", False)
    nothing_personal(result)


async def test_a_note_of_a_valve_and_a_room_gone_altogether_is_redacted_everywhere(
    rig: Rig,
) -> None:
    """Negative (missing): neither is in a state or in the registry; the status' own copy of the
    valves stands in the file as well."""
    await with_a_note_left(rig, GONE_ROOM, GONE_VALVE)
    result = await dumped(rig)
    [valve] = hold_of(result)["valves"]
    assert valve["room"].startswith("entity_")
    assert valve["valve"].startswith("entity_")
    assert result["control"]["status"]["held_valves"]["valves"]
    nothing_personal(result)


async def test_a_valve_shut_late_is_dumped_redacted_though_it_is_gone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    late = HeldShown((), ((GONE_ROOM, GONE_VALVE),))
    monkeypatch.setattr(ValveWriter, "shown", property(lambda _writer: late))
    await rig.advance(20)
    result = await dumped(rig)
    [one] = hold_of(result)["shut_by_us"]
    assert set(one) == {"room", "valve"}
    assert all(value.startswith("entity_") for value in one.values())
    nothing_personal(result)


@pytest.mark.parametrize("since", [math.nan, math.inf], ids=repr)
async def test_a_moment_that_is_no_number_is_dumped_as_none(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, since: float
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(10)
    odd = HeldShown((HeldValve(ROOM, VALVE, "held", since),))
    monkeypatch.setattr(ValveWriter, "shown", property(lambda _writer: odd))
    [valve] = hold_of(await dumped(rig))["valves"]
    assert valve["since"] is None


async def test_without_control_there_is_no_valve_hold(hass: HomeAssistant) -> None:
    _boiler, entry = await monitoring(hass)
    result = await async_get_config_entry_diagnostics(hass, entry)
    json.dumps(result, allow_nan=False)
    assert result["control"] is None


async def test_a_writer_that_fails_says_failed_and_leaves_the_rest(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative: the section cannot be read, while a valve is held: it says so in the words of the
    other parts there, the rest of control stands, and what the status still names is hidden."""
    await held(rig)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.status.held_valves.valves

    def failing(_writer: ValveWriter) -> HeldShown:
        raise RuntimeError("the valves could not be read")

    monkeypatch.setattr(ValveWriter, "shown", property(failing))
    result = await dumped(rig)
    assert result["control"]["valve_hold"] == {"failed": True}
    assert result["control"]["enabled"] is True
    assert result["control"]["status"]["held_valves"]["valves"]
    nothing_personal(result)


async def test_a_writer_that_fails_leaves_the_id_of_a_valve_gone_nowhere_in_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await with_a_note_left(rig, GONE_ROOM, GONE_VALVE)

    def failing(_writer: ValveWriter) -> HeldShown:
        raise RuntimeError("the valves could not be read")

    monkeypatch.setattr(ValveWriter, "shown", property(failing))
    result = await dumped(rig)
    assert result["control"]["valve_hold"] == {"failed": True}
    assert result["control"]["status"]["held_valves"]["valves"]  # the status still names it
    nothing_personal(result)


async def test_with_the_option_off_heating_is_told_as_ever(rig: Rig) -> None:
    """The option off beside a house that heats: nothing of it held, nothing in the way."""
    await heats(rig, **{SWITCH: False})
    await assisted(rig)
    found = await told(rig)
    assert (found["on"], found["can_act"], found["held"]) == (False, True, [])
    assert hold_of(await dumped(rig))["valves"] == []
