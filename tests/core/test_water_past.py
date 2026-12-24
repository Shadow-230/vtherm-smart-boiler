"""W32, step 1b (R8, points 3 to 5): whose water the boiler gave, kept in the history beside the
rooms and read back after a restart; and what a house with one water and a house with several make
of it.

Core only. The rule: advice, hints and analyses that speak of the curve, the lowest water or long
burns judge only the hours when that water was given. Where the house has the main curve's water
alone, every value and text stays as it is; where it has more, a moment of which nothing is known
is nobody's.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.history import (
    History,
    history_size,
    water_from_stored,
    water_to_stored,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    HouseWaters,
)

HOUR = 3600.0
DAY = 86400.0

# A house with the main curve and the floor circuit's own water; the bath is the floor's.
TWO = HouseWaters(
    (MAIN_GROUP, "floor"),
    (frozenset(), frozenset({"climate.bath"})),
    MAIN_GROUP,
)


def water(*samples: tuple[float, tuple[str, ...] | None]) -> Series[tuple[str, ...]]:
    return Series(list(samples))


def samples(series: Series) -> list[tuple[float, Any]]:
    return [(s.t, s.value) for s in series]


# --- whose rooms ------------------------------------------------------------------------------


def test_a_room_is_the_main_curves_unless_a_circuit_lists_it() -> None:
    """The rooms no group lists belong to the one that takes the rest; a listed room is its
    group's alone."""
    assert TWO.has("floor", "climate.bath")
    assert not TWO.has(MAIN_GROUP, "climate.bath")
    assert TWO.has(MAIN_GROUP, "climate.living")
    assert not TWO.has("floor", "climate.living")


def test_a_room_on_two_circuits_is_of_both() -> None:
    both = HouseWaters(
        (MAIN_GROUP, "a", "b"),
        (frozenset(), frozenset({"climate.x"}), frozenset({"climate.x"})),
        MAIN_GROUP,
    )
    assert both.has("a", "climate.x")
    assert both.has("b", "climate.x")
    assert not both.has(MAIN_GROUP, "climate.x")


def test_without_a_catch_all_group_an_unlisted_room_is_nobodys() -> None:
    """Negative: where no group takes the rest, a room no group lists is no group's."""
    none_rest = HouseWaters(
        ("a", "b"), (frozenset({"climate.x"}), frozenset({"climate.y"})), rest=None
    )
    assert not none_rest.has("a", "climate.z")
    assert not none_rest.has("b", "climate.z")
    assert none_rest.has("a", "climate.x")


def test_a_room_of_a_group_that_does_not_exist_is_not_found() -> None:
    assert not TWO.has("gone", "climate.bath")
    assert not TWO.has("gone", "climate.living")


def test_one_water_alone_is_not_several() -> None:
    assert not ONE_WATER.several
    assert ONE_WATER.groups == (MAIN_GROUP,)
    assert not HouseWaters((MAIN_GROUP,), (frozenset(),), MAIN_GROUP).several
    assert TWO.several


# --- the hours of one water: a house with several ----------------------------------------------


def test_with_several_waters_a_stretch_is_the_holders_only_where_it_was_given_throughout() -> None:
    kept = water((0.0, (MAIN_GROUP,)), (HOUR, ("floor",)), (2 * HOUR, (MAIN_GROUP, "floor")))
    assert TWO.given(kept, MAIN_GROUP, 0.0, HOUR)
    assert not TWO.given(kept, MAIN_GROUP, 0.0, HOUR + 1.0)  # a second of the floor's water
    assert not TWO.given(kept, "floor", 0.0, HOUR)
    assert TWO.given(kept, "floor", HOUR, 2 * HOUR)
    # Both circuits call: the water is the main curve's and the floor's at once.
    assert TWO.given(kept, MAIN_GROUP, 2 * HOUR, 3 * HOUR)
    assert TWO.given(kept, "floor", 2 * HOUR, 3 * HOUR)


def test_with_several_waters_the_device_s_water_is_its_own_holder() -> None:
    kept = water((0.0, (DEVICE_WATER,)), (HOUR, (MAIN_GROUP,)))
    assert TWO.given(kept, DEVICE_WATER, 0.0, HOUR)
    assert not TWO.given(kept, MAIN_GROUP, 0.0, HOUR)
    assert not TWO.given(kept, DEVICE_WATER, 0.0, 2 * HOUR)


@pytest.mark.parametrize(
    "kept",
    [
        water(),  # an older history: nothing kept
        water((0.0, None)),  # unknown
        water((HOUR, (MAIN_GROUP,))),  # known only from later
        water((0.0, ())),  # nobody called: nobody's water
    ],
    ids=["nothing_kept", "unknown", "known_only_later", "nobody"],
)
def test_with_several_waters_what_is_not_known_is_nobody_s(kept: Series) -> None:
    """Negative: an older history without the water, a moment unknown, one before the first record
    and one where nobody called are left out — never taken for the main curve's."""
    assert not TWO.given(kept, MAIN_GROUP, 0.0, HOUR)
    assert not TWO.given(kept, DEVICE_WATER, 0.0, HOUR)
    assert not TWO.given(kept, "floor", 0.0, HOUR)


def test_a_gap_in_the_middle_of_a_stretch_leaves_it_out() -> None:
    kept = water((0.0, (MAIN_GROUP,)), (HOUR, None), (HOUR + 60.0, (MAIN_GROUP,)))
    assert TWO.given(kept, MAIN_GROUP, 0.0, HOUR)
    assert not TWO.given(kept, MAIN_GROUP, 0.0, 2 * HOUR)
    assert TWO.given(kept, MAIN_GROUP, HOUR + 60.0, 2 * HOUR)


# --- the hours of one water: a house with one ---------------------------------------------------


def test_with_one_water_an_older_history_counts_as_the_main_curves() -> None:
    """A house with the main group alone: nothing kept, an unknown moment and "nobody called" all
    count, as before the history named the water."""
    for kept in (water(), water((0.0, None)), water((0.0, ())), water((0.0, (MAIN_GROUP,)))):
        assert ONE_WATER.given(kept, MAIN_GROUP, 0.0, HOUR)


def test_with_one_water_the_device_s_hours_count_too() -> None:
    """Where another device sets the water (control off, handed back), the house still has the
    one water of the device's own curve: those hours are kept."""
    kept = water((0.0, (DEVICE_WATER,)), (HOUR, (MAIN_GROUP,)))
    assert ONE_WATER.given(kept, MAIN_GROUP, 0.0, 2 * HOUR)


def test_with_one_water_the_hours_of_a_circuit_since_removed_are_left_out() -> None:
    """Negative: the history says a circuit the settings no longer have gave the water: those
    hours are not the main curve's; a stretch that touches one is left out, one that does not,
    is kept."""
    kept = water((0.0, (MAIN_GROUP,)), (HOUR, ("removed",)), (2 * HOUR, (MAIN_GROUP,)))
    assert ONE_WATER.given(kept, MAIN_GROUP, 0.0, HOUR)
    assert not ONE_WATER.given(kept, MAIN_GROUP, 0.0, HOUR + 1.0)
    assert not ONE_WATER.given(kept, MAIN_GROUP, HOUR, 2 * HOUR)
    assert ONE_WATER.given(kept, MAIN_GROUP, 2 * HOUR, 3 * HOUR)


def test_with_one_water_a_removed_circuit_beside_the_main_curve_still_counts() -> None:
    """The main curve gave water too: the hours are its."""
    kept = water((0.0, ("removed", MAIN_GROUP)))
    assert ONE_WATER.given(kept, MAIN_GROUP, 0.0, HOUR)


# --- the history carries it --------------------------------------------------------------------


def test_the_history_copies_prepends_and_drops_the_water_with_the_rest() -> None:
    history = History(water=water((0.0, (MAIN_GROUP,)), (HOUR, ("floor",)), (3 * HOUR, None)))
    window = history.copy_window(HOUR, 2 * HOUR)
    assert samples(window.water) == [(HOUR, ("floor",))]
    history.drop_before(2 * HOUR)
    assert samples(history.water) == [(HOUR, ("floor",)), (3 * HOUR, None)]
    newer = History(water=water((10 * HOUR, (MAIN_GROUP,))))
    newer.prepend(History(water=water((HOUR, ("floor",)), (11 * HOUR, ("later",)))))
    assert samples(newer.water) == [(HOUR, ("floor",)), (10 * HOUR, (MAIN_GROUP,))]


def test_the_water_counts_in_the_size_of_the_history() -> None:
    bare = history_size(History())
    assert history_size(History(water=water((0.0, (MAIN_GROUP,)), (1.0, None)))) == bare + 2


def test_a_history_without_the_water_has_none() -> None:
    assert len(History().water) == 0
    assert History().copy_window(0.0, DAY).water.value_at(DAY / 2) is None


# --- kept in the rooms' store -------------------------------------------------------------------


def test_the_water_is_stored_and_comes_back_as_it_was() -> None:
    """Each set of groups once, the moments as text; read back, the water is what it was — the
    sets, "nobody" (the empty set), unknown — and unknown from the store's last write on."""
    kept = water(
        (100.0, (MAIN_GROUP,)),
        (200.0, ("floor",)),
        (300.0, (MAIN_GROUP, "floor")),
        (400.0, ()),
        (500.0, None),
        (600.0, (DEVICE_WATER,)),
    )
    stored = water_to_stored(kept, since=0.0, max_points=100)
    assert stored is not None
    assert isinstance(stored["at"], str)
    assert all(isinstance(group, list) for group in stored["groups"])
    back = water_from_stored(stored, since=0.0, unknown_from=700.0)
    assert back is not None
    assert samples(back) == [*samples(kept), (700.0, None)]


def test_nothing_known_is_not_stored() -> None:
    assert water_to_stored(Series(), 0.0, 100) is None
    assert water_to_stored(water((0.0, None)), 0.0, 100) is None


def test_the_store_keeps_the_hours_since_the_cut_and_the_newest_points() -> None:
    kept = water(*((float(t), (MAIN_GROUP,) if t % 2 else ("floor",)) for t in range(50)))
    cut = water_to_stored(kept, since=45.5, max_points=100)
    assert cut is not None
    back = water_from_stored(cut, since=0.0, unknown_from=60.0)
    assert back is not None
    assert [s.t for s in back] == [45.0, 46.0, 47.0, 48.0, 49.0, 60.0]  # the value holding at 45.5
    few = water_to_stored(kept, since=0.0, max_points=10)
    assert few is not None
    back = water_from_stored(few, since=0.0, unknown_from=60.0)
    assert back is not None
    assert [s.t for s in back] == [*(float(t) for t in range(40, 50)), 60.0]


def test_reading_back_drops_what_is_older_than_the_cut() -> None:
    kept = water((10.0, ("floor",)), (50.0, (MAIN_GROUP,)))
    stored = water_to_stored(kept, since=0.0, max_points=100)
    back = water_from_stored(stored, since=30.0, unknown_from=60.0)
    assert back is not None
    assert samples(back) == [(10.0, ("floor",)), (50.0, (MAIN_GROUP,)), (60.0, None)]
    later = water_from_stored(stored, since=55.0, unknown_from=60.0)
    assert later is not None
    assert samples(later) == [(50.0, (MAIN_GROUP,)), (60.0, None)]


def test_the_unknown_after_the_last_write_never_goes_back_in_time() -> None:
    """Whatever "unknown from" a caller names, the water is unknown after its last moment and
    never before it: the earlier moments are not moved."""
    stored = water_to_stored(water((100.0, ("floor",)), (200.0, (MAIN_GROUP,))), 0.0, 10)
    back = water_from_stored(stored, since=0.0, unknown_from=50.0)
    assert back is not None
    assert back.value_at(150.0) == ("floor",)
    assert back.value_at(1e9) is None
    times = [s.t for s in back]
    assert times == sorted(times)


def _stored() -> dict[str, Any]:
    stored = water_to_stored(water((100.0, ("floor",)), (200.0, (MAIN_GROUP,))), 0.0, 10)
    assert stored is not None
    return stored


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "water",
        7,
        ["groups", "at"],
        {},
        {"groups": [["floor"]]},  # no moments
        {"at": "0:0"},  # no sets
        {"groups": "floor", "at": "0:0"},  # sets of the wrong kind
        {"groups": [["floor"]], "at": 5},  # moments not text
        {"groups": [["floor"]], "at": "x:0"},  # a moment that is no number
        {"groups": [["floor"]], "at": "100:0,-5:0"},  # back in time
        {"groups": [["floor"]], "at": "100:zero"},  # a place that is no number
        {"groups": [["floor"]], "at": "100:nan"},  # not finite
        {"groups": [["floor"]], "at": "100:inf"},  # not finite
        {"groups": [["floor"]], "at": "100"},  # no place
    ],
)
def test_a_water_that_cannot_be_read_gives_nothing_and_does_not_crash(raw: object) -> None:
    """Negative: damaged, of the wrong type or of another shape — the whole is left out (``None``),
    whatever the rooms' own series are."""
    assert water_from_stored(raw, 0.0, 400.0) is None


@pytest.mark.parametrize("place", ["5", "-1", "1.5"], ids=["beyond", "negative", "fraction"])
def test_a_moment_that_names_no_set_of_groups_is_not_known(place: str) -> None:
    """Negative: a place outside the sets, a negative one or one that is no whole number: that
    moment is unknown — not a crash, not another moment's groups; the later moment is kept."""
    stored = _stored() | {"at": f"100:{place},100:0"}
    back = water_from_stored(stored, 0.0, 400.0)
    assert back is not None
    assert back.value_at(150.0) is None
    assert back.value_at(250.0) == ("floor",)


@pytest.mark.parametrize(
    "sets",
    [
        [["floor"], "main"],  # a set that is no list
        [["floor"], [1, 2]],  # groups that are no text
        [["floor"], [None]],
        [["floor"], [["nested"]]],
        [["floor"], {"main": 1}],
    ],
    ids=["set_not_list", "numbers", "none", "nested", "mapping"],
)
def test_a_set_of_groups_of_the_wrong_type_is_unknown_where_it_is_named(
    sets: list[Any],
) -> None:
    """Negative: the second set is damaged; a moment that names it is unknown, a moment that
    names the first is as it was."""
    stored = {"groups": sets, "at": "100:0,100:1"}
    back = water_from_stored(stored, 0.0, 400.0)
    assert back is not None
    assert back.value_at(150.0) == ("floor",)
    assert back.value_at(250.0) is None
    assert not TWO.given(back, MAIN_GROUP, 200.0, 300.0)


def test_a_damaged_water_leaves_those_hours_out_of_a_house_with_several() -> None:
    """The point of it all: a store that cannot be read gives an empty water, and an empty one
    gives no hour to the main curve where the house has more than one water."""
    back = water_from_stored({"groups": "x", "at": "1:0"}, 0.0, 400.0)
    assert back is None  # the caller keeps the history without it
    assert not TWO.given(Series(), MAIN_GROUP, 0.0, HOUR)
    assert ONE_WATER.given(Series(), MAIN_GROUP, 0.0, HOUR)  # a house with one: as before


def test_the_stored_water_is_plain_data() -> None:
    """Whatever is stored must survive Home Assistant's JSON store: lists and text only."""
    import json

    stored = _stored()
    assert json.loads(json.dumps(stored)) == stored
    assert not any(isinstance(v, float) and not math.isfinite(v) for v in stored["groups"])
