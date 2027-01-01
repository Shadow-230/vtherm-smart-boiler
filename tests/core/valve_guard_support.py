"""W61: what the controller's tests of the guard of open valves share (the plan's "Who wins",
R1 to R27, ``docs/en/development/plans/plan-w61-enough-flow.md``).

Written from the plan and the second wave's contract, not from the code. One room ``z`` with one
valve ``z-v`` is the house unless a test builds its own. The guard is X 50, Y 25, T 3 minutes and
W 2 minutes (``GuardConfig`` defaults): a valve at 60 % starts heating, at 40 % it goes on heating
but does not start, at 20 % it is below Y.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlState,
    decide,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    Opening,
)

MIN = 60.0
HOUR = 3600.0
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
BASE = ControlConfig(curve=CURVE, ramp_k_per_min=None)

GUARD = GuardConfig()  # X 50, Y 25, opening time 3 minutes, wait 2 minutes
X, Y = 50.0, 25.0
WAIT_S = 2 * MIN
OPENING_S = 3 * MIN

WATER = replace(BASE, valve_guard=GUARD)
RELAY = replace(BASE, on_off=True, stale_hand_back_s=None, valve_guard=GUARD)
KEPT_WATER = BoilerCommand(True, 45.0)
KEPT_RELAY = BoilerCommand(True, None)
# Both paths: the config, and the "heat" a restart restores on it.
PATH_PARAMS = [
    pytest.param(WATER, KEPT_WATER, id="water"),
    pytest.param(RELAY, KEPT_RELAY, id="relay"),
]
PATHS = pytest.mark.parametrize("config", [WATER, RELAY], ids=["water", "relay"])
WITH_KEPT = pytest.mark.parametrize(("config", "kept"), PATH_PARAMS)

CUT = CutoffConfig(on=True, threshold=20.0, band=1.0)
# Circuits run by other automation: a tank whose request is an entity, with and without the tick
# "Has its own way for the water" (R8); the last also asks through its room.
TANK = OtherAutomation("tank", requests=True, needed=40.0, own_way=True)
TANK_WAY = replace(TANK, way_told=True)
PLAIN_TANK = OtherAutomation("tank", requests=True, needed=40.0)
FLOOR_ROOMS = OtherAutomation("floor", zones=frozenset({"z"}), needed=40.0)


def zone(t: float, calls: bool = True, zone_id: str = "z", **kw) -> ZoneState:
    """A room VT has started, in its heating mode; it asks (a share of 0.6) or not (0)."""
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6 if calls else 0.0)
    return ZoneState(zone_id, reported_at=t, **kw)


def relay_zone(t: float, calls: bool = True, zone_id: str = "z", **kw) -> ZoneState:
    """A room with a relay: its share is the duty cycle, it tells no valve opening."""
    kw.setdefault("valve_open", None)
    kw.setdefault("on_percent", 0.6 if calls else 0.0)
    kw.setdefault("water_path_told", True)
    return zone(t, calls, zone_id, **kw)


def stopped_zone(t: float, zone_id: str = "z") -> ZoneState:
    """VT's "Stopped": the room held off by the central mode."""
    return zone(t, False, zone_id, heating_enabled=False, central_off=True)


def valve(device: str, percent: float | None, **kw) -> Opening:
    return Opening(device, percent=percent, **kw)


def relay(device: str, on: bool | None = True, since: float | None = 0.0) -> Opening:
    return Opening(device, relay=True, on=on, on_since=since)


def guard_room(
    room_id: str, *openings: Opening, circuit: str | None = None, tells: bool = True
) -> GuardRoom:
    return GuardRoom(room_id, tuple(openings), tells=tells, circuit=circuit)


def vt_count(zones: Iterable[ZoneState], t: float) -> bool:
    """VT's central boiler with a count of 1: on while a known room calls."""
    return any(z.is_known(t, None) and zone_wants_heat(z) for z in zones)


def step(t: float, percent: float | None = 60.0, *, calls: bool = True, **kw) -> ControlInputs:
    """One step: the room ``z`` with its valve at ``percent`` (``None``: cannot be read), asking
    or not; VT's helper as a count of 1 would set it, unless given; cold flame, no hot water."""
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("starts", ())
    kw.setdefault("zones", (zone(t, calls),))
    kw.setdefault("openings", (guard_room("z", valve("z-v", percent)),))
    kw.setdefault("vt_heat", vt_count(kw["zones"], t))
    return ControlInputs(now=t, **kw)


def seq(
    start: float, stop: float, make: Callable[[float], ControlInputs], every: float = 10.0
) -> list[ControlInputs]:
    """The steps from ``start`` up to and including ``stop``, one every ``every`` seconds."""
    count = round((stop - start) / every)
    return [make(start + i * every) for i in range(count + 1)]


def run(
    steps: Iterable[ControlInputs],
    config: ControlConfig = WATER,
    state: ControlState | None = None,
) -> tuple[ControlState, list[ControlDecision]]:
    state = state or ControlState()
    decisions = []
    for one in steps:
        state, decision = decide(state, one, config)
        decisions.append(decision)
    return state, decisions


def heats(decision: ControlDecision) -> bool:
    """The path's "on" was commanded."""
    return decision.command is not None and decision.command.ch_enable is True


def off(decision: ControlDecision) -> bool:
    """The path's "off" was commanded."""
    return decision.command is not None and decision.command.ch_enable is False


def with_guard(config: ControlConfig, **kw) -> ControlConfig:
    """The config with the guard's numbers changed (``wait_min=1`` …)."""
    return replace(config, valve_guard=replace(GUARD, **kw))
