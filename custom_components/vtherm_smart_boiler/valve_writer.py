"""The only module that writes a room's valve: the last valves held open until the boiler's pump
stops, and then closed by the plugin (W9).

The skeleton: its names only; it answers VT nothing and writes nothing yet.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from homeassistant.core import HomeAssistant

from .core.valve_hold import Cause, HoldHouse, RunSeen

if TYPE_CHECKING:
    from .coordinator import SmartBoilerCoordinator


@dataclass(frozen=True, slots=True)
class HouseSeen:
    """What control tells the writer after each step. ``house``: its ``calling`` and ``run`` are
    left at their defaults, the writer fills them; ``before_stop_s``: how long the plugin may still
    heat with the valves shut — the limit's wait, else the hold of VT's "off"; ``fitting``: the
    rooms whose circuits let a valve be held (R32); ``heating``: the plugin heats for the rooms;
    ``relays_on`` and ``opening_s``: the guard's relays and its opening time, ``None`` and 0
    without it; ``guard_now``: that step's moment by the guard's clock."""

    house: HoldHouse
    run: RunSeen
    before_stop_s: float
    fitting: frozenset[str]
    heating: bool
    relays_on: tuple[tuple[str, float], ...] | None
    opening_s: float
    guard_now: float


@dataclass(frozen=True, slots=True)
class HeldValve:
    """A valve with a note: held open, being closed, or ``left`` by an earlier run and not judged
    yet. ``since``: wall clock, for showing only; ``cause``: why it is being closed; ``stuck``: not
    closed in time (R39)."""

    room_id: str
    valve: str
    state: Literal["held", "closing", "left"]
    since: float
    cause: Cause | None = None
    stuck: bool = False


@dataclass(frozen=True, slots=True)
class HeldShown:
    """What the sensor, the alarm and the diagnostics show. ``shut_by_us``: room and valve, read
    closed though VT told an opening, after a writing of the plugin's that took too long (R38a)."""

    valves: tuple[HeldValve, ...] = ()
    shut_by_us: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class HoldEvent:
    """A hold's start (``begun``) or its end with the cause, for the journal; ``at``: wall clock."""

    room_id: str
    valve: str
    begun: bool
    cause: Cause | None
    at: float


class ValveWriter:
    """Holds the notes, answers VT before it writes a valve, and closes the valves itself."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: SmartBoilerCoordinator,
        noted: Callable[[HoldEvent], None] | None = None,
    ) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self._noted = noted
        self._clock: Callable[[], float] = time.monotonic

    async def async_load(self) -> None:
        """The notes an earlier run left. Never raises."""

    def start(self) -> None:
        """Its own clock, and its closing at Home Assistant's stop."""

    async def async_stop(self) -> None:
        """Every hold and closing written once more, in time; then it does nothing more."""

    def follow(self, seen: HouseSeen | None, now: float | None = None) -> None:
        """After each control step; ``None``: control knows nothing, so every hold ends."""

    async def async_before_valve_write(self, thermostat: Any, request: Any) -> Any:
        """VT's question before it writes a valve; ``None``: VT writes as ever. Never raises."""
        return None

    async def async_after_valve_command(self, thermostat: Any, command: Any) -> None:
        """What VT tells after a valve was written. Never raises."""

    def thermostat_gone(self, entity_id: str) -> None:
        """VT reloads or removes the room."""

    @property
    def held_rooms(self) -> frozenset[str]:
        """The rooms with a valve held or being closed."""
        return frozenset()

    @property
    def held_valves(self) -> frozenset[str]:
        """The valves with any note, one of an earlier run too."""
        return frozenset()

    @property
    def shown(self) -> HeldShown:
        return HeldShown()
