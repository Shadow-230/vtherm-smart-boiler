"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, W68.5): why a valve is not kept
open for the boiler's pump.

Written from the plan, not from the code. For each valve Versatile Thermostat closed while "Keep the
last valves open until the pump stops" is on, the writer keeps the last reason it was not kept
open: the room, the valve, the cause's code, when. VT closing once more what it closed already does
not replace the reason; it is forgotten once the valve is held, the room goes, or the option is off;
and nothing of it changes what the writer answers VT or writes to a valve. The status tool tells it
as ``not_held`` with ``not_held_count``, a room and a valve named only where exposed, the cause in
words (English and Polish); the diagnostics file under ``valve_hold``, redacted.

The writer is the plugin's own, VT, the valves and control stand in (``valve_writer_house``); the
tools and the file are asked of the whole plugin (``valve_hold_support``).

Causes that cannot be brought about on this path: ``still_closing`` (the writer judges a closing
with ``closing=False`` always: a valve it is still closing is answered on the way of a hold that
ended, never judged anew), ``not_closing`` (the writer judges only a value at or under the valve's
shut value, an opening or a part of the way is VT's own, so the rule's test of it never meets one),
and the causes of an end only (``pump_stopped``, ``time_up``, ``announced_over``, ``vt_opened``,
``vt_closed``, ``room_gone``, ``unloaded``), which judge a valve already held. Their texts are
tested all the same (``NOT_BEGUN``), as the core lists them among the causes that keep a hold from
beginning.
"""

# The fixtures of the writer's own tests are imported by name: each test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811, F401

from __future__ import annotations

import json
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import json_bytes
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import NotHeld, ValveWriter

from .harness import FakeZones
from .test_valve_writer import (
    NEVER,
    _vt_holds,
    _vts_events,
    disk,
    house,
    pair,
)
from .valve_writer_house import MINUTE, OPEN, SETTLED_S, Disk, House, Room, done, settle

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# Every cause that can keep a hold from beginning, as the core's own comments have them ("Neither
# begun nor gone on with" and "Only not begun"); ``still_closing`` is told in the module's words.
NOT_BEGUN = (
    Cause.NOT_OFFERED,
    Cause.NO_CONTROL,
    Cause.FAULT,
    Cause.STOPPED,
    Cause.HOT_WATER,
    Cause.CUTOFF,
    Cause.BOILER_UNKNOWN,
    Cause.ROOM_OFF,
    Cause.WINDOW,
    Cause.SHED,
    Cause.NOT_TRUSTED,
    Cause.TOO_WARM,
    Cause.OTHERS_HEATED,
    Cause.OTHERS_OPEN,
    Cause.NOT_REGULATION,
    Cause.NOT_CLOSING,
    Cause.STILL_CLOSING,
    Cause.FIRST_WRITING,
    Cause.NO_READING,
    Cause.OUT_OF_RANGE,
    Cause.NEARLY_SHUT,
    Cause.NO_RUN,
    Cause.NOT_STORED,
)
NOW_S = 5.0  # how exact "when" must be: the test's clock stands still while VT asks


def now() -> float:
    return dt_util.utcnow().timestamp()


def reason_of(house: House, valve: str) -> NotHeld | None:
    found = [kept for kept in house.writer.not_held if kept.valve == valve]
    assert len(found) <= 1, found
    return found[0] if found else None


def closed_by_vt(house: House, room: Room) -> None:
    """VT wrote the closing itself, and the plugin wrote nothing."""
    assert house.stands_closed(room)
    assert house.valves.ours == []
    assert house.begun(room.valve) == 0
    assert house.writer.held_valves == frozenset()


# --- the causes of "what does not fit" -----------------------------------------------------------


@pytest.mark.usefixtures("_vts_events")
@pytest.mark.parametrize(("change", "cause"), NEVER)
async def test_a_closing_of_vt_that_does_not_fit_is_kept_with_its_room_valve_cause_and_time(
    house: House, change: Callable[[House, Room], Any], cause: Cause
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    assert house.writer.not_held == ()
    change(house, hall)
    await house.step()
    assert await house.vt(hall, 0) is None
    [kept] = house.writer.not_held
    assert isinstance(kept, NotHeld)
    assert (kept.room_id, kept.valve, kept.cause) == (hall.entity, hall.valve, cause)
    assert kept.at == pytest.approx(now(), abs=NOW_S)
    closed_by_vt(house, hall)


# --- the causes of a closing that is not put off -----------------------------------------------


@dataclass(frozen=True)
class Case:
    """A closing VT does, and why it is not kept open: how the house stands, what VT asks."""

    cause: Cause
    ask: Callable[[House, Room], Awaitable[Any]]
    room: dict[str, Any] | None = None
    prepare: Callable[[House, Room], Awaitable[None]] | None = None
    burning: bool = True
    valve: str | None = None  # the valve the reason is kept for, where it is not the room's own


async def _closes(house: House, room: Room) -> Any:
    return await house.vt(room, 0)


def _closes_by(cause: str) -> Callable[[House, Room], Awaitable[Any]]:
    async def ask(house: House, room: Room) -> Any:
        return await house.vt(room, 0, cause=cause)

    return ask


async def _nothing_seen_yet_but_the_rooms(house: House, room: Room) -> None:
    await house.later(30)


async def _another_room_names_the_valve(house: House, room: Room) -> None:
    nook = house.add_room("nook")
    nook.valves = list(room.valves)
    house.zones.configure(
        "nook",
        opening_degree_entity_ids=[room.valve],
        closing_degree_entity_ids=[room.closing],
        used_by_controls_central_boiler=True,
    )
    nook.share = 0.0


async def _asks_for_a_valve_that_is_none_of_the_rooms(house: House, room: Room) -> Any:
    house.valves.add("number.attic_valve", 0)
    question = house.request(room, 0, opening_degree_entity_id="number.attic_valve")
    return await done(house.start(house.ask(room, question)))


async def _control_falls_silent(house: House, room: Room) -> None:
    house.tells = False
    await house.later(3 * MINUTE)


async def _valve_does_not_read(house: House, room: Room) -> None:
    house.valves.reads(room.valve, "unavailable")


async def _valve_reads_nonsense(house: House, room: Room) -> None:
    house.valves.reads(room.valve, "140")


async def _no_burn_for_the_rooms(house: House, room: Room) -> None:
    house.heating = house.flame = house.pump = False
    await house.step()


CASES = [
    pytest.param(Case(Cause.NOT_REGULATION, _closes_by("turn_off")), id="turned_off"),
    pytest.param(Case(Cause.NOT_REGULATION, _closes_by("repair")), id="a_repair"),
    pytest.param(Case(Cause.NOT_REGULATION, _closes_by("something_new")), id="a_new_cause"),
    pytest.param(
        Case(
            Cause.FIRST_WRITING,
            _closes,
            room={"opening": OPEN},
            prepare=_nothing_seen_yet_but_the_rooms,
            burning=False,
        ),
        id="first_writing",
    ),
    pytest.param(
        Case(Cause.NO_READING, _closes, prepare=_valve_does_not_read), id="valve_unavailable"
    ),
    pytest.param(
        Case(Cause.NO_READING, _closes, prepare=_valve_reads_nonsense), id="valve_reads_140"
    ),
    pytest.param(
        Case(Cause.OUT_OF_RANGE, _closes, room={"attributes": {"min": 5}}), id="out_of_range"
    ),
    pytest.param(Case(Cause.NO_RUN, _closes, prepare=_no_burn_for_the_rooms), id="no_burn"),
    pytest.param(
        Case(Cause.NOT_OFFERED, _closes, prepare=_another_room_names_the_valve),
        id="a_valve_of_two_rooms",
    ),
    pytest.param(
        Case(
            Cause.NOT_OFFERED,
            _asks_for_a_valve_that_is_none_of_the_rooms,
            valve="number.attic_valve",
        ),
        id="a_valve_none_of_the_rooms",
    ),
    pytest.param(
        Case(Cause.NO_CONTROL, _closes, prepare=_control_falls_silent), id="control_silent"
    ),
]


@pytest.mark.usefixtures("_vts_events")
@pytest.mark.parametrize("case", CASES)
async def test_a_closing_of_vt_that_is_not_put_off_is_kept_with_its_cause(
    house: House, case: Case
) -> None:
    hall = house.add_room("hall", **(case.room or {}))
    if case.burning:
        await house.burning()
    if case.prepare is not None:
        await case.prepare(house, hall)
    assert await case.ask(house, hall) is None
    kept = reason_of(house, case.valve or hall.valve)
    assert kept is not None, house.writer.not_held
    assert (kept.room_id, kept.cause) == (hall.entity, case.cause)
    assert kept.at == pytest.approx(now(), abs=NOW_S)
    assert house.valves.ours == []
    assert house.begun(hall.valve) == 0


@pytest.mark.parametrize(("other", "kept"), [(25, True), (24, False)])
async def test_where_what_stays_open_is_enough_the_reason_is_the_others_open(
    house: House, other: float, kept: bool
) -> None:
    """The limit's stop is 25: another valve open at 25 is enough, so VT closes this one and the
    reason is told; at 24 the valve is held, and there is no reason."""
    house.house["guard_stop"] = 25.0
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning(hall, opening=OPEN)
    await house.vt(bath, other)
    assert (await house.vt(hall, 0) is None) is kept
    found = reason_of(house, hall.valve)
    if kept:
        assert found is not None
        assert (found.room_id, found.cause) == (hall.entity, Cause.OTHERS_OPEN)
    else:
        assert found is None


@pytest.mark.parametrize("value", [1, 20, 60, 100])
async def test_an_opening_or_a_closing_only_part_of_the_way_is_no_closing_to_tell(
    house: House, value: float
) -> None:
    """VT writes a valve it opens, or closes less than all the way: that is not a closing the
    plugin could have put off, so no reason is kept for it (``not_closing`` cannot come about:
    the writer judges only a value at or under the valve's shut value)."""
    hall = house.add_room("hall")
    await house.burning()
    assert await house.vt(hall, value) is None
    assert house.writer.not_held == ()
    assert house.valves.ours == []


async def test_a_valve_open_by_a_few_percent_is_nearly_shut(house: House) -> None:
    hall = house.add_room("hall")
    await house.burning(opening=2)
    assert await house.vt(hall, 0) is None
    kept = reason_of(house, hall.valve)
    assert kept is not None
    assert kept.cause is Cause.NEARLY_SHUT
    assert kept.at == pytest.approx(now(), abs=NOW_S)


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "open", "nan", "-3", "140"])
async def test_a_valve_that_cannot_be_read_is_told_as_not_read(house: House, reading: str) -> None:
    hall = house.add_room("hall")
    await house.burning()
    house.valves.reads(hall.valve, reading)
    assert await house.vt(hall, 0) is None
    kept = reason_of(house, hall.valve)
    assert kept is not None
    assert kept.cause is Cause.NO_READING


@pytest.mark.parametrize(
    ("heating", "flame", "pump", "hot_water"),
    [
        pytest.param(False, False, False, False, id="no_burn_at_all"),
        pytest.param(True, False, True, False, id="heating_asked_the_flame_not_lit"),
        pytest.param(False, True, True, False, id="a_flame_that_is_not_ours"),
    ],
)
async def test_without_a_burn_for_the_rooms_no_run_is_the_reason(
    house: House, heating: bool, flame: bool, pump: bool, hot_water: bool
) -> None:
    hall = house.add_room("hall")
    house.heating, house.flame, house.pump = heating, flame, pump
    await house.burning()
    assert await house.vt(hall, 0) is None
    kept = reason_of(house, hall.valve)
    assert kept is not None
    assert kept.cause is Cause.NO_RUN


# --- the reason is the last one, and it goes ---------------------------------------------------


async def test_vt_closing_once_more_what_it_closed_already_does_not_replace_the_reason(
    house: House,
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.temperature = 22.1
    await house.step()
    assert await house.vt(hall, 0) is None
    first = reason_of(house, hall.valve)
    assert first is not None
    assert first.cause is Cause.TOO_WARM
    await house.later(5 * MINUTE)
    hall.mode = "off"  # now another thing is against it: VT asks "closed" once more
    await house.step()
    assert await house.vt(hall, 0) is None
    assert await house.vt(hall, 0) is None
    assert reason_of(house, hall.valve) == first  # the cause and the time of the first closing
    assert house.valves.ours == []


async def test_a_closing_after_vt_opened_the_valve_again_replaces_the_reason_and_the_time(
    house: House,
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.temperature = 22.1
    await house.step()
    assert await house.vt(hall, 0) is None
    first = reason_of(house, hall.valve)
    assert first is not None
    await house.later(10 * MINUTE)
    hall.temperature = 20.0
    await house.step()
    assert await house.vt(hall, OPEN) is None  # an opening is VT's own
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    second = reason_of(house, hall.valve)
    assert second is not None
    assert second.cause is Cause.ROOM_OFF
    assert second.at > first.at + 5 * MINUTE
    assert [kept.valve for kept in house.writer.not_held] == [hall.valve]  # one for the valve


async def test_a_valve_that_is_held_has_no_reason_from_the_moment_the_hold_begins(
    house: House,
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.temperature = 22.1
    await house.step()
    assert await house.vt(hall, 0) is None
    assert reason_of(house, hall.valve) is not None
    hall.temperature = 20.5
    await house.step()
    assert await house.vt(hall, OPEN) is None
    assert reason_of(house, hall.valve) is not None  # an opening forgets nothing
    assert await house.vt(hall, 0) is not None  # held now
    assert hall.valve in house.writer.held_valves
    assert house.writer.not_held == ()


async def test_a_valve_that_is_held_is_not_in_the_list_beside_one_that_is_not(
    house: House,
) -> None:
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    bath.temperature = 22.1
    await house.step()
    assert await house.vt(bath, 0) is None
    assert await house.vt(hall, 0) is not None
    assert hall.valve in house.writer.held_valves
    assert [kept.valve for kept in house.writer.not_held] == [bath.valve]


async def test_the_reasons_of_two_rooms_and_two_valves_are_kept_each_by_its_valve(
    house: House,
) -> None:
    hall = house.add_room("hall", second=True)
    bath = house.add_room("bath")
    await house.burning()
    hall.mode = "off"
    bath.temperature = 22.1
    await house.step()
    for room in (bath, hall):
        assert await house.vt(room, 0) is None
    found = {(kept.room_id, kept.valve): kept.cause for kept in house.writer.not_held}
    assert found == {
        (hall.entity, hall.valves[0][0]): Cause.ROOM_OFF,
        (hall.entity, hall.valves[1][0]): Cause.ROOM_OFF,
        (bath.entity, bath.valve): Cause.TOO_WARM,
    }
    assert [kept.valve for kept in house.writer.not_held] == sorted(
        kept.valve for kept in house.writer.not_held
    )


async def test_the_reason_goes_with_the_room(house: House) -> None:
    hall, bath = house.add_room("hall"), house.add_room("bath")
    await house.burning()
    for room in (hall, bath):
        room.mode = "off"
    await house.step()
    for room in (hall, bath):
        assert await house.vt(room, 0) is None
    assert len(house.writer.not_held) == 2
    house.writer.thermostat_gone(hall.entity)
    assert [kept.room_id for kept in house.writer.not_held] == [bath.entity]
    house.writer.thermostat_gone(hall.entity)  # gone twice, and a room nobody has
    house.writer.thermostat_gone("climate.nobody")
    house.writer.thermostat_gone("")
    assert [kept.room_id for kept in house.writer.not_held] == [bath.entity]
    house.writer.thermostat_gone(bath.entity)
    assert house.writer.not_held == ()


async def test_a_room_that_vt_reloads_takes_its_reason_with_it(house: House) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert len(house.writer.not_held) == 1
    house.vt_reloads(hall)
    await settle()
    assert house.writer.not_held == ()


# --- the option --------------------------------------------------------------------------------


async def test_while_the_option_is_off_nothing_is_kept_and_it_is_kept_again_once_it_is_on(
    house: House,
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    assert house.control is not None
    house.control.wanted.hold_last_valves = False
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert house.writer.not_held == ()
    closed_by_vt(house, hall)
    house.control.wanted.hold_last_valves = True
    assert await house.vt(hall, OPEN) is None
    assert await house.vt(hall, 0) is None
    assert [kept.cause for kept in house.writer.not_held] == [Cause.ROOM_OFF]


@pytest.mark.parametrize(
    "wanted", [False, None, 0, 1, "true", "yes", "on", [True], {"on": True}, math.nan], ids=repr
)
async def test_an_option_that_is_no_yes_tells_nothing(house: House, wanted: Any) -> None:
    """Only a yes is a yes: whatever else the setting holds, nothing is kept or told."""
    hall = house.add_room("hall")
    await house.burning()
    assert house.control is not None
    house.control.wanted.hold_last_valves = wanted
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert house.writer.not_held == ()
    closed_by_vt(house, hall)


async def test_without_control_nothing_is_kept(house: House) -> None:
    hall = house.add_room("hall")
    await house.burning()
    house.coordinator.control = None
    assert await house.vt(hall, 0) is None
    assert house.writer.not_held == ()
    assert house.valves.ours == []


async def test_a_reason_kept_before_the_option_went_off_is_told_no_more(house: House) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert len(house.writer.not_held) == 1
    assert house.control is not None
    house.control.wanted.hold_last_valves = False
    assert house.writer.not_held == ()


# --- nothing of it changes what the writer answers VT or writes to a valve ---------------------


async def test_a_note_that_cannot_be_made_changes_nothing_vt_closes_and_nothing_is_written(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("the reason cannot be kept")

    monkeypatch.setattr(ValveWriter, "_note_not_held", broken)
    hall = house.add_room("hall")
    await house.burning()
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert house.writer.not_held == ()
    closed_by_vt(house, hall)
    # and a closing that is held goes on being held
    hall.mode = "heat"
    await house.step()
    assert await house.vt(hall, OPEN) is None
    assert await house.vt(hall, 0) is not None
    assert hall.valve in house.writer.held_valves


async def test_an_option_that_cannot_be_read_changes_nothing_vt_closes_and_nothing_is_written(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_writer: ValveWriter) -> bool:
        raise RuntimeError("the option cannot be read")

    hall = house.add_room("hall")
    await house.burning()
    hall.mode = "off"
    await house.step()
    monkeypatch.setattr(ValveWriter, "_wanted", property(broken))
    assert await house.vt(hall, 0) is None
    closed_by_vt(house, hall)


@pytest.mark.parametrize("earlier", [False, True], ids=["no_reason_before", "a_reason_before"])
async def test_a_reason_kept_before_does_not_change_a_hold_that_begins_later(
    house: House, earlier: bool
) -> None:
    """The same hold, with and without a reason for the valve from an earlier closing: the answer
    VT gets, what is written, and the closing at the pump's stop are the same."""
    hall = house.add_room("hall")
    await house.burning()
    if earlier:
        hall.temperature = 22.1
        await house.step()
        assert await house.vt(hall, 0) is None
        assert reason_of(house, hall.valve) is not None
        hall.temperature = 20.5
        await house.step()
        assert await house.vt(hall, OPEN) is None
        await house.later(30)
    answer = await house.vt(hall, 0)
    assert answer is not None
    assert answer.handled is True
    assert answer.opening_degree == 0
    assert answer.settle_sec == pytest.approx(120 + 1200 + 120, abs=30)
    await house.later(5 * MINUTE)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN
    assert house.writer.not_held == ()
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)


async def test_every_cause_at_once_writes_nothing_and_vt_closes_every_valve(
    house: House,
) -> None:
    """Rooms with a different thing against each: VT's closings are all VT's, the plugin writes
    no valve, and every valve has its reason."""
    rooms = [house.add_room(name) for name in ("hall", "bath", "study", "loft")]
    await house.burning()
    rooms[0].mode = "off"
    rooms[1].temperature = 22.1
    rooms[2].off_reason = "hvac_off_window_detection"
    rooms[3].members = {"is_overpowering_detected": True}
    await house.step()
    for room in rooms:
        assert await house.vt(room, 0) is None
    assert [house.stands_closed(room) for room in rooms] == [True] * 4
    assert house.valves.ours == []
    found = {kept.valve: kept.cause for kept in house.writer.not_held}
    assert found == {
        rooms[0].valve: Cause.ROOM_OFF,
        rooms[1].valve: Cause.TOO_WARM,
        rooms[2].valve: Cause.WINDOW,
        rooms[3].valve: Cause.SHED,
    }


# --- W68: a note that could not be stored -------------------------------------------------------


async def test_a_note_that_cannot_be_written_to_the_disk_is_the_reason_and_vt_closes_as_before(
    house: House, disk: Disk
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    disk.full = True  # the store raises
    assert await house.vt(hall, 0) is None  # VT closes the valve itself
    assert disk.writings > 0
    kept = reason_of(house, hall.valve)
    assert kept is not None
    assert (kept.room_id, kept.valve, kept.cause) == (hall.entity, hall.valve, Cause.NOT_STORED)
    assert kept.at == pytest.approx(now(), abs=NOW_S)
    closed_by_vt(house, hall)  # nothing written by the plugin, nothing held, no hold begun
    assert house.stored() == []
    await house.later(5 * MINUTE)
    assert house.valves.ours == []
    assert house.writer.held_valves == frozenset()
    assert [one.cause for one in house.writer.not_held] == [Cause.NOT_STORED]


@pytest.mark.parametrize("delay", [2.6, 30.0])
async def test_a_disk_slower_than_the_store_time_gives_the_same_reason_and_no_write(
    house: House, disk: Disk, delay: float
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = delay
    asking = house.start(house.moves(hall, 0))
    await house.until(asking.done, 5, step=0.5)
    [answer] = asking.result()
    assert answer is None  # VT closes
    for entity, value in pair(hall):
        house.valves.vt_writes(entity, value)
    hall.told[hall.valve] = 0
    house.demands(hall, 0)
    kept = reason_of(house, hall.valve)
    assert kept is not None
    assert (kept.room_id, kept.cause) == (hall.entity, Cause.NOT_STORED)
    await house.later(delay + 10)
    disk.delay = 0.0
    await house.later(3 * MINUTE)
    assert house.valves.ours == []
    assert house.writer.held_valves == frozenset()
    assert house.begun(hall.valve) == 0
    assert house.stored() == []  # the note that landed later was taken back
    assert [one.cause for one in house.writer.not_held] == [Cause.NOT_STORED]


async def test_a_disk_that_is_quick_enough_gives_no_reason_and_a_hold(
    house: House, disk: Disk
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    disk.delay = 1.0  # within the time the note gets
    asking = house.start(house.moves(hall, 0))
    await house.until(asking.done, 5, step=0.5)
    [answer] = asking.result()
    assert answer is not None
    assert hall.valve in house.writer.held_valves
    assert house.writer.not_held == ()


async def test_not_stored_takes_the_place_of_an_older_reason(house: House, disk: Disk) -> None:
    hall = house.add_room("hall")
    await house.burning()
    hall.temperature = 22.1
    await house.step()
    assert await house.vt(hall, 0) is None
    older = reason_of(house, hall.valve)
    assert older is not None
    assert older.cause is Cause.TOO_WARM
    await house.later(10 * MINUTE)
    hall.temperature = 20.5
    await house.step()
    assert await house.vt(hall, OPEN) is None  # an opening is VT's own
    disk.full = True
    assert await house.vt(hall, 0) is None
    newer = reason_of(house, hall.valve)
    assert newer is not None
    assert newer.cause is Cause.NOT_STORED
    assert newer.at > older.at + 5 * MINUTE
    assert [one.valve for one in house.writer.not_held] == [hall.valve]  # one for the valve
    closed_by_vt(house, hall)


async def test_a_later_hold_that_really_begins_takes_the_reason_away(
    house: House, disk: Disk
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    disk.full = True
    assert await house.vt(hall, 0) is None
    assert [one.cause for one in house.writer.not_held] == [Cause.NOT_STORED]
    disk.full = False  # the disk takes notes again
    assert await house.vt(hall, OPEN) is None
    assert [one.cause for one in house.writer.not_held] == [Cause.NOT_STORED]  # an opening: kept
    assert await house.vt(hall, 0) is not None  # now held
    assert hall.valve in house.writer.held_valves
    assert house.begun(hall.valve) == 1
    assert house.writer.not_held == ()


async def test_vt_closing_once_more_a_valve_it_closed_for_want_of_a_note_leaves_the_reason(
    house: House, disk: Disk
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    disk.full = True
    assert await house.vt(hall, 0) is None
    first = reason_of(house, hall.valve)
    assert first is not None
    await house.later(5 * MINUTE)
    disk.full = False
    hall.mode = "off"  # another thing is against it now, but the valve is closed already
    await house.step()
    assert await house.vt(hall, 0) is None
    assert reason_of(house, hall.valve) == first  # the cause and the time of the first closing
    assert house.valves.ours == []


async def test_vt_closing_once_more_a_valve_the_plugin_closed_after_a_hold_adds_no_reason(
    house: House,
) -> None:
    """A hold ended and the plugin closed the valve; VT closes it once more: no reason, where it
    was told as ``first_writing`` before, falsely."""
    hall = house.add_room("hall")
    await house.hold(hall)
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert house.valves.written() == pair(hall)
    assert house.stands_closed(hall)
    assert house.writer.not_held == ()
    assert await house.vt(hall, 0) is None
    assert await house.vt(hall, 0) is None
    assert house.writer.not_held == ()
    assert house.stands_closed(hall)


async def test_vt_closing_a_valve_it_closed_while_the_option_was_off_adds_no_reason(
    house: House,
) -> None:
    hall = house.add_room("hall")
    await house.burning()
    assert house.control is not None
    house.control.wanted.hold_last_valves = False
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None  # closed, and nothing kept while the option is off
    assert house.writer.not_held == ()
    house.control.wanted.hold_last_valves = True
    assert await house.vt(hall, 0) is None  # once more, with the option on: the valve is closed
    assert house.writer.not_held == ()
    closed_by_vt(house, hall)


async def test_a_closing_of_an_open_valve_that_does_not_fit_is_still_told_as_ever(
    house: House,
) -> None:
    """The counterpart: what VT closes while it stands open keeps its reason."""
    hall = house.add_room("hall")
    await house.burning()
    hall.mode = "off"
    await house.step()
    assert await house.vt(hall, 0) is None
    assert [one.cause for one in house.writer.not_held] == [Cause.ROOM_OFF]
