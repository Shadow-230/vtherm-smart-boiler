"""W9 (``plan-w61-enough-flow.md`` R10, R32 to R41 and the table after them): the plugin answers VT
before it closes a room's valve, holds the last valves open until the boiler's pump stops, and then
closes them itself.

The writer is the plugin's own; VT, the valves and control stand in (``valve_writer_house``). Every
test ends at the valve: what it got from the plugin, in order, and where it stands at the end.
"""

from __future__ import annotations

import copy
import logging
import random
import sys
from collections.abc import AsyncIterator, Callable
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components import vtherm_smart_boiler
from custom_components.vtherm_smart_boiler import feature_manager
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import ValveWriter

from .harness import FakeZones
from .valve_writer_house import (
    MINUTE,
    OPEN,
    SETTLED_S,
    STORE_WORD,
    Disk,
    House,
    Room,
    Valves,
    build,
    done,
    finished,
    running,
    settle,
    tear_down,
    vt_may_hold,
    warnings_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

NAN = float("nan")


@pytest.fixture(autouse=True)
def _vt_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    vt_may_hold(monkeypatch)


@pytest.fixture
def disk(monkeypatch: pytest.MonkeyPatch) -> Disk:
    return Disk(monkeypatch)


@pytest.fixture
async def house(
    hass: HomeAssistant,
    freezer: Any,
    zones: FakeZones,
    hass_storage: dict[str, Any],
    disk: Disk,
) -> AsyncIterator[House]:
    built = await build(hass, freezer, zones, Valves(hass), hass_storage)
    yield built
    disk.full, disk.delay = False, 0.0
    await tear_down(built)


def pair(room: Room, closed: float = 0.0) -> list[tuple[str, float]]:
    """The one closing the plugin writes: the opening entity first, then 100 minus it."""
    opening, closing = room.valves[0]
    return [(opening, closed)] + ([] if closing is None else [(closing, 100.0 - closed)])


# --- VT asks before it closes a valve -----------------------------------------------------------


async def test_the_last_open_valve_is_held_while_the_boiler_burns(house: House) -> None:
    """The last room is warm while the boiler still burns: its valve stays open as it stands, VT
    hears "closed, and I write it", for the limit's 2 minutes, the 20 after heating and 2 to
    close."""
    hall = house.add_room("hall")
    await house.burning()
    answer = await house.hold(hall)
    assert answer.settle_sec == pytest.approx(120 + 1200 + 120, abs=10)
    await house.later(5 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN
    assert house.valves.value(hall.closing) == 100 - OPEN
    assert house.writer.held_rooms == {hall.entity}
    assert house.writer.held_valves == {hall.valve}
    assert house.begun(hall.valve) == 1


async def test_the_time_told_is_the_longest_this_hold_may_last(house: House) -> None:
    """Heating ended 5 minutes ago and the pump still runs as the last room closes: VT is told
    what is left of the 20 minutes, and 2 to close; no wait of the limit before it."""
    hall = house.add_room("hall")
    house.before_stop_s = 900.0
    await house.burning()
    house.boiler_stops()
    await house.later(5 * MINUTE)
    answer = await house.hold(hall)
    assert answer.settle_sec == pytest.approx(1200 - 300 + 120, abs=20)


async def test_the_note_is_on_the_disk_before_vt_hears_yes(house: House) -> None:
    """Were the power to fail a second after the answer, the next run must know the valve: its
    note is stored when VT gets its answer."""
    hall = house.add_room("hall", max_closing=90)
    await house.burning()
    assert house.stored() == []
    answer = await house.ask(hall, house.request(hall, 10))
    assert answer is not None
    [note] = house.stored()
    assert (note["valve"], note["room_id"]) == (hall.valve, hall.entity)
    assert (note["closed"], note["stood_at"]) == (10, OPEN)
    assert note["closing_entity"] == hall.closing


async def test_a_slow_head_is_noted_at_what_vt_last_sent(house: House) -> None:
    """A slow head was sent 40 and stands at 25 as VT closes it; it then reaches 40. That is no
    hand that opened it: the note stays, and the valve is closed in the end."""
    hall = house.add_room("hall")
    await house.burning(opening=40)
    house.valves.reads(hall.valve, 25)
    await house.hold(hall)
    [note] = house.stored()
    assert note["stood_at"] == 40
    house.valves.reads(hall.valve, 40)
    await house.later(60)
    assert hall.valve in house.writer.held_valves
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)


async def test_asked_to_close_again_in_a_hold_the_answer_is_the_same(house: House) -> None:
    """The room's need moves from 4 to 6 % and is still "closed": the same hold goes on, with what
    is left of its time, and is not begun anew."""
    hall = house.add_room("hall")
    await house.burning()
    first = await house.hold(hall)
    await house.later(5 * MINUTE)
    second = await house.vt(hall, 0, percent_open=6)
    assert second is not None
    assert second.settle_sec == pytest.approx(first.settle_sec - 300, abs=10)
    assert house.begun(hall.valve) == 1
    assert house.valves.ours == []
    assert [w.value for w in house.valves.vts] == [OPEN, 100 - OPEN]  # VT has written no closing


BAD_QUESTIONS = (
    [
        pytest.param({field: wrong}, id=f"{field}_{name}")
        for field in ("opening_degree",)
        for name, wrong in (
            ("missing", ...),
            ("none", None),
            ("nan", NAN),
            ("infinite", float("inf")),
            ("bool", False),
            ("text", "0"),
            ("list", [0]),
            ("below_what_the_valve_takes", -5),
        )
    ]
    + [
        pytest.param({"opening_degree_entity_id": wrong}, id=f"valve_{name}")
        for name, wrong in (
            ("missing", ...),
            ("none", None),
            ("empty", ""),
            ("number", 5),
            ("no_dot", "hall_valve"),
            ("other_domain", "switch.hall_valve_opening"),
            ("of_no_room", "number.somebody_elses"),
        )
    ]
    + [
        pytest.param({"cause": wrong}, id=f"cause_{name}")
        for name, wrong in (
            ("missing", ...),
            ("none", None),
            ("unknown", "spring_cleaning"),
            ("number", 1),
            ("turn_off", "turn_off"),
            ("startup", "startup"),
            ("repair", "repair"),
        )
    ]
    + [
        pytest.param({"hvac_mode": ...}, id="mode_missing"),
        pytest.param(
            {"closing_degree_entity_id": "switch.hall_closing"}, id="closing_other_domain"
        ),
        pytest.param({"closing_degree_entity_id": 7}, id="closing_number"),
    ]
)


@pytest.mark.parametrize("wrong", BAD_QUESTIONS)
async def test_a_question_that_cannot_be_used_leaves_vt_to_close(
    house: House, wrong: dict[str, Any]
) -> None:
    """VT's question lacks a field, or a field holds what it cannot be, or VT closes for another
    cause than its regulation: the plugin takes nothing over, and VT's closing stays VT's."""
    hall = house.add_room("hall")
    await house.burning()
    assert await done(house.start(house.ask(hall, house.request(hall, 0, **wrong)))) is None
    assert house.writer.held_rooms == frozenset()
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []
    await house.later(2 * MINUTE)
    assert house.valves.ours == []


@pytest.mark.parametrize("question", [None, "closed", 0, {"opening_degree": 0}, object()])
async def test_a_question_that_is_none_at_all_is_answered_with_nothing(
    house: House, question: Any
) -> None:
    """Something else than VT's question comes: no answer, no error, and the next true question is
    still answered."""
    hall = house.add_room("hall")
    await house.burning()
    assert await done(house.start(house.ask(hall, question))) is None
    await house.hold(hall)


async def test_the_room_is_the_thermostat_asked_not_the_head_named(house: House) -> None:
    """VT's question names the head's climate, which the plugin does not know: the room is the
    thermostat whose manager was asked, so its valve is held all the same."""
    hall = house.add_room("hall")
    await house.burning()
    answer = await house.vt(hall, 0, climate_entity_id="climate.a_head_of_any_name")
    assert answer is not None
    assert house.writer.held_rooms == {hall.entity}


# --- the note cannot be stored --------------------------------------------------------------------


async def test_a_full_disk_lets_vt_close(house: House, disk: Disk) -> None:
    """The disk is full, and Home Assistant only logs it: no note, so no hold. VT closes the
    valve."""
    hall = house.add_room("hall")
    await house.burning()
    disk.full = True
    assert await house.vt(hall, 0) is None
    assert disk.writings > 0
    assert house.stands_closed(hall)
    assert house.writer.held_rooms == frozenset()
    await house.later(5 * MINUTE)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []
    assert house.valves.value(hall.valve) == 0


@pytest.mark.parametrize(("delay", "held"), [(1.5, True), (2.6, False), (30.0, False)])
async def test_a_slow_disk_gets_two_seconds(
    house: House, disk: Disk, delay: float, held: bool
) -> None:
    """A disk that takes its time: within 2 seconds the hold stands; longer, and VT closes, in
    time for VT's 10 seconds. The note that lands later is taken back, so the next start shuts
    nothing for it."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = delay
    asking = house.start(house.moves(hall, 0))
    waited = await house.until(asking.done, 5, step=0.5)
    [answer] = asking.result()
    assert (answer is not None) is held
    assert waited <= 2.6
    house.demands(hall, 0)
    if held:
        assert house.valves.value(hall.valve) == OPEN
        return
    assert house.valves.value(hall.valve) == 0
    await house.later(delay + 10)
    disk.delay = 0.0
    await house.later(3 * MINUTE)
    assert house.stored() == []
    assert house.writer.held_valves == frozenset()


async def test_cancelled_by_vt_neither_a_hold_nor_a_note_is_left_alone(
    house: House, disk: Disk
) -> None:
    """VT gives up waiting for the plugin and closes the valve itself: whatever the plugin had
    begun, in the end nothing is held and no note waits for a later start."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 20.0
    asking = house.start(house.ask(hall, house.request(hall, 0)))
    await house.later(1, 1)
    asking.cancel()
    await settle()
    for entity, value in pair(hall):
        house.valves.vt_writes(entity, value)
    hall.told[hall.valve] = 0
    await house.tell(hall, 0)
    house.demands(hall, 0)
    await house.later(30)
    disk.delay = 0.0
    await house.later(5 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_rooms == frozenset()
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


# --- an error inside ---------------------------------------------------------------------------


def _control_fails(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    assert house.control is not None
    house.control.fail = True


def _rooms_fail(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> None:
        raise RuntimeError("the rooms cannot be read")

    monkeypatch.setattr(house.coordinator.link, "zones", boom)


def _room_fails(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(entity_id: str) -> None:
        raise RuntimeError("the room cannot be read")

    monkeypatch.setattr(house.coordinator.link, "hold_room", boom)


@pytest.mark.parametrize("breaks", [_control_fails, _rooms_fail, _room_fails])
async def test_an_error_inside_lets_vt_close_and_is_logged_once(
    house: House,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    breaks: Callable[[House, pytest.MonkeyPatch], None],
) -> None:
    """Something of the plugin's fails as VT asks: VT gets nothing and closes, and the user's log
    has it once, with its trace, however often VT asks (the rest is for the debug log)."""
    hall = house.add_room("hall")
    await house.burning()
    with monkeypatch.context() as broken:
        breaks(house, broken)
        caplog.clear()
        for _ in range(3):
            assert await done(house.start(house.ask(hall, house.request(hall, 0)))) is None
        [told] = [
            r
            for r in caplog.records
            if r.levelno >= logging.INFO and "vtherm_smart_boiler" in r.name
        ]
        assert told.exc_info
    assert house.stored() == []
    assert house.valves.ours == []


async def test_an_error_inside_a_hold_still_closes_the_valve(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The rooms can no longer be read while a valve is held: it is not left open for that; it is
    closed by what its note says, and VT can open it again."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    with monkeypatch.context() as broken:
        _rooms_fail(house, broken)
        _room_fails(house, broken)
        _control_fails(house, broken)
        await house.later(30 * MINUTE)
        assert house.stands_closed(hall)
    assert house.control is not None
    house.control.fail = False
    assert await house.vt(hall, 60) is None
    await house.later(5 * MINUTE)
    assert house.valves.value(hall.valve) == 60


async def test_a_journal_that_fails_hinders_no_hold_and_no_closing(house: House) -> None:
    """The journal cannot write a hold down: the valve is held and closed all the same."""
    hall = house.add_room("hall")
    await house.burning()

    def boom(event: Any) -> None:
        raise RuntimeError("no journal")

    house.writer._noted = boom
    await house.hold(hall)
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


# --- off, and nothing that could answer --------------------------------------------------------


def _option_off(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    house.house["on"] = False


def _no_control(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    house.coordinator.control = None
    house.control = None
    house.tells = False


def _never_told(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    house.tells = False


def _not_attached(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    feature_manager.async_detach(house.hass, house.coordinator)


def _older_api(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    from custom_components.vtherm_smart_boiler import valve_writer

    monkeypatch.setitem(sys.modules, "vtherm_api.valve_write", None)
    import vtherm_api

    monkeypatch.delattr(vtherm_api, "ValveWriteDecision", raising=False)
    for module in (valve_writer, feature_manager):
        if hasattr(module, "ValveWriteDecision"):
            monkeypatch.setattr(module, "ValveWriteDecision", None)


@pytest.mark.parametrize(
    "off",
    [_option_off, _no_control, _never_told, _not_attached, _older_api],
    ids=lambda f: f.__name__,
)
async def test_off_the_plugin_answers_nothing_writes_nothing_and_makes_no_file(
    house: House,
    monkeypatch: pytest.MonkeyPatch,
    off: Callable[[House, pytest.MonkeyPatch], None],
) -> None:
    """The option is off (or VT is 13, or a bypass is ticked: control says it the same way), there
    is no control, control has not spoken yet, no entry runs, or ``vtherm_api`` has no such
    question: every valve is VT's alone, as without the plugin."""
    off(house, monkeypatch)
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    for room in (hall, bath):
        assert await house.vt(room, 0) is None
    await house.later(3 * MINUTE)
    house.boiler_stops(pump=False)
    await house.later(3 * MINUTE)
    assert await house.vt(hall, 60) is None
    assert house.valves.ours == []
    assert (house.valves.value(hall.valve), house.valves.value(bath.valve)) == (60, 0)
    assert not [key for key in house.storage if STORE_WORD in key]
    assert house.writer.held_valves == frozenset()
    assert house.writer.shown.valves == ()
    assert house.events == []


# --- R32, R33, R34: what does not fit ----------------------------------------------------------


def _house(**changes: Any) -> Callable[[House, Room], Any]:
    def change(house: House, room: Room) -> None:
        house.house |= changes

    return change


def _room(**changes: Any) -> Callable[[House, Room], Any]:
    def change(house: House, room: Room) -> None:
        for name, value in changes.items():
            setattr(room, name, value)

    return change


def _not_fitting(house: House, room: Room) -> None:
    house.not_fitting.add(room.key)


def _nothing_known_of_the_boiler(house: House, room: Room) -> None:
    house.flame = house.pump = house.relay = None


def _window_sensor(house: House, room: Room) -> None:
    house.hass.states.async_set(house.zones.thermostats[room.key].window_sensor, "on")


def _window_found_by_vt(house: House, room: Room) -> None:
    house.zones.vt_event(room.key, "window_auto", start=True)


def _vts_safety(house: House, room: Room) -> None:
    house.zones.vt_event(room.key, "safety", start=True)


def _no_thermometer(house: House, room: Room) -> None:
    thermometer = house.zones.thermostats[room.key].thermometer
    room.temperature = None
    house.hass.states.async_set(thermometer, "unavailable")


def _another_room_calls(house: House, room: Room) -> None:
    house.add_plain_room("loft", calls=True)


def _a_room_not_known(house: House, room: Room) -> None:
    loft = house.add_plain_room("loft", calls=False)
    loft.mode = "unknown"
    house.show(loft)


NEVER: list[Any] = [
    pytest.param(_house(on=False), Cause.NOT_OFFERED, id="option_off"),
    pytest.param(_not_fitting, Cause.NOT_OFFERED, id="behind_a_mixing_valve"),
    pytest.param(_house(controls=False), Cause.NO_CONTROL, id="control_off"),
    pytest.param(_house(fault=True), Cause.FAULT, id="boiler_fault"),
    pytest.param(_house(stopped=True), Cause.STOPPED, id="vt_stopped"),
    pytest.param(_house(hot_water=True), Cause.HOT_WATER, id="hot_water"),
    pytest.param(_house(cutoff=True), Cause.CUTOFF, id="outdoor_cutoff"),
    pytest.param(_nothing_known_of_the_boiler, Cause.BOILER_UNKNOWN, id="boiler_not_known"),
    pytest.param(_room(mode="off"), Cause.ROOM_OFF, id="room_off"),
    pytest.param(_room(mode="auto"), Cause.ROOM_OFF, id="room_auto"),
    pytest.param(_room(mode="cool"), Cause.ROOM_OFF, id="room_cools"),
    pytest.param(_window_sensor, Cause.WINDOW, id="window_sensor"),
    pytest.param(_window_found_by_vt, Cause.WINDOW, id="window_found_by_vt"),
    pytest.param(
        _room(off_reason="hvac_off_window_detection"), Cause.WINDOW, id="off_for_a_window"
    ),
    pytest.param(
        _room(members={"is_overpowering_detected": True}), Cause.SHED, id="power_shed_by_vt"
    ),
    pytest.param(_vts_safety, Cause.NOT_TRUSTED, id="vts_safety"),
    pytest.param(_no_thermometer, Cause.NOT_TRUSTED, id="thermometer_gone"),
    pytest.param(_room(temperature=22.1), Cause.TOO_WARM, id="too_warm"),
    pytest.param(_house(others_ask=True), Cause.OTHERS_HEATED, id="a_tank_asks"),
    pytest.param(_another_room_calls, Cause.OTHERS_HEATED, id="another_room_calls"),
    pytest.param(_a_room_not_known, Cause.OTHERS_HEATED, id="another_room_not_known"),
]


@pytest.fixture
async def _vts_events(house: House) -> AsyncIterator[None]:
    """The link follows VT's window and safety events, as in an entry that runs."""
    stop = house.coordinator.link.start(house.coordinator.link._started_at)
    yield
    stop()


@pytest.mark.usefixtures("_vts_events")
@pytest.mark.parametrize("change", [pytest.param(p.values[0], id=p.id) for p in NEVER])
async def test_where_a_hold_does_not_fit_vt_closes(
    house: House, change: Callable[[House, Room], Any]
) -> None:
    """The house or the room is such that no valve may be held (R32, R34): VT closes it, as ever,
    and the plugin writes nothing."""
    hall = house.add_room("hall")
    await house.burning()
    change(house, hall)
    await house.step()
    assert await house.vt(hall, 0) is None
    await house.later(2 * MINUTE)
    assert house.stands_closed(hall)
    assert house.valves.ours == []
    assert house.begun(hall.valve) == 0


@pytest.mark.usefixtures("_vts_events")
@pytest.mark.parametrize(("change", "cause"), NEVER)
async def test_where_a_hold_no_longer_fits_the_plugin_closes_at_once(
    house: House, change: Callable[[House, Room], Any], cause: Cause
) -> None:
    """The same turns up while a valve is held — the room switched off, a window opened, hot water
    drawn: VT writes nothing then, so the plugin closes the valve itself within a step or two, both
    its entities, once."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    change(house, hall)
    await house.later(20)
    assert house.stands_closed(hall)
    assert house.valves.written() == pair(hall)
    assert house.causes(hall.valve) == [cause]
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


@pytest.mark.parametrize(
    ("heating", "flame", "pump", "relay", "hot_water"),
    [
        pytest.param(False, False, False, None, False, id="no_burn_at_all"),
        pytest.param(True, True, True, None, True, id="a_burn_for_hot_water"),
        pytest.param(True, False, True, None, False, id="heating_asked_the_flame_not_lit"),
        pytest.param(False, True, True, None, False, id="a_flame_that_is_not_ours"),
    ],
)
async def test_without_a_burn_for_the_rooms_nothing_is_held(
    house: House, heating: bool, flame: bool, pump: bool, relay: bool | None, hot_water: bool
) -> None:
    """No burn for the rooms before: no water of theirs moves, so VT closes as ever."""
    hall = house.add_room("hall")
    house.heating, house.flame, house.pump, house.relay = heating, flame, pump, relay
    house.house["hot_water"] = hot_water
    await house.burning()
    house.house["hot_water"] = False
    if hot_water:
        house.heating, house.flame = False, False
        await house.step()
    assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)
    assert house.valves.ours == []


async def test_vts_first_writing_after_a_start_is_never_put_off(house: House) -> None:
    """A crash left the valve open, and VT closes it as it starts: the plugin has not seen VT open
    it, so VT closes."""
    hall = house.add_room("hall", opening=OPEN)
    await house.later(30)
    assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)
    assert house.valves.ours == []


async def test_a_valve_open_by_a_few_percent_is_closed_by_vt(house: House) -> None:
    """Open by 2 %, it lets next to nothing through: VT closes it."""
    hall = house.add_room("hall")
    await house.burning(opening=2)
    assert await house.vt(hall, 0) is None
    assert house.valves.ours == []


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "open", "nan", "-3", "140"])
async def test_a_valve_that_cannot_be_read_is_closed_by_vt(house: House, reading: str) -> None:
    """The valve tells no opening it can have: what stands open is not known, so VT closes it."""
    hall = house.add_room("hall")
    await house.burning()
    house.valves.reads(hall.valve, reading)
    assert await house.vt(hall, 0) is None
    assert house.writer.held_rooms == frozenset()
    assert house.valves.ours == []


async def test_a_closed_value_the_entity_does_not_take_is_vts_matter(house: House) -> None:
    """The entity's least is 5 and VT would write 0: the plugin could not write that either, so it
    holds nothing."""
    hall = house.add_room("hall", attributes={"min": 5})
    await house.burning()
    assert await house.vt(hall, 0) is None
    assert house.valves.ours == []


@pytest.mark.parametrize(("degrees", "held"), [(21.9, True), (22.0, True), (22.1, False)])
async def test_a_room_one_degree_above_its_setpoint_is_still_held(
    house: House, degrees: float, held: bool
) -> None:
    """The setpoint is 21: the heat the pump still brings may go in up to a degree above it."""
    hall = house.add_room("hall")
    await house.burning()
    hall.temperature = degrees
    await house.step()
    assert (await house.vt(hall, 0) is not None) is held


@pytest.mark.parametrize(("minutes", "held"), [(28, True), (32, False)])
async def test_the_setpoint_of_the_last_half_hour_counts(
    house: House, minutes: float, held: bool
) -> None:
    """The evening setback: from 22 down to 18 at a room of 21.5. Within half an hour its valve is
    held; later the room is too warm for it."""
    hall = house.add_room("hall", temperature=21.5, target=22.0)
    await house.burning()
    hall.target = 18.0
    await house.later(minutes * MINUTE)
    assert (await house.vt(hall, 0) is not None) is held


# --- more valves, more rooms ----------------------------------------------------------------------


async def test_of_two_rooms_closing_in_one_second_one_is_held(house: House) -> None:
    """Two rooms are warm at the same moment, and the first head still reads open as the second is
    asked: VT closes the first, the plugin holds the second, so one way stays."""
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    house.valves.deaf = {hall.valve, hall.closing}  # the radio takes its time
    assert await house.vt(hall, 0) is None
    assert await house.vt(bath, 0) is not None
    house.valves.deaf.clear()
    house.valves.reads(hall.valve, 0)
    house.valves.reads(hall.closing, 100)
    await house.later(3 * MINUTE)
    assert house.valves.value(bath.valve) == OPEN
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)
    assert house.stands_closed(bath)
    assert house.valves.written() == pair(bath)


async def test_two_rooms_asked_at_the_very_same_time_leave_one_open(house: House) -> None:
    """VT asks for both rooms side by side, neither answer waiting for the other: still one valve
    is held, not both and not none."""
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    asked = [house.start(house.moves(room, 0)) for room in (hall, bath)]
    await settle(80)
    answers = [task.result()[0] for task in asked]
    assert [answer is not None for answer in answers].count(True) == 1
    assert len(house.writer.held_valves) == 1
    for room in (hall, bath):
        house.demands(room, 0)
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)
    assert house.stands_closed(bath)


async def test_of_two_valves_in_one_room_the_last_is_held(house: House) -> None:
    """One room, two radiators: VT closes the first, as the other is open; the plugin holds the
    second, and closes that one alone."""
    hall = house.add_room("hall", second=True)
    await house.burning()
    assert await house.vt(hall, 0) is not None
    first, second = hall.valves
    assert [house.valves.value(v) for v, _ in hall.valves] == [0, OPEN]
    assert house.writer.held_valves == {second[0]}
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == [(second[0], 0), (second[1], 100)]
    assert house.valves.written(*first) == []
    assert house.stands_closed(hall)


async def test_another_valve_opened_wide_ends_the_hold(house: House) -> None:
    """The kitchen turns cold in a hold and VT opens its valve: the pump has its way, so the plugin
    closes the hall's, and does not touch the kitchen's."""
    hall, kitchen = house.add_room("hall"), house.add_room("kitchen")
    await house.burning(hall)
    await house.hold(hall)
    assert await house.vt(kitchen, 60) is None
    await house.later(20)
    assert house.stands_closed(hall)
    assert house.valves.value(kitchen.valve) == 60
    assert house.valves.written() == pair(hall)
    assert house.causes(hall.valve)[0] in (Cause.OTHERS_OPEN, Cause.OTHERS_HEATED)


async def test_with_the_limit_as_many_are_held_as_the_rest_lacks(house: House) -> None:
    """The limit's stop is 25 and three rooms stand at 10: all three are held, as two are only 20.
    A fourth opens by 10: now only the oldest is closed; with two and the fourth 20 points would
    remain."""
    house.house["guard_stop"] = 25.0
    rooms = [house.add_room(name) for name in ("hall", "bath", "study")]
    loft = house.add_room("loft")
    await house.burning(*rooms, opening=10)
    for room in rooms:
        assert await house.vt(room, 0) is not None
        await house.later(20)
    assert house.writer.held_rooms == {room.entity for room in rooms}
    assert await house.vt(loft, 10) is None
    await house.later(30)
    assert house.valves.written() == pair(rooms[0])
    assert [house.valves.value(room.valve) for room in rooms] == [0, 10, 10]


@pytest.mark.parametrize(("other", "held"), [(24, True), (25, False)])
async def test_with_the_limit_what_stays_open_decides(
    house: House, other: float, held: bool
) -> None:
    """The limit's stop is 25: with 24 points left the closing valve is held, with 25 VT closes
    it, though the other room calls."""
    house.house["guard_stop"] = 25.0
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning(hall, opening=OPEN)
    await house.vt(bath, other)
    assert (await house.vt(hall, 0) is not None) is held


@pytest.mark.parametrize(("other", "held"), [(5, True), (6, False)])
async def test_without_the_limit_another_valve_up_to_5_counts_as_shut(
    house: House, other: float, held: bool
) -> None:
    """A satisfied room's valve rests at 5: that is no way for the pump, at 6 it is one."""
    hall, bath = house.add_room("hall"), house.add_room("bath", opening=other)
    bath.share = 0.0
    await house.burning(hall)
    assert (await house.vt(hall, 0) is not None) is held


@pytest.mark.parametrize("counted", [True, False], ids=["both_rooms", "one_outside_the_boiler"])
async def test_a_valve_two_rooms_name_is_never_held(house: House, counted: bool) -> None:
    """One valve heats two rooms of VT's, the second one counted by VT's central boiler or not. The
    other room may want it open, and VT would not say so: VT closes it for either, and opens it
    for either, and the plugin never writes it."""
    hall, nook = house.add_room("hall"), house.add_room("nook")
    nook.valves = list(hall.valves)
    house.zones.configure(
        "nook",
        opening_degree_entity_ids=[hall.valve],
        closing_degree_entity_ids=[hall.closing],
        used_by_controls_central_boiler=counted,
    )
    nook.share = 0.0
    await house.burning(hall)
    assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()
    assert await house.vt(nook, 60) is None
    assert await house.vt(hall, 0) is None
    assert await house.vt(nook, 60) is None
    house.boiler_stops(pump=False)
    await house.later(30 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60
    assert house.valves.value(hall.closing) == 40


async def test_a_valve_that_is_none_of_the_rooms_own_is_never_held(house: House) -> None:
    """VT's question names a valve that stands in none of the room's settings: whose it is nobody
    knows, so VT closes it."""
    hall = house.add_room("hall")
    house.valves.add("number.attic_valve", 0)
    await house.burning()
    for value, answer in ((60, None), (0, None)):
        changes = {"opening_degree_entity_id": "number.attic_valve"}
        question = house.request(hall, value, **changes)
        assert await done(house.start(house.ask(hall, question))) is answer
        house.valves.vt_writes("number.attic_valve", value)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_a_room_with_another_valve_open_is_no_held_room(house: House) -> None:
    """The limit's stop is 50 and a room has two valves at 44. The first closes and is held; the
    second is open by VT's word, so the room takes heat and may call. The second closing too, the
    room is held."""
    house.house["guard_stop"] = 50.0
    hall = house.add_room("hall", second=True)
    await house.burning()
    first, second = (valve for valve, _ in hall.valves)
    [answer] = await house.moves(hall, 0, 0)
    assert answer is not None
    assert house.writer.held_valves == {first}
    assert house.writer.held_rooms == frozenset()
    [answer] = await house.moves(hall, 0, 1)
    assert answer is not None
    assert house.writer.held_valves == {first, second}
    assert house.writer.held_rooms == {hall.entity}
    house.demands(hall, 0)
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)


# --- the end of a hold (R37) -------------------------------------------------------------------


async def test_the_valve_is_closed_a_minute_after_the_pump_stopped(house: House) -> None:
    """Heating ends, the pump runs on for 4 minutes: the valve is open all that time, and closed
    once the pump has stood for a minute — the opening first, then the closing entity, once. Read
    back a minute later, the note goes."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.boiler_stops()
    await house.later(4 * MINUTE)
    assert house.valves.value(hall.valve) == OPEN
    house.pump = False
    await house.later(50)
    assert house.valves.ours == []
    await house.later(20)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)
    assert house.causes(hall.valve) == [Cause.PUMP_STOPPED]
    assert hall.valve in house.writer.held_valves  # not read back yet
    await house.later(SETTLED_S)
    assert house.writer.held_valves == house.writer.held_rooms == frozenset()
    assert house.stored() == []
    assert house.writer.shown.valves == ()
    await house.later(40 * MINUTE)
    assert house.valves.written() == pair(hall)


async def test_a_pump_that_stops_for_a_moment_ends_nothing(house: House) -> None:
    """The pump rests for 40 seconds and runs again: the hold goes on until it stands for a whole
    minute."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.boiler_stops()
    for _ in range(3):
        house.pump = False
        await house.later(40)
        house.pump = True
        await house.later(20)
    assert house.valves.ours == []
    house.pump = False
    await house.later(70)
    assert house.stands_closed(hall)


async def test_the_boiler_resting_on_its_own_thermostat_ends_nothing(house: House) -> None:
    """The boiler goes out by itself while heating is asked for, its pump standing for 3 minutes:
    it may light again, so the valve stays open."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.flame, house.pump = False, False
    await house.later(3 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN


async def test_without_a_pump_signal_the_hold_ends_5_minutes_after_the_burn(house: House) -> None:
    """Nothing tells whether the pump runs: 5 minutes after heating ended and the flame went out
    the valve is closed."""
    hall = house.add_room("hall")
    house.pump = None
    await house.burning()
    await house.hold(hall)
    house.boiler_stops(pump=None)
    await house.later(4 * MINUTE + 50)
    assert house.valves.value(hall.valve) == OPEN
    await house.later(30)
    assert house.stands_closed(hall)


async def test_on_the_relay_the_relays_off_begins_the_5_minutes(house: House) -> None:
    """A boiler on a relay, with no flame and no pump signal: 5 minutes after the relay went off
    the valve is closed."""
    hall = house.add_room("hall")
    house.flame, house.pump, house.relay = None, None, True
    await house.burning()
    await house.hold(hall)
    house.heating, house.relay = False, False
    await house.later(4 * MINUTE + 50)
    assert house.valves.value(hall.valve) == OPEN
    await house.later(30)
    assert house.stands_closed(hall)


async def test_a_pump_that_never_stops_ends_the_hold_after_20_minutes(house: House) -> None:
    """The pump's signal is stuck on: 20 minutes after heating ended the valve is closed all the
    same."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.boiler_stops()
    await house.later(19 * MINUTE + 50)
    assert house.valves.value(hall.valve) == OPEN
    await house.later(30)
    assert house.stands_closed(hall)
    assert house.causes(hall.valve) == [Cause.TIME_UP]


async def test_a_boiler_that_never_stops_heating_ends_the_hold_at_the_time_told(
    house: House,
) -> None:
    """Heating never ends though nobody calls: when the time VT was told is nearly over, 2 minutes
    before it, the valve is closed."""
    hall = house.add_room("hall")
    await house.burning()
    answer = await house.hold(hall)
    told = answer.settle_sec
    await house.later(told - 120 - 20)
    assert house.valves.value(hall.valve) == OPEN
    await house.later(40)
    assert house.stands_closed(hall)
    assert house.causes(hall.valve) == [Cause.ANNOUNCED_OVER]


async def test_control_gone_silent_ends_the_hold_within_a_minute_or_so(house: House) -> None:
    """Control hangs and says nothing more: the writer's own clock closes the valve."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.tells = False
    await house.later(40)
    assert house.valves.value(hall.valve) == OPEN
    await house.later(50)
    assert house.stands_closed(hall)
    assert house.causes(hall.valve) == [Cause.NO_CONTROL]


async def test_a_failed_step_of_control_ends_the_hold_at_once(house: House) -> None:
    """A step of control's fails, and it says so: the valve is closed without waiting."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.writer.follow(None)
    await settle()
    assert house.stands_closed(hall)
    assert house.causes(hall.valve) == [Cause.NO_CONTROL]


async def test_the_wall_clock_set_back_lengthens_no_hold(house: House) -> None:
    """Somebody sets Home Assistant's clock back by an hour in a hold: the hold is timed by a clock
    that only runs on, and ends when it would have."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.boiler_stops()
    house.freezer.tick(-3600)
    for _ in range(21 * 6):
        house.now += 10
        await house.step()
    assert house.stands_closed(hall)


async def test_a_second_hold_needs_a_new_opening(house: House) -> None:
    """The hold is over and the valve shut. VT says "closed" once more: nothing to hold. Opened
    again in a new burn, it is held again."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert await house.vt(hall, 0) is None
    house.heating = house.flame = house.pump = True
    await house.later(30)
    await house.vt(hall, 60)
    assert await house.vt(hall, 0) is not None


async def test_a_valve_vt_was_let_close_is_not_held_before_it_opens_again(house: House) -> None:
    """VT was let close the hall's valve, as the bath called too; the radio is slow, so it still
    reads open when the bath has had enough and VT says "closed" again. It is on its way shut: only
    an opening of VT's makes it a valve to hold."""
    hall, bath = house.add_room("hall"), house.add_plain_room("bath", calls=True)
    await house.burning(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    assert await house.vt(hall, 0) is None
    bath.action = "idle"
    await house.later(30)
    assert await house.vt(hall, 0) is None
    house.valves.deaf.clear()
    assert await house.vt(hall, 60) is None
    assert await house.vt(hall, 0) is not None


# --- what VT does in a hold (the table after R41) ----------------------------------------------


async def test_a_room_that_wants_heat_again_gets_its_valve_back_at_once(house: House) -> None:
    """The room turns cold in a hold: VT opens the valve, the plugin lets go and never closes it
    after that, whatever the pump does."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    assert await house.vt(hall, 70) is None
    assert house.writer.held_valves == frozenset()
    assert house.causes(hall.valve) == [Cause.VT_OPENED]
    await house.pump_stops()
    await house.later(40 * MINUTE)
    assert house.valves.ours == []
    assert (house.valves.value(hall.valve), house.valves.value(hall.closing)) == (70, 30)
    assert house.stored() == []


async def test_sleep_opens_the_valve_and_the_plugin_leaves_it(house: House) -> None:
    """VT's sleep mode opens the valve in full in a hold: the plugin lets it, and does not close
    it later."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    hall.mode = "sleep"
    assert await house.vt(hall, 100) is None
    await house.pump_stops()
    await house.later(10 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 100


async def test_sleep_while_the_plugin_closes_leaves_the_valve_open(house: House) -> None:
    """Sleep comes as the plugin is closing the valve: VT's opening comes last and stays."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    await house.pump_stops()
    await house.later(10)
    before = house.valves.written()
    assert before == pair(hall)
    hall.mode = "sleep"
    assert await house.vt(hall, 100) is None
    await house.later(40 * MINUTE)
    assert house.valves.written() == before
    assert house.valves.value(hall.valve) == 100


@pytest.mark.parametrize("cause", ["turn_off", "repair", "startup", "something_new"])
@pytest.mark.parametrize("deaf", [False, True], ids=["valve_obeys", "valve_deaf"])
async def test_vts_own_closing_ends_the_hold_and_the_plugin_sees_to_it(
    house: House, cause: str, deaf: bool
) -> None:
    """VT closes the valve for a cause of its own: VT writes it. A valve that obeys needs nothing
    more; for one that did not hear it the plugin writes again until it is shut."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    if deaf:
        house.valves.deaf = {hall.valve, hall.closing}
    assert await house.vt(hall, 0, cause=cause) is None
    assert house.valves.vts[-2].value == 0
    await house.later(20)
    assert house.valves.ours == []
    await house.later(3 * MINUTE)
    if not deaf:
        assert house.valves.ours == []
        assert house.writer.held_valves == frozenset()
        return
    assert house.valves.written()[:2] == pair(hall)
    house.valves.deaf.clear()
    await house.later(10 * MINUTE)
    assert house.stands_closed(hall)


async def test_a_recalibration_is_left_alone_once_vt_reports_it(house: House) -> None:
    """VT recalibrates the valve: the room goes off first, so the plugin closes once; then VT runs
    the valve through its whole way, and nothing of the plugin's comes between."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    hall.mode = "off"
    await house.later(20)
    assert house.valves.written() == pair(hall)
    for value in (100, 0):
        house.valves.vt_writes(hall.valve, value)
        house.valves.vt_writes(hall.closing, 100 - value)
        await house.tell(hall, value, cause="recalibration")
        assert house.writer.held_valves == frozenset()
        await house.later(90)
    await house.later(30 * MINUTE)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


async def test_vts_report_of_the_plugins_own_answer_ends_nothing(house: House) -> None:
    """VT reports the closing the plugin took over, as written by the plugin: the hold goes on."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    await house.tell(hall, 0, written_by_plugin=True)
    await house.later(60)
    assert hall.valve in house.writer.held_valves
    assert house.valves.value(hall.valve) == OPEN


async def test_a_late_report_of_an_older_opening_ends_no_hold(house: House) -> None:
    """VT opened the valve, and its report comes only after its question to close it: old news. The
    valve stays held, and is shut once the pump stands."""
    hall = house.add_room("hall")
    await house.burning()
    assert await house.ask(hall, house.request(hall, 60)) is None
    house.valves.vt_writes(hall.valve, 60)
    house.valves.vt_writes(hall.closing, 40)
    hall.told[hall.valve] = 60
    assert await house.ask(hall, house.request(hall, 0)) is not None
    await house.tell(hall, 60)
    assert house.writer.held_valves == {hall.valve}
    await house.tell(hall, 0, written_by_plugin=True)
    house.demands(hall, 0)
    assert house.writer.held_valves == {hall.valve}
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)


@pytest.mark.parametrize("by_plugin", [False, True], ids=["by_vt", "by_another_plugin"])
@pytest.mark.parametrize("cause", ["regulation", "repair", "something_new"])
async def test_a_reported_opening_alone_lets_go_of_the_valve(
    house: House, cause: str, by_plugin: bool
) -> None:
    """VT reports an opening the plugin was not asked for, written by VT or by another plugin that
    took the question first: the plugin lets go."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.vt_writes(hall.valve, 50)
    house.valves.vt_writes(hall.closing, 50)
    await house.tell(hall, 50, cause=cause, written_by_plugin=by_plugin)
    assert house.writer.held_valves == frozenset()
    await house.pump_stops()
    await house.later(10 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 50


@pytest.mark.parametrize(
    "wrong",
    [
        {"opening_degree": NAN},
        {"opening_degree": None},
        {"opening_degree": True},
        {"opening_degree": "44"},
        {"opening_degree_entity_id": None},
        {"opening_degree_entity_id": "number.somebody_elses"},
        {"cause": None},
        {"written_by_plugin": None, "opening_degree": "x"},
    ],
)
async def test_a_report_that_cannot_be_used_changes_nothing(
    house: House, wrong: dict[str, Any]
) -> None:
    """VT's report holds what cannot be: no error, the hold goes on and the valve is shut in the
    end."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    await house.tell(hall, 0, **wrong)
    for command in (None, "closed", object()):
        await house.report(hall, command)
    await house.later(30)
    assert hall.valve in house.writer.held_valves
    await house.pump_stops()
    await house.later(10)
    assert house.stands_closed(hall)


async def test_vt_reloading_the_room_closes_at_once_and_its_first_closing_passes(
    house: House,
) -> None:
    """VT reloads the thermostat in a hold: nobody would close the valve, so the plugin does, by
    its note. VT's new thermostat closes once more, and that is never put off; the plugin may say
    "closed" again until it has read the valve shut a minute after the last writing."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.vt_reloads(hall)
    await house.later(20)
    assert house.valves.written() == pair(hall)
    assert house.causes(hall.valve) == [Cause.ROOM_GONE]
    await house.vt_starts(hall, share=0.0)
    assert await house.vt(hall, 0) is None
    await house.later(3 * MINUTE)
    assert house.valves.written() in (pair(hall), pair(hall) * 2)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_vt_reloading_a_room_that_then_wants_heat_gets_its_valve(house: House) -> None:
    """VT reloads the thermostat in a hold and the new one opens the valve: it stays open, though
    the plugin had begun to close it."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.vt_reloads(hall)
    await house.later(10)
    await house.vt_starts(hall, share=0.6)
    assert await house.vt(hall, 60) is None
    written = house.valves.written()
    await house.later(40 * MINUTE)
    assert house.valves.written() == written
    assert house.valves.value(hall.valve) == 60


async def test_after_vts_reload_a_valve_must_be_seen_open_again(house: House) -> None:
    """A thermostat reloaded with its valve open, not held: VT's first closing is never put off,
    however often VT opened the valve before."""
    hall = house.add_room("hall")
    await house.burning()
    house.vt_reloads(hall)
    await house.vt_starts(hall, share=0.0)
    assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)


# --- the closing (R38, R39) --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("domain", "closing_domain", "closing"),
    [
        ("number", None, True),
        ("number", None, False),
        ("input_number", None, True),
        ("number", "input_number", True),
    ],
)
@pytest.mark.parametrize("max_closing", [100, 90], ids=["to_0", "to_10"])
async def test_each_kind_of_valve_is_closed_by_its_own_service(
    house: House, domain: str, closing_domain: str | None, closing: bool, max_closing: int
) -> None:
    """Valves come as ``number`` or ``input_number``, with a closing entity or without, and some
    may not close fully: each gets VT's closed value by its own service, and 100 minus it."""
    hall = house.add_room(
        "hall",
        domain=domain,
        closing_domain=closing_domain,
        closing=closing,
        max_closing=max_closing,
    )
    await house.burning()
    await house.hold(hall)
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall, 100 - max_closing)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_a_deaf_valve_is_told_again_and_named_after_10_minutes(house: House) -> None:
    """The valve has no radio link: the plugin writes at once, after 1, 2, 5 and 10 minutes, then
    every half hour. After 10 minutes it is named as not closed. The link back, the next writing
    shuts it and the alarm goes."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    begun = house.valves.ours[0].at
    await house.later(9 * MINUTE)
    assert house.shown(hall.valve).stuck is False
    await house.later(90)
    held = house.shown(hall.valve)
    assert (held.state, held.stuck, held.room_id) == ("closing", True, hall.entity)
    await house.later(62 * MINUTE)
    at = [round(w.at - begun) for w in house.valves.ours if w.entity == hall.valve]
    expected = [0, 60, 120, 300, 600, 1800, 3600]
    assert at[: len(expected)] == [pytest.approx(moment, abs=20) for moment in expected]
    assert len(at) <= len(expected) + 1
    assert {(w.entity, w.value) for w in house.valves.ours} == set(pair(hall))
    house.valves.deaf.clear()
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.shown.valves == ()
    assert house.stored() == []


async def test_a_service_that_refuses_is_tried_again_and_logged_once(
    house: House, caplog: pytest.LogCaptureFixture
) -> None:
    """Writing the valve fails with an error: the plugin goes on trying, says it once in the log,
    and the valve is named as not closed like a deaf one."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.refusing = {hall.valve, hall.closing}
    caplog.clear()
    await house.pump_stops()
    await house.later(6 * MINUTE)
    assert len(house.valves.written(hall.valve)) >= 4
    assert len(warnings_of(caplog, hall.valve)) == 1
    await house.later(5 * MINUTE)
    assert house.shown(hall.valve).stuck is True
    house.valves.refusing.clear()
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_no_such_service_is_no_crash(house: House) -> None:
    """The valve's integration is gone with its service: nothing fails, the note stays, and once it
    is back the valve is closed."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.hass.services.async_remove("number", "set_value")
    await house.pump_stops()
    await house.later(11 * MINUTE)
    assert house.shown(hall.valve).stuck is True
    house.hass.services.async_register("number", "set_value", house.valves._set_value)
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)


@pytest.mark.parametrize("minutes", [5, 60])
async def test_a_valve_gone_from_the_radio_is_closed_when_it_is_back(
    house: House, minutes: float
) -> None:
    """The valve is unavailable for 5 minutes or an hour just as it should close: its note waits,
    and it is shut soon after it is back."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    for entity in hall.valves[0]:
        house.valves.reads(entity, "unavailable")
    await house.pump_stops()
    await house.later(minutes * MINUTE)
    assert hall.valve in house.writer.held_valves
    assert len(house.stored()) == 1
    house.valves.reads(hall.valve, OPEN)
    house.valves.reads(hall.closing, 100 - OPEN)
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


@pytest.mark.parametrize("reads", [34, 20, "unknown", "half", NAN])
async def test_a_valve_that_reads_neither_shut_nor_opened_is_told_again(
    house: House, reads: Any
) -> None:
    """Noted at 35, the valve reads a little lower, halfway, or nothing of use: that is not shut;
    the plugin writes again and names it after 10 minutes."""
    hall = house.add_room("hall")
    await house.burning(opening=35)
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    house.valves.reads(hall.valve, reads)
    await house.later(11 * MINUTE)
    assert len(house.valves.written(hall.valve)) >= 4
    assert house.shown(hall.valve).stuck is True
    assert len(house.stored()) == 1


async def test_a_valve_somebody_opened_wider_is_left_alone(house: House) -> None:
    """Noted at 35, the valve reads 60 as the plugin closes it: somebody opened it. The plugin lets
    go and writes nothing more there."""
    hall = house.add_room("hall")
    await house.burning(opening=35)
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    house.valves.deaf.clear()
    house.valves.reads(hall.valve, 60)
    house.valves.reads(hall.closing, 40)
    await house.later(20)
    written = house.valves.written()
    await house.later(40 * MINUTE)
    assert house.valves.written() == written
    assert house.valves.value(hall.valve) == 60
    assert house.writer.held_valves == frozenset()


@pytest.mark.parametrize(
    ("step", "reads", "shut"),
    [(1, 2, True), (1, 3, False), (5, 5, True), (5, 6, False), (10, 10, True), (10, 11, False)],
)
async def test_a_valve_is_shut_within_its_step_or_2_points(
    house: House, step: int, reads: float, shut: bool
) -> None:
    """A valve that rounds to its own step stops a little above 0: within that, or 2 points, it is
    shut and the plugin is done; above it the plugin goes on telling it."""
    hall = house.add_room("hall", attributes={"step": step})
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve}
    await house.pump_stops()
    house.valves.reads(hall.valve, reads)
    await house.later(SETTLED_S)
    assert (house.writer.held_valves == frozenset()) is shut


async def test_the_closing_entity_left_behind_is_told_again(house: House) -> None:
    """The opening entity closed and the closing one did not hear it: a head that idles by the
    second would stay open, so the note stays until both agree."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.closing}
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert hall.valve in house.writer.held_valves
    house.valves.deaf.clear()
    await house.later(10 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_a_valve_that_exists_no_more_is_forgotten(
    house: House, caplog: pytest.LogCaptureFixture
) -> None:
    """The user replaces the head while its closing waits: Home Assistant knows neither the
    entity nor its registration; after 10 minutes the note goes, with a line in the log."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    for entity in hall.valves[0]:
        house.hass.states.async_remove(entity)
    await house.later(8 * MINUTE)
    assert hall.valve in house.writer.held_valves
    caplog.clear()
    with caplog.at_level(logging.INFO):
        await house.later(4 * MINUTE)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []
    assert any(
        hall.valve in record.getMessage() and "vtherm_smart_boiler" in record.name
        for record in caplog.records
        if record.levelno >= logging.INFO
    )


async def test_a_valve_still_registered_is_not_forgotten(house: House) -> None:
    """The head's integration does not load, so its valve has no state, but it is registered: the
    note waits for it."""
    registered = er.async_get(house.hass).async_get_or_create(
        "number", "radio", "hall", suggested_object_id="hall_valve_opening"
    )
    hall = house.add_room("hall")
    assert registered.entity_id == hall.valve
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    house.hass.states.async_remove(hall.valve)
    await house.later(20 * MINUTE)
    assert hall.valve in house.writer.held_valves
    house.valves.deaf.clear()
    house.valves.add(hall.valve, OPEN)
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)


async def test_a_valve_not_read_closed_is_not_held_again(house: House) -> None:
    """The valve did not obey, and VT closes it in a new burn: the old closing is still to be done,
    so the valve is not held anew."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    house.heating = house.flame = house.pump = True
    await house.later(60)
    assert await house.vt(hall, 0) is None
    assert house.begun(hall.valve) == 1
    assert hall.valve in house.writer.held_valves
    house.valves.deaf.clear()
    await house.later(10 * MINUTE)
    assert house.stands_closed(hall)


# --- one at a time (R38a) ----------------------------------------------------------------------


async def closing_slowly(house: House, seconds: float) -> Room:
    """The plugin's writing to the opening entity is under way, and takes ``seconds``."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.slow = {hall.valve: seconds}
    house.boiler_stops(pump=False)
    await house.until(lambda: bool(house.valves.ours), 90)
    return hall


@pytest.mark.parametrize("seconds", [1.0, 7.0])
async def test_vt_opens_while_the_plugin_is_writing_and_vt_comes_last(
    house: House, seconds: float
) -> None:
    """The room wants heat just as the plugin's closing is on its way by radio: VT waits for it,
    writes after it, and the closing entity gets nothing more of the plugin's."""
    hall = await closing_slowly(house, seconds)
    opening = house.start(house.moves(hall, 60))
    await settle()
    assert not opening.done()
    await house.until(opening.done, 9, step=0.5)
    assert opening.result() == [None]
    house.demands(hall, 60)
    assert (house.valves.value(hall.valve), house.valves.value(hall.closing)) == (60, 40)
    assert house.valves.written() == [(hall.valve, 0)]
    await house.later(40 * MINUTE)
    assert house.valves.written() == [(hall.valve, 0)]
    assert house.valves.value(hall.valve) == 60
    assert house.writer.held_valves == frozenset()
    assert house.writer.shown.shut_by_us == ()


async def test_vt_opens_while_the_closing_entity_is_being_written(house: House) -> None:
    """The same between the plugin's two writings: the second is on its way as VT opens. VT waits,
    and both entities stand where VT wrote them."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.slow = {hall.closing: 3.0}
    house.boiler_stops(pump=False)
    await house.until(lambda: len(house.valves.ours) == 2, 90)
    opening = house.start(house.moves(hall, 60))
    await house.until(opening.done, 9, step=0.5)
    house.demands(hall, 60)
    await house.later(5 * MINUTE)
    assert house.valves.written() == pair(hall)
    assert (house.valves.value(hall.valve), house.valves.value(hall.closing)) == (60, 40)


async def test_a_writing_of_9_seconds_that_shuts_an_opened_valve_is_told(house: House) -> None:
    """The plugin's closing takes 9 seconds and VT cannot wait that long: VT opens the valve at 8,
    and the late closing shuts it a second later. The plugin writes nothing more, but names the
    valve, so that the room is not cold in silence; once the valve is open again that ends."""
    hall = await closing_slowly(house, 9.0)
    opening = house.start(house.moves(hall, 60))
    waited = await house.until(opening.done, 9.5, step=0.5)
    assert waited >= 7
    assert opening.result() == [None]
    house.demands(hall, 60)
    await house.later(4, 1)
    assert house.valves.value(hall.valve) == 0
    await house.later(90)
    assert house.writer.shown.shut_by_us == ((hall.entity, hall.valve),)
    assert house.valves.written() == [(hall.valve, 0)]
    await house.later(20 * MINUTE)
    assert house.valves.written() == [(hall.valve, 0)]
    assert house.writer.shown.shut_by_us == ((hall.entity, hall.valve),)
    await house.vt(hall, 70)
    await house.later(90)
    assert house.writer.shown.shut_by_us == ()
    assert house.valves.value(hall.valve) == 70


async def test_a_valve_shut_late_that_vt_then_closes_is_no_longer_told(house: House) -> None:
    """As above, and the room gets warm before VT opens the valve again: VT closes it, and nothing
    is wrong any more."""
    hall = await closing_slowly(house, 9.0)
    opening = house.start(house.moves(hall, 60))
    await house.until(opening.done, 9.5, step=0.5)
    house.demands(hall, 60)
    await house.later(2 * MINUTE)
    assert house.writer.shown.shut_by_us != ()
    await house.vt(hall, 0)
    await house.later(90)
    assert house.writer.shown.shut_by_us == ()


async def test_a_late_writing_that_did_no_harm_is_not_told(house: House) -> None:
    """The plugin's writing takes 9 seconds and never reaches the valve: it stands as VT opened it,
    and there is nothing to tell."""
    hall = await closing_slowly(house, 9.0)
    house.valves.deaf = {hall.valve}
    opening = house.start(house.moves(hall, 60))
    await house.until(opening.done, 9.5, step=0.5)
    house.demands(hall, 60)
    house.valves.reads(hall.valve, 60)
    await house.later(3 * MINUTE)
    assert house.valves.value(hall.valve) == 60
    assert house.writer.shown.shut_by_us == ()


async def test_vt_closes_while_the_plugin_is_writing(house: House) -> None:
    """VT says "closed" as the plugin's own closing is on its way: both write the same, VT waits
    its turn, and the note stays until the valve has been read shut."""
    hall = await closing_slowly(house, 3.0)
    closing = house.start(house.moves(hall, 0))
    await settle()
    assert not closing.done()
    await house.until(closing.done, 9, step=0.5)
    assert closing.result() == [None]
    assert hall.valve in house.writer.held_valves
    await house.later(SETTLED_S + 20)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_vt_opens_just_before_the_plugin_would_close(house: House) -> None:
    """The pump has stood for nearly a minute as VT opens the valve: the plugin's closing never
    goes out."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.boiler_stops(pump=False)
    await house.later(50)
    await house.vt(hall, 60)
    await house.later(30 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60


@pytest.mark.parametrize("seconds", [7.0, 12.0])
async def test_a_slow_valve_never_makes_vt_wait_too_long(house: House, seconds: float) -> None:
    """Whatever the radio does, VT has its answer within 8 seconds, before its own 10 are over."""
    hall = await closing_slowly(house, seconds)
    asking = house.start(house.ask(hall, house.request(hall, 60)))
    waited = await house.until(asking.done, 9, step=0.5)
    assert waited <= 8.5
    assert asking.result() is None


async def test_an_opening_cancelled_by_vt_still_drops_the_note(house: House) -> None:
    """VT gives up waiting and opens the valve itself: the plugin must not go on closing it."""
    hall = await closing_slowly(house, 3.0)
    asking = house.start(house.ask(hall, house.request(hall, 60)))
    await house.later(1, 1)
    asking.cancel()
    await house.later(3, 1)
    house.valves.vt_writes(hall.valve, 60)
    house.valves.vt_writes(hall.closing, 40)
    hall.told[hall.valve] = 60
    await house.tell(hall, 60)
    house.demands(hall, 60)
    assert house.writer.held_valves == frozenset()
    await house.later(40 * MINUTE)
    assert house.valves.written() == [(hall.valve, 0)]
    assert house.valves.value(hall.valve) == 60


async def test_a_closing_given_up_that_still_arrives_after_vts_opening_is_told(
    house: House,
) -> None:
    """The plugin gives up waiting for its writing after 8 seconds, but the radio still has it. VT
    opens the valve at 10, and the old closing shuts it at 12: the room would stay cold with VT
    thinking it heats, so the plugin names the valve, as where VT had asked at 7."""
    hall = await closing_slowly(house, 12.0)
    await house.later(10, 1)
    assert await house.vt(hall, 60) is None
    assert house.valves.value(hall.valve) == 60
    await house.later(3 * MINUTE, 1)
    assert house.valves.value(hall.valve) == 0
    assert house.valves.written() == pair(hall)
    assert house.writer.shown.shut_by_us == ((hall.entity, hall.valve),)


async def test_a_newer_closing_rules_over_an_opening_still_waiting(house: House) -> None:
    """VT wants the valve open and waits for the plugin's writing, and a second later wants it shut
    after all. Answered "write it", the older question's value would land last and leave the valve
    open for good: it is answered "written", and VT's newer one is VT's to write."""
    hall = await closing_slowly(house, 4.0)
    older = house.start(house.ask(hall, house.request(hall, 60)))
    await house.later(1, 1)
    newer = house.start(house.ask(hall, house.request(hall, 0)))
    await house.later(6, 0.5)
    assert newer.result() is None
    assert older.result().handled is True
    for entity, value in pair(hall):
        house.valves.vt_writes(entity, value)
    hall.told[hall.valve] = 0
    await house.later(12 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_an_opening_rules_over_a_closing_whose_note_is_being_stored(
    house: House, disk: Disk
) -> None:
    """VT wants the valve shut, the disk takes its time over the note, and a second later the room
    wants heat: VT opens the valve, and neither VT's older closing nor the plugin shuts it."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 1.8
    older = house.start(house.ask(hall, house.request(hall, 0)))
    await house.later(1, 1)
    newer = house.start(house.ask(hall, house.request(hall, 60)))
    await settle()
    assert newer.result() is None
    for entity, value in ((hall.valve, 60), (hall.closing, 40)):
        house.valves.vt_writes(entity, value)
    hall.told[hall.valve] = 60
    house.demands(hall, 60)
    await house.later(3, 0.5)
    assert older.result().handled is True
    disk.delay = 0.0
    house.boiler_stops(pump=False)
    await house.later(12 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_a_note_never_stored_after_vt_was_told_held_is_closed_by_the_plugin(
    house: House, disk: Disk
) -> None:
    """VT asks to close twice within the 2 seconds the note gets, and the disk hangs: the second
    question was told "held", so VT writes neither. The plugin closes the valve itself."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 30.0
    older = house.start(house.ask(hall, house.request(hall, 0)))
    await house.later(1, 1)
    newer = house.start(house.ask(hall, house.request(hall, 0, percent_open=6)))
    await house.later(4, 0.5)
    answers = [older.result(), newer.result()]
    if answers[-1] is None:  # VT writes its newest value
        for entity, value in pair(hall):
            house.valves.vt_writes(entity, value)
    hall.told[hall.valve] = 0
    house.demands(hall, 0)
    await house.later(40)
    assert house.stands_closed(hall)
    assert house.writer.held_rooms == frozenset() or house.shown(hall.valve).state == "closing"
    disk.delay = 0.0
    await house.later(12 * MINUTE)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


# --- after a crash (the table's last rows) -----------------------------------------------------


async def crashed(house: House, *, opening: float = OPEN, **room: Any) -> Room:
    """A valve was held as Home Assistant fell: open, its note on the disk, a new run begun, VT not
    up yet."""
    hall = house.add_room("hall", **room)
    await house.burning(opening=opening)
    await house.hold(hall)
    await house.crash()
    house.boiler_stops(pump=False)
    assert house.valves.ours == []
    return hall


async def test_a_note_of_an_earlier_run_is_shown_and_holds_no_room(house: House) -> None:
    """After a crash the valve is known as left by the earlier run; nobody has judged it yet, so
    its room counts as any other: if it is cold it may call."""
    hall = await crashed(house)
    assert house.writer.held_valves == {hall.valve}
    assert house.writer.held_rooms == frozenset()
    assert house.shown(hall.valve).state == "left"


async def test_after_a_crash_vts_first_closing_shuts_the_valve(house: House) -> None:
    """VT is up after the plugin and closes the valve as its first act: it is let, and once the
    valve reads shut the note goes, the plugin writing nothing."""
    hall = await crashed(house)
    await house.vt_starts(hall, share=None)
    assert await house.vt(hall, 0) is None
    await house.later(SETTLED_S + 20)
    assert house.stands_closed(hall)
    assert house.valves.ours == []
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_after_a_crash_vts_first_closing_not_heard_is_written_again(house: House) -> None:
    """The same with a valve that did not hear VT: the note stays, and the plugin closes it."""
    hall = await crashed(house)
    await house.vt_starts(hall, share=None)
    house.valves.deaf = {hall.valve, hall.closing}
    assert await house.vt(hall, 0) is None
    house.valves.deaf.clear()
    await house.later(6 * MINUTE)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


async def test_after_a_crash_a_room_that_wants_heat_keeps_its_valve(house: House) -> None:
    """VT opens the valve as its first act after the crash: the note goes, and the plugin never
    shuts the valve on a cold room."""
    hall = await crashed(house)
    await house.vt_starts(hall, share=None)
    assert await house.vt(hall, 60) is None
    await house.later(40 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60
    assert house.stored() == []


@pytest.mark.parametrize(
    ("share", "thresholds", "shut"),
    [
        pytest.param(0.0, (0, 0), True, id="nothing_wanted_no_threshold"),
        pytest.param(0.09, (10, 0), True, id="under_the_threshold"),
        pytest.param(0.10, (10, 0), False, id="at_the_threshold"),
        pytest.param(0.11, (10, 0), False, id="above_the_threshold"),
        pytest.param(0.11, (10, 15), True, id="the_larger_one_counts"),
        pytest.param(0.05, (None, None), False, id="thresholds_missing"),
        pytest.param(0.05, ("ten", NAN), False, id="thresholds_unusable"),
    ],
)
async def test_vt_had_written_before_the_plugin_was_up_and_its_share_says_what_it_wants(
    house: House, share: float, thresholds: tuple[Any, Any], shut: bool
) -> None:
    """After a crash VT had written its first value before the plugin could hear it: what VT's power
    hook tells of the room says whether it wants the valve shut. It does: the plugin closes it. It
    does not: the plugin lets go and the room keeps its heat."""
    hall = await crashed(house)
    house.zones.configure(
        "hall", opening_threshold_degree=thresholds[0], auto_regulation_dtemp=thresholds[1]
    )
    await house.vt_starts(hall, share=share)
    await house.later(30)
    if shut:
        assert house.valves.written() == pair(hall)
        assert house.stands_closed(hall)
        return
    assert house.writer.held_valves == frozenset()
    await house.later(40 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN


@pytest.mark.parametrize("value", [0, OPEN, 60], ids=["shut", "as_it_stood", "wider"])
async def test_only_the_plugin_fell_and_vts_last_word_counts(house: House, value: float) -> None:
    """Only the plugin fell in a hold, and VT moved the valve before the plugin was up again, which
    is the last it says of it: an opening stays, also one to where the valve stood all along; a
    closing the valve did not hear is done by the plugin."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    storage = copy.deepcopy(house.storage)
    house.valves.dead = True
    await house.writer.async_stop()
    house.valves.dead = False
    house.storage.update(storage)
    house.valves.deaf = {hall.valve, hall.closing} if value == 0 else set()
    assert await house.vt(hall, value) is None
    house.valves.deaf = set()
    await house.starts()
    house.boiler_stops(pump=False)
    await house.later(20 * MINUTE)
    assert house.valves.value(hall.valve) == value
    assert house.valves.ours == [] or value == 0
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


@pytest.mark.parametrize(("cycle_min", "minutes"), [(5, 6), (15, 16)])
async def test_a_share_never_told_waits_a_cycle_and_then_the_valve_is_shut(
    house: House, cycle_min: int, minutes: float
) -> None:
    """After the crash VT tells no share: it does so at each cycle's start, so the plugin waits
    five minutes, or a whole cycle and a minute where that is longer, and then closes the valve."""
    hall = await crashed(house)
    house.zones.configure("hall", cycle_min=cycle_min)
    await house.vt_starts(hall, share=None)
    await house.later(minutes * MINUTE - 40)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN
    await house.later(70)
    assert house.stands_closed(hall)


async def test_a_share_told_late_in_a_long_cycle_saves_the_room(house: House) -> None:
    """With a cycle of 15 minutes VT tells the room's 60 % only at the twelfth: the valve was not
    shut before that."""
    hall = await crashed(house)
    house.zones.configure("hall", cycle_min=15)
    await house.vt_starts(hall, share=None)
    await house.later(12 * MINUTE)
    hall.share = 0.6
    await house.later(30 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN
    assert house.writer.held_valves == frozenset()


@pytest.mark.parametrize("reads", [0, 1, 2, 70])
async def test_a_note_whose_valve_is_shut_or_opened_wider_goes(house: House, reads: float) -> None:
    """By the time the plugin is up again the valve reads shut, or wider than it stood: there is
    nothing left to do for it."""
    hall = await crashed(house)
    house.valves.reads(hall.valve, reads)
    house.valves.reads(hall.closing, 100 - reads)
    await house.vt_starts(hall, share=0.0)
    await house.later(SETTLED_S)
    assert house.valves.ours == []
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_a_note_whose_valve_reads_a_little_lower_is_still_worked_off(house: House) -> None:
    """A head that settled 4 points lower over the restart is still open: it is closed."""
    hall = await crashed(house)
    house.valves.reads(hall.valve, OPEN - 4)
    await house.vt_starts(hall, share=0.0)
    await house.later(30)
    assert house.valves.written() == pair(hall)


async def test_a_valve_not_there_yet_after_the_crash_is_closed_once_it_is(house: House) -> None:
    """The radio's integration starts last: the note waits for the valve, then closes it."""
    hall = await crashed(house)
    house.valves.reads(hall.valve, "unavailable")
    house.valves.reads(hall.closing, "unavailable")
    await house.vt_starts(hall, share=0.0)
    await house.later(3 * MINUTE)
    house.valves.reads(hall.valve, OPEN)
    house.valves.reads(hall.closing, 100 - OPEN)
    await house.later(33 * MINUTE)
    assert house.stands_closed(hall)
    assert house.stored() == []


async def test_a_note_left_is_worked_off_with_the_option_off_by_now(house: House) -> None:
    """The user switched the option off, or went back to VT 13, after the crash: nothing new is
    held, but the valve left open is still shut."""
    hall = await crashed(house)
    house.house["on"] = False
    await house.vt_starts(hall, share=0.0)
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)
    assert house.stored() == []


async def test_a_note_left_is_worked_off_without_control(house: House) -> None:
    """After the crash the entry has no control any more: the valve left open is shut all the
    same."""
    hall = await crashed(house)
    house.coordinator.control = None
    house.control = None
    house.tells = False
    await house.vt_starts(hall, share=0.0)
    await house.later(SETTLED_S + 60)
    assert house.stands_closed(hall)
    assert house.stored() == []


async def test_a_note_of_a_room_vt_no_longer_has_closes_its_valve(house: House) -> None:
    """The room was removed from VT while the plugin was down: nobody else closes its valve, so the
    plugin does, by the note."""
    hall = await crashed(house)
    await house.later(20 * MINUTE)
    assert house.stands_closed(hall)


def _without(name: str) -> Callable[[dict[str, Any]], list[Any]]:
    return lambda note: [{key: value for key, value in note.items() if key != name}]


BROKEN_NOTES = [
    pytest.param(lambda note: ["note"], id="a_text"),
    pytest.param(lambda note: [None, 7, []], id="no_notes"),
    pytest.param(_without("valve"), id="no_valve"),
    pytest.param(_without("closed"), id="no_closed_value"),
    pytest.param(lambda note: [note | {"closed": "0"}], id="closed_a_text"),
    pytest.param(lambda note: [note | {"closed": True}], id="closed_a_bool"),
    pytest.param(lambda note: [note | {"closed": 90}], id="closed_above_where_it_stood"),
    pytest.param(lambda note: [note | {"closed": -1}], id="closed_below_0"),
    pytest.param(lambda note: [note | {"valve": "hall"}], id="valve_no_entity"),
    pytest.param(
        lambda note: [note | {"closing_entity": note["valve"]}], id="valve_its_own_closing"
    ),
]


@pytest.mark.parametrize("broken", BROKEN_NOTES)
async def test_a_broken_note_writes_no_valve(
    house: House, broken: Callable[[dict[str, Any]], list[Any]]
) -> None:
    """The store was damaged: a note that cannot be used is left out. Nothing is written by a
    guess, nothing fails, and a new hold works."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.edit_stored(broken)
    await house.crash()
    house.boiler_stops(pump=False)
    await house.vt_starts(hall, share=0.0)
    await house.later(3 * MINUTE)
    assert house.valves.ours == []
    assert house.writer.held_valves == frozenset()
    house.heating = house.flame = house.pump = True
    await house.vt(hall, 60)
    await house.later(30)
    assert await house.vt(hall, 0) is not None


async def test_a_note_twice_closes_the_valve_once(house: House) -> None:
    """The same valve stands twice in the store: one closing."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.edit_stored(lambda note: [note, dict(note)])
    await house.crash()
    house.boiler_stops(pump=False)
    await house.vt_starts(hall, share=0.0)
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)


@pytest.mark.parametrize("envelope", ["nonsense", {"version": 99, "data": {}}, {"data": 5}])
async def test_a_store_that_cannot_be_read_is_no_note_and_no_crash(
    house: House, envelope: Any
) -> None:
    """The file is no longer what the plugin wrote: it begins with no note, and can hold again."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    for key in list(house.storage):
        if STORE_WORD in key:
            house.storage[key] = (
                {"version": 1, "minor_version": 1, "key": key, "data": envelope}
                if isinstance(envelope, str)
                else {"version": 1, "minor_version": 1, "key": key} | envelope
            )
    await house.crash()
    assert house.writer.held_valves == frozenset()
    await house.vt_starts(hall, share=0.0)
    await house.later(60)
    assert house.valves.ours == []


async def test_a_crash_in_the_middle_of_a_closing_is_finished_after_it(house: House) -> None:
    """The plugin fell between its first writing and the reading back, the valve not shut: the
    next run writes again."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.deaf = {hall.valve, hall.closing}
    await house.pump_stops()
    assert house.valves.written() == pair(hall)
    await house.crash(home_assistant=False)
    house.valves.deaf.clear()
    hall.share = 0.0
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


# --- the plugin's own end ----------------------------------------------------------------------


async def test_the_writers_stop_closes_what_is_held_and_then_it_is_silent(house: House) -> None:
    """The plugin is unloaded in a hold: the valve is closed, its note kept for the next start to
    read it back; after that VT alone writes."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    await done(house.start(house.writer.async_stop()))
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)
    assert [note["valve"] for note in house.stored()] == [hall.valve]
    assert await house.vt(hall, 60) is None
    await house.later(30)
    assert await house.vt(hall, 0) is None
    await house.later(40 * MINUTE)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


async def test_a_slow_valve_delays_the_stop_by_5_seconds_at_most(house: House) -> None:
    """Two valves of the house do not answer as the plugin stops: both are told side by side, and
    the stop waits 5 seconds for them, no more."""
    house.house["guard_stop"] = 25.0
    rooms = [house.add_room("hall"), house.add_room("bath")]
    await house.burning(opening=10)
    for room in rooms:
        await house.hold(room)
        house.valves.slow[room.valve] = 30.0
    stopping = house.start(house.writer.async_stop())
    waited = await house.until(stopping.done, 8, step=0.5)
    assert 4 <= waited <= 5.5
    assert {room.valve for room in rooms} <= {entity for entity, _ in house.valves.written()}
    assert {note["valve"] for note in house.stored()} == {room.valve for room in rooms}


async def test_stopped_twice_or_with_nothing_held_it_writes_nothing(house: House) -> None:
    """An entry unloaded as Home Assistant stops, or with no valve held: no second writing, no
    error."""
    hall = house.add_room("hall")
    await house.burning()
    await done(house.start(house.writer.async_stop()))
    await done(house.start(house.writer.async_stop()))
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN


async def test_a_disk_full_at_the_stop_does_not_hold_it_up(house: House, disk: Disk) -> None:
    """The disk fills up in a hold: the valve is closed at the stop all the same."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    disk.full = True
    await done(house.start(house.writer.async_stop()))
    assert house.stands_closed(hall)


# --- two installations -------------------------------------------------------------------------


@pytest.fixture
async def second(
    house: House, hass: HomeAssistant, freezer: Any, zones: FakeZones
) -> AsyncIterator[House]:
    """A second entry of the plugin's, asked after the first, for the same rooms."""
    other = await build(hass, freezer, zones, house.valves, house.storage, title="Second")
    other.rooms = house.rooms
    other.writer._clock = lambda: house.now
    house.valves.now = lambda: house.now
    yield other
    await tear_down(other)


async def test_of_two_installations_one_holds_the_valve(house: House, second: House) -> None:
    """Two boilers set up in the plugin, both may hold: one of them does, and the valve is closed
    once."""
    hall = house.add_room("hall")
    await second.step()
    await house.burning()
    await second.step()
    answer = await house.vt(hall, 0)
    assert answer is not None
    held = [h for h in (house, second) if h.writer.held_valves]
    assert len(held) == 1
    for one in (house, second):
        one.boiler_stops(pump=False)
    for _ in range(18):
        await house.later(10)
        await second.step()
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


async def test_an_opening_reaches_both_installations(house: House, second: House) -> None:
    """The second one holds the valve, the first does not control: VT's opening is told to both,
    so the one that holds lets go."""
    hall = house.add_room("hall")
    house.house["on"] = False
    await second.step()
    await house.burning()
    await second.step()
    assert await house.vt(hall, 0) is not None
    assert second.writer.held_valves == {hall.valve}
    assert await house.vt(hall, 60) is None
    assert second.writer.held_valves == frozenset()
    for one in (house, second):
        one.boiler_stops(pump=False)
    for _ in range(18):
        await house.later(10)
        await second.step()
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60


# --- what is shown -----------------------------------------------------------------------------


async def test_what_is_shown_through_a_hold_and_its_closing(house: House) -> None:
    """The sensor's side of a hold: held since a moment, then closing with the cause, then nothing;
    the room counts as held until the valve is shut, and the journal gets one start and one end."""
    hall = house.add_room("hall")
    await house.burning()
    assert house.writer.shown.valves == ()
    house.freezer.tick(7200)  # the wall's clock, which "since" is told by, is another one
    await house.hold(hall)
    held = house.shown(hall.valve)
    assert (held.room_id, held.state, held.cause, held.stuck) == (hall.entity, "held", None, False)
    assert held.since == pytest.approx(dt_util.utcnow().timestamp(), abs=5)
    assert house.events[0].at == pytest.approx(held.since, abs=5)
    await house.pump_stops()
    await house.later(10)
    closing = house.shown(hall.valve)
    assert (closing.state, closing.cause) == ("closing", Cause.PUMP_STOPPED)
    assert house.writer.held_rooms == {hall.entity}
    await house.later(SETTLED_S)
    assert house.writer.shown.valves == ()
    assert [(e.room_id, e.valve, e.begun, e.cause) for e in house.events] == [
        (hall.entity, hall.valve, True, None),
        (hall.entity, hall.valve, False, Cause.PUMP_STOPPED),
    ]


async def test_the_valves_are_shown_in_order(house: House) -> None:
    """Three valves held are listed by their entity, whichever came first."""
    house.house["guard_stop"] = 25.0
    rooms = [house.add_room(name) for name in ("study", "attic", "hall")]
    await house.burning(*rooms, opening=8)
    for room in rooms:
        await house.hold(room)
    shown = [held.valve for held in house.writer.shown.valves]
    assert shown == sorted(room.valve for room in rooms)
    assert house.writer.held_rooms == {room.entity for room in rooms}


# --- a long time with everything happening -----------------------------------------------------


class Life:
    """A house with four rooms for hours, chance deciding what happens next. What must hold is
    looked at with each writing of the plugin's and after each event."""

    def __init__(self, house: House, seed: int) -> None:
        self.house, self.chance = house, random.Random(seed)
        self.rooms = [house.add_room(name) for name in ("hall", "bath", "study")]
        self.rooms.append(house.add_room("loft", max_closing=90))
        self.by_entity = {
            entity: (room, entity == opening)
            for room in self.rooms
            for opening, closing in room.valves
            for entity in (opening, closing)
        }
        self.held = 0
        house.valves.look = self.look

    def look(self, entity: str, value: float) -> None:
        """Every writing of the plugin's is the closing of a valve it has a note of, never wider
        than the valve stands."""
        wrong = self.house.valves.wrong
        room, opening = self.by_entity[entity]
        if room.valve not in self.house.writer.held_valves:
            wrong.append(f"{entity} written without a note")
        if value != (room.shut_at if opening else 100 - room.shut_at):
            wrong.append(f"{entity} written {value}, no closing")
        stands = self.house.valves.value(entity)
        if value > stands if opening else value < stands:
            wrong.append(f"{entity} opened from {stands} to {value}")

    async def turn(self) -> None:
        house, chance = self.house, self.chance
        room = chance.choice(self.rooms)
        what = chance.randrange(20)
        if what < 2:  # the house gets warm: every open room closes, one after the other
            for warm in self.rooms:
                if warm.told.get(warm.valve, 0) > warm.shut_at:
                    answer = await house.vt(warm, warm.shut_at)
                    self.held += answer is not None
                    await house.later(10)
        elif what < 12:
            # An open room mostly closes, a shut one opens as often as it says "closed" again: so
            # the last open room closes often enough, which is when a valve is held.
            stands_open = room.told.get(room.valve, 0) > room.shut_at
            if chance.random() < (0.9 if stands_open else 0.5):
                answer = await house.vt(room, room.shut_at)
                self.held += answer is not None
            else:
                await house.vt(room, float(chance.randrange(15, 101)))
        elif what == 12:
            house.boiler_stops(pump=chance.random() < 0.7)
        elif what < 16:
            house.heating = house.flame = house.pump = True
            house.house = {}
        elif what == 16:
            house.pump = chance.choice([True, False, None])
        elif what == 17:
            name = chance.choice(["fault", "stopped", "cutoff", "hot_water", "others_ask"])
            house.house = {} if house.house else {name: True}
        elif what == 18:
            house.house = {"guard_stop": 25.0} if not house.house else {}
        else:
            await house.crash(home_assistant=False)
        await house.later(chance.choice([10, 20, 60, 120]))
        assert house.valves.wrong == []
        self.stands()

    def stands(self) -> None:
        """A room VT opened is open as VT left it; one VT closed is shut, or the plugin has it."""
        for room in self.rooms:
            told = room.told.get(room.valve)
            if told is None:
                continue
            reads = self.house.valves.value(room.valve)
            if told > room.shut_at:
                assert reads == told, f"{room.key} is shut though VT opened it"
            elif room.valve not in self.house.writer.held_valves:
                assert reads == room.shut_at, f"{room.key} is open and nobody closes it"


@pytest.mark.parametrize("seed", [2, 3, 4])
async def test_over_hours_no_valve_is_opened_forgotten_or_shut_on_a_room(
    house: House, seed: int
) -> None:
    """An hour and more of a house where rooms call and stop, the boiler burns and rests, hot
    water runs, the limit comes and goes and the plugin falls and starts again: the plugin only
    ever writes the closing of a valve it has a note of; no valve VT opened is shut, and none is
    left open for nobody. At the end, with the pump standing, every valve stands where VT wants
    it."""
    life = Life(house, seed)
    await house.burning()
    for _ in range(32):
        await life.turn()
    assert life.held > 0  # it did hold
    house.house = {}
    house.boiler_stops(pump=False)
    await house.later(45 * MINUTE)
    for room in life.rooms:
        if room.told.get(room.valve) is not None:
            assert house.valves.value(room.valve) == room.told[room.valve]
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_two_rooms_in_turn_over_a_burn_never_both_shut_while_the_pump_runs(
    house: House,
) -> None:
    """What the option is for: two rooms close one after the other near the end of a burn, and the
    pump runs on for 5 minutes. At no step stands it against shut valves; a minute after it stopped
    all are shut."""
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    await house.vt(hall, 0)
    await house.later(60)
    await house.vt(bath, 0)
    house.boiler_stops()
    for _ in range(30):
        await house.later(10)
        assert max(house.valves.value(hall.valve), house.valves.value(bath.valve)) >= OPEN
    house.pump = False
    await house.later(80)
    assert house.stands_closed(hall)
    assert house.stands_closed(bath)


# --- the entry as Home Assistant runs it -------------------------------------------------------


@pytest.fixture
async def plugin(
    hass: HomeAssistant, freezer: Any, zones: FakeZones, hass_storage: dict[str, Any]
) -> AsyncIterator[House]:
    """The plugin's entry set up in Home Assistant, a hall with one valve, held open."""
    house = await running(hass, freezer, zones, Valves(hass), hass_storage)
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    yield house
    await house.valves.falls_silent()
    assert house.valves.wrong == []


def entry_of(house: House) -> Any:
    return house.coordinator.config_entry


def left_issues(house: House) -> list[ir.IssueEntry]:
    """The notices that name a held valve left as it was."""
    return [
        issue
        for issue in ir.async_get(house.hass).issues.values()
        if issue.translation_key == "held_valve_left" and issue.active
    ]


def name_of(house: House, room: Room) -> str:
    """The valve's name as Home Assistant shows it, which is no entity ID."""
    state = house.hass.states.get(room.valve)
    assert state is not None
    assert state.name != room.valve
    return state.name


async def unload(house: House) -> None:
    config_entries = house.hass.config_entries
    assert await finished(
        house.hass, house.freezer, config_entries.async_unload(entry_of(house).entry_id)
    )


async def falls(house: House) -> None:
    """The run ends with nothing done for the valve: it stays open, its note on the disk."""
    house.valves.dead = True
    await unload(house)
    house.valves.dead = False
    assert len(house.stored()) == 1
    hall = house.rooms["hall"]
    assert house.valves.value(hall.valve) == OPEN


async def test_the_unload_closes_the_valve_and_keeps_its_note(plugin: House) -> None:
    """The entry is unloaded in a hold: the valve is shut in the unload, its note waits for the
    next start, and from then on VT alone moves the valve."""
    hall = plugin.rooms["hall"]
    await unload(plugin)
    assert plugin.valves.written() == pair(hall)
    assert plugin.stands_closed(hall)
    assert [note["valve"] for note in plugin.stored()] == [hall.valve]
    for value in (60, 0, 50):
        assert await plugin.vt(hall, value) is None
    assert plugin.valves.written() == pair(hall)
    assert plugin.valves.value(hall.valve) == 50


async def test_a_valve_that_does_not_answer_holds_the_unload_up_5_seconds(plugin: House) -> None:
    """The valve's radio hangs as the entry is unloaded: the unload goes on after 5 seconds."""
    plugin.valves.slow = {plugin.rooms["hall"].valve: 60.0}
    before = dt_util.utcnow()
    await unload(plugin)
    assert 4 <= (dt_util.utcnow() - before).total_seconds() <= 7
    assert len(plugin.stored()) == 1


async def test_saved_settings_close_the_valve_and_the_next_run_reads_it_back(
    plugin: House,
) -> None:
    """The user saves the settings in a hold, and the entry is reloaded: one closing, in the
    unload; the new run reads the valve shut and its note goes, with nothing written again."""
    hall = plugin.rooms["hall"]
    entry = entry_of(plugin)
    config_entries = plugin.hass.config_entries
    assert await finished(plugin.hass, plugin.freezer, config_entries.async_reload(entry.entry_id))
    again = await running(
        plugin.hass, plugin.freezer, plugin.zones, plugin.valves, plugin.storage, entry
    )
    again.rooms = plugin.rooms
    await again.later(SETTLED_S + 20)
    assert again.valves.written() == pair(hall)
    assert again.writer.held_valves == frozenset()
    assert again.stored() == []
    assert left_issues(again) == []


async def test_saved_settings_and_a_room_that_turns_cold_keep_its_valve_open(
    plugin: House,
) -> None:
    """As above, and VT opens the valve right after the reload: the note of the run before never
    shuts it."""
    hall = plugin.rooms["hall"]
    entry = entry_of(plugin)
    config_entries = plugin.hass.config_entries
    assert await finished(plugin.hass, plugin.freezer, config_entries.async_reload(entry.entry_id))
    again = await running(
        plugin.hass, plugin.freezer, plugin.zones, plugin.valves, plugin.storage, entry
    )
    again.rooms = plugin.rooms
    assert await again.vt(hall, 60) is None
    await again.later(12 * MINUTE)
    assert again.valves.written() == pair(hall)
    assert again.valves.value(hall.valve) == 60
    assert again.stored() == []


async def test_an_entry_without_control_works_off_what_an_earlier_run_left(plugin: House) -> None:
    """The plugin fell in a hold, and the user has switched control off since: the valve is shut
    after the start all the same."""
    hall = plugin.rooms["hall"]
    await falls(plugin)
    entry = entry_of(plugin)
    config_entries = plugin.hass.config_entries
    assert await finished(plugin.hass, plugin.freezer, config_entries.async_setup(entry.entry_id))
    again = await running(
        plugin.hass, plugin.freezer, plugin.zones, plugin.valves, plugin.storage, entry
    )
    again.rooms, again.tells = plugin.rooms, False
    await again.later(SETTLED_S + 60)
    assert again.valves.written() == pair(hall)
    assert again.stands_closed(hall)
    assert again.stored() == []


async def test_a_setup_that_fails_lets_go_of_vt_last_and_names_the_valve(
    plugin: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin fell in a hold and cannot start again. First the boiler's units stop, then the
    writer, and only then VT is let go of, as VT may open a valve until the writer is done. Nobody
    will close the noted valve, so a notice names it; a later start that works closes it, and the
    notice goes."""
    hall = plugin.rooms["hall"]
    await falls(plugin)
    entry, config_entries = entry_of(plugin), plugin.hass.config_entries
    order: list[str] = []
    stop_writer, let_go = ValveWriter.async_stop, feature_manager.async_detach

    async def stop_unit() -> None:
        order.append("unit")

    async def writer(self: ValveWriter) -> None:
        order.append("writer")
        await stop_writer(self)

    def vt(hass: HomeAssistant, coordinator: Any) -> None:
        order.append("vt")
        let_go(hass, coordinator)

    async def broken(*args: Any, **kwargs: Any) -> None:
        unit = SimpleNamespace(async_stop=stop_unit)
        failing.setattr(vtherm_smart_boiler, "_units", lambda coordinator: [unit])
        raise RuntimeError("the platforms could not be set up")

    with monkeypatch.context() as failing:
        failing.setattr(ValveWriter, "async_stop", writer)
        failing.setattr(feature_manager, "async_detach", vt)
        failing.setattr(config_entries, "async_forward_entry_setups", broken)
        setup = config_entries.async_setup(entry.entry_id)
        assert not await finished(plugin.hass, plugin.freezer, setup)
    assert order == ["unit", "writer", "vt"]
    assert plugin.valves.ours == []
    assert [note["valve"] for note in plugin.stored()] == [hall.valve]
    [issue] = left_issues(plugin)
    assert (issue.translation_placeholders or {})["valve"] == name_of(plugin, hall)
    assert await finished(plugin.hass, plugin.freezer, config_entries.async_reload(entry.entry_id))
    again = await running(
        plugin.hass, plugin.freezer, plugin.zones, plugin.valves, plugin.storage, entry
    )
    again.rooms = plugin.rooms
    await again.later(3 * MINUTE)
    assert again.stands_closed(hall)
    assert left_issues(again) == []


async def test_a_setup_home_assistant_tries_again_by_itself_names_no_valve(
    plugin: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin fell in a hold and its start is put off: Home Assistant tries again in a moment,
    so no notice comes and goes with each try; the note waits on the disk."""
    await falls(plugin)
    entry, config_entries = entry_of(plugin), plugin.hass.config_entries

    async def not_yet(*args: Any, **kwargs: Any) -> None:
        raise ConfigEntryNotReady("not yet")

    with monkeypatch.context() as failing:
        failing.setattr(config_entries, "async_forward_entry_setups", not_yet)
        setup = config_entries.async_setup(entry.entry_id)
        assert not await finished(plugin.hass, plugin.freezer, setup)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert left_issues(plugin) == []
    assert len(plugin.stored()) == 1
    assert plugin.valves.ours == []
    await config_entries.async_unload(entry.entry_id)  # no try left over after the test


@pytest.mark.parametrize("deaf", [False, True], ids=["valve_obeys", "valve_deaf"])
async def test_an_entry_disabled_in_a_hold_tells_a_valve_that_stays_open(
    plugin: House, deaf: bool
) -> None:
    """The user disables the entry in a hold. The valve shut: nothing to tell. Not shut: nobody
    will close it now, so a notice names it with its opening."""
    hall = plugin.rooms["hall"]
    if deaf:
        plugin.valves.deaf = {hall.valve, hall.closing}
    await finished(
        plugin.hass,
        plugin.freezer,
        plugin.hass.config_entries.async_set_disabled_by(
            entry_of(plugin).entry_id, ConfigEntryDisabler.USER
        ),
    )
    assert plugin.valves.written()[:2] == pair(hall)
    told = left_issues(plugin)
    assert len(told) == deaf
    for issue in told:
        assert issue.is_persistent
        assert issue.translation_placeholders is not None
        assert issue.translation_placeholders["valve"] == name_of(plugin, hall)
        assert set(issue.translation_placeholders) == {"room", "valve", "opening"}


@pytest.mark.parametrize("deaf", [False, True], ids=["valve_obeys", "valve_deaf"])
async def test_an_entry_removed_in_a_hold_tells_a_valve_that_stays_open(
    plugin: House, deaf: bool
) -> None:
    """The user removes the plugin in a hold: the unload closes the valve; where it did not obey,
    a notice that outlives the entry names it. The store's file goes with the entry."""
    hall = plugin.rooms["hall"]
    if deaf:
        plugin.valves.deaf = {hall.valve, hall.closing}
    config_entries = plugin.hass.config_entries
    await finished(
        plugin.hass, plugin.freezer, config_entries.async_remove(entry_of(plugin).entry_id)
    )
    assert plugin.valves.written()[:2] == pair(hall)
    told = left_issues(plugin)
    assert len(told) == deaf
    assert all(issue.is_persistent for issue in told)
    assert not [key for key in plugin.storage if STORE_WORD in key]


async def test_an_entry_removed_takes_the_notices_of_its_running_writer_with_it(
    plugin: House,
) -> None:
    """A valve that could not be closed, or was shut too late, is told while the plugin runs. Once
    the user removes the plugin these notices can no longer end by themselves: they go with it."""
    entry, issues = entry_of(plugin), ir.async_get(plugin.hass)
    names = [f"{key}_{entry.entry_id}" for key in ("valve_not_closed", "valve_shut_late")]
    for name in names:
        ir.async_create_issue(
            plugin.hass,
            entry.domain,
            name,
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=name.removesuffix(f"_{entry.entry_id}"),
        )
    remove = plugin.hass.config_entries.async_remove(entry.entry_id)
    await finished(plugin.hass, plugin.freezer, remove)
    assert [issues.async_get_issue(entry.domain, name) for name in names] == [None, None]


async def test_an_entry_removed_after_a_crash_names_the_valve_nobody_closes(plugin: House) -> None:
    """The plugin fell in a hold and is removed before it ran again: nobody closes that valve, so
    the notice names it."""
    hall = plugin.rooms["hall"]
    await falls(plugin)
    config_entries = plugin.hass.config_entries
    await finished(
        plugin.hass, plugin.freezer, config_entries.async_remove(entry_of(plugin).entry_id)
    )
    [issue] = left_issues(plugin)
    assert issue.is_persistent
    assert (issue.translation_placeholders or {})["valve"] == name_of(plugin, hall)


@pytest.mark.parametrize("slow", [0.0, 60.0], ids=["valve_answers", "valve_hangs"])
async def test_home_assistants_stop_closes_the_valve_and_nothing_follows(
    plugin: House, slow: float
) -> None:
    """Home Assistant is stopped in a hold: the valve is told to close in the shutdown job, which
    waits for it 5 seconds at most; its note stays for the next start; after the stop the plugin
    writes nothing more."""
    hall = plugin.rooms["hall"]
    if slow:
        plugin.valves.slow = {hall.valve: slow}
    before = dt_util.utcnow()
    await finished(plugin.hass, plugin.freezer, plugin.hass.async_stop(), limit=40)
    written = plugin.valves.written()
    assert written[:1] == pair(hall)[:1]
    assert [note["valve"] for note in plugin.stored()] == [hall.valve]
    if slow:
        assert (dt_util.utcnow() - before).total_seconds() <= 20
    else:
        assert written == pair(hall)
        assert plugin.stands_closed(hall)
    plugin.writer.follow(plugin.seen())
    await settle()
    assert plugin.valves.written() == written


async def test_a_store_written_by_the_writer_is_one_it_reads(house: House) -> None:
    """What the writer stores is what the next run works by: the very same note comes back after a
    crash, and the store keeps no time of day that a clock set back could twist."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    before = copy.deepcopy(house.stored())
    await house.crash()
    assert house.writer.held_valves == {hall.valve}
    assert house.stored() == before
    assert set(before[0]) == {"room_id", "valve", "closed", "stood_at", "closing_entity"}


async def test_a_valve_closed_and_opened_in_the_same_second_stays_as_vt_left_it(
    house: House,
) -> None:
    """VT changes its mind four times within a second: each question gets its answer, and VT's last
    word stands."""
    hall = house.add_room("hall")
    await house.burning()
    for value in (0, 50, 0, 70):
        await house.vt(hall, value)
    await house.pump_stops()
    await house.later(10 * MINUTE)
    assert house.valves.value(hall.valve) == 70
    assert house.valves.ours == []
