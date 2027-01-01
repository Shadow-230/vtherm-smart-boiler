"""W9 (``plan-w61-enough-flow.md`` R35, R38 to R40, "Settled while building" 34, 38 and 39): the end
of every note of a valve the plugin held open. A thermostat that regulates the valve no more, a
valve that does not close in 10 minutes, one that is gone, and no control that could tell it: where
the plugin cannot make sure of the valve, a notice names it. Written from the plan, not from the
code; the rest of the writer is tried in ``test_valve_writer.py``.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.core import HomeAssistant, State, StateMachine
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_fire_time_changed

from .harness import FakeZones, FakeZoneThermostat
from .valve_writer_house import (
    MINUTE,
    OPEN,
    SETTLED_S,
    House,
    Room,
    Valves,
    build,
    finished,
    running,
    settle,
    tear_down,
    vt_may_hold,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

NAME = "Hall radiator"  # the valve's own name in Home Assistant
NEW, NEW_CLOSING = "number.new_valve_opening", "number.new_valve_closing"


@pytest.fixture(autouse=True)
def _vt_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    vt_may_hold(monkeypatch)


@pytest.fixture
async def house(
    hass: HomeAssistant, freezer: Any, zones: FakeZones, hass_storage: dict[str, Any]
) -> AsyncIterator[House]:
    built = await build(hass, freezer, zones, Valves(hass), hass_storage)
    yield built
    await tear_down(built)


@pytest.fixture
async def plugin(
    hass: HomeAssistant, freezer: Any, zones: FakeZones, hass_storage: dict[str, Any]
) -> AsyncIterator[House]:
    """The plugin's entry set up in Home Assistant, a hall with one named valve, held open. The
    valve has no radio link: whatever it is told, it stays open."""
    house = await running(hass, freezer, zones, Valves(hass), hass_storage)
    hall = named_hall(house)
    await house.burning()
    await house.hold(hall)
    deafen(house, hall)
    yield house
    await house.valves.falls_silent()
    assert house.valves.wrong == []


def named_hall(house: House, **room: Any) -> Room:
    return house.add_room("hall", attributes={"friendly_name": NAME}, **room)


def deafen(house: House, room: Room) -> None:
    house.valves.deaf = {room.valve, str(room.closing)}


def notices(hass: HomeAssistant) -> list[ir.IssueEntry]:
    """The notices that a valve may have been left open."""
    return [
        issue
        for issue in ir.async_get(hass).issues.values()
        if issue.translation_key == "held_valve_left" and issue.active
    ]


def words(issue: ir.IssueEntry) -> dict[str, str]:
    return dict(issue.translation_placeholders or {})


def dismiss(hass: HomeAssistant) -> None:
    """What Home Assistant does once the user has confirmed the notice."""
    for issue in notices(hass):
        ir.async_delete_issue(hass, issue.domain, issue.issue_id)


async def closing_deaf(house: House, **room: Any) -> Room:
    """The hold is over and the plugin closes the valve, which has no radio link."""
    hall = named_hall(house, **room)
    await house.burning()
    await house.hold(hall)
    deafen(house, hall)
    await house.pump_stops()
    assert house.shown(hall.valve).state == "closing"
    return hall


async def left_open(house: House) -> Room:
    """Home Assistant fell in a hold: the valve open, its note on the disk, VT not up yet."""
    hall = named_hall(house)
    await house.burning()
    await house.hold(hall)
    await house.crash()
    house.boiler_stops(pump=False)
    return hall


# --- a thermostat that regulates the noted valve no more ----------------------------------------

DRIVES_NO_MORE = pytest.mark.parametrize(
    "settings",
    [
        pytest.param(
            {
                "thermostat_type": "thermostat_over_switch",
                "underlying_entity_ids": ["switch.hall_relay"],
                "auto_regulation_mode": None,
                "opening_degree_entity_ids": None,
                "closing_degree_entity_ids": None,
            },
            id="a_relay_now",
        ),
        pytest.param({"auto_regulation_mode": "auto_regulation_strong"}, id="the_heads_own"),
        pytest.param(
            {
                "opening_degree_entity_ids": [NEW],
                "closing_degree_entity_ids": [NEW_CLOSING],
            },
            id="another_valve",
        ),
    ],
)


async def changed_in_vt(
    house: House, room: Room, settings: dict[str, Any], *, share: float = 0.5
) -> None:
    """The user changes the thermostat in VT, which reloads it: gone, then started anew."""
    house.valves.add(NEW, OPEN)
    house.valves.add(NEW_CLOSING, 100.0 - OPEN)
    if room.key in house.zones.managers:
        house.vt_reloads(room)
    house.zones.configure(room.key, **settings)
    await house.vt_starts(room, share=share)


@DRIVES_NO_MORE
async def test_a_thermostat_changed_in_the_closing_ends_it_and_the_valve_is_named(
    house: House, settings: dict[str, Any]
) -> None:
    """The valve does not obey, and the user gives the room a relay, the head's own regulation or
    another valve. The room takes heat by other ways now, so it is held no longer and calls at
    once. The old valve is no more the plugin's to write, also once its radio is back: a notice
    names it."""
    hall = await closing_deaf(house)
    assert house.writer.held_rooms == {hall.entity}
    await changed_in_vt(house, hall, settings)
    assert house.writer.held_rooms == frozenset()
    house.valves.ours.clear()
    await house.later(20)
    assert house.writer.held_valves == frozenset()
    [notice] = notices(house.hass)
    assert words(notice) == {"room": "fake hall", "valve": NAME, "opening": f"{OPEN:g}"}
    house.valves.deaf.clear()
    await house.later(35 * MINUTE, 60)
    assert house.valves.ours == []
    assert house.stored() == []
    assert len(notices(house.hass)) == 1  # it still reads open


@DRIVES_NO_MORE
@pytest.mark.parametrize("radio", ["there", "away"])
async def test_a_thermostat_changed_while_the_plugin_was_down_keeps_it_off_the_valve(
    house: House, settings: dict[str, Any], radio: str
) -> None:
    """Home Assistant fell in a hold, and VT comes up with the room changed: the old note writes
    nothing, whether the valve can be read or its radio comes back later; a notice names it."""
    hall = await left_open(house)
    if radio == "away":
        house.valves.reads(hall.valve, "unavailable")
    await changed_in_vt(house, hall, settings, share=0.0)
    await house.later(20)
    assert house.writer.held_valves == frozenset()
    assert len(notices(house.hass)) == 1
    house.valves.reads(hall.valve, OPEN)
    await house.later(12 * MINUTE, 60)
    assert house.valves.ours == []
    assert house.stored() == []


@pytest.mark.parametrize("when", ["in_the_closing", "after_a_crash"])
async def test_a_thermostat_changed_as_the_valve_reads_closed_leaves_nothing_to_tell(
    house: House, when: str
) -> None:
    """The same, but the valve is shut by then: the note goes and no notice comes."""
    hall = await (closing_deaf(house) if when == "in_the_closing" else left_open(house))
    house.valves.reads(hall.valve, 0)
    house.valves.reads(str(hall.closing), 100)
    await changed_in_vt(house, hall, {"auto_regulation_mode": "auto_regulation_strong"})
    house.valves.ours.clear()
    await house.later(3 * MINUTE, 30)
    assert house.writer.held_valves == frozenset()
    assert house.stored() == []
    assert notices(house.hass) == []
    assert house.valves.ours == []


async def swapped_in_vt(house: House, hall: Room) -> None:
    """A second room, the bath, and the two rooms' valves swapped in VT."""
    bath = house.add_room("bath")
    for room, other in ((hall, bath), (bath, hall)):
        opening, closing = other.valves[0]
        if room.key in house.zones.managers:
            house.vt_reloads(room)
        house.zones.configure(
            room.key, opening_degree_entity_ids=[opening], closing_degree_entity_ids=[closing]
        )
    for room in (bath, hall):
        await house.vt_starts(room, share=0.5)


@pytest.mark.parametrize("when", ["in_the_closing", "after_a_crash"])
async def test_two_rooms_whose_valves_were_swapped_in_vt_get_no_notice(
    house: House, when: str
) -> None:
    """The user finds the heads of two rooms mixed up and swaps them in VT. The noted valve is the
    bath's now: VT moves it there, so the plugin neither writes it nor tells anything."""
    hall = await (closing_deaf(house) if when == "in_the_closing" else left_open(house))
    await swapped_in_vt(house, hall)
    house.valves.ours.clear()
    house.valves.deaf.clear()
    await house.later(12 * MINUTE, 60)
    assert house.valves.ours == []
    assert house.valves.value(hall.valve) == OPEN
    assert house.writer.held_valves == frozenset()
    assert notices(house.hass) == []


async def test_a_thermostat_changed_between_the_two_writings_stops_the_second(
    house: House,
) -> None:
    """The opening entity's writing is on its way for 4 seconds, and within them VT comes back with
    another valve for the room: the closing entity is not written any more."""
    hall = named_hall(house)
    await house.burning()
    await house.hold(hall)
    house.valves.slow = {hall.valve: 4.0}
    house.boiler_stops(pump=False)
    await house.until(lambda: bool(house.valves.ours), 90)
    await changed_in_vt(house, hall, {"opening_degree_entity_ids": [NEW]})
    await house.later(5 * MINUTE, 5)
    assert house.valves.written() == [(hall.valve, 0)]
    assert house.writer.held_valves == frozenset()


async def test_a_thermostat_not_started_yet_says_nothing_of_its_valves(house: House) -> None:
    """After the crash VT has made the thermostat, with another valve, but not started it: nothing
    is decided by it. Once started it counts."""
    hall = await left_open(house)
    del house.rooms["hall"]  # from here on nothing but the thermostat's being there is shown
    house.zones.last.pop("hall", None)
    house.zones.configure("hall", opening_degree_entity_ids=[NEW])
    house.zones.hand("hall")
    await house.later(3 * MINUTE, 30)
    assert house.writer.held_valves == {hall.valve}
    assert notices(house.hass) == []
    assert house.valves.ours == []
    house.rooms["hall"] = hall
    await house.later(20)
    assert house.writer.held_valves == frozenset()
    assert len(notices(house.hass)) == 1


def _fails(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(self: FakeZoneThermostat) -> Any:
        raise RuntimeError("the settings cannot be read")

    monkeypatch.setattr(FakeZoneThermostat, "entry_infos", property(boom))


def _no_settings(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeZoneThermostat, "entry_infos", property(lambda self: None))


def _set(**settings: Any) -> Callable[[House, pytest.MonkeyPatch], None]:
    return lambda house, monkeypatch: house.zones.configure("hall", **settings)


def _gone(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    house.zones.stop("hall")


@pytest.mark.parametrize(
    "breaks",
    [
        pytest.param(_fails, id="the_settings_raise"),
        pytest.param(_no_settings, id="no_settings"),
        pytest.param(_set(thermostat_type=None), id="no_kind"),
        pytest.param(_set(thermostat_type=5), id="a_kind_that_is_no_text"),
        pytest.param(_set(opening_degree_entity_ids=None), id="no_valves"),
        pytest.param(_set(opening_degree_entity_ids=[]), id="an_empty_list"),
        pytest.param(_set(opening_degree_entity_ids=7), id="valves_that_are_no_list"),
        pytest.param(_set(opening_degree_entity_ids=["hall", None]), id="items_that_are_none"),
        pytest.param(_gone, id="gone_for_good"),
    ],
)
async def test_a_thermostat_that_cannot_be_read_stops_no_closing(
    house: House,
    monkeypatch: pytest.MonkeyPatch,
    breaks: Callable[[House, pytest.MonkeyPatch], None],
) -> None:
    """In the closing VT's settings of the room cannot be used, or the room leaves VT: that is no
    word on the valve. The closing goes on, and shuts it once its radio is back; no notice."""
    hall = await closing_deaf(house)
    breaks(house, monkeypatch)
    await house.later(2 * MINUTE, 30)
    assert hall.valve in house.writer.held_valves
    assert notices(house.hass) == []
    house.valves.deaf.clear()
    await house.later(7 * MINUTE, 30)
    assert house.stands_closed(hall)
    assert house.writer.held_valves == frozenset()
    assert notices(house.hass) == []


# --- a valve that does not close in 10 minutes --------------------------------------------------


async def test_a_closing_stuck_for_10_minutes_lets_the_room_call_again(house: House) -> None:
    """For 10 minutes the room with the valve being closed counts as held, so no boiler starts for
    it alone. From then on the valve is the alarm's: the room counts as any other and the sensor
    "Valve held open" leaves it out. The plugin goes on telling the valve to close, the limit of
    open valves still counts it for nothing, and no notice comes beside the alarm."""
    hall = await closing_deaf(house)

    def counts_as_held() -> bool:
        [zone] = [z for z in house.coordinator.link.zones() if z.zone_id == hall.entity]
        return zone.valve_held

    await house.later(8 * MINUTE, 30)
    assert house.writer.held_rooms == {hall.entity}
    assert [one.valve for one in house.writer.shown.for_pump] == [hall.valve]
    assert counts_as_held()
    await house.later(2.5 * MINUTE, 30)
    assert house.writer.held_rooms == frozenset()
    assert house.writer.shown.for_pump == ()
    assert not counts_as_held()
    assert house.writer.held_valves == {hall.valve}
    told = house.shown(hall.valve)
    assert (told.room_id, told.state, told.stuck) == (hall.entity, "closing", True)
    written = len(house.valves.ours)
    await house.later(21 * MINUTE, 60)
    assert house.valves.written()[written:] == [(hall.valve, 0), (hall.closing, 100)]
    assert notices(house.hass) == []


# --- no control that would tell the alarm -------------------------------------------------------


async def stuck_untold(house: House, *, control: bool) -> Room:
    """After a crash the valve does not close, and no control tells the writer anything: the entry
    has none (``control`` false), or its unit only hands the boiler back. The notice is up."""
    hall = await left_open(house)
    deafen(house, hall)
    house.tells = False
    if not control:
        house.coordinator.control = None
        house.control = None
    await house.vt_starts(hall, share=0.0)
    await house.later(9 * MINUTE, 30)
    assert notices(house.hass) == []  # not yet: a slow valve is none that failed
    await house.later(3 * MINUTE, 30)
    return hall


@pytest.mark.parametrize("control", [False, True], ids=["no_control", "only_hands_back"])
async def test_without_control_a_valve_that_does_not_close_is_told_once(
    house: House, control: bool
) -> None:
    """Nobody would tell the alarm, so a notice does, once: dismissed by the user it does not come
    back in this run. The closing goes on and shuts the valve once its radio is back."""
    hall = await stuck_untold(house, control=control)
    [notice] = notices(house.hass)
    assert words(notice) == {"room": "fake hall", "valve": NAME, "opening": f"{OPEN:g}"}
    dismiss(house.hass)
    await house.later(25 * MINUTE, 60)
    assert notices(house.hass) == []
    assert hall.valve in house.writer.held_valves
    house.valves.deaf.clear()
    await house.later(33 * MINUTE, 60)
    assert house.stands_closed(hall)


@pytest.mark.parametrize("ends", ["shut", "vt_opens"])
async def test_the_notice_goes_once_the_valve_is_shut_or_vt_opens_it(
    house: House, ends: str
) -> None:
    """The user closes the valve by hand, or the room turns cold and VT opens it: nothing is left
    to tell."""
    hall = await stuck_untold(house, control=False)
    assert len(notices(house.hass)) == 1
    if ends == "shut":
        house.valves.reads(hall.valve, 0)
        house.valves.reads(str(hall.closing), 100)
    else:
        assert await house.vt(hall, 60) is None
    await house.later(90, 30)
    assert notices(house.hass) == []
    assert house.writer.held_valves == frozenset()


async def test_the_notice_goes_once_another_room_has_the_valve(house: House) -> None:
    """The notice is up, and the user finds the heads mixed up and swaps the rooms' valves in VT:
    VT moves that valve for the bath now, so nothing is left for the user to close."""
    hall = await stuck_untold(house, control=False)
    assert len(notices(house.hass)) == 1
    await swapped_in_vt(house, hall)
    await house.later(3 * MINUTE, 30)
    assert house.writer.held_valves == frozenset()
    assert notices(house.hass) == []


async def test_a_notice_from_before_the_start_stays_until_the_valve_is_shut(house: House) -> None:
    """The notice is up as Home Assistant restarts, and the valve still reads open: the notice is
    not taken back for a start alone. The valve shut, it goes."""
    hall = await stuck_untold(house, control=False)
    await house.crash()
    await house.later(3 * MINUTE, 30)
    assert len(notices(house.hass)) == 1
    house.valves.deaf.clear()
    await house.vt_starts(hall, share=0.0)
    await house.later(SETTLED_S, 30)
    assert house.stands_closed(hall)
    assert notices(house.hass) == []


async def test_the_next_run_tells_a_valve_still_open_again(house: House) -> None:
    """The user dismissed the notice, and after the next start the valve still does not close: that
    run tells it once more."""
    hall = await stuck_untold(house, control=False)
    dismiss(house.hass)
    await house.crash()
    await house.vt_starts(hall, share=0.0)
    await house.later(12 * MINUTE, 30)
    assert len(notices(house.hass)) == 1


# --- a valve that is gone -----------------------------------------------------------------------


@pytest.mark.parametrize("seen", [True, False], ids=["seen_in_this_run", "never_seen"])
async def test_a_valve_gone_for_10_minutes_is_told_as_its_note_goes(
    house: House, seen: bool
) -> None:
    """The head is taken out of Home Assistant before it was closed: after 10 minutes the plugin
    gives it up and says so, by the last name it had — renamed meanwhile, by the newer one — and
    the opening it was held at. A valve this run has never seen has no name but its entity."""
    if seen:
        hall = await closing_deaf(house)
        house.valves.add(hall.valve, OPEN, friendly_name="Hall head")
        await house.later(10)
    else:
        hall = await left_open(house)
    for entity in hall.valves[0]:
        house.hass.states.async_remove(str(entity))
    if not seen:
        await house.crash()
    await house.later(9 * MINUTE, 30)
    assert notices(house.hass) == []
    assert hall.valve in house.writer.held_valves
    await house.later(2 * MINUTE, 30)
    [notice] = notices(house.hass)
    assert words(notice)["valve"] == ("Hall head" if seen else hall.valve)
    assert words(notice)["opening"] == f"{OPEN:g}"
    assert house.writer.held_valves == frozenset()
    await house.later(2)
    assert house.stored() == []


# --- the notice itself --------------------------------------------------------------------------


async def ends(house: House, how: str) -> None:
    """The entry is removed or disabled in a hold; its valve has no radio link."""
    entries, entry_id = house.hass.config_entries, house.coordinator.config_entry.entry_id
    work = (
        entries.async_remove(entry_id)
        if how == "removed"
        else entries.async_set_disabled_by(entry_id, ConfigEntryDisabler.USER)
    )
    await finished(house.hass, house.freezer, work)
    assert len(notices(house.hass)) == 1


async def passes(house: House, seconds: float) -> None:
    """Time goes on with the plugin's entry no longer running."""
    for _ in range(int(seconds // 10)):
        house.freezer.tick(timedelta(seconds=10))
        async_fire_time_changed(house.hass)
        await settle()


HOW = pytest.mark.parametrize("how", ["removed", "disabled"])


@HOW
async def test_the_notice_is_confirmed_and_only_goes(plugin: House, how: str) -> None:
    """The user submits the notice in Home Assistant, the entry gone or disabled: it goes, nothing
    is written and nothing crashes."""
    assert await async_setup_component(plugin.hass, "repairs", {})
    await plugin.hass.async_block_till_done()
    await ends(plugin, how)
    [notice] = notices(plugin.hass)
    assert notice.is_fixable
    assert notice.is_persistent
    written = plugin.valves.written()
    flows = plugin.hass.data["repairs"]["flow_manager"]
    shown = await flows.async_init(notice.domain, data={"issue_id": notice.issue_id})
    assert (shown["type"], shown["step_id"]) == ("form", "confirm")
    assert shown["description_placeholders"] == words(notice)
    done = await flows.async_configure(shown["flow_id"], {})
    assert done["type"] == "create_entry"
    await settle()
    assert notices(plugin.hass) == []
    await passes(plugin, 130)
    assert notices(plugin.hass) == []
    assert plugin.valves.written() == written


@HOW
@pytest.mark.parametrize("late", [True, False], ids=["closes_late", "stays_open"])
async def test_two_minutes_after_the_end_the_valve_is_looked_at_once_more(
    plugin: House, how: str, late: bool
) -> None:
    """A battery valve closes as it was told but reports it only half a minute later, when the
    entry is gone: its notice is taken back. One still open keeps its notice."""
    hall = plugin.rooms["hall"]
    await ends(plugin, how)
    [notice] = notices(plugin.hass)
    assert words(notice) == {"room": "fake hall", "valve": NAME, "opening": f"{OPEN:g}"}
    await passes(plugin, 30)
    if late:
        plugin.valves.reads(hall.valve, 0)
        plugin.valves.reads(str(hall.closing), 100)
    await passes(plugin, 110)
    assert len(notices(plugin.hass)) == (not late)


@HOW
async def test_the_end_tells_nothing_of_a_valve_another_room_has_now(
    plugin: House, how: str
) -> None:
    """The rooms' valves are swapped in VT, and the user ends the plugin in the same moment, before
    it looked again: VT moves the valve for the bath now, so no notice asks to close it."""
    await swapped_in_vt(plugin, plugin.rooms["hall"])
    entries, entry_id = plugin.hass.config_entries, plugin.coordinator.config_entry.entry_id
    work = (
        entries.async_remove(entry_id)
        if how == "removed"
        else entries.async_set_disabled_by(entry_id, ConfigEntryDisabler.USER)
    )
    await finished(plugin.hass, plugin.freezer, work)
    assert notices(plugin.hass) == []


async def test_a_look_that_fails_is_only_logged(
    plugin: House, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The valve cannot be read at the second look: the notice stays, the log says why."""
    hall = plugin.rooms["hall"]
    await ends(plugin, "removed")
    get = StateMachine.get

    def broken(self: StateMachine, entity_id: str) -> State | None:
        if entity_id == hall.valve:
            raise RuntimeError("the valve cannot be read")
        return get(self, entity_id)

    caplog.clear()
    with caplog.at_level(logging.ERROR), monkeypatch.context() as failing:
        failing.setattr(StateMachine, "get", broken)
        await passes(plugin, 130)
    assert len(notices(plugin.hass)) == 1
    assert [
        record
        for record in caplog.records
        if "vtherm_smart_boiler" in record.name and hall.valve in record.getMessage()
    ]
    caplog.clear()


@pytest.mark.parametrize("name", [None, "", 5], ids=["none", "empty", "no_text"])
async def test_a_notice_without_names_names_the_entities(plugin: House, name: Any) -> None:
    """Neither the valve nor the room has a name of its own: the notice says the name Home Assistant
    makes of the valve's entity and the thermostat's entity, never nothing."""
    hall = plugin.rooms["hall"]
    plugin.zones.thermostats["hall"].name = name
    plugin.valves.add(hall.valve, OPEN, friendly_name="")
    await ends(plugin, "disabled")
    [notice] = notices(plugin.hass)
    assert words(notice) == {
        "room": hall.entity,
        "valve": "hall valve opening",
        "opening": f"{OPEN:g}",
    }


# --- an opening already below VT's closed value -------------------------------------------------


@pytest.mark.parametrize(
    ("stands", "written"),
    [
        pytest.param(50.0, [90.0], id="closing_entity_left_open"),
        pytest.param(97.0, [], id="closing_entity_shut_further"),
    ],
)
async def test_a_valve_shut_further_than_vt_closes_it_is_opened_by_neither_entity(
    house: House, stands: float, written: list[float]
) -> None:
    """VT closes this valve to 10 %, and somebody has shut it to 5: written 10 it would open. Only
    its closing entity is brought to 90, and not where that one is shut further already. The valve
    is shut, so the note goes with no alarm and no notice."""
    hall = named_hall(house, max_closing=90)
    await house.burning()
    await house.hold(hall)
    house.valves.reads(hall.valve, 5)
    house.valves.reads(str(hall.closing), stands)
    await house.pump_stops()
    await house.later(SETTLED_S)
    assert house.valves.written() == [(hall.closing, value) for value in written]
    assert house.valves.value(hall.valve) == 5
    assert house.writer.shown.valves == ()
    assert house.stored() == []
    assert notices(house.hass) == []
