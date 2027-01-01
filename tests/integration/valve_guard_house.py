"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``): a house under control with the
limit of open valves on, for its tests at control's level.

The boiler is run on one of three paths — a gateway with a heating switch, a setpoint entity
whose "off" is 0, a relay — and ``House`` tells of each alike whether it is asked to heat now and
whether anything lit it since a moment. The rooms are the control tests' fakes with their valves
and relays as Home Assistant shows them; ``ObeyingVt`` plays VT's central boiler that asks the
plugin as its decider and does what it says, its activation delay included.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_boiler_decider import Core, VtApi, install_vt
from .test_control import (
    DEFAULT_LOWEST,
    FLOOR_ASKS,
    STRAIGHT_CIRCUIT,
    VT_DELAY,
    FakeNumber,
    FakeRelay,
    Rig,
    add_current_entry,
    options,
    relay_options,
    set_up,
)

START, STOP = 50, 25  # X and Y as the tests set them: the plan's start values
WAIT_S = 120.0  # W of 2 minutes
MINUTE = 60.0
SETTLED_S = 660.0  # past R6's 10 minutes after a start
PATHS = ("water", "relay")
LOCK_EVENT = f"{DOMAIN}_valve_lock"
LOCK_ISSUE, LOST_ISSUE, LONG_ISSUE = "valves_not_known", "valve_opening_lost", "rooms_held_long"
TOO_CLOSED, NOT_KNOWN, OPENING = "valves_too_closed", "valves_not_known", "valves_opening"
GUARD_WORDS = {TOO_CLOSED, NOT_KNOWN, OPENING}
WAY = "binary_sensor.fake_way"
HAND_BACK = [("setpoint", DEFAULT_LOWEST), ("ch", True), ("setpoint", 0.0)]
# What the plugin may call at all on each path: nothing of hot water, no other service.
OWN_CALLS = {
    "water": {
        ("opentherm_gw", "set_control_setpoint"),
        ("opentherm_gw", "set_central_heating_ovrd"),
    },
    "relay": {("switch", "turn_on"), ("switch", "turn_off")},
    "expiring": {("input_number", "set_value")},
}


@dataclass
class Seen:
    """What a step left: whether the boiler is asked to heat, the reasons, and what is told."""

    at: float  # seconds since the watch began
    heats: bool
    mode: str
    reasons: list[str]
    call: str | None
    no_heat: str
    held: str | None  # the sensor "Heating held"; ``None``: no such entity


@dataclass
class House:
    rig: Rig
    path: str
    relay: FakeRelay | None = None
    number: FakeNumber | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    before_step: Callable[[float], None] | None = None  # the house between two steps
    allow_error: bool = False  # a test of a step that fails

    # --- what the boiler is told ---

    def record(self) -> list[Any]:
        """Every write since the start, in order."""
        if self.path == "relay":
            assert self.relay is not None
            return list(self.relay.calls)
        if self.path == "expiring":
            assert self.number is not None
            return list(self.number.writes)
        return list(self.rig.gateway.calls)

    def mark(self) -> int:
        return len(self.record())

    def lit(self, since: int = 0, *, handed_back: bool = False) -> bool:
        """Whether anything asked the boiler to heat since ``since`` (``mark``). ``handed_back``:
        a hand-back to the thermostat in between — the lowest water, heating allowed, the
        override gone — is no start, as at any save of the settings."""
        calls = self.record()[since:]
        if handed_back and self.path == "water":
            calls = [
                call
                for index, call in enumerate(calls)
                if calls[index - 1 : index + 2] != HAND_BACK or call != HAND_BACK[1]
            ]
        if self.path == "relay":
            return True in calls
        if self.path == "expiring":
            return any(value > 0.0 for value in calls)
        return ("ch", True) in calls

    def heats(self) -> bool:
        """Whether the boiler is asked to heat as things stand now."""
        if self.path == "relay":
            assert self.relay is not None
            return self.relay.on
        if self.path == "expiring":
            calls = self.record()
            return bool(calls) and calls[-1] > 0.0
        switched = [value for kind, value in self.rig.gateway.calls if kind == "ch"]
        return bool(switched) and switched[-1] is True

    # --- what the owner sees ---

    def control_state(self) -> Any:
        return self.rig.state("sensor", "control_state")

    def reasons(self) -> list[str]:
        return list(self.control_state().attributes["reasons"])

    def call_reason(self) -> str | None:
        return self.rig.state("binary_sensor", "boiler_called").attributes.get("call_reason")

    def no_heat(self) -> tuple[str, str | None]:
        state = self.rig.state("binary_sensor", "no_heat")
        return state.state, state.attributes.get("reason")

    def held(self) -> Any:
        return self.rig.state("binary_sensor", "heating_held")

    def told(self, key: str) -> Any:
        return self.held().attributes[key]

    def has(self, key: str, domain: str = "binary_sensor") -> bool:
        """Whether the plugin has an entity of this key."""
        assert self.rig.entry is not None
        found = er.async_get(self.rig.hass).async_get_entity_id(
            domain, DOMAIN, f"{self.rig.entry.entry_id}_{key}"
        )
        return found is not None

    def alarm(self) -> Any:
        return self.rig.state("binary_sensor", "alarm_valves_not_known")

    def issue(self, key: str) -> ir.IssueEntry | None:
        assert self.rig.entry is not None
        return ir.async_get(self.rig.hass).async_get_issue(
            DOMAIN, f"{key}_{self.rig.entry.entry_id}"
        )

    def kinds(self) -> list[str]:
        """The lock's events so far: "start" and "end" in order."""
        return [event["type"] for event in self.events]

    def seen(self, at: float = 0.0) -> Seen:
        state = self.control_state()
        return Seen(
            at,
            self.heats(),
            state.state,
            list(state.attributes["reasons"]),
            self.call_reason(),
            self.rig.state("binary_sensor", "no_heat").state,
            self.held().state if self.has("heating_held") else None,
        )

    # --- time ---

    async def run(self, seconds: float, step: float = 10.0) -> list[Seen]:
        """The time on, step by step: what each step left. No step may fail (no crash)."""
        found = []
        elapsed = 0.0
        while elapsed < seconds:
            if self.before_step is not None:
                self.before_step(elapsed)
            await self.rig.advance(step, step=step)
            elapsed += step
            if not self.allow_error:
                blockers = self.control_state().attributes["blockers"]
                assert "control_error" not in blockers, f"a step failed at {elapsed} s"
            found.append(self.seen(elapsed))
        return found

    async def heats_within(self, limit: float) -> float | None:
        """Seconds until the boiler is asked to heat, ``None`` where not within ``limit``."""
        elapsed = 0.0
        while not self.heats():
            if elapsed >= limit:
                return None
            await self.run(10)
            elapsed += 10
        return elapsed

    async def off_within(self, limit: float) -> float | None:
        """Seconds until the boiler is no longer asked to heat, ``None`` if not in ``limit``."""
        elapsed = 0.0
        while self.heats():
            if elapsed >= limit:
                return None
            await self.run(10)
            elapsed += 10
        return elapsed

    def only_own_calls(self) -> None:
        """The plugin called nothing but its own path's services: nothing of hot water."""
        assert self.rig.plugin_calls() <= OWN_CALLS[self.path]


# --- rooms ----------------------------------------------------------------------------------------


def _share(rig: Rig, room: str, share: float) -> dict[str, Any]:
    """The share as VT tells it: of a valve's opening where the room has one, else a duty."""
    kind = rig.zones.thermostats[room].settings.get("thermostat_type")
    relays = kind == "thermostat_over_switch"
    return {"on_percent": share} | ({} if relays else {"valve_open_percent": round(share * 100)})


def asking(rig: Rig, room: str, share: float = 0.6, **more: Any) -> None:
    """The room asks for heat, and VT calls for it."""
    rig.zones.set(room, **({"hvac_action": "heating"} | _share(rig, room, share) | more))


def quiet(rig: Rig, room: str, **more: Any) -> None:
    """The room is satisfied: a share of 0, nothing called."""
    rig.zones.set(room, **({"hvac_action": "idle"} | _share(rig, room, 0.0) | more))


def valve_room(rig: Rig, room: str, opening: Any, *, asks: bool = True, **more: Any) -> str:
    """A room on one valve in percent; returns the valve's entity."""
    if room not in rig.zones.entities:
        rig.zones.add(room)
    (valve,) = rig.zones.give_valves(room, opening, **more)
    (asking if asks else quiet)(rig, room)
    return valve


def relay_room(rig: Rig, room: str, state: str | None, *, asks: bool = True, **more: Any) -> str:
    """A room VT switches by one relay; returns the relay's entity."""
    if room not in rig.zones.entities:
        rig.zones.add(room)
    (relay,) = rig.zones.give_relays(room, [state], **more)
    (asking if asks else quiet)(rig, room)
    return relay


def plain_room(rig: Rig, room: str, *, asks: bool = True) -> None:
    """A room on a plain thermostat head: VT knows nothing of its opening and tells no share."""
    if room not in rig.zones.entities:
        rig.zones.add(room)
    rig.zones.configure(
        room,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[f"climate.fake_{room}_head"],
    )
    rig.zones.stop(room)  # handed over anew: no share told of the room as it was before
    head(rig, room, asks)
    rig.zones.hand(room)


def head(rig: Rig, room: str, asks: bool) -> None:
    """A plain head's word: it heats, or idles. VT has no share for it."""
    rig.zones.set(room, hvac_action="heating" if asks else "idle", on_percent=None)


def lose(rig: Rig, room: str, reading: str | None = STATE_UNAVAILABLE, index: int = 0) -> None:
    """A valve of the room can no longer be read, and VT does not call for it meanwhile."""
    rig.zones.set_valve(room, reading, index)


def relay_says(rig: Rig, entity: str, state: str | None) -> None:
    if state is None:
        rig.hass.states.async_remove(entity)
    else:
        rig.hass.states.async_set(entity, state)


# --- the house ------------------------------------------------------------------------------------


def guard_options(
    path: str,
    rig: Rig,
    *,
    number: FakeNumber | None = None,
    guard: Any = True,
    start: Any = START,
    stop: Any = STOP,
    opening: Any = 3,
    wait: Any = 2,
    cutoff: bool = False,
    circuits: list[dict[str, Any]] | None = None,
    **control: Any,
) -> dict[str, Any]:
    """An entry's options on one of the paths, with the limit's five settings."""
    keys: dict[str, Any] = {"outdoor_cutoff": cutoff, **control}
    if guard is not None:
        keys |= {
            "valve_guard": guard,
            "valve_guard_start": start,
            "valve_guard_stop": stop,
            "valve_guard_opening_min": opening,
            "valve_guard_wait_min": wait,
        }
    if path == "relay":
        out = relay_options(rig.zones, **keys)
    elif path == "expiring":
        assert number is not None
        out = options(
            rig.zones,
            write_path="entity",
            setpoint_entity=number.entity_id,
            write_type="expiring",
            hand_back="timeout",
            confirmed_entity=number.entity_id,
            topology="virtual",
            **keys,
        )
        out["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
    else:
        out = options(rig.zones, **keys)
    if circuits is not None:
        out["circuits"] = circuits
        listed = circuits[0]["id"]
        out["zones"] = [
            {"entity_id": entity, "circuit": listed} for entity in rig.zones.entities.values()
        ]
    return out


def tank(**more: Any) -> dict[str, Any]:
    """A circuit run by other automation that asks by its entity: a hot-water tank, say."""
    return {
        "id": "tank",
        "name": "Tank",
        "control": "separate",
        "request_entity": FLOOR_ASKS,
        "needed_temperature": 60,
    } | more


def with_tank(**more: Any) -> list[dict[str, Any]]:
    return [STRAIGHT_CIRCUIT, tank(**more)]


def new_house(rig: Rig, path: str, relay: FakeRelay | None) -> House:
    """The house before the plugin is set up, listening to the lock's event."""
    number = None
    if path == "expiring":
        number = FakeNumber(rig.hass)
        number.register()
    house = House(rig, path, relay, number)

    @callback
    def heard(event: Event) -> None:
        house.events.append(dict(event.data))

    rig.hass.bus.async_listen(LOCK_EVENT, heard)
    return house


async def open_house(
    rig: Rig,
    path: str = "water",
    relay: FakeRelay | None = None,
    *,
    on: bool = True,
    settle: bool = False,
    stored: Callable[[MockConfigEntry], None] | None = None,
    change: Callable[[dict[str, Any]], None] | None = None,
    **settings: Any,
) -> House:
    """The entry set up on ``path`` with the limit on (X 50, Y 25, T 3, W 2 minutes) and the
    outdoor cut-off off, control switched on. ``settle``: past the 10 minutes after the start.
    ``stored`` writes what an earlier run left; ``change`` alters the options last."""
    house = new_house(rig, path, relay)
    entry_options = guard_options(path, rig, number=house.number, **settings)
    if change is not None:
        change(entry_options)
    entry = add_current_entry(rig, entry_options)
    if stored is not None:
        stored(entry)
    await set_up(rig, entry)
    if on:
        await rig.switch(True)
    if settle:
        await house.run(SETTLED_S, step=30)
    return house


# --- VT's side that asks the plugin and obeys -----------------------------------------------------


class ObeyingVt(Core):
    """VT's central boiler as VT 14 is described in the plan (facts 11 to 13a): it asks the
    decider with what its own thresholds say, obeys a yes or no, and turns its helper off at once
    and on only after its activation delay, which it announces and which begins anew after each
    "no"."""

    def __init__(self, rig: Rig, api: VtApi, *, delay: float = 0.0) -> None:
        super().__init__(rig.hass, api, threshold=True)
        self.rig = rig
        self.delay = delay
        self.due: float | None = None
        rig.zones.stand_in.entry_infos[VT_DELAY] = delay
        rig.zones.set_helper("off")

    def now(self) -> float:
        from homeassistant.util import dt as dt_util

        return dt_util.utcnow().timestamp()

    def decide(self) -> None:
        super().decide()
        helper = self.rig.hass.states.get(self.rig.zones.helper)
        assert helper is not None
        if not self.heat:
            self.due = None
            self.rig.zones.set_helper("off")
        elif helper.state != "on" and self.due is None:
            if self.delay <= 0:
                self.rig.zones.set_helper("on")
                return
            self.due = self.now() + self.delay
            self.rig.hass.bus.async_fire(
                "versatile_thermostat_central_boiler_event",
                {"delayed_activation_sec": self.delay},
            )

    def tick(self, _elapsed: float = 0.0) -> None:
        """VT's own clock: its delay is over."""
        if self.due is not None and self.now() >= self.due:
            self.due = None
            self.rig.zones.set_helper("on")


def obeying_vt(rig: Rig, *, delay: float = 0.0) -> ObeyingVt:
    """VT in place, asking the plugin and obeying it. Give ``tick`` to ``House.before_step``."""
    api = install_vt(rig.hass, core=False)
    core = ObeyingVt(rig, api, delay=delay)
    api.core = core
    return core
