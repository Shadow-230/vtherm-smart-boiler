"""W64 (``docs/en/development/plans/plan-w64-boiler-pause.md``, "The rule" and "Tests"): "Gives no
heat" in the boiler's own pauses — the burner and the pump both known off for 60 s while control
heats and a room calls — with the pump's signal trusted only once it has been seen running on
after a burn (R5).

Written from the plan's table of names, not from the module: ``PauseSeen(heating, flame, pump,
dhw)``, ``PauseState`` with ``believed``, ``holds`` (R1 but for the rooms) and ``waited`` (it held
for 60 s), ``follow_boiler_pause(state, seen, now)``; ``no_heat(…, pause, pause_waited)``. The
steps are 10 s, as the plugin's. Each test says which rule (R1 to R8) it holds. The plan's numbers
(30 s, 60 s, 120 s) are written out in the tests (``PROOF``, ``LOST``, ``QUIET``), so that a
changed constant of the module is caught, not followed; only the constants' own test reads them.
"""

from __future__ import annotations

import random
from itertools import pairwise
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.boiler_call import (
    NO_HEAT_UNKNOWN,
    NoHeat,
    NoHeatReason,
    no_heat,
)
from custom_components.vtherm_smart_boiler.core.boiler_pause import (
    BELIEF_LOST_S,
    OVERRUN_PROOF_S,
    PAUSE_WAIT_S,
    PauseSeen,
    PauseState,
    follow_boiler_pause,
)
from custom_components.vtherm_smart_boiler.core.controller import ControlMode, Reason
from custom_components.vtherm_smart_boiler.core.guards import DRAW_QUIET_S

T0 = 100_000.0
STEP = 10.0
# The plan's numbers, written out here: a test that follows the module's own constants would
# follow a changed one (the constants' own test is the only one that reads them).
PROOF = 30  # R5: the pump's run-on that earns belief
LOST = 60  # R5: the pump's "off" in a burn for heating that loses it
QUIET = 120  # R5: after hot water
GIVEN = NoHeat(False)
PAUSE = NoHeat(True, NoHeatReason.BOILER_PAUSE)


class Scene:
    """One boiler's signals through time, step by step; ``at(offset, …)`` is one step at ``T0 +
    offset`` with the signals as they were left, changed by the keywords. By default control heats
    with nothing burning and the hot water off."""

    def __init__(self) -> None:
        self.state = PauseState()
        self.last: float | None = None
        self.signals: dict[str, Any] = {
            "heating": True,
            "flame": False,
            "pump": False,
            "dhw": False,
        }

    def at(self, offset: float, **change: Any) -> PauseState:
        self.signals.update(change)
        self.state = follow_boiler_pause(self.state, PauseSeen(**self.signals), T0 + offset)
        self.last = offset
        return self.state

    def until(self, offset: float, **change: Any) -> PauseState:
        """Steps of 10 s after the last one, up to ``offset``; the change counts from the first."""
        assert self.last is not None
        assert offset > self.last
        at = self.last
        first = True
        while at < offset:
            at = min(at + STEP, offset)
            self.at(at, **(change if first else {}))
            first = False
        return self.state


def earned(scene: Scene, start: float = 0.0) -> float:
    """A burn for heating (60 s) and its overrun (40 s): the pump is believed at the end. Returns
    the offset of the next step, at which the burner and the pump may both be off."""
    scene.at(start, heating=True, dhw=False, flame=True, pump=True)
    scene.until(start + 60)
    scene.at(start + 70, flame=False, pump=True)
    scene.until(start + 70 + PROOF + 10)
    assert scene.state.believed
    return start + 70 + PROOF + 20


def waiting(scene: Scene, start: float = 0.0) -> float:
    """Belief earned, then both off from the returned offset (its step taken)."""
    wait = earned(scene, start)
    scene.at(wait, flame=False, pump=False)
    return wait


# --- the constants of the plan's table -----------------------------------------------------------


def test_the_constants_are_the_plans() -> None:
    """R2, R5: the wait 60 s, the overrun's proof 30 s, belief lost after 60 s."""
    assert (PAUSE_WAIT_S, OVERRUN_PROOF_S, BELIEF_LOST_S) == (60, 30, 60)


def test_a_fresh_state_trusts_nothing() -> None:
    """R5: belief is in memory only, cleared with control: a new state has none, and nothing
    holds or has waited."""
    state = PauseState()
    assert (state.believed, state.holds, state.waited) == (False, False, False)
    first = follow_boiler_pause(
        state, PauseSeen(heating=True, flame=False, pump=False, dhw=False), T0
    )
    assert (first.believed, first.holds, first.waited) == (False, False, False)


# --- positive ---------------------------------------------------------------------------------


@pytest.mark.parametrize("heating_in_overrun", [True, False], ids=["in_heating", "after_vts_stop"])
def test_the_pump_is_believed_after_30_s_of_overrun(heating_in_overrun: bool) -> None:
    """R5: after a burn for heating, the pump read on for 30 s with the flame known off earns
    belief — also where VT's stop ended the burn (control no longer heats in the overrun)."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True, heating=heating_in_overrun)
    assert not scene.state.believed
    assert not scene.at(70 + 29).believed
    assert scene.at(70 + PROOF).believed


def test_both_off_for_a_minute_is_a_pause_and_59_s_is_not() -> None:
    """R1, R2: the pump believed, control heating, hot water off, the flame and the pump off:
    ``holds`` at once, ``waited`` at 60 s and not at 59."""
    scene = Scene()
    wait = waiting(scene)
    assert (scene.state.holds, scene.state.waited) == (True, False)
    assert scene.at(wait + 50).waited is False
    assert scene.at(wait + 59).waited is False
    after = scene.at(wait + 60)
    assert (after.holds, after.waited) == (True, True)
    assert scene.at(wait + 600).waited is True


@pytest.mark.parametrize("seen", ["flame", "pump"])
def test_the_pause_ends_at_the_step_that_sees_the_flame_or_the_pump(seen: str) -> None:
    """R4: at the step that sees either on, nothing holds and nothing has waited."""
    scene = Scene()
    wait = waiting(scene)
    assert scene.at(wait + 60).waited is True
    ended = scene.at(wait + 70, **{seen: True})
    assert (ended.holds, ended.waited) == (False, False)


def test_a_second_pause_in_the_same_call_waits_its_own_minute() -> None:
    """R2: a burn between two pauses; the second counts 60 s from its own start. The pump stays
    believed through the burn (it was seen running; it runs in this one too)."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + 120)
    assert scene.state.waited is True
    scene.at(wait + 130, flame=True, pump=True)
    scene.until(wait + 190)
    scene.at(wait + 200, flame=False, pump=True)  # its overrun
    scene.until(wait + 240)
    assert scene.state.believed
    assert scene.at(wait + 250, pump=False).holds is True
    assert scene.state.waited is False
    assert scene.at(wait + 250 + 59).waited is False
    assert scene.at(wait + 250 + 60).waited is True


def test_a_call_that_begins_in_the_boilers_wait_counts_its_minute_from_its_start() -> None:
    """R2: the count starts at the heating command's start — a boiler already waiting, no burn in
    this call: on after 60 s, not at once. Belief earned before survives the time between."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + 60, heating=False)  # no command: nothing counts
    assert (scene.state.holds, scene.state.waited) == (False, False)
    assert scene.state.believed
    start = wait + 1000
    scene.at(start, heating=True)
    assert (scene.state.holds, scene.state.waited) == (True, False)
    assert scene.at(start + 59).waited is False
    assert scene.at(start + 60).waited is True


def test_the_count_starts_anew_after_hot_water() -> None:
    """R2: after a draw, both off at once: the pause holds at once (R3 joins a gap to it) but its
    60 s count from the draw's end."""
    scene = Scene()
    wait = waiting(scene)
    scene.at(wait + 100, dhw=True, flame=True, pump=True)
    scene.until(wait + 220)
    assert (scene.state.holds, scene.state.waited) == (False, False)
    ended = scene.at(wait + 230, dhw=False, flame=False, pump=False)
    assert (ended.holds, ended.waited) == (True, False)
    assert scene.at(wait + 230 + 59).waited is False
    assert scene.at(wait + 230 + 60).waited is True


def test_the_pump_still_running_after_hot_water_waits_for_its_stop() -> None:
    """R2, the plan's table: after the draw the pump still runs: no pause; the 60 s count from its
    stop."""
    scene = Scene()
    wait = waiting(scene)
    scene.at(wait + 100, dhw=True, flame=True, pump=True)
    scene.until(wait + 220)
    scene.at(wait + 230, dhw=False, flame=False, pump=True)
    scene.until(wait + 290)
    assert (scene.state.holds, scene.state.waited) == (False, False)
    stop = wait + 300
    assert scene.at(stop, pump=False).holds is True
    assert scene.at(stop + 59).waited is False
    assert scene.at(stop + 60).waited is True


def test_a_boiler_that_never_lights_stays_in_the_pause_for_as_long_as_it_waits() -> None:
    """R1, R4: nothing ends the pause but the flame or the pump; 40 minutes on, ``waited`` the
    whole time after the first minute."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + 60)
    for at in range(70, 2400, 10):
        state = scene.at(wait + at)
        assert (state.holds, state.waited) == (True, True), at


def test_belief_survives_a_call_that_ends_and_hot_water() -> None:
    """R5: it is kept in memory: control not heating, or a draw, does not lose it."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + 600, heating=False)
    assert scene.state.believed
    scene.until(wait + 800, dhw=True, flame=True, pump=True)
    assert scene.state.believed


# --- negative: the flame and the pump, wrong inputs (R1, R4) ----------------------------------


WRONG = {
    "flame_on": {"flame": True},
    "flame_not_mapped_or_unavailable": {"flame": None},
    "pump_on": {"pump": True},
    "pump_not_mapped_or_unavailable": {"pump": None},
}


@pytest.mark.parametrize("change", list(WRONG.values()), ids=list(WRONG))
def test_a_flame_or_pump_that_is_on_or_not_known_is_never_a_pause(change: dict[str, Any]) -> None:
    """R1, R4: not known is not "off": a pause is never held, never waited, also after one that
    had waited — the sensor on before changes nothing."""
    scene = Scene()
    wait = waiting(scene)
    assert scene.at(wait + 60).waited is True
    for at in range(70, 700, 10):
        state = scene.at(wait + at, **change)
        assert (state.holds, state.waited) == (False, False), at
    # And from the start: the wait never counts while the wrong reading stands.
    fresh = Scene()
    wait = waiting(fresh)
    fresh.until(wait + 20, **change)
    for at in range(30, 400, 10):
        assert fresh.at(wait + at).waited is False, at


def test_a_pump_that_is_not_believed_is_never_a_pause() -> None:
    """R5: both signals read off for hours, but no overrun was ever seen: no pause."""
    scene = Scene()
    scene.at(0, flame=False, pump=False)
    for at in range(10, 6 * 3600, 10):
        state = scene.at(at)
        assert (state.believed, state.holds, state.waited) == (False, False, False)


def test_heating_not_commanded_is_never_a_pause() -> None:
    """R1: control does not heat (idle, off, handed back, a fault …): nothing holds, whatever the
    boiler does."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + 400, heating=False)
    assert (scene.state.holds, scene.state.waited) == (False, False)


# --- negative: belief, the wrong signals of R5 ------------------------------------------------


def burn_cycles(
    scene: Scene, pump_of: Any, cycles: int, burn_s: int = 120, rest_s: int = 600
) -> None:
    """``cycles`` of a burn for heating and a rest, the pump as ``pump_of(offset_in_cycle,
    burning)`` says; every step must leave nothing believed, held or waited."""
    base = scene.last + STEP if scene.last is not None else 0.0
    for cycle in range(cycles):
        start = base + cycle * (burn_s + rest_s)
        for at in range(0, burn_s + rest_s, 10):
            burning = at < burn_s
            state = scene.at(start + at, flame=burning, pump=pump_of(at, burning))
            assert (state.believed, state.holds, state.waited) == (False, False, False), (
                cycle,
                at,
            )


@pytest.mark.parametrize("lag", [0, 10, 20], ids=["no_lag", "10_s", "20_s"])
def test_a_signal_that_follows_the_flame_earns_no_belief(lag: int) -> None:
    """R5: EMS-ESP's ``heatingactive`` picked as the pump, or a plug's threshold set between "the
    pump alone" and "burning": on exactly while the flame burns, off within 30 s of it. No
    belief, no pause, however long it goes on."""
    burn_cycles(Scene(), lambda at, burning: burning or at < 120 + lag, cycles=30)


def test_a_tanks_pump_earns_no_belief() -> None:
    """R5: a pump that runs in hot-water draws and for 5 minutes after them, and not in heating:
    the burn it follows is for hot water, so its run-on is no overrun of a burn for heating."""
    scene = Scene()
    for cycle in range(40):
        base = cycle * 2000.0
        for at in range(0, 600, 10):  # a burn for heating, the tank's pump standing
            state = scene.at(base + at, flame=at < 300, pump=False, dhw=False)
            assert not state.believed
        draw = base + 600
        for at in range(0, 120, 10):  # the draw: the burner and the pump
            scene.at(draw + at, flame=True, pump=True, dhw=True)
        for at in range(120, 420, 10):  # the draw over; the pump on for 5 minutes more
            state = scene.at(draw + at, flame=False, pump=True, dhw=False)
            assert (state.believed, state.holds, state.waited) == (False, False, False), at
        for at in range(420, 1400, 10):
            state = scene.at(draw + at, flame=False, pump=False, dhw=False)
            assert (state.believed, state.holds, state.waited) == (False, False, False), at


def test_a_signal_stuck_off_for_a_day_leaves_the_sensor_as_today() -> None:
    """R5: stuck "off": no overrun is ever seen, nothing is believed, nothing is a pause."""
    burn_cycles(Scene(), lambda at, burning: False, cycles=100)


def test_a_signal_stuck_on_is_never_a_pause() -> None:
    """R1: a pump that reads on for ever: belief may come, a pause never does."""
    scene = Scene()
    for cycle in range(20):
        for at in range(0, 700, 10):
            state = scene.at(cycle * 700 + at, flame=at < 120, pump=True)
            assert (state.holds, state.waited) == (False, False)


@pytest.mark.parametrize("length", [10, 20, 29])
def test_less_than_30_s_of_overrun_is_not_belief(length: int) -> None:
    """R5: on for 29 s after a burn, then off: not believed, and the wait after it no pause."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    state = scene.at(70 + length)
    assert not state.believed
    scene.at(70 + length + 1, pump=False)
    scene.until(70 + length + 301)
    assert (scene.state.believed, scene.state.holds, scene.state.waited) == (False, False, False)


def test_an_overrun_with_a_gap_is_not_belief() -> None:
    """R5: 30 s of overrun with the reading unknown for a step in it is not 30 s without a break:
    not believed at the 30 s mark."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    scene.at(80)
    scene.at(90, pump=None)
    assert not scene.at(70 + PROOF, pump=True).believed


def test_a_pump_off_for_a_step_in_the_overrun_is_not_belief() -> None:
    """R5: the same with the pump reading off for a step."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    scene.at(80, pump=False)
    scene.at(90, pump=True)
    scene.at(100)
    assert not scene.state.believed


def test_an_overrun_with_the_flame_unknown_in_it_is_not_belief() -> None:
    """R5: "with the flame known off": the flame unknown for a step breaks the count."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    scene.at(80, flame=None)
    scene.at(90, flame=False)
    scene.at(100)
    assert not scene.state.believed


@pytest.mark.parametrize("where", ["burn", "overrun"])
def test_hot_water_not_known_in_the_burn_or_the_overrun_gives_no_belief(where: str) -> None:
    """R5: a burn for heating has hot water known off through it and since: unknown at any moment
    of the burn or of the overrun, no belief from this one."""
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    if where == "burn":
        scene.at(30, dhw=None)
        scene.at(40, dhw=False)
        scene.until(60)
        scene.at(70, flame=False, pump=True)
        scene.until(70 + 100)
    else:
        scene.until(60)
        scene.at(70, flame=False, pump=True)
        scene.at(80, dhw=None)
        scene.at(90, dhw=False)
        scene.until(70 + PROOF)
    assert not scene.state.believed
    scene.until(70 + 400, flame=False, pump=False)
    assert (scene.state.holds, scene.state.waited) == (False, False)


# --- belief lost (R5) -------------------------------------------------------------------------


def test_belief_is_lost_when_the_pump_reads_off_for_60_s_in_a_burn_for_heating() -> None:
    """R5: off for 60 s while the flame burns for heating: lost — and no pause until it is earned
    again by a new overrun; for 59 s: kept."""
    scene = Scene()
    wait = waiting(scene)
    start = wait + 100
    scene.at(start, flame=True, pump=False)
    scene.until(start + 50)
    assert scene.at(start + 59).believed is True
    assert scene.at(start + LOST).believed is False
    scene.at(start + 70, flame=False, pump=False)
    scene.until(start + 300)
    assert (scene.state.holds, scene.state.waited) == (False, False)
    # Earned again: a burn, its overrun, and the pause is counted again.
    again = start + 400
    scene.at(again, flame=True, pump=True)
    scene.until(again + 60)
    scene.at(again + 70, flame=False, pump=True)
    scene.until(again + 70 + PROOF)
    assert scene.state.believed
    assert scene.at(again + 120, pump=False).holds is True


def test_off_for_less_than_60_s_then_on_keeps_belief() -> None:
    """R5: a pump off for 55 s of a burn and back on: the count starts again, nothing is lost."""
    scene = Scene()
    waiting(scene)
    start = 400.0
    scene.at(start, flame=True, pump=False)
    scene.until(start + 50)
    assert scene.at(start + 55, pump=True).believed is True
    scene.until(start + 400)
    assert scene.state.believed is True


def test_the_pump_off_in_a_draw_and_after_it_loses_no_belief() -> None:
    """R5: during hot water and for 120 s after it (``DRAW_QUIET_S``) nothing is judged for belief,
    either way: the pump off for minutes in a draw keeps it, so do 100 s after it."""
    scene = Scene()
    wait = waiting(scene)
    start = wait + 100
    scene.at(start, flame=True, pump=False, dhw=True)
    scene.until(start + 300)
    assert scene.state.believed is True
    end = start + 310
    scene.at(end, dhw=False)  # the draw is over, the burner still burns, the pump off
    scene.until(end + DRAW_QUIET_S - 20)
    assert scene.state.believed is True


def test_no_belief_is_earned_in_a_draw_or_in_the_quiet_after_it() -> None:
    """R5: "either way": the pump on after a draw's burn, inside the 120 s, is no overrun of a
    burn for heating."""
    scene = Scene()
    scene.at(0, flame=True, pump=True, dhw=True)
    scene.until(100)
    scene.at(110, dhw=False, flame=False, pump=True)
    scene.until(110 + DRAW_QUIET_S)
    scene.until(110 + DRAW_QUIET_S + 100)
    assert not scene.state.believed


# --- hot water, rooms and blinks (R1, R2, R4) -------------------------------------------------


@pytest.mark.parametrize("dhw", [True, None], ids=["running", "not_known"])
def test_hot_water_running_or_not_known_is_never_a_pause(dhw: bool | None) -> None:
    """R1: hot water must be known off — a draw, or no word of it, even after a pause waited."""
    scene = Scene()
    wait = waiting(scene)
    assert scene.at(wait + 60).waited is True
    for at in range(70, 400, 10):
        state = scene.at(wait + at, dhw=dhw)
        assert (state.holds, state.waited) == (False, False), at


@pytest.mark.parametrize(
    "lost",
    [{"flame": None}, {"pump": None}, {"dhw": None}],
    ids=["flame", "pump", "hot_water"],
)
def test_a_signal_lost_in_the_middle_of_a_pause_ends_it_and_the_minute_begins_anew(
    lost: dict[str, Any],
) -> None:
    """R4: off at that step, then the 60 s anew once it is back: a dropout cuts the gap in two."""
    scene = Scene()
    wait = waiting(scene)
    assert scene.at(wait + 60).waited is True
    gone = scene.at(wait + 70, **lost)
    assert (gone.holds, gone.waited) == (False, False)
    restored = {key: (False if value is None else value) for key, value in lost.items()}
    back = wait + 80
    assert scene.at(back, **restored).holds is True
    assert scene.state.waited is False
    assert scene.at(back + 59).waited is False
    assert scene.at(back + 60).waited is True


BLINKS = {
    "flame_on": {"flame": True},
    "pump_on": {"pump": True},
    "flame_unknown": {"flame": None},
    "pump_unknown": {"pump": None},
    "hot_water_unknown": {"dhw": None},
    "hot_water_on": {"dhw": True},
}


@pytest.mark.parametrize("blink", list(BLINKS.values()), ids=list(BLINKS))
@pytest.mark.parametrize("when", [40, 100], ids=["in_the_wait", "in_a_pause"])
def test_a_blink_of_one_step_begins_the_minute_anew(blink: dict[str, Any], when: int) -> None:
    """R2, R4: either signal on, or not known, for one step in the wait or in a pause: off at that
    step, then 60 s from the first step both are off again."""
    scene = Scene()
    wait = waiting(scene)
    scene.until(wait + when - 10)
    assert scene.at(wait + when, **blink).waited is False
    assert scene.state.holds is False
    back = dict.fromkeys(blink, False)
    assert scene.at(wait + when + 10, **back).waited is False
    assert scene.at(wait + when + 10 + 59).waited is False
    assert scene.at(wait + when + 10 + 60).waited is True


def test_both_off_for_50_s_is_never_a_pause_when_the_sensor_was_off_before() -> None:
    """R2: 50 s off together, a blink, 50 s again, and so on: never ``waited``."""
    scene = Scene()
    wait = waiting(scene)
    at = wait
    for _ in range(12):
        for step in range(0, 51, 10):
            assert scene.at(at + step).waited is False
        scene.at(at + 60, flame=True)
        scene.at(at + 70, flame=False)
        at += 70


# --- mixed-up input (R1, R5) -----------------------------------------------------------------


def test_the_pump_on_with_the_flame_off_and_the_reverse_for_hours_is_never_a_pause() -> None:
    """R1: contradictory readings kept for hours — the pump on, the burner off; the burner on, the
    pump off — never hold a pause."""
    for flame, pump in ((False, True), (True, False)):
        scene = Scene()
        for at in range(0, 5 * 3600, 10):
            state = scene.at(at, flame=flame, pump=pump)
            assert (state.holds, state.waited) == (False, False)


def test_the_flames_and_the_pumps_entities_swapped_never_hold_a_pause() -> None:
    """R5: the user picked each one's entity for the other: over a real boiler's cycles — burn
    with the pump, overrun, rest — the swapped readings never earn belief, and while either is on
    nothing is a pause."""
    scene = Scene()
    for cycle in range(40):
        base = cycle * 900
        for at in range(0, 900, 10):
            flame_real = at < 120
            pump_real = at < 180  # the burn, then 60 s of overrun
            state = scene.at(base + at, flame=pump_real, pump=flame_real)
            assert (state.believed, state.holds, state.waited) == (False, False, False)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_a_pump_that_never_runs_while_the_flame_is_off_is_never_believed(seed: int) -> None:
    """R5, as a property: with the pump on only while the flame burns — whatever the order, the
    blinks, the draws — no belief and no pause ever."""
    rng = random.Random(seed)
    scene = Scene()
    for at in range(0, 4000 * 10, 10):
        flame = rng.choice([True, False, False, None])
        pump = False if flame in (False, None) else rng.choice([True, False])
        state = scene.at(
            at, flame=flame, pump=pump, dhw=rng.choice([False, False, False, True, None]),
            heating=rng.random() < 0.8,
        )  # fmt: skip
        assert (state.believed, state.holds, state.waited) == (False, False, False)


def a_boilers_run(rng: random.Random, steps: int) -> list[dict[str, Any]]:
    """Bursts, overruns and waits of random lengths, some burns for hot water, with glitches
    (a reading wrong or not known for a step) and spells of no heating command."""
    run: list[dict[str, Any]] = []
    while len(run) < steps:
        draw = rng.random() < 0.25
        burn = rng.choice([30, 60, 120, 300]) // 10
        overrun = rng.choice([0, 20, 30, 40, 120]) // 10
        wait = rng.choice([30, 60, 90, 600, 1200]) // 10
        run += [{"flame": True, "pump": True, "dhw": draw} for _ in range(burn)]
        run += [{"flame": False, "pump": True, "dhw": False} for _ in range(overrun)]
        run += [{"flame": False, "pump": False, "dhw": False} for _ in range(wait)]
    run = run[:steps]
    heating = True
    for step in run:
        if rng.random() < 0.01:
            heating = not heating
        step["heating"] = heating
        if rng.random() < 0.02:
            step[rng.choice(["flame", "pump", "dhw"])] = rng.choice([None, True, False])
    return run


@pytest.mark.parametrize("seed", [11, 12, 13, 14])
def test_the_pause_is_held_exactly_by_the_rule_whatever_the_order(seed: int) -> None:
    """R1, R2, R4, as a property: over random runs, ``holds`` implies control heats, the flame
    and the pump off and hot water off at that step, and ``waited`` means it held at every step
    of the last 60 s — and held for 60 s means ``waited``. This test does NOT prove that belief
    is right: ``state.believed`` is read from the state itself, so a wrongly earned belief would
    pass here. The belief is checked against an independent reading of the inputs in
    ``test_belief_follows_an_independent_reading_of_the_inputs``."""
    rng = random.Random(seed)
    scene = Scene()
    held: list[bool] = []
    for index, step in enumerate(a_boilers_run(rng, 6000)):
        scene.signals.update(step)
        state = scene.at(index * 10)
        signals = scene.signals
        rule = (
            signals["heating"] is True
            and signals["flame"] is False
            and signals["pump"] is False
            and signals["dhw"] is False
        )
        if state.holds:
            assert rule, index
        held.append(state.holds)
        assert state.waited is (len(held) >= 7 and all(held[-7:])), index
    assert any(held), "the run never held a pause: the property was not exercised"


# --- belief after hot water (R5): 120 s, and until the pump was seen off ------------------------


def a_draw(scene: Scene, start: float = 0.0, end: float = 300.0, **signals: Any) -> None:
    """A hot-water draw with priority: the burner and the pump on, hot water on, from ``start``
    to ``end``; hot water is off again, with the burner out, at ``end + 10`` (the tank's pump
    stays as ``signals`` say)."""
    scene.at(start, heating=True, flame=True, pump=True, dhw=True)
    scene.until(end)
    scene.at(end + 10, flame=False, dhw=False, **signals)


def never_believed(scene: Scene, until: float, **change: Any) -> None:
    """Steps of 10 s to ``until``, each of which must leave the pump unbelieved and no pause."""
    assert scene.last is not None
    first = True
    while scene.last < until:
        scene.at(scene.last + STEP, **(change if first else {}))
        first = False
        state = scene.state
        assert (state.believed, state.holds, state.waited) == (False, False, False), scene.last


def a_heating_burn(scene: Scene, start: float, burn: float, overrun: float) -> float:
    """A burn for heating of ``burn`` s with the pump on, then ``overrun`` s of the pump on with
    the burner out. Returns the offset of the last step."""
    scene.at(start, heating=True, dhw=False, flame=True, pump=True)
    scene.until(start + burn)
    scene.at(start + burn + STEP, flame=False, pump=True)
    scene.until(start + burn + overrun)
    return start + burn + overrun


def test_a_tank_pump_running_on_through_a_short_heating_burn_is_never_believed() -> None:
    """R5: the draw ends at 600; a heating burn follows at 620 to 750 and the tank's pump runs on
    to 900, long after 120 s: the pump has not been seen off since the draw, so nothing is
    judged — never believed, no pause told."""
    scene = Scene()
    a_draw(scene, 0, 590, pump=True)  # the draw's last step is 590; the pump runs on
    scene.at(620, flame=True)
    never_believed(scene, 750)
    scene.at(760, flame=False)
    never_believed(scene, 900)
    # The tank's pump stops at last: both off, but not believed: no pause.
    never_believed(scene, 1200, pump=False)


def test_a_heating_burn_within_120_s_of_a_draw_with_the_pump_on_gives_no_belief() -> None:
    """R5: a heating burn that begins and ends within 120 s of the draw, the pump on throughout:
    nothing is judged, no belief — nor later while the pump runs on."""
    scene = Scene()
    a_draw(scene, 0, 590, pump=True)
    scene.at(610, flame=True)
    never_believed(scene, 650)
    scene.at(660, flame=False)
    never_believed(scene, 900)
    never_believed(scene, 1100, pump=False)


def test_a_pump_off_for_60_s_in_a_burn_within_120_s_of_a_draw_keeps_the_belief() -> None:
    """R5: during hot water and 120 s after it nothing is judged, either way: belief earned
    before is kept through a pump that reads off for 70 s in a heating burn in that time."""
    scene = Scene()
    base = int(waiting(scene)) + 20
    scene.at(base, flame=True, pump=True, dhw=True)
    scene.until(base + 30)
    scene.at(base + 40, flame=False, pump=True, dhw=False)  # the draw's last step is base + 30
    scene.at(base + 50, flame=True)  # a heating burn
    scene.at(base + 60, pump=False)  # off for 70 s: more than 60 s
    for at in range(base + 70, base + 140, 10):
        assert scene.at(at).believed, at
    assert scene.at(base + 140).believed  # still within 120 s of the draw's last step (+ 30)


def test_a_pump_off_for_60_s_in_a_burn_after_the_quiet_loses_the_belief() -> None:
    """R5, the other side: once 120 s are over and the pump has been seen off since the draw, 60
    s of off in a heating burn lose it."""
    scene = Scene()
    base = int(waiting(scene)) + 20
    scene.at(base, flame=True, pump=True, dhw=True)
    scene.until(base + 30)
    scene.at(base + 40, flame=False, pump=False, dhw=False)
    scene.until(base + 40 + 200)  # the quiet is over, the pump has read off
    assert scene.state.believed
    scene.at(base + 250, flame=True, pump=False)
    scene.until(base + 250 + 50)
    assert scene.state.believed
    assert not scene.at(base + 250 + 60).believed


def test_an_off_read_during_the_draw_and_not_known_do_not_end_the_quiet() -> None:
    """R5: only a pump that reads off after the draw ends the quiet. Off during the draw, or not
    known after it, do not: the tank's pump runs on, a heating burn and its overrun follow long
    after 120 s — no belief."""
    scene = Scene()
    scene.at(0, heating=True, flame=True, pump=True, dhw=True)
    scene.until(300)
    scene.at(310, pump=False)  # off during the draw
    scene.until(380)
    scene.at(390, pump=None)  # not known during the draw
    scene.until(400)
    scene.at(410, flame=False, dhw=False)  # the draw is over; the pump is not known
    scene.until(600)
    scene.at(610, pump=True)  # the tank's pump runs on
    scene.until(700)
    scene.at(710, flame=True)  # a heating burn, long after 120 s
    scene.until(770)
    scene.at(780, flame=False)
    never_believed(scene, 1000)
    never_believed(scene, 1300, pump=None)


def test_after_the_pump_has_been_seen_off_the_next_overrun_earns_the_belief() -> None:
    """R5: where the pump was read off after the draw (and 120 s are over), the next heating
    burn's overrun of 30 s earns the belief again."""
    scene = Scene()
    a_draw(scene, 0, 590, pump=True)
    never_believed(scene, 750)
    never_believed(scene, 900, pump=False)  # the pump read off at last: nothing believed yet
    scene.at(1000, flame=True, pump=True)
    scene.until(1060)
    scene.at(1070, flame=False)
    assert not scene.at(1070 + 20).believed
    assert scene.at(1070 + PROOF).believed


def test_belief_earned_before_the_draw_stays_through_it() -> None:
    """R5: a draw, the tank's pump running on, then standing: the belief earned before is kept
    all through, and the pause holds at once when both are off (hot water known off)."""
    scene = Scene()
    base = int(waiting(scene)) + 20
    a_draw(scene, base, base + 100, pump=True)
    for at in range(base + 120, base + 400, 10):
        assert scene.at(at).believed, at
    after = scene.at(base + 400, pump=False)
    assert after.believed
    assert after.holds is True
    assert after.waited is False


# --- belief: a burn control does not heat in, gaps in the overrun, a pump of its own (R5) ------


@pytest.mark.parametrize(
    "overrun_heating", [False, True], ids=["control_off", "vt_stop_only_after"]
)
def test_a_burn_control_does_not_heat_in_gives_no_belief_from_its_overrun(
    overrun_heating: bool,
) -> None:
    """R5: a burn for heating is one control heated in. Control not heating throughout — or not
    in the burn, only in the overrun — then a long overrun: no belief."""
    scene = Scene()
    scene.at(0, heating=False, flame=True, pump=True, dhw=False)
    scene.until(60)
    scene.at(70, flame=False, pump=True, heating=overrun_heating)
    never_believed(scene, 70 + 200)
    never_believed(scene, 70 + 700, pump=False)


@pytest.mark.parametrize(
    "gap",
    [{"pump": False}, {"pump": None}, {"flame": None}],
    ids=["pump_off", "pump_unknown", "flame_unknown"],
)
@pytest.mark.parametrize("before", [10, 20])
def test_a_pump_on_again_for_a_minute_after_a_gap_in_the_overrun_is_no_belief(
    gap: dict[str, Any], before: int
) -> None:
    """R5: the 30 s are without a break. A gap after ``before`` s of overrun, then the pump on
    for 2 minutes and more: the count does not begin anew after a gap — no belief."""
    scene = Scene()
    scene.at(0, heating=True, flame=True, pump=True, dhw=False)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    scene.until(70 + before)
    scene.at(70 + before + 10, **gap)
    back = dict.fromkeys(gap, "flame" not in gap)
    scene.at(70 + before + 20, **back)
    for at in range(70 + before + 30, 70 + before + 20 + 130, 10):
        assert not scene.at(at).believed, at
    never_believed(scene, 70 + before + 20 + 400, pump=False)


def test_a_pump_that_starts_by_itself_minutes_after_a_burn_is_no_belief() -> None:
    """R5: no overrun after the burn (the pump went off with the flame); minutes later the pump
    reads on for 200 s with the flame off — a circuit's pump, a plug's noise: no belief."""
    scene = Scene()
    scene.at(0, heating=True, flame=True, pump=True, dhw=False)
    scene.until(60)
    scene.at(70, flame=False, pump=False)
    scene.until(400)
    never_believed(scene, 420, pump=True)
    never_believed(scene, 700)
    never_believed(scene, 900, pump=False)


# --- belief against an independent reading of the inputs (R5) -----------------------------------


def a_run_of_cycles(rng: random.Random, cycles: int) -> list[dict[str, Any]]:
    """Cycles of a burn (for heating or for hot water), the pump's run-on, and a wait, of random
    lengths — with no gaps in the readings. In a burn for heating the pump sometimes reads off
    for 80 s. Each step is one of 10 s."""
    run: list[dict[str, Any]] = []
    for _ in range(cycles):
        draw = rng.random() < 0.3
        heating = draw or rng.random() < 0.85  # control heats in the burn (for heating or not)
        burn = rng.choice([3, 6, 12, 30])
        over = rng.choice([0, 2, 3, 4, 5, 12, 30])
        wait = rng.choice([1, 2, 6, 9, 12, 60, 120])
        if draw and rng.random() < 0.5:
            wait = 0  # a tank's pump that runs on into the next burn: never seen off
        off_in_burn = not draw and burn >= 12 and rng.random() < 0.4
        run += [
            {
                "heating": heating,
                "flame": True,
                "pump": not (off_in_burn and 2 <= step < 10),
                "dhw": draw,
            }
            for step in range(burn)
        ]
        heating_in_over = rng.random() < 0.7
        run += [
            {"heating": heating_in_over, "flame": False, "pump": True, "dhw": False}
            for _ in range(over)
        ]
        heating_in_wait = rng.random() < 0.8
        run += [
            {"heating": heating_in_wait, "flame": False, "pump": False, "dhw": False}
            for _ in range(wait)
        ]
    return run


def belief_by_reading(
    run: list[dict[str, Any]], *, inclusive: bool, off_since: bool = True
) -> list[bool]:
    """The pump's belief after each step, read from the inputs alone — by the plan's R5 in its
    own words, with no state kept the way the module keeps it. ``inclusive``: whether a step at
    exactly 120 s after the draw still counts as in its quiet. ``off_since``: whether the quiet
    lasts until the pump has read off since the draw (False: the 120 s alone, as before)."""
    believed = False
    out: list[bool] = []
    last_draw: float | None = None
    seen_off_since = False
    heated_this_burn = False
    in_burn = False
    overrun_from: float | None = None
    overrun_alive = False
    off_from: float | None = None
    for index, step in enumerate(run):
        now = index * STEP
        if step["dhw"]:
            last_draw, seen_off_since = now, False
        elif not step["pump"] and last_draw is not None:
            seen_off_since = True
        quiet = last_draw is not None and (
            (now - last_draw <= QUIET if inclusive else now - last_draw < QUIET)
            or (off_since and not seen_off_since)
        )
        if step["flame"]:
            if not in_burn:
                heated_this_burn = step["heating"] and not step["dhw"]
            else:
                heated_this_burn = heated_this_burn and not step["dhw"]
            in_burn = True
            overrun_from, overrun_alive = None, heated_this_burn
            if heated_this_burn and not step["pump"] and not quiet:
                off_from = now if off_from is None else off_from
                if now - off_from >= LOST:
                    believed = False
            else:
                off_from = None
        else:
            in_burn = False
            off_from = None
            if overrun_alive and step["pump"] and not quiet:
                overrun_from = now if overrun_from is None else overrun_from
                if now - overrun_from >= PROOF:
                    believed = True
            else:
                overrun_alive, overrun_from = False, None
        out.append(believed)
    return out


@pytest.mark.parametrize("seed", [21, 22, 23, 24, 25, 26])
def test_belief_follows_an_independent_reading_of_the_inputs(seed: int) -> None:
    """R5, as a property with an oracle that does not look at the module's state: over random
    runs of burns for heating and for hot water, run-ons and waits, the module's belief equals
    what the plan's words give from the inputs alone — earned by 30 s of run-on after a burn for
    heating, lost by 60 s of off in one, and during a draw, the 120 s after it and until the pump
    was read off since, nothing judged. A step exactly 120 s after the draw may go either way
    (the plan does not say whether 120 s itself counts); the others may not."""
    rng = random.Random(seed)
    run = a_run_of_cycles(rng, 60)
    strict = belief_by_reading(run, inclusive=False)
    inclusive = belief_by_reading(run, inclusive=True)
    scene = Scene()
    for index, step in enumerate(run):
        scene.signals.update(step)
        state = scene.at(index * STEP)
        assert state.believed in {strict[index], inclusive[index]}, index
        off = not step["flame"] and not step["pump"] and not step["dhw"]
        assert state.holds is (state.believed and step["heating"] and off), index
    assert any(strict), "the run never earned belief: the oracle was not exercised"
    assert any(a and not b for a, b in pairwise(strict)), "belief was never lost"
    assert not all(strict[len(strict) // 2 :]), "belief once earned never left"


def test_the_random_runs_exercise_the_pump_seen_off_since_the_draw() -> None:
    """The oracle's runs are no empty exercise: over the seeds, the rule "until the pump has
    read off since the draw" changes the belief somewhere — a module with the 120 s alone would
    differ from the oracle."""
    differs = 0
    for seed in (21, 22, 23, 24, 25, 26):
        run = a_run_of_cycles(random.Random(seed), 60)
        with_rule = belief_by_reading(run, inclusive=False)
        without = belief_by_reading(run, inclusive=False, off_since=False)
        differs += sum(a != b for a, b in zip(with_rule, without, strict=True))
    assert differs > 0


# --- the clock set back (R2, R5) --------------------------------------------------------------


def test_the_clock_set_back_in_the_wait_counts_from_that_step() -> None:
    """The clock: a start later than now counts from now — no error, the minute anew."""
    scene = Scene()
    wait = waiting(scene)
    scene.at(wait + 30)
    back = wait - 5000
    assert scene.at(back).waited is False
    assert scene.state.holds is True
    assert scene.at(back + 59).waited is False
    assert scene.at(back + 60).waited is True


def test_the_clock_set_back_in_a_pause_counts_from_that_step() -> None:
    scene = Scene()
    wait = waiting(scene)
    assert scene.at(wait + 300).waited is True
    back = wait - 4000
    assert scene.at(back).waited is False
    assert scene.state.holds is True
    assert scene.at(back + 60).waited is True


def test_the_clock_set_back_in_the_overrun_counts_the_overrun_from_that_step() -> None:
    scene = Scene()
    scene.at(0, flame=True, pump=True)
    scene.until(60)
    scene.at(70, flame=False, pump=True)
    scene.at(90)
    back = -3000.0
    assert scene.at(back).believed is False
    assert scene.at(back + 29).believed is False
    assert scene.at(back + PROOF).believed is True


def test_the_clock_set_back_after_a_draw_does_not_hold_the_draw_for_ever() -> None:
    """A draw seen later than now counts as now (as the count of ``heat_sign`` does): after the
    clock is set back, the quiet after it ends and belief is earned, with no error."""
    scene = Scene()
    scene.at(5000, dhw=True, flame=True, pump=True)
    scene.at(1000, dhw=False, flame=False, pump=False)
    scene.until(1000 + 150)
    scene.at(1000 + 200, flame=True, pump=True)
    scene.until(1000 + 260)
    scene.at(1000 + 270, flame=False, pump=True)
    scene.until(1000 + 270 + PROOF)
    assert scene.state.believed is True


# --- R5 once more: belief is memory only ------------------------------------------------------


def test_belief_is_never_taken_from_a_state_that_was_not_followed() -> None:
    """R5: only what the steps saw earns it — two states are independent (a unit that is stopped
    and started again begins with a new one)."""
    one, two = Scene(), Scene()
    waiting(one)
    assert one.state.believed
    assert two.at(0).believed is False


# --- the rule and ``no_heat`` together: what the sensor says (R3, R4, R6) ------------------------


class House:
    """The sensor as control works it out each step: the pause state followed from the mode, the
    flame, the pump and hot water, handed to ``no_heat`` with the last value."""

    def __init__(self) -> None:
        self.scene = Scene()
        self.shown = NO_HEAT_UNKNOWN

    def look(
        self,
        offset: float,
        mode: ControlMode = ControlMode.HEATING,
        reasons: tuple[Reason, ...] = (Reason.DEMAND,),
        *,
        rooms: bool | None = True,
        priority: bool = True,
        **signals: Any,
    ) -> NoHeat:
        """One step. ``priority``: hot water takes the rooms' heat (else ``no_heat`` is told it
        does not, while the draw itself is still seen)."""
        heating = mode in (ControlMode.HEATING, ControlMode.FALLBACK)
        state = self.scene.at(offset, heating=heating, **signals)
        draw = self.scene.signals["dhw"]
        self.shown = no_heat(
            mode,
            reasons,
            self.shown,
            hot_water=draw if priority else False,
            rooms_calling=rooms,
            pause=state.holds,
            pause_waited=state.waited,
        )
        return self.shown

    def earn(self, mode: ControlMode = ControlMode.HEATING) -> float:
        """A burn and its overrun under heating; the sensor stays off. Returns the next offset."""
        reasons = (Reason.DEMAND,) if mode is ControlMode.HEATING else (Reason.OUTDOOR_UNKNOWN,)
        self.look(0, mode, reasons, flame=True, pump=True, dhw=False)
        for at in range(10, 61, 10):
            assert self.look(at, mode, reasons) == GIVEN
        for at in range(70, 111, 10):
            assert self.look(at, mode, reasons, flame=False, pump=True) == GIVEN
        assert self.scene.state.believed
        return 120.0


@pytest.mark.parametrize("seen", ["flame", "pump"])
@pytest.mark.parametrize(
    ("mode", "reasons"),
    [
        (ControlMode.HEATING, (Reason.DEMAND,)),
        (ControlMode.FALLBACK, (Reason.OUTDOOR_UNKNOWN,)),
    ],
    ids=["heating", "fallback"],
)
def test_the_sensor_comes_on_after_a_minute_and_goes_off_with_the_flame_or_the_pump(
    mode: ControlMode, reasons: tuple[Reason, ...], seen: str
) -> None:
    """R1, R2, R4, R6: off for the first 60 s (59: off), then on as ``boiler_pause``, and off at
    the step that sees the flame, or the pump; ``FALLBACK`` as ``HEATING``."""
    house = House()
    wait = house.earn(mode)
    assert house.look(wait, mode, reasons, flame=False, pump=False) == GIVEN
    assert house.look(wait + 59, mode, reasons) == GIVEN
    assert house.look(wait + 60, mode, reasons) == PAUSE
    assert house.look(wait + 100, mode, reasons) == PAUSE
    assert house.look(wait + 110, mode, reasons, **{seen: True}) == GIVEN


def test_a_second_pause_in_the_call_is_told_again_after_its_own_minute() -> None:
    """R2, R4: pause, a burn, its overrun, a second pause: off for its first 60 s, then on."""
    house = House()
    wait = house.earn()
    house.look(wait, flame=False, pump=False)
    assert house.look(wait + 60) == PAUSE
    assert house.look(wait + 70, flame=True, pump=True) == GIVEN
    for at in range(80, 131, 10):
        assert house.look(wait + at) == GIVEN
    for at in range(140, 181, 10):
        assert house.look(wait + at, flame=False, pump=True) == GIVEN
    assert house.look(wait + 190, pump=False) == GIVEN
    assert house.look(wait + 190 + 59) == GIVEN
    assert house.look(wait + 190 + 60) == PAUSE


def test_the_boiler_that_never_lights_stays_on_for_half_an_hour_and_more() -> None:
    """R1: on, ``boiler_pause``, at 30 minutes and after — the alarm "no sign the boiler heats"
    is its own, and nothing here ends the sensor."""
    house = House()
    wait = house.earn()
    house.look(wait, flame=False, pump=False)
    for at in range(60, 3600, 10):
        assert house.look(wait + at) == PAUSE, at


GAPS: dict[str, tuple[ControlMode, tuple[Reason, ...], dict[str, Any]]] = {
    "vt_not_calling": (ControlMode.IDLE, (Reason.NO_DEMAND,), {"flame": False, "pump": False}),
    "outdoor_cutoff": (ControlMode.IDLE, (Reason.OUTDOOR_CUTOFF,), {"flame": False, "pump": False}),
    "handed_back": (ControlMode.HANDED_BACK, (), {"flame": False, "pump": False}),
    "boiler_fault": (ControlMode.BOILER_FAULT, (), {"flame": False, "pump": False}),
    "hot_water": (
        ControlMode.HEATING,
        (Reason.DEMAND,),
        {"flame": True, "pump": True, "dhw": True},
    ),
}
REASON_OF = {
    "vt_not_calling": NoHeatReason.VT_NOT_CALLING,
    "outdoor_cutoff": NoHeatReason.OUTDOOR_CUTOFF,
    "handed_back": NoHeatReason.HANDED_BACK,
    "boiler_fault": NoHeatReason.BOILER_FAULT,
    "hot_water": NoHeatReason.HOT_WATER,
}
BOTH_OFF = {"flame": False, "pump": False, "dhw": False}


def told_for(gap: str) -> NoHeat:
    """The sensor as it is told for the cause; only the cut-off, a hold of the plugin's own, begins
    a gap that VT's delay after it goes on (W61, R20)."""
    return NoHeat(True, REASON_OF[gap], gap=gap == "outdoor_cutoff")


@pytest.mark.parametrize("gap", list(GAPS))
def test_one_gap_is_told_as_one_straight_to_the_pause_and_back(gap: str) -> None:
    """R3: from each reason the sensor was on for, straight to ``boiler_pause`` and back, never
    "off" between — else SmartPI would take the minute between for heat."""
    mode, reasons, cause = GAPS[gap]
    cause_told = told_for(gap)
    house = House()
    wait = house.earn()
    told = [house.look(wait + at, mode, reasons, **cause) for at in (0, 10, 20)]
    # The cause ends with the boiler waiting: the pause, at once, for as long as it lasts.
    told += [
        house.look(wait + at, ControlMode.HEATING, (Reason.DEMAND,), **BOTH_OFF)
        for at in (30, 40, 50, 60, 70, 100)
    ]
    told += [house.look(wait + at, mode, reasons, **cause) for at in (110, 120)]  # again
    told += [
        house.look(wait + at, ControlMode.HEATING, (Reason.DEMAND,), **BOTH_OFF)
        for at in (130, 140)
    ]
    assert told == [cause_told] * 3 + [PAUSE] * 6 + [cause_told] * 2 + [PAUSE] * 2
    # The end of the pause is the flame, as always.
    assert house.look(wait + 150, flame=True) == GIVEN


@pytest.mark.parametrize("gap", list(GAPS))
def test_a_gap_with_the_pump_not_believed_is_told_as_off(gap: str) -> None:
    """R3, R5: without belief the pause is never told — the sensor goes off at the cause's end,
    as today, and stays off."""
    mode, reasons, cause = GAPS[gap]
    cause = cause | ({"pump": False} if gap == "hot_water" else {})
    house = House()
    assert house.look(0, mode, reasons, **cause) == told_for(gap)
    assert house.look(10, ControlMode.HEATING, (Reason.DEMAND,), **BOTH_OFF) == GIVEN
    for at in (60, 70, 200, 3600):
        assert house.look(at, ControlMode.HEATING, (Reason.DEMAND,)) == GIVEN


def test_vts_activation_delay_between_is_off_and_then_the_minute() -> None:
    """R2, R6, the plan's table: VT waits its delay: off, as today (I21.3); then 60 s from the
    heating command's start."""
    house = House()
    wait = house.earn()
    delay = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
    for at in (0, 10, 60, 120):
        assert house.look(wait + at, ControlMode.IDLE, delay, flame=False, pump=False) == GIVEN
    start = wait + 130
    assert house.look(start, ControlMode.HEATING, (Reason.DEMAND,)) == GIVEN
    assert house.look(start + 59) == GIVEN
    assert house.look(start + 60) == PAUSE


def test_a_call_starting_with_the_boiler_waiting_is_off_for_the_first_minute() -> None:
    """R2, the plan's table: a room calls and VT with it, the sensor off before: off for 60 s, then
    on if neither the burner nor the pump came on."""
    house = House()
    wait = house.earn()
    idle = (ControlMode.IDLE, (Reason.NO_DEMAND,))
    assert house.look(wait, *idle, rooms=False, flame=False, pump=False) == GIVEN
    heating = (ControlMode.HEATING, (Reason.DEMAND,))
    assert house.look(wait + 100, *heating, rooms=True) == GIVEN
    assert house.look(wait + 159, *heating) == GIVEN
    assert house.look(wait + 160, *heating) == PAUSE


def test_the_pause_goes_on_as_vt_not_calling_while_a_room_calls_and_off_when_none_does() -> None:
    """R3, R6: VT stops calling in a pause: on, ``vt_not_calling``; rooms that stop calling: off
    (I13.1)."""
    house = House()
    wait = house.earn()
    house.look(wait, flame=False, pump=False)
    assert house.look(wait + 60) == PAUSE
    idle = (ControlMode.IDLE, (Reason.NO_DEMAND,))
    assert house.look(wait + 70, *idle) == NoHeat(True, NoHeatReason.VT_NOT_CALLING)
    assert house.look(wait + 80, *idle, rooms=False) == GIVEN


def test_hot_water_with_priority_then_the_pump_still_running_is_off_until_its_stop() -> None:
    """The plan's table: after a draw the pump still runs: off — the water still warms —, then 60 s
    from the pump's stop."""
    house = House()
    wait = house.earn()
    draw = NoHeat(True, NoHeatReason.HOT_WATER)
    assert house.look(wait, flame=True, pump=True, dhw=True) == draw
    assert house.look(wait + 60) == draw
    assert house.look(wait + 70, flame=False, pump=True, dhw=False) == GIVEN
    assert house.look(wait + 120) == GIVEN
    stop = wait + 130
    assert house.look(stop, pump=False) == GIVEN
    assert house.look(stop + 59) == GIVEN
    assert house.look(stop + 60) == PAUSE


def test_hot_water_without_priority_is_off_and_the_minute_counts_after_it() -> None:
    """The plan's table: hot water without priority: off, as today; after it the 60 s."""
    house = House()
    wait = house.earn()
    for at in (0, 60):
        shown = house.look(wait + at, priority=False, flame=True, pump=True, dhw=True)
        assert shown == GIVEN
    assert house.look(wait + 70, priority=False, flame=False, pump=False, dhw=False) == GIVEN
    assert house.look(wait + 70 + 59, priority=False) == GIVEN
    assert house.look(wait + 70 + 60, priority=False) == PAUSE


def test_waiting_for_data_keeps_a_pause_and_the_gap_is_not_cut() -> None:
    """R3, R6: while control waits for data the last value is kept, a pause included; the command
    is not heating then, so the minute begins anew, and the pause stays one gap."""
    house = House()
    wait = house.earn()
    house.look(wait, flame=False, pump=False)
    assert house.look(wait + 60) == PAUSE
    waiting_for_data = (ControlMode.WAITING_DATA, (Reason.BOILER_LINK_STALE,))
    assert house.look(wait + 70, *waiting_for_data) == PAUSE
    assert house.look(wait + 80, ControlMode.HEATING, (Reason.DEMAND,)) == PAUSE


@pytest.mark.parametrize("seen", [{"flame": True}, {"flame": None}, {"pump": True}, {"pump": None}])
def test_a_wrong_reading_in_a_pause_turns_the_sensor_off_and_the_minute_begins_anew(
    seen: dict[str, Any],
) -> None:
    """R1, R4, R5: whatever the sensor said before, a flame or a pump on or not known is "off";
    once both read off again the 60 s begin anew."""
    house = House()
    wait = house.earn()
    house.look(wait, flame=False, pump=False)
    assert house.look(wait + 60) == PAUSE
    assert house.look(wait + 70, **seen) == GIVEN
    restored = dict.fromkeys(seen, False)
    assert house.look(wait + 80, **restored) == GIVEN
    assert house.look(wait + 80 + 59) == GIVEN
    assert house.look(wait + 80 + 60) == PAUSE
