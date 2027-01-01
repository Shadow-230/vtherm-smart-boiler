"""W67, F7: the list of rooms that keep the limits near freezing, as it is stored and read
(``control_config.stored_frost_kept``, ``valve_guard_frost_kept``).

Written from ``docs/en/development/plans/plan-w67-limits-near-freezing.md`` (F7, "Interfaces",
"Options"), never from the code. A missing list means none: every room lifts the limits near
freezing. A stored value never puts the limit out of use: not a list, no exceptions; an entry that
is no entity ID is left out and told in the log at setup, as W66's S5 does for the marks. The
stored ``valve_guard_small_frost`` is no longer read. A rename is followed while the hold is on.
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from homeassistant.core import valid_entity_id

from custom_components.vtherm_smart_boiler import control_config
from custom_components.vtherm_smart_boiler.config_flow import CONTROL_ADVANCED_KEYS
from custom_components.vtherm_smart_boiler.control_config import (
    GUARD_KEYS,
    VALVE_GUARD,
    VALVE_GUARD_START,
    VALVE_GUARD_STOP,
    WritePath,
    fixed_keys,
    map_control_entities,
    rename_in_control,
    stored_frost_kept,
)
from custom_components.vtherm_smart_boiler.core.near_freezing import FrostWatch, lifting_rooms
from custom_components.vtherm_smart_boiler.core.valve_guard import (
    GuardConfig,
    GuardRoom,
    GuardStatus,
    Opening,
)

from .test_valve_guard_config import OTGW, on, parsed, problem_of, status

FROST_KEPT = "valve_guard_frost_kept"
SMALL_ROOMS = "valve_guard_small_rooms"
OLD_TICK = "valve_guard_small_frost"
BATH, WC, GARAGE = "climate.bath", "climate.wc", "climate.garage"


def left_out(**keys: Any) -> bool:
    """Whether the setup tells in the log that a part of a list was left out."""
    return bool(control_config.unusable_small_rooms(OTGW | keys))


# --- the key and what is gone ----------------------------------------------------------------------


def test_the_key_is_its_own_and_the_old_tick_is_gone() -> None:
    assert control_config.VALVE_GUARD_FROST_KEPT == FROST_KEPT
    assert FROST_KEPT not in GUARD_KEYS  # a list beside the limit's five, as W66's
    assert not hasattr(control_config, "VALVE_GUARD_SMALL_FROST")
    assert not hasattr(GuardConfig(), "small_frost_alone")


def test_the_list_is_no_advanced_key_and_keeps_control_at_a_save() -> None:
    """As the limit's own five: not reset by "restore defaults", no hand-back at a save."""
    assert FROST_KEPT not in CONTROL_ADVANCED_KEYS
    for path in WritePath:
        for owed in (False, True):
            assert FROST_KEPT not in fixed_keys(path, owed=owed)


# --- missing: none, every room lifts ---------------------------------------------------------------


def test_an_entry_that_stores_no_list_keeps_no_room() -> None:
    """No migration: nothing stored is none on the list, so every room lifts the limits."""
    guard = parsed(**on())
    assert guard.frost_kept == ()
    assert guard == GuardConfig()
    assert not left_out(**on())
    assert stored_frost_kept({}) == ()
    assert stored_frost_kept({FROST_KEPT: None}) == ()
    assert stored_frost_kept({FROST_KEPT: []}) == ()


def test_a_stored_list_is_read_sorted_each_room_once() -> None:
    keys = on(**{FROST_KEPT: [WC, GARAGE, BATH, WC]})
    guard = parsed(**keys)
    assert guard.frost_kept == (BATH, GARAGE, WC)
    assert isinstance(guard.frost_kept, tuple)  # the diagnostics redact lists and tuples
    assert problem_of(**keys) is None
    assert not left_out(**keys)
    assert stored_frost_kept({FROST_KEPT: [WC, GARAGE, BATH, WC]}) == (BATH, GARAGE, WC)


def test_the_list_is_read_whether_the_guard_is_on_or_not_asked() -> None:
    """``stored_frost_kept`` does not ask whether the limit is on, as ``stored_small_rooms``."""
    assert stored_frost_kept({VALVE_GUARD: False, FROST_KEPT: [BATH]}) == (BATH,)


# --- wrong: no list, junk entries, never the limit --------------------------------------------------


@pytest.mark.parametrize(
    ("stored", "rooms", "told"),
    [
        (None, (), False),  # as a key never written
        ([], (), False),
        ("climate.bath", (), True),  # a text is no list, though it names a room
        ("", (), True),
        (7, (), True),
        (True, (), True),
        (False, (), True),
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
        (["sensor.bath", WC], (WC, "sensor.bath"), False),  # no room's: the exception does nothing
    ],
    ids=repr,
)
def test_a_bad_list_loses_its_exceptions_and_never_the_limit(
    stored: Any, rooms: tuple[str, ...], told: bool
) -> None:
    """F7: not a list, no exceptions; an entry that is no text or blank is left out and the rest
    counts; the limit goes on with its numbers, and no problem is named."""
    keys = on(**{FROST_KEPT: stored, VALVE_GUARD_START: 60, VALVE_GUARD_STOP: 30})
    guard = parsed(**keys)
    assert isinstance(guard, GuardConfig)
    assert guard.on is True
    assert (guard.start, guard.stop) == (60, 30)
    assert guard.frost_kept == rooms
    assert isinstance(guard.frost_kept, tuple)
    assert problem_of(**keys) is None
    assert status(**keys) is not GuardStatus.INVALID
    assert left_out(**keys) is told


@pytest.mark.parametrize(
    "entry",
    [
        "",
        " ",
        "Garage",
        "garage",  # no dot
        "Climate.garage",
        "climate.Garage",
        " climate.garage",
        "climate.garage ",
        "climate.garage\n",
        "climate.big garage",
        "climate.big-garage",
        "climate.big__garage",
        "climate._garage",
        "climate.garage_",
        "climate.",
        ".garage",
        "climate.garage.two",
        "climate.garaż",
        7,
        None,
        True,
        math.nan,
        ["climate.garage"],
    ],
    ids=repr,
)
def test_an_entry_home_assistant_takes_for_no_entity_id_is_left_out(entry: Any) -> None:
    """It can name no room, and the form's choice would not offer it. The others count; that
    something was left out is told."""
    assert not (isinstance(entry, str) and valid_entity_id(entry))  # the row itself
    keys = on(**{FROST_KEPT: [entry, WC]})
    assert parsed(**keys).frost_kept == (WC,)
    assert problem_of(**keys) is None
    assert left_out(**keys)
    assert parsed(**on(**{FROST_KEPT: [entry]})).frost_kept == ()


@pytest.mark.parametrize("entry", ["climate.g", "climate.1", "climate.big_garage_2", "my_hvac.x"])
def test_an_entry_home_assistant_takes_for_an_entity_id_counts(entry: str) -> None:
    assert valid_entity_id(entry)
    keys = on(**{FROST_KEPT: [entry]})
    assert parsed(**keys).frost_kept == (entry,)
    assert not left_out(**keys)


@pytest.mark.parametrize("switch", [None, False])
@pytest.mark.parametrize("stored", [[BATH], "climate.bath", [None, 7]], ids=repr)
def test_with_the_limit_off_the_list_is_not_read_and_told_of_nothing(
    switch: Any, stored: Any
) -> None:
    keys = {VALVE_GUARD: switch, FROST_KEPT: stored}
    assert parsed(**keys) is None
    assert not left_out(**keys)


def test_a_good_list_does_not_save_a_number_that_cannot_be_used() -> None:
    """Mixed up: the list is whole, the sums are not: the limit is invalid, as today."""
    keys = on(**{FROST_KEPT: [BATH], VALVE_GUARD_START: 30, VALVE_GUARD_STOP: 45})
    assert status(**keys) is GuardStatus.INVALID
    assert problem_of(**keys) is not None


def test_the_two_lists_swapped_each_under_the_others_key_lose_only_themselves() -> None:
    """Small rooms under the exceptions' key and the other way: each key is read for itself."""
    keys = on(**{SMALL_ROOMS: [BATH], FROST_KEPT: [GARAGE]})
    guard = parsed(**keys)
    assert (guard.small_rooms, guard.frost_kept) == ((BATH,), (GARAGE,))
    keys = on(**{SMALL_ROOMS: False, FROST_KEPT: [GARAGE]})
    guard = parsed(**keys)
    assert (guard.small_rooms, guard.frost_kept) == ((), (GARAGE,))
    keys = on(**{SMALL_ROOMS: [BATH], FROST_KEPT: False})
    guard = parsed(**keys)
    assert (guard.small_rooms, guard.frost_kept) == ((BATH,), ())
    assert problem_of(**keys) is None


def test_a_room_in_both_lists_is_in_both() -> None:
    """A garage that is marked small and keeps the limits near freezing: nothing contradicts."""
    guard = parsed(**on(**{SMALL_ROOMS: [GARAGE], FROST_KEPT: [GARAGE]}))
    assert (guard.small_rooms, guard.frost_kept) == ((GARAGE,), (GARAGE,))


def test_the_old_tick_is_no_longer_read() -> None:
    """Nothing of W61 or W66 is released: no migration, and a stored tick changes nothing."""
    for tick in (True, False, "off", None):
        guard = parsed(**on(**{SMALL_ROOMS: [BATH], OLD_TICK: tick}))
        assert guard == GuardConfig(small_rooms=(BATH,))
        assert not left_out(**on(**{SMALL_ROOMS: [BATH], OLD_TICK: tick}))
    # Swapped under the new key, a tick is no list: none is kept.
    assert parsed(**on(**{FROST_KEPT: False})).frost_kept == ()


# --- the list is used: one read back ----------------------------------------------------------------


def test_a_room_read_from_the_list_is_not_named_to_lift() -> None:
    """End to end from the stored value to the rooms that may lift: the garage on the list, the
    bath not."""
    guard = parsed(**on(**{FROST_KEPT: [GARAGE]}))
    rooms = [
        GuardRoom(name, (Opening(f"{name}-v", percent=10.0),), asks=True) for name in (BATH, GARAGE)
    ]
    watches = {name: FrostWatch(near=True, read_at=0.0) for name in (BATH, GARAGE)}
    assert lifting_rooms(watches, guard, rooms) == (BATH,)
    assert lifting_rooms(watches, parsed(**on()), rooms) == (BATH, GARAGE)


# --- a rename is followed while the hold is on ------------------------------------------------------


def test_a_rename_is_followed_in_the_list_while_the_hold_is_on() -> None:
    section = {VALVE_GUARD: True, FROST_KEPT: [BATH, GARAGE], SMALL_ROOMS: [WC]}
    renamed = rename_in_control(section, GARAGE, "climate.cellar")
    assert renamed[FROST_KEPT] == [BATH, "climate.cellar"]
    assert renamed[SMALL_ROOMS] == [WC]  # nothing else changes
    assert section[FROST_KEPT] == [BATH, GARAGE]  # the stored section is not altered
    assert rename_in_control(section, "climate.other", "climate.x") == section


def test_every_room_of_the_list_is_visited_once_by_its_key() -> None:
    seen: list[tuple[str, str]] = []

    def visit(key: str, entity: str) -> str:
        seen.append((key, entity))
        return entity

    section = {VALVE_GUARD: True, FROST_KEPT: [BATH, GARAGE, "not an id", 7]}
    result = map_control_entities(section, visit)
    assert seen == [(FROST_KEPT, BATH), (FROST_KEPT, GARAGE)]
    assert result == section  # an entry that is no entity ID is left as it is


def test_with_the_hold_off_the_list_names_nothing_and_is_not_followed() -> None:
    section = {VALVE_GUARD: False, FROST_KEPT: [GARAGE]}
    assert rename_in_control(section, GARAGE, "climate.cellar") == section
    assert rename_in_control({FROST_KEPT: [GARAGE]}, GARAGE, "climate.cellar") == {
        FROST_KEPT: [GARAGE]
    }


@pytest.mark.parametrize("stored", ["climate.garage", 7, None, {GARAGE: 1}, True], ids=repr)
def test_a_rename_beside_a_list_that_is_no_list_does_not_raise(stored: Any) -> None:
    section = {VALVE_GUARD: True, FROST_KEPT: stored}
    assert rename_in_control(section, GARAGE, "climate.cellar") == section
