"""W68: what the guards of the assistants' tools and of the diagnostics file share — a house with
everything 0.4 added switched on, every tool asked at once (the nine the plugin offers, found as
they are, not named), a journal with an entry of every kind, and Home Assistant's own stores read
again as after a restart.

Written from the plan (``docs/en/development/plans/plan-w68-failed-reads.md``) and from the
interfaces of the plugin and of Home Assistant, not from the new code: a tool added later is asked
by the same walk.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.components.homeassistant import exposed_entities
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.json import json_bytes

from custom_components.vtherm_smart_boiler.advice import ROOM_CANNOT_CALL, room_key
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.advice import Advice
from custom_components.vtherm_smart_boiler.core.journal import (
    Cause,
    Change,
    Ended,
    Entry,
    Kind,
    ValvesCause,
)
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause as HoldCause
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .test_control import STRAIGHT_CIRCUIT, Rig
from .test_llm import call, expose, exposure, tools
from .valve_guard_house import House, asking, lose, open_house, quiet, relay_room, valve_room
from .valve_hold_support import regulated, vt, vt_asks

# What a tool is asked with where it takes arguments: as much of the journal as it tells.
ARGUMENTS: dict[str, dict[str, Any]] = {"journal": {"hours": 168, "limit": 200}}
DIAGNOSTICS = "diagnostics"
COLD = 5.0  # below 7 °C


async def ask_tools(rig: Rig) -> dict[str, dict[str, Any]]:
    """Every tool the plugin offers to the assistant asking, by its short name, asked once. A tool
    that answers an error fails the test: a running entry has an answer for each."""
    found: dict[str, dict[str, Any]] = {}
    for name in tools(rig.hass):
        short = name.removeprefix(f"{DOMAIN}__")
        result = await call(rig.hass, short, **ARGUMENTS.get(short, {}))
        assert result.error is False, (short, result.data)
        found[short] = json.loads(json.dumps(result.data, allow_nan=False))
    assert found, "the plugin offers no tool"
    return found


async def ask_everything(rig: Rig) -> dict[str, dict[str, Any]]:
    """``ask_tools`` and the diagnostics file of the running entry."""
    assert rig.entry is not None
    found = await ask_tools(rig)
    file = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found[DIAGNOSTICS] = json.loads(json.dumps(file, allow_nan=False, default=str))
    return found


# --- walking an answer ----------------------------------------------------------------------------


def leaves(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[tuple[Any, ...], Any]]:
    """Every value of the answer that holds nothing inside it, with the way to it: the keys and the
    positions. An empty list or mapping is a leaf too (it is a value: nothing in it)."""
    if isinstance(node, dict) and node:
        for key, child in node.items():
            yield from leaves(child, (*path, key))
    elif isinstance(node, list) and node:
        for index, child in enumerate(node):
            yield from leaves(child, (*path, index))
    else:
        yield path, node


def strings(node: Any) -> Iterator[str]:
    """Every text in the answer: its values and its keys."""
    if isinstance(node, dict):
        for key, child in node.items():
            yield str(key)
            yield from strings(child)
    elif isinstance(node, list):
        for child in node:
            yield from strings(child)
    elif isinstance(node, str):
        yield node


# --- Home Assistant's own stores, read again ------------------------------------------------------


async def read_back(registry: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """A registry's store as Home Assistant writes it, read by its own reader: what it holds now is
    put through JSON, as a file is, and loaded again over itself."""
    stored = json.loads(json_bytes(registry._data_to_save()))

    async def kept() -> Any:
        return stored

    with monkeypatch.context() as patched:
        patched.setattr(registry._store, "async_load", kept)
        if hasattr(registry, "_loaded_event"):  # the device and entity registries load once
            registry._loaded_event.clear()
        await registry._async_load()


async def stores_read_again(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    """Home Assistant's issue, device and entity registries and its list of exposed entities, as
    they stand after a restart: what each writes to its store, read back by its own reader."""
    await read_back(dr.async_get(hass), monkeypatch)
    await read_back(er.async_get(hass), monkeypatch)
    await read_back(ir.async_get(hass), monkeypatch)
    exposed = hass.data[exposed_entities.DATA_EXPOSED_ENTITIES]
    stored = json.loads(json_bytes(exposed._data_to_save()))

    async def kept() -> Any:
        return stored

    with monkeypatch.context() as patched:
        patched.setattr(exposed._store, "async_load", kept)
        await exposed._async_load_data()


async def restart(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """Home Assistant's restart as near as a test comes: the entry's run ends (its stop writes its
    stores), Home Assistant's own stores are read again, and the entry is set up anew from what
    was stored."""
    assert rig.entry is not None
    hass = rig.hass
    assert await hass.config_entries.async_unload(rig.entry.entry_id)
    await hass.async_block_till_done()
    await stores_read_again(hass, monkeypatch)
    assert await hass.config_entries.async_setup(rig.entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.config_entries.async_get_entry(rig.entry.entry_id) is rig.entry


async def expose_all(rig: Rig, *entities: str) -> None:
    """The plugin's own "Control state" and each of ``entities`` exposed to the assistant."""
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    for entity in entities:
        expose(rig.hass, entity)


# --- a house with everything switched on ----------------------------------------------------------

# A hidden room is found by a name nothing else holds: never by chance.
QUARTZ, ONYX = "zzquartz", "zzonyx"
# A parent thermostat that drives rooms of the house and is not exposed to the assistant.
JADE = "zzjade"


@dataclass
class Rich:
    """The house ``rich_house`` made: its rooms' thermostats by name, which of them are not exposed,
    and the valves and relays of each."""

    house: House
    rooms: dict[str, str]
    parts: dict[str, list[str]] = field(default_factory=dict)  # a room's valves or relays
    hidden: tuple[str, ...] = ()
    parent: str | None = None  # the entity ID of a parent that is not exposed, where there is one

    def hidden_words(self) -> list[str]:
        """What names a room that is not exposed, and its valves and relays, in lower case: its
        distinctive word (the fakes build every ID and name on it) and every ID it has. A parent
        that is not exposed: its word and its ID."""
        words = list(self.hidden)
        for room in self.hidden:
            words += [self.rooms[room], *self.parts[room]]
        if self.parent is not None:
            words += [JADE, self.parent]
        return [word.lower() for word in words]

    def shown_rooms(self) -> dict[str, str]:
        """The rooms exposed to the assistant, by name."""
        return {room: entity for room, entity in self.rooms.items() if room not in self.hidden}


def rich_state(rig: Rig) -> str:
    """What control says, for a failed assertion's message."""
    state = rig.state("sensor", "control_state")
    return f"{state.state} {dict(state.attributes)}"


async def rich_house(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    *,
    hidden: tuple[str, ...] = (),
    hold_hidden: bool = False,
    parent_over: tuple[str, ...] = (),
) -> Rich:
    """A house under control with what 0.4 added, all on: the limit of open valves (hold and alarm)
    with a small room on a relay and rooms that lift the limits near freezing, "Keep the last valves
    open until the pump stops" with a valve held and the other valve refused, the least pause after
    heating; the rooms in every list the settings tool knows; a journal with an entry of every
    kind, two persistent repairs of which one is the plugin's own (raised as advice).

    The living room, the study (shut, outside the boiler), the bathroom (cold, a valve a little
    open) and the attic (a relay, a small room) are exposed to the assistant, with the valves and
    relays of each. ``hidden``: further rooms in every list, not exposed — ``QUARTZ`` on a valve
    VT regulates (cold, lifting the limits; held where ``hold_hidden``, else the living room is),
    ``ONYX`` on a relay (a small room). ``parent_over``: rooms (by their short names, exposed) that
    a parent thermostat ``JADE`` drives, a parent that is not exposed."""
    vt(monkeypatch, "14.0.0")
    rig.flame = True
    held = QUARTZ if QUARTZ in hidden and hold_hidden else "living"
    regulated_rooms = ["living", *([QUARTZ] if QUARTZ in hidden else [])]
    cold_valves = ["bath", *(room for room in regulated_rooms if room != held)]
    relays = ["attic", *([ONYX] if ONYX in hidden else [])]
    for room in regulated_rooms:
        if room not in rig.zones.entities:
            rig.zones.add(room)
        regulated(rig, room, 60 if room == held else 0)
        (asking if room == held else quiet)(rig, room)
    valve_room(rig, "study", 0, asks=False)
    valve_room(rig, "bath", 0, asks=False)
    for room in relays:
        relay_room(rig, room, "off", asks=False)
    rig.zones.set_helper("on")
    rooms = dict(rig.zones.entities)
    parent: str | None = None
    if parent_over:  # the parent is no room of the house: it is in no list, and not exposed
        parent = rig.zones.add(JADE, hvac_action="idle", valve_open_percent=0, on_percent=0.0)
        rig.zones.configure(
            JADE,
            used_by_controls_central_boiler=False,
            thermostat_type="thermostat_over_climate",
            underlying_entity_ids=[rooms[room] for room in parent_over],
        )
    onyx = [rooms[room] for room in hidden if room == ONYX]
    quartz = [rooms[room] for room in hidden if room == QUARTZ]
    circuit = STRAIGHT_CIRCUIT | {
        "max_flow": 45,  # underfloor rooms on an unmixed circuit need the highest water
        "outside_boiler": [rooms["study"], *onyx],
        "underfloor": [rooms["bath"], *onyx],
        "convectors": [rooms["living"], *quartz],
    }
    house = await open_house(
        rig,
        "water",
        None,
        circuits=[circuit],
        outdoor_cutoff=False,
        hold_last_valves=True,
        least_pause=True,
        least_pause_min=5,
        valve_guard_small_rooms=[rooms["attic"], *onyx],
        valve_guard_frost_kept=[rooms["living"], rooms["study"]],
    )
    parts = {
        room: [
            *(rig.zones.thermostats[room].settings.get("opening_degree_entity_ids") or []),
            *(rig.zones.thermostats[room].settings.get("underlying_entity_ids") or []),
        ]
        for room in rooms
    }
    rich = Rich(house, rooms, parts, hidden, parent)
    await expose_all(
        rig,
        *rich.shown_rooms().values(),
        *(part for room in rich.shown_rooms() for part in parts[room]),
    )
    await house.run(120)
    assert ("ch", True) in rig.gateway.calls, rich_state(rig)
    # VT asks to close the valve of the room that is the last to heat: the plugin keeps it open.
    assert await vt_asks(rig, 60, held) is None  # an opening is VT's own
    decision = await vt_asks(rig, 0, held)
    assert decision is not None
    assert decision.handled is True, rich_state(rig)
    for room in regulated_rooms:  # and VT closes the other regulated valve: not kept open
        if room != held:
            await vt_asks(rig, 0, room)
    await house.run(30)
    # Now the cold rooms ask: a valve a little open, a relay.
    for room in cold_valves:
        rig.zones.set_valve(room, 10)
        asking(rig, room, 1.0, current_temperature=COLD, temperature=20.0)
    for room in relays:
        asking(rig, room, 1.0, current_temperature=COLD, temperature=20.0)
    await house.run(60)
    await raise_repairs(rig, rich)
    seed_journal(rig, rich)
    await house.run(30)
    return rich


async def lose_valves(rig: Rig, rich: Rich) -> None:
    """A valve of the bathroom, and of the hidden room where there is one, can no longer be read:
    the limit of open valves cannot tell whether it may start, and the alarm for it comes, naming
    the rooms (each only where exposed) and the valves."""
    rooms = ["bath", *(room for room in rich.hidden if room == QUARTZ)]
    for room in rooms:
        lose(rig, room)
    await rich.house.run(20 * 60, step=30)


async def raise_repairs(rig: Rig, rich: Rich) -> None:
    """Two repairs that outlive a restart: one the plugin raises itself (advice, stored beside the
    run), one as Home Assistant keeps any integration's."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    for room, entity in rich.rooms.items():
        name = rig.zones.thermostats[room].name
        advice = Advice(
            ROOM_CANNOT_CALL,
            ROOM_CANNOT_CALL,
            {"room": name, "count": "1", "threshold": "50 %"},
            subject=room_key(rig.hass, entity),
        )
        coordinator.advice.show(advice)
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        f"vt_thermostats_not_counted_{rig.entry.entry_id}",
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key="vt_thermostats_not_counted",
        translation_placeholders={"zone": rig.zones.thermostats["living"].name},
    )
    await rig.hass.async_block_till_done()


def seed_journal(rig: Rig, rich: Rich) -> None:
    """An entry of every kind the journal has, the rooms' among them: a hold of a valve in a room
    exposed and one not, and a save of the settings that changed every list of rooms."""
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    assert journal is not None
    rooms = rich.rooms
    first_hidden = rich.hidden[0] if rich.hidden else None
    at = rig.freezer.time_to_freeze.timestamp() - 600.0
    entries: list[Entry] = []
    for number, kind in enumerate(Kind):
        moment = at + number
        subject: str | None = None
        cause: str | None = None
        reasons: tuple[str, ...] = ("demand",)
        if kind in (Kind.ALARM_ON, Kind.ALARM_CHANGED, Kind.ALARM_OFF):
            subject = "alarm_valves_not_known"
            reasons = ("valves_not_known",)
        elif kind in (Kind.BUILDING_RESET, Kind.BUILDING_RESTORED):
            subject = ParameterKey.LOSS_COEFFICIENT.value
            reasons = ()
        elif kind in (Kind.MIXING_TARGET, Kind.MIXING_CLOSED):
            subject = "main"
        elif kind in (Kind.VALVE_HOLD, Kind.VALVE_HOLD_END):
            subject = rooms["living"]
            reasons = ()
        elif kind is Kind.SETTINGS:
            subject = "settings"
            reasons = ("control",)
        if kind in (Kind.STARTED, Kind.STOPPED):
            cause = Cause.RELOAD.value
        elif kind is Kind.ALARM_OFF:
            cause = Ended.CLEARED.value
        elif kind in (Kind.VALVES_HELD, Kind.VALVES_HELD_END):
            cause = ValvesCause.TOO_CLOSED.value
        elif kind is Kind.VALVE_HOLD_END:
            cause = HoldCause.PUMP_STOPPED.value
        elif kind is Kind.CUTOFF_END:
            cause = "below"
        elif kind is Kind.MIXING_CLOSED:
            cause = "too_hot"
        entries.append(
            Entry(
                moment,
                kind,
                reasons,
                value=30.0,
                previous=25.0,
                subject=subject,
                level="warning" if kind in (Kind.ALARM_ON, Kind.ALARM_CHANGED) else None,
                cause=cause,
                duration=60.0 if kind in (Kind.ALARM_OFF, Kind.VALVES_HELD_END) else None,
                threshold=50.0 if kind in (Kind.VALVES_HELD, Kind.CUTOFF_START) else None,
            )
        )
    lists = {
        "control.valve_guard_small_rooms": ((), tuple(rooms[room] for room in rich.hidden)),
        "control.valve_guard_frost_kept": (tuple(rooms.values()), (rooms["living"],)),
        "circuits.1.outside_boiler": ((), (rooms["study"], *(rooms[r] for r in rich.hidden))),
        "circuits.1.underfloor": ((rooms["bath"],), ()),
        "circuits.1.convectors": ((), (rooms["living"],)),
    }
    entries.append(
        Entry(
            at + 100.0,
            Kind.SETTINGS,
            ("control", "circuits"),
            subject="page",
            changes=(
                *(Change(name, before, after) for name, (before, after) in lists.items()),
                Change("control.valve_guard", False, True),
            ),
        )
    )
    if first_hidden is not None:  # a hold in a room that is not exposed
        entries.append(
            Entry(at + 101.0, Kind.VALVE_HOLD, subject=rooms[first_hidden]),
        )
        entries.append(
            Entry(
                at + 102.0,
                Kind.VALVE_HOLD_END,
                subject=rooms[first_hidden],
                cause=HoldCause.PUMP_STOPPED.value,
            ),
        )
    journal._add(entries)
