"""W4 (``plan-w61-enough-flow.md``, R17, R19, R20, "Who wins"; contract
``research/2026-12-31-plan-w61/contract-pause.md``, A): the least pause after heating in the
boiler's call (``CallReason.LEAST_PAUSE``) and in "Gives no heat" (``NoHeatReason.LEAST_PAUSE``).

Written from the plan and the contract, not from the code. The pause's reason is the controller's
``Reason.LEAST_PAUSE``, shown only where the pause keeps a call back (R18), so it is always a call
that waits: the boiler is not called; "Gives no heat" is on in it while a room calls or asks, also
in its last moments, and VT's delay right after it belongs to the same gap.
"""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.boiler_call import (
    NO_HEAT_UNKNOWN,
    BoilerCall,
    CallReason,
    NoHeat,
    NoHeatReason,
    boiler_call,
    no_heat,
)
from custom_components.vtherm_smart_boiler.core.controller import ControlMode, Reason

PAUSE = Reason.LEAST_PAUSE
GIVEN = NoHeat(False)
ON_PAUSE = NoHeat(True, NoHeatReason.LEAST_PAUSE, gap=True)
HOLD_TOO_CLOSED = NoHeat(True, NoHeatReason.VALVES_TOO_CLOSED, gap=True)
HOLD_CUTOFF = NoHeat(True, NoHeatReason.OUTDOOR_CUTOFF, gap=True)
DELAY = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
WAITING = BoilerCall(None, CallReason.WAITING_DATA)
NOT_CONTROLLING = BoilerCall(None, CallReason.NOT_CONTROLLING)


def test_the_reasons_have_their_texts() -> None:
    assert Reason("least_pause") is Reason.LEAST_PAUSE
    assert CallReason("least_pause") is CallReason.LEAST_PAUSE
    assert NoHeatReason("least_pause") is NoHeatReason.LEAST_PAUSE
    assert CallReason.LEAST_PAUSE == "least_pause"
    assert NoHeatReason.LEAST_PAUSE == "least_pause"


# --- the call --------------------------------------------------------------------------------


@pytest.mark.parametrize("calling", [0, 1, 3])
def test_the_boiler_is_not_called_while_the_pause_holds(calling: int) -> None:
    """A call that waits is no call: its own reason, whether rooms call or not."""
    expected = BoilerCall(False, CallReason.LEAST_PAUSE)
    assert boiler_call(ControlMode.IDLE, (PAUSE,), calling) == expected
    assert boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND, PAUSE), calling) == expected


@pytest.mark.parametrize(
    "others",
    [
        (Reason.VALVES_TOO_CLOSED,),
        (Reason.VALVES_NOT_KNOWN,),
        (Reason.VALVES_OPENING,),
        (Reason.OUTDOOR_CUTOFF,),
        (Reason.ACTIVATION_DELAY,),
        (Reason.VALVES_NOT_KNOWN, Reason.OUTDOOR_CUTOFF, Reason.ACTIVATION_DELAY),
    ],
)
def test_the_pause_is_above_the_guard_the_cutoff_and_vts_delay(others: tuple[Reason, ...]) -> None:
    """ "Who wins": fault, pause, guard, cut-off, VT's — whatever the order they come in."""
    expected = BoilerCall(False, CallReason.LEAST_PAUSE)
    assert boiler_call(ControlMode.IDLE, (*others, PAUSE), 2) == expected
    assert boiler_call(ControlMode.IDLE, (PAUSE, *others), 2) == expected


def test_what_the_pause_does_not_win_over() -> None:
    """The boiler's fault is above it; a control that does not decide and a state not known too."""
    assert boiler_call(ControlMode.BOILER_FAULT, (Reason.BOILER_FAULT, PAUSE), 1) == BoilerCall(
        False, CallReason.BOILER_FAULT
    )
    for mode in (ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK):
        assert boiler_call(mode, (PAUSE,), 1) == NOT_CONTROLLING
    assert boiler_call(ControlMode.WAITING_DATA, (PAUSE,), 1) == WAITING
    for unknown in (
        Reason.ZONES_UNKNOWN,
        Reason.VT_DECISION_UNKNOWN,
        Reason.ZONES_RECOGNITION,
    ):
        assert boiler_call(ControlMode.IDLE, (unknown, PAUSE), 1) == WAITING


@pytest.mark.parametrize("mode", [ControlMode.HEATING, ControlMode.FALLBACK])
def test_heat_commanded_is_a_call_whatever_the_reason_says(mode: ControlMode) -> None:
    assert boiler_call(mode, (Reason.CIRCUIT_ASKS, PAUSE), 2) == BoilerCall(True, None)


def test_without_the_pause_the_calls_are_as_they_were() -> None:
    assert boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND,), 0) == BoilerCall(
        False, CallReason.NO_DEMAND
    )
    assert boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND,), 2) == BoilerCall(
        False, CallReason.BELOW_THRESHOLD
    )
    assert boiler_call(ControlMode.IDLE, DELAY, 2) == BoilerCall(False, CallReason.ACTIVATION_DELAY)


# --- "Gives no heat" -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "previous", [GIVEN, NoHeat(True, NoHeatReason.VT_NOT_CALLING), NO_HEAT_UNKNOWN]
)
@pytest.mark.parametrize("rooms_calling", [True, None])
@pytest.mark.parametrize("hot_water", [None, False, True])
def test_the_pause_gives_no_heat_while_a_room_calls_and_begins_a_gap(
    previous: NoHeat, rooms_calling: bool | None, hot_water: bool | None
) -> None:
    """R19: on, with its own reason, while the pause holds and a room calls or asks; the gap
    (R20)."""
    result = no_heat(
        ControlMode.IDLE, (PAUSE,), previous, hot_water=hot_water, rooms_calling=rooms_calling
    )
    assert result == ON_PAUSE
    with_demand = no_heat(
        ControlMode.IDLE,
        (Reason.NO_DEMAND, PAUSE),
        previous,
        hot_water=hot_water,
        rooms_calling=rooms_calling,
    )
    assert with_demand == ON_PAUSE


@pytest.mark.parametrize("previous", [GIVEN, ON_PAUSE, HOLD_TOO_CLOSED, HOLD_CUTOFF])
def test_no_room_calling_is_off_in_the_pause_and_the_gap_ends(previous: NoHeat) -> None:
    """I13.1: nothing is withheld from a room that does not call."""
    result = no_heat(ControlMode.IDLE, (PAUSE,), previous, rooms_calling=False)
    assert result == GIVEN
    assert result.gap is False


@pytest.mark.parametrize(
    "lower",
    [
        Reason.VALVES_NOT_KNOWN,
        Reason.VALVES_TOO_CLOSED,
        Reason.OUTDOOR_CUTOFF,
        Reason.ACTIVATION_DELAY,
    ],
)
def test_the_pause_is_told_above_the_other_holds(lower: Reason) -> None:
    previous = HOLD_TOO_CLOSED
    together = no_heat(ControlMode.IDLE, (lower, PAUSE), previous, rooms_calling=True)
    assert together == ON_PAUSE
    assert no_heat(ControlMode.IDLE, (PAUSE, lower), previous, rooms_calling=True) == ON_PAUSE


def test_the_boiler_fault_and_not_vouching_stand_above_the_pause() -> None:
    assert no_heat(
        ControlMode.BOILER_FAULT, (Reason.BOILER_FAULT, PAUSE), GIVEN, rooms_calling=True
    ) == NoHeat(True, NoHeatReason.BOILER_FAULT)
    assert no_heat(ControlMode.HANDED_BACK, (PAUSE,), GIVEN, rooms_calling=True) == NoHeat(
        True, NoHeatReason.HANDED_BACK
    )
    assert no_heat(ControlMode.DISABLED, (PAUSE,), ON_PAUSE, rooms_calling=True) == NO_HEAT_UNKNOWN


def test_in_the_pause_after_a_draw_the_signal_follows_the_pause_not_the_draw() -> None:
    """Hot water the boiler heats itself is its own business; the pause's reason is still told."""
    result = no_heat(ControlMode.IDLE, (PAUSE,), GIVEN, hot_water=True, rooms_calling=True)
    assert result == ON_PAUSE


def test_vts_delay_right_after_the_pause_belongs_to_the_same_gap() -> None:
    """R20: the pause ends, VT's delay begins: on with the pause's reason until heat comes —
    one "on", no "off" between."""
    steps = [
        (ControlMode.IDLE, (PAUSE,)),
        (ControlMode.IDLE, (PAUSE,)),
        (ControlMode.IDLE, DELAY),
        (ControlMode.IDLE, DELAY),
        (ControlMode.HEATING, (Reason.DEMAND,)),
    ]
    value = GIVEN
    seen = []
    for mode, reasons in steps:
        value = no_heat(mode, reasons, value, rooms_calling=True)
        seen.append((value.on, value.reason))
    assert seen[:4] == [(True, NoHeatReason.LEAST_PAUSE)] * 4
    assert seen[4] == (False, None)
    assert value.gap is False


@pytest.mark.parametrize("rooms_calling", [True, None])
def test_vts_delay_after_the_pause_keeps_the_on_and_its_reason(rooms_calling: bool | None) -> None:
    assert no_heat(ControlMode.IDLE, DELAY, ON_PAUSE, rooms_calling=rooms_calling) == ON_PAUSE


def test_no_room_calling_ends_the_gap_in_vts_delay_after_the_pause() -> None:
    result = no_heat(ControlMode.IDLE, DELAY, ON_PAUSE, rooms_calling=False)
    assert result == GIVEN
    assert no_heat(ControlMode.IDLE, DELAY, result, rooms_calling=True) == GIVEN


def test_a_gap_that_lasted_too_long_is_an_ordinary_start() -> None:
    """``gap_over`` (the caller's clock): VT's delay after the pause is that of any start, off."""
    assert no_heat(ControlMode.IDLE, DELAY, ON_PAUSE, rooms_calling=True, gap_over=True) == GIVEN


def test_a_relay_opening_after_the_pause_keeps_the_on() -> None:
    """R20: an opening time is part of every start, not a cut."""
    assert (
        no_heat(ControlMode.IDLE, (Reason.VALVES_OPENING,), ON_PAUSE, rooms_calling=True)
        == ON_PAUSE
    )


def test_the_starting_period_keeps_the_last_value_as_for_any_reason() -> None:
    """Blockers that only say Home Assistant starts write nothing: the last value stands."""
    assert no_heat(ControlMode.IDLE, (PAUSE,), GIVEN, starting=True, rooms_calling=True) == GIVEN
    assert no_heat(ControlMode.WAITING_DATA, (PAUSE,), ON_PAUSE, rooms_calling=True) == ON_PAUSE


def test_the_gap_is_off_where_the_pause_is_not_among_the_reasons() -> None:
    """Negative: VT's delay with no hold before it is no gap, as before."""
    assert no_heat(ControlMode.IDLE, DELAY, GIVEN, rooms_calling=True) == GIVEN
    assert no_heat(ControlMode.IDLE, (Reason.NO_DEMAND,), GIVEN, rooms_calling=True) == NoHeat(
        True, NoHeatReason.VT_NOT_CALLING
    )
