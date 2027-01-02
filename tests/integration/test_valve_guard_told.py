"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``): what the limit of open valves tells
the owner and VT, and how it comes through a restart, in Home Assistant at control's level.

- the lock's alarm, its repair with the button, its event, the two warnings (R11);
- a restart, VT's reload, a save of the settings, an unload, a removal, a failed step (R6,
  "Restart, unload, crash");
- VT told "no" exactly while heating is held, and a VT that obeys it (R18 to R26), by a stand-in
  for VT's side on ``vtherm_api``'s own contract.

Written from the plan's rules, not from the code; each test says its rule. The start and stop of
heating themselves are in ``test_valve_guard.py``.
"""

# The control tests' ``rig`` and ``relay`` fixtures, and the decider tests' ``fresh_api``, are
# imported by name: each test's parameter of that name is the fixture pytest injects.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.control_config import section_as_migrated
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .test_boiler_decider import ZBD, asked, fresh_api, install_vt  # noqa: F401
from .test_control import (  # the fixtures come with them
    FLOOR_ASKS,
    RESTORED,
    START,
    FakeRelay,
    Rig,
    not_started,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
)
from .test_control_resume import confirm_repair, open_repair
from .valve_guard_house import (
    GUARD_WORDS,
    LOCK_ISSUE,
    LONG_ISSUE,
    LOST_ISSUE,
    MINUTE,
    NOT_KNOWN,
    OPENING,
    PATHS,
    TOO_CLOSED,
    WAY,
    House,
    asking,
    head,
    lose,
    obeying_vt,
    open_house,
    plain_room,
    quiet,
    relay_room,
    relay_says,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
HOUR = 60 * MINUTE
# Past the wait before the stop (2 minutes) and the 2 minutes the lock has to stand.
LOCK_TOLD = 4 * MINUTE + 20


async def locked_house(rig: Rig, path: str, relay: FakeRelay | None, **settings: Any) -> House:
    """A house past its start whose only calling valve was lost in a burn: locked, its alarm on.
    VT goes on calling, as by a threshold in power."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True, **settings)
    assert house.heats()
    assert house.events == []
    rig.zones.set_helper("on")
    lose(rig, "living")
    await house.run(LOCK_TOLD)
    assert not house.heats()
    assert house.alarm().state == "on"
    return house


# --- The lock's alarm (R11) ----------------------------------------------------------------------


@both_paths
async def test_the_lock_is_told_after_two_minutes_with_all_it_names(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: the only calling valve is lost in a burn: heating stops after W, and once the lock
    has stood for 2 minutes the alarm, the repair and the event come, naming the room, the valve,
    the sum and X. Not a moment earlier, and the event once."""
    valve = valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    rig.zones.set_helper("on")
    rig.hass.states.async_set(valve, "unavailable", {"friendly_name": "Radiator valve"})
    await house.run(2 * MINUTE + 10)
    assert not house.heats()
    steps = await house.run(110)
    assert all(NOT_KNOWN in step.reasons for step in steps)
    assert house.alarm().state == "off"
    assert house.events == []
    assert house.issue(LOCK_ISSUE) is None
    sent = house.mark()
    await house.run(20)
    assert house.alarm().state == "on"
    assert house.alarm().attributes["valves"] == ["Radiator valve"]
    (room,) = house.alarm().attributes["rooms"]
    assert "living" in room
    assert house.alarm().attributes["circuits"] == []
    (event,) = house.events
    assert event["type"] == "start"
    assert (event["rooms"], event["valves"]) == ([room], ["Radiator valve"])
    assert (event["sum"], event["limit"]) == (0, 50)
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    assert (told.translation_key, told.severity, told.is_fixable) == (
        "valves_not_known",
        ir.IssueSeverity.ERROR,
        True,
    )
    shown = told.translation_placeholders or {}
    assert (shown["rooms"], shown["valves"]) == (room, "Radiator valve")
    assert (shown["sum"], shown["limit"]) == ("0", "50")
    await house.run(2 * HOUR, step=30)
    assert house.kinds() == ["start"]
    assert not house.lit(sent)  # locked for as long as it lasts


@both_paths
async def test_the_lock_is_named_though_vt_stopped_for_the_same_valve(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17: "the lock is always named": VT itself does not call for a valve it cannot read (its
    helper goes off): the reason is the valve, not "nobody calls"; "Gives no heat" is on."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    lose(rig, "living")
    rig.zones.set_helper("off")
    steps = await house.run(5 * MINUTE)
    assert not house.heats()
    assert all(NOT_KNOWN in step.reasons for step in steps[1:])
    assert house.call_reason() == NOT_KNOWN
    assert house.no_heat() == ("on", NOT_KNOWN)
    assert house.alarm().state == "on"


@both_paths
async def test_a_lock_from_the_start_is_told_after_ten_minutes(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11, R6: after a start the alarm does not come before 10 minutes, though the lock stands
    from the first step; then it does."""
    valve_room(rig, "living", "unavailable")
    house = await open_house(rig, path, relay)
    steps = await house.run(9 * MINUTE + 50)
    assert all(NOT_KNOWN in step.reasons for step in steps)
    assert house.events == []
    assert house.alarm().state == "off"
    await house.run(30)
    assert house.kinds() == ["start"]
    assert house.alarm().state == "on"
    assert not house.lit()


@both_paths
async def test_a_lock_shorter_than_two_minutes_is_not_told(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: "a shorter dropout is not": a minute and a half of lock, an hour long: no alarm, no
    event, no repair."""
    valve_room(rig, "living", 10)
    house = await open_house(rig, path, relay, settle=True)
    for _ in range(6):
        lose(rig, "living")
        await house.run(90)
        assert house.told("reason") == NOT_KNOWN
        lose(rig, "living", "10")
        await house.run(8 * MINUTE)
        assert house.told("reason") == TOO_CLOSED
    assert house.events == []
    assert house.issue(LOCK_ISSUE) is None


@both_paths
async def test_heat_comes_back_at_once_and_the_alarm_ends_after_two_minutes(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R5, R11: the valve read again at 60 %: the lock ends by itself and heating starts at once;
    the alarm goes once all it names has been read for 2 minutes, with one "end"."""
    house = await locked_house(rig, path, relay)
    lose(rig, "living", "60")
    await house.run(20)
    assert house.heats()
    assert house.held().state == "off"
    assert house.alarm().state == "on"
    await house.run(80)
    assert house.alarm().state == "on"
    await house.run(40)
    assert house.alarm().state == "off"
    assert house.alarm().attributes["valves"] == []
    assert house.issue(LOCK_ISSUE) is None
    assert house.kinds() == ["start", "end"]
    assert house.events[1]["valves"] == house.events[0]["valves"]
    await house.run(20 * MINUTE)
    assert house.kinds() == ["start", "end"]


@both_paths
async def test_a_valve_that_comes_and_goes_is_told_once(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: "so a head that comes and goes with each cycle does not repeat it": over ten cycles
    of 10 minutes, read for one minute and a half of each: one alarm, no end, no heat between."""
    house = await locked_house(rig, path, relay)
    sent = house.mark()
    for _ in range(10):
        lose(rig, "living", "10")
        await house.run(90)
        lose(rig, "living")
        await house.run(8 * MINUTE + 30)
    assert house.kinds() == ["start"]
    assert house.alarm().state == "on"
    assert not house.lit(sent)
    lose(rig, "living", "60")
    await house.run(3 * MINUTE)
    assert house.kinds() == ["start", "end"]


@both_paths
async def test_a_plain_head_that_stops_asking_ends_the_alarm_after_ten_minutes(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: a plain head never tells its opening, so its alarm ends once the lock has been away
    for 10 minutes without a break; its next call is a new one, told again."""
    plain_room(rig, "living")
    house = await open_house(rig, path, relay, settle=True)
    assert house.kinds() == ["start"]
    assert house.events[0]["valves"] == []
    assert "living" in house.events[0]["rooms"][0]
    head(rig, "living", False)
    await house.run(9 * MINUTE + 40)
    assert house.alarm().state == "on"
    head(rig, "living", True)  # a break: the 10 minutes begin anew
    await house.run(20)
    head(rig, "living", False)
    await house.run(9 * MINUTE + 40)
    assert house.kinds() == ["start"]
    await house.run(40)
    assert house.kinds() == ["start", "end"]
    assert house.issue(LOCK_ISSUE) is None
    head(rig, "living", True)
    await house.run(2 * MINUTE + 20)
    assert house.kinds() == ["start", "end", "start"]


@both_paths
async def test_a_lost_valve_of_a_room_that_does_not_ask_locks_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R5: satisfied, switched off: no lock and no alarm, only too few open valves."""
    valve_room(rig, "living", "unavailable", asks=False)
    valve_room(rig, "bath", 10)
    house = await open_house(rig, path, relay, settle=True)
    assert house.told("reason") == TOO_CLOSED
    rig.zones.set("living", "off", hvac_action="off", on_percent=0.0, valve_open_percent=0)
    await house.run(5 * MINUTE)
    assert house.told("reason") == TOO_CLOSED
    assert house.events == []
    assert not house.lit()


@both_paths
async def test_near_freezing_the_repair_has_words_of_its_own(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11, R5, W67: the lock holds in frost for a room on the list that keeps the limits: at 4 °C
    it gets no heat over two hours, and the repair's text says a room is near freezing. Warm
    again, the ordinary words; no second event."""
    house = await locked_house(
        rig, path, relay, valve_guard_frost_kept=[rig.zones.entities["living"]]
    )
    sent = house.mark()
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    assert told.translation_key == "valves_not_known"
    rig.outdoor = -10.0
    asking(rig, "living", 1.0, current_temperature=4.0, temperature=20.0)
    await house.run(2 * HOUR, step=30)
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    assert told.translation_key == "valves_not_known_frost"
    assert told.is_fixable
    assert told.severity is ir.IssueSeverity.ERROR
    assert not house.lit(sent)
    asking(rig, "living", 1.0, current_temperature=12.0, temperature=20.0)
    await house.run(MINUTE)
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    assert told.translation_key == "valves_not_known"
    assert house.kinds() == ["start"]


async def test_a_way_that_cannot_be_read_is_told_with_its_circuit(rig: Rig) -> None:
    """R8, R11: a tank whose "Its way is open" cannot be read: the alarm names the circuit. Read
    again for 2 minutes, it goes."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.hass.states.async_set(WAY, "on")
    circuits = with_tank(own_way=True, own_way_entity=WAY)
    house = await open_house(rig, circuits=circuits, settle=True)
    assert house.heats()
    rig.hass.states.async_set(WAY, "unavailable")
    await house.run(2 * MINUTE + 30)
    assert not house.heats()
    assert house.alarm().attributes["circuits"] == ["Tank"]
    assert house.events[0]["circuits"] == ["Tank"]
    assert house.events[0]["rooms"] == []
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    assert (told.translation_placeholders or {})["circuits"] == "Tank"
    rig.hass.states.async_set(WAY, "on")
    await house.run(20)
    assert house.heats()
    await house.run(2 * MINUTE + 10)
    assert house.kinds() == ["start", "end"]


# --- The repair's button (R11, "The way out") -----------------------------------------------------


@both_paths
async def test_the_button_stores_only_the_limit_off_and_heating_follows_vt(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: one page says what is given up; confirmed, the limit is off in the options and
    nothing else is changed; the entry reloads and the boiler heats as VT calls, its valve still
    lost. It never comes back by itself."""
    house = await locked_house(rig, path, relay)
    assert rig.entry is not None
    before = copy.deepcopy(dict(rig.entry.options))
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    manager, page = await open_repair(rig.hass, found.issue_id)
    assert page["type"] is FlowResultType.FORM
    assert dict(page["data_schema"].schema) == {}
    assert page["description_placeholders"] == found.translation_placeholders
    assert dict(rig.entry.options) == before  # opening it changes nothing
    sent = house.mark()
    done = await manager.async_configure(page["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    before["control"]["valve_guard"] = False
    assert dict(rig.entry.options) == before
    await house.run(20)
    assert house.lit(sent)
    assert house.heats()
    assert house.kinds() == ["start", "end"]
    assert house.issue(LOCK_ISSUE) is None
    assert house.held().state == "off"
    await house.run(HOUR, step=30)
    assert house.heats()
    assert rig.entry.options["control"]["valve_guard"] is False


async def test_the_button_pressed_twice_does_no_harm(rig: Rig) -> None:
    """R11: two windows of the same repair, both confirmed: one change, no error, still heating;
    a repair opened after it is over changes nothing either."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    manager, first = await open_repair(rig.hass, found.issue_id)
    _, second = await open_repair(rig.hass, found.issue_id)
    await manager.async_configure(first["flow_id"], {})
    again = await manager.async_configure(second["flow_id"], {})
    assert again["type"] in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await house.run(MINUTE)
    options = copy.deepcopy(dict(rig.entry.options))
    assert options["control"]["valve_guard"] is False
    assert house.heats()


async def test_the_button_pressed_after_the_lock_is_over_keeps_the_limit(rig: Rig) -> None:
    """R11: the valve came back while the window stood open: the limit stays on, and a plain word
    says so."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    manager, page = await open_repair(rig.hass, found.issue_id)
    lose(rig, "living", "60")
    await house.run(3 * MINUTE)
    assert house.alarm().state == "off"
    done = await manager.async_configure(page["flow_id"], {})
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == "lock_over"
    assert rig.entry.options["control"]["valve_guard"] is True


async def test_the_button_pressed_while_the_entry_is_busy_changes_nothing(rig: Rig) -> None:
    """Contract 4: pressed while the entry reloads, nothing is changed and a word says to try
    again; tried again, it works."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    manager, page = await open_repair(rig.hass, found.issue_id)
    async with rig.entry.setup_lock:
        done = await manager.async_configure(page["flow_id"], {})
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, "entry_busy")
    assert rig.entry.options["control"]["valve_guard"] is True
    assert (await confirm_repair(rig.hass, found.issue_id))["type"] is FlowResultType.CREATE_ENTRY
    assert rig.entry.options["control"]["valve_guard"] is False


async def left_open(rig: Rig, house: House) -> tuple[Any, dict[str, Any]]:
    """The user opens the lock's repair and leaves the window standing at its button."""
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    manager, page = await open_repair(rig.hass, found.issue_id)
    assert page["type"] is FlowResultType.FORM
    return manager, page


async def pressed(rig: Rig, house: House, window: tuple[Any, dict[str, Any]], reason: str) -> None:
    """The button pressed: the window aborts with ``reason``, the limit stays on, nothing is
    written to the options, and no lock alarm is shown."""
    assert rig.entry is not None
    before = copy.deepcopy(dict(rig.entry.options))
    manager, page = window
    done = await manager.async_configure(page["flow_id"], {})
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == reason
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert dict(rig.entry.options) == before
    assert rig.entry.options["control"]["valve_guard"] is True
    assert house.issue(LOCK_ISSUE) is None


@both_paths
async def test_the_button_pressed_with_control_switched_off_says_control_does_not_run(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11, "The way out": the window left open, control switched off by the switch "Control"
    meanwhile: the plugin has let go of the boiler, so the lock is over because control does not
    run, not because the valve was read; the window says so, the limit stays on."""
    house = await locked_house(rig, path, relay)
    window = await left_open(rig, house)
    await rig.switch(False)
    await house.run(30)
    assert house.alarm().state == "off"
    await pressed(rig, house, window, "not_running")


async def test_the_button_pressed_with_the_entry_unloaded_says_control_does_not_run(
    rig: Rig,
) -> None:
    """R11: the entry unloaded while the window stood open: nothing runs, nothing is changed."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    window = await left_open(rig, house)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await pressed(rig, house, window, "not_running")


async def test_the_button_pressed_with_control_taken_out_of_the_settings_says_not_running(
    rig: Rig,
) -> None:
    """R11: control's settings removed and saved while the window stood open; the entry
    reloads without control: nothing runs, nothing is changed, and no limit is written back."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    window = await left_open(rig, house)
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={k: v for k, v in rig.entry.options.items() if k != "control"}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)  # no control, so no sensor of its own to read
    assert "control" not in rig.entry.options
    manager, page = window
    before = copy.deepcopy(dict(rig.entry.options))
    done = await manager.async_configure(page["flow_id"], {})
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, "not_running")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert dict(rig.entry.options) == before
    assert "control" not in rig.entry.options
    assert house.issue(LOCK_ISSUE) is None


async def test_the_button_pressed_after_control_was_handed_back_and_latched_says_not_running(
    rig: Rig,
) -> None:
    """R11: another controller holds its own water temperature after the one rewrite; control
    steps aside, hands the boiler back and latches (an outside change). The window left open
    says control does not run, the limit stays on."""
    house = await locked_house(rig, "water", None)
    window = await left_open(rig, house)
    rig.gateway.forced = 60.0
    for _ in range(30):
        await rig.advance(10)
        if house.control_state().state == "handed_back":
            break
    assert house.control_state().state == "handed_back"
    assert house.control_state().attributes["latched_by"] == ["outside_change"]
    await house.run(30)
    assert house.alarm().state == "off"
    await pressed(rig, house, window, "not_running")


async def test_the_button_pressed_while_another_controller_has_the_boiler_says_not_running(
    rig: Rig,
) -> None:
    """R11: at the step where another controller's value stops control's writes (before the
    hand-back and the latch), control does not set the boiler's heating either: the window
    left open says so, the limit stays on."""
    house = await locked_house(rig, "water", None)
    window = await left_open(rig, house)
    rig.gateway.forced = 60.0
    for _ in range(30):
        await rig.advance(10)
        if house.control_state().attributes["writes_stopped"]:
            break
    assert house.control_state().attributes["writes_stopped"] is True
    await pressed(rig, house, window, "not_running")


@both_paths
async def test_the_button_pressed_after_a_failed_step_says_not_running(
    rig: Rig, relay: FakeRelay, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R11: a step of control fails while the window stands open: control lets go of the boiler
    and its alarm ends with that; the window says control does not run, the limit stays on."""
    house = await locked_house(rig, path, relay)
    window = await left_open(rig, house)
    house.allow_error = True

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("boom")

    with monkeypatch.context() as patch:
        patch.setattr(control_module, "loop_step", broken)
        await house.run(20)
        assert house.held().state == "unavailable"
        await pressed(rig, house, window, "not_running")


async def test_the_button_pressed_after_the_lock_is_over_with_the_boiler_faulty_says_lock_over(
    rig: Rig,
) -> None:
    """R11: the valve is read again and the boiler then reports its own fault: control still
    runs, so the answer is still that the lock is over, not that control does not run."""
    low, fault = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
    rig.hass.states.async_set(low, "off")
    rig.hass.states.async_set(fault, "off")

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {
            Signal.LOW_PRESSURE_FAULT.value: low,
            Signal.FAULT_INDICATION.value: fault,
        }

    house = await locked_house(rig, "water", None, change=faults)
    window = await left_open(rig, house)
    lose(rig, "living", "60")
    await house.run(3 * MINUTE)
    assert house.alarm().state == "off"
    rig.hass.states.async_set(fault, "on")
    rig.hass.states.async_set(low, "on")
    await house.run(6 * MINUTE, step=30)  # a fault counts after five minutes
    assert house.control_state().state == "boiler_fault"
    await pressed(rig, house, window, "lock_over")


async def switched_off_by_the_button(
    rig: Rig, house: House, window: tuple[Any, dict[str, Any]]
) -> None:
    """The button pressed: the limit is off in the options, and the entry reloads."""
    assert rig.entry is not None
    manager, page = window
    done = await manager.async_configure(page["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.options["control"]["valve_guard"] is False
    await house.run(30)
    assert house.issue(LOCK_ISSUE) is None


async def test_the_button_still_works_while_control_waits_for_the_boilers_data(rig: Rig) -> None:
    """R11: the lock stands, the alarm is on and the repair's window open; the boiler's data go
    stale for a moment, so control goes on without deciding anew (Control state "waiting_data").
    Where the alarm is still on, the button switches the limit off — it is not told that the lock
    is over, nor that control does not run."""
    house = await locked_house(rig, "water", None)
    window = await left_open(rig, house)
    rig.flow = None
    rig.live()
    steps = await house.run(2 * MINUTE)
    assert house.control_state().state == "waiting_data"
    assert house.alarm().state == "on"
    assert all(step.mode == "waiting_data" for step in steps[-3:])
    await switched_off_by_the_button(rig, house, window)


async def test_the_button_still_works_while_the_boiler_reports_its_own_fault(rig: Rig) -> None:
    """R11: the lock stands with the valve still not read, and the boiler reports its own fault
    (Control state "boiler_fault"). Where the alarm is still on, the button switches the limit
    off."""
    low, fault = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
    rig.hass.states.async_set(low, "off")
    rig.hass.states.async_set(fault, "off")

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {
            Signal.LOW_PRESSURE_FAULT.value: low,
            Signal.FAULT_INDICATION.value: fault,
        }

    house = await locked_house(rig, "water", None, change=faults)
    window = await left_open(rig, house)
    rig.hass.states.async_set(fault, "on")
    rig.hass.states.async_set(low, "on")
    await house.run(6 * MINUTE, step=30)  # a fault counts after five minutes
    assert house.control_state().state == "boiler_fault"
    assert house.alarm().state == "on"
    await switched_off_by_the_button(rig, house, window)


async def test_the_same_window_works_after_control_is_switched_off_and_on_and_the_lock_told_anew(
    rig: Rig,
) -> None:
    """R11: control switched off and on with the window left open; the valve is still lost, the
    lock is told anew: the same window switches the limit off, as it would have before."""
    house = await locked_house(rig, "water", None)
    assert rig.entry is not None
    manager, page = await left_open(rig, house)
    await rig.switch(False)
    await house.run(30)
    await rig.switch(True)
    await house.run(LOCK_TOLD)
    assert house.alarm().state == "on"
    assert house.issue(LOCK_ISSUE) is not None
    done = await manager.async_configure(page["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.options["control"]["valve_guard"] is False
    await house.run(30)
    assert house.heats()


# --- The two warnings (R11) ----------------------------------------------------------------------


@both_paths
async def test_a_valve_lost_for_ten_minutes_is_named_though_heating_goes_on(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11, "A lost opening, no lock": one valve of several not readable for 10 minutes: a plain
    warning names it and its room, whether or not the room asks; gone once it is read."""
    valve_room(rig, "living", 60)
    valve_room(rig, "bath", 20, asks=False)
    house = await open_house(rig, path, relay, settle=True)
    lose(rig, "bath")
    await house.run(9 * MINUTE + 50)
    assert house.issue(LOST_ISSUE) is None
    await house.run(30)
    told = house.issue(LOST_ISSUE)
    assert told is not None
    assert (told.severity, told.is_fixable) == (ir.IssueSeverity.WARNING, False)
    named = (told.translation_placeholders or {})["valves"]
    assert "valve" in named
    assert "bath" in named
    assert "living" not in named
    assert house.heats()
    assert house.events == []
    lose(rig, "bath", "20")
    await house.run(20)
    assert house.issue(LOST_ISSUE) is None


async def test_the_lost_opening_is_not_named_beside_the_locks_alarm(rig: Rig) -> None:
    """Contract 3: one valve, one word: what the lock's alarm names, the plain warning leaves
    out; another lost valve it does name."""
    valve_room(rig, "bath", 0, asks=False)
    house = await locked_house(rig, "water", None)
    await house.run(20 * MINUTE)
    assert house.issue(LOST_ISSUE) is None
    lose(rig, "bath")
    await house.run(10 * MINUTE + 20)
    told = house.issue(LOST_ISSUE)
    assert told is not None
    named = (told.translation_placeholders or {})["valves"]
    assert "bath" in named
    assert "living" not in named


@both_paths
async def test_a_room_held_for_an_hour_and_a_degree_short_is_named(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11, "A long hold": an hour in which nothing heated while the room asked and stayed 1 K or
    more below its setpoint: a warning, not a repair with a button; heat ends it."""
    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=19.5, temperature=20.5)
    house = await open_house(rig, path, relay)
    await house.run(59 * MINUTE)
    assert house.issue(LONG_ISSUE) is None
    await house.run(2 * MINUTE)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert (told.severity, told.is_fixable) == (ir.IssueSeverity.WARNING, False)
    assert "living" in (told.translation_placeholders or {})["rooms"]
    rig.zones.set_valve("living", 60)
    await house.run(30)
    assert house.heats()
    assert house.issue(LONG_ISSUE) is None


async def test_a_room_whose_temperature_is_not_trusted_counts_as_short(rig: Rig) -> None:
    """R11: "or its temperature is not trusted": nobody can say it is warm enough."""
    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=None)
    house = await open_house(rig)
    await house.run(62 * MINUTE, step=20)
    assert house.issue(LONG_ISSUE) is not None


@pytest.mark.parametrize("why", ["nearly_warm", "a_burn_at_59", "does_not_ask", "room_off"])
async def test_no_warning_of_a_long_hold_where_no_room_waits_an_hour(rig: Rig, why: str) -> None:
    """R11, negative: 0.9 K short; a short burn at 59 minutes; a room that asks for nothing; a
    room switched off."""
    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=19.5, temperature=21.0)
    house = await open_house(rig)
    if why == "nearly_warm":
        asking(rig, "living", current_temperature=20.1, temperature=21.0)
    elif why == "does_not_ask":
        quiet(rig, "living", current_temperature=19.5, temperature=21.0)
    elif why == "room_off":
        rig.zones.set(
            "living", "off", hvac_action="off", current_temperature=15.0, valve_open_percent=0
        )
    await house.run(59 * MINUTE, step=20)
    if why == "a_burn_at_59":
        rig.zones.set_valve("living", 60)
        await house.run(MINUTE)
        assert house.heats()
        rig.zones.set_valve("living", 0)
    await house.run(40 * MINUTE, step=20)
    assert house.issue(LONG_ISSUE) is None


async def test_no_warning_of_a_long_hold_where_vt_would_not_have_called(rig: Rig) -> None:
    """R11, R18: the room asks, but VT's own threshold is not reached: it is not the limit that
    keeps it cold."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=18.0, temperature=21.0)
    house = await open_house(rig)
    vt.set_threshold(False)
    house.before_step = vt.tick
    await house.run(2 * HOUR, step=30)
    assert house.issue(LONG_ISSUE) is None
    vt.set_threshold(True)
    await house.run(HOUR + 2 * MINUTE, step=30)
    assert house.issue(LONG_ISSUE) is not None


@both_paths
async def test_no_warning_of_a_long_hold_beside_the_outdoor_cutoff_until_it_is_over_an_hour(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """L26, R11: the limit holds a room 1.5 K short, and the outdoor cut-off holds heating too
    (25 °C outdoors): a lower limit would bring the room no heat, so 70 minutes bring no warning.
    The limit is the reason named, the boiler is not lit. Once the cut-off is over and the limit
    alone goes on holding, the hour begins anew: none at 59 minutes, the warning after an hour."""
    rig.outdoor = 25.0
    rig.live()
    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=19.0, temperature=20.5)
    house = await open_house(rig, path, relay, cutoff=True)
    steps = await house.run(70 * MINUTE, step=30)
    assert house.issue(LONG_ISSUE) is None
    assert all(TOO_CLOSED in step.reasons for step in steps)
    assert not house.lit()
    rig.outdoor = 5.0
    await house.run(59 * MINUTE, step=30)
    assert house.issue(LONG_ISSUE) is None
    assert "outdoor_cutoff" not in house.reasons()
    await house.run(3 * MINUTE, step=30)
    assert house.issue(LONG_ISSUE) is not None
    assert not house.lit()


@both_paths
async def test_no_warning_of_a_long_hold_beside_the_boilers_fault_until_it_is_over_an_hour(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """L26, R11: the boiler's own fault stops heating for 70 minutes while the limit holds a room
    1.5 K short: no warning, the fault is the reason and nothing is told as held. After the fault
    the limit alone holds on: the hour begins anew, so none at 59 minutes, and the warning after
    an hour."""
    low, fault = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
    rig.hass.states.async_set(low, "off")
    rig.hass.states.async_set(fault, "off")

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {
            Signal.LOW_PRESSURE_FAULT.value: low,
            Signal.FAULT_INDICATION.value: fault,
        }

    valve_room(rig, "living", 40)
    asking(rig, "living", current_temperature=19.0, temperature=20.5)
    house = await open_house(rig, path, relay, change=faults)
    await house.run(10 * MINUTE, step=30)
    rig.hass.states.async_set(fault, "on")
    rig.hass.states.async_set(low, "on")
    await house.run(70 * MINUTE, step=30)
    assert house.control_state().state == "boiler_fault"
    assert house.issue(LONG_ISSUE) is None
    assert house.held().state == "off"
    assert not house.lit()
    rig.hass.states.async_set(fault, "off")
    rig.hass.states.async_set(low, "off")
    await house.run(59 * MINUTE, step=30)
    assert house.control_state().state != "boiler_fault"
    assert house.held().state == "on"
    assert house.issue(LONG_ISSUE) is None
    await house.run(4 * MINUTE, step=30)
    assert house.issue(LONG_ISSUE) is not None
    assert not house.lit()


# --- Restart, reload, unload, a failed step -------------------------------------------------------


def burn_left(storage: dict[str, Any], *, heating: bool = True) -> Any:
    """The store of a run that held the boiler and was cut off: its last command, the wish on."""

    def write(entry: MockConfigEntry) -> None:
        relays = entry.options["control"]["write_path"] == "relay"
        command = {
            "heating": heating,
            "setpoint": None if relays else RESTORED,
            "at": START.timestamp(),
        }
        seed_stores(
            storage,
            entry,
            {
                "enabled": True,
                "controlling": True,
                "last_command": command,
                "taken_with": dict(entry.options["control"]),
            },
            "0.2.2",
        )

    return write


async def restarted(
    rig: Rig, path: str, relay: FakeRelay, storage: dict[str, Any], *, heating: bool = True
) -> House:
    """Home Assistant starting, VT's thermostats not started, control resuming its last command."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    if relay is not None and path == "relay":
        relay.on = heating
        relay.publish()

    def whole(entry_options: dict[str, Any]) -> None:
        # As the migrations leave a section: the restart compares the stored one with it.
        entry_options["control"] = section_as_migrated(entry_options["control"])

    return await open_house(
        rig, path, relay, on=False, stored=burn_left(storage, heating=heating), change=whole
    )


def dead_since_the_start(rig: Rig, room: str, mode: str) -> None:
    """A room VT never started, as one of its devices has no known state: the mode it was last
    known in, and nothing else — no share, no action."""
    rig.zones.set(
        room, mode, is_ready=None, specific_states=None, on_percent=None, hvac_action=None
    )


@both_paths
async def test_a_restart_in_a_burn_between_y_and_x_goes_on(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """R6: a kept "heat" goes on and is judged as a burn: at 30 %, above Y and below X, no "off"
    is written, through the start and after it."""
    valve_room(rig, "living", 30)
    house = await restarted(rig, path, relay, hass_storage)
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    steps = await house.run(20 * MINUTE)
    assert all(step.heats for step in steps)
    assert ("ch", False) not in rig.gateway.calls
    assert False not in relay.calls


@both_paths
async def test_a_restart_in_a_burn_waits_for_valves_that_come_in_one_by_one(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """R6: after a start the openings are not there yet: W begins once every valve was read, so
    valves that come in over 8 minutes stop nothing. Read and shut, heating stops after W."""
    for room in ("living", "bath"):
        valve_room(rig, room, None)
    rig.zones.set_helper("on")
    house = await restarted(rig, path, relay, hass_storage)
    await house.run(3 * MINUTE)
    assert house.heats()
    rig.hass.set_state(CoreState.running)
    lose(rig, "living", "20")
    asking(rig, "living")
    await house.run(5 * MINUTE)
    assert house.heats()
    lose(rig, "bath", "20")
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    lose(rig, "bath", "0")
    await house.run(2 * MINUTE + 20)
    assert not house.heats()


@both_paths
async def test_a_valve_dead_since_the_restart_ends_the_kept_burn_and_is_told(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """R6, R11: VT does not start a room whose valve is dead, so the room says nothing; it was last
    known in mode heat, so it counts as asking. Beside a room that is satisfied, the kept "heat"
    ends by 10 minutes and W at the latest, and the alarm comes: after the 10 minutes, not
    before."""
    valve_room(rig, "living", "unavailable")
    valve_room(rig, "bath", 0, asks=False)
    house = await restarted(rig, path, relay, hass_storage)
    dead_since_the_start(rig, "living", "heat")
    rig.hass.set_state(CoreState.running)
    await house.run(9 * MINUTE + 40)
    assert house.events == []
    await house.run(5 * MINUTE)
    assert not house.heats()
    assert house.kinds() == ["start"]
    assert house.told("reason") == NOT_KNOWN
    sent = house.mark()
    await house.run(HOUR, step=30)
    assert not house.lit(sent)


@both_paths
async def test_a_dead_valve_of_a_room_last_known_off_is_no_lock(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """ "A room asks": not one whose last known mode says it wants no heat: no lock, no alarm."""
    valve_room(rig, "living", "unavailable")
    valve_room(rig, "bath", 0, asks=False)
    house = await restarted(rig, path, relay, hass_storage, heating=False)
    dead_since_the_start(rig, "living", "off")
    rig.hass.set_state(CoreState.running)
    await house.run(20 * MINUTE)
    assert house.events == []
    assert house.told("reason") == TOO_CLOSED
    assert not house.lit()


@both_paths
async def test_a_restart_without_a_burn_needs_x(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """R6: the last command was "off": what is not read yet is 0, and 30 % starts nothing, in the
    start and after it; X does."""
    valve_room(rig, "living", None)
    house = await restarted(rig, path, relay, hass_storage, heating=False)
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    lose(rig, "living", "30")
    asking(rig, "living")
    await house.run(20 * MINUTE)
    assert not house.lit()
    assert house.told("reason") == TOO_CLOSED
    lose(rig, "living", "50")
    await house.run(20)
    assert house.heats()


@both_paths
async def test_a_kept_burn_stops_for_the_limit_within_the_start_too(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """ "Who wins" 5 and 8: in the recognition period nothing new starts, and the limit still
    turns the kept "heat" off: every valve read and shut, off after W; off to the period's end."""
    valve_room(rig, "living", 0)
    house = await restarted(rig, path, relay, hass_storage)
    asking(rig, "living")  # VT's rooms are there, Home Assistant still starting
    await house.run(MINUTE)
    assert house.heats()
    await house.run(2 * MINUTE)
    assert not house.heats()
    sent = house.mark()
    lose(rig, "living", "30")
    await house.run(5 * MINUTE)
    assert not house.lit(sent)


@both_paths
async def test_before_the_first_step_the_sensor_does_not_know(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "What Smart Boiler gives out": unavailable before the first step after a start — never
    "off", which would tell other plugins that heat may come."""
    valve_room(rig, "living", 0)
    house = await open_house(rig, path, relay, on=False)
    assert house.held().state == "unavailable"
    await rig.switch(True)
    await house.run(20)
    assert house.held().state == "on"


@both_paths
async def test_vts_reload_in_a_burn_goes_on_with_the_valves_still_read(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R6, "VT reloads": its thermostats gone for 3 minutes: the valves named last go on being
    read by their own state: 30 % keeps the burn; shut, they end it after W."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    rig.zones.set_valve("living", 30)
    rig.zones.set_helper("on")
    rig.zones.withdraw()
    steps = await house.run(3 * MINUTE)
    assert all(step.heats for step in steps)
    assert house.told("openings_sum") == 30
    rig.zones.hand_over()
    steps = await house.run(5 * MINUTE)
    assert all(step.heats for step in steps)
    rig.zones.withdraw()
    rig.hass.states.async_set("number.fake_living_valve_0", "0", {"min": 0, "max": 100})
    await house.run(2 * MINUTE + 20)
    assert not house.heats()


@both_paths
async def test_vts_reload_in_a_hold_lights_nothing(rig: Rig, relay: FakeRelay, path: str) -> None:
    """R6: held at 40 %: VT's thermostats gone and back: the sum, the sensor and the boiler stay
    as they were."""
    valve_room(rig, "living", 40)
    house = await open_house(rig, path, relay, settle=True)
    rig.zones.set_helper("on")
    rig.zones.withdraw()
    steps = await house.run(5 * MINUTE)
    rig.zones.hand_over()
    steps += await house.run(5 * MINUTE)
    assert {step.held for step in steps} == {"on"}
    assert house.told("openings_sum") == 40
    assert not house.lit()


@both_paths
async def test_vts_reload_keeps_a_lock_a_lock(rig: Rig, relay: FakeRelay, path: str) -> None:
    """R6: "who asks stands as last told": the lock's alarm goes on through VT's reload, with no
    "end" and no second "start"."""
    house = await locked_house(rig, path, relay)
    sent = house.mark()
    rig.zones.withdraw()
    await house.run(5 * MINUTE)
    assert house.told("reason") == NOT_KNOWN
    rig.zones.hand_over()
    await house.run(5 * MINUTE)
    assert house.kinds() == ["start"]
    assert house.alarm().state == "on"
    assert not house.lit(sent)


LOCK_WORDS = ("rooms", "valves", "sum", "limit")


@both_paths
async def test_the_lock_ends_in_the_words_it_began_in_while_vt_is_silent(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Testbed round 2: VT's entries reloaded, then switched off, while the alarm was on. The
    repair's words stand as the "start" event had them — the room by its name, not its entity ID
    — for as long as the alarm is on, and the "end" event's rooms, valves, circuits, sum and limit
    are the "start" event's. One "start", one "end"."""
    house = await locked_house(rig, path, relay)
    (start,) = house.events
    told = house.issue(LOCK_ISSUE)
    assert told is not None
    words = dict(told.translation_placeholders or {})
    assert "climate." not in words["rooms"]
    rooms = list(house.alarm().attributes["rooms"])
    assert rooms == start["rooms"]
    sent = house.mark()
    rig.zones.withdraw()
    silent_for = 0
    while house.alarm().state == "on":
        assert silent_for <= 30 * MINUTE, "the alarm never ended"
        repair = house.issue(LOCK_ISSUE)
        assert repair is not None
        assert dict(repair.translation_placeholders or {}) == words
        assert list(house.alarm().attributes["rooms"]) == rooms
        assert house.kinds() == ["start"]
        await house.run(30, step=30)
        silent_for += 30
    assert silent_for > 5 * MINUTE  # it stood for a good while as last told
    assert house.kinds() == ["start", "end"]
    end = house.events[1]
    for key in (*LOCK_WORDS, "circuits"):
        assert end[key] == start[key], key
    assert house.issue(LOCK_ISSUE) is None
    await house.run(30 * MINUTE, step=30)
    assert house.kinds() == ["start", "end"]  # no second "start", no second "end"
    assert not house.lit(sent, handed_back=True)


async def saved(rig: Rig, **control: Any) -> None:
    """The settings saved with these changes: the entry reloads."""
    entry = rig.entry
    assert entry is not None
    changed = {**entry.options["control"], **control}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": changed})
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def test_saving_the_settings_in_a_burn_between_y_and_x_goes_on(rig: Rig) -> None:
    """ "SB's settings saved: as a restart" (R6): the command carried through the save is a kept
    "heat": at 30 % it goes on, though X is not reached."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, settle=True)
    rig.zones.set_valve("living", 30)
    await house.run(MINUTE)
    await saved(rig, valve_guard_wait_min=5)
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    assert ("ch", False) not in rig.gateway.calls
    assert ("setpoint", 0.0) not in rig.gateway.calls


async def test_a_relay_saved_in_a_burn_rests_and_needs_x_again(rig: Rig, relay: FakeRelay) -> None:
    """R6, "else held until X": a relay goes to its rest state at a save of the control settings,
    as ever, so no "heat" is kept: at 30 % nothing starts, at X it does."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, "relay", relay, settle=True)
    rig.zones.set_valve("living", 30)
    await house.run(MINUTE)
    sent = house.mark()
    await saved(rig, valve_guard_wait_min=5)
    await house.run(10 * MINUTE)
    assert not house.lit(sent)
    assert house.held().state == "on"
    rig.zones.set_valve("living", 50)
    await house.run(20)
    assert house.heats()


@both_paths
async def test_saving_the_settings_in_a_hold_lights_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "SB's settings saved": held at 40 %: but for the hand-back every save makes of an "off",
    nothing is lit, and the sensor says "held" again; a start sum lowered to 40 then lets heating
    start."""
    valve_room(rig, "living", 40)
    house = await open_house(rig, path, relay, settle=True)
    assert not house.lit()
    await saved(rig, valve_guard_wait_min=5)
    await house.run(10 * MINUTE)
    assert not house.lit(handed_back=True)
    assert house.held().state == "on"
    await saved(rig, valve_guard_start=40)
    await house.run(30)
    assert house.heats()
    assert house.told("start_above") == 40


@both_paths
@pytest.mark.parametrize("how", ["unload", "remove"])
async def test_unloaded_or_removed_in_a_lock_it_hands_back_and_leaves_nothing_behind(
    rig: Rig, relay: FakeRelay, path: str, how: str
) -> None:
    """ "SB unloaded or removed": the boiler is handed back as today, whatever was held; the
    repairs go, the event gets its end once, and nothing more is written."""
    valve_room(rig, "bath", 10, asks=False)
    house = await locked_house(rig, path, relay)
    lose(rig, "bath")
    asking(rig, "living", current_temperature=18.0)
    await house.run(62 * MINUTE, step=20)
    assert house.issue(LOST_ISSUE) is not None
    assert house.issue(LONG_ISSUE) is not None
    assert rig.entry is not None
    entries = rig.hass.config_entries
    if how == "unload":
        assert await entries.async_unload(rig.entry.entry_id)
    else:
        await entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    if path == "water":
        assert rig.gateway.calls[-1] == ("setpoint", 0.0)  # the thermostat has the boiler again
    else:
        assert relay.on is False  # the relay's rest state
    for key in (LOCK_ISSUE, LOST_ISSUE, LONG_ISSUE):
        assert house.issue(key) is None, key
    assert house.kinds() == ["start", "end"]
    sent = house.mark()
    await rig.advance(5 * MINUTE)
    assert house.mark() == sent


@both_paths
async def test_a_failed_step_makes_the_sensor_unavailable_and_tells_vt_nothing(
    rig: Rig, relay: FakeRelay, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "A step of SB's fails: as today; the sensor turns unavailable, the answer to VT None"; the
    alarm and its repair end with it. Switched off and on again, the hold is back."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    lose(rig, "living")
    await house.run(LOCK_TOLD)
    assert house.alarm().state == "on"
    assert vt.answers[-1] is False
    house.allow_error = True

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("boom")

    with monkeypatch.context() as patch:
        patch.setattr(control_module, "loop_step", broken)
        await house.run(20)
        assert house.held().state == "unavailable"
        assert vt.answers[-1] is None
        assert vt.api.get_central_boiler_decider().decide_central_boiler(asked()) is None
        assert house.issue(LOCK_ISSUE) is None
        assert house.kinds() == ["start", "end"]
    await rig.switch(False)
    await rig.switch(True)
    house.allow_error = False
    await house.run(30)
    assert house.held().state == "on"
    assert vt.answers[-1] is False


# --- VT told (R21 to R26) -------------------------------------------------------------------------


@both_paths
async def test_the_sensor_is_on_at_every_step_without_heat_below_x(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "What Smart Boiler gives out": on where "SB does not heat for the rooms and the sum is
    below X", so from the very step at which VT's own "off" ends a burn at 30 %: a plugin that
    reads "off" there would call for heat that does not come."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.zones.set_valve("living", 30)
    await house.run(MINUTE)
    quiet(rig, "living")
    await rig.hass.async_block_till_done(wait_background_tasks=True)  # the step VT's "off" brings
    steps = [house.seen(), *await house.run(MINUTE)]
    assert {step.mode for step in steps} == {"idle"}
    assert [step.held for step in steps] == ["on"] * len(steps)


@both_paths
async def test_vt_is_told_no_exactly_while_heating_is_held(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R22, R23, R24: at every step of a day's turns — too closed, enough, a burn through its
    wait, a lost valve, a relay opening, control off — VT's question is answered ``False`` while
    "Heating held" is on and ``None`` otherwise, never ``True``; VT is asked to decide anew once
    at each change."""
    api = install_vt(rig.hass)
    valve_room(rig, "living", 10)
    device = relay_room(rig, "bath", "off", asks=False)
    house = await open_house(rig, path, relay)
    answers: list[Any] = []

    async def turn(seconds: float) -> None:
        for _ in range(int(seconds // 10)):
            await house.run(10)
            decider = api.get_central_boiler_decider()
            answer = decider.decide_central_boiler(asked())
            assert answer is (False if house.held().state == "on" else None)
            answers.append(answer)

    await turn(2 * MINUTE)
    rig.zones.set_valve("living", 60)
    await turn(2 * MINUTE)
    rig.zones.set_valve("living", 10)
    await turn(4 * MINUTE)
    lose(rig, "living")
    await turn(5 * MINUTE)
    relay_says(rig, device, "on")
    await turn(2 * MINUTE)  # opening: no hold (R12)
    assert OPENING in house.reasons()
    assert answers[-1] is None
    await turn(2 * MINUTE)
    assert house.heats()
    relay_says(rig, device, "off")
    await turn(4 * MINUTE)
    assert answers[-1] is False
    await rig.switch(False)
    await turn(MINUTE)
    assert answers[-1] is None
    changes = sum(1 for a, b in zip([None, *answers], answers, strict=False) if a is not b)
    assert changes >= 5
    assert api.plugin_requests == changes


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
@pytest.mark.parametrize("cause", ["valves", "lock", "cutoff"])
async def test_a_vt_that_obeys_makes_nothing_swing_and_heat_ends_the_signal_once(
    rig: Rig, relay: FakeRelay, path: str, delay: int, cause: str
) -> None:
    """R18 to R20, R25: VT obeys the "no" and turns its helper off: that is not "VT does not
    call". Through the hold, the reasons, the call's reason and "Gives no heat" stand still; once
    it ends, the signal stays on through VT's whole delay until heat comes: one "on", one "off",
    one start."""
    vt = obeying_vt(rig, delay=delay)
    reason = {"valves": TOO_CLOSED, "lock": NOT_KNOWN, "cutoff": "outdoor_cutoff"}[cause]
    if cause == "cutoff":
        rig.outdoor = 25.0
        rig.live()
    valve_room(rig, "living", {"valves": 10, "lock": "unavailable", "cutoff": 60}[cause])
    house = await open_house(rig, path, relay, cutoff=cause == "cutoff")
    house.before_step = vt.tick
    await house.run(30)
    steps = await house.run(20 * MINUTE)
    assert rig.hass.states.get(rig.zones.helper).state == "off"  # VT obeyed
    assert {(reason in step.reasons, step.call, step.no_heat, step.held) for step in steps} == {
        (True, reason, "on", "on")
    }
    assert not any("no_demand" in step.reasons for step in steps)
    assert not any("activation_delay" in step.reasons for step in steps)
    assert not house.lit()
    if cause == "cutoff":
        return
    lose(rig, "living", "60")
    steps = await house.run(delay + 5 * MINUTE)
    first = next(index for index, step in enumerate(steps) if step.heats)
    assert steps[first].at >= delay
    assert steps[first].at <= delay + 30
    assert all(step.heats for step in steps[first:])
    assert {step.no_heat for step in steps[:first]} <= {"on"}  # no "off" before heat comes
    assert {step.no_heat for step in steps[first:]} == {"off"}
    assert {step.held for step in steps} == {"off"}


@both_paths
async def test_a_burn_the_limit_stops_stays_off_with_a_vt_that_obeys(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R25: the limit stops a burn, VT is told "no" and turns its helper off: no start and no
    swing in the next half hour, and the reason stays the limit's."""
    vt = obeying_vt(rig, delay=60)
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(3 * MINUTE)
    assert house.heats()
    asks = vt.requests
    rig.zones.set_valve("living", 10)
    await house.run(2 * MINUTE + 20)
    assert not house.heats()
    sent = house.mark()
    steps = await house.run(30 * MINUTE)
    assert not house.lit(sent)
    assert {step.call for step in steps} == {TOO_CLOSED}
    assert {step.no_heat for step in steps} == {"on"}
    assert vt.requests == asks + 1  # its answer changed once


async def test_where_vts_threshold_is_not_reached_vts_own_reason_is_told(rig: Rig) -> None:
    """R17, R18: the room calls, VT's thresholds say no: the limit is not the reason, though it
    holds and the sensor says so; once they say yes, it is."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 10)
    house = await open_house(rig)
    house.before_step = vt.tick
    vt.set_threshold(False)
    await house.run(5 * MINUTE)
    assert not GUARD_WORDS & set(house.reasons())
    assert house.call_reason() == "below_threshold"
    assert house.held().state == "on"
    assert vt.answers[-1] is False
    vt.set_threshold(True)
    await house.run(20)
    assert TOO_CLOSED in house.reasons()
    assert not house.lit()


async def test_a_passing_circuit_that_heats_is_not_told_to_vt(rig: Rig) -> None:
    """R26: a tank with its own way heats through the hold: VT goes on being told "no" for the
    rooms, and its helper stays off."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 10)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, circuits=with_tank(own_way=True))
    house.before_step = vt.tick
    await house.run(5 * MINUTE)
    assert house.heats()
    assert house.held().state == "on"
    assert vt.answers[-1] is False
    assert rig.hass.states.get(rig.zones.helper).state == "off"


@both_paths
@pytest.mark.parametrize(
    "side", ["no_api", "asks_nobody", "raises", "never_asks", "zone_boiler_demand", "obeys"]
)
async def test_no_safeguard_rests_on_vt(rig: Rig, relay: FakeRelay, path: str, side: str) -> None:
    """ "No safeguard rests on VT": whatever VT's side does with the answer — obeys, refuses,
    raises, never asks, or Zone Boiler Demand is there and silent — with its helper kept on the
    boiler is turned off at the same time and nothing heats while held."""
    if side == "obeys":
        obeying_vt(rig)
    elif side != "no_api":
        api = install_vt(rig.hass, core=side != "asks_nobody")
        if side == "raises":
            api.request_error = RuntimeError("no")
        if side == "never_asks":
            api.core.decide = lambda: None
        if side == "zone_boiler_demand":
            MockConfigEntry(domain=ZBD).add_to_hass(rig.hass)
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    assert house.heats()
    rig.zones.set_valve("living", 24)
    assert await house.off_within(5 * MINUTE) == 130  # W, and the step that saw it first
    sent = house.mark()
    if side != "obeys":
        rig.zones.set_helper("on")
    await house.run(20 * MINUTE)
    assert not house.lit(sent)
    assert house.held().state == "on"
    assert house.told("reason") == TOO_CLOSED
