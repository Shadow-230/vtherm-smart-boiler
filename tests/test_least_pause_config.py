"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R15, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-pause.md``, B): the least pause after heating's two stored
options as control reads them — their defaults, bounds, and what a value that cannot be used does.

Written from the plan and the contract, not from the code. The parser never raises on them and
never stops control: the switch missing, none or off is no pause, the hidden minutes neither read
nor judged; the switch on with no minutes runs on 5; minutes that are no finite number, a flag,
text, or outside 3 to 10 leave the pause off with the status ``invalid`` — it holds nothing — and
``ControlOptions.least_pause_problem`` says so for the repair issue. Only the bounds count, never
the step. The form, the reader of the stored value and the repair issue share one rule
(``pause_problem``). The tests read the parsed option the way control does, through
``follow_pause``.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config_flow import CONTROL_ADVANCED_KEYS
from custom_components.vtherm_smart_boiler.control_config import (
    LEAST_PAUSE,
    LEAST_PAUSE_MIN,
    PAUSE_DEFAULTS,
    parse_control,
    parse_least_pause,
)
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
    Zone,
)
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

MAIN = Circuit("main", unmixed_underfloor=False)
RADIATORS = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,), (Zone("climate.a", "main"),))
HELPER = "input_boolean.vt_central_boiler"
OTGW = {
    "write_path": "opentherm_gw",
    "gateway_id": "otgw",
    "confirmed_entity": "sensor.otgw_control_setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 1.0},
    "vt_boiler_helper": HELPER,
}
NOW = 1_000_000.0


def options_of(**keys: Any) -> Any:
    options = parse_control(OTGW | keys, RADIATORS, 65.0)
    assert options.configured
    return options


def parsed(**keys: Any) -> Any:
    """The option of a control section holding ``keys``; ``None`` where it is off."""
    return options_of(**keys).loop.control.least_pause


def status(**keys: Any) -> PauseStatus:
    """What the parsed option is at one step, a stop a minute ago, nothing heating: off, invalid,
    or judged — control's view of it."""
    pause = parsed(**keys)
    return follow_pause(PauseState(), pause, NOW, heating=False, stopped_at=NOW - 60.0).status


def problem_of(**keys: Any) -> bool:
    return bool(options_of(**keys).least_pause_problem)


def on(**keys: Any) -> dict[str, Any]:
    return {LEAST_PAUSE: True} | keys


# --- the keys and the defaults ---------------------------------------------------------------


def test_the_keys_and_the_defaults_are_the_plans() -> None:
    assert LEAST_PAUSE == "least_pause"
    assert LEAST_PAUSE_MIN == "least_pause_min"
    assert (PAUSE_MIN_MIN, PAUSE_MAX_MIN, PAUSE_DEFAULT_MIN) == (3, 10, 5)
    assert PAUSE_DEFAULTS[LEAST_PAUSE] is False  # principle 11: a cautious default, off
    assert PAUSE_DEFAULTS[LEAST_PAUSE_MIN] == 5


def test_the_pause_is_kept_by_restore_advanced_defaults() -> None:
    """The plan: "restore advanced defaults" keeps a stored pause."""
    assert LEAST_PAUSE not in CONTROL_ADVANCED_KEYS
    assert LEAST_PAUSE_MIN not in CONTROL_ADVANCED_KEYS


def test_no_key_stored_is_off_and_judges_nothing() -> None:
    """An entry from before W4 stores none of the keys: no pause, no problem."""
    assert parsed() is None
    assert problem_of() is False
    assert status() is PauseStatus.OFF
    assert parse_least_pause({}) == (None, False)


@pytest.mark.parametrize("stored", [None, False])
def test_the_switch_none_or_off_is_off(stored: Any) -> None:
    assert parsed(**{LEAST_PAUSE: stored}) is None
    assert problem_of(**{LEAST_PAUSE: stored}) is False
    assert parse_least_pause({LEAST_PAUSE: stored}) == (None, False)


def test_the_switch_on_with_no_minutes_stored_runs_on_five() -> None:
    pause = parsed(**on())
    assert isinstance(pause, PauseConfig)
    assert pause.on is True
    assert pause.minutes == 5
    assert problem_of(**on()) is False
    assert status(**on()) is PauseStatus.PAUSING


def test_minutes_stored_as_none_are_the_default() -> None:
    pause = parsed(**on(**{LEAST_PAUSE_MIN: None}))
    assert pause.minutes == 5
    assert problem_of(**on(**{LEAST_PAUSE_MIN: None})) is False


@pytest.mark.parametrize("minutes", [3, 4, 5, 7, 10, 3.0, 10.0])
def test_stored_minutes_inside_the_bounds_are_read_as_given(minutes: float) -> None:
    pause = parsed(**on(**{LEAST_PAUSE_MIN: minutes}))
    assert pause.minutes == minutes
    assert problem_of(**on(**{LEAST_PAUSE_MIN: minutes})) is False
    assert status(**on(**{LEAST_PAUSE_MIN: minutes})) is PauseStatus.PAUSING


@pytest.mark.parametrize("minutes", [3.5, 4.25, 9.99, 3.0001])
def test_minutes_off_the_forms_step_are_usable_only_the_bounds_count(minutes: float) -> None:
    assert problem_of(**on(**{LEAST_PAUSE_MIN: minutes})) is False
    assert status(**on(**{LEAST_PAUSE_MIN: minutes})) is PauseStatus.PAUSING


def test_a_control_section_that_is_not_configured_reads_no_pause() -> None:
    """Monitoring only: no write path, no control loop to hold anything — the keys are kept,
    unused, and nothing here stops the parser."""
    options = parse_control({LEAST_PAUSE: True, LEAST_PAUSE_MIN: math.nan}, RADIATORS, None)
    assert not options.configured


# --- the bounds ------------------------------------------------------------------------------

OUTSIDE = [2.99, 2.9, 2, 1, 0, -1, -5, 10.01, 10.1, 11, 15, 60, 120, 1e9, -1e9]


@pytest.mark.parametrize("minutes", OUTSIDE, ids=repr)
def test_minutes_outside_the_bounds_leave_the_pause_invalid(minutes: float) -> None:
    """The pause holds nothing, control is not stopped, a problem is named."""
    assert status(**on(**{LEAST_PAUSE_MIN: minutes})) is PauseStatus.INVALID
    assert problem_of(**on(**{LEAST_PAUSE_MIN: minutes})) is True
    assert parse_least_pause(on(**{LEAST_PAUSE_MIN: minutes}))[1] is True


# --- the wrong, the missing and the mixed-up ------------------------------------------------------

WRONG_MINUTES: list[Any] = [
    "half",
    "",
    "5",  # minutes as text are no number
    "5 min",
    [5],
    (5,),
    {"v": 5},
    set(),
    True,  # a flag is no number
    False,
    math.nan,
    math.inf,
    -math.inf,
    float("1e400"),
    10**400,  # an integer too large for a float
    -(10**400),
    b"5",
    object(),
]


def _id(value: Any) -> str:
    """Stable test ids: ``object()`` and huge integers have unstable or very long ones."""
    return f"{type(value).__name__}-{str(value)[:10]}".replace(" ", "_")


@pytest.mark.parametrize("value", WRONG_MINUTES, ids=_id)
def test_minutes_of_the_wrong_type_or_not_finite_are_unusable(value: Any) -> None:
    keys = on(**{LEAST_PAUSE_MIN: value})
    assert status(**keys) is PauseStatus.INVALID
    assert problem_of(**keys) is True
    assert pause_problem(value) is True


@pytest.mark.parametrize("value", WRONG_MINUTES, ids=_id)
def test_minutes_that_cannot_be_used_never_raise_in_the_parser_or_in_control(value: Any) -> None:
    config, problem = parse_least_pause({LEAST_PAUSE: True, LEAST_PAUSE_MIN: value})
    assert problem is True
    assert config is not None
    for heating in (True, False):
        state = follow_pause(
            PauseState(), config, NOW, heating=heating, stopped_at=None if heating else NOW - 5
        )
        assert state.status is PauseStatus.INVALID
        assert state.until is None


@pytest.mark.parametrize(
    "value",
    ["yes", "false", "true", "on", "", 1, 0, 2, [True], {"on": True}, math.nan, object()],
    ids=_id,
)
def test_a_switch_of_the_wrong_type_is_unusable_never_read_as_true_or_false(value: Any) -> None:
    """A stored "false" as text or a number is not a yes or no: not read as either — the pause
    holds nothing, the repair issue names it, control runs."""
    assert status(**{LEAST_PAUSE: value}) is PauseStatus.INVALID
    assert problem_of(**{LEAST_PAUSE: value}) is True
    config, problem = parse_least_pause({LEAST_PAUSE: value})
    assert problem is True
    assert config is not None  # kept, so that control reports ``invalid``


@pytest.mark.parametrize("value", ["yes", 1, math.nan, [True]])
def test_a_switch_of_the_wrong_type_is_unusable_whatever_the_minutes_are(value: Any) -> None:
    for minutes in (5, None, "x", math.nan, 99):
        keys = {LEAST_PAUSE: value, LEAST_PAUSE_MIN: minutes}
        assert status(**keys) is PauseStatus.INVALID
        assert problem_of(**keys) is True


@pytest.mark.parametrize(
    "hidden", [99, -4, "x", math.nan, math.inf, True, [3], {"m": 1}, None, 1e400], ids=repr
)
def test_the_switch_off_keeps_hidden_minutes_unchecked(hidden: Any) -> None:
    """Switched off, the minutes are neither read nor judged: no problem, no pause."""
    keys = {LEAST_PAUSE: False, LEAST_PAUSE_MIN: hidden}
    assert parsed(**keys) is None
    assert problem_of(**keys) is False
    assert status(**keys) is PauseStatus.OFF
    assert parse_least_pause(keys) == (None, False)
    # And where the switch is missing altogether.
    assert parse_least_pause({LEAST_PAUSE_MIN: hidden}) == (None, False)


def test_one_wrong_value_never_reads_as_the_other_options_problem() -> None:
    """The pause's problem is its own: the guard's and the cut-off's stay what they were."""
    options = options_of(**on(**{LEAST_PAUSE_MIN: 99}))
    assert options.least_pause_problem is True
    assert options.valve_guard_problem is None
    assert options.outdoor_cutoff_problem is None
    assert options.configured
    options = options_of(valve_guard=True, valve_guard_start=150)
    assert options.valve_guard_problem is not None
    assert options.least_pause_problem is False
    assert options.loop.control.least_pause is None


# --- one rule for the form, the reader and the repair ---------------------------------------


@pytest.mark.parametrize(
    "minutes", [*OUTSIDE, *WRONG_MINUTES, None, 3, 4.5, 5, 10, 2.99, 10.01], ids=_id
)
def test_the_reader_of_the_stored_value_and_the_shared_rule_agree(minutes: Any) -> None:
    """``pause_problem`` is the one rule: the parser's problem is its answer for minutes that are
    stored (none stored is the start value, which is fine)."""
    expected = False if minutes is None else pause_problem(minutes)
    assert parse_least_pause(on(**{LEAST_PAUSE_MIN: minutes}))[1] is expected
    assert problem_of(**on(**{LEAST_PAUSE_MIN: minutes})) is expected
    assert (status(**on(**{LEAST_PAUSE_MIN: minutes})) is PauseStatus.INVALID) is expected


@pytest.mark.parametrize(
    ("minutes", "problem"),
    [
        (3, False),
        (10, False),
        (2.999999, True),
        (10.000001, True),
        (None, True),  # missing: no usable length
        (math.nan, True),
        (True, True),
        ("5", True),
    ],
    ids=repr,
)
def test_the_shared_rule_on_its_own(minutes: Any, problem: bool) -> None:
    assert pause_problem(minutes) is problem


# --- what control does with it --------------------------------------------------------------


@pytest.mark.parametrize("bad", [99, "x", math.nan, True])
def test_a_pause_that_cannot_be_used_holds_nothing_for_any_stop(bad: Any) -> None:
    """Invalid holds nothing however recently heating stopped: never a pause, never an end."""
    config = parsed(**on(**{LEAST_PAUSE_MIN: bad}))
    for ago in (0.0, 1.0, 60.0, 3600.0):
        state = follow_pause(PauseState(), config, NOW, heating=False, stopped_at=NOW - ago)
        assert state.status is PauseStatus.INVALID
        assert not state.pausing
        assert state.until is None


def test_a_usable_pause_of_three_minutes_ends_at_three_minutes() -> None:
    """The stored minutes are what control waits: 3 minutes from the stop."""
    config = parsed(**on(**{LEAST_PAUSE_MIN: 3}))
    before = follow_pause(PauseState(), config, NOW, heating=False, stopped_at=NOW - 179.0)
    assert before.pausing
    assert before.until == NOW - 179.0 + 180.0
    after = follow_pause(before, config, NOW + 2.0, heating=False, stopped_at=NOW - 179.0)
    assert after.status is PauseStatus.FREE
