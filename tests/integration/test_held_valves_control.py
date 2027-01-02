"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R10, R17 to R22, R32, R40, "Who wins";
contract ``research/2026-12-31-plan-w61/contract-w9-2.md``, section 4): control beside valves the
plugin holds open until the boiler's pump stops, in Home Assistant, on the gateway's path and the
relay's.

Written from the plan and the contract, not from the code. Three things are asked of it: the boiler
never burns for held valves alone and never leaves a cold room out; what control tells the writer of
valves after each step is what the house does; and with the option off, or VT older than 14, nothing
at all changes. The writer itself is a stand-in here
(``held_valves_support.py``); its own tests are in ``test_valve_writer.py``. The pure rules are in
``tests/core/test_controller_held_valves.py``.
"""

# The control tests' ``rig`` and ``relay`` fixtures, the decider tests' ``fresh_api`` and the
# support's own are imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.core.history import HoldKind
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.valve_writer import HeldValve
from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink

from .harness import BOILER_ENTITIES
from .held_valves_support import (
    ONLY,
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
from .test_boiler_decider import ZBD, asked, fresh_api, install_vt  # noqa: F401
from .test_control import (  # the fixtures come with them
    FLOOR_ASKS,
    OUTDOOR,
    RELAY,
    START,
    STRAIGHT_CIRCUIT,
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
)
from .test_control_mixing import devices, mixing_options
from .test_history_copy import Recorder
from .test_valve_guard_history import history
from .test_valve_guard_history_copy import (
    HOUR,
    again,
    plain,
    recorded,  # noqa: F401
    registered,
    row,
)
from .valve_guard_house import (
    MINUTE,
    PATHS,
    TOO_CLOSED,
    House,
    Seen,
    asking,
    lose,
    obeying_vt,
    quiet,
    relay_room,
    relay_says,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "stand_in")

both_paths = pytest.mark.parametrize("path", PATHS)
OFF_HOLD_S = 120.0  # I26's hold of VT's "off", as it starts
STEP = 10.0
PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
HOUSE_FLAGS = ("fault", "stopped", "hot_water", "cutoff", "others_ask")
BOILER_FAULT = {
    Signal.LOW_PRESSURE_FAULT: "binary_sensor.fake_low_water",
    Signal.FAULT_INDICATION: "binary_sensor.fake_fault",
}


async def burning(
    rig: Rig, path: str = "water", relay: FakeRelay | None = None, **settings: Any
) -> House:
    """One room on a head with a valve that calls, VT's helper on, a burn of a minute going on."""
    head_room(rig, "living")
    rig.zones.set_helper("on")
    house = await holding_house(rig, path, relay, **settings)
    rig.flame = True
    await house.run(MINUTE)
    assert house.heats()
    return house


# --- R40: no burn for held valves alone --------------------------------------------------------


@both_paths
async def test_a_burn_ends_and_none_begins_while_only_a_held_valve_calls(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """The last room is warm, its valve is held for the pump and VT goes on counting it: the boiler
    is off after the two minutes of any "off" of VT's and is not lit again in the next half hour;
    the sensors say why, and nobody is told to miss heat."""
    house = await burning(rig, path, relay)
    hold(rig)
    off_after = await house.off_within(10 * MINUTE)
    assert off_after is not None
    assert OFF_HOLD_S <= off_after <= OFF_HOLD_S + STEP
    rig.flame = False
    sent = house.mark()
    steps = await house.run(30 * MINUTE)
    assert not house.lit(sent)
    assert {step.mode for step in steps} == {"idle"}
    assert all(ONLY in step.reasons for step in steps)
    assert not any("demand" in step.reasons for step in steps)
    assert {(step.call, step.no_heat, step.held) for step in steps} == {(ONLY, "off", "on")}
    assert house.told("reason") == ONLY
    assert house.told("may_start") is False
    house.only_own_calls()


@both_paths
async def test_the_boiler_goes_off_at_once_where_its_burner_already_stands(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """The burner has gone out by itself as the valve begins to be held: no two minutes, the boiler
    is told "off" at the next step."""
    house = await burning(rig, path, relay)
    rig.flame = False
    rig.live()
    hold(rig)
    off_after = await house.off_within(MINUTE)
    assert off_after is not None
    assert off_after <= STEP


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
async def test_a_vt_that_obeys_is_told_no_to_the_end_of_the_hold_and_nothing_swings(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, delay: int
) -> None:
    """VT, told "no", turns its helper off, which is not the end of anything: it goes on being told
    "no" for as long as the valve is held, the sensors stand still, and with the hold's end it is
    left alone again."""
    vt = obeying_vt(rig, delay=delay)
    head_room(rig, "living")
    house = await holding_house(rig, path, relay)
    house.before_step = vt.tick
    rig.flame = True
    await house.run(MINUTE + delay)
    assert house.heats()
    hold(rig)
    await house.run(OFF_HOLD_S + 2 * STEP)
    assert not house.heats()
    rig.flame = False
    sent = house.mark()
    steps = await house.run(17 * MINUTE)
    assert not house.lit(sent)
    assert rig.hass.states.get(rig.zones.helper).state == "off"
    assert vt.answers[-1] is False
    assert {(s.heats, ONLY in s.reasons, s.call, s.no_heat, s.held) for s in steps} == {
        (False, True, ONLY, "off", "on")
    }
    release(rig)
    vt.set_threshold(False)
    await house.run(3 * STEP)
    assert vt.answers[-1] is None
    assert house.held().state == "off"
    assert not house.lit(sent)


@both_paths
async def test_vt_is_told_no_from_the_first_step_of_a_hold(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Still in the two minutes the burn goes on, VT is already told that its call would bring no
    heat, and "Heating held" says so: the two are the same at every step."""
    api = install_vt(rig.hass)
    house = await burning(rig, path, relay)
    hold(rig)
    for index in range(20):
        if index == 15:
            release(rig)
            rig.zones.set_helper("off")
        await house.run(STEP)
        answer = api.get_central_boiler_decider().decide_central_boiler(asked())
        assert answer is (False if house.held().state == "on" else None)
        assert house.held().state == ("on" if index < 15 else "off"), index


@both_paths
async def test_another_room_that_calls_keeps_its_heat(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """One valve is held and the bath is cold: the bath's burn goes on, VT is told nothing."""
    api = install_vt(rig.hass)
    head_room(rig, "bath")
    house = await burning(rig, path, relay)
    hold(rig)
    steps = await house.run(15 * MINUTE)
    assert all(step.heats for step in steps)
    assert {step.held for step in steps} == {"off"}
    assert not any(ONLY in step.reasons for step in steps)
    assert api.get_central_boiler_decider().decide_central_boiler(asked()) is None


@both_paths
@pytest.mark.parametrize("who", ["living", "bath"])
async def test_a_room_that_turns_cold_during_a_hold_gets_heat_within_a_step(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, who: str
) -> None:
    """The boiler stands and a valve is held; the held room itself — VT opens its valve, so the
    hold is over — or another one wants heat: it comes with the next step."""
    head_room(rig, "bath", 0, asks=False)
    house = await burning(rig, path, relay)
    hold(rig)
    assert await house.off_within(10 * MINUTE) is not None
    rig.flame = False
    await house.run(5 * MINUTE)
    if who == "living":
        writer(rig).let_go()
    asking(rig, who)
    rig.zones.set_helper("on")
    within = await house.heats_within(MINUTE)
    assert within is not None
    assert within <= STEP
    await house.run(STEP)
    assert house.held().state == "off"
    assert "demand" in house.reasons()


@both_paths
@pytest.mark.parametrize("helper", ["on", "off"])
async def test_with_a_room_vt_tells_nothing_of_heating_follows_vt(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, helper: str
) -> None:
    """The bath's thermostat has been gone for a quarter of an hour: it may be the one VT calls
    for, so VT's helper is believed."""
    head_room(rig, "bath", 0, asks=False)
    house = await burning(rig, path, relay)
    rig.zones.set("bath", "unavailable")
    await house.run(15 * MINUTE)
    hold(rig)
    rig.zones.set_helper(helper)
    await house.run(5 * MINUTE)
    assert house.heats() is (helper == "on")
    assert house.held().state == "off"
    assert ONLY not in house.reasons()


@both_paths
@pytest.mark.parametrize("side", ["no_api", "asks_nobody", "raises", "zone_boiler_demand"])
async def test_no_end_of_a_burn_rests_on_vt(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, side: str
) -> None:
    """Whatever VT's side does with the answer — there is none to ask, it raises, or Zone Boiler
    Demand decides in the plugin's place — with its helper kept on for the held valve the boiler
    is off at the same time and stays off."""
    if side != "no_api":
        api = install_vt(rig.hass, core=side != "asks_nobody")
        if side == "raises":
            api.request_error = RuntimeError("no")
        if side == "zone_boiler_demand":
            MockConfigEntry(domain=ZBD).add_to_hass(rig.hass)
    house = await burning(rig, path, relay)
    hold(rig)
    off_after = await house.off_within(10 * MINUTE)
    assert off_after is not None
    assert OFF_HOLD_S <= off_after <= OFF_HOLD_S + STEP
    rig.flame = False
    sent = house.mark()
    rig.zones.set_helper("on")
    await house.run(20 * MINUTE)
    assert not house.lit(sent)
    assert house.held().state == "on"


async def test_a_tank_that_asks_is_heated_while_a_valve_is_held(rig: Rig, vt14: None) -> None:
    """A tank run by other automation asks as only a held valve is left: the boiler goes on for the
    tank; once it is hot, the boiler is off though VT's helper still stands on."""
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await burning(rig, circuits=with_tank())
    hold(rig)
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    assert all("circuit_asks" in step.reasons for step in steps[14:])
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(OFF_HOLD_S + 2 * STEP)
    assert not house.heats()
    assert ONLY in house.reasons()


@both_paths
async def test_gives_no_heat_is_told_for_a_cold_room_not_for_a_held_one(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """ "Gives no heat" is off while the only room VT counts is one held open for the pump; a cold
    room that the limit of open valves then keeps waiting turns it on, for the limit's reason."""
    head_room(rig, "bath", 0, asks=False)
    house = await burning(rig, path, relay, guard=True)
    hold(rig)
    assert await house.off_within(10 * MINUTE) is not None
    rig.flame = False
    await house.run(MINUTE)
    assert house.no_heat()[0] == "off"
    rig.zones.set_valve("bath", 10)
    asking(rig, "bath", share=0.1)
    await house.run(MINUTE)
    assert not house.heats()
    assert house.no_heat() == ("on", "valves_too_closed")
    assert house.told("reason") == "valves_too_closed"


async def through_a_pause(
    rig: Rig, path: str, relay: FakeRelay, room: dict[str, Any], opening: int, **settings: Any
) -> list[Seen]:
    """A burn, its end, and the least pause of five minutes after it while the room reads ``room``
    and its valve ``opening``; what each step left. The entry is removed at the end."""
    rig.freezer.move_to(START)
    rig.flame = False
    rig.gateway.calls.clear()
    relay.calls.clear()
    head_room(rig, "living")
    rig.live()
    rig.zones.set_helper("on")
    house = await holding_house(
        rig, path, relay, least_pause=True, least_pause_min=5, wait=2, **settings
    )
    await house.run(MINUTE)
    assert house.heats()
    quiet(rig, "living")
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    rig.zones.set_valve("living", opening)
    rig.zones.set("living", **room)
    steps = await house.run(4 * MINUTE)
    assert not any(step.heats for step in steps)
    assert rig.entry is not None
    await rig.switch(False)
    await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    return steps


@both_paths
@pytest.mark.parametrize("guard", [None, True], ids=["plain", "limit"])
@pytest.mark.parametrize(
    ("room", "opening", "plain"),
    [
        ({"on_percent": 0.04, "valve_open_percent": 4, "hvac_action": "idle"}, 0, "off"),
        ({"on_percent": 0.6, "valve_open_percent": 60, "hvac_action": "heating"}, 60, "on"),
        ({"on_percent": 0.0, "valve_open_percent": 0, "hvac_action": "idle"}, 0, "off"),
    ],
    ids=["a_small_share_and_shut", "calls", "warm"],
)
async def test_gives_no_heat_in_the_least_pause_is_the_same_with_the_option_on(
    rig: Rig,
    relay: FakeRelay,
    vt14: None,
    path: str,
    guard: bool | None,
    room: dict[str, Any],
    opening: int,
    plain: str,
) -> None:
    """The boiler rests for the least pause after heating and no valve is held: whether the room
    misses heat is told as in a house without this option — a room with a share of 4 % whose valve
    is shut misses none there; one that calls does."""
    without = await through_a_pause(
        rig, path, relay, room, opening, guard=guard, hold_last_valves=...
    )
    with_it = await through_a_pause(
        rig, path, relay, room, opening, guard=guard, hold_last_valves=True
    )
    assert with_it == without
    if guard is None:
        assert {step.no_heat for step in with_it[2:]} == {plain}


async def test_the_history_keeps_a_hold_of_valves_as_one_nobody_waits_for(
    rig: Rig, vt14: None
) -> None:
    """The analyses must not count these minutes as heat the plugin kept from anyone: the record
    says "held, nobody wanted heat"."""
    house = await burning(rig)
    began = rig.freezer.time_to_freeze.timestamp()
    hold(rig)
    await house.run(10 * MINUTE)
    release(rig)
    rig.zones.set_helper("off")
    await house.run(MINUTE)
    assert rig.entry is not None
    found = [s for s in rig.entry.runtime_data.history.held if s.t > began]
    kinds = [HoldKind(s.value) for s in found]
    assert kinds
    assert set(kinds[:-1]) <= {HoldKind.IDLE}
    assert HoldKind.IDLE in kinds
    assert kinds[-1] is HoldKind.NONE


@both_paths
@pytest.mark.parametrize(
    ("option", "new_enough"), [(False, True), (True, False)], ids=["off", "vt_13"]
)
async def test_a_valve_of_an_earlier_run_being_closed_calls_for_nothing_with_the_option_off(
    rig: Rig,
    relay: FakeRelay,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    option: bool,
    new_enough: bool,
) -> None:
    """The option was switched off, or VT went back to 13, and a valve held before the restart is
    still being closed: the boiler does not burn for it until its note is gone; from then on the
    same small share of VT's calls as in any house."""
    vt_holds(monkeypatch, new_enough)
    house = await burning(rig, path, relay, hold_last_valves=option)
    hold(rig, state="closing")
    assert await house.off_within(OFF_HOLD_S + 2 * STEP) is not None
    sent = house.mark()
    rig.flame = False
    steps = await house.run(10 * MINUTE)
    assert not house.lit(sent)
    assert all(ONLY in step.reasons for step in steps)
    assert writer(rig).last.house.on is False
    writer(rig).let_go()
    assert await house.heats_within(MINUTE) is not None
    assert ONLY not in house.reasons()


@both_paths
async def test_a_room_with_another_valve_open_keeps_its_heat(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """A room has two radiators: one valve is held, the other VT has open. The writer does not name
    that room among the held ones, so it calls as ever and the boiler goes on heating."""
    house = await burning(rig, path, relay)
    writer(rig).taking = {rig.zones.entities["living"]}
    hold(rig)
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    assert not any(ONLY in step.reasons for step in steps)
    assert {step.held for step in steps} == {"off"}
    writer(rig).taking = set()  # the other one closes too
    assert await house.off_within(OFF_HOLD_S + 2 * STEP) is not None


# --- the recorded past ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "settings",
    [{"hold_last_valves": True}, {"hold_last_valves": True, "least_pause": True}],
    ids=["alone", "with_the_least_pause"],
)
async def test_a_hold_read_back_from_the_recorder_is_one_nobody_waited_for(
    rig: Rig, recorded: Recorder, vt14: None, settings: dict[str, Any]
) -> None:
    """After a reinstall the past is read from what "Heating held" showed: an hour "on" for held
    valves alone was no heat kept from anyone, also with VT's helper on all that time, and is never
    taken for the limit's hold or the least pause."""
    entity = await registered(rig, guard=False, **settings)
    t0 = rig.freezer.time_to_freeze.timestamp()
    row(recorded, rig.zones.helper, t0 - 5 * HOUR, "on")
    row(recorded, entity, t0 - 4 * HOUR, "on", {"reason": ONLY})
    row(recorded, entity, t0 - 3 * HOUR, "off")
    await again(rig, copy=False)
    found = [(t, kind) for t, kind in plain(rig) if t < t0 - MINUTE]
    assert [kind for _t, kind in found] == ["idle", "none"]
    past = history(rig)
    assert past.hold_at(t0 - 3.5 * HOUR) is HoldKind.IDLE
    assert past.held_wanted_s(t0 - 5 * HOUR, t0 - 2 * HOUR) == 0.0


@pytest.mark.parametrize("option", [True, False])
async def test_the_history_keeps_what_was_held_where_only_this_option_is_on(
    rig: Rig, vt14: None, option: bool
) -> None:
    """With the limit, the cut-off and the least pause off: with this option on the record of holds
    is kept, its "nothing held" too; with it off there is none, as before."""
    await burning(rig, hold_last_valves=option)
    kept = plain(rig)
    assert bool(kept) is option
    assert {kind for _t, kind in kept} <= {"none", None}


@both_paths
async def test_hours_of_rooms_and_holds_with_a_vt_that_obeys(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Three hours of two rooms that call and stop by turns, the last valve held each time and VT
    asking and obeying the plugin: every burn begins with a room that calls, and none goes on more
    than two minutes after the last one stopped."""
    dice = random.Random(5)
    vt = obeying_vt(rig)
    head_room(rig, "bath", 0, asks=False)
    head_room(rig, "living")
    house = await holding_house(rig, path, relay)
    calls = {"living": True, "bath": False}
    held: str | None = None
    quiet_s = 0.0
    lit = house.heats()
    only_held = begun = 0
    for _ in range(36):  # five minutes each
        before = [room for room, on in calls.items() if on]
        calls = {room: dice.random() < 0.4 for room in calls}
        if held is not None and (calls[held] or any(calls.values())):
            release(rig, held)
            held = None
        for room, on in calls.items():
            if room != held:
                (asking if on else quiet)(rig, room)
        if before and not any(calls.values()):
            held = before[0]
            hold(rig, held)
        vt.set_threshold(any(calls.values()) or held is not None)
        for half_minute in range(10):
            vt.tick()
            rig.flame = house.heats()
            await house.run(30, step=30)
            quiet_s = 0.0 if any(calls.values()) else quiet_s + 30
            if house.heats() and not lit:
                begun += 1
                assert any(calls.values())
            lit = house.heats()
            if any(calls.values()) and half_minute:
                assert lit  # a room that calls is never left cold for a held valve
            if quiet_s > OFF_HOLD_S + 30:
                assert not lit
                only_held += held is not None
    assert only_held >= 10
    assert begun >= 3


# --- what control tells the writer: the house ----------------------------------------------------


async def test_a_plain_house_is_told_as_it_is(rig: Rig, vt14: None) -> None:
    """A room heats, no limit, no tank, no fault: every word control gives the writer, once."""
    house = await burning(rig)
    seen = writer(rig).last
    assert (seen.house.on, seen.house.controls) == (True, True)
    assert [name for name in HOUSE_FLAGS if getattr(seen.house, name) is not False] == []
    assert seen.house.guard_stop is None
    assert seen.heating is True
    assert (seen.run.heating, seen.run.flame, seen.run.relay) == (True, True, None)
    assert seen.run.hot_water is False
    assert seen.fitting == {rig.zones.entities["living"]}
    assert seen.before_stop_s == OFF_HOLD_S
    assert (seen.relays_on, seen.opening_s) == (None, 0.0)
    assert seen.guard_now == pytest.approx(rig.freezer.time_to_freeze.timestamp(), abs=1.0)
    # The rooms that call and the run of the water are the writer's own to fill.
    assert seen.house.calling == frozenset()
    steps = len(writer(rig).seen)
    await house.run(5 * STEP)
    assert len(writer(rig).seen) >= steps + 5  # told after every step


def told_nothing(rig: Rig) -> bool:
    """Control told the writer at every step that it has nothing to go by."""
    return bool(writer(rig).seen) and set(writer(rig).seen) == {None}


def bypass(entry_options: dict[str, Any]) -> None:
    """The house has a bypass or a low-loss header."""
    entry_options["boiler"]["bypass"] = True


@pytest.mark.parametrize("stored", [True, False, None, "true", 1, "on", [], {}])
async def test_only_a_stored_true_turns_the_option_on(rig: Rig, vt14: None, stored: Any) -> None:
    """What the settings hold is a word, a number or nothing: only a plain "yes" holds valves, and
    for anything else the writer is told nothing of the house; the boiler heats the same."""
    house = await burning(rig, hold_last_valves=stored)
    if stored is True:
        assert writer(rig).last.house.on is True
    else:
        assert told_nothing(rig)
    assert "control_error" not in house.control_state().attributes["blockers"]


async def test_an_option_never_stored_is_off(rig: Rig, vt14: None) -> None:
    await burning(rig, hold_last_valves=...)
    assert told_nothing(rig)


async def test_with_a_bypass_ticked_no_valve_is_to_be_held(rig: Rig, vt14: None) -> None:
    """The house has a bypass or a low-loss header: its pump always has a way, so the option does
    nothing."""
    await burning(rig, change=bypass)
    assert told_nothing(rig)


@pytest.mark.parametrize("new_enough", [True, False])
async def test_the_option_acts_only_with_a_vt_that_lets_valves_be_held(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, new_enough: bool
) -> None:
    vt_holds(monkeypatch, new_enough)
    await burning(rig)
    if new_enough:
        assert writer(rig).last.house.on is True
    else:
        assert told_nothing(rig)


@pytest.mark.parametrize("state", ["left", "closing"])
@pytest.mark.parametrize(
    ("option", "new_enough", "change"),
    [(False, True, None), (True, False, None), (True, True, bypass)],
    ids=["off", "vt_13", "bypass"],
)
async def test_with_a_note_of_an_earlier_run_the_writer_is_told_of_the_house(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    option: bool,
    new_enough: bool,
    change: Callable[[dict[str, Any]], None] | None,
    state: Any,
) -> None:
    """No valve may be held any more, but one of the run before is still to close: the writer hears
    what the boiler does, and that nothing is to be held, until the note is gone; then nothing."""
    vt_holds(monkeypatch, new_enough)
    valve = head_room(rig, "bath", 30, asks=False)
    left = HeldValve(rig.zones.entities["bath"], valve, state, 0.0)
    monkeypatch.setattr(StandInWriter, "earlier", (left,))
    house = await burning(rig, hold_last_valves=option, change=change)
    seen = writer(rig).last
    assert (seen.house.on, seen.house.controls, seen.run.heating) == (False, True, True)
    writer(rig).let_go()
    await house.run(2 * STEP)
    assert writer(rig).seen[-1] is None


def off_or_silent(rig: Rig) -> bool:
    """The writer knows control does not hold the boiler: told so, or told nothing."""
    seen = writer(rig).seen[-1]
    return seen is None or not seen.house.controls


@both_paths
async def test_control_switched_off_is_told_and_back_on_too(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    house = await burning(rig, path, relay)
    assert writer(rig).last.house.controls is True
    await rig.switch(False)
    await house.run(3 * STEP)
    assert off_or_silent(rig)
    await rig.switch(True)
    await house.run(3 * STEP)
    assert writer(rig).last.house.controls is True


async def test_control_latched_by_another_controller_is_told(rig: Rig, vt14: None) -> None:
    """Another controller keeps its own water temperature: the plugin hands the boiler back and
    holds no valve for a boiler it does not run."""
    house = await burning(rig)
    rig.gateway.forced = 60.0
    await house.run(5 * MINUTE)
    assert house.control_state().state == "handed_back"
    assert off_or_silent(rig)


async def test_control_waiting_for_the_boilers_link_is_told(rig: Rig, vt14: None) -> None:
    """The gateway is gone for ten minutes: control was handed back, or waits; no valve is held for
    a boiler nobody sees."""
    house = await burning(rig)
    rig.gateway.connected = False
    await house.run(10 * MINUTE)
    assert off_or_silent(rig)


@both_paths
async def test_a_failed_step_is_told_as_nothing_known(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A step of the plugin's own fails: the writer is told that control knows nothing, so that
    every valve it holds closes; the next good run tells of the house again."""
    house = await burning(rig, path, relay)
    house.allow_error = True

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("boom")

    with monkeypatch.context() as patch:
        patch.setattr(control_module, "loop_step", broken)
        await house.run(2 * STEP)
        assert writer(rig).seen[-1] is None
    await rig.switch(False)
    await rig.switch(True)
    house.allow_error = False
    await house.run(3 * STEP)
    assert writer(rig).last.house.controls is True


async def test_a_step_that_decides_nothing_is_told_as_nothing_known(
    rig: Rig, vt14: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control is not ready to decide, as while it settles what the last run left: nothing of the
    house is told, so no valve is held on by what was known before."""
    house = await burning(rig)

    async def not_ready(*_args: Any) -> bool:
        return False

    with monkeypatch.context() as patch:
        patch.setattr(control_module.ControlUnit, "_async_ready_to_decide", not_ready)
        await house.run(2 * STEP)
        assert writer(rig).seen[-1] is None
    await house.run(STEP)
    assert writer(rig).last.house.controls is True


@both_paths
@pytest.mark.parametrize("what", ["the look at the house", "the writer", "what the writer shows"])
async def test_an_error_around_the_writer_changes_nothing_in_control(
    rig: Rig,
    relay: FakeRelay,
    vt14: None,
    path: str,
    what: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Something fails at every step for ten minutes: working out what the writer is told, the
    writer as it is told, or what it shows. Heating goes on, a room that stops still ends the burn
    and one that calls begins the next, control hands nothing back; the log has the error once, not
    at every step, and once more where it comes back after it had worked again."""
    house = await burning(rig, path, relay)
    look, failing = control_module.ControlUnit._house_seen, False

    def house_seen(self: Any, *args: Any) -> Any:
        if failing:
            raise RuntimeError("the house cannot be worked out")
        return look(self, *args)

    monkeypatch.setattr(control_module.ControlUnit, "_house_seen", house_seen)

    def fails(on: bool) -> None:
        nonlocal failing
        if what == "the look at the house":
            failing = on
        elif what == "the writer":
            writer(rig).broken = on
        else:
            writer(rig).hidden = on

    def logged() -> int:
        errors = ("the house cannot be worked out", "the writer is broken", "nothing to show")
        return sum(any(e in (r.exc_text or "") for e in errors) for r in caplog.records)

    fails(True)
    told, sent = len(writer(rig).seen), house.mark()
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    assert len(writer(rig).seen) >= told + len(steps)  # still told, at every step
    if what == "the look at the house":
        assert set(writer(rig).seen[told:]) == {None}
    quiet(rig, "living")
    rig.zones.set_helper("off")
    assert await house.off_within(OFF_HOLD_S + 2 * STEP) is not None
    steps += await house.run(MINUTE)
    asking(rig, "living")
    rig.zones.set_helper("on")
    assert await house.heats_within(MINUTE) is not None
    steps += await house.run(MINUTE)
    assert {step.mode for step in steps} == {"heating", "idle"}
    assert house.control_state().attributes["blockers"] == []
    assert ("setpoint", 0.0) not in house.record()[sent:]  # the gateway's override is never let go
    assert logged() == 1
    fails(False)
    await house.run(2 * STEP)
    assert writer(rig).last.house.controls is True
    assert logged() == 1
    fails(True)
    await house.run(2 * STEP)
    assert logged() == 2


async def test_the_boilers_own_fault_is_told(rig: Rig, vt14: None) -> None:
    """The boiler has reported too little water for over five minutes and stands."""

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {s.value: e for s, e in BOILER_FAULT.items()}

    for entity in BOILER_FAULT.values():
        rig.hass.states.async_set(entity, "off")
    house = await burning(rig, change=faults)
    for entity in BOILER_FAULT.values():
        rig.hass.states.async_set(entity, "on")
    await house.run(6 * MINUTE)
    assert house.control_state().state == "boiler_fault"
    assert writer(rig).last.house.fault is True
    for entity in BOILER_FAULT.values():
        rig.hass.states.async_set(entity, STATE_UNAVAILABLE)
    await house.run(MINUTE)
    assert isinstance(writer(rig).last.house.fault, bool)


@both_paths
async def test_vts_stopped_is_told(rig: Rig, relay: FakeRelay, vt14: None, path: str) -> None:
    """VT's central mode goes to "Stopped": the rooms are off by it."""
    house = await burning(rig, path, relay)
    rig.zones.set(
        "living",
        "off",
        hvac_action="off",
        valve_open_percent=0,
        specific_states={"hvac_off_reason": "hvac_off_central_mode"},
    )
    rig.zones.set_helper("off")
    await house.run(2 * STEP)
    assert not house.heats()
    assert writer(rig).last.house.stopped is True


async def test_a_hot_water_draw_is_told_while_it_lasts(rig: Rig, vt14: None) -> None:
    """Somebody showers: told as it runs, in both places the writer reads it, and not after; a hot
    water signal that is lost is no draw."""
    house = await burning(rig)
    rig.dhw = True
    await house.run(2 * STEP)
    seen = writer(rig).last
    assert (seen.house.hot_water, seen.run.hot_water) == (True, True)
    for reading in (False, None):
        rig.dhw = reading  # type: ignore[assignment]
        await house.run(2 * STEP)
        seen = writer(rig).last
        assert (seen.house.hot_water, seen.run.hot_water) == (False, False)


@both_paths
async def test_the_outdoor_cut_off_is_told(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    rig.outdoor = 25.0
    rig.live()
    head_room(rig, "living")
    rig.zones.set_helper("on")
    house = await holding_house(rig, path, relay, cutoff=True)
    await house.run(MINUTE)
    assert house.told("reason") == "outdoor_cutoff"
    assert writer(rig).last.house.cutoff is True


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({"guard": True}, 25),
        ({"guard": True, "start": 70, "stop": 40}, 40),
        ({"guard": False}, None),
        ({"guard": None}, None),
        ({"guard": True, "start": 25, "stop": 50}, None),  # the two swapped: not to be used
        ({"guard": True, "stop": "abc"}, None),
        ({"guard": True, "stop": float("nan")}, None),
    ],
)
async def test_the_sum_the_limit_stops_below_is_told_where_it_can_be_used(
    rig: Rig, vt14: None, settings: dict[str, Any], expected: float | None
) -> None:
    head_room(rig, "living")
    rig.zones.set_helper("on")
    house = await holding_house(rig, **settings)
    await house.run(MINUTE)
    assert writer(rig).last.house.guard_stop == expected


@pytest.mark.parametrize(
    ("guard", "own_way", "told"),
    [(None, False, True), (None, True, True), (True, True, True), (True, False, False)],
)
async def test_a_tank_that_asks_is_told_where_it_takes_the_pumps_water(
    rig: Rig, vt14: None, guard: bool | None, own_way: bool, told: bool
) -> None:
    """With the limit on only a tank with its own way counts, as the limit reckons it; without the
    limit any circuit of other automation that asks does."""
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    circuits = with_tank(own_way=True) if own_way else with_tank()
    house = await burning(rig, guard=guard, circuits=circuits)
    assert writer(rig).last.house.others_ask is told
    for reading in ("off", STATE_UNAVAILABLE):
        rig.hass.states.async_set(FLOOR_ASKS, reading)
        await house.run(2 * STEP)
        assert writer(rig).last.house.others_ask is False


# --- what control tells the writer: the run of the water ------------------------------------------


@both_paths
async def test_heating_for_the_rooms_is_told_apart_from_a_tanks(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """While the rooms heat it is told so; once they stop it is not."""
    house = await burning(rig, path, relay)
    seen = writer(rig).last
    assert (seen.heating, seen.run.heating) == (True, True)
    quiet(rig, "living")
    rig.zones.set_helper("off")
    rig.flame = False
    await house.run(3 * STEP)
    seen = writer(rig).last
    assert (seen.heating, seen.run.heating) == (False, False)


async def test_a_burn_for_a_tank_alone_is_no_burn_of_the_rooms(rig: Rig, vt14: None) -> None:
    """The limit on, no room calls, a tank with its own way heats: no water of the rooms' moves for
    it."""
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    head_room(rig, "living", 0, asks=False)
    house = await holding_house(rig, guard=True, circuits=with_tank(own_way=True))
    await house.run(MINUTE)
    assert house.heats()
    seen = writer(rig).last
    assert (seen.heating, seen.run.heating) == (False, False)


@pytest.mark.parametrize(
    ("flame", "expected"), [(True, True), (False, False), (None, None)], ids=str
)
async def test_the_flame_is_told_as_it_reads(
    rig: Rig, vt14: None, flame: bool | None, expected: bool | None
) -> None:
    house = await burning(rig)
    rig.flame = flame
    await house.run(2 * STEP)
    assert writer(rig).last.run.flame is expected


@pytest.mark.parametrize(
    ("reading", "expected"), [("on", True), ("off", False), (STATE_UNAVAILABLE, None)]
)
async def test_the_boilers_own_relay_is_told_as_it_reads(
    rig: Rig, relay: FakeRelay, vt14: None, reading: str, expected: bool | None
) -> None:
    """The boiler is switched by a relay: what the relay itself reads, which another hand may have
    changed."""
    await burning(rig, "relay", relay)
    before = len(writer(rig).seen)
    rig.hass.states.async_set(RELAY, reading)
    assert rig.entry is not None
    await rig.entry.runtime_data.async_refresh()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(STEP)
    found = [seen.run.relay for seen in writer(rig).seen[before:] if seen is not None]
    assert expected in found  # the plugin may put it back where another hand moved it


def with_pump(entry_options: dict[str, Any]) -> None:
    entry_options["signals"][Signal.PUMP_RUNNING.value] = PUMP


async def burn_and_overrun(rig: Rig, house: House, overrun: float) -> None:
    """A burn for the rooms with the pump on, and then the burner out and the pump running on."""
    rig.hass.states.async_set(PUMP, "on")
    rig.flame = True
    await house.run(3 * MINUTE)
    rig.flame = False
    await house.run(overrun)


@pytest.mark.parametrize("counts_pauses", [False, True])
async def test_the_pump_is_told_only_once_it_was_seen_running_on_after_a_burn(
    rig: Rig, vt14: None, counts_pauses: bool
) -> None:
    """Any on/off sensor may be picked for the pump, so its word counts only after the plugin has
    seen it run on after a burn — whether or not "the boiler's own pauses" are counted in the
    settings. Until then the writer is told "not known"."""

    def change(entry_options: dict[str, Any]) -> None:
        with_pump(entry_options)
        entry_options["boiler"]["count_pauses"] = counts_pauses

    rig.hass.states.async_set(PUMP, "on")
    house = await burning(rig, change=change)
    assert writer(rig).last.run.pump is None
    await burn_and_overrun(rig, house, 2 * STEP)
    assert writer(rig).last.run.pump is None  # on for 20 seconds only
    await house.run(3 * STEP)
    assert writer(rig).last.run.pump is True
    rig.hass.states.async_set(PUMP, "off")
    await house.run(2 * STEP)
    assert writer(rig).last.run.pump is False
    rig.hass.states.async_set(PUMP, STATE_UNAVAILABLE)
    await house.run(2 * STEP)
    assert writer(rig).last.run.pump is None


async def test_a_pump_that_stands_through_a_burn_is_believed_no_more(rig: Rig, vt14: None) -> None:
    """The sensor picked for the pump reads off for over a minute while the burner heats the rooms:
    it is not the pump's, and its word is no longer told."""
    rig.hass.states.async_set(PUMP, "on")
    house = await burning(rig, change=with_pump)
    await burn_and_overrun(rig, house, MINUTE)
    assert writer(rig).last.run.pump is True
    rig.flame = True
    rig.hass.states.async_set(PUMP, "off")
    await house.run(2 * MINUTE)
    assert writer(rig).last.run.pump is None


async def test_a_sensor_that_follows_the_flame_is_never_told_as_the_pump(
    rig: Rig, vt14: None
) -> None:
    """The flame's entity, or one that goes off with it, was picked for the pump: it is never
    believed, over several burns."""
    rig.hass.states.async_set(PUMP, "on")
    house = await burning(rig, change=with_pump)
    for _ in range(3):
        rig.flame = True
        rig.hass.states.async_set(PUMP, "on")
        await house.run(3 * MINUTE, step=30)
        rig.flame = False
        rig.hass.states.async_set(PUMP, "off")
        await house.run(3 * MINUTE, step=30)
    assert {seen.run.pump for seen in writer(rig).seen if seen is not None} == {None}


async def test_a_house_with_no_pump_signal_is_told_as_not_known(rig: Rig, vt14: None) -> None:
    house = await burning(rig)
    rig.flame = False
    await house.run(MINUTE)
    assert writer(rig).last.run.pump is None


# --- what control tells the writer: the time before a stop, the relays ---------------------------


@pytest.mark.parametrize(("wait", "expected"), [(2, 120.0), (5, 300.0), (10, 600.0)])
async def test_the_time_before_a_stop_is_the_limits_wait_where_the_limit_is_on(
    rig: Rig, vt14: None, wait: int, expected: float
) -> None:
    """How long the plugin may still heat with the valves shut: with the limit, its wait."""
    await burning(rig, guard=True, wait=wait)
    assert writer(rig).last.before_stop_s == expected


async def test_the_relays_and_their_opening_time_are_told_with_the_limit(
    rig: Rig, vt14: None
) -> None:
    """A room with an on/off actuator beside the held one: since when its relay is on, and how long
    its actuator takes to open."""
    actuator = relay_room(rig, "bath", "on")
    await burning(rig, guard=True, opening=4)
    seen = writer(rig).last
    assert seen.opening_s == 4 * MINUTE
    assert seen.relays_on is not None
    assert [device for device, _since in seen.relays_on] == [actuator]
    assert all(since <= seen.guard_now for _device, since in seen.relays_on)
    relay_says(rig, actuator, "off")
    await rig.advance(2 * STEP)
    assert writer(rig).last.relays_on == ()


# --- what control tells the writer: the rooms that fit --------------------------------------------


def zones_on(rig: Rig, **circuits: list[str]) -> dict[str, list[str]]:
    return {name: [rig.zones.entities[room] for room in rooms] for name, rooms in circuits.items()}


@pytest.mark.parametrize(
    ("second", "fits"),
    [
        (
            {
                "control": "unmixed_shared",
                "unmixed_underfloor": "no",
                "water_choice": "fixed",
                "water_temperature": 35,
            },
            True,
        ),
        ({"control": "passive_fixed", "fixed_temperature": 35}, True),
        ({"control": "separate", "needed_temperature": 40}, False),
    ],
    ids=["straight", "fixed_valve", "other_automation"],
)
async def test_the_rooms_that_fit_by_their_circuit(
    rig: Rig, vt14: None, second: dict[str, Any], fits: bool
) -> None:
    """A valve can be held only where its room's water comes straight from the boiler or through a
    fixed mixing valve: one behind a valve of other automation may get no water at all."""
    head_room(rig, "bath", 0, asks=False)
    rooms = zones_on(rig, main=["living"], floor=["bath"])
    circuits = [
        {**STRAIGHT_CIRCUIT, "zones": rooms["main"], "water_choice": "main_curve"},
        {"id": "floor", "zones": rooms["floor"], **second},
    ]

    def change(entry_options: dict[str, Any]) -> None:
        entry_options["circuits"] = circuits

    await burning(rig, change=change)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    assert writer(rig).last.fitting == ({living, bath} if fits else {living})


async def test_a_room_behind_a_mixing_valve_the_plugin_runs_does_not_fit(
    rig: Rig, vt14: None
) -> None:
    """The plugin shuts its mixing valve as heating ends, so a radiator behind it gives the pump no
    way."""
    head_room(rig, "bath", 0, asks=False)
    devices(rig.hass)

    def change(entry_options: dict[str, Any]) -> None:
        entry_options["circuits"] = mixing_options(rig)["circuits"]

    await burning(rig, change=change)
    assert writer(rig).last.fitting == {rig.zones.entities["living"]}


async def test_a_room_on_two_circuits_fits_only_where_both_do(rig: Rig, vt14: None) -> None:
    """The bath has a radiator straight from the boiler and a floor behind other automation's
    valve: as one of the two does not fit, its valve is not held."""
    rig.zones.add("bath")
    valves = rig.zones.give_valves("bath", [0, 0], kind="over_climate_valve")
    quiet(rig, "bath")
    bath, living = rig.zones.entities["bath"], rig.zones.entities["living"]

    def circuits(second: dict[str, Any]) -> Callable[[dict[str, Any]], None]:
        def change(entry_options: dict[str, Any]) -> None:
            entry_options["circuits"] = [
                {**STRAIGHT_CIRCUIT, "zones": [living, bath], "devices": {bath: [valves[0]]}},
                {"id": "floor", "zones": [bath], "devices": {bath: [valves[1]]}, **second},
            ]

        return change

    await burning(rig, change=circuits({"control": "separate", "needed_temperature": 40}))
    assert writer(rig).last.fitting == {living}


async def test_a_room_outside_the_boiler_on_purpose_does_not_fit(rig: Rig, vt14: None) -> None:
    """A radiator the owner left out of the boiler's rooms is none the plugin moves."""
    head_room(rig, "bath", 100, asks=False)
    bath = rig.zones.entities["bath"]

    def change(entry_options: dict[str, Any]) -> None:
        entry_options["circuits"] = [{**STRAIGHT_CIRCUIT, "outside_boiler": [bath]}]

    await burning(rig, change=change)
    assert bath not in writer(rig).last.fitting


async def test_a_hold_marks_its_room_and_valve_for_control(rig: Rig, vt14: None) -> None:
    """R10: a held valve stands open at 60 % and counts for nothing in the limit's sum; once it is
    let go it counts again."""
    house = await burning(rig, guard=True)
    assert rig.entry is not None
    status = rig.entry.runtime_data.control.status
    assert status.guard.sum_pct == pytest.approx(60.0)
    hold(rig)
    await house.run(STEP)
    assert rig.entry.runtime_data.control.status.guard.sum_pct == pytest.approx(0.0)
    writer(rig).let_go()
    asking(rig, "living")
    await house.run(STEP)
    assert rig.entry.runtime_data.control.status.guard.sum_pct == pytest.approx(60.0)


# --- the option off, or VT older than 14 (contract, section 5: "What must not change") ------------
# The same hours of a house are played twice in each test, once with the option never stored and
# once as the test says. Each takes two to three seconds: what must be the same is the whole run,
# not one step of it.


@dataclass
class Played:
    writes: list[Any]  # what the boiler was told, in order
    told: list[Seen]  # what each step left
    entities: set[str]
    reads: int  # how often the rooms' valves were read
    diagnostics: set[str]  # the names of control's diagnostics
    on: bool  # what the writer was told of the option


def turns(rig: Rig, actuator: str) -> list[Callable[[], None]]:
    """A day's turns in short: the rooms call and stop, hot water runs, a valve is lost, a relay
    clicks, VT's "Stopped" and back, a colder day."""

    def bath_stops() -> None:
        quiet(rig, "bath")
        rig.zones.set_helper("off")

    def living_calls() -> None:
        asking(rig, "living")
        rig.zones.set_helper("on")

    def stopped() -> None:
        reason = {"hvac_off_reason": "hvac_off_central_mode"}
        rig.zones.set("living", "off", hvac_action="off", specific_states=reason)
        rig.zones.set_helper("off")

    return [
        living_calls,
        lambda: asking(rig, "bath"),
        lambda: quiet(rig, "living"),
        lambda: setattr(rig, "dhw", True),
        lambda: setattr(rig, "dhw", False),
        lambda: relay_says(rig, actuator, "on"),
        lambda: lose(rig, "living"),
        bath_stops,
        lambda: lose(rig, "living", "60"),
        living_calls,
        stopped,
        living_calls,
        lambda: setattr(rig, "outdoor", -5.0),
    ]


async def play(
    rig: Rig, path: str, relay: FakeRelay, monkeypatch: pytest.MonkeyPatch, **settings: Any
) -> Played:
    """The whole run on a fresh entry, removed at its end."""
    rig.freezer.move_to(START)
    rig.flame, rig.dhw, rig.outdoor = False, False, OUTDOOR
    rig.zones.set_helper("off")
    head_room(rig, "living", asks=False)
    actuator = relay_room(rig, "bath", "off", asks=False)
    rig.live()
    rig.gateway.calls.clear()
    relay.calls.clear()
    reads = 0
    openings = VThermLink.openings

    def counted(self: VThermLink, *args: Any, **kwargs: Any) -> Any:
        nonlocal reads
        reads += 1
        return openings(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(VThermLink, "openings", counted)
        house = await holding_house(rig, path, relay, **settings)
        told = []
        for turn in turns(rig, actuator):
            turn()
            rig.flame = house.heats()
            told += await house.run(2 * MINUTE, step=30)
    entry = rig.entry
    assert entry is not None
    entities = {
        found.unique_id.removeprefix(entry.entry_id)
        for found in er.async_entries_for_config_entry(er.async_get(rig.hass), entry.entry_id)
    }
    seen = [one for one in writer(rig).seen if one is not None]
    diagnostics = await async_get_config_entry_diagnostics(rig.hass, entry)
    played = Played(
        house.record(),
        told,
        entities,
        reads,
        set(diagnostics) | set(diagnostics.get("control") or {}),
        any(one.house.on for one in seen),
    )
    await rig.switch(False)
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    return played


@both_paths
@pytest.mark.parametrize("guard", [None, True], ids=["plain", "limit"])
@pytest.mark.parametrize(
    ("stored", "new_enough"),
    [(False, True), (True, False), ("true", True)],
    ids=["off", "vt_13", "a_word"],
)
async def test_off_the_house_is_as_ever(
    rig: Rig,
    relay: FakeRelay,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    guard: bool | None,
    stored: Any,
    new_enough: bool,
) -> None:
    """The option off, on with a VT too old for it, or junk in the settings: over the same turns the
    boiler, the sensors, the entities and the readings are those of a house without the option."""
    vt_holds(monkeypatch, new_enough)
    plain = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=...)
    off = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=stored)
    heating = [step.heats for step in plain.told]
    assert any(heating)
    assert not all(heating)
    assert off.writes == plain.writes
    assert off.told == plain.told
    assert off.entities == plain.entities
    assert off.diagnostics == plain.diagnostics
    assert not any("valve_held" in key or "valve_not_closed" in key for key in off.entities)
    assert off.reads == plain.reads
    assert (off.reads == 0) is (guard is None)
    assert off.on is plain.on is False


@both_paths
@pytest.mark.parametrize("guard", [None, True], ids=["plain", "limit"])
async def test_on_with_nothing_held_the_boiler_gets_the_same(
    rig: Rig, relay: FakeRelay, monkeypatch: pytest.MonkeyPatch, path: str, guard: bool | None
) -> None:
    """The option on and no valve held all day: step by step the boiler and the sensors are those
    of a house without it, "Heating held" with them: there and off, where no other hold is on."""
    vt_holds(monkeypatch, True)
    plain = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=...)
    on = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=True)
    assert on.on is True
    assert on.writes == plain.writes
    assert not any(ONLY in step.reasons for step in on.told)
    if guard is None:
        assert {step.held for step in on.told} == {"off"}
    assert on.told == plain.told


# --- the least pause and a held valve at once (B2) ----------------------------------------------

PAUSE = "least_pause"
PAUSE_S = 5 * MINUTE


def order(steps: list[Seen]) -> list[str]:
    """Which of the two reasons each step names, a change only: the pause first where both,
    "burn" where neither."""
    found: list[str] = []
    for step in steps:
        word = PAUSE if PAUSE in step.reasons else ONLY if ONLY in step.reasons else "burn"
        if not found or found[-1] != word:
            found.append(word)
    return found


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
async def test_the_pause_and_a_held_valve_follow_each_other_with_no_gap(
    rig: Rig, relay: FakeRelay, vt14: None, path: str, delay: int
) -> None:
    """Z34, E14: the last valve is held from the burn to the tenth minute. The burn ends when
    VT's own two minutes are over, the least pause of five minutes follows, and held valves alone
    are the reason again at its end: "Heating held" is on all the time, VT is answered "no" at every
    question, and the boiler is never asked to heat."""
    vt = obeying_vt(rig, delay=delay)
    head_room(rig, "living")
    house = await holding_house(rig, path, relay, least_pause=True, least_pause_min=5)

    def before(elapsed: float) -> None:
        vt.tick(elapsed)
        rig.flame = house.heats()

    house.before_step = before
    await house.run(MINUTE + delay)
    assert house.heats()
    hold(rig)
    asked_before = len(vt.answers)
    steps = await house.run(10 * MINUTE)
    # VT's own two minutes of "off" run first (the burn goes on), then the held valve ends the
    # burn, then the pause, then the held valve again: nothing between any two of them.
    assert order(steps) == ["burn", ONLY, PAUSE, ONLY]
    assert {step.held for step in steps} == {"on"}
    assert {step.no_heat for step in steps} == {"off"}
    burning = [step for step in steps if step.heats]
    assert OFF_HOLD_S <= burning[-1].at <= OFF_HOLD_S + 2 * STEP
    assert not any(step.heats for step in steps[len(burning) :])
    paused = [step for step in steps if PAUSE in step.reasons]
    assert PAUSE_S - 2 * STEP <= len(paused) * STEP <= PAUSE_S + 2 * STEP
    assert PAUSE_S <= paused[-1].at - burning[-1].at + STEP <= PAUSE_S + 3 * STEP
    assert set(vt.answers[asked_before:]) == {False}
    assert house.told("reason") == ONLY
    assert house.told("may_start") is False
    release(rig)
    vt.set_threshold(False)
    await house.run(3 * STEP)
    assert house.held().state == "off"
    assert not house.heats()


@both_paths
async def test_another_room_that_calls_in_the_pause_is_heated_at_its_end_and_no_sooner(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Z34, E14: a valve is held, the burn has ended and the pause runs; a second room that turns
    cold in its third minute waits for the pause's end like any call — "Gives no heat" on with
    the pause's reason — and is heated then, not five minutes after it asked. The held valve
    does not bring the burn back by itself."""
    head_room(rig, "bath", 0, asks=False)
    house = await burning(rig, path, relay, least_pause=True, least_pause_min=5)
    hold(rig)
    assert await house.off_within(10 * MINUTE) is not None
    ended = rig.freezer.time_to_freeze.timestamp()
    rig.flame = False
    await house.run(2 * MINUTE + 30)
    sent = house.mark()
    asking(rig, "bath")
    rig.zones.set_helper("on")
    steps = await house.run(PAUSE_S - (rig.freezer.time_to_freeze.timestamp() - ended) - 30)
    assert not house.lit(sent)
    assert {PAUSE in step.reasons for step in steps} == {True}
    assert house.no_heat() == ("on", PAUSE)
    began = await house.heats_within(2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= rig.freezer.time_to_freeze.timestamp() - ended <= PAUSE_S + 40
    await house.run(STEP)
    assert PAUSE not in house.reasons()
    assert ONLY not in house.reasons()
    assert house.no_heat()[0] == "off"


# --- a held valve and another hold at once (B6) -------------------------------------------------


@both_paths
async def test_the_limit_is_named_before_held_valves_where_both_hold(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Z33: the limit of open valves is on and the only open valve is held for the pump: the
    held valve is no opening for the limit, so the limit holds, and it is the limit that is named
    — on "Heating held", in the reasons and in "Gives no heat" — never held valves alone. The
    boiler is off and nothing lights it."""
    house = await burning(rig, path, relay, guard=True)
    hold(rig)
    assert await house.off_within(10 * MINUTE) is not None
    rig.flame = False
    sent = house.mark()
    steps = await house.run(5 * MINUTE)
    assert not house.lit(sent)
    assert {TOO_CLOSED in step.reasons for step in steps} == {True}
    assert not any(ONLY in step.reasons for step in steps)
    assert house.told("reason") == TOO_CLOSED
    assert house.told("may_start") is False
    assert house.held().state == "on"
    assert house.call_reason() == TOO_CLOSED


@both_paths
async def test_the_outdoor_cut_off_is_named_before_held_valves_where_both_hold(
    rig: Rig, relay: FakeRelay, vt14: None, path: str
) -> None:
    """Z33: the outdoor cut-off is on, the day turns warm and the only open valve is held for the
    pump: the cut-off is named, not held valves alone, and the boiler is not lit."""
    house = await burning(rig, path, relay, cutoff=True)
    hold(rig)
    rig.outdoor = 25.0
    rig.live()
    assert await house.off_within(10 * MINUTE) is not None
    rig.flame = False
    sent = house.mark()
    steps = await house.run(5 * MINUTE)
    assert not house.lit(sent)
    assert {ONLY in step.reasons for step in steps} == {True}  # held valves alone, for now
    for _ in range(400):  # the curve's mean follows the warm day within hours
        await rig.advance(MINUTE, step=MINUTE)
        if rig.state("binary_sensor", "outdoor_cutoff").state == "on":
            break
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "on"
    await house.run(2 * MINUTE)
    assert not house.lit(sent)
    assert "outdoor_cutoff" in house.reasons()
    assert ONLY not in house.reasons()
    assert house.told("reason") == "outdoor_cutoff"
    assert house.told("may_start") is False
