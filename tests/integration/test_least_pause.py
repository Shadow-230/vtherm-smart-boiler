"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R13, R15 to R20, "Who wins", "What
Smart Boiler gives out", "Restart, unload, crash"; contract
``research/2026-12-31-plan-w61/contract-pause.md``, C): the least pause after heating in Home
Assistant at control's level, on the gateway's path and the relay's.

Written from the plan, not from the code. What each test asserts is what the owner and the boiler
meet: when the boiler is asked to heat again (to the step), what the sensors say meanwhile, that
hot water is left alone, that nothing rests on VT's side, and what a restart, a wrong stored value
and a wrong setting do. The pure rules are in ``tests/core/test_least_times.py`` and
``tests/core/test_controller_least_pause.py``.
"""

# The control tests' ``rig`` and ``relay`` fixtures, and the decider tests' ``fresh_api``, are
# imported by name: each test's parameter of that name is the fixture pytest injects.
# ruff: noqa: F811

from __future__ import annotations

import copy
import json
import math
from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.core import CoreState
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.websocket_api import journal_view

from .harness import restart_entry
from .test_boiler_decider import ZBD, asked, fresh_api, install_vt  # noqa: F401
from .test_control import (  # the fixtures come with them
    FLOOR_ASKS,
    START,
    FakeRelay,
    Rig,
    control_key,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
)
from .valve_guard_house import (
    LONG_ISSUE,
    MINUTE,
    NOT_KNOWN,
    PATHS,
    House,
    asking,
    lose,
    obeying_vt,
    open_house,
    quiet,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
PAUSE = "least_pause"
INVALID_ISSUE = "least_pause_invalid"
HOUR = 60 * MINUTE
PAUSE_S = 5 * MINUTE


def now(rig: Rig) -> float:
    return rig.freezer.time_to_freeze.timestamp()


async def heated_house(
    rig: Rig, path: str, relay: FakeRelay | None, *, minutes: Any = 5, **settings: Any
) -> House:
    """One room on a valve that asks, VT's helper on, the pause on (and no other hold), a burn
    running."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(
        rig, path, relay, guard=None, least_pause=True, least_pause_min=minutes, **settings
    )
    await house.run(MINUTE)
    assert house.heats()
    return house


async def stop(house: House, rig: Rig) -> float:
    """The room is satisfied and VT's helper off: the plugin turns heating off once VT's "off"
    has held its two minutes. Returns the moment it did (a step's, to the second)."""
    quiet(rig, "living")
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    return now(rig)


def call_again(rig: Rig) -> None:
    """The room asks again and VT's helper is on."""
    asking(rig, "living")
    rig.zones.set_helper("on")


async def first_heat(house: House, rig: Rig, limit: float) -> float | None:
    """The moment the boiler is asked to heat again, ``None`` where not within ``limit``."""
    if await house.heats_within(limit) is None:
        return None
    return now(rig)


# --- the pause itself ------------------------------------------------------------------------


@both_paths
async def test_the_boiler_is_not_asked_to_heat_until_five_minutes_after_it_was_turned_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R13, R17: the least is counted from the step at which the plugin turned heating off: a
    room that calls at once and VT's "on" change nothing until then, and then heat comes within
    a step. Nothing is written to the boiler meanwhile."""
    house = await heated_house(rig, path, relay)
    stopped = await stop(house, rig)
    call_again(rig)
    sent = house.mark()
    steps = await house.run(PAUSE_S - 20)
    assert not house.lit(sent)
    assert not any(step.heats for step in steps)
    assert {PAUSE in step.reasons for step in steps} == {True}
    assert {step.call for step in steps} == {PAUSE}
    house.only_own_calls()
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 20


@both_paths
@pytest.mark.parametrize("minutes", [3, 10])
async def test_the_least_is_the_minutes_set(
    rig: Rig, relay: FakeRelay, path: str, minutes: int
) -> None:
    """R15: 3 and 10 minutes, the ends of the range, are kept to the step."""
    house = await heated_house(rig, path, relay, minutes=minutes)
    stopped = await stop(house, rig)
    call_again(rig)
    sent = house.mark()
    await house.run(minutes * MINUTE - 20)
    assert not house.lit(sent)
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert minutes * MINUTE <= began - stopped <= minutes * MINUTE + 20


@both_paths
async def test_the_signals_tell_the_pause_while_it_holds_a_call_back(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R18, R19, "What Smart Boiler gives out": the reason, the call's reason, "Gives no heat" on
    with its reason, and "Heating held" on with the pause's reason — while the room calls; the
    sensor "Heating held" exists with the pause the only option on."""
    house = await heated_house(rig, path, relay)
    assert house.has("heating_held")
    stopped = await stop(house, rig)
    # "Heating held" does not look at whether a room calls: were VT to call now, no heat would
    # come. It is on from the step the burn ended.
    assert house.held().state == "on"
    assert house.told("reason") == PAUSE
    assert house.told("may_start") is False
    call_again(rig)
    await house.run(60)
    assert PAUSE in house.reasons()
    assert house.call_reason() == PAUSE
    assert house.no_heat() == ("on", PAUSE)
    assert house.held().state == "on"
    assert house.told("reason") == PAUSE
    state = house.control_state()
    assert state.attributes["heating_on"] is False
    until = state.attributes.get("pause_until")
    assert until is None or until  # the moment the pause ends, when control tells it
    await house.run(PAUSE_S)
    assert now(rig) - stopped > PAUSE_S
    assert house.heats()
    assert PAUSE not in house.reasons()
    assert house.no_heat()[0] == "off"
    assert house.held().state == "off"


@both_paths
async def test_a_room_that_does_not_call_is_told_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R18, R19: the pause is a reason, a call's reason and the "Gives no heat" reason only where
    it keeps a call back; "Heating held" says it holds, whoever calls."""
    house = await heated_house(rig, path, relay)
    await stop(house, rig)
    steps = await house.run(2 * MINUTE)
    assert not any(PAUSE in step.reasons for step in steps)
    assert not any(step.call == PAUSE for step in steps)
    assert {step.no_heat for step in steps} == {"off"}
    assert {step.held for step in steps} == {"on"}
    assert house.no_heat()[1] != PAUSE


@both_paths
async def test_without_the_option_the_boiler_comes_back_as_it_did_and_nothing_is_held(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A day without the option is what it was: heat returns within the first steps, nothing is
    held, and the sensor "Heating held" says so."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, guard=None, least_pause=False)
    await house.run(MINUTE)
    assert house.heats()
    assert house.held().state == "off"
    stopped = await stop(house, rig)
    call_again(rig)
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert began - stopped < 60
    assert house.held().state == "off"
    assert PAUSE not in house.reasons()


@both_paths
async def test_hot_water_is_left_alone_and_the_pause_goes_on_counting(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17, "Hot water": a draw in the pause does not stop it, shorten it or start it again;
    the plugin calls nothing but its own path's services."""
    house = await heated_house(rig, path, relay)
    stopped = await stop(house, rig)
    call_again(rig)
    rig.dhw = True
    sent = house.mark()
    await house.run(PAUSE_S - 30)
    assert not house.lit(sent)
    house.only_own_calls()
    assert PAUSE in house.reasons()
    rig.dhw = False
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 20


@pytest.mark.parametrize("own_way", [False, True])
async def test_a_tank_that_asks_in_the_pause_waits_for_it_too(rig: Rig, own_way: bool) -> None:
    """ "Who wins" (the pause is above a passing circuit): no run heats in a pause, a tank's call
    included, ticked "has its own way" or not; heat comes at the pause's end."""
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, least_pause=True, circuits=with_tank(own_way=own_way))
    await house.run(MINUTE)
    assert house.heats()
    stopped = await stop(house, rig)
    call_again(rig)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    sent = house.mark()
    await house.run(PAUSE_S - 30)
    assert not house.lit(sent)
    assert not house.heats()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40


async def test_control_switched_off_and_on_again_in_the_pause_waits_for_its_rest_only(
    rig: Rig,
) -> None:
    """R16: a hand-back is no stop and no reason to shorten or lengthen; the pause went on
    counting while control was off, and ends at the same moment."""
    house = await heated_house(rig, "water", None)
    stopped = await stop(house, rig)
    call_again(rig)
    await house.run(60)
    await rig.switch(False)
    await house.run(60)
    await rig.switch(True)
    sent = house.mark()
    await house.run(PAUSE_S - (now(rig) - stopped) - 30)
    assert not house.lit(sent)
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40


# --- VT's side -------------------------------------------------------------------------------


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
async def test_a_vt_that_obeys_heats_at_the_pauses_end_with_no_gap_in_the_signal(
    rig: Rig, relay: FakeRelay, path: str, delay: int
) -> None:
    """R13, R19, R20: VT obeys the plugin's "no" in the pause and turns its helper off, and its
    activation delay (0 or 120 s) begins as "held" ends, one delay before the pause: heat comes
    at the pause's end, not before and not much later, "Gives no heat" on through the whole
    wait and off once heat comes — one "on", one "off"."""
    vt = obeying_vt(rig, delay=delay)
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, guard=None, least_pause=True)
    house.before_step = vt.tick
    await house.run(MINUTE + delay)
    assert house.heats()
    vt.set_threshold(False)
    quiet(rig, "living")
    assert await house.off_within(10 * MINUTE) is not None
    stopped = now(rig)
    asking(rig, "living")
    vt.set_threshold(True)
    steps = await house.run(PAUSE_S + delay + 5 * MINUTE)
    first = next(index for index, step in enumerate(steps) if step.heats)
    began = stopped + steps[first].at
    assert began >= stopped + PAUSE_S  # never before the pause's end
    assert steps[first].at <= PAUSE_S + 40
    assert all(step.heats for step in steps[first:])
    assert not any(step.heats for step in steps[:first])
    # "Gives no heat" is on through the wait and off once heat comes: one "on", one "off" — the
    # "off" may come in the step before the write does, never earlier and never twice.
    signal = [step.no_heat for step in steps]
    off_at = signal.index("off")
    assert first - 1 <= off_at <= first
    assert set(signal[:off_at]) == {"on"}
    assert set(signal[off_at:]) == {"off"}
    # R13: "Heating held" ends one VT delay before the pause does, and stays off.
    released = next(index for index, step in enumerate(steps) if step.held == "off")
    assert {step.held for step in steps[released:]} == {"off"}
    assert PAUSE_S - delay - 20 <= steps[released].at <= PAUSE_S - delay + 10


@both_paths
@pytest.mark.parametrize(
    "side", ["no_api", "asks_nobody", "raises", "never_asks", "zone_boiler_demand", "obeys"]
)
async def test_no_safeguard_rests_on_vt(rig: Rig, relay: FakeRelay, path: str, side: str) -> None:
    """Whatever VT's side does with the answer — obeys, refuses, raises, never asks, or Zone
    Boiler Demand is there and silent — with its helper kept on, nothing heats in the pause and
    heat comes at its end."""
    vt = None
    if side == "obeys":
        vt = obeying_vt(rig)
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
    house = await open_house(rig, path, relay, guard=None, least_pause=True)
    if vt is not None:
        house.before_step = vt.tick
    await house.run(MINUTE)
    assert house.heats()
    if vt is not None:
        vt.set_threshold(False)
    quiet(rig, "living")
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    stopped = now(rig)
    asking(rig, "living")
    if vt is not None:
        vt.set_threshold(True)
    else:
        rig.zones.set_helper("on")
    sent = house.mark()
    await house.run(PAUSE_S - 30)
    assert not house.lit(sent)
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40


async def test_vt_is_told_no_in_the_pause_and_nothing_after_it(rig: Rig) -> None:
    """ "What Smart Boiler gives out": VT's decider is answered ``False`` exactly while "Heating
    held" is on, else ``None`` — never ``True``."""
    api = install_vt(rig.hass)
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, least_pause=True)
    await house.run(MINUTE)
    await stop(house, rig)
    call_again(rig)
    for _ in range(int((PAUSE_S + MINUTE) // 10)):
        await house.run(10)
        answer = api.get_central_boiler_decider().decide_central_boiler(asked())
        assert answer is (False if house.held().state == "on" else None)
    assert house.held().state == "off"
    assert house.heats()


# --- a restart -------------------------------------------------------------------------------


def left(stopped_at: Any, *, heating: bool = False, path: str = "water") -> Callable[[Any], Any]:
    """What an earlier run left: the last command, with ``stopped_at`` as given."""

    def write(rig: Rig) -> Callable[[MockConfigEntry], None]:
        def store(entry: MockConfigEntry) -> None:
            command: dict[str, Any] = {
                "heating": heating,
                "setpoint": None if path == "relay" else 45.0,
                "at": START.timestamp(),
                "rooms": True,
            }
            if stopped_at is not ABSENT:
                command["stopped_at"] = stopped_at
            data = {
                "enabled": True,
                "controlling": True,
                "last_command": command,
                "taken_with": copy.deepcopy(dict(entry.options["control"])),
            }
            seed_stores(rig.storage, entry, data, "0.2.2")

        return store

    return write


ABSENT = object()


async def restarted(
    rig: Rig,
    path: str,
    relay: FakeRelay | None,
    stopped_at: Any,
    *,
    heating: bool = False,
    **settings: Any,
) -> House:
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    return await open_house(
        rig,
        path,
        relay,
        on=False,
        guard=None,
        least_pause=True,
        stored=left(stopped_at, heating=heating, path=path)(rig),
        **settings,
    )


@both_paths
async def test_a_stop_stored_before_a_restart_leaves_the_rest_of_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17, "Restart, unload, crash": the stored moment counts after a restart: heating was
    turned off 2 minutes before, so 3 minutes are left — nothing is written before them."""
    stopped = START.timestamp() - 120
    house = await restarted(rig, path, relay, stopped)
    sent = house.mark()
    await house.run(PAUSE_S - 120 - 30)
    assert not house.lit(sent)
    assert now(rig) < stopped + PAUSE_S
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40


@both_paths
@pytest.mark.parametrize(
    "wrong",
    [
        ABSENT,
        None,
        math.nan,
        math.inf,
        -math.inf,
        "soon",
        "",
        True,
        [1.0],
        {"at": 1.0},
        START.timestamp() - 365 * 86400,
        0.0,
        -1.0,
    ],
    ids=lambda value: "absent" if value is ABSENT else repr(value)[:24],
)
async def test_a_stored_stop_that_is_missing_wrong_or_a_year_old_holds_nothing(
    rig: Rig, relay: FakeRelay, path: str, wrong: Any
) -> None:
    """The stored moment is read at a restart: missing, NaN, text, a flag, a container, or a year
    old, it is no stop that still holds — no crash and no cold house."""
    house = await restarted(rig, path, relay, wrong)
    began = await first_heat(house, rig, 4 * MINUTE)
    assert began is not None
    assert began - START.timestamp() < 3 * MINUTE
    assert PAUSE not in house.reasons()


@both_paths
@pytest.mark.parametrize("ahead", [60.0, HOUR, 400 * 86400.0])
async def test_a_stored_stop_in_the_future_counts_from_now_and_never_holds_longer_than_set(
    rig: Rig, relay: FakeRelay, path: str, ahead: float
) -> None:
    """A clock that was wrong when it was stored: the stop counts from the restart, so the pause
    is at most the minutes set."""
    house = await restarted(rig, path, relay, START.timestamp() + ahead)
    began = await first_heat(house, rig, PAUSE_S + 3 * MINUTE)
    assert began is not None
    assert began - START.timestamp() <= PAUSE_S + 60


@both_paths
@pytest.mark.parametrize("stored_stop", [None, ABSENT])
async def test_a_kept_heat_goes_on_and_the_pause_stops_no_burn(
    rig: Rig, relay: FakeRelay, path: str, stored_stop: Any
) -> None:
    """R17: heat kept from before the restart goes on in the recognition period; the pause stops
    no burn, also where the store is an earlier version's with no stop in it."""
    house = await restarted(rig, path, relay, stored_stop, heating=True)
    steps = await house.run(3 * MINUTE)
    assert all(step.heats for step in steps[1:])
    assert not any(PAUSE in step.reasons for step in steps)


@both_paths
async def test_a_store_that_says_both_heating_and_a_recent_stop_never_outlasts_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Contradictory store (a crash between two saves): whichever the plugin believes, nothing
    fails and heat is asked for by the pause's end at the latest."""
    stopped = START.timestamp() - 30
    house = await restarted(rig, path, relay, stopped, heating=True)
    await house.run(PAUSE_S - 30)
    assert "control_error" not in house.control_state().attributes["blockers"]
    await house.run(60)
    assert house.heats()


# --- the setting -----------------------------------------------------------------------------


@both_paths
@pytest.mark.parametrize("wrong", [2, 11, 0, -5, 1000, "five", math.nan, True, [5]])
async def test_an_unusable_stored_length_gives_no_pause_an_issue_and_control_runs(
    rig: Rig, relay: FakeRelay, path: str, wrong: Any
) -> None:
    """R15: a length the form would refuse, stored by hand, is not used: no pause, the repair
    issue, and control goes on — nothing lost to a bad number."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, guard=None, least_pause=True, least_pause_min=wrong)
    assert house.issue(INVALID_ISSUE) is not None
    await house.run(MINUTE)
    assert house.heats()
    stopped = await stop(house, rig)
    call_again(rig)
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert began - stopped < 60
    assert PAUSE not in house.reasons()
    assert "control_error" not in house.control_state().attributes["blockers"]


async def test_a_switch_that_is_no_yes_or_no_gives_no_pause_and_an_issue(rig: Rig) -> None:
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, least_pause="maybe")
    assert house.issue(INVALID_ISSUE) is not None
    await house.run(MINUTE)
    assert house.heats()
    stopped = await stop(house, rig)
    call_again(rig)
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert began - stopped < 60


async def test_a_usable_or_absent_setting_raises_no_issue_and_a_fixed_one_clears_it(
    rig: Rig,
) -> None:
    """The issue is raised while the stored value cannot be used and deleted once it can: a
    value fixed and saved, the entry reloads."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, least_pause=True, least_pause_min=99)
    assert house.issue(INVALID_ISSUE) is not None
    entry = rig.entry
    assert entry is not None
    control = {**entry.options["control"], "least_pause_min": 5}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.advance(20)
    assert house.issue(INVALID_ISSUE) is None


async def test_a_pause_that_is_off_raises_no_issue_whatever_its_hidden_length_holds(
    rig: Rig,
) -> None:
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, least_pause=False, least_pause_min=99)
    assert house.issue(INVALID_ISSUE) is None
    await house.run(MINUTE)
    assert house.heats()


# --- what it does not do ---------------------------------------------------------------------


@both_paths
async def test_the_journal_tells_no_pause_and_the_hour_is_not_a_long_hold(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R11: the journal keeps no entry for the pause, and the warning about rooms held for long
    is not raised by it — the pause is 10 minutes at most."""
    house = await heated_house(rig, path, relay, minutes=10)
    await stop(house, rig)
    call_again(rig)
    await house.run(HOUR + 30 * MINUTE, step=30)
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    json.dumps(view, allow_nan=False)
    assert not [e for e in view["entries"] if "pause" in str(e["kind"])]
    assert house.issue(LONG_ISSUE) is None


async def test_a_starting_home_assistant_does_not_heat_in_a_kept_pause(rig: Rig) -> None:
    """R17: Home Assistant starting (rooms not started yet) with a stop stored a minute ago: no
    heat for the rest of the pause either."""
    rig.hass.set_state(CoreState.starting)
    stopped = START.timestamp() - 60
    house = await restarted(rig, "water", None, stopped)
    sent = house.mark()
    await house.run(60)
    assert not house.lit(sent)


# --- a live stop, then a restart or a save of the settings (B1) --------------------------------


def stored_stop(rig: Rig) -> Any:
    """The moment of the last stop as the control store holds it, ``None`` where nothing is
    stored."""
    assert rig.entry is not None
    kept = rig.storage[control_key(rig.entry)]["data"]["last_command"]
    return None if kept is None else kept.get("stopped_at")


async def save_settings(rig: Rig, **control: Any) -> None:
    """The settings saved: the entry's options change and the entry is set up again."""
    entry = rig.entry
    assert entry is not None
    options = {**entry.options, "control": {**entry.options["control"], **control}}
    rig.hass.config_entries.async_update_entry(entry, options=options)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def pause_in_progress(
    rig: Rig, path: str, relay: FakeRelay | None, **settings: Any
) -> tuple[House, float]:
    """A burn ended by VT's "off", a room that calls again, a minute of the pause gone. Returns
    the house and the moment the plugin turned heating off."""
    house = await heated_house(rig, path, relay, **settings)
    stopped = await stop(house, rig)
    call_again(rig)
    await house.run(MINUTE)
    return house, stopped


@both_paths
async def test_a_live_end_of_heating_is_stored_and_a_restart_leaves_the_rest_of_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """P20, R17: the end of the burn reaches the store as it happens, not only as a test puts it
    there, and a restart a minute on counts from that moment: nothing is asked of the boiler
    before the five minutes are over, and heat comes within a step or two of them."""
    house, stopped = await pause_in_progress(rig, path, relay)
    kept = stored_stop(rig)
    assert isinstance(kept, float)
    assert stopped - 10 <= kept <= stopped + 10
    await restart_entry(rig.hass, rig.entry)
    assert stopped - 10 <= stored_stop(rig) <= stopped + 10
    sent = house.mark()
    await house.run(PAUSE_S - (now(rig) - stopped) - 30)
    assert not house.lit(sent, handed_back=True)
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40


@both_paths
@pytest.mark.parametrize("minutes", [3, 10])
async def test_minutes_saved_in_a_pause_count_from_the_end_of_the_burn(
    rig: Rig, relay: FakeRelay, path: str, minutes: int
) -> None:
    """P22, E4: the length saved a minute into a pause of five is the length from then on, counted
    from the end of the burn and not from the save: 3 minutes start heat three minutes after the
    burn, 10 minutes not before ten. The settings' reload keeps the stop."""
    house, stopped = await pause_in_progress(rig, path, relay)
    await save_settings(rig, least_pause_min=minutes)
    assert stopped - 10 <= stored_stop(rig) <= stopped + 10
    sent = house.mark()
    await house.run(minutes * MINUTE - (now(rig) - stopped) - 30)
    assert not house.lit(sent, handed_back=True)
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert minutes * MINUTE <= began - stopped <= minutes * MINUTE + 40


@both_paths
async def test_the_option_saved_off_in_a_pause_heats_within_a_minute(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """P22, E4: a pause switched off while it holds a call back lets the call through at once:
    heat comes within a minute of the save, long before the five minutes would have ended, and
    the reason is gone."""
    house, stopped = await pause_in_progress(rig, path, relay)
    assert not house.heats()
    await save_settings(rig, least_pause=False)
    saved = now(rig)
    began = await first_heat(house, rig, MINUTE)
    assert began is not None
    assert began - saved <= MINUTE
    assert began - stopped < PAUSE_S
    await house.run(20)
    assert PAUSE not in house.reasons()
    assert house.held().state == "off"


# --- who ended the burn, and what is no end (B4) -----------------------------------------------

LOW_WATER, FAULT = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
STOPPED = {"hvac_off_reason": "hvac_off_central_mode"}


def with_faults(entry_options: dict[str, Any]) -> None:
    entry_options["signals"] |= {
        Signal.LOW_PRESSURE_FAULT.value: LOW_WATER,
        Signal.FAULT_INDICATION.value: FAULT,
    }


def fault(rig: Rig, on: bool) -> None:
    for entity in (LOW_WATER, FAULT):
        rig.hass.states.async_set(entity, "on" if on else "off")


async def after_the_end(house: House, rig: Rig, stopped: float, sent: int) -> None:
    """The pause holds to its end, is named, and heat is asked for five minutes after the burn
    ended, never earlier."""
    await house.run(PAUSE_S - (now(rig) - stopped) - 30)
    assert not house.lit(sent)
    assert house.told("reason") == PAUSE
    assert house.told("may_start") is False
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 40
    house.only_own_calls()


@pytest.mark.parametrize("own_way", [False, True])
async def test_a_tank_that_stops_asking_ends_a_burn_and_the_pause_follows(
    rig: Rig, own_way: bool
) -> None:
    """P12, E8: a burn for a circuit run by other automation ends as its request goes; asking
    again ten seconds later, it waits the five minutes from the end, ticked "has its own way" or
    not."""
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    valve_room(rig, "living", 60, asks=False)
    house = await open_house(rig, guard=None, least_pause=True, circuits=with_tank(own_way=own_way))
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    assert await house.off_within(10 * MINUTE) is not None
    stopped = now(rig)
    sent = house.mark()
    await house.run(10)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await after_the_end(house, rig, stopped, sent)


@both_paths
@pytest.mark.parametrize("how", ["fault", "stopped"])
async def test_a_burn_ended_by_a_fault_or_vts_stopped_is_followed_by_the_pause(
    rig: Rig, relay: FakeRelay, path: str, how: str
) -> None:
    """P12, P13, E6, E7: the boiler's fault and VT's "Stopped" end a burn as VT's "off" does: a
    room that calls after it waits the five minutes from that end. A fault is named while it
    lasts, with "no" to VT's call; the pause is named after it, and the time of the first "on"
    sent to the boiler is the end of the burn plus five minutes — never earlier."""
    if how == "fault":
        fault(rig, False)
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(
        rig,
        path,
        relay,
        guard=None,
        least_pause=True,
        cutoff=False,
        change=with_faults if how == "fault" else None,
    )
    await house.run(MINUTE)
    assert house.heats()
    if how == "fault":
        fault(rig, True)
    else:
        rig.zones.set(
            "living", "off", hvac_action="off", valve_open_percent=0, specific_states=STOPPED
        )
        rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    stopped = now(rig)
    sent = house.mark()
    if how == "fault":
        call_again(rig)
        steps = await house.run(MINUTE)
        assert all("boiler_fault" in step.reasons for step in steps)
        assert house.call_reason() == "boiler_fault"
        assert house.no_heat() == ("on", "boiler_fault")
        assert house.told("may_start") is False
        fault(rig, False)
    else:
        await house.run(30)
        asking(rig, "living")
        rig.zones.set_helper("on")
    await after_the_end(house, rig, stopped, sent)


@both_paths
async def test_a_burner_that_goes_out_by_itself_is_no_stop_and_no_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """P15, E11: the boiler's own thermostat puts the flame out for two minutes while the plugin
    goes on asking for heat: that is no end of a burn. No pause is named, "Heating held" stays
    off, and the plugin writes nothing to the boiler meanwhile."""
    house = await heated_house(rig, path, relay)
    sent = house.mark()
    rig.flame = False
    steps = await house.run(2 * MINUTE)
    rig.flame = True
    steps += await house.run(MINUTE)
    assert all(step.heats for step in steps)
    assert not any(PAUSE in step.reasons for step in steps)
    assert {step.held for step in steps} == {"off"}
    assert house.told("may_start") is not False
    # The boiler is never told to stop: a repeated "on" is all the plugin writes.
    off = False if path == "relay" else ("ch", False)
    assert off not in house.record()[sent:]


@both_paths
async def test_control_switched_off_in_a_pause_and_a_restart_lose_the_rest_of_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """P19, E5 (c), the plan's point 18: control off a minute into the pause and Home Assistant
    restarted: the boiler was handed back, the stored end of the burn is gone with it, and when
    control is on again the room's call heats at once — no pause is named. Nothing to hold
    was kept, so nothing is held."""
    house, _ = await pause_in_progress(rig, path, relay)
    await rig.switch(False)
    await house.run(30)
    assert stored_stop(rig) is None
    await restart_entry(rig.hass, rig.entry)
    assert stored_stop(rig) is None
    sent = house.mark()
    await rig.switch(True)
    steps = await house.run(2 * MINUTE)
    assert house.lit(sent)
    assert not any(PAUSE in step.reasons for step in steps)
    assert {step.held for step in steps} == {"off"}
    assert steps[-1].heats


@both_paths
async def test_control_switched_off_in_a_burn_and_on_again_leaves_no_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """P17, E5 (b): control off for half a minute in a burn, then on: the hand-back is no stop.
    The boiler is asked to heat again within a few steps, with no pause named and none held."""
    house = await heated_house(rig, path, relay)
    await rig.switch(False)
    await house.run(30)
    await rig.switch(True)
    within = await house.heats_within(MINUTE)
    assert within is not None
    assert within <= 30
    steps = await house.run(2 * MINUTE)
    assert all(step.heats for step in steps)
    assert not any(PAUSE in step.reasons for step in steps)
    assert {step.held for step in steps} == {"off"}


# --- a frost call, a lock, a kept heat turned off by the first decision -----------------------

FROST = {"current_temperature": 4.0, "temperature": 7.0}  # a room held at frost protection


@both_paths
async def test_a_frost_call_waits_to_the_end_of_the_pause_too(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R15, "no VT, circuit or frost call": in a hard frost, heating a room held at frost
    protection, the boiler waits the same minutes — nothing is written to it before the pause's
    end, and heat comes within a step after it."""
    rig.outdoor = -20.0
    rig.live()
    valve_room(rig, "living", 60)
    asking(rig, "living", **FROST)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, guard=None, least_pause=True, least_pause_min=5)
    await house.run(MINUTE)
    assert house.heats()
    quiet(rig, "living", current_temperature=20.0, temperature=21.0)
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    stopped = now(rig)
    asking(rig, "living", **FROST)  # the frost call
    rig.zones.set_helper("on")
    sent = house.mark()
    steps = await house.run(PAUSE_S - 20)
    assert not house.lit(sent)
    assert not any(step.heats for step in steps)
    assert {PAUSE in step.reasons for step in steps} == {True}
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 20


@both_paths
async def test_a_lock_is_named_in_a_pause_and_the_pause_is_not_ended_by_it(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17, "the lock is always named": a room asks with a valve that cannot be read while the
    pause runs and VT's own call does not come: the lock's reason (``valves_not_known``) is shown
    and the pause is the hold told. The valve read again does not end the pause: heat comes no
    sooner than its end."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, least_pause=True, least_pause_min=5)
    await house.run(MINUTE)
    assert house.heats()
    stopped = await stop(house, rig)
    lose(rig, "living")
    asking(rig, "living")  # the room asks, VT's helper stays off: its thresholds are not reached
    sent = house.mark()
    steps = await house.run(2 * MINUTE)
    assert all(NOT_KNOWN in step.reasons for step in steps[2:])
    assert not any(step.heats for step in steps)
    assert {step.held for step in steps[2:]} == {"on"}
    assert house.told("reason") == PAUSE
    lose(rig, "living", "60")  # the valve is read again, VT calls
    rig.zones.set_helper("on")
    steps = await house.run(PAUSE_S - 2 * MINUTE - 30)
    assert not house.lit(sent)
    assert not any(step.heats for step in steps)
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 30


@both_paths
async def test_a_kept_heat_that_the_first_decision_turns_off_is_a_stop_and_the_pause_runs_from_it(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17: heat kept from before a restart goes on with no pause in the recognition period; nobody
    calls when it ends, so the first decision turns it off — the plugin's own stop — and a call a
    little later waits the whole pause from that step."""
    valve_room(rig, "living", 60, asks=False)
    rig.zones.set_helper("off")
    house = await open_house(
        rig,
        path,
        relay,
        on=False,
        guard=None,
        least_pause=True,
        least_pause_min=5,
        stored=left(None, heating=True, path=path)(rig),
    )
    assert await house.off_within(10 * MINUTE) is not None  # the first decision turns it off
    stopped = now(rig)
    call_again(rig)
    sent = house.mark()
    steps = await house.run(PAUSE_S - 20)
    assert not house.lit(sent)
    assert not any(step.heats for step in steps)
    assert {PAUSE in step.reasons for step in steps} == {True}
    began = await first_heat(house, rig, 2 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 20
