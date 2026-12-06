"""I19.3: hot water that never ends is no draw for control — a hot-water signal stuck on, or
"heating active" stuck off while the burner burns."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.stuck_draw import (
    STUCK_DRAW_S,
    DrawHistory,
    DrawSeen,
    burn_without_heating,
    judge_draw,
    run_start,
    signal_on,
    still_warned,
    too_long,
)

MINUTE = 60.0
HOUR = 3600.0


def series(*samples: tuple[float, Any]) -> Series[Any]:
    return Series(samples)


def signal_history(*samples: tuple[float, Any]) -> DrawHistory:
    """The hot-water signal's history; the flame and heating active not mapped."""
    return DrawHistory(series(*samples), Series(), Series())


def burn_history(flame: Series[Any], heating: Series[Any]) -> DrawHistory:
    """No hot-water signal; the flame and heating active as given."""
    return DrawHistory(Series(), flame, heating)


def test_two_hours_is_four_times_a_full_charge() -> None:
    """The owner's threshold and its arithmetic: a 200 l tank from 10 to 55 °C is about 10.5 kWh,
    about 30 min at 20 kW; 2 h is about four times that."""
    charge_wh = 200 * 45 * 1.163
    assert charge_wh == pytest.approx(10_500, rel=0.01)
    charge_s = charge_wh / 20_000 * HOUR
    assert charge_s == pytest.approx(30 * MINUTE, rel=0.05)
    assert STUCK_DRAW_S == 2 * HOUR
    assert 3.5 < STUCK_DRAW_S / charge_s < 4.5


# --- the hot-water signal ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("on_for", "dhw", "stuck"),
    [
        (HOUR + 59 * MINUTE, True, False),  # a long charge: still a draw
        (2 * HOUR, True, False),  # exactly 2 h: not longer
        (2 * HOUR + MINUTE, None, True),  # 2 h 01: no draw — unknown, the flame and CH tell
    ],
)
def test_a_signal_on_for_over_two_hours_is_no_draw(on_for: float, dhw: bool, stuck: bool) -> None:
    history = signal_history((0.0, False), (100.0, True))
    seen = judge_draw(True, None, None, 100.0 + on_for, history)
    assert seen == DrawSeen(dhw, signal_stuck=stuck)


def test_off_once_makes_it_a_draw_again() -> None:
    """The signal off once ends the run: on again, it is a draw for another 2 h."""
    history = signal_history((0.0, True), (3 * HOUR, False), (3 * HOUR + MINUTE, True))
    assert judge_draw(True, None, None, 3 * HOUR - 1, history).signal_stuck
    seen = judge_draw(True, None, None, 3 * HOUR + 2 * MINUTE, history)
    assert seen == DrawSeen(True)
    assert judge_draw(True, None, None, 5 * HOUR + 2 * MINUTE, history).signal_stuck


def test_an_unknown_stretch_is_no_break() -> None:
    """A signal that drops out now and then is still caught: unavailable is no break."""
    history = signal_history((0.0, True), (HOUR, None), (HOUR + MINUTE, True))
    assert run_start((history.signal,), signal_on, 2 * HOUR) == 0.0
    assert judge_draw(True, None, None, 2 * HOUR + MINUTE, history).signal_stuck


def test_a_run_known_only_after_unknown_starts_when_first_read_on() -> None:
    """Unknown first, then on: the run starts when it was first read on."""
    history = signal_history((0.0, False), (10.0, None), (HOUR, True))
    assert run_start((history.signal,), signal_on, 2 * HOUR) == HOUR
    assert judge_draw(True, None, None, 3 * HOUR - 1, history) == DrawSeen(True)


@pytest.mark.parametrize("flame", [True, False, None])
def test_unknown_reads_as_today(flame: bool | None) -> None:
    """The signal unknown now: as today — the flame on while heating active is off is a draw,
    else unknown; its long history judges nothing."""
    history = signal_history((0.0, True))
    seen = judge_draw(None, flame, False, 10 * HOUR, history)
    assert seen == DrawSeen(True if flame else None)


def test_without_history_the_reading_is_as_today() -> None:
    """The monitor's view: no history, no rule — on is a draw however long."""
    assert judge_draw(True, None, None, 30 * HOUR) == DrawSeen(True)
    assert judge_draw(False, True, False, 30 * HOUR) == DrawSeen(False)
    assert judge_draw(None, True, False, 30 * HOUR) == DrawSeen(True)
    assert judge_draw(None, True, True, 30 * HOUR) == DrawSeen(None)
    assert judge_draw(None, None, None, 30 * HOUR) == DrawSeen(None)


def test_a_stuck_signal_leaves_the_flame_and_heating_active_to_tell() -> None:
    """Stuck on: a real draw is still told where heating active is mapped — the flame on while it
    is off —, and a burn for heating is no draw."""
    history = DrawHistory(
        series((0.0, True)), series((0.0, False), (5 * HOUR, True)), series((0.0, False))
    )
    seen = judge_draw(True, True, False, 5 * HOUR + 10 * MINUTE, history)
    assert seen == DrawSeen(True, signal_stuck=True)
    seen = judge_draw(True, True, True, 5 * HOUR + 10 * MINUTE, history)
    assert seen == DrawSeen(None, signal_stuck=True)


# --- heating active stuck off ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("burnt_for", "dhw", "stuck"),
    [
        (HOUR + 59 * MINUTE, True, False),
        (2 * HOUR + MINUTE, None, True),
    ],
)
def test_a_burn_read_as_hot_water_for_over_two_hours_is_no_draw(
    burnt_for: float, dhw: bool, stuck: bool
) -> None:
    """No hot-water signal: the flame on while heating active reads off is a draw — for 2 h."""
    history = burn_history(series((0.0, False), (100.0, True)), series((0.0, False)))
    seen = judge_draw(None, True, False, 100.0 + burnt_for, history)
    assert seen == DrawSeen(dhw, heating_stuck=stuck)


@pytest.mark.parametrize("ends", ["flame_off", "heating_on"])
def test_the_flame_off_or_heating_on_ends_the_burn(ends: str) -> None:
    flame = series((0.0, True))
    heating = series((0.0, False))
    if ends == "flame_off":
        flame = series((0.0, True), (HOUR, False), (HOUR + MINUTE, True))
    else:
        heating = series((0.0, False), (HOUR, True), (HOUR + MINUTE, False))
    history = burn_history(flame, heating)
    assert judge_draw(None, True, False, 3 * HOUR, history) == DrawSeen(True)
    assert judge_draw(None, True, False, 3 * HOUR + 2 * MINUTE, history).heating_stuck


def test_either_unknown_is_no_break_of_the_burn() -> None:
    history = burn_history(
        series((0.0, True), (HOUR, None), (HOUR + MINUTE, True)),
        series((0.0, False), (30 * MINUTE, None), (31 * MINUTE, False)),
    )
    assert run_start((history.flame, history.heating), burn_without_heating, 3 * HOUR) == 0.0


# --- wrong, missing and mixed-up input -------------------------------------------------------


@pytest.mark.parametrize("value", ["on", 1, 1.0, float("nan"), "unavailable"])
def test_a_value_that_is_no_flag_is_unknown(value: object) -> None:
    """Wrong: a value that is no flag in the history is unknown — never on, never a break."""
    assert signal_on([value]) is None
    history = signal_history((0.0, value))
    assert run_start((history.signal,), signal_on, 10 * HOUR) is None
    assert judge_draw(True, None, None, 10 * HOUR, history) == DrawSeen(True)
    assert burn_without_heating([value, False]) is None
    assert burn_without_heating([True, value]) is None


@pytest.mark.parametrize(
    "samples",
    [
        (),  # no history at all
        ((0.0, False),),  # the history says off: the change on is not in it yet
        ((20 * HOUR, True),),  # a sample after now
    ],
)
def test_a_history_that_does_not_show_the_run_is_as_today(samples: tuple) -> None:
    """Missing, or at odds with the reading now: a draw, as today."""
    history = signal_history(*samples)
    assert judge_draw(True, None, None, 10 * HOUR, history) == DrawSeen(True)


def test_hot_water_and_heating_both_on_read_as_hot_water() -> None:
    """Contradictory: the hot-water signal wins while it is known and not stuck, as today."""
    history = DrawHistory(series((0.0, True)), series((0.0, True)), series((0.0, True)))
    assert judge_draw(True, True, True, HOUR, history) == DrawSeen(True)


def test_the_flame_given_as_heating_active_is_never_a_burn_read_as_hot_water() -> None:
    """Mixed up: one series for the flame and heating active — on together, never a run."""
    flame = series((0.0, True))
    assert run_start((flame, flame), burn_without_heating, 10 * HOUR) is None


def test_the_flame_and_heating_active_swapped_still_end_the_run() -> None:
    """Swapped: heating active burning, the flame reading off — no run, no draw read."""
    history = burn_history(series((0.0, False)), series((0.0, True)))
    assert judge_draw(None, False, True, 10 * HOUR, history) == DrawSeen(None)
    assert run_start((history.flame, history.heating), burn_without_heating, 10 * HOUR) is None


def test_too_long_needs_a_start() -> None:
    assert not too_long(None, 10 * HOUR)
    assert not too_long(0.0, STUCK_DRAW_S)
    assert too_long(0.0, STUCK_DRAW_S + 1)


# --- the warning -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shown", "stuck", "reading", "clears_on", "kept"),
    [
        (False, True, True, False, True),  # raised
        (False, False, True, False, False),  # not yet
        (True, False, True, False, True),  # hot water still on: kept
        (True, False, None, False, True),  # unknown: kept
        (True, False, False, False, False),  # hot water off once: gone
        (True, False, False, True, True),  # heating active still off: kept
        (True, False, None, True, True),
        (True, False, True, True, False),  # heating active on once: gone
    ],
)
def test_the_warning_stays_until_the_signal_does_the_other_thing_once(
    shown: bool, stuck: bool, reading: bool | None, clears_on: bool, kept: bool
) -> None:
    assert still_warned(shown, stuck, reading, clears_on) is kept
