"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R15, R16, "Restart, unload, crash";
contract ``research/2026-12-31-plan-w61/contract-pause.md``, A): the least pause after heating, the
pure rule of ``core.least_times``.

Written from the plan and the contract, not from the code: the names of the contract
(``PauseConfig``, ``PauseState``, ``PauseStatus``, ``pause_problem``, ``follow_pause``,
``PAUSE_MIN_MIN`` ...), the numbers written out here so that a changed constant is caught, not
followed.

- The option off or none given holds nothing (``off``); one that cannot be used holds nothing either
  (``invalid``).
- It counts from the moment the plugin turned heating off; while the plugin heats it holds nothing
  (``free``) — it never stops a burn.
- It lasts as many minutes as the option says *now*; a stop later than now (the clock set back, a
  stored moment from the future) counts from now, so never longer than set; none, or no finite
  number, is no pause.
- ``follow_pause`` never raises.
"""

from __future__ import annotations

import math
import random
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.least_times import (
    PAUSE_DEFAULT_MIN,
    PAUSE_MAX_MIN,
    PAUSE_MIN_MIN,
    PauseConfig,
    PauseState,
    PauseStatus,
    follow_pause,
    pause_problem,
)

MIN = 60.0
T0 = 1_000_000.0  # a moment of the wall clock: the stop
YEAR = 365 * 24 * 3600.0
OFF, INVALID, FREE, PAUSING = (
    PauseStatus.OFF,
    PauseStatus.INVALID,
    PauseStatus.FREE,
    PauseStatus.PAUSING,
)


def stopped(minutes: float = 5.0, at: float = T0, config: PauseConfig | None = None) -> PauseState:
    """The state the step that turned heating off leaves."""
    return follow_pause(
        PauseState(),
        config or PauseConfig(True, minutes),
        at,
        heating=False,
        stopped_at=at,
    )


def follow(
    previous: PauseState,
    now: float,
    minutes: Any = 5.0,
    *,
    heating: bool = False,
    stop: Any = T0,
    on: bool = True,
) -> PauseState:
    return follow_pause(previous, PauseConfig(on, minutes), now, heating=heating, stopped_at=stop)


# --- the names and the numbers -------------------------------------------------------------------


def test_the_bounds_and_the_start_value_are_the_plans() -> None:
    """3 to 10 minutes, 5 when switched on (the settings' table)."""
    assert (PAUSE_MIN_MIN, PAUSE_MAX_MIN, PAUSE_DEFAULT_MIN) == (3, 10, 5)


def test_the_statuses_are_the_contracts_texts() -> None:
    assert [status.value for status in PauseStatus] == ["off", "invalid", "free", "pausing"]


def test_the_config_and_the_state_start_as_the_contract_says() -> None:
    config = PauseConfig()
    assert config.on is True
    assert config.minutes == 5
    state = PauseState()
    assert state.status is OFF
    assert state.stopped_at is None
    assert state.until is None
    assert state.pausing is False


def test_only_a_pausing_state_is_pausing() -> None:
    assert [PauseState(status).pausing for status in PauseStatus] == [False, False, False, True]


# --- pause_problem: what cannot be used -----------------------------------------------------------


@pytest.mark.parametrize("minutes", [3, 3.0, 4, 5, 5.0, 7.5, 9, 10, 10.0, 4.5, 3.001, 9.999])
def test_a_length_within_the_bounds_can_be_used_whatever_the_step(minutes: float) -> None:
    """Bounds only, never the step: the form's step of 1 is the form's."""
    assert pause_problem(minutes) is False


@pytest.mark.parametrize(
    "minutes",
    [
        2.999,
        2,
        0,
        -5,
        10.001,
        11,
        60,
        10**6,
        10**400,  # an integer no float holds
        -(10**400),
    ],
)
def test_a_length_outside_the_bounds_cannot_be_used(minutes: float) -> None:
    assert pause_problem(minutes) is True


@pytest.mark.parametrize(
    "minutes",
    [None, "", "5", "five", "5.0", math.nan, math.inf, -math.inf, True, False, [5], (5,), {}, b"5"],
    ids=[
        "none",
        "empty",
        "digits_as_text",
        "word",
        "float_as_text",
        "nan",
        "inf",
        "minus_inf",
        "true",
        "false",
        "list",
        "tuple",
        "dict",
        "bytes",
    ],
)
def test_a_length_that_is_no_finite_number_cannot_be_used(minutes: object) -> None:
    """Wrong type, missing, NaN, ±inf; a flag is no number although ``True`` is 1 in Python."""
    assert pause_problem(minutes) is True


def test_a_flag_never_passes_as_a_length_even_where_it_would_fall_inside() -> None:
    """``True == 1`` is outside 3..10 anyway; the check is the type, not the range."""
    assert pause_problem(True) is True
    assert pause_problem(False) is True


# --- off and invalid ------------------------------------------------------------------------------


@pytest.mark.parametrize("heating", [True, False])
@pytest.mark.parametrize("stop", [T0, None, math.nan, "x"])
def test_no_config_or_a_switched_off_one_holds_nothing(heating: bool, stop: Any) -> None:
    for config in (None, PauseConfig(on=False), PauseConfig(on=False, minutes=None)):
        state = follow_pause(PauseState(), config, T0, heating=heating, stopped_at=stop)
        assert state.status is OFF
        assert state.pausing is False
        assert state.until is None


def test_a_switched_off_option_is_off_even_with_unusable_minutes() -> None:
    """Hidden minutes are neither read nor judged where the switch is off."""
    for minutes in (None, math.nan, 99, "x", True):
        state = follow(PauseState(), T0 + 10, minutes, on=False)
        assert state.status is OFF


@pytest.mark.parametrize(
    "minutes",
    [None, math.nan, math.inf, -math.inf, 2, 2.999, 10.001, 11, 0, -3, "5", True, [5], 10**400],
)
def test_an_option_that_cannot_be_used_is_invalid_and_holds_nothing(minutes: Any) -> None:
    """Whatever the stop: no pause, and the status says why (the repair issue's cause)."""
    for heating in (True, False):
        state = follow(PauseState(), T0 + 10, minutes, heating=heating, stop=T0)
        assert state.status is INVALID
        assert state.pausing is False
        assert state.until is None


def test_an_invalid_option_made_valid_again_holds_from_the_stop() -> None:
    """The stored value is mended and saved: the pause that the stop asks for acts again."""
    bad = follow(PauseState(), T0 + 10, None)
    good = follow(bad, T0 + 20, 5.0)
    assert good.status is PAUSING
    assert good.until == pytest.approx(T0 + 300)


# --- the length, to the second --------------------------------------------------------------------


@pytest.mark.parametrize("minutes", [3, 5, 10])
def test_a_stop_is_waited_for_its_minutes_and_not_one_second_more(minutes: int) -> None:
    """One second before the end the pause holds, at its end and one second after it does not."""
    first = stopped(minutes)
    assert first.status is PAUSING
    assert first.stopped_at == pytest.approx(T0)
    assert first.until == pytest.approx(T0 + minutes * MIN)
    length = minutes * MIN
    state = first
    seen = {}
    for offset in (1, length / 2, length - 1, length - 0.001, length, length + 1, length + 600):
        state = follow(state, T0 + offset, minutes)
        seen[offset] = state.status
    assert seen[1] is PAUSING
    assert seen[length / 2] is PAUSING
    assert seen[length - 1] is PAUSING
    assert seen[length - 0.001] is PAUSING
    assert seen[length] is FREE
    assert seen[length + 1] is FREE
    assert seen[length + 600] is FREE


@pytest.mark.parametrize("minutes", [3, 5, 10])
def test_a_pausing_state_tells_when_it_ends_and_a_free_one_does_not(minutes: int) -> None:
    state = follow(stopped(minutes), T0 + 1, minutes)
    assert state.until == pytest.approx(T0 + minutes * MIN)
    over = follow(state, T0 + minutes * MIN + 1, minutes)
    assert over.status is FREE
    assert over.until is None


def test_the_pause_over_stays_over_while_the_same_stop_is_given() -> None:
    """One stop gives one pause: the same moment given again after its pause is no new pause."""
    state = stopped(5)
    for offset in range(0, 1000, 10):
        state = follow(state, T0 + offset, 5.0)
    assert state.status is FREE
    for offset in (1000, 5000, 50_000):
        state = follow(state, T0 + offset, 5.0)
        assert state.status is FREE


def test_a_later_stop_begins_a_pause_of_its_own() -> None:
    state = stopped(5)
    state = follow(state, T0 + 400, 5.0)
    assert state.status is FREE
    burn = follow(state, T0 + 410, 5.0, heating=True)
    assert burn.status is FREE
    again = follow(burn, T0 + 500, 5.0, stop=T0 + 500)
    assert again.status is PAUSING
    assert again.until == pytest.approx(T0 + 800)
    assert follow(again, T0 + 799, 5.0, stop=T0 + 500).status is PAUSING
    assert follow(again, T0 + 800, 5.0, stop=T0 + 500).status is FREE


def test_a_stop_of_exactly_now_begins_a_whole_pause() -> None:
    state = follow(PauseState(), T0, 5.0, stop=T0)
    assert (state.status, state.until) == (PAUSING, pytest.approx(T0 + 300))


# --- never stops a burn ---------------------------------------------------------------------------


@pytest.mark.parametrize("state", [stopped(5), PauseState(), PauseState(FREE), PauseState(INVALID)])
@pytest.mark.parametrize("stop", [T0, None, math.nan])
def test_while_the_plugin_heats_the_pause_holds_nothing(state: PauseState, stop: Any) -> None:
    """R16: a pause never stops a burn — also where the stop it counts from is still recent."""
    result = follow(state, T0 + 10, 5.0, heating=True, stop=stop)
    assert result.status is FREE
    assert result.pausing is False
    assert result.until is None


def test_a_burn_in_a_pause_is_not_stopped_by_it_and_the_stop_before_it_is_forgotten() -> None:
    """Heating goes on inside a pause's span (a hand-over, a kept "heat"): free; the old stop does
    not come back once the heating stops for a reason not given as a stop."""
    state = stopped(5)
    burn = follow(state, T0 + 20, 5.0, heating=True)
    assert burn.status is FREE
    later = follow(burn, T0 + 30, 5.0, stop=None)
    assert later.status is FREE


# --- no stop known --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "stop",
    [None, math.nan, math.inf, -math.inf, "x", "1000000", True, [T0], 10**400],
    ids=["none", "nan", "inf", "minus_inf", "text", "digits", "flag", "list", "huge_int"],
)
def test_a_stop_that_is_not_a_moment_is_no_pause(stop: Any) -> None:
    """Missing, NaN, ±inf, text, a flag: nothing is waited for — never a pause from a guess."""
    state = follow(PauseState(), T0 + 10, 5.0, stop=stop)
    assert state.status is FREE
    assert state.until is None


def test_a_stop_a_year_old_is_long_over() -> None:
    state = follow(PauseState(), T0, 5.0, stop=T0 - YEAR)
    assert state.status is FREE
    assert state.until is None


@pytest.mark.parametrize("age", [301.0, 600.0, 3600.0, 86_400.0])
def test_a_stop_older_than_its_pause_is_no_pause(age: float) -> None:
    assert follow(PauseState(), T0, 5.0, stop=T0 - age).status is FREE


@pytest.mark.parametrize("age", [0.0, 1.0, 100.0, 299.0])
def test_a_stop_within_its_pause_holds_the_rest_only(age: float) -> None:
    """The first step after a restart: the moment read from the store, ``age`` seconds old."""
    state = follow(PauseState(), T0, 5.0, stop=T0 - age)
    assert state.status is PAUSING
    assert state.until == pytest.approx(T0 - age + 300)


# --- the clock ------------------------------------------------------------------------------------


@pytest.mark.parametrize("ahead", [1.0, 299.0, 3600.0, YEAR])
def test_a_stop_later_than_now_counts_from_now_and_never_lasts_longer_than_set(
    ahead: float,
) -> None:
    """The wall clock set back, or a stored moment from the future: the pause counts from the step
    that found it — so at most as long as set."""
    state = follow(PauseState(), T0, 5.0, stop=T0 + ahead)
    assert state.status is PAUSING
    assert state.until == pytest.approx(T0 + 300)
    assert state.stopped_at is not None
    assert state.stopped_at <= T0


def test_a_stop_from_the_future_is_over_after_the_set_minutes_also_as_the_clock_catches_up() -> (
    None
):
    state = follow(PauseState(), T0, 5.0, stop=T0 + 10_000)
    for offset in (10, 100, 299):
        state = follow(state, T0 + offset, 5.0, stop=T0 + 10_000)
        assert state.status is PAUSING
    state = follow(state, T0 + 300, 5.0, stop=T0 + 10_000)
    assert state.status is FREE
    # The clock reaches the moment that was given: still over, not a second pause.
    for now in (T0 + 9_999, T0 + 10_000, T0 + 10_001, T0 + 20_000):
        state = follow(state, now, 5.0, stop=T0 + 10_000)
        assert state.status is FREE


def test_the_clock_set_back_inside_a_pause_never_lengthens_it() -> None:
    """The stop was at T0 and the clock now says T0 - 1000: counted from the step that saw it."""
    state = stopped(5)
    back = follow(state, T0 - 1000, 5.0, stop=state.stopped_at)
    assert back.status is PAUSING
    assert back.until is not None
    assert back.until <= T0 - 1000 + 300 + 1e-6
    assert follow(back, T0 - 1000 + 300, 5.0, stop=back.stopped_at).status is FREE


def test_a_stop_in_the_future_with_a_pause_off_is_still_off() -> None:
    state = follow(PauseState(), T0, 5.0, stop=T0 + 5, on=False)
    assert state.status is OFF


# --- the minutes changed in a pause: at once ------------------------------------------------------


def test_a_shorter_length_acts_at_once() -> None:
    """10 minutes at the stop, 3 set 200 seconds later: over at once, not at the tenth minute."""
    state = follow(stopped(10), T0 + 100, 10.0)
    assert state.status is PAUSING
    assert follow(state, T0 + 200, 3.0).status is FREE


def test_a_longer_length_acts_at_once() -> None:
    state = follow(stopped(3), T0 + 100, 3.0)
    longer = follow(state, T0 + 150, 10.0)
    assert longer.status is PAUSING
    assert longer.until == pytest.approx(T0 + 600)


def test_a_pause_that_was_over_is_not_opened_again_by_a_longer_length() -> None:
    """One stop gives one pause: 3 minutes are over at 200 s; 10 minutes set then do not bring it
    back — the length acts in a pause, not after it."""
    state = follow(stopped(3), T0 + 200, 3.0)
    assert state.status is FREE
    longer = follow(state, T0 + 210, 10.0)
    assert longer.status is FREE


def test_a_length_changed_to_an_unusable_one_is_invalid_at_once() -> None:
    state = follow(stopped(5), T0 + 100, 5.0)
    assert follow(state, T0 + 110, None).status is INVALID
    assert follow(state, T0 + 110, 99).status is INVALID


# --- mixed-up input: a stop beside a burn, a hand-back's None -------------------------------------


def test_heating_wins_over_a_stop_given_in_the_same_step() -> None:
    """Contradictory: heating now, and a stop of just now. Heating is the truth: nothing held."""
    state = follow(PauseState(), T0, 5.0, heating=True, stop=T0)
    assert state.status is FREE


def test_the_stop_is_forgotten_when_none_is_given_any_more() -> None:
    """A hand-back is no stop: control gives ``None`` and no pause stays."""
    state = stopped(5)
    assert follow(state, T0 + 10, 5.0, stop=None).status is FREE


# --- never raises ---------------------------------------------------------------------------------

ODD = [
    None,
    math.nan,
    math.inf,
    -math.inf,
    "x",
    True,
    False,
    0,
    -1,
    10**400,
    1e308,
    [1],
    (1,),
    b"x",
]


@pytest.mark.parametrize("now", [T0, 0.0, -5.0, math.nan, math.inf, -math.inf, 1e308, -1e308])
def test_it_never_raises_whatever_the_clock_says(now: float) -> None:
    for stop in (T0, None, math.nan, -1e308, 1e308):
        for heating in (True, False):
            for previous in (PauseState(), stopped(5), PauseState(PAUSING, T0, T0 + 300)):
                result = follow_pause(
                    previous, PauseConfig(True, 5.0), now, heating=heating, stopped_at=stop
                )
                assert isinstance(result, PauseState)
                assert result.pausing is (result.status is PAUSING)
                assert result.pausing is (result.until is not None)


def test_it_never_raises_on_any_odd_option_stop_or_previous_state() -> None:
    rng = random.Random(4)
    for _ in range(300):
        config = rng.choice(
            [None, PauseConfig(rng.choice([True, False]), rng.choice([*ODD, 3, 5, 10, 4.5]))]
        )
        previous = PauseState(
            rng.choice(list(PauseStatus)),
            rng.choice(ODD),
            rng.choice(ODD),  # type: ignore[arg-type]
        )
        result = follow_pause(
            previous,
            config,
            rng.choice([T0, T0 + 5, 0.0]),
            heating=rng.choice([True, False]),
            stopped_at=rng.choice([*ODD, T0, T0 - 100]),  # type: ignore[arg-type]
        )
        assert isinstance(result, PauseState)
        assert isinstance(result.status, PauseStatus)


def test_a_state_that_is_not_pausing_has_no_end() -> None:
    """``until`` is only there while the pause runs (the contract)."""
    rng = random.Random(7)
    for _ in range(200):
        state = follow_pause(
            rng.choice([PauseState(), stopped(5)]),
            PauseConfig(rng.choice([True, False]), rng.choice([2, 3, 5, 10, 11, None])),
            T0 + rng.uniform(-100, 1000),
            heating=rng.choice([True, False]),
            stopped_at=rng.choice([T0, None, T0 + 50]),
        )
        assert (state.until is not None) is state.pausing


def test_no_pause_is_ever_longer_than_the_bounds_allow() -> None:
    """Over random stops, clocks and lengths: the end is never more than the top length after the
    step that found the stop, and never before it."""
    rng = random.Random(11)
    for _ in range(500):
        now = T0 + rng.uniform(0, 5000)
        stop = now + rng.uniform(-2000, 2000)
        minutes = rng.uniform(3, 10)
        state = follow_pause(
            PauseState(), PauseConfig(True, minutes), now, heating=False, stopped_at=stop
        )
        if state.until is not None:
            assert state.until > now
            assert state.until - now <= PAUSE_MAX_MIN * MIN + 1e-6
            assert state.until <= min(stop, now) + minutes * MIN + 1e-6
