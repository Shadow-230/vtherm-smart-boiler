"""W4: the least pause after heating at control's level (``core.controller.decide``) — the plan's
R13, R15, R16, R17, R18, R19, R20, "Who wins" (row 6), "What Smart Boiler gives out" and "Restart,
unload, crash" (``docs/en/development/plans/plan-w61-enough-flow.md``, the owner's yes of
2027-01-01; contract ``research/2026-12-31-plan-w61/contract-pause.md``, A).

Written from the plan and the contract, not from the code. Every test asserts what is written to
the boiler ("heats" is the path's "on", "off" its usual "off"), the mode and the reasons and what
is told (``held``, ``may_start``, ``heat_wanted``), on the water path and the relay path alike.
The steps are one second apart, so one second before and after the pause's end are steps of their
own. The pause is 5 minutes unless a test says so; it counts from the step at which the plugin
turned heating off. The pure rule is in ``test_least_times.py``, the stored moment in the loop in
``test_loop_pause.py``.

Names beyond the plan's, as the contract fixes them: ``ControlConfig.least_pause`` (a
``PauseConfig``), ``ControlState.pause`` and ``ControlDecision.pause`` (a ``PauseState``),
``ControlInputs.restored_stop``, ``Reason.LEAST_PAUSE``, ``HeldReason.LEAST_PAUSE``.
"""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    HeldReason,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.least_times import (
    PauseConfig,
    PauseStatus,
)
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .test_controller_mixing import CONFIG as MIXED_HOUSE
from .test_controller_mixing import step as mixed_step
from .test_controller_own_water import step as own_step
from .test_controller_second_circuit import EMS_ESP, ESPHOME
from .valve_guard_support import (
    BASE,
    CUT,
    GUARD,
    PLAIN_TANK,
    TANK,
    step,
    stopped_zone,
    zone,
)

T0 = 100_000.0  # the wall clock at the first step: a stored stop can be before it
MIN = 60.0
PAUSE_S = 5 * MIN
YEAR = 365 * 24 * 3600.0

WATER = replace(BASE, least_pause=PauseConfig(True, 5))
RELAY = replace(BASE, on_off=True, stale_hand_back_s=None, least_pause=PauseConfig(True, 5))
WATER_PATH = pytest.param(WATER, id="water")
RELAY_PATH = pytest.param(RELAY, id="relay")
PATHS = pytest.mark.parametrize("config", [WATER_PATH, RELAY_PATH])
# The burn a restart gives again, on each path.
KEPT_HEAT = {"water": BoilerCommand(True, 35.0), "relay": BoilerCommand(True, None)}
KEPT_OFF = {"water": BoilerCommand(False, 35.0), "relay": BoilerCommand(False, None)}


def kept(config: ControlConfig, heat: bool) -> BoilerCommand:
    table = KEPT_HEAT if heat else KEPT_OFF
    return table["relay" if config.on_off else "water"]


@dataclass(frozen=True)
class Tick:
    """One step and what it left."""

    t: float  # seconds after ``T0``
    state: ControlState
    d: ControlDecision

    @property
    def on(self) -> bool:
        """The boiler stands at "heat" after this step (the last command the plugin gave)."""
        return self.state.command is not None and self.state.command.ch_enable

    @property
    def wrote_on(self) -> bool:
        return self.d.command is not None and self.d.command.ch_enable is True


def play(
    config: ControlConfig,
    make: Callable[[float], ControlInputs],
    times: Iterable[float],
    state: ControlState | None = None,
) -> list[Tick]:
    """The steps ``make(t)`` at each ``t`` (seconds after ``T0``), one after the other."""
    state = state or ControlState()
    ticks = []
    for t in times:
        state, decision = decide(state, make(t), config)
        ticks.append(Tick(t, state, decision))
    return ticks


def seconds(end: float, start: float = 0.0) -> list[float]:
    """One step a second, ``start`` to ``end`` inclusive."""
    return [float(t) for t in range(int(start), int(end) + 1)]


def at(ticks: list[Tick], t: float) -> Tick:
    (found,) = [tick for tick in ticks if tick.t == t]
    return found


def first_stop(ticks: list[Tick]) -> float:
    """The first step at which a burn that stood was turned off."""
    for before, after in itertools.pairwise(ticks):
        if before.on and not after.on:
            return after.t
    raise AssertionError("the boiler never stopped")


def asking(t: float, calls: bool = True, percent: float = 60.0, **kw) -> ControlInputs:
    """The house of ``valve_guard_support`` at ``T0 + t``: one room, calling or not."""
    kw.setdefault("vt_off_hold_s", 0.0)  # VT's "off" followed at once, unless a test says so
    return step(T0 + t, percent, calls=calls, **kw)


# --- the causes of a stop, each with its own house -----------------------------------------------
# Each ``make`` gives a burn that a cause stops at a moment the test finds for itself
# (``first_stop``),
# and heat asked again soon after, with the cause gone by the time the pause ends.


def _vt_off(t: float) -> ControlInputs:
    return asking(t, calls=not 50 <= t < 70)


def _limit(t: float) -> ControlInputs:
    """The only valve falls below Y for a while: the wait of 2 minutes, then off; open again."""
    return asking(t, percent=20.0 if 10 <= t < 200 else 60.0)


def _cutoff(t: float) -> ControlInputs:
    """A warm spell: the outdoor cut-off holds from 50 to 100."""
    return asking(t, outdoor_sensor=25.0 if 50 <= t < 100 else 5.0)


def _stopped(t: float) -> ControlInputs:
    """VT's "Stopped": the room held off by the central mode from 50 to 70."""
    if 50 <= t < 70:
        return asking(t, zones=(stopped_zone(T0 + t),), vt_heat=False)
    return asking(t)


def _fault(t: float) -> ControlInputs:
    """The boiler reports its own fault that stops it, for 10 seconds."""
    return asking(t, boiler_fault=50 <= t < 60)


def _tank(t: float) -> ControlInputs:
    """A circuit run by other automation asks alone, stops asking at 50, asks again from 60; no
    room calls."""
    return asking(t, calls=False, circuit_requests={"tank": not 50 <= t < 60})


WITH_TANK = replace(
    BASE,
    other_automation=(PLAIN_TANK,),
    least_pause=PauseConfig(True, 5),
)
FAST = {"outdoor_time_constant_s": 1.0}  # the outdoor value the curve uses follows the sensor


def house(config: ControlConfig, cause: str) -> ControlConfig:
    """``config`` (a path) with what the cause needs."""
    if cause == "limit":
        return replace(config, valve_guard=GUARD)
    if cause == "cutoff":
        return replace(config, outdoor_cutoff=CUT, **FAST)
    if cause == "tank":
        return replace(config, other_automation=(PLAIN_TANK,))
    return config


CAUSES = {
    "vt_off": _vt_off,
    "limit": _limit,
    "cutoff": _cutoff,
    "stopped": _stopped,
    "fault": _fault,
    "tank": _tank,
}
EVERY_CAUSE = pytest.mark.parametrize("cause", list(CAUSES))


# --- the length, after each kind of stop ----------------------------------------------------------


@PATHS
@EVERY_CAUSE
def test_nothing_starts_before_the_pause_is_over_after_any_stop_and_it_starts_at_its_end(
    config: ControlConfig, cause: str
) -> None:
    """R15, "Who wins" row 6: after VT's "off", the limit of open valves, the cut-off, VT's
    "Stopped", the boiler's fault and a circuit that stops asking, 5 minutes pass before anything
    heats: 1 s before the end it is "off", at the end and 1 s after it heats. Nothing "on" is
    written in between, whoever asks."""
    ticks = play(house(config, cause), CAUSES[cause], seconds(700))
    stop = first_stop(ticks)
    assert stop < 200
    assert all(not tick.on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert not any(tick.wrote_on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert not at(ticks, stop + PAUSE_S - 1).on
    assert at(ticks, stop + PAUSE_S).on
    assert at(ticks, stop + PAUSE_S + 1).on
    assert at(ticks, stop + PAUSE_S).d.mode is ControlMode.HEATING
    assert Reason.LEAST_PAUSE not in at(ticks, stop + PAUSE_S).d.reasons
    assert at(ticks, stop + PAUSE_S).d.pause.status is PauseStatus.FREE


@PATHS
@EVERY_CAUSE
def test_the_pause_is_shown_as_the_reason_while_a_call_waits_in_it(
    config: ControlConfig, cause: str
) -> None:
    """R17: the pause is told, and where it keeps a call back the reason is its own — but the
    boiler's fault, which stands above it, and the guard's lock, which is always named."""
    ticks = play(house(config, cause), CAUSES[cause], seconds(700))
    stop = first_stop(ticks)
    waiting = [tick for tick in ticks if stop + 100 <= tick.t < stop + PAUSE_S - 1]
    assert waiting
    for tick in waiting:
        assert tick.d.pause.pausing
        assert tick.d.heat_wanted
        assert Reason.LEAST_PAUSE in tick.d.reasons
        assert tick.d.held is HeldReason.LEAST_PAUSE
        assert tick.d.may_start is False
        assert tick.d.mode is ControlMode.IDLE


@PATHS
@pytest.mark.parametrize("minutes", [3, 4, 7, 10])
def test_the_pause_lasts_as_many_minutes_as_set(config: ControlConfig, minutes: int) -> None:
    """3 to 10 minutes: to the second."""
    config = replace(config, least_pause=PauseConfig(True, minutes))
    ticks = play(config, _vt_off, seconds(50 + minutes * 60 + 5))
    stop = first_stop(ticks)
    length = minutes * MIN
    assert not at(ticks, stop + length - 1).on
    assert at(ticks, stop + length).on
    assert at(ticks, stop + length + 1).on


@PATHS
def test_a_stop_is_the_step_the_plugin_turns_heating_off_not_the_one_vt_turns_its_call_off(
    config: ControlConfig,
) -> None:
    """R15: VT's "off" is held for its own hold (I26) while heat flows; the pause counts from the
    step the boiler is really turned off, not from VT's "off"."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 400, flame=True, vt_off_hold_s=120.0)

    ticks = play(config, make, seconds(900))
    stop = first_stop(ticks)
    assert stop > 50  # VT's "off" at 50 did not turn the boiler off at once
    assert stop >= 50 + 100  # the hold of its "off" (about 120 s) went on first
    assert at(ticks, stop - 1).on
    # VT calls again at 400: counted from VT's "off" at 50 the pause would be over at 350 and the
    # boiler would start at 400; counted from the real stop it waits until stop + 5 minutes.
    assert at(ticks, stop + PAUSE_S - 1).on is False
    assert at(ticks, stop + PAUSE_S).on
    assert stop + PAUSE_S > 400


@PATHS
def test_a_flame_out_is_no_stop(config: ControlConfig) -> None:
    """R15: "not from a flame-out". The flame goes out and comes back while VT calls all the time:
    the plugin still heats, asks for it, and holds nothing."""

    def make(t: float) -> ControlInputs:
        return asking(t, flame=not 100 <= t < 160)

    ticks = play(config, make, seconds(400))
    assert all(tick.on for tick in ticks)
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)
    assert {tick.d.pause.status for tick in ticks} == {PauseStatus.FREE}
    assert all(tick.d.held is None for tick in ticks)


@PATHS
def test_the_pause_never_stops_a_burn(config: ControlConfig) -> None:
    """R16: a burn that begins as the pause ends goes on for an hour while VT calls; a burn of the
    second minute after a start that stood still is not stopped either."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 10 <= t < 20)

    ticks = play(config, make, seconds(4000))
    stop = first_stop(ticks)
    begun = stop + PAUSE_S
    assert at(ticks, begun).on
    assert all(tick.on for tick in ticks if tick.t >= begun)
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks if tick.t >= begun)


@PATHS
def test_a_pause_does_not_begin_while_nothing_was_heated(config: ControlConfig) -> None:
    """R15: it counts from a step that turns heating off. With nobody calling from the first step
    no burn stood, no stop happened, and the call that comes heats at once."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=t >= 100)

    ticks = play(config, make, seconds(200))
    assert not any(tick.on for tick in ticks if tick.t < 100)
    assert at(ticks, 100).on
    assert all(tick.d.pause.status is PauseStatus.FREE for tick in ticks)
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)


@PATHS
def test_every_stop_gives_its_own_pause(config: ControlConfig) -> None:
    """Three burns in a row, each ended by VT's "off": each is followed by 5 minutes."""

    def make(t: float) -> ControlInputs:
        cycle = t % 1000
        return asking(t, calls=not 100 <= cycle < 110)

    ticks = play(config, make, seconds(3050))
    stops = [after.t for before, after in itertools.pairwise(ticks) if before.on > after.on]
    assert len(stops) == 3
    for stop in stops:
        assert not at(ticks, stop + PAUSE_S - 1).on
        assert at(ticks, stop + PAUSE_S).on


# --- the pause holds every asker ------------------------------------------------------------------


@PATHS
def test_a_frost_call_waits_too(config: ControlConfig) -> None:
    """R15: "no VT, circuit or frost call": in a hard frost, heating a room held at frost
    protection, the boiler waits the same minutes."""

    def make(t: float) -> ControlInputs:
        return asking(
            t,
            calls=not 50 <= t < 60,
            outdoor_sensor=-20.0,
            zones=(zone(T0 + t, not 50 <= t < 60, temperature=4.0, target=7.0),),
        )

    ticks = play(config, make, seconds(500))
    stop = first_stop(ticks)
    assert not any(tick.wrote_on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert at(ticks, stop + PAUSE_S).on


def tank_house(config: ControlConfig, *, own_way: bool, guard: bool) -> ControlConfig:
    tank = TANK if own_way else PLAIN_TANK
    found = replace(config, other_automation=(tank,))
    return replace(found, valve_guard=GUARD) if guard else found


@PATHS
@pytest.mark.parametrize("own_way", [True, False], ids=["own_way", "no_own_way"])
@pytest.mark.parametrize("guard", [True, False], ids=["guard", "no_guard"])
def test_a_tank_waits_too_ticked_or_not_and_heats_at_the_pause_end(
    config: ControlConfig, own_way: bool, guard: bool
) -> None:
    """R15, settled decision 8: a tank asks alone (the rooms do not). Where it passes the limit by
    its own way — the tick, with the guard on — it is held all the same; after the pause it is
    heated, so long as it asks."""
    found = tank_house(config, own_way=own_way, guard=guard)
    ticks = play(found, _tank, seconds(500))
    stop = first_stop(ticks)
    assert stop == 50
    for tick in ticks:
        if stop <= tick.t < stop + PAUSE_S:
            assert not tick.wrote_on
            assert not tick.on
    assert at(ticks, stop + PAUSE_S - 1).d.held is HeldReason.LEAST_PAUSE
    assert at(ticks, stop + PAUSE_S).on  # the rooms' valve stands at 60 %: X is reached
    assert Reason.CIRCUIT_ASKS in at(ticks, stop + PAUSE_S).d.reasons


@PATHS
def test_a_passing_tank_alone_is_off_in_the_pause_and_heats_after_it(
    config: ControlConfig,
) -> None:
    """Row 6 above row 7: a ticked tank passes the guard, and is held by the pause all the same;
    once
    the pause is over row 7 heats it with the rooms held (valves shut)."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=True, percent=30.0, circuit_requests={"tank": not 100 <= t < 110})

    found = tank_house(config, own_way=True, guard=True)
    ticks = play(found, make, seconds(600))
    stop = first_stop(ticks)
    assert stop == 100
    assert not any(tick.wrote_on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert at(ticks, stop + PAUSE_S).on
    assert Reason.CIRCUIT_ASKS in at(ticks, stop + PAUSE_S).d.reasons
    assert at(ticks, stop + PAUSE_S - 1).d.reasons.count(Reason.LEAST_PAUSE) == 1


@pytest.mark.parametrize("house_config", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])
def test_the_second_circuit_alone_is_heating_and_is_held_by_the_pause_too(
    house_config: ControlConfig,
) -> None:
    """R15: "heat asked" is also the second circuit alone, the boiler's own heating off: its stop
    begins a pause, and in it no circuit is enabled — circuit 2's boiler stays off to the end."""
    config = replace(house_config, least_pause=PauseConfig(True, 5))

    def make(t: float) -> ControlInputs:
        calls = () if 50 <= t < 60 else ("bath",)
        return own_step(T0 + t, calls=calls)

    ticks = play(config, make, seconds(500))
    on = [tick for tick in ticks if tick.d.second is not None and tick.d.second.boiler]
    assert on
    stop = (
        max(tick.t for tick in ticks if tick.t < 50 and tick.d.second and tick.d.second.boiler) + 1
    )
    assert stop == 50
    for tick in ticks:
        if stop <= tick.t < stop + PAUSE_S:
            assert tick.d.second is not None
            assert tick.d.second.boiler is False
            assert not tick.wrote_on
            assert tick.d.command is None or tick.d.command.ch_enable is False
    after = at(ticks, stop + PAUSE_S)
    assert after.d.second is not None
    assert after.d.second.boiler is True
    assert after.d.pause.status is PauseStatus.FREE


@PATHS
def test_a_change_of_who_is_heated_with_no_step_between_is_no_stop(config: ControlConfig) -> None:
    """R15: the rooms stop asking and a tank asks at the same step: heat is asked all the way, so
    nothing begins a pause and the tank is heated at once."""
    found = replace(config, other_automation=(PLAIN_TANK,))

    def make(t: float) -> ControlInputs:
        rooms = t < 50
        return asking(t, calls=rooms, circuit_requests={"tank": not rooms})

    ticks = play(found, make, seconds(200))
    assert all(tick.on for tick in ticks)
    assert {tick.d.pause.status for tick in ticks} == {PauseStatus.FREE}


# --- hot water is the boiler's own, and the pause counts under it --------------------------------


@PATHS
def test_hot_water_is_not_touched_and_the_pause_goes_on_counting_under_it(
    config: ControlConfig,
) -> None:
    """R16: a draw in the pause writes no heating "on"; the pause's end stays where the stop put
    it, so the heating is asked again at that very step, the draw still running."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 60, dhw=100 <= t < 400, flame=100 <= t < 400)

    ticks = play(config, make, seconds(500))
    stop = first_stop(ticks)
    assert not any(tick.wrote_on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert not any(tick.on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert at(ticks, stop + PAUSE_S - 1).d.pause.status is PauseStatus.PAUSING
    assert at(ticks, stop + PAUSE_S).d.pause.status is PauseStatus.FREE
    assert at(ticks, stop + PAUSE_S).on  # the draw still runs: the pause did not wait for it
    assert at(ticks, 450).on


@PATHS
def test_a_draw_that_ends_inside_the_pause_waits_for_the_rest_only(config: ControlConfig) -> None:
    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 60, dhw=100 <= t < 200, flame=100 <= t < 200)

    ticks = play(config, make, seconds(500))
    stop = first_stop(ticks)
    assert not at(ticks, 200).on  # the draw is over, the pause is not
    assert at(ticks, stop + PAUSE_S - 1).on is False
    assert at(ticks, stop + PAUSE_S).on  # not 5 minutes after the draw


@PATHS
def test_a_draw_does_not_stop_a_pause_that_already_ran_out_and_is_no_stop_itself(
    config: ControlConfig,
) -> None:
    """Hot water beginning in a burn and ending: no pause follows it — the plugin turned heating
    off for no reason of its own."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=True, dhw=100 <= t < 200, flame=100 <= t < 200)

    ticks = play(config, make, seconds(400))
    # Whatever a draw does to the command, no pause is counted for it and no hold is told after it.
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)
    assert at(ticks, 300).on


# --- a hand-back is no stop -----------------------------------------------------------------------


@PATHS
def test_control_switched_off_in_a_burn_is_no_stop_and_no_pause_follows(
    config: ControlConfig,
) -> None:
    """R15, R16: a hand-back is no stop. Switched off in a burn and on again: heating at the first
    step with nothing to wait for."""

    def make(t: float) -> ControlInputs:
        return asking(t, enabled=not 100 <= t < 150)

    ticks = play(config, make, seconds(300))
    assert at(ticks, 99).on
    assert at(ticks, 120).d.hand_back or at(ticks, 100).d.hand_back
    assert at(ticks, 150).on
    assert at(ticks, 150).d.pause.status is PauseStatus.FREE
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)


@PATHS
def test_control_switched_off_and_on_inside_a_pause_waits_for_its_rest_only(
    config: ControlConfig,
) -> None:
    """A stop at 50, control off from 100 to 150, on again at 150: the pause ends at 350 as it
    would have, neither at once nor 5 minutes after the switching on."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 60, enabled=not 100 <= t < 150)

    ticks = play(config, make, seconds(500))
    stop = 50.0
    assert at(ticks, 150).d.pause.status is PauseStatus.PAUSING
    assert at(ticks, 150).d.pause.until == pytest.approx(T0 + stop + PAUSE_S)
    assert not at(ticks, stop + PAUSE_S - 1).on
    assert at(ticks, stop + PAUSE_S).on


@PATHS
def test_the_pause_keeps_counting_while_control_is_off(config: ControlConfig) -> None:
    """Followed at every step, control on or off: a pause that ends while control is off is over
    when it is switched on again."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 60, enabled=not 100 <= t < 500)

    ticks = play(config, make, seconds(600))
    assert at(ticks, 499).d.pause.status is PauseStatus.FREE
    assert at(ticks, 500).on  # on again, nothing left to wait for


@PATHS
def test_a_hand_back_by_an_alarm_and_the_blockers_are_no_stop(config: ControlConfig) -> None:
    """A latch and a blocker hand the boiler back: no pause is counted from them, and none is
    invented for the heat that was on."""

    def make(t: float) -> ControlInputs:
        blockers = ("no_hand_back",) if 100 <= t < 150 else ()
        return asking(t, blockers=blockers)

    ticks = play(config, make, seconds(300))
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)
    assert at(ticks, 150).on


# --- restart: the recognition period, the kept command, the stored moment -------------------------


def restart(
    config: ControlConfig,
    *,
    heat: bool,
    stop: Any = None,
    starting_until: float = 100.0,
    end: float = 700.0,
    calls: Callable[[float], bool] = lambda t: True,
    **more: Any,
) -> list[Tick]:
    """A start: Home Assistant starting until ``starting_until``, the last run's command given
    again (``heat``) with the moment of its last stop (``stop``, seconds on the wall clock)."""

    def make(t: float) -> ControlInputs:
        blockers = (HA_STARTING,) if t < starting_until else ()
        return asking(
            t,
            calls=calls(t),
            blockers=blockers,
            restored_command=kept(config, heat),
            restored_stop=stop,
            **more,
        )

    return play(config, make, seconds(end, 0))


@PATHS
def test_a_kept_heat_goes_on_in_the_recognition_period_and_is_no_pause(
    config: ControlConfig,
) -> None:
    """R16: the recognition period gives again the command the last run left: a burn. It goes on,
    also where a stored stop says "a minute ago" — the burn came after it — and VT's call goes on
    heating after the period."""
    ticks = restart(config, heat=True, stop=T0 - 60)
    assert all(tick.on for tick in ticks)
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)
    assert {tick.d.pause.status for tick in ticks} == {PauseStatus.FREE}


@PATHS
def test_a_kept_off_inside_a_pause_waits_for_the_rest_of_it_after_the_restart(
    config: ControlConfig,
) -> None:
    """Restart, a stop stored 100 s before the first step: the recognition period starts nothing,
    and
    after it — at 110 — VT's call waits for the rest, to 200 (= stop + 5 minutes), no longer."""
    ticks = restart(config, heat=False, stop=T0 - 100, starting_until=110.0)
    stop_at = -100.0
    assert not any(tick.wrote_on for tick in ticks if tick.t < 200)
    assert at(ticks, 199).d.pause.status is PauseStatus.PAUSING
    assert at(ticks, 199).d.pause.until == pytest.approx(T0 + stop_at + PAUSE_S)
    assert at(ticks, 199).d.held is HeldReason.LEAST_PAUSE
    assert not at(ticks, 199).on
    assert at(ticks, 200).on
    assert at(ticks, 201).on


@PATHS
def test_a_kept_off_waits_in_the_recognition_period_itself_and_starts_nothing(
    config: ControlConfig,
) -> None:
    """Within the period a kept "off" starts nothing, as before the pause existed — pause or no
    pause. The pause is followed meanwhile and is told to the end it had."""
    ticks = restart(config, heat=False, stop=T0 - 100, starting_until=1000.0, end=300)
    assert not any(tick.wrote_on for tick in ticks)
    assert all(not tick.on for tick in ticks)
    assert at(ticks, 150).d.pause.status is PauseStatus.PAUSING
    assert at(ticks, 200).d.pause.status is PauseStatus.FREE


@PATHS
@pytest.mark.parametrize(
    "stop",
    [None, math.nan, math.inf, -math.inf, "soon", True, [T0], T0 - YEAR, T0 - 301, T0 - 10_000],
    ids=[
        "missing",
        "nan",
        "inf",
        "minus_inf",
        "text",
        "flag",
        "list",
        "a_year_old",
        "just_over",
        "long_over",
    ],
)
def test_a_stored_stop_that_is_missing_wrong_or_over_gives_no_pause(
    config: ControlConfig, stop: Any
) -> None:
    """Restart with a kept "off": no pause is waited for where the stored moment is missing, not a
    number, or older than the pause. VT's call heats as soon as the recognition period is over."""
    ticks = restart(config, heat=False, stop=stop, starting_until=110.0)
    assert not any(tick.wrote_on for tick in ticks if tick.t < 110)
    assert at(ticks, 110).on
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in ticks)


@PATHS
@pytest.mark.parametrize("ahead", [1.0, 100.0, 299.0, 3600.0, YEAR])
def test_a_stored_stop_in_the_future_counts_from_now_and_is_never_longer_than_set(
    config: ControlConfig, ahead: float
) -> None:
    """The clock was set back, or the store is wrong: the pause counts from the first step — at
    most 5 minutes from it, not ``ahead`` seconds more."""
    ticks = restart(config, heat=False, stop=T0 + ahead, starting_until=50.0, end=700)
    assert not at(ticks, PAUSE_S - 1).on
    assert at(ticks, PAUSE_S).on
    assert at(ticks, PAUSE_S).d.pause.status is PauseStatus.FREE


@PATHS
def test_a_kept_off_with_the_pause_off_starts_as_it_always_did(config: ControlConfig) -> None:
    """With the option off a stored stop is of no account."""
    off = replace(config, least_pause=None)
    ticks = restart(off, heat=False, stop=T0 - 100, starting_until=110.0)
    assert at(ticks, 110).on


@PATHS
def test_a_kept_heat_that_the_first_decision_turns_off_is_a_stop(config: ControlConfig) -> None:
    """A burn kept through the period, nobody calling when it ends: the decision turns it off — the
    plugin's own stop — and a call a little later waits 5 minutes from that step."""

    def calls(t: float) -> bool:
        return t >= 130

    ticks = restart(config, heat=True, stop=None, starting_until=100.0, calls=calls)
    stop = first_stop(ticks)
    assert stop >= 100
    assert at(ticks, 130).d.pause.pausing
    assert not any(tick.wrote_on for tick in ticks if 130 <= tick.t < stop + PAUSE_S)
    assert at(ticks, stop + PAUSE_S).on
    assert not at(ticks, stop + PAUSE_S - 1).on


# --- the last moments of a pause: VT's delay -----------------------------------------------------


def last_moments(
    config: ControlConfig,
    delay: float | None,
    *,
    calls: bool = True,
    end: float = 400,
    **more: Any,
) -> list[Tick]:
    """A stop at 50 (VT's "off"), VT asking again from 70; VT's activation delay is ``delay``
    seconds as its settings say (``None``: not known)."""

    def make(t: float) -> ControlInputs:
        asks = calls and not 50 <= t < 70
        return asking(t, calls=asks, vt_delay_s=delay, vt_would_call=True if asks else None, **more)

    return play(config, make, seconds(end))


@PATHS
@pytest.mark.parametrize("delay", [0.0, None], ids=["zero", "unknown"])
def test_with_no_delay_known_or_none_the_pause_is_held_to_its_end(
    config: ControlConfig, delay: float | None
) -> None:
    """R13: where VT's delay is 0 or not known, ``held`` lasts to the second the pause ends."""
    ticks = last_moments(config, delay)
    end = 50 + PAUSE_S
    for tick in ticks:
        if 70 <= tick.t < end:
            assert tick.d.held is HeldReason.LEAST_PAUSE
            assert tick.d.may_start is False
            assert tick.d.heat_wanted is True
            assert not tick.on
    after = at(ticks, end)
    assert after.d.held is None
    assert after.d.may_start is True
    assert after.on


@PATHS
@pytest.mark.parametrize("delay", [1.0, 60.0, 120.0, 240.0, 299.0])
def test_held_ends_one_vt_delay_before_the_pause_and_heat_still_waits(
    config: ControlConfig, delay: float
) -> None:
    """R13: VT waits its delay within the pause, so ``held`` (the sensor) ends ``delay`` seconds
    before it does; from then ``may_start`` stays false and heat still waits to the pause's end, and
    ``heat_wanted`` stays true."""
    ticks = last_moments(config, delay)
    end = 50 + PAUSE_S
    early = end - delay
    assert at(ticks, early - 1).d.held is HeldReason.LEAST_PAUSE
    assert at(ticks, early).d.held is None
    for tick in ticks:
        if 70 <= tick.t < end:
            assert tick.d.may_start is False
            assert tick.d.heat_wanted is True
            assert not tick.on
            assert not tick.wrote_on
    assert at(ticks, end).on
    assert at(ticks, end).d.may_start is True


@PATHS
@pytest.mark.parametrize("delay", [300.0, 600.0, 10_000.0])
def test_a_delay_as_long_as_the_pause_or_longer_never_tells_it_held(
    config: ControlConfig, delay: float
) -> None:
    """R13: "a delay longer than the pause: never held, ``may_start`` false all through" — and
    heat still waits to the end."""
    ticks = last_moments(config, delay)
    end = 50 + PAUSE_S
    for tick in ticks:
        if 70 <= tick.t < end:
            assert tick.d.held is None
            assert tick.d.may_start is False
            assert tick.d.heat_wanted is True
            assert not tick.on
    assert at(ticks, end).on


@PATHS
@pytest.mark.parametrize("delay", [-1.0, -600.0, math.nan, math.inf, -math.inf])
def test_a_delay_that_is_no_usable_number_is_taken_as_none(
    config: ControlConfig, delay: float
) -> None:
    """Wrong input: VT's delay below 0, NaN or infinite counts as not known — held to the end, and
    no crash; the pause itself is the same."""
    ticks = last_moments(config, delay)
    end = 50 + PAUSE_S
    assert at(ticks, end - 1).d.held is HeldReason.LEAST_PAUSE
    assert not at(ticks, end - 1).on
    assert at(ticks, end).on


@PATHS
def test_in_the_last_moments_the_limits_or_the_cutoffs_word_is_told_as_held(
    config: ControlConfig,
) -> None:
    """R13: from one delay before the end ``held`` is what the limit or the cut-off says."""
    found = replace(config, outdoor_cutoff=CUT, **FAST)

    def make(t: float) -> ControlInputs:
        return asking(
            t,
            calls=not 50 <= t < 70,
            outdoor_sensor=25.0 if t >= 50 else 5.0,
            vt_delay_s=120.0,
            vt_would_call=True,
        )

    ticks = play(found, make, seconds(400))
    end = 50 + PAUSE_S
    assert at(ticks, end - 121).d.held is HeldReason.LEAST_PAUSE
    assert at(ticks, end - 120).d.held is HeldReason.OUTDOOR_CUTOFF
    assert at(ticks, end).d.held is HeldReason.OUTDOOR_CUTOFF
    assert at(ticks, end).d.may_start is False
    assert not any(tick.on for tick in ticks if tick.t >= 50)


@PATHS
def test_with_nobody_calling_the_pause_is_told_without_heat_wanted(config: ControlConfig) -> None:
    """``heat_wanted`` is VT's call or a circuit that asks: none asks here, so none is wanted
    though the pause runs; the history records an idle hold then."""
    ticks = last_moments(config, 120.0, calls=False)
    assert first_stop(play(config, lambda t: asking(t, calls=t < 50), seconds(60))) == 50
    for tick in ticks:
        if 60 <= tick.t < 340:
            assert tick.d.heat_wanted is False
            assert not tick.on


@PATHS
def test_vts_own_delay_running_in_the_pause_is_a_call_the_pause_keeps_back(
    config: ControlConfig,
) -> None:
    """R12, R18: VT's thresholds are reached and it waits its delay, its helper still off: that
    is a call — the reason is the pause's, not "activation delay" — and nothing heats."""

    def make(t: float) -> ControlInputs:
        if t < 50:
            return asking(t)
        return asking(t, vt_heat=False, vt_delay=True, vt_delay_at=50.0, vt_delay_s=120.0)

    ticks = play(config, make, seconds(200))
    for tick in ticks:
        if 60 <= tick.t < 200:
            assert Reason.LEAST_PAUSE in tick.d.reasons
            assert Reason.ACTIVATION_DELAY not in tick.d.reasons
            assert tick.d.heat_wanted is True
            assert not tick.wrote_on


# --- row 3 above the pause, and the pause above the rest -----------------------------------------


@PATHS
def test_a_fault_inside_a_pause_is_named_and_the_pause_goes_on(config: ControlConfig) -> None:
    """Row 3 above row 6: the boiler's fault is the mode and the reason; the pause counts on, so
    the clearing of the fault does not give a second one."""

    def make(t: float) -> ControlInputs:
        return asking(t, calls=not 50 <= t < 60, boiler_fault=100 <= t < 200)

    ticks = play(config, make, seconds(500))
    for tick in ticks:
        if 100 <= tick.t < 200:
            assert tick.d.mode is ControlMode.BOILER_FAULT
            assert Reason.BOILER_FAULT in tick.d.reasons
            assert Reason.LEAST_PAUSE not in tick.d.reasons
            assert tick.d.held is None
            assert tick.d.may_start is False
            assert not tick.on
    assert not at(ticks, 349).on
    assert at(ticks, 350).on


@PATHS
def test_the_pause_is_the_reason_above_the_guard_and_the_cutoff_while_a_call_waits(
    config: ControlConfig,
) -> None:
    """Row 6 above rows 8 and 9, R17: the pause, the guard's too-closed valves and the cut-off all
    hold; the upper row's reason is shown, and the others come back one by one as it ends."""
    found = replace(config, valve_guard=GUARD, outdoor_cutoff=CUT, **FAST)

    def make(t: float) -> ControlInputs:
        return asking(t, percent=60.0 if t < 50 else 30.0, outdoor_sensor=5.0 if t < 50 else 25.0)

    ticks = play(found, make, seconds(500))
    stop = first_stop(ticks)
    assert stop <= 60
    for tick in ticks:
        if stop + 20 <= tick.t < stop + PAUSE_S:
            assert Reason.LEAST_PAUSE in tick.d.reasons
            assert Reason.VALVES_TOO_CLOSED not in tick.d.reasons
            assert Reason.OUTDOOR_CUTOFF not in tick.d.reasons
    end = at(ticks, stop + PAUSE_S)
    assert not end.on
    assert Reason.LEAST_PAUSE not in end.d.reasons
    assert Reason.VALVES_TOO_CLOSED in end.d.reasons
    assert end.d.guard.status is GuardStatus.HELD


@PATHS
def test_a_pause_and_a_lock_together_show_the_pause_while_vt_calls_and_the_lock_after(
    config: ControlConfig,
) -> None:
    """Two holds, VT calls: the upper row's reason is shown — the pause's — and it is what "Heating
    held" says; the lock itself is followed all the same (its status), and the pause ending leaves
    the lock as the reason."""
    found = replace(config, valve_guard=GUARD)

    def make(t: float) -> ControlInputs:
        if t < 50:
            return asking(t)
        return asking(t, percent=None)

    ticks = play(found, make, seconds(500))
    stop = first_stop(ticks)
    inside = at(ticks, stop + 30)
    assert inside.d.guard.status is GuardStatus.LOCKED
    assert Reason.LEAST_PAUSE in inside.d.reasons
    assert inside.d.held is HeldReason.LEAST_PAUSE
    assert not inside.on
    after = at(ticks, stop + PAUSE_S + 1)
    assert Reason.VALVES_NOT_KNOWN in after.d.reasons
    assert after.d.held is HeldReason.VALVES_NOT_KNOWN
    assert not after.on


@PATHS
def test_a_lock_is_always_named_in_a_pause_even_where_vt_would_not_call(
    config: ControlConfig,
) -> None:
    """R17 "the lock is always named": a room asks with an opening that cannot be read, VT's own
    thresholds are not reached, a pause runs: the lock's reason is shown and the pause is the hold
    told (it is the upper row)."""
    found = replace(config, valve_guard=GUARD)

    def make(t: float) -> ControlInputs:
        if t < 50:
            return asking(t)
        return asking(t, percent=None, vt_heat=False, vt_would_call=False, rooms_decide=True)

    ticks = play(found, make, seconds(200))
    inside = at(ticks, 150)
    assert inside.d.guard.status is GuardStatus.LOCKED
    assert Reason.VALVES_NOT_KNOWN in inside.d.reasons
    assert inside.d.held is HeldReason.LEAST_PAUSE
    assert not inside.on


@PATHS
def test_vts_stopped_in_a_pause_ends_nothing_of_it(config: ControlConfig) -> None:
    """Row 4: VT's "Stopped" decides no more than itself; the pause goes on under it."""

    def make(t: float) -> ControlInputs:
        if 100 <= t < 200:
            return asking(t, zones=(stopped_zone(T0 + t),), vt_heat=False)
        return asking(t, calls=not 50 <= t < 60)

    ticks = play(config, make, seconds(500))
    assert not any(tick.on for tick in ticks if 50 <= tick.t < 350)
    assert at(ticks, 350).on


# --- no safeguard rests on VT --------------------------------------------------------------------
# VT's side answers the plugin's "no", refuses, raises, or never asks: the helper it leaves
# standing differs, the inputs follow. In none may a run heat while held or in a pause.

VT_SIDES = {
    # VT obeys: its helper off by our "no", its own threshold still says call (R18)
    "answering": {"vt_heat": False, "vt_would_call": True, "rooms_decide": True},
    # VT never asked, refused, or raised: its helper stays on with the call
    "never_asking": {"vt_heat": True, "vt_would_call": None, "rooms_decide": False},
    # Zone Boiler Demand there and silent: its helper stays on, VT asks another decider
    "beside_zbd": {"vt_heat": True, "vt_would_call": None, "rooms_decide": False},
    # VT's decision not told at all for a moment
    "helper_unknown": {"vt_heat": None, "vt_would_call": None, "rooms_decide": True},
}
EVERY_VT = pytest.mark.parametrize("side", list(VT_SIDES))


@PATHS
@EVERY_VT
@EVERY_CAUSE
def test_no_run_heats_in_a_pause_whatever_vts_side_does(
    config: ControlConfig, side: str, cause: str
) -> None:
    """The safeguards rest on the plugin's own command: with VT's helper off by our "no", kept on
    as if nobody answered, or unknown, nothing is written "on" from the stop to the pause's end."""
    base = CAUSES[cause]
    told = VT_SIDES[side]

    def make(t: float) -> ControlInputs:
        inputs = base(t)
        if t <= 55 or cause in ("tank", "fault"):
            return inputs  # the burn itself: as VT calls it
        calling = inputs.vt_heat is not False and (inputs.zones[0].valve_open or 0.0) > 0.0
        return replace(inputs, **told) if calling else inputs

    ticks = play(house(config, cause), make, seconds(500))
    stop = first_stop(ticks)
    assert not any(tick.wrote_on for tick in ticks if stop <= tick.t < stop + PAUSE_S)
    assert not any(tick.on for tick in ticks if stop <= tick.t < stop + PAUSE_S)


# --- the option off or unusable: the same as no option --------------------------------------------


def a_day(t: float) -> ControlInputs:
    """A day of calls in bursts, with hot water and VT's "off" here and there: what has to give
    the same decisions with the option off as with none."""
    rng = random.Random(int(t) // 600)
    calls = rng.random() < 0.55
    dhw = (int(t) // 1500) % 7 == 3
    return asking(
        t,
        calls=calls,
        dhw=dhw,
        flame=calls,
        percent=60.0,
        vt_off_hold_s=120.0 if (int(t) // 3000) % 2 else 0.0,
    )


def same_as_today(a: list[Tick], b: list[Tick]) -> None:
    assert len(a) == len(b)
    for one, other in zip(a, b, strict=True):
        assert replace(one.d, pause=other.d.pause) == other.d, one.t
        assert one.state.command == other.state.command, one.t


@PATHS
@pytest.mark.parametrize(
    "option",
    [
        None,
        PauseConfig(on=False),
        PauseConfig(on=False, minutes=None),
        PauseConfig(on=False, minutes=99),
    ],
    ids=["none", "off", "off_no_minutes", "off_bad_minutes"],
)
def test_with_the_option_off_every_decision_is_what_it_was_without_it(
    config: ControlConfig, option: PauseConfig | None
) -> None:
    """A day (every ten seconds) with the option off writes exactly what it writes today: the same
    decisions step by step, and a pause that says it is off."""
    without = replace(config, least_pause=None)
    with_it = replace(config, least_pause=option)
    times = [float(t) for t in range(0, 86_400, 10)]
    plain = play(without, a_day, times)
    off = play(with_it, a_day, times)
    same_as_today(plain, off)
    assert {tick.d.pause.status for tick in off} == {PauseStatus.OFF}
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in off)
    assert all(tick.d.held is None for tick in off)
    assert any(tick.wrote_on for tick in off)  # the day did heat


@PATHS
@pytest.mark.parametrize(
    "minutes",
    [None, math.nan, math.inf, -math.inf, 2, 2.9, 10.1, 11, 0, -5, "5", True, [5], 10**400],
)
def test_an_option_that_cannot_be_used_holds_nothing_and_control_runs(
    config: ControlConfig, minutes: Any
) -> None:
    """Wrong input (type, range, NaN): the decisions are those of no option, the status says
    "invalid", nothing crashes, and every stop may be followed by a start at once."""
    without = replace(config, least_pause=None)
    bad = replace(config, least_pause=PauseConfig(True, minutes))
    times = [float(t) for t in range(0, 20_000, 10)]
    plain = play(without, a_day, times)
    invalid = play(bad, a_day, times)
    same_as_today(plain, invalid)
    assert {tick.d.pause.status for tick in invalid} == {PauseStatus.INVALID}
    assert all(not tick.d.pause.pausing for tick in invalid)
    assert all(Reason.LEAST_PAUSE not in tick.d.reasons for tick in invalid)


@PATHS
def test_the_off_option_heats_at_once_after_a_stop_where_the_pause_would_wait(
    config: ControlConfig,
) -> None:
    """Contrast to the tests above: the very run that waits 5 minutes with the option on starts
    again 20 seconds after the stop with it off."""
    on = play(config, _vt_off, seconds(500))
    off = play(replace(config, least_pause=None), _vt_off, seconds(500))
    assert at(off, 70).on
    assert not at(on, 70).on


def play_changing(config: ControlConfig, minutes_at: Callable[[float], float], end: float):
    """A stop at 50 (VT's "off"), the option's minutes as ``minutes_at`` says at each step: the
    save of the settings reloads the plugin, the new config is read at the next step."""
    state = ControlState()
    ticks: list[Tick] = []
    for t in seconds(end):
        chosen = replace(config, least_pause=PauseConfig(True, minutes_at(t)))
        state, decision = decide(state, _vt_off(t), chosen)
        ticks.append(Tick(t, state, decision))
    return ticks


@PATHS
def test_the_minutes_shortened_in_a_pause_end_it_at_once_when_the_new_length_is_over(
    config: ControlConfig,
) -> None:
    """10 minutes from the stop at 50, shortened to 3 at 300: 3 minutes ended at 230, so the boiler
    starts at the very step of the change, not at 650."""
    ticks = play_changing(config, lambda t: 10 if t < 300 else 3, 400)
    assert first_stop(ticks) == 50
    assert not at(ticks, 299).on
    assert at(ticks, 300).on


@PATHS
def test_the_minutes_shortened_in_a_pause_end_it_at_the_new_length(config: ControlConfig) -> None:
    ticks = play_changing(config, lambda t: 10 if t < 100 else 4, 400)
    assert not at(ticks, 289).on
    assert at(ticks, 290).on  # 4 minutes from the stop at 50


@PATHS
def test_the_minutes_lengthened_in_a_pause_hold_on(config: ControlConfig) -> None:
    """3 minutes would end at 230; 10 set at 200 hold it to 650."""
    ticks = play_changing(config, lambda t: 3 if t < 200 else 10, 700)
    assert not at(ticks, 229).on
    assert not at(ticks, 230).on
    assert not at(ticks, 649).on
    assert at(ticks, 650).on


@PATHS
def test_the_option_switched_off_in_a_pause_heats_at_once_and_on_again_begins_nothing(
    config: ControlConfig,
) -> None:
    state = ControlState()
    ticks: list[Tick] = []
    for t in seconds(300):
        chosen = replace(config, least_pause=PauseConfig(True, 5) if t < 100 or t >= 200 else None)
        state, decision = decide(state, _vt_off(t), chosen)
        ticks.append(Tick(t, state, decision))
    assert not at(ticks, 99).on
    assert at(ticks, 100).on  # the option off: VT calls, nothing holds
    assert at(ticks, 200).on  # on again, heating: the pause never stops a burn
    assert at(ticks, 250).on


# --- the claims on the water stay ----------------------------------------------------------------


def test_the_rooms_claims_on_the_water_stay_in_a_pause_as_in_vts_own_delay() -> None:
    """ "No mixing valve is closed for a pause": a pause is part of an ordinary start, as VT's delay
    is. The floor's room keeps its claim and its need through the pause, as through VT's delay."""
    config = replace(MIXED_HOUSE, least_pause=PauseConfig(True, 5))

    def make(t: float) -> ControlInputs:
        return mixed_step(T0 + t, living=not 50 <= t < 60, bath=not 50 <= t < 60)

    ticks = play(config, make, seconds(400))
    stop = first_stop(ticks)
    for tick in ticks:
        if stop + 20 <= tick.t < stop + PAUSE_S:
            (floor,) = tick.d.mixing
            assert floor.calling is True
            assert floor.claims is True
            assert floor.need is not None
            assert not tick.on

    def delay(t: float) -> ControlInputs:
        return mixed_step(T0 + t, vt_heat=False, vt_delay=True, vt_delay_at=T0, vt_delay_s=300.0)

    waiting = play(replace(MIXED_HOUSE, least_pause=None), delay, seconds(100))
    (claim_in_delay,) = waiting[-1].d.mixing
    (claim_in_pause,) = at(ticks, stop + 100).d.mixing
    assert claim_in_pause.claims == claim_in_delay.claims
    assert claim_in_pause.need == claim_in_delay.need


@PATHS
def test_vts_on_in_a_pause_counts_as_never_applied_so_its_later_off_is_not_held(
    config: ControlConfig,
) -> None:
    """Like the limit: no hold of VT's "off" (I26) follows from VT's "on" inside a pause. The
    pause ends at 350 with VT calling since 70 and "off" again at 351: the boiler turns off at
    once (hold 0) — and with a hold of 120 s it is not kept on for the "call" that only the pause
    kept back."""

    def make(t: float) -> ControlInputs:
        asks = not (50 <= t < 70 or t >= 351)
        return asking(t, calls=asks, flame=at_flame(t), vt_off_hold_s=120.0 if t > 0 else 0.0)

    def at_flame(t: float) -> bool:
        return t < 50 or t >= 350

    ticks = play(config, make, seconds(600))
    assert at(ticks, 350).on
    # The burn of 350..351 was commanded for one second: VT's "off" at 351 is held for its hold
    # as any burn's would be — nothing more, nothing from the pause's span.
    assert not any(tick.wrote_on for tick in ticks if 70 <= tick.t < 350)
    assert not any(tick.on for tick in ticks if 70 <= tick.t < 350)


# --- the time it takes: a long run never heats in a pause ----------------------------------------


@PATHS
def test_over_a_long_random_day_no_run_heats_while_in_a_pause_and_every_pause_is_5_minutes(
    config: ControlConfig,
) -> None:
    """The property of the whole: for a day of calls, stops, draws and faults, at every step either
    the boiler is not asked to heat, or the last stop was 5 minutes or more before — and a burn
    already on is never turned off by the pause."""
    rng = random.Random(42)

    def make(t: float) -> ControlInputs:
        block = int(t) // 90
        chance = random.Random(block + 1000 * rng.randint(0, 0)).random()
        return asking(
            t,
            calls=chance < 0.5,
            dhw=(block % 11) == 4,
            boiler_fault=(block % 29) == 7,
            flame=chance < 0.5,
        )

    ticks = play(config, make, [float(t) for t in range(0, 86_400, 5)])
    last_stop: float | None = None
    previous: Tick | None = None
    for tick in ticks:
        if previous is not None and previous.on and not tick.on:
            last_stop = tick.t
        if previous is not None and not previous.on and tick.on and last_stop is not None:
            assert tick.t - last_stop >= PAUSE_S - 1e-6, (last_stop, tick.t)
        if tick.on and tick.d.pause.status is not PauseStatus.FREE:
            raise AssertionError(f"heating at {tick.t} with the pause {tick.d.pause.status}")
        previous = tick
    assert last_stop is not None
