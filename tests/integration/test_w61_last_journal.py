"""W61.7 (``plan-w61-enough-flow.md``, "Journal"): what the journal is told of the limit of open
valves, at its edges. Written from the plan, not from the code.

The journal is told two things: the hold (its cause, the sum of the openings now and the sum a
start needs, in whole percent) and whether that is *known*. What is not known is never told as "no
hold": the journal keeps what it had, so a hold told does not end on a step that saw nothing, and
none is made up. Where control does not set the boiler's heating (off, handed back, not allowed) or
the hold is not the limit's, the hold told ends: known, and none.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.control import ControlStatus
from custom_components.vtherm_smart_boiler.core.controller import ControlMode, HeldReason
from custom_components.vtherm_smart_boiler.core.journal import ValvesCause, ValvesHeld
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardState, GuardStatus
from custom_components.vtherm_smart_boiler.journal import _valves_told

CONTROLLING = ControlMode.HEATING
NOT_CONTROLLING = [ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK]
HELD_GUARD = GuardState(status=GuardStatus.HELD, sum_pct=30.0, start=50.0, stop=25.0)


def status(**kw: Any) -> ControlStatus:
    """A control status that holds for too closed valves with heat wanted, as the tests change."""
    base: dict[str, Any] = {
        "configured": True,
        "mode": CONTROLLING,
        "held": HeldReason.VALVES_TOO_CLOSED,
        "held_known": True,
        "heat_wanted": True,
        "guard": HELD_GUARD,
    }
    return ControlStatus(**(base | kw))


def told(**kw: Any) -> tuple[ValvesHeld | None, bool]:
    return _valves_told(status(**kw), True)


# --- the hold, told --------------------------------------------------------------------------


def test_too_closed_valves_with_heat_wanted_are_told_with_the_sum_and_the_sum_a_start_needs() -> (
    None
):
    assert told() == (ValvesHeld(ValvesCause.TOO_CLOSED, 30.0, 50.0), True)


def test_valves_not_known_are_told_as_that_cause() -> None:
    held, known = told(held=HeldReason.VALVES_NOT_KNOWN)
    assert known is True
    assert held is not None
    assert held.cause is ValvesCause.NOT_KNOWN


def test_a_wait_of_a_small_room_is_told_as_its_own_cause_without_figures() -> None:
    """W66: "together 0 %" beside an open relay would puzzle, so no figure goes with this cause."""
    guard = GuardState(status=GuardStatus("small_rooms"), sum_pct=0.0, start=50.0, stop=25.0)
    found = told(held=HeldReason("small_rooms_wait"), guard=guard)
    assert found == (ValvesHeld(ValvesCause("small_rooms")), True)
    held, _known = found
    assert held is not None
    assert (held.sum_pct, held.limit_pct) == (None, None)


def test_a_wait_of_a_small_room_nobody_wants_heat_in_is_none() -> None:
    assert told(held=HeldReason("small_rooms_wait"), heat_wanted=False) == (None, True)
    assert told(held=HeldReason("small_rooms_wait"), held_known=False) == (None, False)


def test_the_sum_is_told_as_the_sensor_shows_it_rounded_down() -> None:
    """A sum short of the limit never reads as if it had reached it."""
    guard = GuardState(status=GuardStatus.HELD, sum_pct=49.9, start=50.0, stop=25.0)
    held, _known = told(guard=guard)
    assert held is not None
    assert held.sum_pct == 49.0


# --- not known: none is told, and the journal keeps what it had -------------------------------


def test_a_hold_not_known_is_told_as_neither_held_nor_free() -> None:
    """A step that failed without a hand-back, or control waiting for data."""
    assert told(held_known=False) == (None, False)


def test_heat_wanted_not_known_is_told_as_neither_held_nor_free() -> None:
    assert told(heat_wanted=None) == (None, False)


@pytest.mark.parametrize("held", [None, *HeldReason])
def test_nothing_known_tells_nothing_whatever_the_hold(held: HeldReason | None) -> None:
    """``held_known`` false wins over everything else the status says."""
    assert told(held_known=False, held=held) == (None, False)


# --- known, and none ---------------------------------------------------------------------------


def test_no_heat_wanted_means_no_hold_is_told_and_that_is_known() -> None:
    """A hold nobody's heat waits on keeps nothing back: the hold told ends."""
    assert told(heat_wanted=False) == (None, True)


@pytest.mark.parametrize("held", [None, "least_pause", "outdoor_cutoff", "only_held_valves"])
def test_a_hold_that_is_not_the_limits_is_none_of_its_own_entries(held: str | None) -> None:
    """The cut-off's hold, the least pause and the valves held open for the pump (W9) have entries
    of their own."""
    assert told(held=None if held is None else HeldReason(held)) == (None, True)


@pytest.mark.parametrize("mode", NOT_CONTROLLING)
def test_where_control_does_not_set_the_boiler_nothing_is_held_and_that_is_known(
    mode: ControlMode,
) -> None:
    """Off, handed back (also after a failed step), not allowed: the limit holds nothing, so a
    hold told ends — even though the status still carries a held guard."""
    found = _valves_told(status(mode=mode), False)
    assert found == (None, True)


# --- figures that cannot be told ---------------------------------------------------------------


def test_a_guard_not_yet_followed_is_told_as_the_hold_alone_without_figures() -> None:
    assert told(guard=None) == (ValvesHeld(ValvesCause.TOO_CLOSED), True)


@pytest.mark.parametrize("sum_pct", [math.nan, math.inf, -math.inf, None, "x", True])
def test_a_sum_that_is_not_a_finite_number_is_told_without_it(sum_pct: Any) -> None:
    """Negative: the hold is told (it is known), the sum is not made up."""
    guard = GuardState(status=GuardStatus.HELD, sum_pct=sum_pct, start=50.0, stop=25.0)
    held, known = told(guard=guard)
    assert known is True
    assert held is not None
    assert held.sum_pct is None
    assert held.limit_pct == 50.0


@pytest.mark.parametrize("start", [math.nan, math.inf, -math.inf, None])
def test_a_start_sum_that_is_not_a_finite_number_is_told_without_it(start: Any) -> None:
    guard = GuardState(status=GuardStatus.HELD, sum_pct=30.0, start=start, stop=25.0)
    held, known = told(guard=guard)
    assert known is True
    assert held is not None
    assert held.limit_pct is None
    assert held.sum_pct == 30.0


def test_neither_figure_finite_still_tells_the_hold() -> None:
    guard = GuardState(status=GuardStatus.HELD, sum_pct=math.nan, start=math.nan, stop=None)
    assert told(guard=guard) == (ValvesHeld(ValvesCause.TOO_CLOSED, None, None), True)
