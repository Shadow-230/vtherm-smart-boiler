"""I22.17 (the owner, 2026-12-08): the repair issue naming the rooms VT's central boiler can never
call for on their own — the answer "never" with both of VT's thresholds known — once one has
waited long enough at full demand over the last week, kept until they can call."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.zone_call import (
    CANNOT_CALL_WAIT_S,
    WEEK_S,
    CannotCallRoom,
    VtThresholds,
    Wait,
    ZoneCallView,
    ZoneLoad,
    cannot_call_room,
    rooms_cannot_call,
    zone_call,
)

H = 3600.0

SWITCH = ZoneLoad("climate.office", known=True, devices=1, power_w=1500.0, staggered=True)
FLOOR = ZoneLoad("climate.floor", known=True, devices=1, power_w=300.0, staggered=True)
BATH = ZoneLoad("climate.bath", known=True, devices=1, power_w=450.0, staggered=True)
BOTH = VtThresholds(devices=2, power_w=800.0)


def waited(seconds: float | None) -> Wait | None:
    """A week's wait of ``seconds`` at full demand, all of the week known; ``None``: not known."""
    return None if seconds is None else Wait(WEEK_S, WEEK_S, seconds)


def view(
    load: ZoneLoad, thresholds: VtThresholds, week: float | None, day: float | None = None
) -> ZoneCallView:
    return ZoneCallView(load.zone_id, zone_call(load, thresholds), waited(day), waited(week))


def judge(
    loads: list[ZoneLoad],
    thresholds: VtThresholds,
    weeks: dict[str, float | None],
    named: tuple[CannotCallRoom, ...] = (),
) -> tuple[CannotCallRoom, ...] | None:
    views = [view(load, thresholds, weeks.get(load.zone_id)) for load in loads]
    return rooms_cannot_call(thresholds, loads, views, named)


def test_the_provisional_wait_is_three_hours_in_a_week() -> None:
    """Provisional (K4): 3 h at full demand over the last 7 days, VT's own delay left out —
    more than one cold morning, so the notice, which leads to a lower threshold and with it more
    starts, rests on a pattern."""
    assert CANNOT_CALL_WAIT_S == 3 * H


def test_a_room_that_never_calls_and_waited_long_enough_is_named() -> None:
    """The owner's case: a 300 W floor loop against 800 W and 2 devices, 5 h waited in a week;
    named with its wait, its power and its devices as VT counts them."""
    found = judge([FLOOR, SWITCH], BOTH, {"climate.floor": 5 * H, "climate.office": 9 * H})
    assert found == (CannotCallRoom("climate.floor", 5 * H, 300.0, 1),)


def test_a_room_that_waited_less_is_not_named_yet() -> None:
    assert judge([FLOOR], BOTH, {"climate.floor": 3 * H - 1}) == ()
    assert judge([FLOOR], BOTH, {"climate.floor": 3 * H}) == (
        CannotCallRoom("climate.floor", 3 * H, 300.0, 1),
    )


def test_only_the_weeks_wait_counts() -> None:
    """The day's wait is the week's too; the day alone is never read."""
    views = [view(FLOOR, BOTH, week=H, day=10 * H)]
    assert rooms_cannot_call(BOTH, [FLOOR], views) == ()


def test_the_rooms_come_longest_wait_first() -> None:
    found = judge([FLOOR, BATH], BOTH, {"climate.floor": 4 * H, "climate.bath": 8 * H})
    assert found is not None
    assert [room.zone_id for room in found] == ["climate.bath", "climate.floor"]


def test_a_room_that_can_call_by_either_threshold_is_never_named() -> None:
    """VT calls when either threshold is reached: a room of 1500 W calls from 54 % of its demand
    by power, whatever it waited at 95 % and more."""
    assert judge([SWITCH], BOTH, {"climate.office": 20 * H}) == ()
    one_device = VtThresholds(devices=1, power_w=800.0)
    assert judge([FLOOR], one_device, {"climate.floor": 20 * H}) == ()
    # By devices: two valves against a threshold of 2, whatever their power.
    valves = ZoneLoad("climate.valves", known=True, devices=2, power_w=100.0)
    assert judge([valves], BOTH, {"climate.valves": 20 * H}) == ()


def test_once_named_a_room_stays_until_it_can_call() -> None:
    """The owner's decision: the issue goes once they can call, not once they wait less — a mild
    week does not clear it. Its figures follow what is known now."""
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    assert named is not None
    quiet = judge([FLOOR], BOTH, {"climate.floor": 0.0}, named)
    assert quiet == (CannotCallRoom("climate.floor", 0.0, 300.0, 1),)
    # Its wait not known now (no helper's state in the week): its last wait stays.
    assert judge([FLOOR], BOTH, {"climate.floor": None}, named) == named
    # VT's device threshold lowered to 1: it calls by itself — gone.
    lowered = VtThresholds(devices=1, power_w=800.0)
    assert judge([FLOOR], lowered, {"climate.floor": 5 * H}, named) == ()
    # Its power raised in VT above the threshold: gone too.
    stronger = ZoneLoad("climate.floor", known=True, devices=1, power_w=1000.0)
    assert judge([stronger], BOTH, {"climate.floor": 5 * H}, named) == ()


def test_a_room_no_longer_given_goes() -> None:
    """Unticked in VT, or removed: no room any more, so not named."""
    named = judge([FLOOR, BATH], BOTH, {"climate.floor": 5 * H, "climate.bath": 5 * H})
    assert named is not None
    assert len(named) == 2
    found = judge([BATH], BOTH, {"climate.bath": 5 * H}, named)
    assert found == (CannotCallRoom("climate.bath", 5 * H, 450.0, 1),)


# --- negative tests at the boundary: VT's thresholds unknown or 0, a room's power unknown, a room
# handed over late, both thresholds set; wrong and mixed-up input ---------------------------------


def test_vts_thresholds_unknown_judge_nothing_and_leave_the_issue_as_it_is() -> None:
    """Either threshold not known — not picked, or VT's entity unavailable while VT reloads —:
    "never" cannot be told from "calls by the other", so nothing is raised or cleared."""
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    for thresholds in (
        VtThresholds(),
        VtThresholds(devices=None, power_w=800.0),
        VtThresholds(devices=2, power_w=None),
    ):
        assert judge([FLOOR], thresholds, {"climate.floor": 20 * H}) is None
        assert judge([FLOOR], thresholds, {"climate.floor": 20 * H}, named) is None


def test_thresholds_of_zero_are_off_and_let_no_room_call() -> None:
    """VT: a threshold of 0 never lets anything call. Both 0: VT never starts the boiler, and
    every room that waited is named; one 0: the other decides."""
    off = VtThresholds(devices=0, power_w=0.0)
    found = judge([SWITCH, FLOOR], off, {"climate.office": 4 * H, "climate.floor": 5 * H})
    assert found is not None
    assert [room.zone_id for room in found] == ["climate.floor", "climate.office"]
    devices_off = VtThresholds(devices=0, power_w=800.0)
    assert judge([SWITCH], devices_off, {"climate.office": 9 * H}) == ()  # 1500 W reaches 800 W
    assert judge([FLOOR], devices_off, {"climate.floor": 9 * H}) == (
        CannotCallRoom("climate.floor", 9 * H, 300.0, 1),
    )
    power_off = VtThresholds(devices=1, power_w=0.0)
    assert judge([FLOOR], power_off, {"climate.floor": 9 * H}) == ()  # one device is enough


def test_a_room_without_power_in_vt_is_judged_by_its_devices() -> None:
    """VT counts no power for a room without one (``sensor.py`` 1084-1086): with too few devices
    it never calls, named with its power as VT holds it."""
    for power in (None, 0.0):
        load = ZoneLoad("climate.a", known=True, devices=1, power_w=power)
        found = judge([load], BOTH, {"climate.a": 5 * H})
        assert found == (CannotCallRoom("climate.a", 5 * H, power, 1),)
    # Enough devices: it calls by them, whatever its power.
    two = ZoneLoad("climate.b", known=True, devices=2, power_w=None)
    assert judge([two], BOTH, {"climate.b": 5 * H}) == ()


def test_a_room_whose_devices_are_not_known_is_not_judged() -> None:
    """Its devices not known (VT holds no underlying for it): it might call by them — never
    named on the power alone, and one already named keeps its last figures."""
    load = ZoneLoad("climate.floor", known=True, devices=None, power_w=300.0)
    assert judge([load], BOTH, {"climate.floor": 9 * H}) == ()
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    assert judge([load], BOTH, {"climate.floor": 9 * H}, named) == named
    # Its devices not known but its power enough: it calls by power — gone.
    strong = ZoneLoad("climate.floor", known=True, devices=None, power_w=1600.0)
    assert zone_call(strong, BOTH).partial
    assert judge([strong], BOTH, {"climate.floor": 9 * H}, named) == ()


def test_a_room_handed_over_late() -> None:
    """Not handed over yet: not judged — not named, and one already named (VT reloading it)
    keeps its last figures. Handed over later with its week's wait already long: named at once."""
    late = ZoneLoad("climate.floor")
    assert judge([late], BOTH, {"climate.floor": 9 * H}) == ()
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    assert judge([late], BOTH, {"climate.floor": 9 * H}, named) == named
    assert judge([FLOOR], BOTH, {"climate.floor": 9 * H}) == (
        CannotCallRoom("climate.floor", 9 * H, 300.0, 1),
    )


def test_both_thresholds_set_each_decides_alone() -> None:
    """With both set, a room is named only when neither lets it call: too few devices and too
    little power."""
    rooms = [
        FLOOR,  # 1 device, 300 W: neither
        ZoneLoad("climate.two", known=True, devices=2, power_w=300.0),  # devices
        ZoneLoad("climate.big", known=True, devices=1, power_w=900.0),  # power
    ]
    weeks: dict[str, float | None] = {room.zone_id: 6 * H for room in rooms}
    assert judge(rooms, BOTH, weeks) == (CannotCallRoom("climate.floor", 6 * H, 300.0, 1),)


def test_a_wrong_wait_names_nothing() -> None:
    """A wait that is no finite number of seconds — NaN, infinite, below 0 — is no wait: nothing
    raised on it, and a room already named keeps its last figures."""
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    for wrong in (float("nan"), float("inf"), -1.0):
        assert judge([FLOOR], BOTH, {"climate.floor": wrong}) == ()
        assert judge([FLOOR], BOTH, {"climate.floor": wrong}, named) == named


def test_a_wrong_threshold_judges_nothing() -> None:
    """A threshold below 0 or no finite number is none VT could hold: not judged."""
    named = judge([FLOOR], BOTH, {"climate.floor": 5 * H})
    for wrong in (
        VtThresholds(devices=-1, power_w=800.0),
        VtThresholds(devices=2, power_w=float("nan")),
        VtThresholds(devices=2, power_w=float("inf")),
        VtThresholds(devices=2, power_w=-5.0),
    ):
        assert judge([FLOOR], wrong, {"climate.floor": 9 * H}, named) is None


def test_a_view_without_its_room_and_a_room_twice() -> None:
    """Mixed up: a view of a room not given is left out; a room given twice is named once, by
    its first view."""
    views = [view(FLOOR, BOTH, 5 * H), view(BATH, BOTH, 5 * H)]
    assert rooms_cannot_call(BOTH, [FLOOR], views) == (
        CannotCallRoom("climate.floor", 5 * H, 300.0, 1),
    )
    twice = [view(FLOOR, BOTH, 5 * H), view(FLOOR, BOTH, 6 * H)]
    assert rooms_cannot_call(BOTH, [FLOOR, FLOOR], twice) == (
        CannotCallRoom("climate.floor", 5 * H, 300.0, 1),
    )


def test_a_named_room_comes_back_from_its_stored_state() -> None:
    """I24.1: a room the issue names is kept in the advice store — its wait, power and devices —
    and comes back from it as it was, under the room it is now (``zone_id``: its entity, which a
    rename may have changed)."""
    room = CannotCallRoom("climate.bath", 3.5 * H, 300.0, 1)
    assert cannot_call_room("climate.bath", room.to_state()) == room
    assert cannot_call_room("climate.bath_new", room.to_state()) == CannotCallRoom(
        "climate.bath_new", 3.5 * H, 300.0, 1
    )
    unknown = CannotCallRoom("climate.bath", 3 * H, None, None)
    assert cannot_call_room("climate.bath", unknown.to_state()) == unknown


@pytest.mark.parametrize("waiting", [None, "3", True, float("nan"), float("inf"), -1.0], ids=repr)
def test_a_stored_room_without_a_wait_it_could_have_is_none(waiting: object) -> None:
    """Wrong or missing: a wait that is no finite number of seconds, 0 or more, brings nothing
    back — the analyses decide again."""
    state = {"waiting_s": waiting, "power_w": 300.0, "devices": 1}
    assert cannot_call_room("climate.bath", state) is None
    assert cannot_call_room("climate.bath", {}) is None


@pytest.mark.parametrize(
    ("power", "devices"),
    [("300", "1"), (float("nan"), True), (-5.0, -1), (float("inf"), 1.5), (None, None)],
    ids=repr,
)
def test_a_stored_room_s_wrong_figures_read_as_not_known(power: object, devices: object) -> None:
    """A power or a count of devices that is not one VT could give is not known ("—" in the
    text), the room still named by its wait."""
    state = {"waiting_s": 4 * H, "power_w": power, "devices": devices}
    assert cannot_call_room("climate.bath", state) == CannotCallRoom(
        "climate.bath", 4 * H, None, None
    )
