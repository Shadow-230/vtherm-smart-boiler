"""G11 E: a long burn that does not reach the rooms — information and a warning, never control."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.long_run import (
    AVERAGE_S,
    CAUSE_HOLD_S,
    GAP_S,
    HIGH_MODULATION,
    HOLDING_K,
    HUMIDITY_RISE_PCT,
    HUMIDITY_RISE_S,
    LONG_RUN_S,
    NOT_RISING_K,
    SAMPLE_S,
    TOO_HOT_K,
    TOO_HOT_S,
    UNDERFLOOR_RUN_S,
    UNDERFLOOR_WINDOW_HOLD_S,
    WINDOW_HOLD_S,
    WINDOW_PAUSE_S,
    LongRun,
    LongRunClass,
    RoomLook,
    asks_for_heat,
    follow_long_run,
    long_run_why,
    tally,
)
from custom_components.vtherm_smart_boiler.core.readings import READING_TOLERANCE_K
from custom_components.vtherm_smart_boiler.core.why import ROWS_MAX, Row, Value, Why

MIN = 60.0
HOUR = 3600.0


def look(
    zone_id: str, temperature: float, target: float = 21.0, short: bool = False, **kw: Any
) -> RoomLook:
    return RoomLook(zone_id, temperature, target, short, **kw)


def burn(
    hours: float,
    rooms,
    flow: float | None = 45.0,
    setpoint: float | None = 45.0,
    modulation: float | None = 60.0,
    flame: bool | None = True,
    start: float = 0.0,
    state: LongRun | None = None,
    asking: bool | None = None,
    hot_water: bool | None = None,
) -> LongRun:
    """A look a minute for ``hours``; ``rooms`` gives the rooms at each moment."""
    state = state or LongRun()
    steps = round(hours * HOUR / MIN)
    for i in range(steps + 1):
        now = start + i * MIN
        state = follow_long_run(
            state, now, flame, flow, setpoint, modulation, rooms(now), asking, hot_water
        )
    return state


def test_the_rules_values() -> None:
    """Provisional (K4), each with its reason in the plan: 3 h of burning, a room rising less
    than 0.2 K is not warming, 1 K is holding the setpoint, 90 % is high modulation, 0.3 K over
    for an hour is too hot; averages over 30 min, room samples every 5 min; a flame gap of 30 min
    ends a run (K4, 2026-11-17)."""
    assert (LONG_RUN_S, NOT_RISING_K, HOLDING_K, HIGH_MODULATION) == (3 * HOUR, 0.2, 1.0, 90.0)
    assert (TOO_HOT_K, TOO_HOT_S, AVERAGE_S, SAMPLE_S) == (0.3, HOUR, 30 * MIN, 5 * MIN)
    assert GAP_S == 30 * MIN


def test_i16_values() -> None:
    """I16.1: an underfloor room judged over 6 h; a window open longer than 10 min pauses "the
    water too cool" (the airing advice), its hold at most 1 h, 6 h for an underfloor room (the
    owner's data); readings meet thresholds within 0.005 K."""
    assert (UNDERFLOOR_RUN_S, WINDOW_PAUSE_S) == (6 * HOUR, 10 * MIN)
    assert (WINDOW_HOLD_S, UNDERFLOOR_WINDOW_HOLD_S) == (HOUR, 6 * HOUR)
    assert READING_TOLERANCE_K == 0.005


def short_rooms(_now: float) -> list[RoomLook]:
    """Two rooms short of three: the shortness spread over the house (I16.1)."""
    return [look("a", 20.0, short=True), look("b", 19.5, short=True), look("c", 21.0)]


def test_rooms_short_with_the_water_holding_its_setpoint_have_water_too_cool() -> None:
    """Three hours of flame, two rooms short and not warming, the flow at its setpoint: the water
    is too cool for them; the room at its setpoint is not named."""
    state = burn(3.1, short_rooms)
    assert state.found is LongRunClass.WATER_TOO_COOL
    assert state.rooms_named == ("a", "b")


def test_water_above_its_setpoint_with_the_flame_on_throughout_has_water_too_cool() -> None:
    """J4's F15 (Q2): a curve too low, the boiler burning at its minimum without a break, its
    water above the setpoint it cannot go down to (34 °C for 31.7 °C, modulation 0), a room
    short and not warming: the water reached what was asked and is too cool for the room."""
    state = burn(3.1, short_rooms, flow=34.0, setpoint=31.7, modulation=0.0)
    assert state.found is LongRunClass.WATER_TOO_COOL
    assert state.rooms_named == ("a", "b")


def swinging(
    hours: float,
    rooms,
    flow,
    setpoint: float = 45.0,
    modulation: float | None = 60.0,
) -> LongRun:
    """``burn`` with the flame on throughout and the flow given at each moment."""
    state = LongRun()
    for i in range(round(hours * HOUR / MIN) + 1):
        now = i * MIN
        state = follow_long_run(state, now, True, flow(now), setpoint, modulation, rooms(now))
    return state


def test_a_flow_that_swings_or_lags_but_reaches_its_setpoint_has_water_too_cool() -> None:
    """The user's note of 2026-11-22: the boiler's own hysteresis and its delays keep the flow
    from holding its setpoint within a kelvin. Reaching it — at most ``HOLDING_K`` under it, or
    above — once in the last ``AVERAGE_S`` is enough: here 3 K under most of the time, at the
    setpoint one minute in twenty."""

    def flow(now: float) -> float:
        return 45.0 if round(now / MIN) % 20 == 0 else 42.0

    state = swinging(3.1, short_rooms, flow)
    assert state.found is LongRunClass.WATER_TOO_COOL


def test_the_power_limit_comes_first_even_if_the_flow_once_reached_its_setpoint() -> None:
    """On average below its setpoint by more than ``HOLDING_K`` at the burner's top, with the
    flame on throughout: the power limit, though the flow touched its setpoint once."""

    def flow(now: float) -> float:
        return 45.0 if round(now / MIN) % 20 == 0 else 42.0

    state = swinging(3.1, short_rooms, flow, modulation=95.0)
    assert state.found is LongRunClass.POWER_LIMIT


def test_nothing_before_three_hours_of_flame() -> None:
    assert burn(2.9, short_rooms).found is None


def test_a_room_that_warms_is_no_case() -> None:
    """The room short but rising 0.5 K over the three hours: it gets there — nothing."""

    def warming(now: float) -> list[RoomLook]:
        return [look("a", 20.0 + 0.5 * now / LONG_RUN_S, short=True)]

    assert burn(3.1, warming).found is None


def test_short_rooms_below_the_setpoint_at_high_modulation_are_the_boilers_power_limit() -> None:
    state = burn(3.1, short_rooms, flow=42.0, setpoint=45.0, modulation=95.0)
    assert state.found is LongRunClass.POWER_LIMIT
    assert state.rooms_named == ("a", "b")


@pytest.mark.parametrize(
    ("flow", "setpoint", "modulation"),
    [(42.0, 45.0, 70.0), (42.0, 45.0, None), (45.0, None, 95.0), (None, 45.0, 95.0)],
    ids=["moderate_modulation", "modulation_unknown", "setpoint_unknown", "flow_unknown"],
)
def test_below_the_setpoint_without_high_modulation_or_data_is_not_judged(
    flow: float | None, setpoint: float | None, modulation: float | None
) -> None:
    """Below its setpoint but not at the burner's top, or without the data to say: neither the
    power limit nor water too cool."""
    assert burn(3.1, short_rooms, flow=flow, setpoint=setpoint, modulation=modulation).found is None


def test_rooms_over_their_setpoints_for_an_hour_have_water_too_hot() -> None:
    def warm(_now: float) -> list[RoomLook]:
        return [look("a", 21.5), look("b", 21.4)]

    state = burn(3.1, warm)
    assert state.found is LongRunClass.WATER_TOO_HOT
    assert state.rooms_named == ("a", "b")


def test_rooms_at_their_setpoints_are_the_ideal_state() -> None:
    def at(_now: float) -> list[RoomLook]:
        return [look("a", 21.1), look("b", 20.9)]

    assert burn(3.5, at).found is None


def test_the_flame_off_past_the_gap_or_unknown_ends_the_run() -> None:
    """K4 (F10): a gap in the flame of up to ``GAP_S`` keeps the run — a boiler cycling burns in
    one; longer, or the flame unknown, ends it."""
    state = burn(3.1, short_rooms)
    assert state.found is LongRunClass.WATER_TOO_COOL
    last = state.water[-1][0]
    gap = follow_long_run(state, last + GAP_S, False, 40.0, 45.0, None, short_rooms(0.0))
    assert gap.burning_since == 0.0
    assert gap.found is LongRunClass.WATER_TOO_COOL  # it reached its setpoint, then stopped
    off = follow_long_run(gap, last + GAP_S + 1.0, False, 40.0, 45.0, None, short_rooms(0.0))
    assert ended(off)
    unknown = follow_long_run(state, last + MIN, None, 45.0, 45.0, 60.0, short_rooms(0.0))
    assert ended(unknown)
    assert ended(follow_long_run(LongRun(), 0.0, False, 40.0, 45.0, None, short_rooms(0.0)))


def ended(state: LongRun) -> bool:
    """No run: only the rooms' watch, kept across runs, and the look's moment remain."""
    return state == LongRun(watch=state.watch, looked_at=state.looked_at)


def cycling(
    hours: float,
    rooms,
    peak: float = 45.0,
    setpoint: float = 45.0,
    modulation: float | None = 30.0,
    on_min: int = 10,
    off_min: int = 5,
) -> LongRun:
    """A boiler cycling at its minimum: ``on_min`` minutes of flame with the flow rising to
    ``peak``, then ``off_min`` minutes off with it falling 5 K, a look a minute."""
    state = LongRun()
    period = on_min + off_min
    for i in range(round(hours * HOUR / MIN) + 1):
        phase = i % period
        on = phase < on_min
        flow = (
            peak - 5.0 + 5.0 * phase / (on_min - 1)
            if on
            else peak - 5.0 * (phase - on_min + 1) / off_min
        )
        state = follow_long_run(
            state, i * MIN, on, flow, setpoint, modulation if on else None, rooms(i * MIN)
        )
    return state


def test_a_cycling_boiler_reaching_its_setpoint_with_rooms_short_has_water_too_cool() -> None:
    """K4 (F10): the boiler cycles at its minimum — the flow reaches its setpoint, the burner
    stops, and again — for three hours while a room stays short and does not warm: the water is
    too cool for it, as with the flame on throughout (Salford: cycling and lost comfort at a low
    flow; Bennett: cycling from the minimum output against the demand)."""
    state = cycling(3.1, short_rooms)
    assert state.found is LongRunClass.WATER_TOO_COOL
    assert state.rooms_named == ("a", "b")
    assert state.burning_since == 0.0
    assert state.burning_s == pytest.approx(3.1 * HOUR)


def test_a_cycling_boiler_short_of_its_setpoint_is_not_judged() -> None:
    """Negative: cycling with the flow never within ``HOLDING_K`` of its setpoint — the boiler
    stops for another reason — is neither water too cool nor, without its flame on throughout,
    the power limit, even at the burner's top."""
    assert cycling(3.1, short_rooms, peak=43.5).found is None
    assert cycling(3.1, short_rooms, peak=42.0, modulation=95.0).found is None


def test_the_power_limit_needs_three_hours_of_flame_without_a_break() -> None:
    """The power limit — a warning — keeps its bar: the flame on throughout the run's last three
    hours; a run whose flame came back within ``GAP_S`` an hour ago is not it yet."""
    first = burn(1.0, short_rooms, flow=42.0, setpoint=45.0, modulation=95.0)
    last = first.water[-1][0]
    state = follow_long_run(first, last + 20 * MIN, False, 40.0, 45.0, None, short_rooms(0.0))
    state = burn(
        2.2,
        short_rooms,
        flow=42.0,
        setpoint=45.0,
        modulation=95.0,
        start=last + 21 * MIN,
        state=state,
    )
    assert state.burning_since == 0.0
    assert state.found is None
    state = burn(
        3.0,
        short_rooms,
        flow=42.0,
        setpoint=45.0,
        modulation=95.0,
        start=state.water[-1][0] + MIN,
        state=state,
    )
    assert state.found is LongRunClass.POWER_LIMIT


def test_a_clock_set_back_starts_the_run_again() -> None:
    state = burn(3.1, short_rooms, start=10 * HOUR)
    again = follow_long_run(state, 5 * HOUR, True, 45.0, 45.0, 60.0, short_rooms(0.0))
    assert again.burning_since == 5 * HOUR
    assert again.found is None


def run_state(
    found: LongRunClass | None, *counted: LongRunClass, since: float | None = 0.0
) -> LongRun:
    """A run as ``tally`` reads it: since when it burns, its class now and the classes counted."""
    return LongRun(burning_since=since, found=found, counted=frozenset(counted))


COOL = LongRunClass.WATER_TOO_COOL


def test_the_tally_counts_each_run_once_and_its_hours() -> None:
    """For 0.4's tuning: each class's runs, counted once as one begins, and its hours."""
    idle = run_state(None, since=None)
    totals = tally({}, idle, run_state(COOL, COOL), 60.0)
    totals = tally(totals, run_state(COOL, COOL), run_state(COOL, COOL), 3600.0)
    totals = tally(totals, run_state(COOL, COOL), run_state(None, COOL), 60.0)
    assert totals == {"water_too_cool_runs": 1, "water_too_cool_hours": pytest.approx(61 / 60)}


# --- Mutation testing (2026-10-12): exact boundaries, partial room data and the tally ----------


def warm_rooms(_now: float) -> list[RoomLook]:
    return [look("a", 21.5), look("b", 21.4)]


def test_a_second_look_at_the_same_moment_keeps_the_run() -> None:
    """Negative: only a moment before the last look starts the run again — a look at the same
    moment does not."""
    state = burn(3.1, short_rooms)
    again = follow_long_run(state, state.water[-1][0], True, 45.0, 45.0, 60.0, short_rooms(0.0))
    assert again.burning_since == 0.0
    assert again.found is LongRunClass.WATER_TOO_COOL


def test_a_look_exactly_the_average_span_old_still_counts() -> None:
    """The water is averaged over the last ``AVERAGE_S``, its ends included: the flow 1.5 K below
    its setpoint now, at its setpoint exactly ``AVERAGE_S`` ago, holds it on average."""
    state = burn(3.1, short_rooms)
    now = state.water[-1][0] + AVERAGE_S
    later = follow_long_run(state, now, True, 43.5, 45.0, 60.0, short_rooms(now))
    assert [w[0] for w in later.water] == [now - AVERAGE_S, now]
    assert later.found is LongRunClass.WATER_TOO_COOL


@pytest.mark.parametrize(
    ("hours", "found", "named"),
    [(2.9, None, ()), (3.0, LongRunClass.WATER_TOO_HOT, ("a", "b"))],
    ids=["before", "exactly"],
)
def test_a_run_is_judged_from_exactly_three_hours_of_flame(
    hours: float, found: LongRunClass | None, named: tuple[str, ...]
) -> None:
    """Negative: a run that began at any moment (not only at 0) is not judged before
    ``LONG_RUN_S`` of flame, and names no room; from exactly ``LONG_RUN_S`` on it is."""
    state = burn(hours, warm_rooms, start=10 * HOUR)
    assert state.found is found
    assert state.rooms_named == named


def test_a_rooms_temperature_is_kept_every_five_minutes_and_unknown_is_not_kept() -> None:
    """A room's temperature is sampled every ``SAMPLE_S`` exactly, not at every look; an unknown
    temperature adds no sample."""
    state = burn(0.5, lambda _now: [look("a", 20.0)])
    assert state.rooms == (("a", tuple((k * SAMPLE_S, 20.0) for k in range(7))),)
    unknown = follow_long_run(
        LongRun(), 0.0, True, 45.0, 45.0, 60.0, [RoomLook("a", None, 21.0, True)]
    )
    assert unknown.rooms == (("a", ()),)


def test_the_oldest_sample_exactly_a_run_and_a_sample_old_still_counts() -> None:
    """A room 1 K cooler only at the run's very start has warmed: its first sample, exactly
    ``LONG_RUN_S + SAMPLE_S`` old, is still kept and compared — no case."""

    def warmed(now: float) -> list[RoomLook]:
        return [look("a", 19.0 if now < SAMPLE_S else 20.0, short=True)]

    state = burn((LONG_RUN_S + SAMPLE_S) / HOUR, warmed)
    assert state.rooms[0][1][0] == (0.0, 19.0)
    assert state.found is None


@pytest.mark.parametrize(
    ("known_from", "found"),
    [(SAMPLE_S, LongRunClass.WATER_TOO_COOL), (HOUR, None)],
    ids=["from_exactly_three_hours_back", "only_the_last_two_hours"],
)
def test_a_room_known_only_for_part_of_the_run(
    known_from: float, found: LongRunClass | None
) -> None:
    """Negative: a room's warming is judged only against a sample at least
    ``LONG_RUN_S - SAMPLE_S`` old — one exactly that old counts; a room known only for the
    run's last two hours is not judged."""

    def late(now: float) -> list[RoomLook]:
        return [RoomLook("a", 20.0 if now >= known_from else None, 21.0, True)]

    assert burn(LONG_RUN_S / HOUR, late).found is found


@pytest.mark.parametrize(
    ("flow", "modulation", "found"),
    [(44.0, 95.0, LongRunClass.WATER_TOO_COOL), (42.0, 90.0, LongRunClass.POWER_LIMIT)],
    ids=["gap_exactly_holding", "modulation_exactly_high"],
)
def test_the_water_classes_at_their_exact_bounds(
    flow: float, modulation: float, found: LongRunClass
) -> None:
    """The flow exactly ``HOLDING_K`` below its setpoint still holds it (not the power limit,
    even at the burner's top); a modulation of exactly ``HIGH_MODULATION`` is high."""
    state = burn(3.1, short_rooms, flow=flow, setpoint=45.0, modulation=modulation)
    assert state.found is found


@pytest.mark.parametrize(
    ("warm_from", "found"),
    [(126 * MIN, LongRunClass.WATER_TOO_HOT), (156 * MIN, None)],
    ids=["exactly_an_hour", "half_an_hour"],
)
def test_rooms_too_warm_from_exactly_an_hour(warm_from: float, found: LongRunClass | None) -> None:
    """Negative: every room over its setpoint for half an hour is not yet the water too hot;
    for exactly ``TOO_HOT_S`` it is."""

    def rooms(now: float) -> list[RoomLook]:
        return warm_rooms(now) if now >= warm_from else [look("a", 21.0), look("b", 21.0)]

    assert burn(3.1, rooms).found is found


def test_the_tally_adds_to_the_kept_counts_and_no_hours_for_no_time() -> None:
    """A class that begins adds one run to the kept count — even for a single look — and a step
    of no time (the first look) adds no hours; a change of class is a run of the new one."""
    idle = run_state(None, since=None)
    totals = tally({"water_too_cool_runs": 2}, idle, run_state(COOL, COOL), 0.0)
    assert totals == {"water_too_cool_runs": 3, "water_too_cool_hours": 0.0}
    limit = LongRunClass.POWER_LIMIT
    totals = tally(totals, run_state(COOL, COOL), run_state(limit, COOL, limit), 60.0)
    assert totals["power_limit_runs"] == 1
    assert totals["power_limit_hours"] == pytest.approx(1 / 60)


# --- I16.1: the rule put right, on the owner's analysis's cases ---------------------------------

T = 3.1 * HOUR  # the run's last look in most cases below
NOT_WARMING = LongRunClass.ROOM_NOT_WARMING


def test_a_rise_of_0_2_as_read_is_warming() -> None:
    """The owner's corridor: 19.0 → 19.2 over the three hours is 0.19999… in binary; as read it
    is 0.2 — warming, no case. Negative: 19.0 → 19.1 is not warming."""
    assert 19.2 - 19.0 < NOT_RISING_K

    def rooms(rise: float):
        def at(now: float) -> list[RoomLook]:
            temperature = 19.0 if now < LONG_RUN_S / 2 else round(19.0 + rise, 1)
            return [look("a", temperature, short=True), look("b", temperature, short=True)]

        return at

    assert burn(3.1, rooms(0.2)).found is None
    assert burn(3.1, rooms(0.1)).found is COOL


def test_rooms_0_3_over_as_read_have_the_water_too_hot() -> None:
    """20.9 − 20.6 is 0.29999… in binary: as read the rooms are 0.3 K over — the water too hot."""
    assert 20.9 - 20.6 < TOO_HOT_K
    state = burn(3.1, lambda _now: [look("a", 20.9, 20.6), look("b", 20.9, 20.6)])
    assert state.found is LongRunClass.WATER_TOO_HOT


def satisfied(*zones: str) -> list[RoomLook]:
    return [look(zone, 21.0) for zone in zones]


def test_one_short_room_in_a_satisfied_house_is_its_own_finding() -> None:
    """The owner's decision 3: one room short and not warming while the others are at their
    setpoints is that room's finding — check its emitter, valve or window —, never the curve's.
    A house of one room is the whole house; two rooms short of five is spread."""
    one = burn(3.1, lambda _now: [look("a", 20.0, short=True), *satisfied("b", "c")])
    assert (one.found, one.rooms_named) == (NOT_WARMING, ("a",))
    assert burn(3.1, lambda _now: [look("a", 20.0, short=True)]).found is COOL

    def two_of_five(_now: float) -> list[RoomLook]:
        short = [look("a", 20.0, short=True), look("b", 20.0, short=True)]
        return [*short, *satisfied("c", "d", "e")]

    two = burn(3.1, two_of_five)
    assert (two.found, two.rooms_named) == (COOL, ("a", "b"))


def test_a_room_whose_target_was_just_raised_is_left_out() -> None:
    """The owner's bathroom, named a minute after its target was raised from 19 to 21 °C: now
    it is left out until it reaches the new target or the window has passed since the raise; its
    rise is then measured from the raise — flat since, it is not warming."""
    raise_at = T - MIN

    def rooms(now: float) -> list[RoomLook]:
        raised = now >= raise_at
        bath = look("bath", 19.0, 21.0 if raised else 19.0, short=raised)
        return [bath, *satisfied("living")]

    state = burn(3.1, rooms)
    assert state.found is None
    later = burn(3.0, rooms, start=T + MIN, state=state)
    assert (later.found, later.rooms_named) == (NOT_WARMING, ("bath",))


def test_a_raised_room_that_reaches_its_target_counts_again() -> None:
    """Reaching the new target ends the leaving out at once: the room is then judged as any
    other — here at its target, so the house is satisfied but for one room."""
    raise_at = 2 * HOUR

    def rooms(now: float) -> list[RoomLook]:
        if now < raise_at:
            bath = look("bath", 19.0, 19.0)
        elif now < raise_at + 20 * MIN:
            bath = look("bath", 20.0, 21.0, short=True)
        else:
            bath = look("bath", 21.0, 21.0)
        return [bath, look("a", 20.0, short=True), *satisfied("c")]

    state = burn(2.1, rooms)
    assert dict(state.watch)["bath"].raised_at == raise_at
    state = burn(1.0, rooms, start=2.1 * HOUR + MIN, state=state)
    assert dict(state.watch)["bath"].raised_at is None
    assert (state.found, state.rooms_named) == (NOT_WARMING, ("a",))


def airing(
    opened: float,
    minutes: float,
    cold: float = 20.0,
    back_after: float = 5 * MIN,
    underfloor: bool = False,
):
    """Room "c": at its setpoint, its window open from ``opened`` for ``minutes``, the room
    ``cold`` meanwhile, and back at 21 °C ``back_after`` the window closed."""
    closed = opened + minutes * MIN

    def at(now: float) -> RoomLook:
        warm = now < opened or now >= closed + back_after
        return look(
            "c",
            21.0 if warm else cold,
            window_open=opened <= now < closed,
            underfloor=underfloor,
        )

    return at


def test_a_room_falling_short_during_a_neighbours_short_airing_is_tagged() -> None:
    """The owner's corridor beside the bathroom: a room that falls short while another room's
    window is open is tagged "perhaps a neighbour's window" and does not count towards "the
    water too cool" — until that room's hold ends: still short then, it is judged as any other.
    A 5-min airing pauses nothing: the room short all along still counts, but alone it is one
    room's finding — and stays named until the water too cool has held ``CAUSE_HOLD_S``
    (I20.3). Without the airing, both count: the water too cool."""
    opened = 2.9 * HOUR
    window = airing(opened, 5, back_after=20 * MIN)  # back near its temperature 25 min on

    def rooms(now: float) -> list[RoomLook]:
        cold = now >= opened + 2 * MIN
        corridor = look("a", 20.0, short=True) if cold else look("a", 21.0)
        return [corridor, look("b", 19.5, short=True), window(now)]

    state = burn(3.1, rooms)
    assert (state.found, state.rooms_named) == (NOT_WARMING, ("a", "b"))
    assert state.neighbour_window == ("a",)
    assert state.paused_by == ()
    back = opened + 25 * MIN
    state = burn((back - T - 2 * MIN) / HOUR, rooms, start=T + MIN, state=state)
    assert state.neighbour_window == ("a",)  # its hold still runs
    state = burn(2 / 60, rooms, start=back - MIN, state=state)
    assert state.neighbour_window == ()
    assert state.found is NOT_WARMING  # one cause per run: the other must hold first
    state = burn(CAUSE_HOLD_S / HOUR, rooms, start=back + 2 * MIN, state=state)
    assert (state.found, state.rooms_named) == (COOL, ("a", "b"))

    def no_airing(now: float) -> list[RoomLook]:
        return [*rooms(now)[:2], look("c", 21.0)]

    assert burn(3.1, no_airing).found is COOL


def test_a_long_opening_pauses_the_water_too_cool_until_the_room_is_back() -> None:
    """A window open 40 min — longer than ``WINDOW_PAUSE_S`` — pauses "the water too cool": two
    rooms short all along are not named while it is open, nor after it closes until its room is
    back near its temperature before the opening; then they are. Its room is left out
    meanwhile. Only the information pauses."""
    opened = 2.75 * HOUR
    closed = opened + 40 * MIN
    window = airing(opened, 40, cold=18.0, back_after=15 * MIN)

    def rooms(now: float) -> list[RoomLook]:
        return [look("a", 20.0, short=True), look("b", 19.5, short=True), window(now)]

    state = burn(3.1, rooms)
    assert state.found is None
    assert state.paused_by == ("c",)
    state = burn((closed + 10 * MIN - T - MIN) / HOUR, rooms, start=T + MIN, state=state)
    assert state.found is None  # closed, its room not back yet: the hold
    assert state.paused_by == ("c",)
    state = burn(10 / 60, rooms, start=closed + 11 * MIN, state=state)
    assert state.paused_by == ()
    assert (state.found, state.rooms_named) == (COOL, ("a", "b"))


@pytest.mark.parametrize(
    ("underfloor", "hold"),
    [(False, WINDOW_HOLD_S), (True, UNDERFLOOR_WINDOW_HOLD_S)],
    ids=["radiator", "underfloor"],
)
def test_the_hold_after_a_long_opening_ends_at_its_limit(underfloor: bool, hold: float) -> None:
    """A room that never gets back near its temperature before the opening holds the pause at
    most ``WINDOW_HOLD_S`` after its window closed, ``UNDERFLOOR_WINDOW_HOLD_S`` for an
    underfloor room (the owner's floor: 5–13 h after long airings)."""
    opened, closed = 30 * MIN, 90 * MIN
    window = airing(opened, 60, cold=18.0, back_after=100 * HOUR, underfloor=underfloor)

    def rooms(now: float) -> list[RoomLook]:
        return [look("a", 20.0, short=True), look("b", 19.5, short=True), window(now)]

    end = closed + hold
    state = burn((end - MIN) / HOUR, rooms)
    assert state.paused_by == ("c",)
    assert burn(0.0, rooms, start=end, state=state).paused_by == ()


def test_a_room_with_its_window_open_is_left_out_until_it_is_back() -> None:
    """A room's own window open — even for a short airing — leaves it out, and after it closes
    until it is back near its temperature before the opening, at most ``WINDOW_HOLD_S``: a house
    of that one room has nothing judged meanwhile; then the room counts again."""
    opened, closed = 2.9 * HOUR, 2.9 * HOUR + 5 * MIN

    def rooms(now: float) -> list[RoomLook]:
        return [
            look(
                "a", 20.0 if now < opened else 18.0, short=True, window_open=opened <= now < closed
            )
        ]

    state = burn(3.1, rooms)
    assert state.found is None
    assert state.paused_by == ()  # a short airing pauses nothing
    state = burn(0.0, rooms, start=closed + WINDOW_HOLD_S - MIN, state=state)
    assert state.found is None
    assert burn(0.0, rooms, start=closed + WINDOW_HOLD_S, state=state).found is COOL


def test_the_window_sensors_last_change_tells_since_when_it_is_open() -> None:
    """Since when a window is open: the window sensor's last change, where VT names one — a
    window open 20 min before the plugin first sees it pauses at once; else when the plugin
    first saw it — no pause in its first 10 minutes."""
    sensor = look("c", 18.0, window_open=True, window_since=-20 * MIN)
    state = follow_long_run(LongRun(), 0.0, True, 45.0, 45.0, 60.0, [sensor])
    assert state.paused_by == ("c",)
    seen = look("c", 18.0, window_open=True)
    state = burn(10 / 60, lambda _now: [seen])
    assert state.paused_by == ()
    assert burn(0.0, lambda _now: [seen], start=10 * MIN + 1.0, state=state).paused_by == ("c",)


def test_a_room_off_for_its_window_still_pauses() -> None:
    """VT holding a room off for its window leaves it out of the rooms judged; its window still
    pauses "the water too cool" — the plugin is handed it, watched for its window only. Rooms
    that fell short while it was open are each tagged "perhaps a neighbour's window" instead:
    each its own finding."""
    off = RoomLook("c", None, None, False, window_open=True, window_since=HOUR, judged=False)

    def rooms(now: float) -> list[RoomLook]:
        third = off if now >= HOUR else look("c", 21.0)
        return [look("a", 20.0, short=True), look("b", 19.5, short=True), third]

    state = burn(3.1, rooms)
    assert state.found is None
    assert state.paused_by == ("c",)

    def short_after(now: float) -> list[RoomLook]:
        cold = now >= HOUR + MIN
        return [look(zone, 20.0, short=cold) for zone in ("a", "b")] + [rooms(now)[2]]

    tagged = burn(3.1, short_after)
    assert (tagged.found, tagged.rooms_named) == (NOT_WARMING, ("a", "b"))
    assert tagged.neighbour_window == ("a", "b")


def test_a_slow_underfloor_room_is_judged_over_six_hours() -> None:
    """The owner's underfloor bathroom: 0.3 K short, rising slowly but steadily — 0.1 K in three
    hours. A radiator room that slow is not warming at three hours; a floor's rise is not known
    then, and over its six hours it rose 0.2 K: warming, no case. A floor flat for six hours is
    not warming. (Its rise steps at six hours: in the five minutes before, it reads 0.1 K over
    its window and is named; nothing found then ends it at once, I20.3.)"""

    def rooms(underfloor: bool, per_3h: float):
        def at(now: float) -> list[RoomLook]:
            temperature = round(20.7 + per_3h * (now // LONG_RUN_S), 1)
            return [
                look(zone, temperature, short=True, underfloor=underfloor) for zone in ("a", "b")
            ]

        return at

    assert burn(3.1, rooms(False, 0.1)).found is COOL
    assert burn(3.1, rooms(True, 0.1)).found is None
    assert burn(6.6, rooms(True, 0.1)).found is None
    assert burn(6.6, rooms(True, 0.0)).found is COOL


def test_request_cycles_are_separate_runs() -> None:
    """The owner's run B: eleven request cycles — VT calling 15 min, then 10 min not — were
    stitched into one run by the 30-min bridge. A flame-off while nothing asks for heat now ends
    a run: none lasts three hours. Negative: with nothing known of the request, the bridge stays
    (a boiler cycling under a standing request, F10)."""

    def cycles(asking_known: bool) -> LongRun:
        state = LongRun()
        for i in range(11 * 25 + 1):
            on = i % 25 < 15
            asking = on if asking_known else None
            modulation = 30.0 if on else None
            rooms = short_rooms(0.0)
            state = follow_long_run(state, i * MIN, on, 45.0, 45.0, modulation, rooms, asking)
            if asking_known:
                assert state.found is None
                assert (state.burning_s or 0.0) < 15 * MIN
        return state

    assert cycles(True).found is None
    stitched = cycles(False)
    assert stitched.burning_since == 0.0
    assert stitched.found is COOL


@pytest.mark.parametrize(
    ("vt_called", "setpoint", "asking"),
    [
        (False, 45.0, False),
        (True, 21.0, False),
        (None, 20.9, False),
        (True, 45.0, True),
        (True, None, True),
        (None, 45.0, True),
        (None, None, None),
    ],
    ids=[
        "vt_not_calling",
        "setpoint_at_a_target",
        "setpoint_below",
        "both_ask",
        "vt_calls",
        "setpoint_asks",
        "nothing_known",
    ],
)
def test_what_asks_for_heat(
    vt_called: bool | None, setpoint: float | None, asking: bool | None
) -> None:
    """Nothing asks for heat when VT's central boiler does not call, or the CH setpoint is no
    warmer than the warmest room's target (21 °C here). The boiler's own "CH active" is not
    read: on many boilers it follows the burner and falls at every flame-off — it would end
    every run at every pause, and a boiler cycling under a standing request is the same case
    (F10)."""
    assert asks_for_heat(vt_called, setpoint, [20.0, 21.0, None]) is asking


def test_a_tank_charge_inside_the_window_does_not_reach_the_setpoint_for_the_rooms() -> None:
    """The owner's tank charge: the flow reads the tank's primary water, which reaches any CH
    setpoint by itself. Flame-on samples while the tank charges — or while the CH setpoint asks
    for no heat — are left out: the flow 3 K under its setpoint otherwise, at a moderate
    modulation, is not judged. Negative: the same charge not told is taken as reaching it."""

    def charge(tank_told: bool, by_setpoint: bool = False) -> LongRun:
        state = burn(3.0, short_rooms, flow=42.0, setpoint=45.0, modulation=60.0)
        flow, setpoint = (40.0, 10.0) if by_setpoint else (65.0, 45.0)
        for i in range(1, 11):
            now = 3.0 * HOUR + i * MIN
            rooms = short_rooms(now)
            tank = tank_told and not by_setpoint
            state = follow_long_run(state, now, True, flow, setpoint, 100.0, rooms, None, tank)
        return state

    assert charge(False).found is COOL
    assert charge(True).found is None
    assert charge(True, by_setpoint=True).found is None


def test_a_class_that_flickers_within_a_run_counts_once() -> None:
    """The owner's analysis counted one run twice: a class that goes and comes back within the
    same run of burning counts once; a new run counts again. Here the rooms look fine for 35
    minutes: nothing found ends the class at once (I20.3), and it comes back in the same run."""

    def rooms(now: float) -> list[RoomLook]:
        gone = 3.2 * HOUR <= now < 3.2 * HOUR + CAUSE_HOLD_S + 5 * MIN
        return short_rooms(now) if not gone else satisfied("a", "b", "c")

    totals: dict[str, float] = {}
    state = LongRun()
    seen: list[LongRunClass | None] = []
    for i in range(round(3.9 * HOUR / MIN) + 1):
        before = state
        state = follow_long_run(before, i * MIN, True, 45.0, 45.0, 60.0, rooms(i * MIN))
        totals = tally(totals, before, state, MIN)
        seen.append(state.found)
    assert None in seen[round(3.1 * HOUR / MIN) :]  # it did flicker
    assert totals["water_too_cool_runs"] == 1
    off = follow_long_run(state, 4 * HOUR, False, 40.0, 45.0, None, short_rooms(0.0), False)
    again = burn(3.1, short_rooms, start=5 * HOUR, state=off)
    totals = tally(totals, off, again, MIN)
    assert totals["water_too_cool_runs"] == 2


# --- I20.3: one cause per long burn -------------------------------------------------------------


def test_the_cause_holds_as_guideline_36s_alarm_delay() -> None:
    """ASHRAE Guideline 36, addendum y, §5.21.11: a fault condition must persist 30 min, by
    default, before it is reported, "to suppress false alarms"."""
    assert CAUSE_HOLD_S == 30 * MIN


def in_turn(a_short: Callable[[float], bool]) -> Callable[[float], list[RoomLook]]:
    """Room b short and not warming all along, room c at its setpoint; room a short and not
    warming with b while ``a_short(now)`` — the water too cool for both —, else at its target:
    b alone, one room not warming."""

    def rooms(now: float) -> list[RoomLook]:
        a = look("a", 20.0, short=True) if a_short(now) else look("a", 21.0)
        return [a, look("b", 19.5, short=True), look("c", 21.0)]

    return rooms


def shown(rooms: Callable[[float], list[RoomLook]], hours: float) -> list[LongRun]:
    """The run at each look of a burn of ``hours``, a look a minute."""
    state, seen = LongRun(), []
    for i in range(round(hours * HOUR / MIN) + 1):
        state = follow_long_run(state, i * MIN, True, 45.0, 45.0, 60.0, rooms(i * MIN))
        seen.append(state)
    return seen


def changes(seen: list[LongRun]) -> list[LongRunClass | None]:
    """The classes shown, in turn: each change once."""
    return [s.found for k, s in enumerate(seen) if k == 0 or s.found is not seen[k - 1].found]


def at(seen: list[LongRun], moment: float) -> LongRun:
    return seen[round(moment / MIN)]


def test_rooms_recovering_in_turn_keep_one_cause() -> None:
    """Room a reaches its target and falls short again every 20 minutes: the rule finds the water
    too cool, then one room not warming, in turn. The cause named first holds for the run: the
    other never holds for ``CAUSE_HOLD_S`` without a break."""
    seen = shown(in_turn(lambda now: (now // (20 * MIN)) % 2 == 1), 6.0)
    assert changes(seen) == [None, COOL]
    assert at(seen, LONG_RUN_S).rooms_named == ("a", "b")


def test_another_cause_held_for_the_hold_replaces_it_once() -> None:
    """Room a reaches its target for good at 3.5 h: one room not warming from then. The water too
    cool stays named, with its rooms, until the other has held ``CAUSE_HOLD_S``; then it
    changes, once."""
    recovered = 3.5 * HOUR
    seen = shown(in_turn(lambda now: now < recovered), 5.0)
    assert changes(seen) == [None, COOL, NOT_WARMING]
    held = at(seen, recovered + CAUSE_HOLD_S - MIN)
    assert (held.found, held.rooms_named) == (COOL, ("a", "b"))
    changed = at(seen, recovered + CAUSE_HOLD_S)
    assert (changed.found, changed.rooms_named) == (NOT_WARMING, ("b",))


def test_the_hold_starts_again_when_the_cause_named_returns() -> None:
    """The off-delay: room a at its target from 3.5 h, short again for one look 25 minutes on,
    then at its target for good. The water too cool came back: the hold starts again from the
    look after — the change comes ``CAUSE_HOLD_S`` after that, not after the first."""
    recovered, back = 3.5 * HOUR, 3.5 * HOUR + 25 * MIN

    def a_short(now: float) -> bool:
        return now < recovered or now == back

    seen = shown(in_turn(a_short), 5.0)
    assert changes(seen) == [None, COOL, NOT_WARMING]
    assert at(seen, recovered + CAUSE_HOLD_S).found is COOL
    assert at(seen, back + CAUSE_HOLD_S).found is COOL
    assert at(seen, back + MIN + CAUSE_HOLD_S).found is NOT_WARMING


def test_nothing_found_ends_the_cause_at_once() -> None:
    """Every room at its target from 3.5 h: the long burn goes at the first look that finds
    nothing. The hold is only between two causes (Guideline 36: a fault must persist before it
    is reported); no source gives a delay before an alarm clears. The run's end ends it at once
    too (as ``test_the_flame_off_past_the_gap_or_unknown_ends_the_run``)."""
    recovered = 3.5 * HOUR

    def rooms(now: float) -> list[RoomLook]:
        if now < recovered:
            return short_rooms(now)
        return satisfied("a", "b", "c")

    seen = shown(rooms, 4.5)
    assert changes(seen) == [None, COOL, None]
    assert at(seen, recovered - MIN).found is COOL
    gone = at(seen, recovered)
    assert (gone.found, gone.rooms_named, gone.differs_since) == (None, (), None)


def test_nothing_found_while_another_cause_is_held_ends_it_at_once() -> None:
    """Room a at its target from 3.5 h — one room not warming, held — then every room at its
    target 10 minutes on: the water too cool, still named, ends at that look; the cause found
    next is named at once, as the first of a run."""
    recovered, satisfied_at, short_again = 3.5 * HOUR, 3.5 * HOUR + 10 * MIN, 3.5 * HOUR + 20 * MIN

    def rooms(now: float) -> list[RoomLook]:
        if satisfied_at <= now < short_again:
            return satisfied("a", "b", "c")
        return in_turn(lambda moment: moment < recovered)(now)

    seen = shown(rooms, 4.0)
    assert at(seen, satisfied_at - MIN).found is COOL
    assert at(seen, satisfied_at).found is None
    assert at(seen, short_again).found is NOT_WARMING


# I16.2: the why of a long burn — its evidence, taken when its class comes on.

NAMES = {zone: f"Room {zone.upper()}" for zone in "abcdefgh"}
EMITTERS = dict.fromkeys("abcdefgh", "radiator") | {"d": "underfloor"}


def facts(item: Why | Row) -> dict[str, Value]:
    return {fact.key: fact.value for fact in item.facts}


def statuses(why: Why) -> dict[str, Value]:
    return {row.key: facts(row)["status"] for row in why.rows}


def test_the_why_of_water_too_cool() -> None:
    """At the moment of judgement: the class and the rule's own numbers, the run's start and
    length, the outdoor, the flow against its setpoint and the modulation — the 30-min means the
    rule used —, and each room counted with its name, emitter, deficit, demand, its rise over its
    window and how it was: the rooms the class names first."""

    def rooms(_now: float) -> list[RoomLook]:
        return [
            look("a", 20.0, short=True, demand=1.0),
            look("b", 19.5, short=True, demand=1.0),
            look("c", 21.0, demand=0.4),
        ]

    state = burn(3.1, rooms)
    assert state.found is COOL
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, -3.0)
    assert why is not None
    assert facts(why) == {
        "finding": "water_too_cool",
        "run_start": 0.0,
        "run_length": pytest.approx(T),
        "flame_on": pytest.approx(T),
        "outdoor": -3.0,
        "flow_mean": 45.0,
        "setpoint_mean": 45.0,
        "flow_under_closest": 0.0,
        "modulation_mean": 60.0,
        "rule_run": LONG_RUN_S,
        "rule_rise": NOT_RISING_K,
        "rule_reached": HOLDING_K,
    }
    assert [row.key for row in why.rows] == ["a", "b", "c"]
    assert [row.label for row in why.rows] == ["Room A", "Room B", "Room C"]
    assert facts(why.rows[0]) == {
        "emitter": "radiator",
        "deficit": 1.0,
        "demand": 100.0,
        "rise": 0.0,
        "over": LONG_RUN_S,
        "status": "short_not_warming",
    }
    assert facts(why.rows[2])["status"] == "fine"
    assert facts(why.rows[2])["demand"] == 40.0
    # Nothing found, nothing kept.
    assert long_run_why(burn(2.0, rooms), rooms(2 * HOUR), NAMES, EMITTERS, None) is None


def test_the_why_names_a_room_of_each_status() -> None:
    """Short and not warming, short and warming, short with its rise not known yet, fine, too
    warm; left out: the thermometer not trusted, its window open, its target just raised. An
    underfloor room is judged over 6 h."""
    raise_at = T - MIN

    def rooms(now: float) -> list[RoomLook]:
        found = [
            look("a", 20.0, short=True),
            look("b", 19.0 if now < HOUR else 19.5, short=True),
            look("d", 21.0, underfloor=True),
            look("e", 21.5),
            RoomLook("f", None, 21.0, False, judged=False),
            look("g", 21.0 if now < 3.0 * HOUR else 19.0, window_open=now >= 3.0 * HOUR),
            look("h", 19.0, 21.0 if now >= raise_at else 19.0, short=now >= raise_at),
        ]
        if now >= 2.5 * HOUR:  # known only for the last 36 minutes
            found.append(look("c", 20.0, short=True))
        return found

    state = burn(3.1, rooms)
    assert (state.found, state.rooms_named) == (NOT_WARMING, ("a",))
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    assert statuses(why) == {
        "a": "short_not_warming",
        "b": "short_warming",
        "c": "short",
        "d": "fine",
        "e": "too_warm",
        "f": "not_trusted",
        "g": "window",
        "h": "raised",
    }
    assert [row.key for row in why.rows][:1] == ["a"]  # named first
    rows = {row.key: facts(row) for row in why.rows}
    assert rows["b"]["rise"] == pytest.approx(0.5)
    assert rows["c"]["rise"] is None
    assert rows["d"]["over"] == UNDERFLOOR_RUN_S
    assert rows["d"]["emitter"] == "underfloor"
    assert rows["f"]["deficit"] is None


def test_the_why_tells_the_window_that_pauses_and_the_holds() -> None:
    """The boiler at its power limit while a window opened 42 min is in its hold: that window
    pauses "the water too cool" and the why names it; a short airing's hold and a window open
    now leave their rooms out without pausing."""

    def rooms(now: float) -> list[RoomLook]:
        long_open = 1.8 * HOUR <= now < 2.5 * HOUR
        airing_now = 2.95 * HOUR <= now < 3.0 * HOUR
        return [
            look("a", 20.0, short=True),
            look("b", 19.5, short=True),
            look("c", 21.0 if now < 1.8 * HOUR else 18.0, window_open=long_open),
            look("d", 21.0 if now < 2.95 * HOUR else 18.0, window_open=airing_now),
            look("e", 21.0 if now < 3.05 * HOUR else 19.0, window_open=now >= 3.05 * HOUR),
        ]

    state = burn(3.1, rooms, flow=40.0, setpoint=45.0, modulation=95.0)
    assert state.found is LongRunClass.POWER_LIMIT
    assert state.paused_by == ("c",)
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, 2.0)
    assert why is not None
    found = facts(why)
    assert found["finding"] == "power_limit"
    assert found["flow_under_mean"] == 5.0
    assert found["modulation_mean"] == 95.0
    assert found["rule_modulation"] == HIGH_MODULATION
    assert found["paused_by"] == ("c",)
    assert statuses(why) == {
        "a": "short_not_warming",
        "b": "short_not_warming",
        "c": "window_hold_pausing",
        "d": "window_hold",
        "e": "window",
    }


def test_the_why_tells_a_neighbours_window() -> None:
    """A room that fell short during a neighbour's airing: "perhaps a neighbour's window"."""
    opened = 2.9 * HOUR
    window = airing(opened, 5, back_after=20 * MIN)

    def rooms(now: float) -> list[RoomLook]:
        cold = now >= opened + 2 * MIN
        corridor = look("a", 20.0, short=True) if cold else look("a", 21.0)
        return [corridor, look("b", 19.5, short=True), window(now)]

    state = burn(3.1, rooms)
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    assert statuses(why) == {"a": "neighbour_window", "b": "short_not_warming", "c": "window_hold"}
    assert "paused_by" not in facts(why)  # a short airing pauses nothing


def test_the_why_of_water_too_hot_and_its_numbers() -> None:
    hot = [look("a", 21.5), look("b", 21.4)]
    state = burn(3.1, lambda _now: hot)
    assert state.found is LongRunClass.WATER_TOO_HOT
    why = long_run_why(state, hot, NAMES, EMITTERS, None)
    assert why is not None
    found = facts(why)
    assert (found["rule_too_hot"], found["rule_too_hot_for"]) == (TOO_HOT_K, TOO_HOT_S)
    assert found["hot_since"] == 0.0
    assert set(statuses(why).values()) == {"too_warm"}


def test_the_why_of_a_large_house_is_bounded() -> None:
    """30 rooms: the 24 kept, the named first; the rest counted."""
    many = [look("a", 20.0, short=True), look("b", 20.0, short=True)] + [
        look(f"z{k:02}", 21.0) for k in range(28)
    ]
    state = burn(3.1, lambda _now: many)
    assert state.found is COOL
    why = long_run_why(state, many, {}, {}, None)
    assert why is not None
    assert len(why.rows) == ROWS_MAX
    assert why.cut == 6
    assert [row.key for row in why.rows][:2] == ["a", "b"]
    assert why.rows[0].label == "a"  # no name known: its zone


# I20.4: a quick rise of a room's humidity, named in the why — never in the judgement.


def test_i20_humidity_values() -> None:
    """A rise of more than twice the published accuracy of common room sensors (±3 % RH, the
    widest of the makers' figures read) within an hour: two readings may each be off by that
    much. No source gives a threshold for a quick rise."""
    assert (HUMIDITY_RISE_PCT, HUMIDITY_RISE_S) == (6.0, HOUR)


def humid(start: float, step: float, start_at: float, peak: float | None = None) -> Any:
    """Two short rooms and one fine: room "a"'s humidity at ``start`` until ``start_at``, then
    up by ``step`` points every 5 minutes, up to ``peak``; room "b" reports none."""

    def rooms(now: float) -> list[RoomLook]:
        value = start
        if now > start_at:
            value += step * ((now - start_at) // SAMPLE_S)
        if peak is not None:
            value = min(value, peak)
        return [
            look("a", 20.0, short=True, humidity=value),
            look("b", 19.5, short=True),
            look("c", 21.0, humidity=50.0),
        ]

    return rooms


def test_a_quick_humidity_rise_in_a_room_on_the_alarm_is_named() -> None:
    """Room "a", short and named, its humidity up 9 points within the last 45 minutes: the why
    names it, with the rule's figure; the judgement is the same as without humidity."""
    rooms = humid(50.0, 1.0, T - 45 * MIN, peak=59.0)
    state = burn(3.1, rooms)
    plain = burn(3.1, short_rooms)
    assert (state.found, state.rooms_named) == (plain.found, plain.rooms_named)
    assert (state.found, state.rooms_named) == (COOL, ("a", "b"))
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    told = facts(why)
    assert told["humidity_rose"] == ("a",)
    assert told["rule_humidity_rise"] == HUMIDITY_RISE_PCT


def test_a_rise_that_falls_back_within_the_hour_is_named() -> None:
    """A bath, then airing: up 10 points and back down within the hour — the rise counts."""

    def rooms(now: float) -> list[RoomLook]:
        bath = T - 50 * MIN <= now <= T - 20 * MIN
        return [
            look("a", 20.0, short=True, humidity=62.0 if bath else 52.0),
            look("b", 19.5, short=True),
            look("c", 21.0),
        ]

    state = burn(3.1, rooms)
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    assert facts(why)["humidity_rose"] == ("a",)


@pytest.mark.parametrize(
    ("start", "step", "before", "peak"),
    [
        (50.0, 1.0, 30 * MIN, 56.0),  # 6 points in half an hour: not more than twice ±3 %
        (61.4, 1.0, 30 * MIN, 67.4),  # 6 points as read (6.000000000000007 as computed)
        (50.0, 0.25, 3 * HOUR, None),  # 9 points over 3 h, 3 an hour: slow, not quick
    ],
    ids=["six_points", "six_points_as_read", "slow"],
)
def test_a_rise_of_six_points_or_a_slow_one_is_not_named(
    start: float, step: float, before: float, peak: float | None
) -> None:
    rooms = humid(start, step, T - before, peak)
    state = burn(3.1, rooms)
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    assert "humidity_rose" not in facts(why)
    assert "rule_humidity_rise" not in facts(why)


def test_a_rise_in_a_room_not_on_the_alarm_is_not_named() -> None:
    """Room "c" is fine: its rise is no hint for the alarm."""

    def rooms(now: float) -> list[RoomLook]:
        return [
            look("a", 20.0, short=True),
            look("b", 19.5, short=True),
            look("c", 21.0, humidity=50.0 if now < T - 30 * MIN else 65.0),
        ]

    state = burn(3.1, rooms)
    why = long_run_why(state, rooms(T), NAMES, EMITTERS, None)
    assert why is not None
    assert "humidity_rose" not in facts(why)


def test_humidity_is_kept_for_the_last_hour_only() -> None:
    """Each room's humidity every 5 minutes, the last hour of it; nothing for a room without."""
    state = burn(3.1, humid(50.0, 0.0, T))
    kept = dict(state.humidity)
    assert set(kept) == {"a", "c"}
    assert all(T - t <= HUMIDITY_RISE_S for t, _value in kept["a"])
    assert len(kept["a"]) == HUMIDITY_RISE_S // SAMPLE_S


def test_the_why_names_a_quiet_thermometer_with_its_age() -> None:
    """I20.7: a room whose thermometer is quiet — VT's last measurement older than its
    thermostat's safety delay, as the caller tells (``core.quiet_thermometer``) — is named, and
    its row says how long ago VT measured it; where that cannot be told, the room is named
    without it. A fresh thermometer is not named."""
    state = burn(3.1, short_rooms)
    why = long_run_why(
        state, short_rooms(T), NAMES, EMITTERS, None, quiet={"b": 2 * HOUR, "c": None}
    )
    assert why is not None
    assert facts(why)["quiet_thermometers"] == ("b", "c")
    rows = {row.key: facts(row) for row in why.rows}
    assert rows["b"]["last_measured"] == 2 * HOUR
    assert rows["c"]["last_measured"] is None
    assert "last_measured" not in rows["a"]
    fresh = long_run_why(state, short_rooms(T), NAMES, EMITTERS, None, quiet={})
    assert fresh is not None
    assert "quiet_thermometers" not in facts(fresh)
    assert all("last_measured" not in facts(row) for row in fresh.rows)
