"""I26.2: the hold of VT's "off" — its length from the installation's own data
(``docs/en/development/plans/plan-i26-off-hold.md``)."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core import controller
from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.off_hold import (
    DAY,
    DAY_STEP_S,
    DEFAULT_HOLD_S,
    MAX_HOLD_S,
    MIN_HOLD_S,
    MIN_SAMPLES,
    NO_HOLD_S,
    PERCENTILE,
    RETURN_WITHIN_S,
    RETURNS_SHARE,
    ROUND_S,
    VT_DELAY_MAX_S,
    WINDOW_S,
    Evidence,
    HoldSource,
    OffHold,
    due,
    evidence,
    follow,
    hold_in_force,
    known_delay,
    target,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal

NOW = 10 * DAY
H = 3600.0


def test_the_provisional_values() -> None:
    """The plan's provisional values (K4), each a named constant — the share of returns and no
    hold as the owner decided on 2026-12-09."""
    assert DEFAULT_HOLD_S == controller.VT_OFF_HOLD_S == 120.0
    assert (NO_HOLD_S, MIN_HOLD_S, MAX_HOLD_S, RETURN_WITHIN_S) == (0.0, 30.0, 180.0, 180.0)
    assert (MIN_SAMPLES, RETURNS_SHARE, PERCENTILE, ROUND_S) == (20, 1 / 3, 0.8, 10.0)
    assert (DAY_STEP_S, WINDOW_S) == (30.0, 7 * DAY)
    assert VT_DELAY_MAX_S == controller.VT_DELAY_MAX_S == 600.0


def history(
    called: Iterable[tuple[float, Any]],
    flame: Iterable[tuple[float, Any]] = ((0.0, True),),
    dhw: Iterable[tuple[float, Any]] | None = ((0.0, False),),
    ch: Iterable[tuple[float, Any]] | None = None,
) -> History:
    """A history of VT's helper, the flame, and hot water and heating where given."""
    signals: dict[Signal, Series[Any]] = {Signal.FLAME: Series(flame)}
    if dhw is not None:
        signals[Signal.DHW_ACTIVE] = Series(dhw)
    if ch is not None:
        signals[Signal.CH_ACTIVE] = Series(ch)
    return History(signals=signals, vt_called=Series(called))


def offs(
    gaps: Iterable[float], start: float = NOW - DAY, every: float = H
) -> list[tuple[float, Any]]:
    """VT's helper on, then off for each gap in turn, an hour apart: the "off" at ``t`` and the
    next "on" ``gap`` later (``math.inf``: none)."""
    points: list[tuple[float, Any]] = []
    t = start
    for gap in gaps:
        points += [(t, True), (t + 600.0, False)]
        if math.isfinite(gap):
            points.append((t + 600.0 + gap, True))
        t += every
    return points


# --- the samples --------------------------------------------------------------------------------


def test_no_history_tells_nothing() -> None:
    assert evidence(History(), 0.0, NOW) == Evidence(0, 0, None, 0.0)
    assert evidence(history(()), 120.0, NOW) == Evidence(0, 0, None, 120.0)


def test_a_return_is_the_next_on_less_vts_delay() -> None:
    """The "off" at 600 s, the "on" 150 s later with VT's delay of 120 s: the rooms called again
    30 s after the "off"."""
    found = evidence(history(offs([150.0])), 120.0, NOW)
    assert (found.samples, found.returns, found.percentile_s) == (1, 1, 30.0)
    assert found.share == 1.0


def test_an_on_sooner_than_vts_delay_is_a_return_of_0() -> None:
    found = evidence(history(offs([40.0])), 120.0, NOW)
    assert (found.samples, found.returns, found.percentile_s) == (1, 1, 0.0)


@pytest.mark.parametrize(("gap", "returns"), [(180.0, 1), (180.5, 0), (3000.0, 0)])
def test_a_return_within_3_minutes_counts(gap: float, returns: int) -> None:
    """Without a delay: back within 180 s is a return; later, a true stop — a sample all the
    same."""
    found = evidence(history(offs([gap])), 0.0, NOW)
    assert (found.samples, found.returns) == (1, returns)


def test_an_off_without_a_next_on_is_a_true_stop_once_long_enough() -> None:
    """No "on" after the "off": a true stop once the helper was off longer than VT's delay and
    the window; before that, too recent to tell."""
    off = NOW - 1000.0
    called = [(off - 600.0, True), (off, False)]
    assert evidence(history(called), 120.0, NOW).samples == 1
    assert evidence(history(called), 0.0, off + 180.0).samples == 0  # too recent
    assert evidence(history(called), 0.0, off + 181.0) == Evidence(1, 0, None, 0.0)


@pytest.mark.parametrize("unknown", [None, "unavailable", 1, math.nan])
def test_the_helper_unknown_after_an_off(unknown: Any) -> None:
    """Negative: the helper unknown (or no flag: mixed-up input) after the "off" — before the
    window ends, nothing is told; after it, the helper was known off long enough: a true stop."""
    soon = [(0.0, True), (NOW - 3000.0, False), (NOW - 3000.0 + 100.0, unknown)]
    late = [(0.0, True), (NOW - 3000.0, False), (NOW - 3000.0 + 400.0, unknown)]
    assert evidence(history(soon), 120.0, NOW).samples == 0
    assert evidence(history(late), 120.0, NOW) == Evidence(1, 0, None, 120.0)


@pytest.mark.parametrize("before", [None, "on", 0])
def test_an_off_after_an_unknown_helper_is_no_sample(before: Any) -> None:
    """Negative: the helper's state before the "off" not known (or no flag) — no on → off."""
    called = [(NOW - 3000.0, before), (NOW - 2000.0, False), (NOW - 1950.0, True)]
    assert evidence(history(called), 0.0, NOW).samples == 0


def test_an_on_without_an_off_before_it_is_nothing() -> None:
    """Negative: the history starts with the helper on, or turns on from unknown."""
    assert evidence(history([(NOW - 3000.0, True)]), 0.0, NOW).samples == 0
    called = [(NOW - 3000.0, None), (NOW - 2000.0, True)]
    assert evidence(history(called), 0.0, NOW).samples == 0


@pytest.mark.parametrize(
    "flame",
    [False, None, "on", 1, math.nan],
    ids=["off", "unknown", "text", "number", "nan"],
)
def test_no_sample_where_the_flame_did_not_burn_or_is_not_known(flame: Any) -> None:
    """Negative: at the "off" the flame off, unknown or no flag (mixed-up input): no sample."""
    found = evidence(history(offs([30.0]), flame=[(0.0, flame)]), 0.0, NOW)
    assert found.samples == 0


def test_the_flame_is_read_at_the_off() -> None:
    """The flame out a second before the "off": none; lit a second before it: one."""
    called = offs([30.0])
    off = called[1][0]
    assert evidence(history(called, flame=[(0.0, True), (off - 1.0, False)]), 0.0, NOW).samples == 0
    assert evidence(history(called, flame=[(0.0, False), (off - 1.0, True)]), 0.0, NOW).samples == 1


@pytest.mark.parametrize(
    ("dhw", "ch", "has_dhw", "samples"),
    [
        (True, None, True, 0),  # hot water on: no heat flowed for the rooms
        (None, None, True, 0),  # hot water not known: no sample
        ("on", None, True, 0),  # no flag: not known
        (None, True, True, 1),  # "heating active" on: heating's burn
        (None, False, True, 0),  # "heating active" off with the flame: hot water
        (None, None, False, 1),  # a boiler without hot water
        (True, None, False, 1),  # a stray signal on a boiler without hot water
        (False, False, True, 1),  # its own signal first
    ],
    ids=["dhw_on", "unknown", "text", "ch_on", "ch_off", "no_dhw", "stray", "dhw_first"],
)
def test_hot_water_at_the_off(dhw: Any, ch: Any, has_dhw: bool, samples: int) -> None:
    """Negative and mixed-up: heat flowed only with hot water known not to run."""
    found = evidence(
        history(
            offs([30.0]),
            dhw=None if dhw is None else [(0.0, dhw)],
            ch=None if ch is None else [(0.0, ch)],
        ),
        0.0,
        NOW,
        has_dhw=has_dhw,
    )
    assert found.samples == samples


@pytest.mark.parametrize("delay", [None, math.nan, math.inf, -10.0, 601.0, True, "120"], ids=str)
def test_vts_delay_not_known_tells_nothing(delay: Any) -> None:
    """Negative: VT's delay not known, no finite number, negative, above VT's 600 s, or no
    number — the returns cannot be told from VT's own wait: nothing is told."""
    assert known_delay(delay) is None
    assert evidence(history(offs([30.0] * 30)), delay, NOW) == Evidence()


@pytest.mark.parametrize("delay", [0.0, 0, 120.0, 600.0])
def test_vts_delay_known(delay: float) -> None:
    assert known_delay(delay) == float(delay)


def test_the_window_is_the_last_week() -> None:
    """An "off" older than ``WINDOW_S`` is left out; so is one later than now — and an "on"
    later than now counts as not seen yet (the wall clock set back)."""
    old = offs([30.0], start=NOW - WINDOW_S - H)
    assert evidence(history(old), 0.0, NOW).samples == 0
    later = offs([30.0], start=NOW + 10.0)
    assert evidence(history(later), 0.0, NOW).samples == 0
    # The "off" before now, its "on" after it: too recent to tell at ``NOW``.
    called = [(NOW - 700.0, True), (NOW - 100.0, False), (NOW + 50.0, True)]
    assert evidence(history(called), 0.0, NOW).samples == 0


def test_duplicated_points_count_once() -> None:
    """Negative: the same value twice, or two samples at one moment, are one change."""
    called = Series([(NOW - 3000.0, True), (NOW - 2000.0, False), (NOW - 2000.0, False)])
    called.append(NOW - 1990.0, False)
    called.append(NOW - 1970.0, True)
    called.append(NOW - 1970.0, True)
    hist = History(signals={Signal.FLAME: Series([(0.0, True)])}, vt_called=called)
    found = evidence(hist, 0.0, NOW, has_dhw=False)
    assert (found.samples, found.returns, found.percentile_s) == (1, 1, 30.0)


def test_a_repeated_off_is_the_same_off() -> None:
    """Negative: points not deduplicated (a list, not a series) — "off" twice reads as one "off"
    until the next "on"."""
    from custom_components.vtherm_smart_boiler.core.off_hold import _return
    from custom_components.vtherm_smart_boiler.core.series import Sample

    called = [Sample(0.0, True), Sample(100.0, False), Sample(110.0, False), Sample(130.0, True)]
    assert _return(called, 1, 0.0, NOW) == 30.0


def test_a_gappy_history() -> None:
    """Negative: the flame unknown half the week (the plugin not running): the offs then are no
    samples; the others count."""
    called = offs([30.0] * 24)
    flame = [(0.0, True), (NOW - 12 * H - 300.0, None)]
    found = evidence(history(called, flame=flame), 0.0, NOW)
    assert found.samples == 12


# --- the length ---------------------------------------------------------------------------------


def told(returns: Iterable[float], stops: int = 0, delay: float = 0.0) -> Evidence:
    """The evidence of ``returns`` (seconds) and ``stops`` true stops."""
    gaps = [*returns, *[math.inf] * stops]
    return evidence(history(offs(gaps, start=NOW - 3 * DAY)), delay, NOW)


def test_fewer_than_20_samples_keep_the_default() -> None:
    assert target(told([20.0] * 19)) == (DEFAULT_HOLD_S, HoldSource.DEFAULT)
    assert target(Evidence()) == (DEFAULT_HOLD_S, HoldSource.DEFAULT)


def test_vts_delay_not_known_keeps_the_default() -> None:
    assert target(Evidence(30, 20, 40.0, None)) == (DEFAULT_HOLD_S, HoldSource.DEFAULT)


@pytest.mark.parametrize("delay", [0.0, 120.0], ids=["no_delay", "vts_delay"])
def test_returns_in_1_of_3_learn_the_hold(delay: float) -> None:
    """The owner's decision of 2026-12-09: returns in at least 1 in 3 of the samples — 7 of 21,
    7 of 20 — learn the hold, VT's delay or not."""
    found = told([delay + 20.0] * 7, stops=14, delay=delay)
    assert (found.samples, found.returns) == (21, 7)
    assert target(found) == (MIN_HOLD_S, HoldSource.LEARNED)
    assert target(told([delay + 50.0] * 7, stops=13, delay=delay)) == (50.0, HoldSource.LEARNED)


def test_returns_seldom_with_vts_delay_hold_nothing() -> None:
    """The owner's decision of 2026-12-09: returns in fewer than 1 in 3 — 6 of 21, none of 25 —
    with VT's activation delay above 0: no hold — VT cannot come back sooner than its delay, so
    a short hold only burns gas."""
    assert target(told([140.0] * 6, stops=15, delay=120.0)) == (NO_HOLD_S, HoldSource.NONE)
    assert target(told([], stops=25, delay=10.0)) == (NO_HOLD_S, HoldSource.NONE)


def test_returns_seldom_without_vts_delay_hold_30_s() -> None:
    """The owner's decision of 2026-12-09: returns in fewer than 1 in 3 with VT's delay 0 — VT
    may drop for a few seconds and come back: 30 s."""
    assert target(told([20.0] * 6, stops=15)) == (MIN_HOLD_S, HoldSource.MINIMUM)
    assert target(told([], stops=25)) == (MIN_HOLD_S, HoldSource.MINIMUM)
    assert target(Evidence(25, 0, None, 0.0)) == (MIN_HOLD_S, HoldSource.MINIMUM)


def test_the_length_is_the_80th_percentile_rounded_up() -> None:
    """Twenty returns of 5 to 100 s, 5 s apart: the 80th by the nearest rank is the 16th, 80 s."""
    found = told([5.0 * k for k in range(1, 21)])
    assert (found.samples, found.returns, found.percentile_s) == (20, 20, 80.0)
    assert target(found) == (80.0, HoldSource.LEARNED)
    found = told([5.0 * k + 1.0 for k in range(1, 21)])  # 81 s
    assert target(found) == (90.0, HoldSource.LEARNED)


def test_the_length_stays_within_30_and_180_s() -> None:
    assert target(told([2.0] * 25)) == (MIN_HOLD_S, HoldSource.LEARNED)
    assert target(told([5.0] * 25, delay=120.0)) == (MIN_HOLD_S, HoldSource.LEARNED)  # returns of 0
    assert target(Evidence(25, 25, 179.5, 0.0)) == (MAX_HOLD_S, HoldSource.LEARNED)


def test_vts_delay_is_taken_off_the_returns() -> None:
    """The same gaps with VT's delay of 120 s: the rooms called again 120 s sooner."""
    found = told([120.0 + 5.0 * k for k in range(1, 21)], delay=120.0)
    assert target(found) == (80.0, HoldSource.LEARNED)


def test_a_float_returns_noise_is_no_ten_seconds() -> None:
    """Moments a few microseconds apart do not round 40 s up to 50 s."""
    assert target(Evidence(20, 20, 40.0000001, 0.0)) == (40.0, HoldSource.LEARNED)


# --- how it moves -------------------------------------------------------------------------------


def test_it_moves_30_s_a_day_from_the_default() -> None:
    """From the default toward 30 s: 90, then 60, then 30 — once a day, never sooner."""
    found = told([2.0] * 25)
    hold = follow(OffHold(), found, NOW)
    assert (hold.hold_s, hold.target_s, hold.source, hold.moved_at) == (
        90.0,
        30.0,
        HoldSource.LEARNED,
        NOW,
    )
    assert follow(hold, found, NOW + DAY - 1.0).hold_s == 90.0
    hold = follow(hold, found, NOW + DAY)
    assert hold.hold_s == 60.0
    hold = follow(hold, found, NOW + 2 * DAY)
    assert hold.hold_s == 30.0
    assert follow(hold, found, NOW + 3 * DAY).hold_s == 30.0


def test_it_moves_30_s_a_day_to_no_hold() -> None:
    """Toward no hold from the default: 90, 60, 30, then none — and from a learned 50 s it
    passes 20 s on its way."""
    found = told([], stops=25, delay=120.0)
    hold = OffHold()
    seen = []
    for day in range(5):
        hold = follow(hold, found, NOW + day * DAY)
        seen.append(hold.hold_s)
    assert seen == [90.0, 60.0, 30.0, 0.0, 0.0]
    assert hold.source is HoldSource.NONE
    hold = follow(OffHold(50.0, HoldSource.LEARNED, 50.0, NOW - DAY), found, NOW)
    assert (hold.hold_s, hold_in_force(hold.hold_s)) == (20.0, 20.0)


def test_it_moves_up_too_and_one_odd_day_cannot_swing_it() -> None:
    hold = OffHold(60.0, HoldSource.LEARNED, 60.0, NOW - DAY)
    hold = follow(hold, Evidence(25, 25, 179.0, 0.0), NOW)
    assert (hold.hold_s, hold.target_s) == (90.0, 180.0)
    back = follow(hold, Evidence(25, 25, 50.0, 0.0), NOW + DAY)
    assert back.hold_s == 60.0


def test_not_due_keeps_the_hold_and_tells_the_new_evidence() -> None:
    """At a start within the day: the evidence and the length worked out anew, the hold kept
    with the rule it last moved by."""
    hold = OffHold(90.0, HoldSource.LEARNED, 30.0, NOW - H)
    found = Evidence(5, 1, 30.0, 0.0)
    after = follow(hold, found, NOW)
    assert (after.hold_s, after.moved_at, after.source) == (90.0, NOW - H, HoldSource.LEARNED)
    assert (after.target_s, after.evidence) == (DEFAULT_HOLD_S, found)
    moved = follow(after, found, NOW - H + DAY)
    assert (moved.hold_s, moved.source) == (120.0, HoldSource.DEFAULT)


def test_due() -> None:
    assert due(OffHold(), NOW)
    assert not due(OffHold(moved_at=NOW - DAY + 1.0), NOW)
    assert due(OffHold(moved_at=NOW - DAY), NOW)
    assert due(OffHold(moved_at=NOW + 10.0), NOW)  # the wall clock set back (C9)


def test_too_few_samples_move_it_back_toward_the_default() -> None:
    hold = OffHold(30.0, HoldSource.LEARNED, 30.0, NOW - DAY)
    after = follow(hold, Evidence(), NOW)
    assert (after.hold_s, after.source) == (60.0, HoldSource.DEFAULT)


# --- the hold control applies, and the store ----------------------------------------------------


@pytest.mark.parametrize(
    ("value", "applied"),
    [
        (60.0, 60.0),
        (0.0, NO_HOLD_S),
        (20.0, 20.0),  # on its way to no hold, 30 s a day
        (-5.0, NO_HOLD_S),
        (1000.0, MAX_HOLD_S),
        (math.nan, DEFAULT_HOLD_S),
        (math.inf, DEFAULT_HOLD_S),
        (None, DEFAULT_HOLD_S),
        (True, DEFAULT_HOLD_S),
        ("60", DEFAULT_HOLD_S),
    ],
    ids=str,
)
def test_the_hold_control_applies(value: Any, applied: float) -> None:
    """Negative: mixed-up input never holds longer than 180 s, nor less than nothing; no finite
    number holds the default."""
    assert hold_in_force(value) == applied


def test_the_store_keeps_the_hold() -> None:
    hold = OffHold(90.0, HoldSource.MINIMUM, 30.0, NOW, Evidence(30, 1, 10.0, 0.0))
    stored = hold.to_stored()
    assert stored == {"hold_s": 90.0, "source": "minimum", "target_s": 30.0, "moved_at": NOW}
    assert OffHold.from_stored(stored) == OffHold(90.0, HoldSource.MINIMUM, 30.0, NOW)
    assert OffHold.from_stored(OffHold().to_stored()) == OffHold()
    never = {"hold_s": 90.0, "source": "learned", "target_s": 30.0}  # never moved: due at once
    assert OffHold.from_stored(never) == OffHold(90.0, HoldSource.LEARNED, 30.0, None)
    none = OffHold(0.0, HoldSource.NONE, 0.0, NOW)
    assert OffHold.from_stored(none.to_stored()) == none


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        "90",
        {},
        {"hold_s": -1.0, "source": "learned", "target_s": 30.0, "moved_at": NOW},
        {"hold_s": 90.0, "source": "learned", "target_s": 181.0, "moved_at": NOW},
        {"hold_s": 900.0, "source": "learned", "target_s": 30.0, "moved_at": NOW},
        {"hold_s": math.nan, "source": "learned", "target_s": 30.0, "moved_at": NOW},
        {"hold_s": True, "source": "learned", "target_s": 30.0, "moved_at": NOW},
        {"hold_s": 90.0, "source": "guessed", "target_s": 30.0, "moved_at": NOW},
        {"hold_s": 90.0, "source": "learned", "target_s": "30", "moved_at": NOW},
        {"hold_s": 90.0, "source": "learned", "target_s": 30.0, "moved_at": math.inf},
        {"hold_s": 90.0, "source": "learned", "target_s": 30.0, "moved_at": "yesterday"},
    ],
    ids=str,
)
def test_a_damaged_store_starts_from_the_default(raw: object) -> None:
    """Negative: a stored hold that cannot be read is the default, never a hold outside its
    bounds."""
    assert OffHold.from_stored(raw) == OffHold()
