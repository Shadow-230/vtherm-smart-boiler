"""A house for the writer of the rooms' valves (W9, ``plan-w61-enough-flow.md`` R32 to R41).

What is real: the plugin's ``ValveWriter`` with its coordinator, its link and its feature manager,
Home Assistant's storage (kept in memory) and its services. What stands in: VT, by what it does at
a valve — it asks the plugin's manager before it writes, writes its value where nobody took the
writing over, and reports it —; the valves, which take what is written, or are deaf, slow or gone;
and control, which tells the writer at each step what the house is doing.

Who wrote what is kept apart: ``Valves.ours`` are the writings that came as a service call, which
only the plugin makes here, ``Valves.vts`` are VT's. The clock is the test's: ``House.later`` moves
Home Assistant's time and the writer's own running clock together, in control's steps.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import sys
import threading
from collections.abc import Callable, Coroutine, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.file import WriteError
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from vtherm_api.underlying_hooks import ValveCommand
from vtherm_api.valve_write import ValveWriteDecision, ValveWriteRequest

from custom_components.vtherm_smart_boiler import feature_manager
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardRoom, RoomWay
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause, HoldHouse, RunSeen
from custom_components.vtherm_smart_boiler.valve_writer import HoldEvent, HouseSeen, ValveWriter

from .harness import FakeBoiler, FakeZones

OPEN = 44.0  # where VT opens a valve, unless a test says otherwise
THRESHOLD = 10  # VT's opening threshold: a share under it is a closed valve
STEP_S = 10.0  # control's step
MINUTE = 60.0
# Long enough for a note to go: a writing, its reading back a minute later, and the store.
SETTLED_S = 100.0
STORE_WORD = "held_valves"


def vt_may_hold(monkeypatch: Any, answer: bool = True) -> None:
    """``vt_holds_valves`` answers ``answer``, wherever a module of the plugin took the name."""
    for name, module in list(sys.modules.items()):
        if name.startswith("custom_components.vtherm_smart_boiler") and hasattr(
            module, "vt_holds_valves"
        ):
            monkeypatch.setattr(module, "vt_holds_valves", lambda hass: answer)


async def settle(turns: int = 40) -> None:
    """Let everything that can run without time passing run."""
    for _ in range(turns):
        await asyncio.sleep(0)


@dataclass(frozen=True)
class Write:
    entity: str
    value: float
    at: float


class Valves:
    """The valves' entities. A writing of the plugin's comes as ``set_value`` of ``number`` or
    ``input_number``, VT's by ``vt_writes``; each is kept, whatever becomes of it."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.ours: list[Write] = []
        self.vts: list[Write] = []
        self.now: Callable[[], float] = lambda: 0.0
        self.deaf: set[str] = set()  # takes the command, does not move
        self.slow: dict[str, float] = {}  # seconds until a writing of ours arrives and returns
        self.radio: list[asyncio.Future[None]] = []  # the writings on their way to a slow valve
        self.refusing: set[str] = set()  # the service raises
        self.look: Callable[[str, float], None] | None = None  # looks at a writing of ours
        self.asked: list[object] = []  # the valves VT is asking for right now
        # What must never be, kept here as an error raised in the service would be the plugin's
        # to swallow: looked at when the house is taken down.
        self.wrong: list[str] = []
        self.dead = False  # a run that has ended writes nothing more
        for domain in ("number", "input_number"):
            hass.services.async_register(domain, "set_value", self._set_value)

    def add(self, entity: str, value: Any, **attributes: Any) -> None:
        self.hass.states.async_set(
            entity, str(value), {"min": 0, "max": 100, "step": 1} | attributes
        )

    async def _set_value(self, call: ServiceCall) -> None:
        entities = call.data["entity_id"]
        value = float(call.data["value"])
        for entity in [entities] if isinstance(entities, str) else entities:
            if self.dead:
                return
            if entity.split(".")[0] != call.domain:
                self.wrong.append(f"{entity} written by {call.domain}'s service")
            if entity in self.asked:
                self.wrong.append(f"{entity} written while VT was asking for it")
            if self.look is not None:
                self.look(entity, value)
            self.ours.append(Write(entity, value, self.now()))
            if entity in self.refusing:
                raise HomeAssistantError(f"{entity} refused")
            delay = self.slow.get(entity, 0.0)
            if not delay:
                self._arrives(entity, value)
                continue
            # The radio has the command: giving up waiting for it does not call it back.
            landing = asyncio.ensure_future(self._lands(entity, value, delay))
            self.radio.append(landing)
            await asyncio.shield(landing)

    async def falls_silent(self) -> None:
        """The test is over: what is still on its way to a valve never arrives."""
        for landing in self.radio:
            landing.cancel()
        await settle()

    async def _lands(self, entity: str, value: float, delay: float) -> None:
        await asyncio.sleep(delay)
        self._arrives(entity, value)

    def _arrives(self, entity: str, value: float) -> None:
        state = self.hass.states.get(entity)
        if entity in self.deaf or state is None or state.state in ("unavailable", "unknown"):
            return
        self.reads(entity, value)

    def vt_writes(self, entity: str, value: float) -> None:
        self.vts.append(Write(entity, float(value), self.now()))
        self._arrives(entity, float(value))

    def reads(self, entity: str, value: Any) -> None:
        """The entity reads ``value`` now, whoever moved it."""
        state = self.hass.states.get(entity)
        attributes = dict(state.attributes) if state else {"min": 0, "max": 100, "step": 1}
        self.hass.states.async_set(entity, str(value), attributes)

    def value(self, entity: str) -> float:
        state = self.hass.states.get(entity)
        assert state is not None, entity
        return float(state.state)

    def written(self, *entities: str) -> list[tuple[str, float]]:
        """Our writings in order, to these entities or to all."""
        return [(w.entity, w.value) for w in self.ours if not entities or w.entity in entities]

    def snapshot(self) -> dict[str, str]:
        return {
            state.entity_id: state.state for state in self.hass.states.async_all(("number",))
        } | {state.entity_id: state.state for state in self.hass.states.async_all("input_number")}


class Disk:
    """What the writer's own store does with a writing: takes it at once, takes its time, or
    fails as a full disk does — Home Assistant logs that and says nothing to who asked."""

    def __init__(self, monkeypatch: Any) -> None:
        self.full = False
        self.delay = 0.0
        self.writings = 0
        original = Store._async_write_data
        disk = self

        async def write(store: Store[Any], *args: Any, **kwargs: Any) -> None:
            if STORE_WORD in store.key:
                disk.writings += 1
                if disk.delay:
                    await asyncio.sleep(disk.delay)
                if disk.full:
                    raise WriteError("No space left on device")
            await original(store, *args, **kwargs)

        monkeypatch.setattr(Store, "_async_write_data", write)


@dataclass
class Room:
    """A room of VT's. ``told``: what VT last wrote to each valve. ``share``: 0 to 1, what its
    power hook tells; ``None``: nothing told since it started."""

    key: str
    entity: str
    valves: list[tuple[str, str | None]]
    shut_at: float = 0.0
    mode: str = "heat"
    share: float | None = 0.5
    temperature: float | None = 20.5
    target: float = 21.0
    action: str | None = None  # a room with no valve of VT's: what its head says
    members: dict[str, Any] = field(default_factory=dict)  # more of its thermostat's members
    off_reason: str | None = None
    told: dict[str, float] = field(default_factory=dict)

    @property
    def valve(self) -> str:
        return self.valves[0][0]

    @property
    def closing(self) -> str | None:
        return self.valves[0][1]


class Control:
    """Control as the writer knows it: the rooms' valves as they read now, each with the way of
    the water to it."""

    def __init__(self, house: House) -> None:
        self.house = house
        self.ways: dict[str, RoomWay] = {}
        self.fail = False
        # Its settings, of which the writer reads one: whether the user wants valves held at all.
        self.wanted = SimpleNamespace(hold_last_valves=True)
        self.options = SimpleNamespace(loop=SimpleNamespace(control=self.wanted))

    def hold_rooms(self) -> tuple[GuardRoom, ...]:
        if self.fail:
            raise RuntimeError("control cannot tell its rooms")
        link = self.house.coordinator.link
        return tuple(
            GuardRoom(
                room.room_id,
                room.openings,
                tells=room.tells,
                way=self.ways.get(room.room_id, RoomWay.OPEN),
                circuit="main",
            )
            for room in link.openings(list(self.house.rooms_of_control()))
        )


class House:
    """The house as the tests drive it. ``heating``, ``flame``, ``pump``, ``relay``: the boiler
    as control sees it; ``house``: what else control tells (``HoldHouse``)."""

    def __init__(
        self,
        hass: HomeAssistant,
        freezer: Any,
        zones: FakeZones,
        valves: Valves,
        storage: dict[str, Any],
        coordinator: SmartBoilerCoordinator,
        writer: ValveWriter,
        events: list[HoldEvent],
    ) -> None:
        self.hass, self.freezer, self.zones, self.valves = hass, freezer, zones, valves
        self.storage, self.coordinator, self.writer = storage, coordinator, writer
        self.events = events
        self.control: Control | None = Control(self)
        self.rooms: dict[str, Room] = {}
        self.now = writer._clock()  # from here on the test's own; it only runs on
        self.heating = True
        self.flame: bool | None = True
        self.pump: bool | None = True
        self.relay: bool | None = None
        self.house: dict[str, Any] = {}
        self.before_stop_s = 120.0
        self.relays_on: tuple[tuple[str, float], ...] | None = None
        self.not_fitting: set[str] = set()
        self.tells = True  # control tells the writer at each step
        self.always_controlled = True  # the coordinator's control is the stand-in all the time
        valves.now = lambda: self.now
        writer._clock = lambda: self.now

    # --- rooms ---

    def add_room(
        self,
        key: str,
        *,
        opening: float = 0.0,
        second: bool = False,
        closing: bool = True,
        max_closing: Any = 100,
        domain: str = "number",
        closing_domain: str | None = None,
        attributes: dict[str, Any] | None = None,
        **changes: Any,
    ) -> Room:
        """A room VT heats with one valve, or two, told open at ``opening`` by nobody."""
        entity = self.zones.add(key)
        shut_at = 100.0 - max_closing
        names = [f"{key}_valve"] + ([f"{key}_valve2"] if second else [])
        other = closing_domain or domain
        room = Room(
            key,
            entity,
            [(f"{domain}.{n}_opening", f"{other}.{n}_closing" if closing else None) for n in names],
            shut_at=shut_at,
            **changes,
        )
        self.zones.configure(
            key,
            thermostat_type="thermostat_over_climate",
            auto_regulation_mode="auto_regulation_valve",
            underlying_entity_ids=[f"climate.{n}_head" for n in names],
            opening_degree_entity_ids=[opening_id for opening_id, _ in room.valves],
            closing_degree_entity_ids=[c for _, c in room.valves if c is not None] or None,
            max_closing_degree=max_closing,
            opening_threshold_degree=THRESHOLD,
            auto_regulation_dtemp=0,
            cycle_min=5,
        )
        for opening_id, closing_id in room.valves:
            self.valves.add(opening_id, opening, **(attributes or {}))
            if closing_id is not None:
                self.valves.add(closing_id, 100.0 - opening)
        self.rooms[key] = room
        self.show(room)
        return room

    def add_plain_room(self, key: str, *, calls: bool) -> Room:
        """A room on a head that tells no opening: it calls by its action alone."""
        room = Room(key, self.zones.add(key), [], action="heating" if calls else "idle")
        self.zones.configure(
            key,
            thermostat_type="thermostat_over_climate",
            underlying_entity_ids=[f"climate.{key}_head"],
        )
        self.rooms[key] = room
        self.show(room)
        return room

    def rooms_of_control(self) -> Iterator[str]:
        return (room.entity for room in self.rooms.values())

    def show(self, room: Room) -> None:
        """The room's thermostat as VT 14 gives it now: active, and "heating", with a valve open —
        one held open too."""
        if room.key not in self.zones.managers:
            return
        if room.action is None:
            active = any(self._open(valve, room.shut_at) for valve, _ in room.valves)
            action = "heating" if active and room.mode == "heat" else "idle"
        else:
            active, action = room.action == "heating", room.action
        self.zones.set(
            room.key,
            room.mode,
            current_temperature=room.temperature,
            temperature=room.target,
            hvac_action=action,
            on_percent=room.share,
            valve_open_percent=None if room.share is None else room.share * 100.0,
            specific_states={"is_device_active": active, "hvac_off_reason": room.off_reason},
        )
        self.zones.thermostats[room.key].members |= room.members

    def _open(self, valve: str, shut_at: float) -> bool:
        state = self.hass.states.get(valve)
        try:
            return state is not None and float(state.state) > shut_at
        except ValueError:
            return False

    # --- VT at a valve ---

    def request(self, room: Room, value: Any, index: int = 0, **changes: Any) -> Any:
        """VT's question as VT builds it; ``changes`` replace a field (``...``: left out)."""
        opening, closing = room.valves[index]
        fields: dict[str, Any] = {
            "climate_entity_id": f"climate.{room.key}_head",
            "opening_degree_entity_id": opening,
            "closing_degree_entity_id": closing,
            "percent_open": 4 if value == room.shut_at else value,
            "opening_degree": value,
            "requested_opening_degree": value,
            "max_opening_degree": 100.0,
            "hvac_mode": room.mode,
            "cause": "regulation",
        } | changes
        if ... in fields.values():
            return SimpleNamespace(**{k: v for k, v in fields.items() if v is not ...})
        return ValveWriteRequest(**fields)

    async def ask(self, room: Room, request: Any) -> Any:
        """The plugin's answer. The valve asked for is never written inside the question
        (``Valves.wrong``)."""
        before = getattr(self.zones.managers[room.key], "async_before_valve_write", None)
        if before is None:  # VT asks only a manager that has the hook
            return None
        opening = getattr(request, "opening_degree_entity_id", None)
        self.valves.asked.append(opening)
        with self.controlled():
            try:
                return await before(request)
            finally:
                self.valves.asked.remove(opening)

    async def tell(self, room: Room, value: float, index: int = 0, **changes: Any) -> None:
        """VT's report after a valve was written."""
        opening, closing = room.valves[index]
        command = ValveCommand(
            **(
                {
                    "climate_entity_id": f"climate.{room.key}_head",
                    "opening_degree_entity_id": opening,
                    "closing_degree_entity_id": closing,
                    "percent_open": 4 if value == room.shut_at else value,
                    "opening_degree": value,
                    "closing_degree": None if closing is None else 100 - value,
                    "hvac_mode": room.mode,
                    "cause": "regulation",
                }
                | changes
            )
        )
        await self.report(room, command)

    async def report(self, room: Room, command: Any) -> None:
        after = getattr(self.zones.managers[room.key], "async_after_valve_command", None)
        if after is not None:
            await after(command)

    async def moves(self, room: Room, value: float, *indexes: int, **changes: Any) -> list[Any]:
        """VT moves the room's valves, one after the other, as VT does: it asks, writes where
        nobody took it over, and reports. Returns the answers."""
        answers = []
        for index in indexes or range(len(room.valves)):
            opening, closing = room.valves[index]
            answer = await self.ask(room, self.request(room, value, index, **changes))
            clean(answer, value)
            if answer is None:
                self.valves.vt_writes(opening, value)
                if closing is not None:
                    self.valves.vt_writes(closing, 100.0 - value)
            room.told[opening] = value
            await self.tell(room, value, index, written_by_plugin=answer is not None, **changes)
            answers.append(answer)
        return answers

    async def vt(self, room: Room, value: float, *indexes: int, **changes: Any) -> Any:
        """``moves`` where the plugin has to answer at once; VT's share follows, as in VT only
        after the writing. Returns the last answer."""
        task = asyncio.ensure_future(self.moves(room, value, *indexes, **changes))
        answers = await done(task)
        self.demands(room, value)
        await settle()
        return answers[-1]

    def demands(self, room: Room, value: float) -> None:
        room.share = value / 100.0 if value > room.shut_at else 0.04
        self.show(room)

    def start(self, work: Coroutine[Any, Any, Any]) -> asyncio.Future[Any]:
        """VT's question under way, while the test moves the clock."""
        return asyncio.ensure_future(work)

    # --- time ---

    def seen(self) -> HouseSeen:
        hot_water = bool(self.house.get("hot_water", False))
        return HouseSeen(
            house=HoldHouse(**({"on": True, "controls": True} | self.house)),
            run=RunSeen(
                heating=self.heating,
                flame=self.flame,
                pump=self.pump,
                relay=self.relay,
                hot_water=hot_water,
            ),
            before_stop_s=self.before_stop_s,
            fitting=frozenset(
                room.entity for room in self.rooms.values() if room.key not in self.not_fitting
            ),
            heating=self.heating,
            relays_on=self.relays_on,
            opening_s=0.0,
            guard_now=dt_util.utcnow().timestamp(),
        )

    async def step(self) -> None:
        """A step of control: the rooms as VT shows them, then what control tells the writer."""
        for room in self.rooms.values():
            self.show(room)
        if self.tells:
            with self.controlled():
                self.writer.follow(self.seen())
                await settle()

    async def later(self, seconds: float, step: float = STEP_S) -> None:
        left = seconds
        while left > 1e-9:
            part = min(step, left)
            left -= part
            self.now += part
            self.freezer.tick(timedelta(seconds=part))
            with self.controlled():
                async_fire_time_changed(self.hass)
                await settle()
            await self.step()

    async def until(self, reached: Callable[[], bool], limit: float, step: float = 1.0) -> float:
        """The seconds until ``reached``, which must come within ``limit``."""
        waited = 0.0
        while not reached():
            assert waited < limit, f"not within {limit} s"
            await self.later(step, step)
            waited += step
        return waited

    @contextmanager
    def controlled(self) -> Iterator[None]:
        """An entry that runs without control has the stand-in only while the writer looks."""
        if self.always_controlled:
            yield
            return
        coordinator: Any = self.coordinator
        before, coordinator.control = coordinator.control, self.control

        async def the_same() -> Any:
            return coordinator.data

        coordinator._async_update_data = the_same  # its own step would need control's whole face
        try:
            yield
        finally:
            coordinator.control = before
            del coordinator._async_update_data

    # --- the stories the tests begin with ---

    async def burning(self, *rooms: Room, opening: float = OPEN) -> None:
        """The boiler burns for the rooms, their valves opened by VT."""
        await self.step()
        for room in rooms or tuple(self.rooms.values()):
            if room.valves:
                await self.vt(room, opening)
        await self.later(30)
        assert self.valves.ours == []

    async def hold(self, room: Room, index: int = 0) -> ValveWriteDecision:
        """VT closes the room's valve, and the plugin holds it."""
        if not self.valves.value(room.valves[index][0]) > room.shut_at:
            await self.burning(room)
        answer = await self.vt(room, room.shut_at, index)
        assert answer is not None, "not held"
        assert room.valves[index][0] in self.writer.held_valves
        return answer

    def boiler_stops(self, *, pump: bool | None = True) -> None:
        """Heating off, the flame out; the pump runs on unless told otherwise."""
        self.heating, self.flame, self.pump = False, False, pump

    async def pump_stops(self) -> None:
        """Heating has ended and the pump has stood for a minute and a bit."""
        self.boiler_stops(pump=False)
        await self.later(70)

    # --- what is there ---

    def stored(self) -> list[dict[str, Any]]:
        """The notes on the disk, in whatever envelope they are kept."""
        return [
            note for key, kept in self.storage.items() if STORE_WORD in key for note in _notes(kept)
        ]

    def edit_stored(self, change: Callable[[dict[str, Any]], list[Any]]) -> None:
        """Each note on the disk replaced by what ``change`` makes of it."""
        for key in list(self.storage):
            if STORE_WORD in key:
                self.storage[key] = _edited(self.storage[key], change)

    def causes(self, valve: str) -> list[Cause | None]:
        """Why the holds of this valve ended, in order, as the journal was told."""
        return [e.cause for e in self.events if e.valve == valve and not e.begun]

    def begun(self, valve: str) -> int:
        return sum(1 for e in self.events if e.valve == valve and e.begun)

    def stands_closed(self, room: Room) -> bool:
        return all(
            self.valves.value(opening) == room.shut_at
            and (closing is None or self.valves.value(closing) == 100.0 - room.shut_at)
            for opening, closing in room.valves
        )

    def shown(self, valve: str) -> Any:
        return next((held for held in self.writer.shown.valves if held.valve == valve), None)

    # --- restarts ---

    async def crash(self, *, home_assistant: bool = True) -> None:
        """The plugin's run ends with nothing done: the disk and the valves stay as they are. A
        new run begins; with ``home_assistant`` VT's thermostats are gone too, until
        ``vt_starts``."""
        storage, stands = copy.deepcopy(self.storage), self.valves.snapshot()
        self.valves.dead = True
        await self.writer.async_stop()
        await settle()
        self.valves.dead = False
        self.storage.clear()
        self.storage.update(storage)
        for entity, state in stands.items():
            self.valves.reads(entity, state)
        if home_assistant:
            for key in self.rooms:
                self.zones.stop(key)
        await self.starts()

    async def starts(self) -> None:
        """A new run of the plugin's: a writer that knows only what the disk holds."""
        self.valves.ours.clear()
        self.events.clear()
        self.writer = new_writer(self.hass, self.coordinator, self.events)
        self.writer._clock = lambda: self.now
        await self.writer.async_load()
        self.writer.start()
        await settle()

    async def vt_starts(self, room: Room, *, share: float | None) -> None:
        """VT starts the room's thermostat and hands it over; ``share``: what its power hook tells
        (``None``: nothing yet)."""
        room.share = share
        self.zones.last.pop(room.key, None)
        self.zones.hand(room.key)
        self.show(room)
        await settle()

    def vt_reloads(self, room: Room) -> None:
        self.zones.stop(room.key)


def new_writer(
    hass: HomeAssistant, coordinator: SmartBoilerCoordinator, events: list[HoldEvent]
) -> ValveWriter:
    writer = ValveWriter(hass, coordinator, noted=events.append)
    coordinator.valve_writer = writer
    coordinator.link.held = lambda: (  # type: ignore[attr-defined]
        coordinator.valve_writer.held_rooms,
        coordinator.valve_writer.held_valves,
    )
    return writer


def new_entry(title: str = "Boiler", **options: Any) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=title,
        data={},
        options={
            "signals": {
                Signal.FLAME.value: "binary_sensor.fake_boiler_flame",
                Signal.FLOW.value: "sensor.fake_boiler_flow",
            }
        }
        | options,
    )


async def build(
    hass: HomeAssistant,
    freezer: Any,
    zones: FakeZones,
    valves: Valves,
    storage: dict[str, Any],
    title: str = "Boiler",
) -> House:
    """A house with no room yet: an entry's coordinator that is not set up, so that only the
    writer acts, its control the stand-in."""
    zones.follow = False  # VT's helper is no matter of the writer's
    FakeBoiler(hass, (Signal.FLAME, Signal.FLOW)).set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    entry = new_entry(title)
    entry.add_to_hass(hass)
    config = EntryConfig.from_options(entry.options, strict_control=False)
    coordinator = SmartBoilerCoordinator(hass, entry, config)
    events: list[HoldEvent] = []
    writer = new_writer(hass, coordinator, events)
    freezer.tick(timedelta(seconds=MINUTE))  # a room counts once measured after the start
    house = House(hass, freezer, zones, valves, storage, coordinator, writer, events)
    coordinator.control = house.control  # type: ignore[assignment]
    await writer.async_load()
    writer.start()
    feature_manager.async_attach(hass, coordinator)
    return house


async def running(
    hass: HomeAssistant,
    freezer: Any,
    zones: FakeZones,
    valves: Valves,
    storage: dict[str, Any],
    entry: MockConfigEntry | None = None,
) -> House:
    """A house whose entry Home Assistant has set up, the plugin all there. It only monitors: the
    stand-in is control while VT asks and while control would speak, and nobody in between."""
    zones.follow = False
    FakeBoiler(hass, (Signal.FLAME, Signal.FLOW)).set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    if entry is None:
        entry = new_entry()
        entry.add_to_hass(hass)
        assert await finished(hass, freezer, hass.config_entries.async_setup(entry.entry_id))
    coordinator = entry.runtime_data
    freezer.tick(timedelta(seconds=MINUTE))
    house = House(hass, freezer, zones, valves, storage, coordinator, coordinator.valve_writer, [])
    house.always_controlled = False
    return house


async def finished(
    hass: HomeAssistant, freezer: Any, work: Coroutine[Any, Any, Any], limit: float = 15.0
) -> Any:
    """The result of work of Home Assistant's, threads of its own included, its clock moved on by
    half a second wherever the work waits for time to pass."""
    task = asyncio.ensure_future(work)
    waited = 0.0
    while True:
        for _ in range(60):
            if task.done():
                return task.result()
            await settle()
            threading.Event().wait(0.0005)  # the threads' turn, by the real clock
        assert waited < limit, f"not done within {limit} s"
        waited += 0.5
        freezer.tick(timedelta(seconds=0.5))
        async_fire_time_changed(hass)


async def tear_down(house: House) -> None:
    assert house.valves.wrong == []
    house.valves.dead = True
    await house.valves.falls_silent()
    await done(asyncio.ensure_future(house.writer.async_stop()))
    feature_manager.async_detach(house.hass, house.coordinator)
    await house.coordinator.async_shutdown()


async def done(task: asyncio.Future[Any]) -> Any:
    """The result of what must not wait for time to pass."""
    await settle()
    if not task.done():
        task.cancel()
        await settle()
        raise AssertionError("it waits, though nothing holds it up")
    return task.result()


def clean(answer: Any, value: float) -> None:
    """VT gets ``None`` or the closed value it asked for with ``handled``, and how long: nothing
    else, as VT takes whatever says ``handled`` for handled."""
    if answer is None:
        return
    assert isinstance(answer, ValveWriteDecision), answer
    assert answer.handled is True
    assert answer.opening_degree == value
    assert isinstance(answer.settle_sec, int | float)
    assert not isinstance(answer.settle_sec, bool)
    assert 0 < answer.settle_sec <= 3600.0 * 4


def _is_note(value: Any) -> bool:
    return isinstance(value, dict) and "valve" in value


def _notes(kept: Any) -> Iterator[dict[str, Any]]:
    if _is_note(kept):
        yield kept
    elif isinstance(kept, dict):
        for value in kept.values():
            yield from _notes(value)
    elif isinstance(kept, list):
        for value in kept:
            yield from _notes(value)


def _edited(kept: Any, change: Callable[[dict[str, Any]], list[Any]]) -> Any:
    if isinstance(kept, dict):
        return {key: _edited(value, change) for key, value in kept.items()}
    if isinstance(kept, list):
        found: list[Any] = []
        for value in kept:
            found.extend(change(dict(value)) if _is_note(value) else [_edited(value, change)])
        return found
    return kept


def warnings_of(caplog: Any, *words: str) -> list[str]:
    """The plugin's log lines from a warning up that hold all these words."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and "vtherm_smart_boiler" in record.name
        and all(word in record.getMessage() for word in words)
    ]
