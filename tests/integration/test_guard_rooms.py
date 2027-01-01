"""W61 (``plan-w61-enough-flow.md``, "Which openings count"; ``contract-wave2.md``, the rooms of the
guard): how the control layer turns each room's valves into the rooms the guard of open valves
sums, ``guard_rooms``, and what that makes the guard do. Written from the plan and the contract,
not from the code:

- One circuit: every room is its, whatever the zones list.
- Several circuits: the circuit that lists the room, or that names it outside the boiler on
  purpose; none where no circuit does.
- A room on two circuits by its devices comes once for each circuit, with the devices that circuit
  lists; a device no circuit lists goes into each, so the circuit that gives less way — the one
  whose mixing valve is closed for safety counts it 0 — decides what the device counts.
- A room that tells nothing (its thermostat names no devices) stays one that tells nothing.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.control import guard_rooms
from custom_components.vtherm_smart_boiler.core.controller import ControlMode
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    CircuitControl,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus, Opening
from custom_components.vtherm_smart_boiler.vtherm_link import RoomOpenings
from tests.core.test_controller_mixing import step as mixed_step
from tests.core.test_controller_valve_guard_restart import MIXED
from tests.core.valve_guard_support import GUARD, heats, off, run, valve

BOILER = Boiler(BoilerClass.FLOW_SETPOINT)


def house(*circuits: Circuit, zones: tuple[Zone, ...] = ()) -> Installation:
    return Installation(BOILER, tuple(circuits), zones)


def opened(room_id: str, *devices: tuple[str, float], tells: bool = True) -> RoomOpenings:
    return RoomOpenings(room_id, tells, tuple(valve(d, p) for d, p in devices))


def ids(opening: tuple[Opening, ...]) -> set[str]:
    return {o.device_id for o in opening}


# --- one circuit, none, several ----------------------------------------------------------------


def test_with_one_circuit_every_room_is_its_even_one_no_zone_lists() -> None:
    inst = house(Circuit("main"), zones=(Zone("hall", "main"),))
    found = guard_rooms(inst, [opened("hall", ("h", 40.0)), opened("bath", ("b", 60.0))])
    assert [(r.room_id, r.circuit) for r in found] == [("hall", "main"), ("bath", "main")]
    assert [ids(r.openings) for r in found] == [{"h"}, {"b"}]


def test_a_room_no_circuit_lists_is_on_none() -> None:
    inst = house(Circuit("a"), Circuit("b"), zones=(Zone("hall", "a"),))
    [room] = guard_rooms(inst, [opened("bath", ("b", 60.0))])
    assert room.circuit is None
    assert ids(room.openings) == {"b"}


def test_a_room_one_circuit_lists_is_on_that_one_with_all_its_openings() -> None:
    inst = house(Circuit("a"), Circuit("b"), zones=(Zone("hall", "a"), Zone("bath", "b")))
    found = guard_rooms(
        inst, [opened("hall", ("h1", 10.0), ("h2", 20.0)), opened("bath", ("b", 5.0))]
    )
    assert [(r.room_id, r.circuit) for r in found] == [("hall", "a"), ("bath", "b")]
    assert ids(found[0].openings) == {"h1", "h2"}


def test_a_room_outside_the_boiler_on_purpose_is_on_the_circuit_that_names_it() -> None:
    inst = house(Circuit("a", outside_zones=frozenset({"shed"})), Circuit("b"))
    [room] = guard_rooms(inst, [opened("shed", ("s", 70.0))])
    assert room.circuit == "a"
    assert ids(room.openings) == {"s"}


def test_what_a_room_tells_is_kept() -> None:
    inst = house(Circuit("a"), Circuit("b"), zones=(Zone("hall", "a"),))
    [room] = guard_rooms(inst, [opened("hall", tells=False)])
    assert room.tells is False
    assert room.openings == ()


def test_no_rooms_make_no_guard_rooms() -> None:
    assert guard_rooms(house(Circuit("a"), Circuit("b")), []) == ()


# --- a room on two circuits ----------------------------------------------------------------------


def two_circuits_by_devices() -> Installation:
    return house(
        Circuit("a"),
        Circuit("b"),
        zones=(
            Zone("bath", "a", devices=frozenset({"d1"})),
            Zone("bath", "b", devices=frozenset({"d2"})),
        ),
    )


def test_a_room_on_two_circuits_by_its_devices_comes_once_for_each_with_its_own() -> None:
    found = guard_rooms(two_circuits_by_devices(), [opened("bath", ("d1", 10.0), ("d2", 80.0))])
    assert [(r.room_id, r.circuit, ids(r.openings)) for r in found] == [
        ("bath", "a", {"d1"}),
        ("bath", "b", {"d2"}),
    ]


def test_a_device_no_circuit_lists_goes_into_each_so_the_lower_reading_can_count() -> None:
    found = guard_rooms(
        two_circuits_by_devices(), [opened("bath", ("d1", 10.0), ("d2", 80.0), ("x", 100.0))]
    )
    assert [(r.circuit, ids(r.openings)) for r in found] == [("a", {"d1", "x"}), ("b", {"d2", "x"})]


def test_a_circuit_that_lists_none_of_the_rooms_devices_gets_no_room_of_it() -> None:
    """The room's devices are all the other circuit's: the first circuit has nothing to count."""
    inst = house(
        Circuit("a"),
        Circuit("b"),
        zones=(
            Zone("bath", "a", devices=frozenset({"gone"})),
            Zone("bath", "b", devices=frozenset({"d2"})),
        ),
    )
    found = guard_rooms(inst, [opened("bath", ("d2", 80.0))])
    assert [(r.circuit, ids(r.openings)) for r in found] == [("b", {"d2"})]


def test_a_room_on_two_circuits_that_tells_no_device_comes_for_each_circuit_with_none() -> None:
    found = guard_rooms(two_circuits_by_devices(), [opened("bath", tells=False)])
    assert [(r.circuit, r.openings, r.tells) for r in found] == [
        ("a", (), False),
        ("b", (), False),
    ]


def test_a_room_listed_by_two_circuits_with_no_devices_counts_everywhere() -> None:
    """Listed twice with no device told: each circuit has all of the room's openings."""
    inst = house(Circuit("a"), Circuit("b"), zones=(Zone("bath", "a"), Zone("bath", "b")))
    found = guard_rooms(inst, [opened("bath", ("d1", 10.0), ("d2", 20.0))])
    assert [(r.circuit, ids(r.openings)) for r in found] == [
        ("a", {"d1", "d2"}),
        ("b", {"d1", "d2"}),
    ]


def test_a_room_outside_on_one_circuit_and_listed_by_another_is_on_both() -> None:
    """Named outside the boiler on purpose by one circuit and listed by another (with its devices):
    the outside circuit has all its openings, the listing one its own and those nobody lists."""
    inst = house(
        Circuit("a", outside_zones=frozenset({"bath"})),
        Circuit("b"),
        zones=(Zone("bath", "b", devices=frozenset({"d2"})),),
    )
    found = guard_rooms(inst, [opened("bath", ("d1", 10.0), ("d2", 80.0))])
    assert [(r.circuit, ids(r.openings)) for r in found] == [
        ("a", {"d1", "d2"}),
        ("b", {"d2", "d1"}),
    ]


# --- what the guard makes of them ---------------------------------------------------------------

CLOSED = frozenset({"floor"})


def mixed_house() -> Installation:
    """The radiators' circuit and the floor's mixing valve; the bath is fed by both, by device."""
    return house(
        Circuit("main"),
        Circuit("floor", control=CircuitControl.MIXING_VALVE),
        zones=(
            Zone("bath", "main", devices=frozenset({"straight"})),
            Zone("bath", "floor", devices=frozenset({"loop"})),
        ),
    )


def guard_of(readings: dict[str, float], closed: frozenset[str] = frozenset()):
    """One step of the bath calling alone: its devices as read, the floor's mixing valve closed
    for safety or not; what the guard decides."""
    rooms = guard_rooms(mixed_house(), [opened("bath", *readings.items())])
    inputs = mixed_step(0.0, living=False, bath=True, openings=rooms, mixing_closed=closed)
    _state, [decision] = run([inputs], MIXED)
    return decision


def test_the_straight_circuits_valve_starts_the_boiler_whatever_the_closed_floor_reads() -> None:
    """The floor's valve reads 100 but its mixing valve is closed for safety: no water passes it.
    The straight circuit's valve at 60 is enough."""
    decision = guard_of({"straight": 60.0, "loop": 100.0}, CLOSED)
    assert decision.guard.sum_pct == pytest.approx(60.0)
    assert heats(decision)


def test_the_straight_circuits_valve_too_closed_holds_whatever_the_closed_floor_reads() -> None:
    decision = guard_of({"straight": 30.0, "loop": 100.0}, CLOSED)
    assert decision.guard.sum_pct == pytest.approx(30.0)
    assert decision.guard.status is GuardStatus.HELD
    assert off(decision)


def test_with_the_floors_mixing_valve_open_both_circuits_count() -> None:
    decision = guard_of({"straight": 30.0, "loop": 100.0})
    assert decision.guard.sum_pct == pytest.approx(130.0)
    assert heats(decision)


def test_a_device_nobody_lists_counts_by_the_circuit_that_gives_less_way() -> None:
    """Read 100, listed by no circuit: on the closed floor it counts 0, on the straight circuit
    100 — the lower counts, so it carries the bath's 10 % to no start."""
    decision = guard_of({"straight": 10.0, "loop": 0.0, "unlisted": 100.0}, CLOSED)
    assert decision.guard.sum_pct == pytest.approx(10.0)
    assert decision.guard.status is GuardStatus.HELD
    assert off(decision)


@pytest.mark.parametrize(
    ("living", "total", "starts"), [(0.0, 0.0, False), (20.0, 40.0, False), (25.0, 50.0, True)]
)
def test_a_small_room_on_two_circuits_is_marked_on_both_with_one_cap(
    living: float, total: float, starts: bool
) -> None:
    """W66, S1: the bath, fed by both circuits, is marked too small to heat alone: each of its
    devices counts under the one cap, as much as the living room is open, not once per circuit."""
    inst = house(
        Circuit("main"),
        Circuit("floor", control=CircuitControl.MIXING_VALVE),
        zones=(
            Zone("living", "main"),
            Zone("bath", "main", devices=frozenset({"straight"})),
            Zone("bath", "floor", devices=frozenset({"loop"})),
        ),
    )
    readings = [opened("living", ("l", living)), opened("bath", ("straight", 60.0), ("loop", 80.0))]
    inputs = mixed_step(0.0, living=False, bath=True, openings=guard_rooms(inst, readings))
    marked = replace(MIXED, valve_guard=replace(GUARD, small_rooms=("bath",)))
    _state, [decision] = run([inputs], marked)
    assert decision.guard.sum_pct == pytest.approx(total)
    assert decision.guard.small_rooms == ("bath",)
    assert heats(decision) is starts
    if not starts:
        assert decision.guard.status is GuardStatus("small_rooms")
        assert off(decision)


def test_a_device_nobody_lists_counts_in_full_where_no_way_is_closed() -> None:
    decision = guard_of({"straight": 10.0, "loop": 0.0, "unlisted": 100.0})
    assert decision.guard.sum_pct == pytest.approx(110.0)
    assert heats(decision)
    assert decision.mode is ControlMode.HEATING
