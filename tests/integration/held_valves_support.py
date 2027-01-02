"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R32 to R41): what the tests of
control's side of the held valves share.

The writer of valves has tests of its own; here a stand-in takes its place: it records what control
tells it after each step (``HouseSeen``) and shows the holds a test gives it. Whether VT is new
enough to have valves held is answered by the test (``vt_holds``), as the pinned VT is 13.
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
from collections.abc import Callable
from typing import Any, ClassVar, Literal

import pytest
from homeassistant.core import HomeAssistant

import custom_components.vtherm_smart_boiler as package
from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import (
    HeldShown,
    HeldValve,
    HoldEvent,
    HouseSeen,
    NotHeld,
)

from .test_control import FakeRelay, Rig
from .valve_guard_house import House, asking, open_house, quiet, valve_room

ONLY = "only_held_valves"
VALVE_ALARM = "alarm_valve_not_closed"
NOT_CLOSED_ISSUE, SHUT_LATE_ISSUE = "valve_not_closed", "valve_shut_late"
REGULATED = "over_climate_valve"  # a head whose valve VT regulates in percent


class StandInWriter:
    """In the writer's place: it holds what the test says and answers VT nothing."""

    earlier: ClassVar[tuple[HeldValve, ...]] = ()  # the notes an earlier run left in the store
    not_held: tuple[NotHeld, ...] = ()  # the valves VT closed itself, each with why

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: Any,
        noted: Callable[[HoldEvent], None] | None = None,
    ) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self._noted = noted
        self.seen: list[HouseSeen | None] = []
        self.valves: dict[str, HeldValve] = {}
        self.shut_by_us: tuple[tuple[str, str], ...] = ()
        self.taking: set[str] = set()  # rooms with another valve open: none of ``held_rooms``
        self.broken = self.hidden = False  # a test of a writer that fails: told, or shown
        self.stopped = False

    async def async_load(self) -> None:
        self.valves = {valve.valve: valve for valve in self.earlier}

    def start(self) -> None: ...

    async def async_stop(self) -> None:
        self.stopped = True

    def follow(self, seen: HouseSeen | None, now: float | None = None) -> None:
        self.seen.append(seen)
        if self.broken:
            raise RuntimeError("the writer is broken")

    async def async_before_valve_write(self, thermostat: Any, request: Any) -> None:
        return None

    async def async_after_valve_command(self, thermostat: Any, command: Any) -> None: ...

    def thermostat_gone(self, entity_id: str) -> None: ...

    @property
    def held_rooms(self) -> frozenset[str]:
        held = {v.room_id for v in self.valves.values() if v.state != "left" and not v.stuck}
        return frozenset(held - self.taking)

    @property
    def held_valves(self) -> frozenset[str]:
        return frozenset(self.valves)

    @property
    def shown(self) -> HeldShown:
        if self.hidden:
            raise RuntimeError("nothing to show")
        return HeldShown(
            tuple(self.valves[valve] for valve in sorted(self.valves)), self.shut_by_us
        )

    # --- the test's hand ---

    def hold(
        self,
        room_id: str,
        valve: str,
        state: Literal["held", "closing", "left"] = "held",
        *,
        since: float = 0.0,
        cause: Cause | None = None,
        stuck: bool = False,
    ) -> None:
        self.valves[valve] = HeldValve(room_id, valve, state, since, cause, stuck)

    def let_go(self, *valves: str) -> None:
        for valve in valves or tuple(self.valves):
            self.valves.pop(valve, None)

    def note(self, event: HoldEvent) -> None:
        """What the writer tells of a hold's start or end."""
        assert self._noted is not None
        self._noted(event)

    @property
    def last(self) -> HouseSeen:
        """What control told after its last step; never a failed step here."""
        assert self.seen, "control told the writer nothing"
        found = self.seen[-1]
        assert found is not None
        return found


@pytest.fixture
def stand_in(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every coordinator made in this test gets a ``StandInWriter``."""
    monkeypatch.setattr(coordinator_module, "ValveWriter", StandInWriter)


def vt_holds(monkeypatch: pytest.MonkeyPatch, answer: bool) -> None:
    """Whether VT is new enough to have valves held (VT 14), wherever the plugin asks it. Every
    module is loaded first, so none takes the test's answer with it for the tests after."""
    for module in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package.__name__}.{module.name}")
    for name, module in list(sys.modules.items()):
        if name.startswith(package.__name__) and hasattr(module, "vt_holds_valves"):
            monkeypatch.setattr(module, "vt_holds_valves", lambda _hass: answer)


@pytest.fixture
def vt14(monkeypatch: pytest.MonkeyPatch) -> None:
    """VT 14: the plugin may hold valves."""
    vt_holds(monkeypatch, True)


def writer(rig: Rig) -> StandInWriter:
    assert rig.entry is not None
    found = rig.entry.runtime_data.valve_writer
    assert isinstance(found, StandInWriter)
    return found


def head_room(rig: Rig, room: str, opening: Any = 60, *, asks: bool = True) -> str:
    """A room with a head whose valve VT regulates in percent; returns the valve's entity."""
    return valve_room(rig, room, opening, asks=asks, kind=REGULATED)


async def holding_house(
    rig: Rig, path: str = "water", relay: FakeRelay | None = None, **settings: Any
) -> House:
    """A house with "Keep the last valves open until the pump stops" on, unless the test says so,
    and the limit of open valves off unless it is given."""
    keys: dict[str, Any] = {"hold_last_valves": True, "guard": None} | settings
    return await open_house(rig, path, relay, **{k: v for k, v in keys.items() if v is not ...})


def hold(rig: Rig, room: str = "living", **more: Any) -> str:
    """The room's valve is held from now: VT closes it, the plugin keeps it open. VT still shows a
    small share for it, so it goes on counting it as a call. Returns the valve."""
    valve = rig.zones.thermostats[room].settings["opening_degree_entity_ids"][0]
    writer(rig).hold(
        rig.zones.entities[room], valve, since=rig.freezer.time_to_freeze.timestamp(), **more
    )
    asking(rig, room, share=0.04)
    return str(valve)


def release(rig: Rig, room: str = "living") -> None:
    """The hold is over and the valve closed: the room wants nothing and VT no longer counts it."""
    writer(rig).let_go(*rig.zones.thermostats[room].settings["opening_degree_entity_ids"])
    quiet(rig, room)
