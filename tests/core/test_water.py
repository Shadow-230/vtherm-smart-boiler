"""W32 step 3: the pure rules that choose the boiler's water — who calls for it (R1), each
group's own water (R2), the highest need of the groups that call or are held (R3), the cap of
the unmixed circuits (R4), the hold and the first water after a pause (R5), what fails (R7).

Written from the plan (``plan-w32-water-by-callers.md``) and the step's interface contract, not
from the code. The numbers are worked out by hand from two curves with an exponent of 1, whose
span is 40 K (room 20 °C, design point -20 °C):

* the floor's curve: 40 °C at its design point, so 30 °C at 0 °C outdoors, 35 °C at -10 °C and
  25 °C at +10 °C;
* the radiators' water is handed in as a number (``main_water``), 40 °C unless a test says
  otherwise.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping

import pytest

from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.demand import boiler_demand, zone_wants_heat
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import (
    EXCESS_BOUNDS_K,
    EXCESS_DEFAULT_K,
    HOLD_CYCLES,
    HOLD_S,
    Mixer,
    WaterChoice,
    WaterDecision,
    WaterGroup,
    WaterState,
    choose,
    direct_cap,
    excess_now,
    follow,
    group_water,
    hold_s,
    started,
    water_callers,
)
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
)

NOW = 100_000.0
AGE = 600.0
MIN = 60.0

FLOOR_CURVE = HeatingCurve(design_outdoor=-20.0, design_flow=40.0, room=20.0, exponent=1.0)
OUTDOOR = 0.0  # the floor's curve gives 30 °C here
FLOOR_AT_0 = 30.0
RADIATORS = 40.0
ROOMS = ("bath", "bed", "living", "kitchen")

MAIN = WaterGroup(MAIN_GROUP, rest=True)
# Layout 3: a floor behind a motor-driven mixing valve, its own curve, the default 5 K excess.
FLOOR = WaterGroup(
    "floor",
    frozenset({"bath"}),
    choice=WaterChoice.CURVE,
    curve=FLOOR_CURVE,
    mixer=Mixer.MOTOR,
    highest=40.0,
)
# A second mixed circuit with a fixed water: 28 + 5 = 33 °C at the boiler.
BED = WaterGroup(
    "bed",
    frozenset({"bed"}),
    choice=WaterChoice.FIXED,
    fixed=28.0,
    mixer=Mixer.MOTOR,
    highest=40.0,
)


# --- helpers ---------------------------------------------------------------------------------


def room(zid: str, t: float = NOW, *, calls: bool = False, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("device_active", calls)
    return ZoneState(zid, reported_at=t, **kw)


def rooms_at(
    t: float,
    calling: Collection[str] = (),
    cycles: Mapping[str, object] | None = None,
    names: tuple[str, ...] = ROOMS,
) -> list[ZoneState]:
    cycles = cycles or {}
    return [room(z, t, calls=z in calling, cycle_s=cycles.get(z)) for z in names]


def step(
    prev: WaterState | None,
    groups,
    calling: Collection[str] = (),
    *,
    t: float = NOW,
    cycles: Mapping[str, object] | None = None,
    main_water: float = RADIATORS,
    outdoor: float | None = OUTDOOR,
    needs: Mapping[str, object] | None = None,
    asking: Collection[str] = (),
    closed: Collection[str] = (),
    zones: list[ZoneState] | None = None,
    start: bool = True,
) -> tuple[WaterState, WaterDecision]:
    """One cycle as the plugin runs it: who calls, ``follow``, ``choose``, and — where a
    setpoint was decided from a group that claims, and ``start`` — ``started``, as the caller
    does once it has decided the setpoint. Returns the state to carry to the next cycle."""
    prev = prev if prev is not None else WaterState()
    zones = zones if zones is not None else rooms_at(t, calling, cycles)
    callers = water_callers(zones, t, AGE)
    state = follow(prev, groups, zones, callers, t, asking=asking, closed=closed)
    decision = choose(
        state,
        groups,
        zones,
        callers,
        main_water=main_water,
        outdoor=outdoor,
        now=t,
        max_age=AGE,
        needs=needs or {},
        asking=asking,
        closed=closed,
    )
    if start and decision.source.basis is not WaterBasis.NOBODY:
        state = started(state)
    return state, decision


def water(groups, calling: Collection[str] = (), **kw) -> float:
    """The value of the first cycle of a house at rest."""
    return step(None, groups, calling, **kw)[1].value


def need_of(decision: WaterDecision, group_id: str):
    [need] = [n for n in decision.needs if n.group_id == group_id]
    return need


# --- the constants and the groups -------------------------------------------------------------


def test_the_constants_are_the_plans() -> None:
    assert HOLD_S == 15 * MIN  # R5.1, Q3 answered a
    assert HOLD_CYCLES == 1
    assert EXCESS_DEFAULT_K == 5.0  # R3.2
    assert EXCESS_BOUNDS_K == (0.0, 20.0)
    assert (WaterChoice.MAIN, WaterChoice.CURVE, WaterChoice.FIXED) == (
        "main_curve",
        "own_curve",
        "fixed",
    )
    assert (Mixer.NONE, Mixer.MOTOR, Mixer.FIXED_VALVE) == ("none", "motor", "fixed_valve")


def test_a_group_has_the_cautious_defaults() -> None:
    group = WaterGroup("g")
    assert group.zones == frozenset()
    assert group.choice is WaterChoice.MAIN
    assert (group.fixed, group.curve, group.highest) == (None, None, None)
    assert group.mixer is Mixer.NONE
    assert group.excess == EXCESS_DEFAULT_K
    assert group.rest is False


def test_there_is_no_every_room_any_more() -> None:
    """``rest`` is the one catch-all: the rooms no other group lists."""
    with pytest.raises(TypeError, match=r"."):
        WaterGroup("g", every_room=True)  # type: ignore[call-arg]


@pytest.mark.parametrize("excess", [0.0, 0.5, 20.0])
def test_the_excess_bounds_are_inclusive(excess: float) -> None:
    assert WaterGroup("g", mixer=Mixer.MOTOR, excess=excess).excess == excess


@pytest.mark.parametrize("excess", [-0.1, -5.0, 20.1, 50.0])
def test_an_excess_out_of_range_is_refused(excess: float) -> None:
    with pytest.raises(ValueError, match=r"."):
        WaterGroup("g", mixer=Mixer.MOTOR, excess=excess)


BAD_NUMBERS = [float("nan"), float("inf"), -float("inf"), True, False, "40", ""]


@pytest.mark.parametrize("excess", [*BAD_NUMBERS, None])
def test_an_excess_that_is_no_finite_number_is_refused(excess) -> None:
    with pytest.raises(ValueError, match=r"."):
        WaterGroup("g", mixer=Mixer.MOTOR, excess=excess)


@pytest.mark.parametrize("fixed", [*BAD_NUMBERS, None])
def test_a_fixed_water_needs_a_finite_number(fixed) -> None:
    with pytest.raises(ValueError, match=r"."):
        WaterGroup("g", choice=WaterChoice.FIXED, fixed=fixed)


def test_a_fixed_water_with_a_number_is_made() -> None:
    assert WaterGroup("g", choice=WaterChoice.FIXED, fixed=33.0).fixed == 33.0


def test_an_own_curve_needs_a_curve() -> None:
    with pytest.raises(ValueError, match=r"."):
        WaterGroup("g", choice=WaterChoice.CURVE)
    assert WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE).curve is FLOOR_CURVE


@pytest.mark.parametrize("highest", BAD_NUMBERS)
def test_a_highest_water_that_is_no_finite_number_is_refused(highest) -> None:
    with pytest.raises(ValueError, match=r"."):
        WaterGroup("g", highest=highest)


def test_a_highest_water_may_be_missing_or_a_number() -> None:
    assert WaterGroup("g").highest is None
    assert WaterGroup("g", highest=45.0).highest == 45.0


def test_a_group_cannot_be_changed() -> None:
    group = WaterGroup("g")
    with pytest.raises(AttributeError):
        group.excess = 9.0  # type: ignore[misc]


# --- R1: who calls ----------------------------------------------------------------------------


def test_a_relay_room_calls_while_its_device_is_active() -> None:
    zones = [room("a", calls=True), room("b", calls=False)]
    assert water_callers(zones, NOW, AGE) == frozenset({"a"})


def test_a_relay_whose_device_is_off_does_not_call_whatever_share_it_last_had() -> None:
    zones = [room("a", device_active=False, on_percent=0.6)]
    assert water_callers(zones, NOW, AGE) == frozenset()


def test_a_valve_room_calls_while_its_valve_is_open() -> None:
    zones = [
        room("a", device_active=None, valve_open=0.3),
        room("b", device_active=None, valve_open=0.0),
    ]
    assert water_callers(zones, NOW, AGE) == frozenset({"a"})


def test_a_climate_room_calls_by_its_action() -> None:
    zones = [
        room("a", device_active=None, calling=True),
        room("b", device_active=None, calling=False),
    ]
    assert water_callers(zones, NOW, AGE) == frozenset({"a"})


def test_an_auto_room_calls_only_while_it_heats() -> None:
    zones = [
        room("heats", auto_mode=True, calling=True),
        room("cools", auto_mode=True, calling=False, device_active=True, on_percent=0.8),
    ]
    assert water_callers(zones, NOW, AGE) == frozenset({"heats"})


def test_every_room_that_zone_wants_heat_accepts_calls() -> None:
    zones = [
        room("relay", calls=True),
        room("valve", device_active=None, valve_open=0.5),
        room("climate", device_active=None, calling=True),
        room("auto", auto_mode=True, calling=True),
        room("off", calls=False),
    ]
    assert water_callers(zones, NOW, AGE) == frozenset(
        z.zone_id for z in zones if zone_wants_heat(z)
    )


def _idle_head(t: float = NOW, **kw) -> ZoneState:
    """A head under VT's direct valve control that reports "idle" with its valve open: VT's own
    action says "heating", its device is not active."""
    kw.setdefault("valve_regulated", True)
    kw.setdefault("calling", True)
    kw.setdefault("device_active", False)
    kw.setdefault("valve_open", 0.6)
    kw.setdefault("on_percent", 0.6)
    return room("head", t, **kw)


def test_an_idle_head_with_an_open_valve_calls_for_the_water_alone() -> None:
    head = _idle_head()
    assert water_callers([head], NOW, AGE) == frozenset({"head"})
    # The boiler's own demand does not change (R1): the plugin does not count such a room.
    assert zone_wants_heat(head) is False
    assert boiler_demand([head], NOW, AGE, False).zones_wanting == 0


def test_an_idle_head_calls_also_in_an_auto_mode() -> None:
    assert water_callers([_idle_head(auto_mode=True)], NOW, AGE) == frozenset({"head"})


def test_an_idle_head_not_under_direct_valve_control_does_not_call() -> None:
    assert water_callers([_idle_head(valve_regulated=False)], NOW, AGE) == frozenset()


def test_the_share_last_applied_never_makes_a_head_call() -> None:
    """The head is lost: VT's share stays above 0, its action does not say "heating"."""
    for calling in (False, None):
        head = _idle_head(calling=calling, valve_open=0.9, on_percent=0.9)
        assert water_callers([head], NOW, AGE) == frozenset()


@pytest.mark.parametrize("enabled", [False, None])
def test_a_head_in_a_mode_that_does_not_heat_does_not_call(enabled) -> None:
    """Cooling, "Stopped" or a mode not read: even with VT's action at "heating"."""
    assert water_callers([_idle_head(heating_enabled=enabled)], NOW, AGE) == frozenset()


def test_a_head_that_calls_with_its_device_active_calls() -> None:
    head = _idle_head(device_active=True)
    assert water_callers([head], NOW, AGE) == frozenset({"head"})


def test_a_room_on_two_circuits_calls_for_both() -> None:
    both = WaterGroup("floor", frozenset({"bath"}), mixer=Mixer.MOTOR)
    other = WaterGroup("rads", frozenset({"bath", "living"}))
    state, _decision = step(None, [both, other], {"bath"})
    assert set(state.called_at) == {"floor", "rads"}
    assert state.called_by["floor"] == ("bath",)
    assert state.called_by["rads"] == ("bath",)


@pytest.mark.parametrize(
    "zone",
    [
        ZoneState("a", heating_enabled=True, device_active=True),  # nothing reported
        room("a", NOW - 2 * AGE, calls=True),  # stale
        room("a", calls=True, started=False),  # VT has not started it
        room("a", calls=True, heating_enabled=None),  # mode not known
    ],
)
def test_an_unknown_room_never_calls(zone: ZoneState) -> None:
    assert water_callers([zone], NOW, AGE) == frozenset()


def test_an_unknown_head_never_calls() -> None:
    assert water_callers([_idle_head(NOW - 2 * AGE)], NOW, AGE) == frozenset()


def test_all_rooms_unknown_nobody_calls() -> None:
    zones = [room(z, NOW - 2 * AGE, calls=True) for z in ROOMS]
    assert water_callers(zones, NOW, AGE) == frozenset()
    _state, decision = step(None, [FLOOR, MAIN], zones=zones)
    assert decision.source.basis is WaterBasis.NOBODY
    assert set(decision.source.unknown_rooms) == set(ROOMS)
    assert math.isfinite(decision.value)


def test_the_unknown_rooms_are_named_in_every_basis() -> None:
    """``source.unknown_rooms``: every room of which VT gives nothing now, whatever its group
    and whatever the basis."""

    def zones_at(t: float, calling) -> list[ZoneState]:
        return [
            room("bath", t, calls="bath" in calling),
            room("bed", t, calls="bed" in calling),
            room("living", t, calls="living" in calling),
            room("kitchen", NOW - 2 * AGE),  # silent
        ]

    state, calling = step(None, [FLOOR, MAIN], zones=zones_at(NOW, {"bath"}))
    assert calling.source.basis is WaterBasis.CALLING
    assert calling.source.unknown_rooms == ("kitchen",)
    state, held = step(state, [FLOOR, MAIN], t=NOW + MIN, zones=zones_at(NOW + MIN, ()))
    assert held.source.basis is WaterBasis.HELD
    assert held.source.unknown_rooms == ("kitchen",)
    _state, nobody = step(
        state, [FLOOR, MAIN], t=NOW + 2 * HOLD_S, zones=zones_at(NOW + 2 * HOLD_S, ())
    )
    assert nobody.source.basis is WaterBasis.NOBODY
    assert nobody.source.unknown_rooms == ("kitchen",)


def test_no_unknown_room_is_named_where_all_are_known() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"})
    assert decision.source.unknown_rooms == ()


def test_an_unknown_room_that_is_in_no_group_is_named_too() -> None:
    zones = [room("bath", calls=True), room("ghost", NOW - 2 * AGE)]
    _state, decision = step(None, [FLOOR], zones=zones)
    assert decision.source.unknown_rooms == ("ghost",)


def test_one_unknown_room_does_not_stop_the_others() -> None:
    zones = [room("a", NOW - 2 * AGE, calls=True), room("b", calls=True)]
    assert water_callers(zones, NOW, AGE) == frozenset({"b"})


def test_an_unavailable_device_does_not_call_with_a_last_share_above_zero() -> None:
    """VT gives "not active" for a device that is unavailable (Q6): no call, whatever share or
    opening was applied last."""
    zones = [room("a", device_active=False, on_percent=0.7, valve_open=0.7, calling=True)]
    assert water_callers(zones, NOW, AGE) == frozenset()


@pytest.mark.parametrize("enabled", [False, None])
def test_a_room_that_cools_or_is_off_does_not_call(enabled) -> None:
    zones = [room("a", heating_enabled=enabled, device_active=True, calling=True)]
    assert water_callers(zones, NOW, AGE) == frozenset()


def test_an_auto_room_that_cools_does_not_call() -> None:
    zones = [room("a", auto_mode=True, calling=False, valve_regulated=True, device_active=False)]
    assert water_callers(zones, NOW, AGE) == frozenset()


def test_no_rooms_no_callers() -> None:
    assert water_callers([], NOW, AGE) == frozenset()
    assert water_callers([], NOW, None) == frozenset()


def test_without_a_max_age_a_reported_room_counts() -> None:
    assert water_callers([room("a", NOW - 10_000, calls=True)], NOW, None) == frozenset({"a"})


# --- R5: the hold --------------------------------------------------------------------------------


def test_the_hold_is_15_minutes_without_a_known_cycle() -> None:
    assert hold_s([]) == HOLD_S == 900.0
    assert hold_s([None, None]) == HOLD_S


def test_a_short_cycle_does_not_shorten_the_hold() -> None:
    assert hold_s([300.0, 600.0, 900.0]) == 900.0


def test_a_longer_cycle_makes_the_hold_one_cycle_long() -> None:
    assert hold_s([600.0, 1800.0, None]) == 1800.0
    assert hold_s([901.0]) == 901.0
    assert hold_s(iter([1200.0])) == 1200.0  # any iterable


@pytest.mark.parametrize(
    "bad", [float("nan"), float("inf"), -float("inf"), 0.0, -600.0, True, "1800", None]
)
def test_a_cycle_that_is_not_valid_counts_for_nothing(bad) -> None:
    assert hold_s([bad]) == HOLD_S
    assert hold_s([bad, 1200.0]) == 1200.0  # the valid one still counts


@pytest.mark.parametrize(
    ("gap", "held"),
    [
        (HOLD_S - MIN, True),
        (HOLD_S - 1.0, True),
        (HOLD_S, False),  # at exactly its length the hold is over
        (HOLD_S + 1.0, False),
        (HOLD_S + MIN, False),
    ],
)
def test_the_hold_by_time_just_under_at_and_just_over(gap: float, held: bool) -> None:
    state, first = step(None, [FLOOR, MAIN], {"bath"})
    assert first.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    state, later = step(state, [FLOOR, MAIN], (), t=NOW + gap)
    if held:
        assert later.source.basis is WaterBasis.HELD
        assert later.source.groups == ("floor",)
        assert later.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
        assert state.start_pending is False
    else:
        assert later.source.basis is WaterBasis.NOBODY
        assert later.value == RADIATORS
        assert state.start_pending is True


@pytest.mark.parametrize(
    ("cycle", "gap", "held"),
    [(1800.0, 1800.0 - 1.0, True), (1800.0, 1800.0, False), (1200.0, 1200.0, False)],
)
def test_the_hold_by_cycle_at_exactly_its_length_is_over(cycle, gap, held) -> None:
    cycles = {"bath": cycle}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    _state, later = step(state, [FLOOR, MAIN], (), t=NOW + gap, cycles=cycles)
    assert (later.source.basis is WaterBasis.HELD) is held


@pytest.mark.parametrize(
    ("cycle", "gap", "held"),
    [
        (1800.0, 1800.0 - 1.0, True),
        (1800.0, 1800.0 + 1.0, False),
        (1200.0, 1200.0 - 1.0, True),
        (1200.0, 1200.0 + 1.0, False),
        (600.0, HOLD_S - 1.0, True),  # a short cycle: the 15 minutes stand
        (600.0, HOLD_S + 1.0, False),
        (float("nan"), HOLD_S + 1.0, False),  # a cycle that is no number counts for nothing
        (float("inf"), HOLD_S + 1.0, False),
        ("1800", HOLD_S + 1.0, False),
        (-1800.0, HOLD_S + 1.0, False),
        (None, HOLD_S + 1.0, False),
    ],
)
def test_the_hold_by_the_cycle_of_the_slowest_room(cycle, gap: float, held: bool) -> None:
    cycles = {"bath": cycle}
    state, _first = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    state, later = step(state, [FLOOR, MAIN], (), t=NOW + gap, cycles=cycles)
    assert (later.source.basis is WaterBasis.HELD) is held
    assert state.start_pending is (not held)


def test_the_hold_follows_the_slowest_room_of_the_group() -> None:
    group = WaterGroup("floor", frozenset({"bath", "bed"}), mixer=Mixer.MOTOR)
    cycles = {"bath": 600.0, "bed": 1800.0}
    state, _ = step(None, [group, MAIN], {"bath"}, cycles=cycles)
    state, later = step(state, [group, MAIN], (), t=NOW + 1700.0, cycles=cycles)
    assert later.source.basis is WaterBasis.HELD  # the bed's 1800 s, though the bath called


def test_the_cycle_of_a_room_of_another_group_does_not_lengthen_the_hold() -> None:
    cycles = {"living": 3600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    state, later = step(state, [FLOOR, MAIN], (), t=NOW + HOLD_S + 1.0, cycles=cycles)
    assert later.source.basis is WaterBasis.NOBODY
    assert state.start_pending is True


def test_a_room_that_leaves_out_a_cycle_keeps_the_hold_while_the_gap_is_shorter() -> None:
    """A cycle of 10 minutes left out whole: the water holds for the 15 minutes."""
    cycles = {"bath": 600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    state, gap = step(state, [FLOOR, MAIN], (), t=NOW + 800.0, cycles=cycles)
    assert gap.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 1000.0, cycles=cycles)
    assert again.after_pause is False  # no pause happened in between
    assert again.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_a_room_that_leaves_out_more_than_the_hold_lets_the_water_fall_and_rise() -> None:
    cycles = {"bath": 600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    state, fallen = step(state, [FLOOR, MAIN], (), t=NOW + 1000.0, cycles=cycles)
    assert fallen.value == RADIATORS
    assert fallen.source.basis is WaterBasis.NOBODY
    state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 1100.0, cycles=cycles)
    assert again.after_pause is True
    assert again.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_the_hold_serves_every_room_whatever_its_device() -> None:
    """Q4, a: a head under direct valve control is held like a relay room."""
    group = WaterGroup("floor", frozenset({"head"}), mixer=Mixer.MOTOR)
    zones = [_idle_head()]
    state, first = step(None, [group, MAIN], zones=zones)
    assert first.source.basis is WaterBasis.CALLING
    shut = [room("head", NOW + 300.0, valve_regulated=True, calling=False, device_active=False)]
    state, later = step(state, [group, MAIN], t=NOW + 300.0, zones=shut)
    assert later.source.basis is WaterBasis.HELD


# --- R5.3: the first water after a pause ------------------------------------------------------


def test_a_fresh_state_waits_for_a_start_and_remembers_nothing() -> None:
    fresh = WaterState()
    assert fresh.start_pending is True
    assert dict(fresh.called_at) == {}
    assert dict(fresh.called_by) == {}
    assert dict(fresh.hold_for) == {}


def test_started_clears_the_pending_start_and_changes_nothing_else() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, start=False)
    assert state.start_pending is True
    after = started(state)
    assert after.start_pending is False
    assert dict(after.called_at) == dict(state.called_at)
    assert dict(after.called_by) == dict(state.called_by)
    assert dict(after.hold_for) == dict(state.hold_for)
    assert state.start_pending is True  # the state given is not changed


def test_the_first_call_after_a_pause_is_marked() -> None:
    _state, decision = step(WaterState(), [FLOOR, MAIN], {"bath"})
    assert decision.after_pause is True
    assert decision.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_a_start_stays_pending_until_the_caller_says_it_has_started() -> None:
    """A setpoint not decided yet (a blocker, hot water): the next cycle is still the start."""
    state, first = step(None, [FLOOR, MAIN], {"bath"}, start=False)
    assert first.after_pause is True
    state, second = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 20.0, start=False)
    assert second.after_pause is True
    state, third = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 40.0)  # started now
    assert third.after_pause is True
    _state, fourth = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 60.0)
    assert fourth.after_pause is False


def test_nobody_calling_after_a_pause_is_no_start() -> None:
    state, decision = step(WaterState(), [FLOOR, MAIN], ())
    assert decision.after_pause is False
    assert state.start_pending is True


def test_a_call_while_the_house_is_heating_is_no_start() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    assert state.start_pending is False
    state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 20.0)
    assert again.after_pause is False


def test_the_gap_while_held_is_not_a_pause_and_the_call_after_it_no_start() -> None:
    state, first = step(None, [FLOOR, MAIN], {"bath"})
    assert first.after_pause is True
    state, held = step(state, [FLOOR, MAIN], (), t=NOW + 400.0)
    assert (held.after_pause, state.start_pending) == (False, False)
    state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 500.0)
    assert again.after_pause is False


def test_a_start_after_every_hold_ran_out_is_marked_again() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    state, nobody = step(state, [FLOOR, MAIN], (), t=NOW + HOLD_S + 1.0)
    assert state.start_pending is True
    assert nobody.after_pause is False
    _state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + HOLD_S + 100.0)
    assert again.after_pause is True


def test_one_group_still_held_means_no_new_start_for_a_group_that_calls_now() -> None:
    groups = [FLOOR, BED, MAIN]
    state, _ = step(None, groups, {"bath"}, t=NOW)
    state, second = step(state, groups, {"bed"}, t=NOW + 800.0)  # the floor is held
    assert second.after_pause is False
    # The floor's hold has run out; the bed's still runs, nobody calls.
    state, third = step(state, groups, (), t=NOW + 1000.0)
    assert state.start_pending is False
    assert third.source.groups == ("bed",)
    assert third.value == 28.0 + EXCESS_DEFAULT_K
    state, fourth = step(state, groups, {"bath"}, t=NOW + 1100.0)
    assert fourth.after_pause is False
    assert fourth.value == FLOOR_AT_0 + EXCESS_DEFAULT_K  # the floor (35) over the bed (33)


def test_a_start_is_pending_again_only_when_the_last_hold_runs_out() -> None:
    groups = [FLOOR, BED, MAIN]
    state, _ = step(None, groups, {"bath"}, t=NOW)
    state, _ = step(state, groups, {"bed"}, t=NOW + 800.0)
    state, still = step(state, groups, (), t=NOW + 800.0 + HOLD_S - 1.0)
    assert state.start_pending is False
    assert still.source.basis is WaterBasis.HELD
    state, over = step(state, groups, (), t=NOW + 800.0 + HOLD_S + 1.0)
    assert state.start_pending is True
    assert over.source.basis is WaterBasis.NOBODY


def test_the_first_decision_long_after_the_first_call_is_still_a_start() -> None:
    """The recognition period: the plugin decides its first setpoint long after the rooms began
    calling; the state it starts from is fresh, so the start is pending and the call is stamped
    at the time of this decision."""
    later = NOW + 10 * HOLD_S
    state, decision = step(None, [FLOOR, MAIN], {"bath"}, t=later)
    assert decision.source.basis is WaterBasis.CALLING
    assert decision.after_pause is True
    assert state.called_at["floor"] == later
    assert decision.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_a_fresh_state_put_in_by_the_caller_ends_every_claim() -> None:
    """ "Stopped", the boiler's fault, the outdoor cut-off: the caller puts in a fresh state and
    nobody claims, whoever calls — the stamps are what a claim stands on."""
    zones = rooms_at(NOW, {"bath", "living"})
    callers = water_callers(zones, NOW, AGE)
    decision = choose(
        WaterState(),
        [FLOOR, MAIN],
        zones,
        callers,
        main_water=RADIATORS,
        outdoor=OUTDOOR,
        now=NOW,
        max_age=AGE,
    )
    assert decision.source.basis is WaterBasis.NOBODY
    assert all(not need.claims for need in decision.needs)
    assert decision.after_pause is False
    assert decision.value == RADIATORS


def test_after_a_fresh_state_the_next_call_is_a_new_start() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    assert state.start_pending is False
    state, stopped = step(WaterState(), [FLOOR, MAIN], (), t=NOW + 20.0)  # "Stopped"
    assert stopped.source.basis is WaterBasis.NOBODY
    _state, again = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 40.0)
    assert again.after_pause is True


# --- the hold's length is kept with the call ----------------------------------------------------


def test_the_hold_length_is_worked_out_when_a_group_calls() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles={"bath": 1800.0})
    assert state.hold_for["floor"] == 1800.0
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    assert state.hold_for["floor"] == HOLD_S
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles={"bath": 600.0})
    assert state.hold_for["floor"] == HOLD_S


def test_the_hold_length_is_worked_out_again_at_the_next_call() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles={"bath": 1800.0})
    state, _ = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 20.0, cycles={"bath": 600.0})
    assert state.hold_for["floor"] == HOLD_S


def test_a_group_that_never_called_has_no_hold_length_and_a_removed_one_loses_it() -> None:
    state, _ = step(None, [FLOOR, BED, MAIN], {"bed"}, cycles={"bed": 1800.0})
    assert "floor" not in state.hold_for
    assert state.hold_for["bed"] == 1800.0
    state, _ = step(state, [FLOOR, MAIN], (), t=NOW + 20.0)
    assert "bed" not in state.hold_for


def test_a_room_that_falls_silent_does_not_shorten_a_running_hold() -> None:
    """A room with a cycle of 60 minutes calls, then falls silent (its data stale): the hold it
    began runs its 60 minutes, not 15."""
    cycles = {"bath": 3600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)

    def silent_bath(t: float) -> list[ZoneState]:
        return [room("bath", NOW - 2 * AGE), *rooms_at(t)[1:]]

    state, held = step(state, [FLOOR, MAIN], t=NOW + 1800.0, zones=silent_bath(NOW + 1800.0))
    assert held.source.basis is WaterBasis.HELD
    assert held.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    state, still = step(state, [FLOOR, MAIN], t=NOW + 3599.0, zones=silent_bath(NOW + 3599.0))
    assert still.source.basis is WaterBasis.HELD
    _state, over = step(state, [FLOOR, MAIN], t=NOW + 3601.0, zones=silent_bath(NOW + 3601.0))
    assert over.source.basis is WaterBasis.NOBODY


def test_a_room_whose_cycle_is_no_longer_read_does_not_shorten_a_running_hold() -> None:
    cycles = {"bath": 3600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    _state, held = step(state, [FLOOR, MAIN], (), t=NOW + 2000.0)  # no cycle given any more
    assert held.source.basis is WaterBasis.HELD


def test_vt_reloaded_in_the_hold_leaves_the_hold_as_it_was() -> None:
    """VT reloads: for a while no room is read at all. The hold of 60 minutes runs on."""
    cycles = {"bath": 3600.0}
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, cycles=cycles)
    state, held = step(state, [FLOOR, MAIN], t=NOW + 600.0, zones=[])
    assert held.source.basis is WaterBasis.HELD
    assert held.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    state, held = step(state, [FLOOR, MAIN], t=NOW + 3500.0, zones=[])
    assert held.source.basis is WaterBasis.HELD
    _state, over = step(state, [FLOOR, MAIN], t=NOW + 3601.0, zones=[])
    assert over.source.basis is WaterBasis.NOBODY


def test_a_tie_between_a_calling_and_a_held_group_is_calling() -> None:
    a = WaterGroup("a", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=30.0)
    b = WaterGroup("b", frozenset({"bed"}), choice=WaterChoice.FIXED, fixed=30.0)
    groups = [a, b, MAIN]
    state, _ = step(None, groups, {"bed"}, main_water=20.0)
    _state, decision = step(state, groups, {"bath"}, t=NOW + 60.0, main_water=20.0)
    assert decision.value == 30.0
    assert decision.source.basis is WaterBasis.CALLING
    assert decision.source.groups == ("a", "b")
    assert "bath" in decision.source.rooms


def test_a_held_group_with_the_higher_need_beats_a_calling_one() -> None:
    state, _ = step(None, [FLOOR, BED, MAIN], {"bath"})  # the floor: 35
    _state, decision = step(state, [FLOOR, BED, MAIN], {"bed"}, t=NOW + 60.0)  # the bed: 33
    assert decision.value == 35.0
    assert decision.source.basis is WaterBasis.HELD
    assert decision.source.groups == ("floor",)


def test_heating_stopped_keeps_no_new_claim_the_hold_runs_out_as_it_was() -> None:
    """Every room is put out of heating after a call: nothing is stamped again, the hold runs
    from the last call — held to its end, then nobody."""
    state, _ = step(None, [FLOOR, MAIN], {"bath"})

    def off(t: float) -> list[ZoneState]:
        return [room(z, t, heating_enabled=False, device_active=True) for z in ROOMS]

    state, early = step(state, [FLOOR, MAIN], t=NOW + MIN, zones=off(NOW + MIN))
    assert early.source.basis is WaterBasis.HELD
    assert early.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    assert state.called_at["floor"] == NOW
    last = NOW + HOLD_S - 1.0
    state, last_held = step(state, [FLOOR, MAIN], t=last, zones=off(last))
    assert last_held.source.basis is WaterBasis.HELD
    assert state.called_at["floor"] == NOW
    over = NOW + HOLD_S + 1.0
    state, ended = step(state, [FLOOR, MAIN], t=over, zones=off(over))
    assert ended.source.basis is WaterBasis.NOBODY
    assert ended.value == RADIATORS
    assert state.start_pending is True


# --- follow: when each group last called ------------------------------------------------------


def test_a_group_that_calls_is_stamped_with_now_and_its_callers() -> None:
    zones = rooms_at(NOW, {"bath", "living"})
    callers = water_callers(zones, NOW, AGE)
    state = follow(WaterState(), [FLOOR, MAIN], zones, callers, NOW)
    assert state.called_at == {"floor": NOW, MAIN_GROUP: NOW}
    assert state.called_by["floor"] == ("bath",)
    assert state.called_by[MAIN_GROUP] == ("living",)
    assert state.start_pending is True  # not started until the caller says so


def test_a_group_that_does_not_call_keeps_its_last_call() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    state, _ = step(state, [FLOOR, MAIN], {"living"}, t=NOW + 60.0)
    assert state.called_at["floor"] == NOW
    assert state.called_by["floor"] == ("bath",)  # who called last
    assert state.called_at[MAIN_GROUP] == NOW + 60.0


def test_a_group_that_never_called_has_no_stamp() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    assert MAIN_GROUP not in state.called_at
    assert MAIN_GROUP not in state.called_by


def test_the_rest_group_takes_the_rooms_listed_in_no_other_group() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    assert MAIN_GROUP not in state.called_at
    state, _ = step(None, [FLOOR, MAIN], {"living", "kitchen"})
    assert set(state.called_by[MAIN_GROUP]) == {"living", "kitchen"}
    assert "floor" not in state.called_at


def test_a_group_whose_own_request_is_on_calls_without_a_room() -> None:
    other = WaterGroup(
        "other", choice=WaterChoice.FIXED, fixed=33.0, mixer=Mixer.MOTOR, highest=40.0
    )
    state, decision = step(None, [other, MAIN], (), asking={"other"})
    assert state.called_at == {"other": NOW}
    assert decision.source.basis is WaterBasis.CALLING
    assert decision.source.groups == ("other",)
    assert decision.value == 33.0 + EXCESS_DEFAULT_K


def test_asking_for_a_group_that_does_not_exist_is_ignored() -> None:
    state, decision = step(None, [FLOOR, MAIN], (), asking={"ghost"})
    assert "ghost" not in state.called_at
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == RADIATORS


def test_asking_ends_and_the_hold_runs() -> None:
    other = WaterGroup("other", choice=WaterChoice.FIXED, fixed=33.0, mixer=Mixer.MOTOR)
    state, _ = step(None, [other, MAIN], (), asking={"other"})
    state, held = step(state, [other, MAIN], (), t=NOW + HOLD_S - 1.0)
    assert held.source.basis is WaterBasis.HELD
    state, over = step(state, [other, MAIN], (), t=NOW + HOLD_S + 1.0)
    assert over.source.basis is WaterBasis.NOBODY


def stamped(**called: float) -> WaterState:
    """A state in which each named group called at the time given, with the 15 minutes' hold, by
    its first room — what ``follow`` leaves after a start."""
    return WaterState(
        called_at=dict(called),
        called_by=dict.fromkeys(called, ("bath",)),
        hold_for=dict.fromkeys(called, HOLD_S),
        start_pending=False,
    )


def test_a_removed_group_is_forgotten() -> None:
    before = stamped(floor=NOW - 10.0, gone=NOW - 10.0)
    zones = rooms_at(NOW)
    state = follow(before, [FLOOR, MAIN], zones, frozenset(), NOW)
    assert set(state.called_at) == {"floor"}
    assert set(state.called_by) == {"floor"}
    assert set(state.hold_for) == {"floor"}


def test_a_group_removed_in_the_hold_holds_nothing() -> None:
    state, _ = step(None, [FLOOR, BED, MAIN], {"bed"})
    state, decision = step(state, [FLOOR, MAIN], (), t=NOW + 60.0)  # the bed's circuit is gone
    assert "bed" not in state.called_at
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == RADIATORS
    assert state.start_pending is True


def test_a_stale_state_naming_a_group_that_is_gone_does_not_claim() -> None:
    zones = rooms_at(NOW)
    stale = stamped(gone=NOW - 1.0)
    decision = choose(
        stale,
        [FLOOR, MAIN],
        zones,
        frozenset(),
        main_water=RADIATORS,
        outdoor=OUTDOOR,
        now=NOW,
        max_age=AGE,
    )
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == RADIATORS


@pytest.mark.parametrize("ahead", [MIN, 86_400.0])
def test_a_clock_set_back_counts_the_last_call_from_now(ahead: float) -> None:
    before = stamped(floor=NOW + ahead)
    zones = rooms_at(NOW)
    state = follow(before, [FLOOR, MAIN], zones, frozenset(), NOW)
    assert state.called_at["floor"] == NOW
    # It holds for the hold from now, not for the minute or the day it lies ahead.
    later = NOW + HOLD_S + 1.0
    zones = rooms_at(later)
    state = follow(state, [FLOOR, MAIN], zones, frozenset(), later)
    assert state.start_pending is True
    decision = choose(
        state,
        [FLOOR, MAIN],
        zones,
        frozenset(),
        main_water=RADIATORS,
        outdoor=OUTDOOR,
        now=later,
        max_age=AGE,
    )
    assert decision.source.basis is WaterBasis.NOBODY


def test_a_clock_set_back_does_not_end_a_hold_early() -> None:
    before = stamped(floor=NOW + MIN)
    zones = rooms_at(NOW)
    state = follow(before, [FLOOR, MAIN], zones, frozenset(), NOW)
    assert state.start_pending is False
    decision = choose(
        state,
        [FLOOR, MAIN],
        zones,
        frozenset(),
        main_water=RADIATORS,
        outdoor=OUTDOOR,
        now=NOW,
        max_age=AGE,
    )
    assert decision.source.basis is WaterBasis.HELD
    assert decision.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_follow_does_not_change_what_it_is_given() -> None:
    before = stamped(floor=NOW - 5.0)
    zones = rooms_at(NOW, {"living"})
    follow(before, [FLOOR, MAIN], zones, water_callers(zones, NOW, AGE), NOW)
    assert dict(before.called_at) == {"floor": NOW - 5.0}
    assert dict(before.hold_for) == {"floor": HOLD_S}
    assert before.start_pending is False


# --- R2: the water of a group -----------------------------------------------------------------


def test_a_main_group_takes_the_main_water() -> None:
    assert group_water(MAIN, 47.0, OUTDOOR) == 47.0
    assert group_water(MAIN, 47.0, None) == 47.0


def test_a_fixed_group_gives_its_fixed_water() -> None:
    group = WaterGroup("g", choice=WaterChoice.FIXED, fixed=33.0)
    assert group_water(group, 55.0, -10.0) == 33.0
    assert group_water(group, 20.0, None) == 33.0


@pytest.mark.parametrize(("outdoor", "expected"), [(0.0, 30.0), (-10.0, 35.0), (10.0, 25.0)])
def test_an_own_curve_reads_the_outdoor_temperature(outdoor: float, expected: float) -> None:
    group = WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE)
    assert group_water(group, 55.0, outdoor) == pytest.approx(expected)


def test_an_own_curve_without_an_outdoor_temperature_gives_its_design_point() -> None:
    group = WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE)
    assert group_water(group, 20.0, None) == pytest.approx(40.0)


def test_own_water_never_passes_the_highest() -> None:
    fixed = WaterGroup("g", choice=WaterChoice.FIXED, fixed=50.0, highest=45.0)
    assert group_water(fixed, 20.0, OUTDOOR) == 45.0
    curve = WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE, highest=33.0)
    assert group_water(curve, 20.0, -10.0) == 33.0  # the curve wants 35
    assert group_water(curve, 20.0, 10.0) == pytest.approx(25.0)  # below it: untouched
    exact = WaterGroup("g", choice=WaterChoice.FIXED, fixed=45.0, highest=45.0)
    assert group_water(exact, 20.0, OUTDOOR) == 45.0


@pytest.mark.parametrize("outdoor", [float("nan"), float("inf"), -float("inf"), True, "5"])
def test_an_outdoor_temperature_that_is_no_number_never_gives_cold_water(outdoor) -> None:
    """A reading that is no number is a lost one: the design point, the warmer side — never the
    room's own temperature that a NaN would give through ``max``."""
    group = WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE)
    assert group_water(group, 20.0, outdoor) == pytest.approx(40.0)  # the design point


def test_excess_is_zero_without_a_mixer_and_for_the_main_curve() -> None:
    plain = WaterGroup("g", choice=WaterChoice.CURVE, curve=FLOOR_CURVE, excess=8.0)
    assert excess_now(plain, 30.0) == 0.0
    main_mixed = WaterGroup("g", mixer=Mixer.MOTOR, excess=8.0)
    assert excess_now(main_mixed, 40.0) == 0.0
    fixed_plain = WaterGroup("g", choice=WaterChoice.FIXED, fixed=30.0, excess=8.0)
    assert excess_now(fixed_plain, 30.0) == 0.0


@pytest.mark.parametrize("mixer", [Mixer.MOTOR, Mixer.FIXED_VALVE])
@pytest.mark.parametrize("choice", [WaterChoice.CURVE, WaterChoice.FIXED])
@pytest.mark.parametrize("water", [20.0, 35.0, 60.0])
def test_excess_behind_a_mixer_is_the_groups_constant(mixer, choice, water: float) -> None:
    group = WaterGroup("g", choice=choice, curve=FLOOR_CURVE, fixed=30.0, mixer=mixer, excess=8.0)
    assert excess_now(group, water) == 8.0


def test_excess_uses_the_default_when_the_group_has_no_other() -> None:
    assert excess_now(FLOOR, 30.0) == EXCESS_DEFAULT_K
    zero = WaterGroup("g", choice=WaterChoice.FIXED, fixed=30.0, mixer=Mixer.MOTOR, excess=0.0)
    assert excess_now(zero, 30.0) == 0.0


# --- R4: the cap of the unmixed circuits ------------------------------------------------------


def test_the_cap_is_the_lowest_highest_of_the_groups_without_a_mixer() -> None:
    groups = [
        WaterGroup("a", highest=45.0),
        WaterGroup("b", highest=35.0),
        WaterGroup("c", highest=50.0, mixer=Mixer.NONE),
        WaterGroup("mixed", highest=30.0, mixer=Mixer.MOTOR),  # behind a mixer: no cap
        WaterGroup("valve", highest=28.0, mixer=Mixer.FIXED_VALVE),
        WaterGroup("open"),  # no highest: no cap of its own here
    ]
    assert direct_cap(groups) == 35.0


def test_the_cap_with_one_unmixed_circuit() -> None:
    assert direct_cap([WaterGroup("a", highest=42.0), MAIN]) == 42.0


@pytest.mark.parametrize(
    "groups",
    [
        [],
        [MAIN],
        [FLOOR, BED],
        [WaterGroup("a", highest=30.0, mixer=Mixer.MOTOR)],
        [WaterGroup("a", highest=30.0, mixer=Mixer.FIXED_VALVE)],
        [WaterGroup("a"), WaterGroup("b")],
    ],
)
def test_no_cap_without_an_unmixed_circuit_that_has_a_highest(groups) -> None:
    assert direct_cap(groups) is None


def test_choose_does_not_apply_the_limits() -> None:
    floor = WaterGroup("floor", frozenset({"bath"}), highest=45.0)  # unmixed, on the main curve
    _state, decision = step(None, [floor, MAIN], {"living"}, main_water=60.0)
    assert decision.value == 60.0  # above the cap of 45: the limits come later
    assert direct_cap([floor, MAIN]) == 45.0


# --- R3: from the groups' water to the boiler's ----------------------------------------------


def test_layout_3_the_floor_alone_gets_its_water_plus_the_excess() -> None:
    state, decision = step(None, [FLOOR, MAIN], {"bath"})
    assert decision.value == 35.0
    assert decision.source.basis is WaterBasis.CALLING
    assert decision.source.groups == ("floor",)
    assert set(decision.source.rooms) == {"bath"}
    assert state.start_pending is False  # started: the setpoint was decided


def test_layout_3_the_radiators_alone_get_the_main_water() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"living"})
    assert decision.value == RADIATORS
    assert decision.source.groups == (MAIN_GROUP,)
    assert set(decision.source.rooms) == {"living"}


def test_layout_3_both_calling_the_higher_wins() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath", "living"})
    assert decision.value == RADIATORS  # 40 against 35
    assert decision.source.groups == (MAIN_GROUP,)
    # The floor's water is higher when the radiators' curve is cooler (mild weather).
    _state, mild = step(None, [FLOOR, MAIN], {"bath", "living"}, main_water=32.0)
    assert mild.value == 35.0
    assert mild.source.groups == ("floor",)


def test_the_example_of_the_plan() -> None:
    """Floor 33 °C, radiators 48 °C, the excess 5 K: 38 only the floor, 48 with the radiators,
    38 again after the hold."""
    floor = WaterGroup(
        "floor",
        frozenset({"bath"}),
        choice=WaterChoice.FIXED,
        fixed=33.0,
        mixer=Mixer.MOTOR,
        highest=40.0,
    )
    groups = [floor, MAIN]
    state, first = step(None, groups, {"bath"}, main_water=48.0)
    assert first.value == 38.0
    radiators_last = NOW + 5 * MIN
    state, both = step(state, groups, {"bath", "living"}, t=radiators_last, main_water=48.0)
    assert both.value == 48.0
    # The radiators stop calling; their hold keeps the water for 15 minutes.
    state, held = step(state, groups, {"bath"}, t=radiators_last + HOLD_S - 1.0, main_water=48.0)
    assert held.value == 48.0
    state, back = step(state, groups, {"bath"}, t=radiators_last + HOLD_S + 1.0, main_water=48.0)
    assert back.value == 38.0


def test_layout_7_every_circuit_behind_a_mixer_the_highest_of_all_with_each_excess() -> None:
    first = WaterGroup(
        "first",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.MOTOR,
    )  # 30 + 5 = 35
    second = WaterGroup(
        "second",
        frozenset({"bed"}),
        choice=WaterChoice.FIXED,
        fixed=45.0,
        mixer=Mixer.MOTOR,
        excess=3.0,
    )  # 45 + 3 = 48
    groups = [first, second]
    assert water(groups, {"bath"}) == 35.0
    assert water(groups, {"bed"}) == 48.0
    assert water(groups, {"bath", "bed"}) == 48.0


def test_layout_7_with_nobody_calling_the_water_waits_at_the_highest_own_water() -> None:
    first = WaterGroup(
        "first",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.MOTOR,
    )
    second = WaterGroup(
        "second",
        frozenset({"bed"}),
        choice=WaterChoice.FIXED,
        fixed=45.0,
        mixer=Mixer.MOTOR,
        excess=3.0,
    )
    _state, decision = step(None, [first, second], ())
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == 48.0  # R3.4: no group takes the main curve
    # And the curve's own water is read at the outdoor temperature.
    _state, mild = step(None, [first, second], (), outdoor=10.0)
    assert mild.value == 48.0
    _state, cold = step(None, [first], (), outdoor=-10.0)
    assert cold.value == pytest.approx(35.0 + 5.0)


def test_layout_7_an_own_water_above_the_highest_is_cut_before_the_excess() -> None:
    group = WaterGroup(
        "g",
        frozenset({"bath"}),
        choice=WaterChoice.FIXED,
        fixed=50.0,
        mixer=Mixer.MOTOR,
        highest=40.0,
    )
    assert water([group], {"bath"}) == 45.0  # the highest 40 + the excess 5


def test_layout_2_two_circuits_straight_the_floors_own_water_has_no_excess() -> None:
    floor = WaterGroup(
        "floor", frozenset({"bath"}), choice=WaterChoice.CURVE, curve=FLOOR_CURVE, highest=45.0
    )
    groups = [floor, MAIN]
    assert water(groups, {"bath"}) == 30.0
    assert water(groups, {"living"}) == RADIATORS
    assert water(groups, {"bath", "living"}) == RADIATORS
    assert water(groups, {"bath", "living"}, main_water=25.0) == 30.0
    assert direct_cap(groups) == 45.0


def test_layout_2_the_floor_alone_never_gets_more_than_its_highest() -> None:
    floor = WaterGroup(
        "floor", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=50.0, highest=45.0
    )
    assert water([floor, MAIN], {"bath"}) == 45.0


def test_layout_12_a_heat_exchanger_the_own_water_has_the_difference_in_it() -> None:
    """The floor's 30 °C behind the exchanger, entered 4 K higher: 34 °C, no excess (it is not
    a mixer), never above the exchanger-side highest of 45 °C."""
    floor = WaterGroup(
        "floor", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=34.0, highest=45.0
    )
    groups = [floor, MAIN]
    assert water(groups, {"bath"}) == 34.0
    assert water(groups, {"bath", "living"}) == RADIATORS
    assert water(groups, {"bath", "living"}, main_water=30.0) == 34.0  # the higher
    assert direct_cap(groups) == 45.0
    entered_high = WaterGroup(
        "floor", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=50.0, highest=45.0
    )
    assert water([entered_high, MAIN], {"bath"}) == 45.0


def test_layout_13_a_diverting_valve_two_circuits_straight_one_at_a_time() -> None:
    """Each circuit has its own water and no excess; whichever the valve feeds, the boiler gives
    the water of the circuit that calls; both calling, the higher."""
    floor = WaterGroup(
        "floor",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        highest=45.0,
    )
    towels = WaterGroup(
        "towels", frozenset({"bed"}), choice=WaterChoice.FIXED, fixed=42.0, highest=50.0
    )
    groups = [floor, towels, MAIN]
    assert water(groups, {"bath"}) == 30.0
    assert water(groups, {"bed"}) == 42.0
    assert water(groups, {"bath", "bed"}) == 42.0
    assert water(groups, {"bath", "bed", "living"}) == 42.0  # 42 above the radiators' 40
    assert direct_cap(groups) == 45.0  # the lowest highest of the circuits without a mixer


def test_layout_5_another_controllers_circuit_with_a_mixer_adds_the_excess() -> None:
    other = WaterGroup(
        "other",
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.MOTOR,
        highest=40.0,
    )
    _state, only = step(None, [other, MAIN], (), asking={"other"})
    assert only.value == 35.0
    _state, both = step(None, [other, MAIN], {"living"}, asking={"other"})
    assert both.value == RADIATORS


def test_layout_5_without_a_mixer_the_own_water_is_the_boilers_up_to_the_highest() -> None:
    other = WaterGroup("other", choice=WaterChoice.CURVE, curve=FLOOR_CURVE, highest=45.0)
    _state, only = step(None, [other, MAIN], (), asking={"other"})
    assert only.value == 30.0
    assert direct_cap([other, MAIN]) == 45.0
    capped = WaterGroup("other", choice=WaterChoice.FIXED, fixed=60.0, highest=45.0)
    _state, over = step(None, [capped, MAIN], (), asking={"other"})
    assert over.value == 45.0


def test_layout_4_a_fixed_valve_the_curve_plus_the_excess() -> None:
    floor = WaterGroup(
        "floor",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.FIXED_VALVE,
        excess=10.0,
        highest=45.0,
    )
    groups = [floor, MAIN]
    assert water(groups, {"bath"}) == 40.0  # 30 + 10
    assert water(groups, {"bath"}, outdoor=-10.0) == pytest.approx(45.0)  # 35 + 10
    assert water(groups, {"bath", "living"}) == RADIATORS
    assert water(groups, {"bath", "living"}, outdoor=-10.0, main_water=42.0) == pytest.approx(45.0)


def test_layout_4_the_valve_s_setting_is_the_highest_before_the_excess() -> None:
    floor = WaterGroup(
        "floor",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.FIXED_VALVE,
        excess=10.0,
        highest=33.0,  # the valve's setting; the curve wants 35 at -10 °C
    )
    assert water([floor, MAIN], {"bath"}, outdoor=-10.0) == 43.0


def test_layout_1_one_circuit_the_floor_rooms_with_a_water_of_their_own() -> None:
    floor = WaterGroup(
        "floor",
        frozenset({"bath"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        highest=45.0,
    )
    assert water([floor, MAIN], {"bath"}) == 30.0  # only the floor rooms heat
    assert water([floor, MAIN], {"bath", "living"}) == RADIATORS  # with the radiators: main
    assert water([floor, MAIN], ()) == RADIATORS  # nobody: the main curve


@pytest.mark.parametrize("calling", [{"bath"}, {"living"}, {"bath", "living"}, ()])
def test_layouts_1b_10_and_11_everything_on_the_main_curve(calling) -> None:
    """A floor with no water of its own is a room of the main group: the main water, whoever
    calls, nothing added."""
    floor = WaterGroup("floor", frozenset({"bath"}), highest=45.0)  # choice MAIN, no mixer
    assert water([floor, MAIN], calling) == RADIATORS
    assert water([floor, MAIN], calling, main_water=28.0) == 28.0


def test_a_main_group_with_a_mixer_adds_no_excess() -> None:
    group = WaterGroup("floor", frozenset({"bath"}), mixer=Mixer.MOTOR, excess=9.0)
    assert water([group, MAIN], {"bath"}) == RADIATORS


def test_three_groups_each_alone_in_pairs_and_together() -> None:
    """A: fixed 30 behind a motor, +5 = 35. B: its curve 30 at 0 °C, fixed valve, +10 = 40.
    C: the main water 38."""
    a = WaterGroup(
        "a",
        frozenset({"bath"}),
        choice=WaterChoice.FIXED,
        fixed=30.0,
        mixer=Mixer.MOTOR,
    )
    b = WaterGroup(
        "b",
        frozenset({"bed"}),
        choice=WaterChoice.CURVE,
        curve=FLOOR_CURVE,
        mixer=Mixer.FIXED_VALVE,
        excess=10.0,
    )
    groups = [a, b, MAIN]
    kw = {"main_water": 38.0}
    assert water(groups, {"bath"}, **kw) == 35.0
    assert water(groups, {"bed"}, **kw) == 40.0
    assert water(groups, {"living"}, **kw) == 38.0
    assert water(groups, {"bath", "living"}, **kw) == 38.0
    assert water(groups, {"bath", "bed"}, **kw) == 40.0
    assert water(groups, {"bed", "living"}, **kw) == 40.0
    _state, all_three = step(None, groups, {"bath", "bed", "living"}, **kw)
    assert all_three.value == 40.0
    assert all_three.source.groups == ("b",)
    assert water(groups, (), **kw) == 38.0  # nobody: the main curve waits


def test_the_groups_with_the_same_need_are_all_named() -> None:
    a = WaterGroup("a", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=30.0)
    b = WaterGroup("b", frozenset({"bed"}), choice=WaterChoice.FIXED, fixed=30.0)
    _state, decision = step(None, [a, b, MAIN], {"bath", "bed"}, main_water=20.0)
    assert decision.value == 30.0
    assert decision.source.groups == ("a", "b")


def test_every_group_has_its_need_in_the_decision() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"})
    assert [n.group_id for n in decision.needs] == ["floor", MAIN_GROUP]
    floor = need_of(decision, "floor")
    assert (floor.water, floor.excess, floor.boiler) == (30.0, 5.0, 35.0)
    assert floor.calling is True
    assert floor.claims is True
    main = need_of(decision, MAIN_GROUP)
    assert (main.water, main.excess, main.boiler) == (RADIATORS, 0.0, RADIATORS)
    assert main.calling is False
    assert main.claims is False


def test_a_held_group_claims_without_calling() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    _state, decision = step(state, [FLOOR, MAIN], (), t=NOW + MIN)
    floor = need_of(decision, "floor")
    assert floor.calling is False
    assert floor.claims is True
    assert decision.source.basis is WaterBasis.HELD
    assert set(decision.source.rooms) == {"bath"}  # who called last


def test_nobody_claims_when_nobody_calls_or_is_held() -> None:
    _state, decision = step(None, [FLOOR, MAIN], ())
    assert all(not n.claims and not n.calling for n in decision.needs)
    assert decision.source.groups == ()


def test_a_group_that_calls_again_while_held_is_calling_not_held() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    _state, decision = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + MIN)
    assert decision.source.basis is WaterBasis.CALLING


def test_nobody_with_a_main_group_the_main_water_waits() -> None:
    _state, decision = step(None, [FLOOR, MAIN], (), main_water=44.0)
    assert decision.value == 44.0
    assert decision.source.basis is WaterBasis.NOBODY


def test_nobody_with_a_main_group_that_is_a_listed_floor_still_the_main_water() -> None:
    """Any group whose choice is the main curve is enough (R3.4)."""
    floor_on_main = WaterGroup("floor", frozenset({"bath"}), highest=45.0)
    other = WaterGroup("o", frozenset({"bed"}), choice=WaterChoice.FIXED, fixed=50.0)
    _state, decision = step(None, [floor_on_main, other], (), main_water=36.0)
    assert decision.value == 36.0


def test_no_group_at_all_the_main_water() -> None:
    state, decision = step(None, [], {"bath", "living"}, main_water=41.0)
    assert decision.value == 41.0
    assert decision.needs == ()
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.after_pause is False
    assert state.start_pending is True
    assert dict(state.called_at) == {}


def test_no_rooms_nobody_calls() -> None:
    """Without a single room no group takes the main curve (a catch-all group with no room
    does not count), so the water waits at the highest own water: the floor's, 30 + 5."""
    state, decision = step(None, [FLOOR, MAIN], zones=[], main_water=30.0)
    assert decision.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.after_pause is False
    assert state.start_pending is True


def test_a_catch_all_group_without_a_room_does_not_take_the_main_curve() -> None:
    """R3.4 after the critic: the catch-all counts as "a group takes the main curve" only with a
    room. The floor is the only room; main water 30 lies below the floor's 35."""
    only_the_floor = [room("bath")]
    _state, decision = step(None, [FLOOR, MAIN], zones=only_the_floor, main_water=30.0)
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_a_catch_all_group_with_a_room_takes_the_main_curve() -> None:
    zones = [room("bath"), room("living")]
    _state, decision = step(None, [FLOOR, MAIN], zones=zones, main_water=30.0)
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == 30.0


def test_a_houses_only_circuit_is_the_catch_all() -> None:
    only = WaterGroup("only", rest=True, highest=45.0)  # the main curve, no mixer
    state, decision = step(None, [only], {"bath", "bed"}, main_water=44.0)
    assert decision.value == 44.0
    assert decision.source.groups == ("only",)
    assert set(decision.source.rooms) == {"bath", "bed"}
    assert set(state.called_by["only"]) == {"bath", "bed"}


def test_rooms_that_are_in_no_group_and_no_rest_group_call_for_nobody() -> None:
    state, decision = step(None, [FLOOR, BED], {"living", "kitchen"}, main_water=44.0)
    assert dict(state.called_at) == {}
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == 35.0  # R3.4: no group on the main curve, the highest own water


def test_a_group_with_no_rooms_never_calls() -> None:
    empty = WaterGroup("empty", choice=WaterChoice.FIXED, fixed=60.0, mixer=Mixer.MOTOR)
    state, decision = step(None, [empty, MAIN], {"living", "bath"})
    assert "empty" not in state.called_at
    assert decision.value == RADIATORS


# --- needs read from an entity ----------------------------------------------------------------


def test_an_exact_need_above_the_own_water_wins_with_nothing_added() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 50.0})
    assert decision.value == 50.0  # not 55
    assert need_of(decision, "floor").boiler == 50.0


def test_an_exact_need_below_the_own_water_plus_excess_changes_nothing() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 33.0})
    assert decision.value == 35.0


def test_an_exact_need_equal_to_the_own_water_plus_excess() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 35.0})
    assert decision.value == 35.0


def test_an_exact_need_of_a_group_that_does_not_call_is_ignored() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"living"}, needs={"floor": 60.0})
    assert decision.value == RADIATORS


def test_a_need_is_not_cut_by_the_highest_water_here() -> None:
    """The limits are applied later, by the caller."""
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 55.0})
    assert decision.value == 55.0


def test_a_need_beside_own_water_of_a_group_without_a_mixer() -> None:
    other = WaterGroup("other", choice=WaterChoice.FIXED, fixed=30.0, highest=45.0)
    _state, decision = step(None, [other, MAIN], (), asking={"other"}, needs={"other": 38.0})
    assert decision.value == 38.0


def test_a_need_of_a_group_that_is_held_counts() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 50.0})
    _state, held = step(state, [FLOOR, MAIN], (), t=NOW + MIN, needs={"floor": 50.0})
    assert held.value == 50.0


def test_a_need_of_a_group_that_does_not_exist_is_ignored() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"ghost": 60.0})
    assert decision.value == 35.0


@pytest.mark.parametrize(
    "need", [None, float("nan"), float("inf"), -float("inf"), True, "50", "", -5.0]
)
def test_a_need_without_a_usable_value_is_no_need(need) -> None:
    """Unavailable, unknown or wrong: the group's own water stands, and nothing absurd goes on."""
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": need})
    assert decision.value == 35.0
    assert math.isfinite(decision.value)


# --- closed circuits --------------------------------------------------------------------------


def test_a_closed_circuit_claims_nothing_when_it_calls() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, closed={"floor"})
    assert decision.value == RADIATORS  # nobody else claims: the main curve waits
    assert decision.source.basis is WaterBasis.NOBODY
    assert need_of(decision, "floor").claims is False


def test_a_closed_circuit_does_not_claim_the_water_of_others_either() -> None:
    hot = WaterGroup(
        "hot", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=48.0, mixer=Mixer.MOTOR
    )
    _state, decision = step(None, [hot, MAIN], {"bath", "living"}, main_water=40.0, closed={"hot"})
    assert decision.value == 40.0  # not the closed circuit's 53
    assert decision.source.groups == (MAIN_GROUP,)
    assert need_of(decision, MAIN_GROUP).claims is True


def test_a_closed_circuit_that_is_held_claims_nothing() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    _state, decision = step(state, [FLOOR, MAIN], (), t=NOW + MIN, closed={"floor"})
    assert decision.value == RADIATORS
    assert need_of(decision, "floor").claims is False


def test_a_closed_circuit_with_an_exact_need_claims_nothing() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, needs={"floor": 60.0}, closed={"floor"})
    assert decision.value == RADIATORS


def test_closing_a_circuit_that_does_not_exist_is_ignored() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, closed={"ghost"})
    assert decision.value == 35.0


def test_a_closed_circuit_that_opens_in_the_hold_claims_from_its_stamped_call() -> None:
    """The call was stamped while the valve was closed (a caller is always stamped); once it
    opens, the hold that call began is what claims — until its end."""
    state, shut = step(None, [FLOOR, MAIN], {"bath"}, closed={"floor"})
    assert shut.source.basis is WaterBasis.NOBODY
    assert state.called_at["floor"] == NOW
    state, opened = step(state, [FLOOR, MAIN], (), t=NOW + 5 * MIN)
    assert opened.source.basis is WaterBasis.HELD
    assert opened.value == FLOOR_AT_0 + EXCESS_DEFAULT_K
    _state, over = step(state, [FLOOR, MAIN], (), t=NOW + HOLD_S + 1.0)
    assert over.source.basis is WaterBasis.NOBODY


def test_a_closed_circuit_still_calling_when_it_opens_is_calling() -> None:
    state, _ = step(None, [FLOOR, MAIN], {"bath"}, closed={"floor"})
    _state, opened = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 20.0)
    assert opened.source.basis is WaterBasis.CALLING
    assert opened.value == FLOOR_AT_0 + EXCESS_DEFAULT_K


def test_a_circuit_that_opens_again_claims_again() -> None:
    state, closed = step(None, [FLOOR, MAIN], {"bath"}, closed={"floor"})
    assert closed.value == RADIATORS
    _state, opened = step(state, [FLOOR, MAIN], {"bath"}, t=NOW + 20.0)
    assert opened.value == 35.0


# --- mixed-up input ---------------------------------------------------------------------------


def test_the_same_room_in_several_groups_calls_for_each() -> None:
    a = WaterGroup("a", frozenset({"bath", "bed"}), choice=WaterChoice.FIXED, fixed=30.0)
    b = WaterGroup("b", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=36.0)
    state, decision = step(None, [a, b], {"bath"})
    assert set(state.called_at) == {"a", "b"}
    assert decision.value == 36.0


def test_a_room_listed_in_a_group_is_not_in_the_rest_group_even_if_listed_twice() -> None:
    a = WaterGroup("a", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=30.0)
    b = WaterGroup("b", frozenset({"bath"}), choice=WaterChoice.FIXED, fixed=36.0)
    state, _ = step(None, [a, b, MAIN], {"bath"})
    assert MAIN_GROUP not in state.called_at


@pytest.mark.parametrize("calling", [{"bath"}, {"bed"}, {"bath", "bed"}])
def test_two_groups_with_one_id_never_give_water_beyond_either(calling) -> None:
    """The contract does not say what two groups with one id do. Whatever it is, the water is
    one of the two groups' own (the floor's 35 °C with its excess, the twin's 30 °C), no other
    number, and only that id is named."""
    twin = WaterGroup("floor", frozenset({"bed"}), choice=WaterChoice.FIXED, fixed=30.0)
    state, decision = step(None, [FLOOR, twin, MAIN], calling)
    assert decision.value in (30.0, 35.0)
    assert set(decision.source.groups) == {"floor"}
    assert set(state.called_at) == {"floor"}


@pytest.mark.parametrize("outdoor", [float("nan"), float("inf"), -float("inf"), True, "5"])
def test_a_wrong_outdoor_temperature_in_choose_acts_as_none(outdoor) -> None:
    """An outdoor temperature that is no number is a lost one: the floor's curve at its design
    point (40 °C), plus the excess — the same as with ``None``, and never the cold water a NaN
    would give."""
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, outdoor=outdoor)
    assert decision.value == pytest.approx(40.0 + EXCESS_DEFAULT_K)
    _state, lost = step(None, [FLOOR, MAIN], {"bath"}, outdoor=None)
    assert decision.value == pytest.approx(lost.value)


def test_without_an_outdoor_temperature_the_curve_is_at_its_design_point() -> None:
    _state, decision = step(None, [FLOOR, MAIN], {"bath"}, outdoor=None, main_water=30.0)
    assert decision.value == pytest.approx(45.0)


@pytest.mark.parametrize("enabled", [False, None])
def test_a_room_in_a_mode_that_does_not_heat_never_sets_the_water(enabled) -> None:
    # The idle bedroom keeps the main group from being empty, so the water waits at its curve.
    zones = [
        room("bath", heating_enabled=enabled, device_active=True, calling=True),
        room("bedroom", device_active=False),
    ]
    _state, decision = step(None, [FLOOR, MAIN], zones=zones)
    assert decision.source.basis is WaterBasis.NOBODY
    assert decision.value == RADIATORS


def test_a_heating_stopped_house_keeps_no_hold() -> None:
    """Every room off after a call: the hold of the group runs as for a room that stopped."""
    state, _ = step(None, [FLOOR, MAIN], {"bath"})
    off = [room(z, NOW + 60.0, heating_enabled=False) for z in ROOMS]
    state, decision = step(state, [FLOOR, MAIN], t=NOW + 60.0, zones=off)
    assert decision.source.basis in (WaterBasis.HELD, WaterBasis.NOBODY)
    assert math.isfinite(decision.value)


def test_a_cooling_room_does_not_start_a_hold() -> None:
    cooling = [room("bath", heating_enabled=False, device_active=True)]
    state, _ = step(None, [FLOOR, MAIN], zones=cooling)
    assert "floor" not in state.called_at
    assert state.start_pending is True
