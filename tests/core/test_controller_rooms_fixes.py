"""W32, R1, R5.3 and R8: the rooms, after two rounds of fixes. A room marked "Outside the boiler on
purpose" gets the water the others get, never claims water, is never named nor told as silent —
also where VT counts it. The one start without a ramp after a pause is made only while a group
that claims the water calls, and a circuit of other automation without a group that asks is no
pause. The main curve is named beside such a circuit where its water is the main curve's.

Written from the plan (R1, R5.3, R8) and the contract (step 5a and 5b), at control's level
(``core.controller.decide``), with the helpers of the other tests of water of their own: the
radiators' curve gives 35 °C at 5 °C outdoors and 25 °C at 15 °C; the floor holds 30 °C."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
    ControlState,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.water import WaterState
from custom_components.vtherm_smart_boiler.core.water_source import (
    MAIN_GROUP,
    WaterBasis,
)
from custom_components.vtherm_smart_boiler.core.zone_watch import (
    NO_ZONE_ISSUE_S,
    ZoneWatch,
    follow_zones,
    silent_rooms,
)

from .test_controller_own_water import (
    FLOOR_CONFIG,
    FLOOR_WATER,
    MAIN_AT_5,
    MIN,
    ROOMS,
    fan_config,
    heating,
    room,
    run,
    setpoint,
    step,
)

MAIN_AT_15 = 25.0


def marked(config: ControlConfig, *rooms: str) -> ControlConfig:
    """The same house with ``rooms`` marked "Outside the boiler on purpose"."""
    return replace(config, outside_zones=frozenset(rooms))


def told(decision):
    source = decision.water_source
    assert source is not None
    return (
        source.basis,
        tuple(sorted(source.groups)),
        tuple(sorted(source.rooms)),
        source.unknown_rooms,
    )


# --- a room marked outside the boiler on purpose --------------------------------------------


def test_the_floor_room_marked_outside_calling_alone_heats_the_boiler_by_the_main_curve() -> None:
    """The boiler heats as before — the mark changes nothing of whether it does — and gives the
    water the others get; no group claims it, so none is named."""
    _s, [plain] = run([step(0.0, calls={"bath"})], FLOOR_CONFIG)
    assert (setpoint(plain), told(plain)[:2]) == (FLOOR_WATER, (WaterBasis.CALLING, ("floor",)))
    state, [decision] = run([step(0.0, calls={"bath"})], marked(FLOOR_CONFIG, "bath"))
    assert heating(decision) is heating(plain) is True
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert told(decision) == (WaterBasis.NOBODY, (), (), ())
    assert state.water.called_at == {}  # it claimed nothing, so nothing is held for it


def test_a_marked_room_does_not_lift_the_water_over_the_others() -> None:
    """At 15 °C outdoors the curve gives 25 °C, the floor 30 °C: with the floor's room marked, the
    radiators' 25 °C stand and only they are named."""
    both = step(0.0, calls={"living", "bath"}, outdoor_sensor=15.0)
    _s, [plain] = run([both], FLOOR_CONFIG)
    assert setpoint(plain) == FLOOR_WATER
    assert told(plain) == (WaterBasis.CALLING, ("floor",), ("bath",), ())
    _s, [decision] = run([both], marked(FLOOR_CONFIG, "bath"))
    assert setpoint(decision) == pytest.approx(MAIN_AT_15)
    assert told(decision) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())
    assert Reason.LIMIT_CIRCUIT_NEED not in decision.reasons


def test_a_marked_room_that_called_leaves_no_hold_behind() -> None:
    marked_floor = marked(FLOOR_CONFIG, "bath")
    steps = [step(0.0, calls={"bath"}), step(MIN, calls=()), step(5 * MIN, calls=(), vt_heat=True)]
    state, decisions = run(steps, marked_floor)
    assert all(told(d) == (WaterBasis.NOBODY, (), (), ()) for d in decisions)
    assert state.water.called_at == {}
    assert state.water.hold_for == {}


def test_a_marked_room_the_main_curve_serves_calls_no_water_either() -> None:
    """A room on no circuit marked outside: the boiler heats, the main curve applies, and it is
    nobody's call."""
    _s, [plain] = run([step(0.0, calls={"living"})], FLOOR_CONFIG)
    assert told(plain) == (WaterBasis.CALLING, (MAIN_GROUP,), ("living",), ())
    _s, [decision] = run([step(0.0, calls={"living"})], marked(FLOOR_CONFIG, "living"))
    assert heating(decision) is True
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert told(decision) == (WaterBasis.NOBODY, (), (), ())


def test_a_marked_room_not_known_is_not_told_as_unknown_in_the_water() -> None:
    """The water's source lists the rooms of which VT gives nothing; one that is no room of the
    boiler's water is not among them."""

    def steps() -> list[ControlInputs]:
        zones = (
            room(10 * MIN, "living", True),
            room(10 * MIN, "bath", False, heating_enabled=None),
            room(10 * MIN, "hall", False),
        )
        return [step(0.0, calls={"living"}), step(10 * MIN, zones=zones)]

    _s, [_first, plain] = run(steps(), FLOOR_CONFIG)
    assert told(plain)[3] == ("bath",)
    _s, [_first, decision] = run(steps(), marked(FLOOR_CONFIG, "bath"))
    assert told(decision)[3] == ()
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)


def test_every_room_marked_still_heats_the_boiler_as_before() -> None:
    """Whether the boiler heats is decided as before: the mark takes no notice of it. No water is
    claimed by anyone."""
    _s, [plain] = run([step(0.0, calls={"living", "bath"})], FLOOR_CONFIG)
    _s, [decision] = run([step(0.0, calls={"living", "bath"})], marked(FLOOR_CONFIG, *ROOMS))
    assert heating(decision) is heating(plain) is True
    assert told(decision) == (WaterBasis.NOBODY, (), (), ())
    assert decision.command is not None
    assert setpoint(decision) is not None


def test_a_mark_that_names_no_room_of_the_house_changes_nothing() -> None:
    """Negative: a stored mark whose room is gone — or a name that is no room at all — is a mark
    on nothing."""
    steps = [step(0.0, calls={"bath"}), step(MIN, calls={"bath", "living"}, outdoor_sensor=15.0)]
    _s, plain = run(steps, FLOOR_CONFIG)
    for name in ("ghost", "", "Bath", "bath "):
        _s, ghosts = run(steps, marked(FLOOR_CONFIG, name))
        assert [(setpoint(d), told(d)) for d in ghosts] == [(setpoint(d), told(d)) for d in plain]


def test_a_room_on_two_circuits_marked_calls_for_neither() -> None:
    """The mark is the room's, whatever circuits it is on."""
    config = marked(FLOOR_CONFIG, "hall")
    _s, [decision] = run([step(0.0, calls={"bath", "hall"})], config)
    assert told(decision) == (WaterBasis.CALLING, ("floor",), ("bath",), ())
    assert setpoint(decision) == FLOOR_WATER


def test_a_circuit_that_asks_only_through_a_marked_room_gets_the_water_the_others_get() -> None:
    """A circuit of other automation with a group of its own whose only room is marked: it asks
    through no other, so the boiler heats by the main curve and nobody is named."""
    fan = OtherAutomation("fan", frozenset({"hall"}), requests=False, grouped=True)
    config = fan_config(fan=fan)
    _s, [plain] = run([step(0.0, calls={"hall"})], config)
    assert told(plain) == (WaterBasis.CALLING, ("fan",), ("hall",), ())
    _s, [decision] = run([step(0.0, calls={"hall"})], marked(config, "hall"))
    assert heating(decision) is True
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert told(decision) == (WaterBasis.NOBODY, (), (), ())


def test_a_circuit_without_a_group_asking_only_through_a_marked_room_names_no_room() -> None:
    """The same for a circuit that has no group (its answer still to be given): R1 says a marked
    room never calls and is never named. Written from the plan; see the report."""
    fan = OtherAutomation("fan", frozenset({"hall"}), requests=False)
    config = replace(FLOOR_CONFIG, other_automation=(fan,))
    _s, [decision] = run([step(0.0, calls={"hall"})], marked(config, "hall"))
    assert heating(decision) is True
    assert "hall" not in told(decision)[2]


# --- the start without a ramp after a pause (R5.3) --------------------------------------------

RAMPED = replace(FLOOR_CONFIG, ramp_k_per_min=1.0)
UNGROUPED = OtherAutomation("fan", frozenset({"hall"}), requests=True)


def minutes_of_the_floor(asking: bool, config: ControlConfig):
    """Minutes 0 to 9: nobody calls but, if ``asking``, the fan's circuit (no group); from
    minute 10 the floor calls at 15 °C outdoors, where its 30 °C is above the curve's 25 °C."""
    steps = [
        step(
            i * MIN,
            calls={"bath"} if i >= 10 else (),
            outdoor_sensor=15.0,
            circuit_requests={"fan": asking},
            vt_heat=True,
        )
        for i in range(16)
    ]
    return run(steps, config)


def test_a_circuit_without_a_group_that_asks_is_no_pause_so_a_group_beginning_stops_2_k_short() -> (
    None
):
    """The boiler heats for the fan's circuit: the house has not paused, so the floor's water is
    no start at its target; the floor is a group beginning to call (W55): 2 K under its water at
    once, the rest by the ramp, a degree a minute."""
    config = replace(RAMPED, other_automation=(UNGROUPED,))
    _s, decisions = minutes_of_the_floor(True, config)
    waters = [setpoint(d) for d in decisions]
    assert waters[:10] == [MAIN_AT_15] * 10
    assert waters[10:15] == pytest.approx([28.0, 29.0, 30.0, 30.0, 30.0])
    assert Reason.RAMP in decisions[10].reasons


def test_with_no_circuit_asking_the_house_has_paused_and_the_floor_starts_at_once() -> None:
    config = replace(RAMPED, other_automation=(UNGROUPED,))
    _s, decisions = minutes_of_the_floor(False, config)
    waters = [setpoint(d) for d in decisions]
    assert waters[:10] == [MAIN_AT_15] * 10
    assert waters[10:] == [FLOOR_WATER] * 6
    assert Reason.RAMP not in decisions[10].reasons


def test_a_boiler_fault_does_not_spend_the_start() -> None:
    """No heating is decided in a fault, so the circuit's ask makes no start: the start after the
    pause is still to come."""
    config = replace(RAMPED, other_automation=(UNGROUPED,))
    fault = step(0.0, calls=(), circuit_requests={"fan": True}, vt_heat=True, boiler_fault=True)
    state, [decision] = run([fault], config)
    assert heating(decision) is False
    assert state.water.start_pending is True


def held_after_a_restart(config: ControlConfig) -> ControlState:
    """The state after a restart that found the floor's call still held (the recognition
    period): the hold is there, the start is still to come."""
    state, _ = run([step(0.0, calls={"living"})], config)
    return replace(
        state,
        water=WaterState(
            called_at={"floor": 0.0},
            called_by={"floor": ("bath",)},
            hold_for={"floor": 900.0},
            start_pending=True,
        ),
    )


def test_a_group_merely_held_does_not_spend_the_start() -> None:
    """The water is held for the floor — decided, with no one calling — and the start after the
    pause is still to come: the next call is it."""
    state = held_after_a_restart(RAMPED)
    state, [held] = run([step(MIN, calls=(), outdoor_sensor=15.0, vt_heat=True)], RAMPED, state)
    assert told(held)[0] is WaterBasis.HELD
    assert state.water.start_pending is True
    state, [calls] = run([step(2 * MIN, calls={"bath"}, outdoor_sensor=15.0)], RAMPED, state)
    assert told(calls)[0] is WaterBasis.CALLING
    assert setpoint(calls) == FLOOR_WATER  # at once, no ramp
    assert Reason.RAMP not in calls.reasons
    assert state.water.start_pending is False


def test_a_group_that_calls_spends_the_start() -> None:
    state, _ = run([step(0.0, calls={"bath"}, outdoor_sensor=15.0)], RAMPED)
    assert state.water.start_pending is False


# --- the main curve named beside a circuit of other automation -------------------------------


@pytest.mark.parametrize("needed", [None, 20.0, 30.0], ids=["no_need", "below", "below_the_curve"])
def test_a_circuit_without_a_group_asking_alone_is_named_with_the_main_curve_where_its_water_is(
    needed: float | None,
) -> None:
    """Nobody else claims the water and the circuit's need is not above the main curve's: the
    water is the main curve's, and its group is named beside the circuit."""
    fan = OtherAutomation("fan", frozenset({"hall"}), requests=True, needed=needed)
    config = replace(FLOOR_CONFIG, other_automation=(fan,))
    _s, [decision] = run(
        [step(0.0, calls=(), circuit_requests={"fan": True}, vt_heat=True)], config
    )
    assert setpoint(decision) == pytest.approx(MAIN_AT_5)
    assert told(decision)[:2] == (WaterBasis.CALLING, tuple(sorted((MAIN_GROUP, "fan"))))


def test_a_circuit_without_a_group_needing_more_than_the_main_curve_is_named_alone() -> None:
    fan = OtherAutomation("fan", frozenset({"hall"}), requests=True, needed=50.0)
    config = replace(FLOOR_CONFIG, other_automation=(fan,))
    _s, [decision] = run(
        [step(0.0, calls=(), circuit_requests={"fan": True}, vt_heat=True)], config
    )
    assert setpoint(decision) > MAIN_AT_5
    assert told(decision)[:2] == (WaterBasis.CALLING, ("fan",))


def test_the_circuit_not_asking_names_no_circuit_nor_the_main_curve() -> None:
    fan = OtherAutomation("fan", frozenset({"hall"}), requests=True, needed=30.0)
    config = replace(FLOOR_CONFIG, other_automation=(fan,))
    _s, [decision] = run(
        [step(0.0, calls=(), circuit_requests={"fan": False}, vt_heat=True)], config
    )
    assert told(decision)[:2] == (WaterBasis.NOBODY, ())


# --- the rooms of which VT gives nothing, marked outside ---------------------------------------


def _watch(*, outside: tuple[str, ...]) -> ZoneWatch:
    watch = ZoneWatch()
    t = 0.0
    while t < 5 * NO_ZONE_ISSUE_S:
        zones = [
            ZoneState("a", reported_at=t, heating_enabled=True),
            ZoneState("b"),  # VT gives nothing of it
            ZoneState("c"),
        ]
        watch = follow_zones(watch, zones, t, None, outside=outside)
        t += 10.0
    return watch


def test_a_silent_room_marked_outside_is_never_named_though_vt_counts_it() -> None:
    watch = _watch(outside=())
    assert silent_rooms(watch, 5 * NO_ZONE_ISSUE_S) == ("b", "c")
    watch = _watch(outside=("b",))
    assert silent_rooms(watch, 5 * NO_ZONE_ISSUE_S) == ("c",)
    assert "b" not in watch.silent_since
    watch = _watch(outside=("b", "c"))
    assert silent_rooms(watch, 5 * NO_ZONE_ISSUE_S) == ()
    assert watch.silent_since == {}


def test_marking_a_room_that_answers_or_does_not_exist_changes_nothing_of_the_watch() -> None:
    assert silent_rooms(_watch(outside=("a", "ghost", "")), 5 * NO_ZONE_ISSUE_S) == ("b", "c")


def test_a_silent_room_marked_outside_does_not_make_every_room_silent() -> None:
    """The room that answers is still the one known, and the marked one is not counted among those
    silent: with only the marked one silent there is nothing to name."""
    watch = ZoneWatch()
    t = 0.0
    while t < 5 * NO_ZONE_ISSUE_S:
        zones = [ZoneState("a", reported_at=t, heating_enabled=True), ZoneState("b")]
        watch = follow_zones(watch, zones, t, None, outside=("b",))
        t += 10.0
    assert silent_rooms(watch, t) == ()
