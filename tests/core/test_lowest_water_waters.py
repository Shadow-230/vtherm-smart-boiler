"""W32, step 1b (R8, point 3) and W53: the water bands speak of the main curve and are counted only
over the hours when the main curve's water was given, and by its rooms; where another device sets
the water, its own list counts the hours control did not hold the boiler.

A house with one water: both lists hold the same burns, whatever the water's history says. A house
with more: a burn counts in the main list only where the history says the main curve's water was
given throughout it — in the device list, the device's — and a room of another circuit does not
throttle it; a burn of another circuit's water, or of no known water, is counted in neither.
Whose water it was is the history's ``water``. The judgement of the two lists over days is
``suggest_lowest_water``'s.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.daily import DaySummary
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
from custom_components.vtherm_smart_boiler.core.water_bands import (
    WaterBand,
    WaterBands,
    count_water_bands,
)
from custom_components.vtherm_smart_boiler.core.water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    HouseWaters,
)

from .test_water_bands import NOW, OPTIONS, WINDOW_END, WINDOW_START, Plant

DAY = 86400.0
BATH = "climate.bath"
FLOOR = "floor"
TWO = HouseWaters((MAIN_GROUP, FLOOR), (frozenset(), frozenset({BATH})), MAIN_GROUP)
MAIN = (MAIN_GROUP,)
DEVICE_ONLY = (DEVICE_WATER,)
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
        changes_to: tuple[str, ...] | str | None = "stays",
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


def bands_of(
    past: Past,
    waters: HouseWaters = TWO,
    *,
    drop_water: bool = False,
    history: History | None = None,
    **kw: bool,
) -> WaterBands:
    found = history or past.history(**kw)
    if drop_water:
        found.water = Series()
    result = count_water_bands(found, ParameterSet(), WINDOW_START, WINDOW_END, OPTIONS, waters)
    assert result is not None
    return result


# --- a house with one water: as before ------------------------------------------------------------


def test_a_house_with_one_water_gives_the_same_bands_whatever_the_history_says() -> None:
    """Value for value: the same burns, with the water's history absent, present as the main
    curve's, or present as nobody's / unknown, give the one answer — in both lists."""
    past = Past()
    past.burns(21, 3, MAIN, setpoint=30.0)
    past.burns(9, 25, None, setpoint=30.0)  # not known whose: a house with one water counts them
    with_water = bands_of(past, ONE_WATER)
    assert with_water == bands_of(past, ONE_WATER, drop_water=True)
    assert with_water.main == (WaterBand(30, 30, 21),)
    assert with_water.device == with_water.main


def test_a_house_with_one_water_leaves_out_the_hours_of_a_circuit_since_removed() -> None:
    """A history that names a circuit the settings no longer have: those hours are not the main
    curve's; the rest count."""
    past = Past()
    past.burns(20, 3, MAIN, setpoint=30.0)
    past.burns(10, 3, ("removed",), setpoint=30.0)
    assert bands_of(past, ONE_WATER).main == (WaterBand(30, 20, 20),)


def test_without_a_house_the_context_means_one_water() -> None:
    assert SuggestionContext().waters == ONE_WATER


# --- the main curve's hours: a house with several ------------------------------------------------


def test_with_several_waters_the_main_list_is_of_the_main_curves_hours() -> None:
    past = Past()
    past.burns(21, 3, MAIN, setpoint=30.0)
    past.burns(9, 25, MAIN, setpoint=30.0)
    found = bands_of(past)
    assert found.main == (WaterBand(30, 30, 21),)
    assert found.device == ()


def test_burns_on_another_circuits_water_are_in_no_list() -> None:
    """Short burns on the floor's own water say nothing of the main curve, nor of the device's:
    15 short burns on the main curve and 15 on the floor's water are 15 counted, not 30."""
    past = Past()
    past.burns(15, 3, MAIN, setpoint=30.0)
    past.burns(15, 3, (FLOOR,), setpoint=30.0)
    found = bands_of(past)
    assert found.main == (WaterBand(30, 15, 15),)
    assert found.device == ()


def test_the_device_list_holds_the_hours_control_did_not_hold_the_boiler() -> None:
    """Where a device sets the water, its own hours are the device list's and only those; a burn
    on the plugin's water is the main list's alone."""
    past = Past()
    past.burns(20, 3, DEVICE_ONLY, setpoint=36.0)
    past.burns(20, 3, MAIN, setpoint=30.0)
    found = bands_of(past)
    assert found.device == (WaterBand(36, 20, 20),)
    assert found.main == (WaterBand(30, 20, 20),)


def test_a_burn_on_the_plugins_water_is_not_the_devices() -> None:
    past = Past()
    past.burns(20, 3, MAIN, setpoint=30.0)
    past.burns(5, 3, (FLOOR,), setpoint=30.0)
    assert bands_of(past).device == ()


def test_a_burn_where_both_circuits_call_is_the_main_curves_too() -> None:
    past = Past()
    past.burns(20, 3, (MAIN_GROUP, FLOOR), setpoint=30.0)
    assert bands_of(past).main == (WaterBand(30, 20, 20),)


def test_a_burn_whose_water_changes_midway_is_left_out() -> None:
    """Negative: the main curve's water at its start and the floor's from a minute into it: the
    burn is not of one water, so it is no evidence for either. The same the other way round."""
    past = Past()
    past.burns(25, 3, MAIN, setpoint=30.0)
    past.burns(10, 3, MAIN, changes_to=(FLOOR,), setpoint=30.0)
    past.burns(10, 3, (FLOOR,), changes_to=MAIN, setpoint=30.0)
    assert bands_of(past).main == (WaterBand(30, 25, 25),)


def test_a_burn_whose_water_becomes_unknown_midway_is_left_out() -> None:
    past = Past()
    past.burns(25, 3, MAIN, setpoint=30.0)
    past.burns(10, 3, MAIN, changes_to=None, setpoint=30.0)
    assert bands_of(past).main == (WaterBand(30, 25, 25),)


def test_a_burn_where_nobody_called_or_nothing_is_known_is_in_no_list() -> None:
    """Negative: an empty set of groups (nobody) and an unknown water hold no burn — not for the
    main curve and not for the device."""
    past = Past()
    past.burns(25, 3, MAIN, setpoint=30.0)
    past.burns(10, 3, (), setpoint=30.0)
    past.burns(10, 3, None, setpoint=30.0)
    found = bands_of(past)
    assert found.main == (WaterBand(30, 25, 25),)
    assert found.device == ()


def test_an_older_history_without_the_water_counts_no_burn_in_a_house_with_several() -> None:
    """Negative: a history from before the water was kept, in a house that has several now: no
    hour is anyone's — no bands, not a guess."""
    past = Past()
    past.burns(30, 3, MAIN, setpoint=30.0)
    past.burns(30, 3, DEVICE_ONLY, setpoint=34.0)
    found = bands_of(past, drop_water=True)
    assert found.main == ()
    assert found.device == ()


def test_a_water_known_only_from_later_leaves_the_earlier_burns_out() -> None:
    past = Past()
    past.burns(20, 3, MAIN, setpoint=30.0)
    late = Past()
    late.plant = past.plant
    late.water = Series([(past.plant.t - 10.0, MAIN)])  # the first twenty are before it
    found = bands_of(late)
    assert found.main == ()
    assert found.device == ()


# --- the rooms: only the main curve's ------------------------------------------------------------


def _with_a_throttled_bath(past: Past, valve: float = 0.1) -> History:
    """The bath, a room of the floor circuit, calls through every burn with its valve nearly
    shut; the living room calls with its valve open."""
    history = past.history()
    bath = ZoneSeries(BATH, calling=Series([(past.plant.begin, True)]))
    bath.valve_open = Series([(past.plant.begin, valve)])
    history.zones[BATH] = bath
    return history


def test_a_throttled_room_of_another_circuit_does_not_throttle_the_main_curves_burn() -> None:
    """The floor's own valve being nearly shut says nothing of the radiators' water: a room of
    the main curve that calls and is open is the evidence."""
    past = Past()
    past.burns(30, 3, MAIN, setpoint=30.0)
    history = _with_a_throttled_bath(past)
    assert bands_of(past, history=history).main == (WaterBand(30, 30, 30),)


def test_the_main_curves_own_throttled_rooms_still_keep_the_burn_from_being_short() -> None:
    """Negative: every room of the main curve throttled (and the floor's too): throttled
    emitters, not the water's floor — W54: the 30 burns are counted, as undecided, none short."""
    past = Past()
    past.burns(30, 3, MAIN, valve=0.1, setpoint=30.0)
    history = _with_a_throttled_bath(past)
    assert bands_of(past, history=history).main == (WaterBand(30, 30, 0, 30),)
    assert bands_of(past, ONE_WATER, history=history).main == (WaterBand(30, 30, 0, 30),)


def test_a_room_the_main_curve_does_not_hold_cannot_open_its_burn_either() -> None:
    """Negative: the bath open does not rescue a burn of the main curve whose own rooms are
    throttled (undecided, W54); with one water every room counts."""
    past = Past()
    past.burns(30, 3, MAIN, valve=0.1, setpoint=30.0)
    history = _with_a_throttled_bath(past, valve=1.0)
    assert bands_of(past, history=history).main == (WaterBand(30, 30, 0, 30),)
    assert bands_of(past, ONE_WATER, history=history).main == (WaterBand(30, 30, 30),)


def test_a_long_burn_is_counted_in_the_list_of_the_water_it_was_of_alone() -> None:
    """W54: a long burn of the floor's water is in no list; one of the device's water is the
    device list's alone; one of the main curve's the main list's, throttled valves or not."""
    past = Past()
    past.burns(5, 15, MAIN, setpoint=30.0, valve=0.1)
    past.burns(6, 15, (FLOOR,), setpoint=30.0)
    past.burns(7, 15, DEVICE_ONLY, setpoint=36.0, demand_ends=True)
    found = bands_of(past)
    assert found.main == (WaterBand(30, 5, 0, 0),)
    assert found.device == (WaterBand(36, 7, 0, 0),)


def test_a_long_burn_whose_water_changes_after_ten_minutes_is_still_left_out() -> None:
    """Negative: the water must be the list's holder's throughout the burn, not only through the
    judged time: a burn of 20 minutes whose water becomes the floor's or unknown at minute 15."""
    past = Past()
    past.burns(5, 20, MAIN, setpoint=30.0)
    for changes_to in ((FLOOR,), None, ()):
        start = past.plant.t
        past.water.append(start - 5.0, MAIN)
        past.water.append(start + 900.0, changes_to)
        past.plant.burn(20, setpoint=30.0)
    assert bands_of(past).main == (WaterBand(30, 5, 0, 0),)


def test_undecided_burns_follow_whose_water_it_was_too() -> None:
    """Short burns the call ended, of the floor's water, are not the main curve's undecided
    burns: 10 of each, 10 counted."""
    past = Past()
    past.burns(10, 3, MAIN, setpoint=30.0, demand_ends=True)
    past.burns(10, 3, (FLOOR,), setpoint=30.0, demand_ends=True)
    assert bands_of(past).main == (WaterBand(30, 10, 0, 10),)


# --- the judgement over days, in a house with several --------------------------------------------


def _day(days_ago: int, main: tuple[WaterBand, ...], device: tuple[WaterBand, ...]) -> DaySummary:
    start = NOW - (days_ago + 1) * DAY
    return replace(
        DaySummary.empty(start, start + DAY),
        observed_s=DAY,
        water_bands=WaterBands(main, device),
    )


def _suggest(days: list[DaySummary], context: SuggestionContext) -> LowestWaterSuggestion:
    return suggest_lowest_water(days, SetpointSource.CH_SETPOINT, (), NOW, OPTIONS, context)


def test_with_several_waters_the_plugins_suggestion_judges_the_main_list_and_says_so() -> None:
    days = [
        _day(0, (WaterBand(30, 30, 25), WaterBand(34, 30, 5)), (WaterBand(30, 30, 3),)),
    ]
    found = _suggest(days, PLUGIN)
    assert found.state is SuggestionState.SUGGESTION
    assert found.value == 32.0
    assert found.group == MAIN_GROUP
    assert found.set_by is WaterSetBy.PLUGIN
    assert (found.counted, found.short) == (30, 25)


def test_where_a_device_sets_the_water_its_own_list_is_judged_and_no_group_is_named() -> None:
    days = [_day(0, (WaterBand(30, 30, 25), WaterBand(34, 30, 5)), (WaterBand(40, 30, 28),))]
    found = _suggest(days, DEVICE)
    assert found.group is None
    assert found.set_by is WaterSetBy.DEVICE
    assert found.state is SuggestionState.SHORT_EVERYWHERE  # 40 °C alone, short
    assert found.value is None


def test_a_main_list_does_not_lend_burns_to_the_device_nor_the_other_way() -> None:
    """Negative: the device's burns are not the main curve's: where the plugin sets the water the
    device list says nothing, and where a device sets it the main list says nothing."""
    only_device = [_day(0, (), (WaterBand(30, 40, 40),))]
    assert _suggest(only_device, PLUGIN).state is SuggestionState.NO_DATA
    only_main = [_day(0, (WaterBand(30, 40, 40),), ())]
    assert _suggest(only_main, DEVICE).state is SuggestionState.NO_DATA
    assert _suggest(only_main, DEVICE).counted == 0


def test_a_house_with_one_water_names_no_group() -> None:
    days = [_day(0, (WaterBand(30, 30, 25), WaterBand(34, 30, 5)), ())]
    found = _suggest(days, PLUGIN_ONE)
    assert found.group is None
    assert found.value == 32.0


@pytest.mark.parametrize("context", [PLUGIN, DEVICE], ids=["plugin", "device"])
def test_nothing_heating_is_still_not_applicable_whatever_the_water(
    context: SuggestionContext,
) -> None:
    """Negative: a stand-alone gateway handed back: no suggestion, whose water ever."""
    days = [_day(0, (WaterBand(30, 30, 30),), (WaterBand(30, 30, 30),))]
    found = _suggest(days, replace(context, nothing_heats=True))
    assert found.state is SuggestionState.NOT_APPLICABLE
    assert found.value is None


@pytest.mark.parametrize("context", [PLUGIN, DEVICE], ids=["plugin", "device"])
def test_a_band_not_known_in_the_list_that_counts_is_undecided_whatever_the_other_list_says(
    context: SuggestionContext,
) -> None:
    """W54: the judged list's band whose burns cannot say is ``undecided``, with the group it
    speaks of; the other list's good band does not rescue it."""
    unknown = (WaterBand(30, 30, 12, 6),)
    good = (WaterBand(30, 30, 3),)
    own_first = (unknown, good) if context is PLUGIN else (good, unknown)
    found = _suggest([_day(0, *own_first)], context)
    assert found.state is SuggestionState.UNDECIDED
    assert found.value is None
    assert (found.counted, found.short, found.undecided) == (30, 12, 6)
    assert found.group == (MAIN_GROUP if context is PLUGIN else None)
