"""W32, step 1b (R8, point 3): the lowest water's suggestion speaks of the main curve and judges it
only by the hours when the main curve's water was given, and by its rooms.

A house with one water: every value and text as before. A house with more: a burn counts only
where the history says the main curve's water (or, where another device sets the water, the
device's own) was given throughout it; a room of another circuit does not throttle it; nothing is
said with too few such hours. Whose water it was is the history's ``water``.
"""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.lowest_water import (
    LowestWaterSuggestion,
    SetpointSource,
    SuggestionContext,
    SuggestionState,
    WaterSetBy,
    suggest_lowest_water,
)
from custom_components.vtherm_smart_boiler.core.parameters import ParameterSet
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    HouseWaters,
)

from .test_lowest_water import NOW, OPTIONS, ZONE, Plant

BATH = "climate.bath"
FLOOR = "floor"
TWO = HouseWaters((MAIN_GROUP, FLOOR), (frozenset(), frozenset({BATH})), MAIN_GROUP)
MAIN = (MAIN_GROUP,)
PLUGIN = SuggestionContext(set_by=WaterSetBy.PLUGIN, lowest=20.0, caps=(70.0,), waters=TWO)
PLUGIN_ONE = SuggestionContext(set_by=WaterSetBy.PLUGIN, lowest=20.0, caps=(70.0,))
DEVICE = SuggestionContext(set_by=WaterSetBy.DEVICE, caps=(70.0,), waters=TWO)


class Past:
    """A plant whose burns are labelled with whose water they were: ``burns`` puts the label in
    the history's ``water`` just before each burn, and keeps it to the next label."""

    def __init__(self) -> None:
        self.plant = Plant()
        self.water: Series[tuple[str, ...]] = Series()

    def burns(
        self,
        count: int,
        minutes: float,
        whose: tuple[str, ...] | None = MAIN,
        *,
        changes_to: tuple[str, ...] | None | str = "stays",
        **kw: object,
    ) -> None:
        for _ in range(count):
            start = self.plant.t
            self.water.append(start - 5.0, whose)
            if changes_to != "stays":
                self.water.append(start + 60.0, changes_to)  # type: ignore[arg-type]
            self.plant.burn(minutes, **kw)

    def history(self, **kw: bool) -> History:
        history = self.plant.history(**kw)
        history.water = self.water
        return history


def suggest(
    past: Past,
    context: SuggestionContext = PLUGIN,
    *,
    drop_water: bool = False,
    **history: bool,
) -> LowestWaterSuggestion:
    found = past.history(**history)
    if drop_water:
        found.water = Series()
    return suggest_lowest_water(
        found, SetpointSource.CH_SETPOINT, NOW, ParameterSet(), OPTIONS, context
    )


# --- a house with one water: as before ------------------------------------------------------------


def test_a_house_with_one_water_gives_the_same_suggestion_whatever_the_history_says() -> None:
    """Value for value: the same burns, with the water's history absent, present as the main
    curve's, or present as nobody's / unknown, give the one answer — the group not named."""
    past = Past()
    past.burns(21, 3, MAIN)
    past.burns(9, 25, None)  # not known whose: a house with one water counts them
    with_water = suggest(past, PLUGIN_ONE)
    assert with_water == suggest(past, PLUGIN_ONE, drop_water=True)
    assert with_water.state is SuggestionState.SUGGESTION
    assert (with_water.value, with_water.counted, with_water.short) == (22.0, 30, 21)
    assert with_water.group is None
    assert with_water.set_by is WaterSetBy.PLUGIN


def test_a_house_with_one_water_leaves_out_the_hours_of_a_circuit_since_removed() -> None:
    """A history that names a circuit the settings no longer have: those hours are not the main
    curve's; the rest count."""
    past = Past()
    past.burns(20, 3, MAIN)
    past.burns(10, 3, ("removed",))
    found = suggest(past, PLUGIN_ONE)
    assert found.counted == 20


def test_without_a_house_the_context_means_one_water() -> None:
    assert SuggestionContext().waters == ONE_WATER


# --- the main curve's hours: a house with several ------------------------------------------------


def test_with_several_waters_the_suggestion_is_of_the_main_curves_hours_and_says_so() -> None:
    past = Past()
    past.burns(21, 3, MAIN)
    past.burns(9, 25, MAIN)
    found = suggest(past)
    assert found.state is SuggestionState.SUGGESTION
    assert (found.value, found.counted, found.short) == (22.0, 30, 21)
    assert found.group == MAIN_GROUP
    assert found.set_by is WaterSetBy.PLUGIN


def test_burns_on_another_circuits_water_do_not_count() -> None:
    """Short burns on the floor's own water say nothing of the main curve: 15 short burns on the
    main curve and 15 on the floor's water are 15 counted (too few), not 30."""
    past = Past()
    past.burns(15, 3, MAIN)
    past.burns(15, 3, (FLOOR,))
    found = suggest(past)
    assert found.counted == 15
    assert found.state is SuggestionState.NO_DATA
    assert found.value is None


def test_with_too_few_hours_of_the_main_curve_nothing_is_said() -> None:
    """Negative: 19 burns on the main curve — one short of the diagnosis's number — however many
    burns the floor's water made: no data, no value."""
    past = Past()
    past.burns(19, 3, MAIN)
    past.burns(40, 3, (FLOOR,))
    found = suggest(past)
    assert found.state is SuggestionState.NO_DATA
    assert (found.counted, found.value) == (19, None)


def test_the_twentieth_burn_of_the_main_curve_is_enough() -> None:
    past = Past()
    past.burns(20, 3, MAIN)
    past.burns(40, 3, (FLOOR,))
    found = suggest(past)
    assert found.state is SuggestionState.SUGGESTION
    assert found.counted == 20


def test_a_burn_where_both_circuits_call_is_the_main_curves_too() -> None:
    past = Past()
    past.burns(20, 3, (MAIN_GROUP, FLOOR))
    assert suggest(past).counted == 20


def test_a_burn_whose_water_changes_midway_is_left_out() -> None:
    """Negative: the main curve's water at its start and the floor's from a minute into it: the
    burn is not of one water, so it is no evidence for either. The same the other way round."""
    past = Past()
    past.burns(25, 3, MAIN)
    past.burns(10, 3, MAIN, changes_to=(FLOOR,))
    past.burns(10, 3, (FLOOR,), changes_to=MAIN)
    assert suggest(past).counted == 25


def test_a_burn_whose_water_becomes_unknown_midway_is_left_out() -> None:
    past = Past()
    past.burns(25, 3, MAIN)
    past.burns(10, 3, MAIN, changes_to=None)
    assert suggest(past).counted == 25


def test_a_burn_where_nobody_called_or_nothing_is_known_is_not_the_main_curves() -> None:
    """Negative: an empty set of groups (nobody) and an unknown water hold no burn for the main
    curve."""
    past = Past()
    past.burns(25, 3, MAIN)
    past.burns(10, 3, ())
    past.burns(10, 3, None)
    assert suggest(past).counted == 25


def test_an_older_history_without_the_water_leaves_the_hours_out() -> None:
    """Negative: a history from before the water was kept, in a house that has several now: no
    hour is the main curve's — no suggestion, not a guess."""
    past = Past()
    past.burns(30, 3, MAIN)
    found = suggest(past, drop_water=True)
    assert found.counted == 0
    assert found.state is SuggestionState.NO_DATA
    assert found.value is None


def test_a_water_known_only_from_later_leaves_the_earlier_burns_out() -> None:
    past = Past()
    past.burns(20, 3, MAIN)
    late = Past()
    late.plant = past.plant
    late.water = Series([(past.plant.t - 10.0, MAIN)])  # the first twenty are before it
    assert suggest(late).counted == 0


# --- the rooms: only the main curve's ---------------------------------------------------------------


def _with_a_throttled_bath(past: Past, valve: float = 0.1) -> History:
    """The bath, a room of the floor circuit, calls through every burn with its valve nearly
    shut; the living room calls with its valve open."""
    history = past.history()
    bath = ZoneSeries(BATH, calling=Series([(past.plant.begin, True)]))
    bath.valve_open = Series([(past.plant.begin, valve)])
    history.zones[BATH] = bath
    return history


def _suggest(history: History, context: SuggestionContext) -> LowestWaterSuggestion:
    return suggest_lowest_water(
        history, SetpointSource.CH_SETPOINT, NOW, ParameterSet(), OPTIONS, context
    )


def test_a_throttled_room_of_another_circuit_does_not_throttle_the_main_curve_s_burn() -> None:
    """The floor's own valve being nearly shut says nothing of the radiators' water: a room of
    the main curve that calls and is open is the evidence."""
    past = Past()
    past.burns(30, 3, MAIN)
    history = _with_a_throttled_bath(past)
    assert _suggest(history, PLUGIN).counted == 30


def test_the_main_curve_s_own_throttled_rooms_still_leave_the_burn_out() -> None:
    """Negative: every room of the main curve throttled (and the floor's too): throttled
    emitters, not the water's floor — nothing counted."""
    past = Past()
    past.burns(30, 3, MAIN, valve=0.1)
    history = _with_a_throttled_bath(past)
    assert _suggest(history, PLUGIN).counted == 0
    assert _suggest(history, PLUGIN_ONE).counted == 0


def test_a_room_the_main_curve_does_not_hold_cannot_open_its_burn_either() -> None:
    """Negative: the bath open does not rescue a burn of the main curve whose own rooms are
    throttled."""
    past = Past()
    past.burns(30, 3, MAIN, valve=0.1)
    history = _with_a_throttled_bath(past, valve=1.0)
    assert _suggest(history, PLUGIN).counted == 0
    assert _suggest(history, PLUGIN_ONE).counted == 30  # one water: every room counts


# --- where another device sets the water -----------------------------------------------------------


def test_where_a_device_sets_the_water_its_own_hours_count() -> None:
    """The suggestion for a boiler's own curve: burns while control did not hold the boiler
    (the device's water) and only those; it names no group."""
    past = Past()
    past.burns(20, 3, (DEVICE_WATER,))
    past.burns(20, 3, MAIN)
    found = suggest(past, DEVICE)
    assert found.set_by is WaterSetBy.DEVICE
    assert found.group is None
    assert found.counted == 20


def test_where_a_device_sets_the_water_a_burn_on_the_plugin_s_water_does_not_count() -> None:
    past = Past()
    past.burns(20, 3, MAIN)
    past.burns(5, 3, (FLOOR,))
    assert suggest(past, DEVICE).counted == 0


def test_where_a_device_sets_the_water_an_unknown_history_leaves_the_hours_out() -> None:
    past = Past()
    past.burns(30, 3, (DEVICE_WATER,))
    assert suggest(past, DEVICE, drop_water=True).counted == 0


def test_where_a_device_sets_the_water_in_a_house_with_one_water_nothing_changes() -> None:
    """The device's reference is the lowest setpoint among its burns, as before."""
    context = SuggestionContext(set_by=WaterSetBy.DEVICE, caps=(70.0,))
    past = Past()
    past.burns(30, 3, None)
    found = suggest(past, context)
    assert found.counted == 30
    assert found.group is None


@pytest.mark.parametrize("context", [PLUGIN, DEVICE], ids=["plugin", "device"])
def test_nothing_heating_is_still_not_applicable_whatever_the_water(
    context: SuggestionContext,
) -> None:
    """Negative: a stand-alone gateway handed back: no suggestion, whose water ever."""
    from dataclasses import replace

    past = Past()
    past.burns(30, 3, MAIN)
    found = suggest(past, replace(context, nothing_heats=True))
    assert found.state is SuggestionState.NOT_APPLICABLE
    assert found.value is None
