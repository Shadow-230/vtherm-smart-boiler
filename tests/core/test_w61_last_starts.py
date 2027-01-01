"""W61, W4: the last rules of the starts' cause (``plan-w61-enough-flow.md``, "Where the starts come
from"; ``research/2026-12-31-plan-w61/contract-wave4.md`` §4 and ``contract-pause.md``).

Written from the plan and the contracts, not from the code:

- Hot water that ended after the hold (or the least pause) ended, and the heating flame that
  followed it: the start is the hot water's, as today — whether the hot water is told by a burn
  the boiler made for it, or by the boiler's own hot-water signal alone. Hot water that ended
  before the hold ended changes nothing: the start is still the hold's, or the pause's.
- The day's facts of the frequent-starts warning count the starts a hold made and those a pause
  made — only where there were any.
"""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.starts import (
    BoilerLoad,
    Cause,
    Start,
    Trigger,
    VtSetup,
    split_starts,
    starts_why,
)

from .test_history_pause import PAUSE_END
from .test_history_pause import held_series as pause_series
from .test_starts_hold import FIRST_END, T0, after_a_hold, burn, last_start

MIN = 60.0
HOUR = 3600.0


def with_hot_water(history: History, *spans: tuple[float, float]) -> History:
    """The boiler's hot-water signal on in each span (begin, end), off between."""
    samples: list[tuple[float, bool]] = [(T0, False)]
    for begin, end in spans:
        samples += [(begin, True), (end, False)]
    history.signals[Signal.DHW_ACTIVE] = Series(samples)
    return history


# --- after a hold ------------------------------------------------------------------------------


def test_hot_water_drawn_after_the_hold_ended_is_the_cause_of_the_start_that_follows() -> None:
    """The signal alone tells it (no burn of the boiler for hot water): drawn from 30 s to 150 s
    after the hold ended, the heating flame after it."""
    history, burns, ended = after_a_hold(flame_after=200.0)
    with_hot_water(history, (ended + 30.0, ended + 150.0))
    found = last_start(history, burns, delay_s=120.0)
    assert found.trigger is Trigger.HOT_WATER
    assert found.hot_water_at == pytest.approx(ended + 150.0)


def test_hot_water_still_running_as_the_flame_comes_is_the_cause_too() -> None:
    history, burns, ended = after_a_hold(flame_after=200.0)
    with_hot_water(history, (ended + 30.0, ended + 400.0))
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOT_WATER


def test_hot_water_that_ended_at_the_very_end_of_the_hold_is_the_cause() -> None:
    """The edge: "at or after" the hold's end counts."""
    history, burns, ended = after_a_hold(flame_after=200.0)
    with_hot_water(history, (ended - 60.0, ended))
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOT_WATER


def test_hot_water_that_ended_before_the_hold_ended_leaves_the_start_the_holds() -> None:
    """Hot water drawn while the hold still stood is no reason for the flame that came only after
    the hold: the hold made the start."""
    history, burns, ended = after_a_hold(flame_after=200.0)
    with_hot_water(history, (ended - 300.0, ended - 1.0))
    found = last_start(history, burns, delay_s=120.0)
    assert found.trigger is Trigger.HOLD


def test_no_hot_water_signal_leaves_the_start_the_holds_as_before() -> None:
    history, burns, _ = after_a_hold(flame_after=200.0)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


# --- after a least pause -----------------------------------------------------------------------


def after_a_pause(*, flame_after: float = 200.0) -> tuple[History, list, float]:
    history = History(
        vt_called=Series([(T0, False), (T0 + 5 * MIN, True), (FIRST_END, False)]),
    )
    history.held = pause_series(
        (FIRST_END, "idle"), (FIRST_END + 20.0, "pause"), (PAUSE_END, "none")
    )
    burns = [
        burn(T0 + 10 * MIN, FIRST_END),
        burn(PAUSE_END + flame_after, PAUSE_END + flame_after + 600.0),
    ]
    return history, burns, PAUSE_END


def test_a_start_after_the_pause_alone_is_the_pauses() -> None:
    history, burns, _ = after_a_pause()
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.PAUSE


def test_hot_water_drawn_after_the_pause_ended_is_the_cause_of_the_start_that_follows() -> None:
    history, burns, ended = after_a_pause()
    with_hot_water(history, (ended + 30.0, ended + 150.0))
    found = last_start(history, burns, delay_s=120.0)
    assert found.trigger is Trigger.HOT_WATER
    assert found.hot_water_at == pytest.approx(ended + 150.0)


def test_hot_water_that_ended_before_the_pause_ended_leaves_the_start_the_pauses() -> None:
    history, burns, ended = after_a_pause()
    with_hot_water(history, (ended - 200.0, ended - 1.0))
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.PAUSE


# --- the day's facts --------------------------------------------------------------------------

SETUP = VtSetup()
LOAD = BoilerLoad()


def facts_of(starts: list[Start]) -> dict[str, object]:
    why = starts_why(starts, HOUR, setup=SETUP, load=LOAD, names={})
    assert why is not None
    return {fact.key: fact.value for fact in why.facts}


def starts_of(trigger: Trigger, count: int, first: float = 0.0) -> list[Start]:
    return [Start(first + 600.0 * i, trigger, pause_s=120.0) for i in range(count)]


def test_the_facts_count_the_starts_holds_and_pauses_made() -> None:
    starts = [
        *starts_of(Trigger.HOLD, 5),
        *starts_of(Trigger.PAUSE, 3, first=10_000.0),
        *starts_of(Trigger.HOT_WATER, 1, first=20_000.0),
    ]
    told = facts_of(starts)
    assert told["starts"] == 9.0
    assert told["by_hold"] == 5.0
    assert told["by_pause"] == 3.0
    assert told["by_hot_water"] == 1.0
    assert told["by_call"] == 0.0


def test_the_facts_tell_no_hold_and_no_pause_where_there_was_none() -> None:
    told = facts_of(starts_of(Trigger.HOT_WATER, 4))
    assert "by_hold" not in told
    assert "by_pause" not in told


def test_the_facts_tell_the_pauses_alone_where_only_they_made_starts() -> None:
    told = facts_of(starts_of(Trigger.PAUSE, 6))
    assert told["by_pause"] == 6.0
    assert "by_hold" not in told


def test_the_facts_tell_the_holds_alone_where_only_they_made_starts() -> None:
    told = facts_of(starts_of(Trigger.HOLD, 6))
    assert told["by_hold"] == 6.0
    assert "by_pause" not in told


def test_the_cause_of_starts_a_pause_made_is_not_vts_or_the_boilers() -> None:
    """Six of seven starts the least pause made: the finding names the pause, not VT's set-up."""
    starts = [*starts_of(Trigger.PAUSE, 6), *starts_of(Trigger.CALL, 1, first=10_000.0)]
    told = facts_of(starts)
    assert told["finding"] == Cause.PAUSES.value
    assert split_starts(starts).pause == 6


def test_no_starts_tell_no_why() -> None:
    assert starts_why([], HOUR, setup=SETUP, load=LOAD, names={}) is None
