"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", R9; the contract
``research/2026-12-31-plan-w61/contract-wave2.md``, section 4.1): the guard of open valves' five
stored options as control reads them — their defaults, bounds and the gap between the two sums, and
what a value that cannot be used does.

Written from the plan and the contract, not from the code. The parser never raises on them and
never stops control: a missing key is its default, the switch off ignores the hidden numbers, and a
value of the wrong type, NaN, out of range or too close to the start sum leaves the guard off with
the status ``invalid`` — it holds nothing (R9). The tests read the parsed option the way control
does, through ``follow_guard``, so they do not depend on how the parser keeps the problem.
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from homeassistant.core import valid_entity_id

from custom_components.vtherm_smart_boiler import control_config
from custom_components.vtherm_smart_boiler.config_flow import CONTROL_ADVANCED_KEYS
from custom_components.vtherm_smart_boiler.control_config import (
    GUARD_DEFAULTS,
    GUARD_KEYS,
    VALVE_GUARD,
    VALVE_GUARD_OPENING_MIN,
    VALVE_GUARD_START,
    VALVE_GUARD_STOP,
    VALVE_GUARD_WAIT_MIN,
    WritePath,
    fixed_keys,
    parse_control,
    parse_valve_guard,
)
from custom_components.vtherm_smart_boiler.core.guards import WriteType
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardState,
    GuardStatus,
    follow_guard,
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
NUMBERS = (VALVE_GUARD_START, VALVE_GUARD_STOP, VALVE_GUARD_OPENING_MIN, VALVE_GUARD_WAIT_MIN)


def parsed(**keys: Any) -> Any:
    """The guard option of a control section holding ``keys`` (a key given as ``None`` is stored
    as none); ``None`` where it is off."""
    options = parse_control(OTGW | keys, RADIATORS, 65.0)
    assert options.configured
    return options.loop.control.valve_guard


def status(**keys: Any) -> GuardStatus:
    """What the parsed option is at one step with no room at all — control's view of it: off,
    invalid, or judged. Nothing here depends on how the problem is kept."""
    guard = parsed(**keys)
    return follow_guard(GuardState(), guard, (), NOW, heating=False, opening_s=0.0).status


def problem_of(**keys: Any) -> Any:
    options = parse_control(OTGW | keys, RADIATORS, 65.0)
    return options.valve_guard_problem


def on(**keys: Any) -> dict[str, Any]:
    return {VALVE_GUARD: True} | keys


# --- the keys and the defaults ---------------------------------------------------------------


def test_the_five_keys_are_the_plans() -> None:
    assert VALVE_GUARD == "valve_guard"
    assert VALVE_GUARD_START == "valve_guard_start"
    assert VALVE_GUARD_STOP == "valve_guard_stop"
    assert VALVE_GUARD_OPENING_MIN == "valve_guard_opening_min"
    assert VALVE_GUARD_WAIT_MIN == "valve_guard_wait_min"
    assert set(GUARD_KEYS) == {VALVE_GUARD, *NUMBERS}
    assert len(GUARD_KEYS) == 5


def test_the_defaults_are_off_50_25_3_and_2() -> None:
    """Principle 11: a cautious default — off —, with X 50, Y 25, T 3 minutes, W 2 minutes."""
    assert GUARD_DEFAULTS[VALVE_GUARD] is False
    assert GUARD_DEFAULTS[VALVE_GUARD_START] == 50
    assert GUARD_DEFAULTS[VALVE_GUARD_STOP] == 25
    assert GUARD_DEFAULTS[VALVE_GUARD_OPENING_MIN] == 3
    assert GUARD_DEFAULTS[VALVE_GUARD_WAIT_MIN] == 2


def test_no_key_stored_is_off_and_judges_nothing() -> None:
    """An entry from before W61 stores none of the keys: the guard is off, with no problem."""
    assert parsed() is None
    assert problem_of() is None
    assert status() is GuardStatus.OFF
    assert parse_valve_guard({}) == (None, None)


@pytest.mark.parametrize("stored", [None, False])
def test_the_switch_missing_none_or_off_is_off(stored: Any) -> None:
    assert parsed(**{VALVE_GUARD: stored}) is None
    assert problem_of(**{VALVE_GUARD: stored}) is None
    assert parse_valve_guard({VALVE_GUARD: stored}) == (None, None)


def test_the_switch_on_with_no_number_stored_runs_on_the_defaults() -> None:
    guard = parsed(**on())
    assert isinstance(guard, GuardConfig)
    assert guard.on is True
    assert (guard.start, guard.stop, guard.opening_min, guard.wait_min) == (50, 25, 3, 2)
    assert problem_of(**on()) is None
    assert status(**on()) not in (GuardStatus.OFF, GuardStatus.INVALID)


@pytest.mark.parametrize("key", NUMBERS)
def test_a_number_stored_as_none_is_its_default(key: str) -> None:
    guard = parsed(**on(**{key: None}))
    assert (guard.start, guard.stop, guard.opening_min, guard.wait_min) == (50, 25, 3, 2)
    assert problem_of(**on(**{key: None})) is None


def test_stored_numbers_are_read() -> None:
    guard = parsed(**on(**{
        VALVE_GUARD_START: 70,
        VALVE_GUARD_STOP: 30,
        VALVE_GUARD_OPENING_MIN: 5,
        VALVE_GUARD_WAIT_MIN: 10,
    }))  # fmt: skip
    assert (guard.start, guard.stop, guard.opening_min, guard.wait_min) == (70, 30, 5, 10)
    assert problem_of(**on(**{VALVE_GUARD_START: 70, VALVE_GUARD_STOP: 30})) is None


def test_a_control_section_that_is_not_configured_reads_no_guard() -> None:
    """Monitoring only: no write path, so no control loop to hold anything — the keys are kept in
    the options, unused, and nothing is judged."""
    options = parse_control(
        {VALVE_GUARD: True, VALVE_GUARD_START: "high", VALVE_GUARD_STOP: math.nan},
        RADIATORS,
        None,
    )
    assert not options.configured


# --- the bounds and the gap -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "keys",
    [
        {VALVE_GUARD_START: 20, VALVE_GUARD_STOP: 5},  # the bottom of X, the bottom of Y
        {VALVE_GUARD_START: 100, VALVE_GUARD_STOP: 90},  # the top of X; Y at X - 10
        {VALVE_GUARD_START: 100, VALVE_GUARD_STOP: 5},
        {VALVE_GUARD_START: 50, VALVE_GUARD_STOP: 40},  # Y at exactly X - 10
        {VALVE_GUARD_START: 30, VALVE_GUARD_STOP: 20},
        {VALVE_GUARD_START: 22.5, VALVE_GUARD_STOP: 10.5},  # off the step of 5: taken
        {VALVE_GUARD_OPENING_MIN: 0},  # T at the bottom: a relay counts at once
        {VALVE_GUARD_OPENING_MIN: 10},
        {VALVE_GUARD_OPENING_MIN: 2.5},  # off the step
        {VALVE_GUARD_WAIT_MIN: 1},
        {VALVE_GUARD_WAIT_MIN: 15},
        {VALVE_GUARD_WAIT_MIN: 7.5},
        {VALVE_GUARD_START: 50.0, VALVE_GUARD_STOP: 40.0},  # as floats
    ],
    ids=repr,
)
def test_a_number_inside_the_bounds_is_usable(keys: dict[str, Any]) -> None:
    assert problem_of(**on(**keys)) is None
    assert status(**on(**keys)) not in (GuardStatus.OFF, GuardStatus.INVALID)


@pytest.mark.parametrize(
    "keys",
    [
        {VALVE_GUARD_START: 19.9, VALVE_GUARD_STOP: 5},  # just under X's bottom
        {VALVE_GUARD_START: 19, VALVE_GUARD_STOP: 5},
        {VALVE_GUARD_START: 100.1, VALVE_GUARD_STOP: 25},  # just over its top
        {VALVE_GUARD_START: 150},
        {VALVE_GUARD_START: 0},
        {VALVE_GUARD_START: -50},
        {VALVE_GUARD_STOP: 4.9},  # Y under its bottom
        {VALVE_GUARD_STOP: 0},
        {VALVE_GUARD_STOP: -5},
        {VALVE_GUARD_OPENING_MIN: -0.1},
        {VALVE_GUARD_OPENING_MIN: 10.1},
        {VALVE_GUARD_OPENING_MIN: 60},  # hours mixed up with minutes
        {VALVE_GUARD_WAIT_MIN: 0.9},
        {VALVE_GUARD_WAIT_MIN: 0},
        {VALVE_GUARD_WAIT_MIN: 15.1},
        {VALVE_GUARD_WAIT_MIN: 120},
    ],
    ids=repr,
)
def test_a_number_outside_the_bounds_leaves_the_guard_invalid(keys: dict[str, Any]) -> None:
    """R9: the guard holds nothing, control is not stopped, a problem is named."""
    assert status(**on(**keys)) is GuardStatus.INVALID
    assert problem_of(**on(**keys)) is not None


@pytest.mark.parametrize(
    ("start", "stop", "usable"),
    [
        (50, 40, True),  # X - 10
        (50, 41, False),  # X - 9
        (50, 45, False),
        (50, 49, False),
        (50, 50, False),  # Y equal to X
        (50, 60, False),  # Y above X
        (50, 100, False),
        (20, 10, True),  # X at the bottom: Y at most 10
        (20, 5, True),
        (20, 11, False),
        (25, 15, True),
        (25, 16, False),
        (100, 90, True),
        (100, 91, False),
    ],
)
def test_y_must_be_at_least_ten_below_x(start: float, stop: float, usable: bool) -> None:
    """The plan's "Settled" point 1: Y at most X - 10, so also never equal to X or above it."""
    keys = on(**{VALVE_GUARD_START: start, VALVE_GUARD_STOP: stop})
    assert (status(**keys) is GuardStatus.INVALID) is (not usable)
    assert (problem_of(**keys) is None) is usable


def test_the_default_y_is_checked_against_a_lower_stored_x() -> None:
    """Only X is stored and lowered: Y falls back to its default 25, which is then above X - 10
    (X 30 allows 20): the pair is unusable — never silently mended."""
    assert status(**on(**{VALVE_GUARD_START: 30})) is GuardStatus.INVALID
    assert status(**on(**{VALVE_GUARD_START: 35})) is not GuardStatus.INVALID


def test_the_default_x_is_checked_against_a_stored_y() -> None:
    assert status(**on(**{VALVE_GUARD_STOP: 40})) is not GuardStatus.INVALID
    assert status(**on(**{VALVE_GUARD_STOP: 41})) is GuardStatus.INVALID


# --- the wrong, the missing and the mixed-up ------------------------------------------------------

WRONG = [
    "half",
    "",
    "50",  # a number as text is no number
    [50],
    {"v": 50},
    True,  # a flag is no number
    False,
    math.nan,
    math.inf,
    -math.inf,
]


@pytest.mark.parametrize("key", NUMBERS)
@pytest.mark.parametrize("value", WRONG, ids=repr)
def test_a_number_of_the_wrong_type_or_not_finite_is_unusable(key: str, value: Any) -> None:
    keys = on(**{key: value})
    assert status(**keys) is GuardStatus.INVALID
    assert problem_of(**keys) is not None


@pytest.mark.parametrize(
    "value", ["yes", "false", "true", "on", 1, 0, 2, [True], {"on": True}, math.nan]
)
def test_a_switch_of_the_wrong_type_is_unusable_never_read_as_true_or_false(value: Any) -> None:
    """A stored "false" as text or a number is not a yes or no: not read as either — the guard
    holds nothing and the repair issue names it; control runs."""
    assert status(**{VALVE_GUARD: value}) is GuardStatus.INVALID
    assert problem_of(**{VALVE_GUARD: value}) is not None
    guard, problem = parse_valve_guard({VALVE_GUARD: value})
    assert problem is not None
    assert guard is not None  # kept on: follow_guard then says invalid
    assert guard.on is True


def test_a_swapped_pair_is_unusable() -> None:
    """Y's value in X's key and the other way round."""
    keys = on(**{VALVE_GUARD_START: 25, VALVE_GUARD_STOP: 50})
    assert status(**keys) is GuardStatus.INVALID


def test_the_times_in_the_sums_keys_are_unusable() -> None:
    """T and W (3 and 2) stored in X's and Y's keys: under X's bottom."""
    keys = on(**{VALVE_GUARD_START: 3, VALVE_GUARD_STOP: 2, VALVE_GUARD_OPENING_MIN: 50})
    assert status(**keys) is GuardStatus.INVALID


def test_the_sums_in_the_times_keys_are_unusable() -> None:
    keys = on(**{VALVE_GUARD_OPENING_MIN: 50, VALVE_GUARD_WAIT_MIN: 25})
    assert status(**keys) is GuardStatus.INVALID


def test_an_unusable_value_does_not_stop_control_from_parsing() -> None:
    """The parser never raises on it and the rest of the section is read as it was."""
    options = parse_control(
        OTGW | on(**{VALVE_GUARD_START: "high", VALVE_GUARD_WAIT_MIN: math.nan}), RADIATORS, 65.0
    )
    assert options.configured
    assert options.write_type is WriteType.EXPIRING
    assert options.loop.ch_writes
    assert options.valve_guard_problem is not None


def test_a_bad_number_does_not_touch_the_cutoff_beside_it() -> None:
    """Two options, each its own problem: the cut-off is read as it stands."""
    options = parse_control(OTGW | on(**{VALVE_GUARD_START: "high"}), RADIATORS, 65.0)
    assert options.outdoor_cutoff_problem is None
    assert options.loop.control.outdoor_cutoff is not None
    assert options.loop.control.outdoor_cutoff.on is True


def test_a_bad_cutoff_does_not_touch_the_guard_beside_it() -> None:
    options = parse_control(
        OTGW | on() | {"outdoor_cutoff": True, "outdoor_cutoff_temperature": "warm"},
        RADIATORS,
        65.0,
    )
    assert options.outdoor_cutoff_problem is not None
    assert options.valve_guard_problem is None
    assert options.loop.control.valve_guard is not None


# --- the switch off -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "hidden",
    [
        {VALVE_GUARD_START: 70, VALVE_GUARD_STOP: 30},
        {VALVE_GUARD_START: 50, VALVE_GUARD_STOP: 50},  # Y equal to X
        {VALVE_GUARD_START: math.nan, VALVE_GUARD_STOP: "low"},
        {VALVE_GUARD_START: "half", VALVE_GUARD_OPENING_MIN: None},
        {VALVE_GUARD_WAIT_MIN: 99, VALVE_GUARD_OPENING_MIN: -4},
        {VALVE_GUARD_START: True, VALVE_GUARD_STOP: False},
    ],
    ids=repr,
)
def test_the_switch_off_keeps_the_hidden_numbers_unchecked(hidden: dict[str, Any]) -> None:
    """Off with bad numbers beside it: nothing is judged, no problem, the guard holds nothing."""
    keys = {VALVE_GUARD: False} | hidden
    assert parsed(**keys) is None
    assert problem_of(**keys) is None
    assert status(**keys) is GuardStatus.OFF


def test_the_same_numbers_are_unusable_once_the_switch_is_on() -> None:
    """The check is the switch's, not the numbers': with it on, Y equal to X is a problem."""
    keys = {VALVE_GUARD_START: 50, VALVE_GUARD_STOP: 50}
    assert status(**({VALVE_GUARD: False} | keys)) is GuardStatus.OFF
    assert status(**({VALVE_GUARD: True} | keys)) is GuardStatus.INVALID


# --- stray keys ------------------------------------------------------------------------------


def test_a_stray_key_of_another_name_is_never_read() -> None:
    """Keys of other names — the cut-off's, a hand edit's — are never read as the guard's."""
    guard = parsed(**on(start=90, stop=10, outdoor_cutoff_temperature=25.0))
    assert (guard.start, guard.stop) == (50, 25)


# --- the page's and the save's rules ----------------------------------------------------------


def test_the_guard_is_not_an_advanced_key() -> None:
    """The guard is not among the keys "restore defaults" resets, nor among those a save compares
    for a hand-back: a save that changes it keeps control (I23.5)."""
    assert not set(GUARD_KEYS) & set(CONTROL_ADVANCED_KEYS)
    for path in WritePath:
        for owed in (False, True):
            assert not set(GUARD_KEYS) & set(fixed_keys(path, owed=owed))


def test_the_bounds_are_the_plans() -> None:
    bounds = control_config.GUARD_BOUNDS
    assert tuple(bounds[VALVE_GUARD_START]) == (20, 100)
    assert bounds[VALVE_GUARD_STOP][0] == 5
    assert tuple(bounds[VALVE_GUARD_OPENING_MIN]) == (0, 10)
    assert tuple(bounds[VALVE_GUARD_WAIT_MIN]) == (1, 15)


# --- the rooms too small to heat alone (W66) ---------------------------------------------------
# ``docs/en/development/plans/plan-w66-small-rooms.md``, S5: a bad list or tick never puts the limit
# itself out of use: losing the boiler's protection for it would be worse.

# W67 (``plan-w67-limits-near-freezing.md``, F7): the tick "also near freezing" is gone, with no
# migration; its old key is read by nobody. The exception list takes its place: the rooms that KEEP
# the limits near freezing (none stored: every room may lift them).
SMALL_ROOMS, KEPT = "valve_guard_small_rooms", "valve_guard_frost_kept"
OLD_TICK = "valve_guard_small_frost"
BATH, WC = "climate.bath", "climate.wc"


def left_out(**keys: Any) -> bool:
    """Whether the setup tells in the log that a part of the list was left out."""
    return control_config.unusable_small_rooms(OTGW | keys)


def test_the_two_small_rooms_keys_are_their_own() -> None:
    """The five keys, their defaults and bounds stay as they are; the two are beside them."""
    assert control_config.VALVE_GUARD_SMALL_ROOMS == SMALL_ROOMS
    assert control_config.VALVE_GUARD_FROST_KEPT == KEPT
    assert not hasattr(control_config, "VALVE_GUARD_SMALL_FROST")  # the tick is gone
    assert not {SMALL_ROOMS, KEPT} & set(GUARD_KEYS)
    assert set(GUARD_DEFAULTS) == set(GUARD_KEYS)


def test_an_entry_that_stores_neither_has_no_marks_and_no_exceptions() -> None:
    """No migration: an entry from before reads as none marked and every room lifting the limits
    near freezing (no exception)."""
    guard = parsed(**on())
    assert guard.small_rooms == ()
    assert guard.frost_kept == ()
    assert guard == GuardConfig()
    assert not left_out(**on())


def test_a_stored_list_and_exception_list_are_read() -> None:
    keys = on(**{SMALL_ROOMS: [WC, BATH], KEPT: [WC]})
    guard = parsed(**keys)
    assert guard.small_rooms == (BATH, WC)  # sorted
    assert guard.frost_kept == (WC,)
    assert problem_of(**keys) is None
    assert not left_out(**keys)


@pytest.mark.parametrize("stored", [False, True, None, "off", 0, math.nan, [], "climate.bath"])
def test_the_old_tick_is_read_by_nobody(stored: Any) -> None:
    """W66's tick stored in an entry changes nothing: the marks stay, no exception appears."""
    keys = on(**{SMALL_ROOMS: [BATH], OLD_TICK: stored})
    guard = parsed(**keys)
    assert guard.small_rooms == (BATH,)
    assert guard.frost_kept == ()
    assert problem_of(**keys) is None
    assert not left_out(**keys)


@pytest.mark.parametrize(
    ("stored", "rooms", "told"),
    [
        (None, (), False),  # as a key never written
        ([], (), False),
        ("climate.bath", (), True),  # a text is no list, though it names a room
        ("", (), True),
        (7, (), True),
        (True, (), True),
        (math.nan, (), True),
        ({BATH: True}, (), True),
        ([None, BATH], (BATH,), True),
        ([7, BATH, 3.5, True], (BATH,), True),
        (["", "  ", BATH], (BATH,), True),
        ([[BATH]], (), True),
        ([{"entity_id": BATH}, WC], (WC,), True),
        ([None, 7, ""], (), True),
        ([BATH, BATH], (BATH,), False),  # twice: once, and nothing was left out
        ([WC, BATH, WC], (BATH, WC), False),
        (["sensor.bath", WC], (WC, "sensor.bath"), False),  # no room's: its mark does nothing
    ],
    ids=repr,
)
def test_a_bad_list_loses_its_marks_and_never_the_limit(
    stored: Any, rooms: tuple[str, ...], told: bool
) -> None:
    """S5: no list, no marks; an entry that is no text or blank is left out and the rest counts;
    the same twice counts once. The limit goes on with its numbers, and no problem is named."""
    keys = on(**{SMALL_ROOMS: stored, VALVE_GUARD_START: 60, VALVE_GUARD_STOP: 30})
    guard = parsed(**keys)
    assert isinstance(guard, GuardConfig)
    assert guard.on is True
    assert (guard.start, guard.stop) == (60, 30)
    assert guard.small_rooms == rooms
    assert isinstance(guard.small_rooms, tuple)  # the diagnostics redact lists and tuples
    assert problem_of(**keys) is None
    assert status(**keys) is not GuardStatus.INVALID
    assert left_out(**keys) is told


@pytest.mark.parametrize(
    "entry",
    [
        "",
        " ",
        "Bathroom",
        "bathroom",  # no dot
        "Climate.bath",
        "climate.Bath",
        " climate.bath",
        "climate.bath ",
        "climate.bath\n",
        "climate.small bath",
        "climate.small-bath",
        "climate.small__bath",
        "cli__mate.bath",
        "climate._bath",
        "climate.bath_",
        "_climate.bath",
        "climate.",
        ".bath",
        "climate.bath.two",
        "climate.łazienka",
        "climate.bath\N{SUPERSCRIPT TWO}",
        7,
        None,
        True,
        math.nan,
        ["climate.bath"],
    ],
    ids=repr,
)
def test_an_entry_home_assistant_takes_for_no_entity_id_is_left_out(entry: Any) -> None:
    """It can name no room, and the form's field would refuse it, so a form confirmed unchanged
    could not be saved. The others count; that something was left out is told."""
    assert not (isinstance(entry, str) and valid_entity_id(entry))  # the row itself
    keys = on(**{SMALL_ROOMS: [entry, WC]})
    assert parsed(**keys).small_rooms == (WC,)
    assert problem_of(**keys) is None
    assert left_out(**keys)
    assert parsed(**on(**{SMALL_ROOMS: [entry]})).small_rooms == ()


@pytest.mark.parametrize(
    "entry", ["climate.b", "climate.1", "climate.bath_2", "climate.small_bath_room", "my_hvac.x"]
)
def test_an_entry_home_assistant_takes_for_an_entity_id_counts(entry: str) -> None:
    assert valid_entity_id(entry)
    keys = on(**{SMALL_ROOMS: [entry]})
    assert parsed(**keys).small_rooms == (entry,)
    assert not left_out(**keys)


@pytest.mark.parametrize(
    ("stored", "kept"),
    [
        (None, ()),  # as never written: every room lifts the limits near freezing
        ([], ()),
        ("climate.bath", ()),  # a text is no list, though it names a room
        ("", ()),
        (7, ()),
        (True, ()),
        (math.nan, ()),
        ({BATH: True}, ()),
        ([None, BATH], (BATH,)),
        ([7, BATH, 3.5, True], (BATH,)),
        (["", "  ", BATH], (BATH,)),
        ([[BATH]], ()),
        ([WC, BATH, WC], (BATH, WC)),  # sorted, each once
        (["Bathroom", WC], (WC,)),  # no entity ID: left out
    ],
    ids=repr,
)
def test_a_bad_exception_list_loses_its_entries_and_never_the_limit(
    stored: Any, kept: tuple[str, ...]
) -> None:
    """W67 (F7): like the small list: no list, no exceptions; an entry that names no room is left
    out and the rest counts. The limit goes on with its numbers and no problem is named."""
    keys = on(**{KEPT: stored, VALVE_GUARD_START: 60, VALVE_GUARD_STOP: 30})
    guard = parsed(**keys)
    assert isinstance(guard, GuardConfig)
    assert guard.on is True
    assert (guard.start, guard.stop) == (60, 30)
    assert guard.frost_kept == kept
    assert isinstance(guard.frost_kept, tuple)  # the diagnostics redact lists and tuples
    assert problem_of(**keys) is None
    assert status(**keys) is not GuardStatus.INVALID


@pytest.mark.parametrize("switch", [None, False])
@pytest.mark.parametrize("stored", [[BATH], "climate.bath", [None, 7]], ids=repr)
def test_with_the_limit_off_neither_is_read(switch: Any, stored: Any) -> None:
    keys = {VALVE_GUARD: switch, SMALL_ROOMS: stored, KEPT: stored}
    assert parsed(**keys) is None
    assert parse_valve_guard(keys) == (None, None)
    assert not left_out(**keys)


def test_a_good_list_does_not_save_a_number_that_cannot_be_used() -> None:
    """Mixed up: the list is whole, the sums are not: the limit is invalid, as today."""
    keys = on(**{SMALL_ROOMS: [BATH], VALVE_GUARD_START: 30, VALVE_GUARD_STOP: 45})
    assert status(**keys) is GuardStatus.INVALID
    assert problem_of(**keys) is not None


def test_the_two_lists_swapped_each_keep_only_what_is_theirs() -> None:
    """Mixed up: a list under the other's key is read as that key's, and a flag as none."""
    keys = on(**{SMALL_ROOMS: False, KEPT: [BATH]})
    guard = parsed(**keys)
    assert (guard.small_rooms, guard.frost_kept) == ((), (BATH,))
    assert problem_of(**keys) is None
    keys = on(**{SMALL_ROOMS: [BATH], KEPT: True})
    guard = parsed(**keys)
    assert (guard.small_rooms, guard.frost_kept) == ((BATH,), ())


def test_the_same_room_in_both_lists_is_read_in_both() -> None:
    """Contradictory but harmless here: control (not the parser) decides what a small room that
    keeps the limits does; the parser keeps each list as it is stored."""
    guard = parsed(**on(**{SMALL_ROOMS: [BATH], KEPT: [BATH]}))
    assert guard.small_rooms == (BATH,)
    assert guard.frost_kept == (BATH,)


def test_the_small_rooms_are_no_advanced_keys_and_keep_control_at_a_save() -> None:
    """As the limit's own five: not reset by "restore defaults", no hand-back at a save."""
    assert not {SMALL_ROOMS, KEPT} & set(CONTROL_ADVANCED_KEYS)
    for path in WritePath:
        for owed in (False, True):
            assert not {SMALL_ROOMS, KEPT} & set(fixed_keys(path, owed=owed))
