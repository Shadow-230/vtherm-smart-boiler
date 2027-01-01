"""W61.9 (``plan-w61-enough-flow.md``, "Where the starts come from"): a start after Smart Boiler's
own hold gets a trigger of its own, ``HOLD`` — not "VT called", which would blame VT's cycle for
what the guard did.

Written from the plan and the contract (``Trigger.HOLD``, ``StartSplit.hold``, ``Cause.HOLDS``,
``HOLD_TOLD_S``, ``classify_starts`` with ``History.held``), not from the code. The hold's series
says, for each moment, ``none``, ``idle``, ``held`` (heat wanted), ``opening`` or ``shown``.
"""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import HOUR
from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.metrics import DEFAULT_SHORT_BURN_S
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.starts import (
    LINK_S,
    Cause,
    Start,
    StartSplit,
    Trigger,
    classify_starts,
    look_at_starts,
    split_starts,
    starts_cause,
)

MIN = 60.0
T0 = 1_000_000.0
NOW = T0 + 8 * HOUR
FIRST_END = T0 + 20 * MIN  # the burn before ends here, by Smart Boiler's own "no"
HOLD_BEGAN = FIRST_END - 30.0  # the guard said no half a minute before the flame went out


def burn(start: float, end: float, kind: BurnKind = BurnKind.CH) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start, end, True, True), kind, 1.0)


def held_series(*samples: tuple[float, Any]) -> Series[Any]:
    return Series([(T0, "none"), *samples])


def after_a_hold(
    *,
    hold_s: float = 35 * MIN,
    flame_after: float = 4 * MIN,
    helper_after: float = 2 * MIN,
    kind: str | None = "held",
) -> tuple[History, list[ClassifiedBurn], float]:
    """VT calls from 5 min in; the first burn ends at 20 min as Smart Boiler says no — VT's helper
    goes off with it — and the hold lasts ``hold_s`` (the series says ``kind``; ``None``: no
    series); the helper is back ``helper_after`` after the hold, the flame ``flame_after`` after
    it. Also: when the hold ended."""
    ended = HOLD_BEGAN + hold_s
    history = History(
        vt_called=Series(
            [(T0, False), (T0 + 5 * MIN, True), (HOLD_BEGAN, False), (ended + helper_after, True)]
        )
    )
    if kind is not None:
        history.held = held_series((HOLD_BEGAN, kind), (ended, "none"))
    burns = [burn(T0 + 10 * MIN, FIRST_END), burn(ended + flame_after, ended + flame_after + 600)]
    return history, burns, ended


def last_start(
    history: History,
    burns: list[ClassifiedBurn],
    link_s: float = LINK_S,
    delay_s: float | None = None,
) -> Start:
    return classify_starts(history, burns, T0, NOW, link_s, delay_s=delay_s)[-1]


def plain_trigger(history: History, burns: list[ClassifiedBurn], **kw: Any) -> Trigger:
    """The trigger the same history gives without the series of holds: today's."""
    plain = copy.copy(history)
    plain.held = Series()
    return last_start(plain, burns, **kw).trigger


# --- the start after a hold --------------------------------------------------------------------


def test_the_values_are_the_plans() -> None:
    """A hold must have stood two minutes to tell a start (ours: shorter ones are an ordinary
    start's valve opening)."""
    from custom_components.vtherm_smart_boiler.core import starts

    assert starts.HOLD_TOLD_S == 2 * MIN
    assert Trigger.HOLD.value == "hold"
    assert Cause.HOLDS.value == "holds"


def test_a_start_after_a_long_hold_is_the_holds_not_vts_call() -> None:
    """The guard held heating for 35 min while heat was wanted; VT's helper came back after its
    delay and the flame 4 min after the hold ended. Today that reads as "VT called" — VT's cycle
    blamed; now it is the hold's. Kept: the pause since the burn before."""
    history, burns, ended = after_a_hold()
    found = last_start(history, burns, delay_s=120.0)
    assert found.trigger is Trigger.HOLD
    assert found.pause_s == pytest.approx(found.at - FIRST_END)
    assert found.at == pytest.approx(ended + 4 * MIN)
    assert plain_trigger(history, burns, delay_s=120.0) is Trigger.CALL


@pytest.mark.parametrize(
    ("hold_s", "trigger"),
    [(119.0, "call"), (120.0, "hold"), (121.0, "hold"), (35 * MIN, "hold")],
)
def test_the_hold_must_have_stood_two_minutes(hold_s: float, trigger: str) -> None:
    """One second short of two minutes is an ordinary start — a room's valve opened and let the
    guard go; two minutes exactly is a hold's."""
    history, burns, _ = after_a_hold(hold_s=hold_s)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger(trigger)


def test_the_ordinary_morning_start_stays_vts_call() -> None:
    """A room's valve opens and lets the guard go within two minutes: the start is VT's call,
    not the guard's — no false blame on Smart Boiler for the time a valve needs."""
    history, burns, _ = after_a_hold(hold_s=90.0)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.CALL


def test_a_hold_with_a_break_is_not_one_hold() -> None:
    """Held 100 s, a moment of none, held 100 s: no stretch stood two minutes without a break —
    the start is as without the series."""
    history, burns, ended = after_a_hold(hold_s=205.0)
    history.held = held_series(
        (HOLD_BEGAN, "held"),
        (HOLD_BEGAN + 100.0, "none"),
        (HOLD_BEGAN + 105.0, "held"),
        (ended, "none"),
    )
    found = last_start(history, burns, delay_s=120.0).trigger
    assert found is not Trigger.HOLD
    assert found is plain_trigger(history, burns, delay_s=120.0)


def test_a_long_stretch_still_tells_after_a_moment_of_none_and_a_short_one() -> None:
    """Held 200 s, a moment of none, held 100 s more: the first stretch kept wanted heat back long
    enough, and the flame came soon after it — the start stays the plugin's doing."""
    history, burns, ended = after_a_hold(hold_s=305.0)
    history.held = held_series(
        (HOLD_BEGAN, "held"),
        (HOLD_BEGAN + 200.0, "none"),
        (HOLD_BEGAN + 205.0, "held"),
        (ended, "none"),
    )
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


@pytest.mark.parametrize(
    ("delay", "flame_after", "hold"),
    [
        (0.0, 300.0, True),  # the window is link_s: five minutes exactly
        (0.0, 301.0, False),
        (300.0, 600.0, True),  # link_s and VT's delay: ten minutes exactly
        (300.0, 601.0, False),
        (300.0, 550.0, True),
        (600.0, 900.0, True),
    ],
)
def test_the_flame_must_follow_within_the_link_and_vts_delay(
    delay: float, flame_after: float, hold: bool
) -> None:
    """VT waits its delay anew after Smart Boiler's "no", also where its helper is known: the
    flame may come ``link_s`` and the delay after the hold's end. The helper came back 30 s after
    it here, so VT's own call alone would not reach that far."""
    history, burns, _ = after_a_hold(flame_after=flame_after, helper_after=30.0)
    found = last_start(history, burns, delay_s=delay)
    if hold:
        assert found.trigger is Trigger.HOLD
    else:
        assert found.trigger is not Trigger.HOLD
        assert found.trigger is plain_trigger(history, burns, delay_s=delay)


def test_a_start_long_after_the_hold_is_not_the_holds() -> None:
    """The flame came an hour after the hold ended: VT waited or the boiler had its own reason —
    not told to the hold."""
    history, burns, _ = after_a_hold(flame_after=HOUR, helper_after=30.0)
    assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD


def test_a_hold_that_ended_before_the_burn_before_does_not_tell_the_start() -> None:
    """The hold ended a second before the first burn ended (held 3 min in it): the flame after
    the pause is not its start; one second later it is."""
    for delta, told in ((-1.0, False), (+1.0, True)):
        ended = FIRST_END + delta
        history = History(vt_called=Series([(T0, False), (T0 + 5 * MIN, True)]))
        history.held = held_series((ended - 180.0, "held"), (ended, "none"))
        burns = [burn(T0 + 10 * MIN, FIRST_END), burn(FIRST_END + 3 * MIN, FIRST_END + 9 * MIN)]
        found = last_start(history, burns).trigger is Trigger.HOLD
        assert found is told, delta


# --- holds of other kinds, and other causes of a pause -----------------------------------------


@pytest.mark.parametrize("kind", ["idle", "opening", "none"])
def test_only_a_hold_while_heat_was_wanted_tells_a_start(kind: str) -> None:
    """Idle — held while nobody wanted heat —, a relay's opening and nothing held are not the
    guard keeping a wanting room cold: the start is as it was told without the series."""
    history, burns, _ = after_a_hold(kind=kind)
    found = last_start(history, burns, delay_s=120.0).trigger
    assert found is not Trigger.HOLD
    assert found is plain_trigger(history, burns, delay_s=120.0)


def test_a_hold_that_is_the_outdoor_cutoffs_does_not_tell_a_start() -> None:
    """The cut-off's own holds have their own rule (W33): a start after one is what it was
    (VT's call, when the cut-off let go) — with the sensor on for it too."""
    history, burns, ended = after_a_hold()
    history.outdoor_cutoff = Series([(T0, False), (HOLD_BEGAN, True), (ended, False)])
    with_both = last_start(history, burns, delay_s=120.0)
    history.held = Series()
    cutoff_alone = last_start(history, burns, delay_s=120.0)
    assert with_both.trigger is not Trigger.HOLD
    assert with_both == cutoff_alone


def test_hot_water_that_ended_after_the_hold_keeps_the_start_hot_waters() -> None:
    """Hot water ran after the hold ended and the heating flame followed it: after hot water, as
    today, not the guard's."""
    history, burns, ended = after_a_hold(flame_after=200.0)
    burns.insert(1, burn(ended + 30.0, ended + 150.0, BurnKind.DHW))
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOT_WATER


def test_the_interface_restart_does_not_take_a_start_from_the_hold() -> None:
    """As it does not from VT's call: the gateway restarted as the burn before went out — the
    start is still the hold's; a start told to nothing is the restart's, as before."""
    history, burns, _ = after_a_hold()
    history.interface_restarts = (FIRST_END,)
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD
    nothing = History()
    nothing.interface_restarts = (FIRST_END,)
    assert last_start(nothing, burns).trigger is Trigger.INTERFACE_RESTART


def test_after_an_opening_alone_the_start_is_vts_call_as_today() -> None:
    """Only a relay's opening was waited for (a few minutes), VT's call came when it ended and
    the flame followed: the start is VT's call, seen to come when the opening ended."""
    opened = T0 + HOUR
    history = History(vt_called=Series([(T0, False), (opened, True)]))
    history.held = held_series((opened - 3 * MIN, "opening"), (opened, "none"))
    found = last_start(history, [burn(opened + MIN, opened + 11 * MIN)])
    assert found.trigger is Trigger.CALL
    assert found.call_at == pytest.approx(opened)
    history.held = Series()
    assert last_start(history, [burn(opened + MIN, opened + 11 * MIN)]) == found


# --- a short "off" that a hold made ends the call ------------------------------------------------


def _a_short_off(kind: str | None) -> Start:
    """Control heats all along; VT's helper is on throughout; Smart Boiler holds for one minute
    (``kind``: what the series says; ``None``: no series, VT's helper drops for the minute
    itself) between two burns."""
    off = T0 + 25 * MIN
    history = History(vt_called=Series([(T0, True)]))
    history.control_state = Series([(T0, "heating")])
    if kind is None:
        history.vt_called = Series([(T0, True), (off, False), (off + MIN, True)])
    else:
        history.held = held_series((off, kind), (off + MIN, "none"))
    burns = [burn(T0 + 10 * MIN, off - 10.0), burn(off + 2 * MIN, off + 12 * MIN)]
    return last_start(history, burns)


def test_vts_own_short_off_under_control_does_not_end_the_call() -> None:
    """As today (I17.1): control held VT's one-minute "off" — the boiler was never told to stop —
    the flame coming back is the burner's own restart."""
    assert _a_short_off(None).trigger is Trigger.RESTART


@pytest.mark.parametrize("kind", ["held", "idle"])
def test_a_short_off_a_hold_made_or_that_stood_while_one_held_ends_the_call(kind: str) -> None:
    """Smart Boiler did tell the boiler to stop then: the call ended and came back, and the start
    after it is VT's call — neither the burner restarting under a call nor a hold's start (a
    minute is no two)."""
    found = _a_short_off(kind)
    assert found.trigger is Trigger.CALL
    assert found.call_at == pytest.approx(T0 + 26 * MIN)


# --- a series that tells nothing leaves every start as it was -----------------------------------


@pytest.mark.parametrize(
    "series",
    [
        Series(),
        Series([(T0, "none")]),
        Series([(T0, None)]),
        Series([(T0, "bogus")]),
        Series([(T0, True)]),
        Series([(T0, 1.0)]),
        Series([(T0, math.nan)]),
        Series([(T0 + 100 * HOUR, "held")]),
    ],
    ids=["empty", "never_held", "unknown", "foreign", "flag", "number", "nan", "future"],
)
def test_a_series_that_tells_nothing_leaves_the_start_as_it_was(series: Series[Any]) -> None:
    """The guard off, or the series missing, unknown, foreign or dated after the start: exactly
    today's start — its trigger and everything kept of it."""
    history, burns, _ = after_a_hold(kind=None)
    expected = classify_starts(history, burns, T0, NOW, LINK_S, delay_s=120.0)
    history.held = series
    assert classify_starts(history, burns, T0, NOW, LINK_S, delay_s=120.0) == expected


def test_a_hold_that_began_before_the_history_and_never_ended_tells_no_start() -> None:
    """The series begins in the middle of a hold that never ends: nothing says when it ended, so
    no flame is told to it."""
    history, burns, _ = after_a_hold(kind=None)
    history.held = Series([(T0, "held")])
    assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD


def test_two_samples_at_one_moment_keep_the_later_one() -> None:
    """Mixed-up input: a hold's end and a fresh "held" at one moment — the later sample is the
    moment's; a hold cancelled at the moment it began was none."""
    history, burns, ended = after_a_hold(kind=None)
    history.held = held_series((HOLD_BEGAN, "held"), (ended, "held"), (ended, "none"))
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD
    history.held = held_series((HOLD_BEGAN, "held"), (HOLD_BEGAN, "none"))
    assert last_start(history, burns, delay_s=120.0).trigger is not Trigger.HOLD


# --- the split and the cause ---------------------------------------------------------------------


def test_the_split_counts_the_hold_starts_and_adds_them_up() -> None:
    starts = [
        Start(T0, Trigger.HOLD, pause_s=2000.0),
        Start(T0 + 1, Trigger.HOLD, pause_s=2100.0),
        Start(T0 + 2, Trigger.CALL, call_at=T0, call_s=300.0),
        Start(T0 + 3, Trigger.UNKNOWN),
    ]
    split = split_starts(starts, DEFAULT_SHORT_BURN_S)
    assert (split.hold, split.call, split.unknown) == (2, 1, 1)
    assert split.total == 4
    assert split + split == StartSplit(call=2, unknown=2, hold=4)
    assert StartSplit(call=1).total == 1  # a split built in order reads as before
    assert StartSplit().hold == 0


def test_the_split_kept_with_its_hold_and_read_back() -> None:
    split = StartSplit(5, 2, 1, 0, 3, 1, 4)
    assert split.hold == 4
    assert split.to_dict()["hold"] == 4
    assert StartSplit.from_dict(split.to_dict()) == split


def test_a_split_kept_before_the_holds_were_counted_reads_them_as_none() -> None:
    older = {k: v for k, v in StartSplit(5, 2, 1, 0, 3, 1, 4).to_dict().items() if k != "hold"}
    assert StartSplit.from_dict(older) == StartSplit(5, 2, 1, 0, 3, 1)
    assert StartSplit.from_dict(older).hold == 0


@pytest.mark.parametrize("wrong", ["many", None, [1], {"a": 1}])
def test_a_wrong_count_of_holds_is_broken_not_a_crash(wrong: object) -> None:
    """A stored count that is no number raises the errors a broken day raises — never another."""
    stored = StartSplit(5, 2, 1, 0, 3, 1, 4).to_dict() | {"hold": wrong}
    with pytest.raises((TypeError, ValueError)):
        StartSplit.from_dict(stored)


def test_holds_dominating_name_the_guard_not_vts_setup() -> None:
    """Most starts after the guard's holds: the cause is the holds — not VT's thresholds, whose
    advice (raise them) would not help; half is no majority."""
    assert starts_cause(StartSplit(call=2, restart=1, hold=4), None) is Cause.HOLDS
    assert starts_cause(StartSplit(call=2, restart=1, hold=4), True) is Cause.HOLDS
    assert starts_cause(StartSplit(call=2, hold=2), None) is Cause.MIXED
    assert starts_cause(StartSplit(call=3, short_calls=3, hold=2), None) is Cause.VT_SETUP


def test_a_swinging_house_with_starts_after_holds_is_told_the_holds() -> None:
    """A house where the guard holds and lets go again and again: each start after a hold — the
    frequent-starts cause is the guard's holds. The same hours without the series read as VT's
    calls."""
    history = History()
    called: list[tuple[float, bool]] = [(T0, False)]
    held: list[tuple[float, str]] = [(T0, "none")]
    burns: list[ClassifiedBurn] = []
    t = T0 + 10 * MIN
    for _ in range(6):
        called.append((t - 2 * MIN, True))
        burns.append(burn(t, t + 15 * MIN))
        began = t + 15 * MIN - 20.0  # the guard says no, the flame goes out 20 s later
        ended = began + 30 * MIN
        called.append((began, False))
        held += [(began, "held"), (ended, "none")]
        called.append((ended + 30.0, True))
        t = ended + 3 * MIN
    history.vt_called = Series(called)
    plain = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
    history.held = Series(held)
    found = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
    assert [s.trigger for s in found[1:]] == [Trigger.HOLD] * 5
    assert {s.trigger for s in plain} == {Trigger.CALL}
    look = look_at_starts(found, t, 12 * HOUR, None)
    assert look.split.hold == 5
    assert look.cause is Cause.HOLDS
    plain_look = look_at_starts(plain, t, 12 * HOUR, None)
    assert plain_look.split.hold == 0
    assert plain_look.cause in (Cause.VT_SETUP, Cause.VT_CALLS)
