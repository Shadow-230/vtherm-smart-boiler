"""W9 (``plan-w61-enough-flow.md`` R36 to R38a and the table after R41): the valves held open when
something goes wrong at a bad moment: a store or a valve that cannot be read, a step that fails,
two questions of VT's at once, a writing still on its way, no control any more. Each time the house
must get the same: VT its answer, every valve an end, the other valves their closing, the boiler's
control left alone, and the log one line for each thing that failed.
"""

# The fixtures come by name from the files they are written in: each test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.core import State, StateMachine

from custom_components.vtherm_smart_boiler import valve_writer
from custom_components.vtherm_smart_boiler.control import ControlUnit
from custom_components.vtherm_smart_boiler.valve_writer import (
    HeldValvesStore,
    ValveWriter,
    async_tell_left,
)

from . import valve_hold_support as real
from .test_control import (  # the rig fixture comes with them
    Rig,
    rig,  # noqa: F401
)
from .test_valve_writer import (
    _vt_holds,  # noqa: F401
    closing_slowly,
    crashed,
    disk,  # noqa: F401
    house,  # noqa: F401
    pair,
)
from .test_valve_writer_left import (
    closing_deaf,
    deafen,
    notices,
    plugin,  # noqa: F401
    words,
)
from .valve_writer_house import (
    MINUTE,
    SETTLED_S,
    STORE_WORD,
    Disk,
    House,
    Room,
    done,
    finished,
    settle,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OURS = "custom_components.vtherm_smart_boiler"


def errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """The errors the plugin logged."""
    return [r for r in caplog.records if r.name.startswith(OURS) and r.levelno >= logging.ERROR]


def once_each(caplog: pytest.LogCaptureFixture) -> None:
    """The log tells of each thing that failed, once, however often it did."""
    messages = [error.getMessage() for error in errors(caplog)]
    assert messages
    assert len(messages) == len(set(messages))


@contextmanager
def unreadable(monkeypatch: pytest.MonkeyPatch, *entities: str) -> Iterator[None]:
    """Home Assistant fails where one of ``entities`` is read."""
    get = StateMachine.get

    def broken(self: StateMachine, entity_id: str) -> State | None:
        if entity_id in entities:
            raise RuntimeError("the entity cannot be read")
        return get(self, entity_id)

    with monkeypatch.context() as failing:
        failing.setattr(StateMachine, "get", broken)
        yield


def _boom(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("it fails")


async def _async_boom(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("it fails")


async def two_held(house: House) -> tuple[Room, Room]:
    """With the limit of open valves two rooms' valves are held, each open by 10 %."""
    house.house["guard_stop"] = 25.0
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning(opening=10)
    for room in (hall, bath):
        await house.hold(room)
    return hall, bath


# --- the notice of a valve left open ------------------------------------------------------------


async def test_a_store_that_cannot_be_read_does_not_hold_up_the_removal(
    plugin: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The user removes the plugin and the notes' file is damaged: nobody can say which valves were
    held. The entry goes all the same, with its file, and the log says it once."""
    entry_id = plugin.coordinator.config_entry.entry_id
    entries = plugin.hass.config_entries
    with monkeypatch.context() as failing:
        failing.setattr(HeldValvesStore, "async_load", _async_boom)
        await finished(plugin.hass, plugin.freezer, entries.async_remove(entry_id))
    assert entries.async_get_entry(entry_id) is None
    assert notices(plugin.hass) == []
    assert not [key for key in plugin.storage if STORE_WORD in key]
    assert len(errors(caplog)) == 1
    caplog.clear()


async def test_a_valve_that_cannot_be_read_hides_no_other_left_open(
    house: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two valves were held as the plugin ends, and one of them fails to be read: the other is
    named all the same."""
    hall, _bath = await two_held(house)
    with unreadable(monkeypatch, hall.valve):
        await async_tell_left(house.hass, house.coordinator.config_entry.entry_id)
    assert [words(notice)["valve"] for notice in notices(house.hass)] == ["bath valve opening"]
    [error] = errors(caplog)
    assert hall.valve in error.getMessage()
    caplog.clear()


async def test_which_room_has_the_valve_now_not_readable_the_valve_is_named(
    plugin: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Whether another room has the valve now cannot be read as the plugin is removed: a notice too
    many does no harm, a valve forgotten does."""
    entry_id = plugin.coordinator.config_entry.entry_id
    work = plugin.hass.config_entries.async_remove(entry_id)
    with monkeypatch.context() as failing:
        failing.setattr(valve_writer, "regulates_valve", _boom)
        await finished(plugin.hass, plugin.freezer, work)
    assert len(notices(plugin.hass)) == 1
    assert errors(caplog)
    caplog.clear()


# --- one thing failing stops no other -----------------------------------------------------------


async def test_control_telling_rubbish_still_ends_the_hold_and_closes(
    house: House, caplog: pytest.LogCaptureFixture
) -> None:
    """What control tells of the rooms cannot be used: the writer cannot follow the boiler by it,
    so it closes the valve at once, and says so in the log once, not at each step."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    rubbish: Any = None
    for _ in range(3):
        house.writer.follow(replace(house.seen(), fitting=rubbish))
        await settle()
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)
    once_each(caplog)
    caplog.clear()
    await house.later(SETTLED_S)
    assert house.writer.held_valves == frozenset()


async def test_one_valve_that_fails_leaves_the_others_closing(
    house: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two valves are to be closed and Home Assistant fails at the first: the second is closed in
    time, and the first as soon as it can be read."""
    hall, bath = await two_held(house)
    bath.action = "idle"  # the stand-in of its thermostat need not read the valve
    with unreadable(monkeypatch, bath.valve):
        await house.pump_stops()
        await house.later(SETTLED_S)
        assert house.stands_closed(hall)
        assert house.writer.held_valves == {bath.valve}
        assert house.valves.written(bath.valve) == []
    once_each(caplog)
    caplog.clear()
    await house.later(SETTLED_S)
    assert house.stands_closed(bath)
    assert house.writer.held_valves == frozenset()


@pytest.mark.parametrize("name", ["regulates_valve", "thermostats_naming"])
async def test_vts_settings_failing_to_be_read_stop_no_closing(
    house: House,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    name: str,
) -> None:
    """Which valves VT's thermostats have cannot be read in the closing: that is no word against
    it. The valve is told again until it is shut, and the log has one line for it."""
    hall = await closing_deaf(house)
    with monkeypatch.context() as failing:
        failing.setattr(valve_writer, name, _boom)
        await house.later(2 * MINUTE)
        assert hall.valve in house.writer.held_valves
        house.valves.deaf.clear()
        await house.later(5 * MINUTE)
        assert house.stands_closed(hall)
        assert house.writer.held_valves == frozenset()
    assert notices(house.hass) == []
    assert len(errors(caplog)) == 1
    caplog.clear()


async def test_a_store_that_raises_lets_vt_close(
    house: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Storing the note fails with an error of its own: no note, so no hold, and VT closes."""
    hall = house.add_room("hall")
    await house.burning()
    with monkeypatch.context() as failing:
        failing.setattr(HeldValvesStore, "async_save", _async_boom)
        assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)
    assert len(errors(caplog)) == 1
    caplog.clear()
    await house.later(10)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_a_report_that_fails_still_lets_go_of_the_valve(
    house: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """VT reports an opening nobody asked the plugin about, and the valve cannot be read just then:
    VT hears nothing of the error, and the note is gone, so the room keeps its heat."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.valves.vt_writes(hall.valve, 70)
    house.valves.vt_writes(str(hall.closing), 30)
    hall.told[hall.valve] = 70
    with unreadable(monkeypatch, hall.valve):
        await house.tell(hall, 70)
    once_each(caplog)
    caplog.clear()
    house.demands(hall, 70)
    assert house.writer.held_valves == frozenset()
    await house.pump_stops()
    await house.later(10 * MINUTE, 30)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 70


# --- the plugin's stop ----------------------------------------------------------------------------


async def test_a_stop_that_fails_keeps_the_note_for_the_next_start(
    house: House, caplog: pytest.LogCaptureFixture
) -> None:
    """The closing at the plugin's stop fails as a whole: the stop ends all the same, the note is on
    the disk, and the next run closes the valve."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.writer._clock = _boom
    await done(house.start(house.writer.async_stop()))
    assert len(errors(caplog)) == 1
    caplog.clear()
    assert [note["valve"] for note in house.stored()] == [hall.valve]
    await house.starts()
    house.boiler_stops(pump=False)
    assert await house.vt(hall, 0) is None
    await house.later(SETTLED_S)
    assert house.stands_closed(hall)
    assert house.stored() == []


async def test_a_writing_on_its_way_at_the_stop_is_the_last_one(house: House) -> None:
    """The plugin stops as its closing is on its way to a valve that does not answer: the stop
    waits 5 seconds, then the writing is given up and the closing entity gets nothing more. The note
    stays for the next start."""
    hall = await closing_slowly(house, 30.0)
    stopping = house.start(house.writer.async_stop())
    waited = await house.until(stopping.done, 8, step=0.5)
    assert waited <= 5.5
    await house.later(2 * MINUTE)
    assert house.valves.written() == [(hall.valve, 0)]
    assert [note["valve"] for note in house.stored()] == [hall.valve]


# --- two questions of VT's, or a question at a bad moment ---------------------------------------


async def test_vt_waits_no_longer_than_it_can_for_a_valve_that_hangs(house: House) -> None:
    """Both of the valve's entities hang as VT closes it too: the plugin gives each 8 seconds, but
    VT gets its answer in under 10 and writes itself; the note stays until the valve is shut."""
    hall = await closing_slowly(house, 60.0)
    house.valves.slow[str(hall.closing)] = 60.0
    closing = house.start(house.ask(hall, house.request(hall, 0)))
    waited = await house.until(closing.done, 9.5, step=0.5)
    assert 7.5 <= waited
    assert closing.result() is None
    assert hall.valve in house.writer.held_valves
    house.valves.slow.clear()
    for entity, value in pair(hall):
        house.valves.vt_writes(entity, value)
    await house.later(SETTLED_S + 60)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


@pytest.mark.parametrize("when", ["in_a_hold", "after_a_crash"])
async def test_a_closed_value_changed_in_vt_is_the_one_written(house: House, when: str) -> None:
    """The user lets the valve close to 10 % only, and VT asks for that now. It writes it itself,
    but the valve does not hear: the plugin tells it again, 10 and 90, not the old 0 and 100."""
    if when == "in_a_hold":
        hall = house.add_room("hall")
        await house.burning()
        await house.hold(hall)
    else:
        hall = await crashed(house)
        await house.vt_starts(hall, share=None)
    house.zones.configure("hall", max_closing_degree=90)
    hall.shut_at = 10.0
    deafen(house, hall)
    assert await house.vt(hall, 10) is None
    assert house.stored()[0]["valve"] == hall.valve
    house.valves.deaf.clear()
    await house.later(6 * MINUTE)
    assert set(house.valves.written()) == set(pair(hall, 10.0))
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


async def test_a_closed_value_above_where_the_valve_stands_ends_the_hold(house: House) -> None:
    """The user lets the valve close to half only, which is wider than it is held at: nothing is
    left to close. VT writes its value, and the plugin never touches the valve."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    house.zones.configure("hall", max_closing_degree=50)
    hall.shut_at = 50.0
    assert await house.vt(hall, 50) is None
    assert house.writer.held_valves == frozenset()
    await house.pump_stops()
    await house.later(6 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 50


async def test_an_old_question_cancelled_after_vt_opened_closes_nothing(
    house: House, disk: Disk
) -> None:
    """The note of a closing is still being stored as the room turns cold: VT opens the valve and
    gives the older question up. The plugin must not take that for a valve to close."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 1.8
    older = house.start(house.ask(hall, house.request(hall, 0)))
    await house.later(1, 1)
    assert await house.vt(hall, 60) is None
    older.cancel()
    await settle()
    disk.delay = 0.0
    await house.pump_stops()
    await house.later(6 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == 60
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


async def test_control_failing_while_the_note_is_stored_leaves_the_closing_to_vt(
    house: House, disk: Disk
) -> None:
    """Control's step fails in the two seconds the note gets: nothing may be held now. VT hears
    "write it" and closes. The plugin closes too, already as the question waits: the very same
    value, so it does not matter which of the two comes last."""
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 1.8
    asking = house.start(house.moves(hall, 0))
    await house.later(1, 1)
    house.writer.follow(None)
    await house.later(2, 0.5)
    assert asking.result() == [None]
    house.demands(hall, 0)
    assert house.stands_closed(hall)
    assert house.valves.written() == pair(hall)
    # The one case where the plugin writes a valve VT is asking for; the stand-in notes it.
    assert all("while VT was asking" in note for note in house.valves.wrong)
    house.valves.wrong.clear()
    assert house.begun(hall.valve) == 0  # the journal hears of no hold that never was
    disk.delay = 0.0
    await house.later(SETTLED_S)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []


# --- a writing on its way as VT moves on --------------------------------------------------------


async def test_an_opening_only_reported_is_looked_at_for_a_late_closing_too(house: House) -> None:
    """Another plugin answers VT, so this one only hears that the valve was opened, while its own
    closing is on its way by radio and shuts the valve a moment later: the room would stay cold in
    silence, so the valve is named."""
    hall = await closing_slowly(house, 3.0)
    house.valves.vt_writes(hall.valve, 60)
    house.valves.vt_writes(str(hall.closing), 40)
    hall.told[hall.valve] = 60
    await house.tell(hall, 60)
    house.demands(hall, 60)
    await house.later(5, 1)
    assert house.valves.value(hall.valve) == 0
    await house.later(90)
    assert house.writer.shown.shut_by_us == ((hall.entity, hall.valve),)
    assert house.valves.written() == [(hall.valve, 0)]


async def test_a_valve_shut_late_is_no_longer_told_once_vt_reloads_the_room(house: House) -> None:
    """A late closing shut the valve VT had opened, and the alarm names it. VT reloads the room and
    will write the valve anew: what was told of the old thermostat holds no more."""
    hall = await closing_slowly(house, 9.0)
    opening = house.start(house.moves(hall, 60))
    await house.until(opening.done, 9.5, step=0.5)
    house.demands(hall, 60)
    await house.later(2 * MINUTE)
    assert house.writer.shown.shut_by_us != ()
    house.vt_reloads(hall)
    assert house.writer.shown.shut_by_us == ()
    await house.vt_starts(hall, share=0.6)
    assert await house.vt(hall, 60) is None
    await house.later(3 * MINUTE)
    assert house.valves.value(hall.valve) == 60
    assert house.writer.shown.shut_by_us == ()


# --- between two looks of the writer's ----------------------------------------------------------


async def test_control_gone_since_its_last_step_lets_vt_close(house: House) -> None:
    """Control stops between its step and VT's question: how far the other valves stand open cannot
    be told, so nothing is held."""
    hall = house.add_room("hall")
    await house.burning()
    house.coordinator.control = None
    assert await house.vt(hall, 0) is None
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


def _silent(house: House, monkeypatch: pytest.MonkeyPatch, left: float) -> None:
    house.now += 61  # no step for a minute, and no look since


def _room_gone(house: House, monkeypatch: pytest.MonkeyPatch, left: float) -> None:
    monkeypatch.setattr(house.coordinator.link, "hold_room", lambda room_id: None)


def _time_over(house: House, monkeypatch: pytest.MonkeyPatch, left: float) -> None:
    house.now += left


@pytest.mark.parametrize(
    "ends",
    [
        pytest.param(_silent, id="control_silent"),
        pytest.param(_room_gone, id="room_not_known"),
        pytest.param(_time_over, id="time_over"),
    ],
)
async def test_vt_asking_first_ends_a_hold_that_may_last_no_longer(
    house: House, monkeypatch: pytest.MonkeyPatch, ends: Any
) -> None:
    """A hold may last no longer, and VT asks before the writer has looked: VT is not told to wait
    once more. It closes the valve itself, which does not hear, so the plugin tells it again."""
    hall = house.add_room("hall")
    await house.burning()
    await house.hold(hall)
    again = await house.vt(hall, 0)
    await house.later(again.settle_sec - valve_writer.CLOSE_S - 5)
    assert hall.valve in house.writer.held_valves
    assert house.valves.ours == []
    deafen(house, hall)
    with monkeypatch.context() as changed:
        ends(house, changed, 6.0)
        assert await house.vt(hall, 0) is None
    assert house.valves.ours == []
    assert hall.valve in house.writer.held_valves
    house.valves.deaf.clear()
    await house.later(6 * MINUTE)
    assert set(house.valves.written()) == set(pair(hall))
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()


# --- what control tells of the rooms' valves ------------------------------------------------------


async def test_before_controls_first_step_no_valve_is_told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The writer starts before control has made a step: control tells it no rooms, not ones whose
    way for the water nobody has followed."""
    told: list[Any] = []
    start = ValveWriter.start

    def first(self: ValveWriter) -> None:
        control = self.coordinator.control
        assert control is not None
        told.append(control.hold_rooms())
        start(self)

    monkeypatch.setattr(ValveWriter, "start", first)
    await real.heats(rig, **{real.SWITCH: True})
    assert told == [()]
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    assert [room.room_id for room in unit.hold_rooms()] == [real.ROOM]


async def test_after_a_step_that_could_not_tell_vt_closes_and_the_boiler_goes_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Control cannot say what the writer needs: no valve is told, so VT closes its valve itself;
    the boiler's control goes on as if nothing had been."""
    await real.heats(rig, **{real.SWITCH: True})
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    with monkeypatch.context() as failing:
        failing.setattr(ControlUnit, "_house_seen", _boom)
        calls = len(rig.gateway.calls)
        await rig.advance(60)
        assert unit.hold_rooms() == ()
        assert await real.vt_asks(rig, 0) is None
        await rig.advance(60)
    assert len(errors(caplog)) == 1
    caplog.clear()
    assert real.valve_writes(rig) == []
    assert unit.enabled is True
    assert len(rig.gateway.calls) > calls
    assert ("ch", False) not in rig.gateway.calls


async def test_a_room_that_came_after_the_last_step_is_told_as_it_reads(rig: Rig) -> None:
    """VT hands over a second room with its valve open, and asks to close the first one's before
    control has made a step: the new valve counts as it stands, so nothing need be held."""
    await real.heats(rig, **{real.SWITCH: True})
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    bath = rig.zones.add("bath")
    valve = real.regulated(rig, "bath")
    rooms = {room.room_id: room for room in unit.hold_rooms()}
    assert set(rooms) == {real.ROOM, bath}
    assert [opening.device_id for opening in rooms[bath].openings] == [valve]
    assert not rooms[bath].asks  # nobody has followed it yet
    assert await real.vt_asks(rig, 0) is None
    assert real.valve_writes(rig) == []
