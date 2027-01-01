"""W61, W4: the rules the small tests left unreached, at the level of ``core`` (no Home Assistant).

Written from the plan and its contracts (``research/2026-12-31-plan-w61/``), not from the code:

- 3. With the limit of open valves holding, a boiler that heats for a circuit that passes it alone
  (another automation's, with its own way) does not heat for the rooms of the circuit the boiler
  mixes itself: they do not call, they claim nothing.
- 6. Hot water drawn at or after the end of a hold or of a least pause, then a start: the cause is
  the hot water; drawn before, the hold or the pause. The day's facts count the pause's starts.
- 7. A pause after a burn the plugin's own hold ended is no sample of the boiler's hysteresis
  (``contract-wave4.md`` §5); a short burn the hold ended is no short burn of the lowest water.
- 9. A stored whole number too large for a float is a value that cannot be used — never a crash,
  as NaN is not.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import hysteresis_samples
from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import (
    CutoffConfig,
    CutoffProblem,
    CutoffState,
    cutoff_problem,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.valve_watch import LockWatch, follow_lock

from .test_analyses_held import bands_of, plant_with_holds
from .test_controller_second_circuit import EMS_ESP, ESPHOME
from .test_controller_valve_guard_rooms import floor_alone
from .test_outdoor_cutoff import step as cutoff_step
from .test_valve_watch import T0, calm, locked, plain
from .valve_guard_support import GUARD, TANK, run

HUGE = 10**400  # a whole number no float can hold: float(HUGE) raises OverflowError
SECOND = pytest.mark.parametrize("house", [ESPHOME, EMS_ESP], ids=["esphome", "ems_esp"])


# === 3. the second circuit the boiler mixes, beside a tank that passes the limit ==============


@SECOND
def test_a_tank_that_passes_the_limit_leaves_the_second_circuit_out_of_it(house: Any) -> None:
    """The floor's one valve reads 30 (under X, so the limit holds), the tank asks and has its own
    way: the boiler heats for the tank alone. The floor's circuit must not call then, nor claim the
    water — its valve does not let the boiler's heat through."""
    house = replace(house, valve_guard=GUARD, other_automation=(TANK,))
    _state, [decision] = run([floor_alone(0.0, 30.0, circuit_requests={"tank": True})], house)
    assert decision.command is not None
    assert decision.command.ch_enable is True  # the tank is served
    assert decision.second is not None
    assert decision.second.calling is False
    assert decision.second.claims is False


@SECOND
def test_the_same_floor_with_the_limit_free_calls_beside_the_tank(house: Any) -> None:
    """The contrast: the floor's valve at 80 frees the limit; its circuit calls as it does."""
    house = replace(house, valve_guard=GUARD, other_automation=(TANK,))
    _state, [decision] = run([floor_alone(0.0, 80.0, circuit_requests={"tank": True})], house)
    assert decision.command is not None
    assert decision.command.ch_enable is True
    assert decision.second is not None
    assert decision.second.calling is True


@SECOND
def test_no_tank_asking_no_heat_and_nothing_called_on_the_second_circuit(house: Any) -> None:
    """Negative: the limit holds and nothing passes it: the boiler is not enabled, and the second
    circuit is not told to call."""
    house = replace(house, valve_guard=GUARD, other_automation=(TANK,))
    _state, [decision] = run([floor_alone(0.0, 30.0, circuit_requests={"tank": False})], house)
    assert decision.command is not None
    assert decision.command.ch_enable is False
    assert decision.second is not None
    assert decision.second.boiler is False


# === 7. a burn the hold ended is no sample ====================================================


def _burn(start: float, end: float) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start, end, True, True), BurnKind.CH, 1.0)


def _pairs() -> list[ClassifiedBurn]:
    """Three burns of 10 minutes, a 5-minute pause after each."""
    return [_burn(0.0, 600.0), _burn(900.0, 1500.0), _burn(1800.0, 2400.0)]


def _flow() -> Series[float]:
    # 60 °C as a burn stops, 50 °C as the next begins: a 10 K hysteresis.
    return Series([(0.0, 50.0), (600.0, 60.0), (900.0, 50.0), (1500.0, 60.0), (1800.0, 50.0)])


def _asking() -> Series[bool]:
    return Series([(0.0, True)])


def test_a_pause_after_a_burn_the_hold_ended_is_no_hysteresis_sample() -> None:
    """The boiler did not stop by itself, so the pause says nothing of its hysteresis: the pause
    after the first burn (which the hold ended) gives none, the second gives its 10 K."""
    burns = _pairs()
    plain_run = hysteresis_samples(_flow(), burns, None, demand=_asking())
    assert plain_run == [10.0, 10.0]
    ended = hysteresis_samples(
        _flow(),
        burns,
        None,
        demand=_asking(),
        ended_by_hold=lambda start, end: (start, end) == (0.0, 600.0),
    )
    assert ended == [10.0]


def test_no_burn_ended_by_a_hold_leaves_the_samples_as_they_were() -> None:
    burns = _pairs()
    assert hysteresis_samples(
        _flow(), burns, None, demand=_asking(), ended_by_hold=lambda start, end: False
    ) == hysteresis_samples(_flow(), burns, None, demand=_asking())


def test_every_burn_ended_by_a_hold_leaves_no_sample_and_no_crash() -> None:
    assert (
        hysteresis_samples(
            _flow(), _pairs(), None, demand=_asking(), ended_by_hold=lambda start, end: True
        )
        == []
    )


def test_a_short_burn_the_hold_ended_is_left_out_of_the_lowest_waters_tally() -> None:
    """The hold began just after the flame went out (the flame's report and the step that recorded
    the hold come in any order): heat was asked throughout, so the burn would count as short today.
    The water did not end it, so it is left out of the band; those the boiler ended stay."""
    with_holds = plant_with_holds(3, 12, {1, 3, 6, 8, 10}, began=5.0)
    [band] = bands_of(with_holds)
    assert band.low == 30
    assert band.counted == 7  # the five the hold ended are no sample
    assert band.short == 7
    with_holds.held = Series()
    [today] = bands_of(with_holds)
    assert today.counted == 12


# === 9. a whole number too large for a float ==================================================


def test_a_clock_that_is_a_huge_whole_number_raises_nothing() -> None:
    previous = LockWatch()
    result = follow_lock(previous, locked(), [plain("p")], (), HUGE)
    assert result == previous


@pytest.mark.parametrize("field", ["locked_since", "gone_since", "read_since"])
def test_a_kept_moment_that_is_a_huge_whole_number_counts_from_now(field: str) -> None:
    """A stored moment no float can hold cannot be used: the alarm counts from now, as for NaN."""
    now = T0 + 5_000.0
    kept = {"locked_since": now - 2_000.0} | {field: HUGE}
    previous = LockWatch(on=True, **kept)
    watch = follow_lock(previous, calm(), [plain("p", asks=False)], (), now)
    assert isinstance(watch, LockWatch)
    assert watch.on is True  # nothing ends the alarm early on a number that cannot be read


@pytest.mark.parametrize(
    ("threshold", "band", "problem"),
    [
        (HUGE, 1.0, CutoffProblem.THRESHOLD),
        (-HUGE, 1.0, CutoffProblem.THRESHOLD),
        (20.0, HUGE, CutoffProblem.BAND),
        (20.0, -HUGE, CutoffProblem.BAND),
    ],
)
def test_a_cutoff_number_that_is_a_huge_whole_number_is_unusable(
    threshold: Any, band: Any, problem: CutoffProblem
) -> None:
    assert cutoff_problem(threshold, band) is problem


@pytest.mark.parametrize("threshold", [HUGE, -HUGE])
def test_a_cutoff_with_a_huge_threshold_is_invalid_and_never_holds(threshold: Any) -> None:
    cfg = CutoffConfig(on=True, threshold=threshold, band=1.0)
    state = cutoff_step(CutoffState(), 30.0, t=T0, cfg=cfg)
    assert state.holding is False
    assert state.status == "invalid"
