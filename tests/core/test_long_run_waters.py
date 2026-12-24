"""W32, step 1b (R8, point 3): a long burn is of one water. Where the house has more than one, the
run judges the rooms whose water the boiler gives now and says whose water it was; a run that
changes whose water it is midway is another run; the evidence names the water only there, so a
house with one water keeps every record as it was.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import pytest

from custom_components.vtherm_smart_boiler.core.long_run import (
    LONG_RUN_S,
    LongRun,
    LongRunClass,
    RoomLook,
    follow_long_run,
    long_run_why,
)
from custom_components.vtherm_smart_boiler.core.why import WATER_OF

MIN = 60.0
HOUR = 3600.0
COOL = LongRunClass.WATER_TOO_COOL
NAMES = {zone: f"Room {zone.upper()}" for zone in "abc"}
EMITTERS = dict.fromkeys("abc", "radiator")


def look(zone_id: str, temperature: float, short: bool = False, judged: bool = True) -> RoomLook:
    return RoomLook(zone_id, temperature, 21.0, short, judged=judged)


def rooms(*, a_judged: bool = True, b_judged: bool = True) -> list[RoomLook]:
    """Two rooms short, one fine: the shape that gives "the water is too cool"."""
    return [
        look("a", 20.0, short=True, judged=a_judged),
        look("b", 19.5, short=True, judged=b_judged),
        look("c", 21.0),
    ]


def run(
    hours: float,
    group: str | None,
    *,
    state: LongRun | None = None,
    start: float = 0.0,
    shown: Callable[[float], Sequence[RoomLook]] = lambda _now: rooms(),
) -> LongRun:
    """A look a minute for ``hours``: the flame on, the flow at its setpoint."""
    state = state or LongRun()
    for i in range(round(hours * HOUR / MIN) + 1):
        now = start + i * MIN
        state = follow_long_run(state, now, True, 45.0, 45.0, 60.0, shown(now), group=group)
    return state


# --- a house with one water ------------------------------------------------------------------------


def test_without_a_group_the_run_is_as_before() -> None:
    state = run(3.1, None)
    assert state.found is COOL
    assert state.rooms_named == ("a", "b")
    assert state.group is None


def test_without_a_group_the_evidence_names_no_water() -> None:
    state = run(3.1, None)
    why = long_run_why(state, rooms(), NAMES, EMITTERS, None)
    assert why is not None
    assert WATER_OF not in {fact.key for fact in why.facts}


# --- a house with several ------------------------------------------------------------------------


def test_a_run_of_one_water_is_judged_as_any_other_and_keeps_its_group() -> None:
    state = run(3.1, "main")
    assert state.found is COOL
    assert state.rooms_named == ("a", "b")
    assert state.group == "main"


def test_the_evidence_names_whose_water_it_was() -> None:
    state = run(3.1, "main")
    why = long_run_why(state, rooms(), NAMES, EMITTERS, None, water_of="main_curve")
    assert why is not None
    told = {fact.key: fact.value for fact in why.facts}
    assert told[WATER_OF] == "main_curve"
    other = long_run_why(state, rooms(), NAMES, EMITTERS, None, water_of="Floor")
    assert other is not None
    assert {fact.key: fact.value for fact in other.facts}[WATER_OF] == "Floor"


def test_the_rooms_of_another_water_do_not_make_the_burn_of_this_one() -> None:
    """Negative: the two short rooms are of another circuit (not judged now): the rooms judged are
    fine, so there is nothing to find — however long the flame burns."""
    state = run(4.0, "main", shown=lambda _now: rooms(a_judged=False, b_judged=False))
    assert state.found is None
    assert state.rooms_named == ()


def test_a_run_that_changes_whose_water_it_is_midway_starts_again() -> None:
    """The flame burns 2 h on the main curve's water, then on the floor's: the run of the floor's
    water began where its water began — 3.1 h in all do not make a long burn of either."""
    first = run(2.0, "main")
    assert first.found is None
    second = run(1.1, "floor", state=first, start=2.0 * HOUR + MIN)
    assert second.found is None
    assert second.group == "floor"
    assert second.burning_since == pytest.approx(2.0 * HOUR + MIN)
    assert second.burning_s == pytest.approx(1.1 * HOUR)


def test_the_floor_s_own_run_is_found_after_its_own_hours() -> None:
    first = run(2.0, "main")
    second = run(LONG_RUN_S / HOUR + 0.1, "floor", state=first, start=2.0 * HOUR + MIN)
    assert second.found is COOL
    assert second.group == "floor"
    assert second.burning_s == pytest.approx(LONG_RUN_S + 0.1 * HOUR)


def test_the_water_going_back_to_the_first_group_does_not_bring_its_hours_back() -> None:
    """Negative: main, then the floor, then the main curve again: three separate runs; none of
    the first run's hours count for the third."""
    state = run(2.5, "main")
    state = run(0.5, "floor", state=state, start=2.5 * HOUR + MIN)
    again = run(0.5, "main", state=state, start=3.0 * HOUR + 2 * MIN)
    assert again.found is None
    assert again.burning_since == pytest.approx(3.0 * HOUR + 2 * MIN)


def test_nobody_calling_is_a_change_of_water_too() -> None:
    """The group "nobody's" (an empty id) is not the main curve's: a run from one to the other
    starts again; same group again, it goes on."""
    state = run(2.0, "main")
    held = run(0.5, "main", state=state, start=2.0 * HOUR + MIN)
    assert held.burning_since == pytest.approx(0.0)
    nobody = run(0.5, "", state=state, start=2.0 * HOUR + MIN)
    assert nobody.burning_since == pytest.approx(2.0 * HOUR + MIN)
    assert nobody.group == ""


def test_the_window_watch_of_the_rooms_goes_through_a_change_of_water() -> None:
    """The rooms' watch (their targets, windows) belongs to the rooms, not to a run: it is kept
    when the run starts again."""
    first = run(0.2, "main")
    second = run(0.1, "floor", state=first, start=0.2 * HOUR + MIN)
    assert {zone for zone, _watch in second.watch} == {"a", "b", "c"}


def test_a_wall_clock_set_back_still_starts_the_run_again_under_a_group() -> None:
    state = run(1.0, "main")
    back = follow_long_run(state, 10.0, True, 45.0, 45.0, 60.0, rooms(), group="main")
    assert back.burning_since == pytest.approx(10.0)


def test_the_evidence_rows_are_the_judged_rooms_only() -> None:
    """The caller passes the rooms it judged (and those whose window plays a part); the why names
    exactly those."""
    state = run(3.1, "main")
    told = [look("a", 20.0, short=True), look("c", 21.0)]
    why = long_run_why(state, told, NAMES, EMITTERS, None, water_of="main_curve")
    assert why is not None
    assert [row.key for row in why.rows] == ["a", "c"]
