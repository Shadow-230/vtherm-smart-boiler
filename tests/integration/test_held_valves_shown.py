"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R39, R41; contract
``research/2026-12-31-plan-w61/contract-w9-2.md``, section 4, and ``contract-w9-3.md``, section 2):
what the owner sees of the valves the plugin holds open for the boiler's pump — the sensor "Valve
held open", the alarm "A held valve did not close" with its two repairs, and the journal.

Written from the plan and the contract, not from the code. The writer of valves is a stand-in
(``held_valves_support.py``) that shows what a test gives it. Everything here only tells: no test
may find a command, a hand-back or a latch that comes of it.
"""

# The fixtures are imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
from custom_components.vtherm_smart_boiler.const import DOMAIN, journal_store_key
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import HeldValve, HoldEvent
from custom_components.vtherm_smart_boiler.websocket_api import journal_view

from .harness import restart_entry
from .held_valves_support import (
    NOT_CLOSED_ISSUE,
    SHUT_LATE_ISSUE,
    VALVE_ALARM,
    StandInWriter,
    head_room,
    hold,
    holding_house,
    release,
    stand_in,  # noqa: F401
    vt14,  # noqa: F401
    vt_holds,
    writer,
)
from .test_control import (  # the fixtures come with them
    FakeNumber,
    FakeRelay,
    Rig,
    held_entity,
    low_setpoint_off,  # noqa: F401
    options,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
    set_up,
    taken_with,
    without_control,
)
from .valve_guard_house import MINUTE, PATHS, House, asking

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "stand_in")

both_paths = pytest.mark.parametrize("path", PATHS)
STEP = 10.0
SENSOR = "valve_held"
LANGUAGES = ("en", "pl")
COMPONENT = Path(coordinator_module.__file__).parent
# What may end a hold (``core.valve_hold.Cause``): those a closing is refused for, as it never
# began, are none.
NEVER_BEGAN = {
    Cause.NOT_REGULATION,
    Cause.NOT_CLOSING,
    Cause.STILL_CLOSING,
    Cause.FIRST_WRITING,
    Cause.NO_READING,
    Cause.OUT_OF_RANGE,
    Cause.NEARLY_SHUT,
    Cause.NO_RUN,
}
ENDS = [cause for cause in Cause if cause not in NEVER_BEGAN]


def now(rig: Rig) -> float:
    return float(rig.freezer.time_to_freeze.timestamp())


async def open_rooms(
    rig: Rig, path: str = "water", relay: FakeRelay | None = None, **settings: Any
) -> House:
    """Two rooms on heads whose valves VT regulates, the living room calling, control heating."""
    head_room(rig, "living")
    head_room(rig, "bath", 30, asks=False)
    rig.zones.set_helper("on")
    house = await holding_house(rig, path, relay, **settings)
    await house.run(3 * STEP)
    return house


def sensor(rig: Rig) -> Any:
    return rig.state("binary_sensor", SENSOR)


def alarm(rig: Rig) -> Any:
    return rig.state("binary_sensor", VALVE_ALARM)


def called(rig: Rig, valve: str) -> str:
    """A valve's name as Home Assistant shows it: what the owner reads, as in the lock's alarm."""
    state = rig.hass.states.get(valve)
    assert state is not None
    assert state.name != valve
    return state.name


def placeholders(issue: ir.IssueEntry | None) -> dict[str, str]:
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    return dict(issue.translation_placeholders or {})


# --- the sensor "Valve held open" --------------------------------------------------------------


@pytest.mark.parametrize(
    ("option", "new_enough", "there"),
    [(True, True, True), (False, True, False), (True, False, False), ("on", True, False)],
    ids=["on", "off", "vt_13", "a_word"],
)
async def test_the_sensor_and_the_alarm_are_made_only_where_valves_can_be_held(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, option: Any, new_enough: bool, there: bool
) -> None:
    """A house where no valve can be held — the option off, VT too old, junk in the settings — has
    no new entity at all."""
    vt_holds(monkeypatch, new_enough)
    house = await open_rooms(rig, hold_last_valves=option)
    assert house.has(SENSOR) is there
    assert house.has(VALVE_ALARM) is there
    assert house.has("heating_held") is there  # with no other hold of the plugin's on


async def test_the_sensor_is_off_with_nothing_held(rig: Rig, vt14: None) -> None:
    await open_rooms(rig)
    state = sensor(rig)
    assert state.state == "off"
    assert state.attributes["rooms"] == []
    assert state.attributes["valves"] == []
    assert state.attributes["since"] is None


async def test_the_sensor_names_the_held_valve_its_room_and_since_when(
    rig: Rig, vt14: None
) -> None:
    """A valve is held: the sensor is on and says which, in which room and since when; closed, it is
    off again and names nothing."""
    house = await open_rooms(rig)
    began = now(rig)
    valve = hold(rig)
    await house.run(2 * STEP)
    state = sensor(rig)
    assert state.state == "on"
    assert state.attributes["rooms"] == ["fake living"]
    assert state.attributes["valves"] == [called(rig, valve)]
    since = state.attributes["since"]
    told = datetime.fromisoformat(since) if isinstance(since, str) else since
    assert told.timestamp() == pytest.approx(began, abs=1.0)
    release(rig)
    await house.run(STEP)
    state = sensor(rig)
    assert (state.state, state.attributes["rooms"], state.attributes["valves"]) == ("off", [], [])


@pytest.mark.parametrize(("note", "shown"), [("held", "on"), ("closing", "on"), ("left", "off")])
async def test_the_sensor_by_the_state_of_the_note(
    rig: Rig, vt14: None, note: Any, shown: str
) -> None:
    """Held open or being closed: on. Left by an earlier run and not judged yet: nobody holds it
    now, so off."""
    house = await open_rooms(rig)
    hold(rig, state=note)
    await house.run(STEP)
    assert sensor(rig).state == shown


async def test_two_held_valves_are_both_named(rig: Rig, vt14: None) -> None:
    """Two rooms closed in the same minute and both are held: both are named, since the first."""
    house = await open_rooms(rig)
    began = now(rig)
    living = hold(rig)
    await house.run(3 * STEP)
    bath = hold(rig, "bath")
    await house.run(STEP)
    state = sensor(rig)
    assert set(state.attributes["rooms"]) == {"fake living", "fake bath"}
    assert set(state.attributes["valves"]) == {called(rig, living), called(rig, bath)}
    since = state.attributes["since"]
    told = datetime.fromisoformat(since) if isinstance(since, str) else since
    assert told.timestamp() == pytest.approx(began, abs=1.0)


async def test_the_sensor_goes_on_telling_with_control_switched_off(rig: Rig, vt14: None) -> None:
    """Control is switched off while a valve is still being closed: the plugin is at work on it, and
    the sensor says so."""
    house = await open_rooms(rig)
    hold(rig, state="closing", cause=Cause.NO_CONTROL)
    await rig.switch(False)
    await house.run(STEP)
    assert sensor(rig).state == "on"
    release(rig)
    await house.run(STEP)
    assert sensor(rig).state == "off"


async def test_the_sensor_and_the_alarm_are_unavailable_once_the_plugin_stops(
    rig: Rig, vt14: None
) -> None:
    house = await open_rooms(rig)
    hold(rig)
    await house.run(STEP)
    held, problem = (rig.entity("binary_sensor", key) for key in (SENSOR, VALVE_ALARM))
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    for entity in (held, problem):
        state = rig.hass.states.get(entity)
        assert state is None or state.state == "unavailable"


# --- the alarm and its repairs -----------------------------------------------------------------


@both_paths
async def test_a_valve_that_does_not_close_is_told_and_touches_nothing(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """A radiator head has lost its battery and stays open: the alarm is on and a repair names the
    room and the valve. Heating goes on as before — no hand-back, no latch, no blocker —, and both
    are gone by themselves once it has closed."""
    house = await open_rooms(rig, path, relay)
    asking(rig, "living")
    assert alarm(rig).state == "off"
    assert alarm(rig).attributes["device_class"] == "problem"
    sent = house.mark()
    valve = hold(rig, "bath", state="closing", cause=Cause.PUMP_STOPPED, stuck=True)
    steps = await house.run(10 * MINUTE, step=30)
    assert alarm(rig).state == "on"
    shown = placeholders(house.issue(NOT_CLOSED_ISSUE))
    assert "fake bath" in shown["rooms"]
    assert shown["valves"] == called(rig, valve)
    assert house.issue(SHUT_LATE_ISSUE) is None
    assert all(step.heats for step in steps)
    assert {step.mode for step in steps} == {"heating"}
    assert house.control_state().attributes["blockers"] == []
    assert ("ch", False) not in house.record()[sent:]
    assert False not in house.record()[sent:]
    release(rig, "bath")
    await house.run(STEP)
    assert alarm(rig).state == "off"
    assert house.issue(NOT_CLOSED_ISSUE) is None
    assert house.heats()


async def test_a_valve_being_closed_in_time_is_no_alarm(rig: Rig, vt14: None) -> None:
    """Every hold ends with a closing of some minutes: nothing to tell."""
    house = await open_rooms(rig)
    hold(rig, "bath", state="closing", cause=Cause.TIME_UP)
    await house.run(5 * MINUTE)
    assert alarm(rig).state == "off"
    assert house.issue(NOT_CLOSED_ISSUE) is None


async def test_a_valve_shut_late_has_a_repair_of_its_own(rig: Rig, vt14: None) -> None:
    """A late command of the plugin's shut a valve VT had opened: the room may stay cold, which is
    another thing than a radiator that stays warm, so it is told in its own words."""
    house = await open_rooms(rig)
    valve = rig.zones.thermostats["bath"].settings["opening_degree_entity_ids"][0]
    writer(rig).shut_by_us = ((rig.zones.entities["bath"], valve),)
    await house.run(STEP)
    assert alarm(rig).state == "on"
    shown = placeholders(house.issue(SHUT_LATE_ISSUE))
    assert "fake bath" in shown["rooms"]
    assert shown["valves"] == called(rig, valve)
    assert house.issue(NOT_CLOSED_ISSUE) is None
    writer(rig).shut_by_us = ()
    await house.run(STEP)
    assert alarm(rig).state == "off"
    assert house.issue(SHUT_LATE_ISSUE) is None


async def test_both_troubles_at_once_have_both_repairs_and_end_apart(rig: Rig, vt14: None) -> None:
    """One valve did not close and another was shut late: two repairs, one alarm, which stays on
    until the last of them is over."""
    house = await open_rooms(rig)
    living = hold(rig, "living", state="closing", stuck=True)
    bath = rig.zones.thermostats["bath"].settings["opening_degree_entity_ids"][0]
    writer(rig).shut_by_us = ((rig.zones.entities["bath"], bath),)
    await house.run(STEP)
    not_closed = placeholders(house.issue(NOT_CLOSED_ISSUE))
    shut_late = placeholders(house.issue(SHUT_LATE_ISSUE))
    assert not_closed["valves"] == called(rig, living)
    assert shut_late["valves"] == called(rig, bath)
    release(rig, "living")
    await house.run(STEP)
    assert house.issue(NOT_CLOSED_ISSUE) is None
    assert house.issue(SHUT_LATE_ISSUE) is not None
    assert alarm(rig).state == "on"
    writer(rig).shut_by_us = ()
    await house.run(STEP)
    assert alarm(rig).state == "off"


async def test_two_valves_that_do_not_close_are_named_in_one_repair(rig: Rig, vt14: None) -> None:
    """A second valve joins the first: the same repair now names both; one closes: one is left."""
    house = await open_rooms(rig)
    living = hold(rig, "living", state="closing", stuck=True)
    await house.run(STEP)
    bath = hold(rig, "bath", state="closing", stuck=True)
    await house.run(STEP)
    shown = placeholders(house.issue(NOT_CLOSED_ISSUE))
    for name in ("fake living", "fake bath"):
        assert name in shown["rooms"]
    for valve in (living, bath):
        assert called(rig, valve) in shown["valves"]
    release(rig, "living")
    await house.run(STEP)
    shown = placeholders(house.issue(NOT_CLOSED_ISSUE))
    assert shown["valves"] == called(rig, bath)
    assert "fake living" not in shown["rooms"]


@both_paths
async def test_the_alarm_stands_and_ends_with_control_switched_off(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Control is off: the valve that did not close is still told, and its end is seen; the boiler,
    which is its thermostat's now, gets nothing."""
    house = await open_rooms(rig, path, relay)
    await rig.switch(False)
    await house.run(2 * STEP)
    sent = house.mark()
    hold(rig, "bath", state="closing", cause=Cause.NO_CONTROL, stuck=True)
    await house.run(2 * STEP)
    assert alarm(rig).state == "on"
    assert house.issue(NOT_CLOSED_ISSUE) is not None
    release(rig, "bath")
    await house.run(2 * STEP)
    assert alarm(rig).state == "off"
    assert house.issue(NOT_CLOSED_ISSUE) is None
    assert house.mark() == sent


async def test_the_alarm_lets_control_be_switched_on(rig: Rig, vt14: None) -> None:
    """Switching control on with the alarm standing works as ever: it blocks nothing."""
    house = await open_rooms(rig, on=False)
    hold(rig, "bath", state="closing", stuck=True)
    await house.run(2 * STEP)
    assert alarm(rig).state == "on"
    await rig.switch(True)
    asking(rig, "living")
    await house.run(3 * STEP)
    assert house.heats()
    assert house.control_state().state == "heating"


@pytest.mark.parametrize(("option", "new_enough"), [(False, True), (True, False)])
async def test_a_valve_an_earlier_run_left_open_is_told_with_the_option_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, option: bool, new_enough: bool
) -> None:
    """The option was switched off, or VT went back to 13, while a valve was held, and after the
    start it does not close: the alarm's entity is made for that note alone, without the sensor of
    valves held; it goes on and off as ever, with its repair."""
    vt_holds(monkeypatch, new_enough)
    head_room(rig, "living")
    valve = head_room(rig, "bath", 30, asks=False)
    left = HeldValve(rig.zones.entities["bath"], valve, "left", now(rig) - 3600, None, False)
    monkeypatch.setattr(StandInWriter, "earlier", (left,))
    rig.zones.set_helper("on")
    house = await holding_house(rig, hold_last_valves=option)
    await house.run(3 * STEP)
    assert house.has(VALVE_ALARM)
    assert not house.has(SENSOR)
    assert not house.has("heating_held")
    assert alarm(rig).state == "off"
    hold(rig, "bath", state="closing", stuck=True)
    await house.run(2 * STEP)
    assert alarm(rig).state == "on"
    assert placeholders(house.issue(NOT_CLOSED_ISSUE))["valves"] == called(rig, valve)
    release(rig, "bath")
    await house.run(2 * STEP)
    assert alarm(rig).state == "off"
    assert house.issue(NOT_CLOSED_ISSUE) is None


async def test_with_a_bypass_ticked_the_entities_are_there_and_off(rig: Rig, vt14: None) -> None:
    """The option is on and the house has a bypass: nothing is held, and the sensors say so rather
    than come and go with that tick."""

    def bypass(entry_options: dict[str, Any]) -> None:
        entry_options["boiler"]["bypass"] = True

    house = await open_rooms(rig, change=bypass)
    await house.run(MINUTE)
    assert sensor(rig).state == "off"
    assert alarm(rig).state == "off"
    assert house.has("heating_held")


@pytest.mark.usefixtures("low_setpoint_off")
async def test_an_entry_that_only_hands_back_tells_nothing_of_valves(
    rig: Rig, hass_storage: dict[str, Any], vt14: None
) -> None:
    """Control was removed from the settings with a hand-back still owed: the part that makes it
    tells the writer nothing, has no sensors of valves and raises no repair of them."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    number.set_available(False)  # the hand-back cannot be made yet
    valve = head_room(rig, "living")
    left = HeldValve(rig.zones.entities["living"], valve, "closing", now(rig), None, True)
    StandInWriter.earlier = (left,)
    try:
        state = {
            "controlling": True,
            "hand_back_pending": True,
            "taken_with": taken_with(rig, **held_entity(number)),
        }
        entry = MockConfigEntry(
            domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
        )
        entry.add_to_hass(rig.hass)
        seed_stores(hass_storage, entry, state, "0.2.2")
        await set_up(rig, entry)
        await rig.advance(MINUTE)
    finally:
        StandInWriter.earlier = ()
    assert entry.runtime_data.hand_back_unit is not None
    assert entry.runtime_data.control is None
    assert writer(rig).seen == []
    house = House(rig, "water")
    assert not house.has(SENSOR)
    assert not house.has(VALVE_ALARM)
    assert house.issue(NOT_CLOSED_ISSUE) is None
    assert number.writes == []


async def test_the_repairs_go_with_the_entry(rig: Rig, vt14: None) -> None:
    """The plugin is removed: no repair of these two is left behind with nobody to clear it."""
    house = await open_rooms(rig)
    hold(rig, "living", state="closing", stuck=True)
    valve = rig.zones.thermostats["bath"].settings["opening_degree_entity_ids"][0]
    writer(rig).shut_by_us = ((rig.zones.entities["bath"], valve),)
    await house.run(STEP)
    assert house.issue(NOT_CLOSED_ISSUE) is not None
    assert house.issue(SHUT_LATE_ISSUE) is not None
    assert rig.entry is not None
    await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert house.issue(NOT_CLOSED_ISSUE) is None
    assert house.issue(SHUT_LATE_ISSUE) is None


async def test_a_room_or_valve_that_is_gone_breaks_nothing(rig: Rig, vt14: None) -> None:
    """The thermostat and the valve of a note are no longer known to Home Assistant: the sensor, and
    after ten minutes the alarm, still tell of it, and control goes on."""
    house = await open_rooms(rig)
    writer(rig).hold("climate.gone", "number.gone_valve", "closing", since=now(rig))
    await house.run(2 * STEP)
    assert sensor(rig).state == "on"
    assert sensor(rig).attributes["valves"] == ["number.gone_valve"]
    writer(rig).hold("climate.gone", "number.gone_valve", "closing", since=now(rig), stuck=True)
    await house.run(2 * STEP)
    assert sensor(rig).state == "off"
    assert alarm(rig).state == "on"
    assert "number.gone_valve" in placeholders(house.issue(NOT_CLOSED_ISSUE))["valves"]
    assert house.heats()


@both_paths
async def test_a_valve_not_closed_in_ten_minutes_passes_from_the_sensor_to_the_alarm(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """The last valve is being closed and does not close. For ten minutes it counts as held: the
    sensor is on and the boiler does not burn for it. Then it is the alarm's: the sensor, which a
    room's regulation may use, is off, and VT's call stands again as in any house."""
    house = await open_rooms(rig, path, relay)
    hold(rig, state="closing", cause=Cause.PUMP_STOPPED)
    steps = await house.run(10 * MINUTE)
    assert not any(step.heats for step in steps[13:])
    assert (sensor(rig).state, alarm(rig).state) == ("on", "off")
    assert house.held().state == "on"
    hold(rig, state="closing", cause=Cause.PUMP_STOPPED, stuck=True)
    await house.run(2 * STEP)
    assert (sensor(rig).state, alarm(rig).state) == ("off", "on")
    assert sensor(rig).attributes["valves"] == []
    assert house.heats()
    assert house.held().state == "off"


async def test_the_limit_leaves_a_valve_that_did_not_close_out_of_its_sum(
    rig: Rig, vt14: None
) -> None:
    """With the limit of open valves on, a valve that should be shut and stands at 60 % is no open
    valve to count on, in the ten minutes and after them: the boiler does not start on it."""
    house = await open_rooms(rig, guard=True)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    before = control.status.guard.sum_pct
    hold(rig, state="closing", cause=Cause.PUMP_STOPPED)
    await house.run(5 * MINUTE)
    assert not house.heats()
    for stuck in (False, True):
        hold(rig, state="closing", cause=Cause.PUMP_STOPPED, stuck=stuck)
        steps = await house.run(5 * MINUTE)
        assert control.status.guard.sum_pct == pytest.approx(before - 60.0)
        assert not any(step.heats for step in steps)


# --- the journal -------------------------------------------------------------------------------


def entries(rig: Rig) -> list[dict[str, Any]]:
    """The journal as the page and the assistants read it."""
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    json.dumps(view, allow_nan=False)
    found: list[dict[str, Any]] = view["entries"]
    return found


def note(rig: Rig, begun: bool, cause: Cause | None, room: str = "living") -> dict[str, Any]:
    """The writer tells of a hold's start or end; the one entry it makes."""
    before = len(entries(rig))
    valve = rig.zones.thermostats[room].settings["opening_degree_entity_ids"][0]
    writer(rig).note(HoldEvent(rig.zones.entities[room], valve, begun, cause, now(rig)))
    added = entries(rig)[before:]
    assert len(added) == 1
    return added[0]


async def test_a_holds_start_and_end_are_two_entries_that_name_the_room(
    rig: Rig, vt14: None
) -> None:
    """The journal says when a valve began to be held, and when and why that ended; each entry names
    the room, not the valve, and bears the moment it happened."""
    house = await open_rooms(rig)
    start = note(rig, True, None)
    assert start["at"] == pytest.approx(now(rig), abs=1.0)
    await house.run(5 * MINUTE, step=30)
    end = note(rig, False, Cause.PUMP_STOPPED)
    assert end["at"] == pytest.approx(now(rig), abs=1.0)
    assert start["kind"] != end["kind"]
    assert "cause" not in start
    assert end["cause"] == Cause.PUMP_STOPPED.value
    valve = rig.zones.thermostats["living"].settings["opening_degree_entity_ids"][0]
    for entry in (start, end):
        assert rig.zones.entities["living"] in json.dumps(entry) or "fake living" in entry.values()
        assert valve not in json.dumps(entry)
        assert called(rig, valve) not in json.dumps(entry)


@pytest.mark.parametrize("cause", ENDS, ids=[str(cause) for cause in ENDS])
async def test_every_cause_that_ends_a_hold_is_kept(rig: Rig, vt14: None, cause: Cause) -> None:
    """Whatever ended the hold, the journal keeps that very cause, over a restart too."""
    await open_rooms(rig)
    note(rig, True, None)
    end = note(rig, False, cause)
    assert end["cause"] == cause.value
    await restart_entry(rig.hass, rig.entry)
    assert end in entries(rig)


async def test_two_rooms_holds_are_told_apart(rig: Rig, vt14: None) -> None:
    await open_rooms(rig)
    living = note(rig, True, None)
    bath = note(rig, True, None, "bath")
    assert living["kind"] == bath["kind"]
    assert "bath" in json.dumps(bath)
    assert "bath" not in json.dumps(living)


def tell(
    rig: Rig, begun: bool, cause: Cause | None = None, room: str = "living", valve: str = "a"
) -> list[dict[str, Any]]:
    """The writer tells of one valve of a room, held or let go; the entries that makes."""
    before = len(entries(rig))
    writer(rig).note(HoldEvent(rig.zones.entities[room], f"number.{valve}", begun, cause, now(rig)))
    return entries(rig)[before:]


async def test_two_valves_of_one_room_are_one_pair_in_the_journal(rig: Rig, vt14: None) -> None:
    """Two radiators of one room are held, the second two minutes after the first and let go the
    other way round: one start with the first, one end with the last, with that one's cause. Another
    room held meanwhile has a pair of its own."""
    house = await open_rooms(rig)
    [start] = tell(rig, True)
    await house.run(2 * MINUTE, step=30)
    assert tell(rig, True, valve="b") == []
    [other] = tell(rig, True, room="bath", valve="c")
    assert tell(rig, False, Cause.ROOM_OFF, valve="b") == []
    await house.run(2 * MINUTE, step=30)
    [end] = tell(rig, False, Cause.PUMP_STOPPED)
    assert end["at"] - start["at"] == pytest.approx(4 * MINUTE, abs=1.0)
    assert end["cause"] == Cause.PUMP_STOPPED.value
    [other_end] = tell(rig, False, Cause.TIME_UP, "bath", "c")
    assert other_end["cause"] == Cause.TIME_UP.value
    assert (other["kind"], other_end["kind"]) == (start["kind"], end["kind"])
    [again] = tell(rig, True, valve="b")  # the next hold of that room is told anew
    assert again["kind"] == start["kind"]


async def test_an_end_without_a_start_is_no_entry(rig: Rig, vt14: None) -> None:
    """Contradictory news — an end nobody saw begin, the same end twice, an end after a restart of
    the plugin — leaves no entry, and the next hold is told as ever."""
    await open_rooms(rig)
    assert tell(rig, False, Cause.TIME_UP) == []
    assert len(tell(rig, True)) == 1
    assert len(tell(rig, False, Cause.TIME_UP)) == 1
    assert tell(rig, False, Cause.TIME_UP) == []
    assert len(tell(rig, True)) == 1
    await restart_entry(rig.hass, rig.entry)
    assert tell(rig, False, Cause.TIME_UP) == []
    assert len(tell(rig, True)) == 1
    assert len(tell(rig, False, Cause.PUMP_STOPPED)) == 1


async def test_at_most_24_holds_a_day_are_told_across_a_restart(rig: Rig, vt14: None) -> None:
    """A house whose last valve is held every ten minutes: 24 pairs are told, all rooms together,
    and no more that day, neither starts nor ends, also after a restart. The 24th, told before the
    limit, gets its end; a day after the first ones holds are told again."""
    await open_rooms(rig)
    began = now(rig)
    for number in range(23):
        room = ("living", "bath")[number % 2]
        assert len(tell(rig, True, room=room)) == 1, number
        assert len(tell(rig, False, Cause.TIME_UP, room)) == 1, number
        rig.freezer.tick(600)
    assert len(tell(rig, True)) == 1  # the 24th
    assert tell(rig, True, room="bath") == []
    assert tell(rig, False, Cause.TIME_UP, "bath") == []
    [end] = tell(rig, False, Cause.PUMP_STOPPED)
    assert end["cause"] == Cause.PUMP_STOPPED.value
    await restart_entry(rig.hass, rig.entry)
    assert tell(rig, True) == []
    rig.freezer.move_to(datetime.fromtimestamp(began + 86400 + 60, tz=UTC))
    assert tell(rig, False, Cause.TIME_UP) == []  # its start was not told
    assert len(tell(rig, True)) == 1
    assert len(tell(rig, False, Cause.TIME_UP)) == 1


@pytest.mark.parametrize(
    ("stored", "told"), [("valves_held", True), ("valve_hold", False)], ids=["limits", "own"]
)
async def test_the_limits_own_holds_do_not_count_here(
    rig: Rig, vt14: None, stored: str, told: bool
) -> None:
    """The limit of open valves told 24 holds of its own in the last hours, by a run before this
    one: the valves held for the pump are still told. 24 of these stored: no more."""

    def earlier(entry: MockConfigEntry) -> None:
        key = journal_store_key(entry.entry_id)
        more = {"cause": "too_closed", "value": 20.0} if stored == "valves_held" else {}
        subject = {} if stored == "valves_held" else {"subject": rig.zones.entities["living"]}
        each = {"kind": stored} | more | subject
        kept = [{"at": now(rig) - 600 * k} | each for k in range(24, 0, -1)]
        rig.storage[key] = {
            "version": 1,
            "minor_version": 1,
            "key": key,
            "data": {"entries": kept},
        }

    await open_rooms(rig, stored=earlier)
    assert sum(entry["kind"] == stored for entry in entries(rig)) == 24
    assert bool(tell(rig, True)) is told
    assert bool(tell(rig, False, Cause.TIME_UP)) is told


async def test_the_journal_of_a_house_with_no_hold_has_none(rig: Rig, vt14: None) -> None:
    """Half an hour with nothing held: no entry of a hold."""
    house = await open_rooms(rig)
    kinds = {note(rig, True, None)["kind"], note(rig, False, Cause.TIME_UP)["kind"]}
    told = len([e for e in entries(rig) if e["kind"] in kinds])
    await house.run(30 * MINUTE, step=60)
    assert len([e for e in entries(rig) if e["kind"] in kinds]) == told == 2


# --- the words ---------------------------------------------------------------------------------


def words(language: str) -> dict[str, str]:
    """Every text of the plugin in this language, its own and the page's, by its whole key."""
    found: dict[str, str] = {}

    def walk(data: Any, prefix: str) -> None:
        if isinstance(data, dict):
            for key, value in data.items():
                walk(value, f"{prefix}.{key}")
        else:
            found[prefix] = str(data)

    for folder in ("translations", "frontend/translations"):
        path = COMPONENT / folder / f"{language}.json"
        walk(json.loads(path.read_text(encoding="utf-8")), folder)
    return found


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_journal_has_words_for_every_cause_that_ends_a_hold(language: str) -> None:
    """One text for each cause, each its own, none a code word: they stand together, under keys that
    end with the cause."""
    texts = words(language)
    prefixes = {
        key.removesuffix(Cause.PUMP_STOPPED.value)
        for key in texts
        if key.endswith(Cause.PUMP_STOPPED.value)
    }
    whole = [
        prefix for prefix in prefixes if all(f"{prefix}{cause.value}" in texts for cause in ENDS)
    ]
    assert whole, f"no place in {language} has words for all of {[str(c) for c in ENDS]}"
    for prefix in whole:
        found = [texts[f"{prefix}{cause.value}"] for cause in ENDS]
        assert all(text.strip() and "_" not in text for text in found)
        assert len(set(found)) == len(found)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_sensor_the_alarm_and_the_repairs_have_their_words(language: str) -> None:
    """The names are the contract's, word for word; the repairs name what they are about."""
    names = {
        "en": ("Valve held open", "A held valve did not close"),
        "pl": ("Zawór trzymany otwarty", "Trzymany zawór się nie zamknął"),
    }
    texts = words(language)
    entity = "translations.entity.binary_sensor"
    assert texts[f"{entity}.{SENSOR}.name"] == names[language][0]
    assert texts[f"{entity}.{VALVE_ALARM}.name"] == names[language][1]
    for attribute in ("rooms", "valves", "since"):
        assert texts[f"{entity}.{SENSOR}.state_attributes.{attribute}.name"]
    for issue, place, named in (
        (NOT_CLOSED_ISSUE, "", ("rooms", "valves")),
        (SHUT_LATE_ISSUE, "", ("rooms", "valves")),
        ("held_valve_left", ".fix_flow.step.confirm", ("room", "valve", "opening")),
    ):
        assert texts[f"translations.issues.{issue}.title"]
        assert texts[f"translations.issues.{issue}{place}.title"]
        description = texts[f"translations.issues.{issue}{place}.description"]
        for name in named:
            assert f"{{{name}}}" in description


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_reason_has_the_same_words_wherever_reasons_are_told(language: str) -> None:
    """ "Heat call", control's reasons and "Heating held" say it alike, in the contract's words."""
    said = {
        "en": "only valves held open for the pump would call",
        "pl": "wołają już tylko zawory trzymane otwarte dla pompy",
    }[language]
    texts = words(language)
    places = [key for key in texts if key.endswith(".only_held_valves")]
    shown = [key for key in places if key.startswith("translations.entity.")]
    beside = [
        key
        for key in texts
        if key.startswith("translations.entity.") and key.endswith(".least_pause")
    ]
    told = {key.rsplit(".", 1)[0] for key in shown}
    # Nobody misses heat for it, so "Gives no heat" alone may have none.
    assert {k.rsplit(".", 1)[0] for k in beside if ".no_heat." not in k} <= told
    for key in shown:
        assert texts[key].lower().rstrip(".") == said


def test_the_stand_in_has_the_writers_own_names() -> None:
    """The stand-in of these tests answers to every name the real writer has for the coordinator,
    the link and control."""
    from custom_components.vtherm_smart_boiler.valve_writer import ValveWriter

    public = {name for name in vars(ValveWriter) if not name.startswith("_")}
    assert public <= set(dir(StandInWriter))
