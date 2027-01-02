"""W61.13: the fixes after the control critique, in Home Assistant at control's level
(``research/2026-12-31-plan-w61/fixes-1-control.md``, points 1, 3, 4 and 5; the plan's R2, R5, R6,
R8, R11, R19, R20, "Who wins" and "Restart, unload, crash").

Written from the fixes' list and the plan, not from the code:

- 1. What the last burn was for is stored at once and kept across a restart and a save of the
  settings: the second circuit alone is a burn for the rooms, a passing tank's is none.
- 3. No lock and no alarm where VT is gone for half an hour in summer.
- 5. The gap of "Gives no heat" after a hold ends within a minute.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import CoreState
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

from .guard_support import SWITCH
from .second_circuit_support import (
    EMS_ESP,
    ESPHOME,
    FLOOR_WATER,
    devices,
    held,
    room,
    second_options,
    second_state,
)
from .test_control import (
    FLOOR_ASKS,
    START,
    FakeRelay,
    Rig,
    add_current_entry,
    control_key,
    not_started,
    only_saves_made_at_once,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
    set_up,
)
from .valve_guard_house import (
    MINUTE,
    NOT_KNOWN,
    PATHS,
    House,
    asking,
    lose,
    obeying_vt,
    open_house,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR = 60 * MINUTE
BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
both_paths = pytest.mark.parametrize("path", PATHS)


def stored_command(hass_storage: dict[str, Any], rig: Rig) -> Any:
    """The last command as the control store holds it."""
    assert rig.entry is not None
    return hass_storage[control_key(rig.entry)]["data"].get("last_command")


def burn_of(
    *, heating: bool, rooms: bool | None, relays: bool = False, second: dict[str, Any] | None = None
) -> Any:
    """The control store of a run that was cut off in a burn: its last command with the flag of what
    the burn was for (``None``: a store from before the flag); ``second``: what it left of the
    second circuit."""

    def write(rig: Rig, entry: MockConfigEntry) -> None:
        command: dict[str, Any] = {
            "heating": heating,
            "setpoint": None if relays else 45.0,
            "at": START.timestamp(),
        }
        if rooms is not None:
            command["rooms"] = rooms
        data: dict[str, Any] = {
            "enabled": True,
            "controlling": True,
            "last_command": command,
            "taken_with": copy.deepcopy(dict(entry.options["control"])),
        }
        if second is not None:
            data["second_circuit"] = second
        seed_stores(rig.storage, entry, data, "0.2.2")

    return write


def guard_keys(**changes: Any) -> dict[str, Any]:
    """The guard on with its usual numbers (X 50, Y 25, T 3, W 2), ``changes`` laid over."""
    return {
        SWITCH: True,
        "valve_guard_start": 50,
        "valve_guard_stop": 25,
        "valve_guard_opening_min": 3,
        "valve_guard_wait_min": 2,
    } | changes


async def saved(rig: Rig, **control: Any) -> None:
    """The settings saved with these changes: the entry reloads."""
    entry = rig.entry
    assert entry is not None
    changed = {**entry.options["control"], **control}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": changed})
    await rig.advance(10)  # the reload runs as the clock does; a hand-back may wait for it


# --- 1. the second circuit alone ----------------------------------------------------------------


async def second_house(
    rig: Rig,
    connection: str,
    *,
    bath: Any = 80,
    stored: Any = None,
    starting: bool = False,
    device: dict[str, Any] | None = None,
) -> House:
    """The radiators upstairs and the floor on the second circuit, the guard on. ``starting``: the
    entry is set up while Home Assistant starts, VT's rooms not started yet, with what an earlier
    run left (``stored``); otherwise control is switched on."""
    if starting:
        rig.hass.set_state(CoreState.starting)
    devices(rig, **(device or {}))
    rig.zones.give_valves("bath", bath)
    rig.zones.give_valves("living", 0)
    if starting:
        for name in ("living", "bath"):
            not_started(rig, name)
    entry_options = second_options(rig, connection)
    entry_options["control"] = section_as_migrated(entry_options["control"] | guard_keys())
    entry = add_current_entry(rig, entry_options)
    if stored is not None:
        stored(rig, entry)
    await set_up(rig, entry)
    if not starting:
        await rig.switch(True)
    return House(rig, "water")


def floor_calls(rig: Rig) -> None:
    """The floor's room calls, the radiators' is satisfied; VT's helper follows."""
    room(rig, "living", False)
    room(rig, "bath", True)


def second_on(rig: Rig) -> bool:
    return second_state(rig)["phase"] == "heating"


async def restarted_second(rig: Rig, connection: str, *, rooms: bool | None, bath: Any) -> House:
    """Home Assistant starting after a run in which the floor alone heated (circuit 1 "off"); the
    rooms are told by VT some minutes later, the floor's room calling."""
    stored = burn_of(heating=False, rooms=rooms, second={"held": held(connection)})
    house = await second_house(
        rig,
        connection,
        bath=bath,
        stored=stored,
        starting=True,
        device={"value": FLOOR_WATER, "on": True},
    )
    await house.run(70)
    rig.hass.set_state(CoreState.running)
    floor_calls(rig)
    return house


@BOTH
async def test_the_second_circuit_alone_stores_its_burn_as_one_for_the_rooms_at_once(
    rig: Rig, connection: str, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor alone heats (circuit 1 is not enabled): the last command is stored at once, and
    it says the rooms were heated."""
    house = await second_house(rig, connection)
    only_saves_made_at_once(rig, monkeypatch)
    floor_calls(rig)
    await house.run(5 * MINUTE)
    assert second_on(rig)
    command = stored_command(hass_storage, rig)
    assert command is not None
    assert command["rooms"] is True


@BOTH
async def test_a_change_of_what_the_burn_is_for_is_stored_at_once(
    rig: Rig, connection: str, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor alone heated: rooms True. Then nothing calls and heating goes off: the store
    follows at once, with the flag no longer saying the rooms are heated."""
    house = await second_house(rig, connection)
    only_saves_made_at_once(rig, monkeypatch)
    floor_calls(rig)
    await house.run(5 * MINUTE)
    assert stored_command(hass_storage, rig)["rooms"] is True
    room(rig, "bath", False)
    await house.run(5 * MINUTE)
    command = stored_command(hass_storage, rig)
    assert command["rooms"] is not True


@BOTH
async def test_a_restart_in_the_second_circuits_burn_reads_the_valves_as_they_come_in(
    rig: Rig, connection: str
) -> None:
    """R6, finding 2: the floor alone heated, its valve not read yet: the second circuit's kept
    heat goes on through the start; the valve reads open (nothing stops), then between Y and X
    (nothing stops), and shut for longer than W: the circuit goes off."""
    house = await restarted_second(rig, connection, rooms=True, bath="unavailable")
    await house.run(5 * MINUTE)
    assert second_on(rig)
    rig.zones.set_valve("bath", 80)
    await house.run(5 * MINUTE)
    assert second_on(rig)
    rig.zones.set_valve("bath", 40)
    await house.run(15 * MINUTE)
    assert second_on(rig)
    rig.zones.set_valve("bath", 10)
    await house.run(MINUTE)
    assert second_on(rig)
    await house.run(3 * MINUTE)
    assert not second_on(rig)
    assert house.told("reason") == "valves_too_closed"


@BOTH
@pytest.mark.parametrize(
    ("rooms", "goes_on"),
    [(True, True), (False, False), (None, False)],
    ids=["yes", "no", "missing"],
)
async def test_a_restart_in_the_second_circuits_burn_goes_on_between_y_and_x_by_its_flag(
    rig: Rig, connection: str, rooms: bool | None, goes_on: bool
) -> None:
    """R6: the valve reads 40 (Y 25, X 50). The flag says the rooms were heated: the second circuit
    goes on. It says they were not, or a store from before has none (circuit 1 was "off"): held,
    as before — a start needs X."""
    house = await restarted_second(rig, connection, rooms=rooms, bath=40)
    await house.run(15 * MINUTE)
    assert second_on(rig) is goes_on
    assert house.held().state == ("off" if goes_on else "on")
    if not goes_on:
        rig.zones.set_valve("bath", 50)
        await house.run(MINUTE)
        assert second_on(rig)  # X starts it


@BOTH
async def test_saving_the_settings_while_the_second_circuit_alone_heats_is_never_a_start_below_x(
    rig: Rig, connection: str
) -> None:
    """ "SB's settings saved: as a restart": circuit 1 was not enabled, so nothing is carried
    through the save (only a heating command is): at 40, between Y and X, the second circuit is
    held until X — the cautious side —, and at X it starts."""
    house = await second_house(rig, connection)
    floor_calls(rig)
    await house.run(5 * MINUTE)
    assert second_on(rig)
    rig.zones.set_valve("bath", 40)
    await house.run(MINUTE)
    await saved(rig, valve_guard_wait_min=5)
    await house.run(10 * MINUTE)
    assert not second_on(rig)
    assert house.told("reason") == "valves_too_closed"
    rig.zones.set_valve("bath", 50)
    await house.run(2 * MINUTE)
    assert second_on(rig)


# --- 1. a passing tank alone, and the rooms' own burn -------------------------------------------


async def restart(
    rig: Rig,
    path: str,
    relay: FakeRelay,
    *,
    heating: bool,
    rooms: bool | None,
    tank: bool,
) -> House:
    """Home Assistant starting, VT's rooms not started, control resuming what the last run left:
    ``heating`` on or off, its flag ``rooms``. With a tank, it has its own way."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    if path == "relay":
        relay.on = heating
        relay.publish()
    settings: dict[str, Any] = {}
    if tank:
        settings["circuits"] = with_tank(own_way=True)

    def whole(entry_options: dict[str, Any]) -> None:
        entry_options["control"] = section_as_migrated(entry_options["control"])

    def write(entry: MockConfigEntry) -> None:
        burn_of(heating=heating, rooms=rooms, relays=path == "relay")(rig, entry)

    return await open_house(rig, path, relay, on=False, stored=write, change=whole, **settings)


@both_paths
@pytest.mark.parametrize("percent", [0, 30, 60])
async def test_a_tanks_burn_is_no_burn_for_the_rooms_after_a_restart(
    rig: Rig, relay: FakeRelay, path: str, percent: int
) -> None:
    """R3, R8: only the tank heated (flag False). Rooms at 0 or 30 of 50: the tank's heat goes on
    while it asks, "Heating held" stays on, and the boiler stops when the tank does. At 60 the
    rooms may start on their own and heat on."""
    valve_room(rig, "living", percent)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await restart(rig, path, relay, heating=True, rooms=False, tank=True)
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    steps = await house.run(15 * MINUTE)
    assert all(step.heats for step in steps)
    assert house.held().state == ("on" if percent < 50 else "off")
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    steps = await house.run(5 * MINUTE)
    if percent < 50:
        assert not house.heats()
        assert house.held().state == "on"
        assert house.told("reason") == "valves_too_closed"
    else:
        assert all(step.heats for step in steps)


@both_paths
@pytest.mark.parametrize("rooms", [True, None], ids=["flag_yes", "flag_missing"])
async def test_a_kept_burn_of_the_rooms_goes_on_at_30_after_a_restart_and_the_tanks_end(
    rig: Rig, relay: FakeRelay, path: str, rooms: bool | None
) -> None:
    """The rooms heated (the flag says so, or a store from before has none and "heat" stands): at 30
    the burn goes on through the start, and on when the tank stops — as before."""
    valve_room(rig, "living", 30)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await restart(rig, path, relay, heating=True, rooms=rooms, tank=True)
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    steps = await house.run(12 * MINUTE)
    assert all(step.heats for step in steps)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    steps = await house.run(5 * MINUTE)
    assert all(step.heats for step in steps)


@both_paths
async def test_a_kept_burn_of_the_rooms_with_the_flag_no_is_no_burn_without_a_tank(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A store that says "heat" kept and the rooms not heated, in a house with no tank (its tank
    removed since): no burn for the rooms, so at 30 the boiler is held as soon as the period
    allows, and stays off."""
    valve_room(rig, "living", 30)
    house = await restart(rig, path, relay, heating=True, rooms=False, tank=False)
    await house.run(MINUTE)
    rig.hass.set_state(CoreState.running)
    asking(rig, "living")
    await house.run(15 * MINUTE)
    assert not house.heats()
    assert house.told("reason") == "valves_too_closed"


@both_paths
async def test_saving_the_settings_beside_a_tank_keeps_it_no_burn_for_the_rooms(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "SB's settings saved: as a restart": only the tank heats, rooms at 30. After the save the
    tank's heat goes on while it asks and stops with it; the rooms are not a burn."""
    valve_room(rig, "living", 30)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, settle=True, circuits=with_tank(own_way=True))
    await house.run(5 * MINUTE)
    assert house.heats()
    assert house.held().state == "on"
    await saved(rig, valve_guard_wait_min=3)
    steps = await house.run(10 * MINUTE)
    assert all(step.heats for step in steps)
    assert house.held().state == "on"
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(5 * MINUTE)
    assert not house.heats()


@both_paths
async def test_a_burn_heating_the_rooms_at_30_is_stored_as_the_rooms(
    rig: Rig,
    relay: FakeRelay,
    path: str,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tank alone heats: the last command is stored at once saying the rooms were not heated; the
    rooms' own burn is stored as heated."""
    valve_room(rig, "living", 30)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, settle=True, circuits=with_tank(own_way=True))
    only_saves_made_at_once(rig, monkeypatch)
    await house.run(5 * MINUTE)
    assert house.heats()
    command = stored_command(hass_storage, rig)
    assert command is not None
    assert command["rooms"] is False
    rig.zones.set_valve("living", 60)
    await house.run(5 * MINUTE)
    assert stored_command(hass_storage, rig)["rooms"] is True


# --- 3. VT gone for half an hour in summer ------------------------------------------------------


@both_paths
async def test_vt_switched_off_for_half_an_hour_in_summer_brings_no_lock_and_no_alarm(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Finding 5: the rooms were satisfied (summer), then VT holds no thermostat for 30 minutes and
    the valves cannot be read: nothing is asked, so no lock, no alarm, no event, no repair; the
    reason is not the lock's."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "bath", 0, asks=False)
    house = await open_house(rig, path, relay, settle=True)
    assert not house.heats()
    rig.zones.withdraw()
    lose(rig, "living")
    lose(rig, "bath")
    steps = await house.run(30 * MINUTE, step=30)
    assert house.events == []
    assert house.alarm().state == "off"
    assert house.issue("valves_not_known") is None
    assert all(NOT_KNOWN not in step.reasons for step in steps)


@both_paths
async def test_a_room_that_asked_keeps_the_lock_for_ten_minutes_of_vts_silence_and_no_longer(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R5, R6: a room asked with its valve lost; VT then tells nothing. For ten minutes the lock
    stands as last told; after that nothing is known to ask, and it ends — the alarm clears."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    rig.zones.set_helper("on")
    lose(rig, "living")
    await house.run(4 * MINUTE + 20)
    assert house.told("reason") == NOT_KNOWN
    rig.zones.withdraw()
    await house.run(5 * MINUTE)
    assert house.told("reason") == NOT_KNOWN
    await house.run(20 * MINUTE, step=30)
    assert NOT_KNOWN not in house.reasons()
    assert house.alarm().state == "off"


@pytest.mark.parametrize(
    ("path", "settings", "handed_back"),
    [
        ("water", {}, True),  # a thermostat on the gateway takes the boiler
        ("water", {"topology": "gateway_standalone"}, False),
        ("relay", {}, False),  # no thermostat on the line
    ],
    ids=["thermostat_on_the_line", "stand_alone_gateway", "relay_no_thermostat"],
)
async def test_the_lock_ends_with_the_hand_back_where_a_thermostat_is_on_the_line(
    rig: Rig,
    relay: FakeRelay,
    path: str,
    settings: dict[str, Any],
    handed_back: bool,
) -> None:
    """Testbed round 2: a room asked with its valve lost, then VT tells nothing of any room.
    Where a working thermostat is on the line control hands the boiler to it once no room has
    been known for ten minutes, and the alarm ends with the hand-back — one "end", the repair
    gone. Where none is, nothing is handed back, and the alarm ends once the lock has been away
    for ten minutes, some twenty minutes after VT went silent. In both nothing lights the boiler
    by the plugin's doing and no second "start" comes."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True, **settings)
    rig.zones.set_helper("on")
    lose(rig, "living")
    await house.run(4 * MINUTE + 20)
    assert house.alarm().state == "on"
    (start,) = house.events
    sent = house.mark()
    rig.zones.withdraw()
    silent_for = 0
    while house.alarm().state == "on":
        assert silent_for <= 30 * MINUTE, "the alarm never ended"
        await house.run(30, step=30)
        silent_for += 30
    assert house.kinds() == ["start", "end"]
    assert house.issue("valves_not_known") is None
    assert {key: house.events[1][key] for key in ("rooms", "valves", "sum", "limit")} == {
        key: start[key] for key in ("rooms", "valves", "sum", "limit")
    }
    calls = house.record()[sent:]
    if handed_back:
        assert 9 * MINUTE < silent_for <= 13 * MINUTE  # no room known for ten minutes
        assert ("setpoint", 0.0) in calls  # the boiler handed to the thermostat
    else:
        assert 15 * MINUTE <= silent_for <= 25 * MINUTE  # the lock away for ten minutes more
        assert ("setpoint", 0.0) not in calls
    await house.run(30 * MINUTE, step=30)
    assert house.kinds() == ["start", "end"]
    assert not house.lit(sent, handed_back=True)


# --- 5. the gap after a hold ends within a minute ------------------------------------------------

VT_DELAY_S = 120


async def gap_house(rig: Rig, path: str, relay: FakeRelay, cause: str) -> tuple[House, Any]:
    """A house whose hold ends when the test says, VT obeying with its delay. ``valves``: the
    guard's; ``cutoff``: the outdoor cut-off's, the guard off."""
    vt = obeying_vt(rig, delay=VT_DELAY_S)
    if cause == "cutoff":
        rig.outdoor = 25.0
        rig.live()
        valve_room(rig, "living", 60)
        house = await open_house(rig, path, relay, cutoff=True, guard=False)
    else:
        valve_room(rig, "living", 10)
        house = await open_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(5 * MINUTE)
    assert house.held().state == "on"
    assert house.no_heat() == ("on", "outdoor_cutoff" if cause == "cutoff" else "valves_too_closed")
    return house, vt


def end_the_hold(rig: Rig, cause: str) -> None:
    if cause == "cutoff":
        rig.outdoor = 5.0
        rig.live()
    else:
        rig.zones.set_valve("living", 60)


@both_paths
@pytest.mark.parametrize("cause", ["valves", "cutoff"])
@pytest.mark.parametrize(
    ("silence", "stays_on"),
    [(0, True), (30, True), (70, False), (2 * HOUR, False)],
    ids=["0s", "30s", "70s", "two_hours"],
)
async def test_vt_does_not_call_after_a_hold_keeps_the_gap_for_a_minute_and_no_longer(
    rig: Rig, relay: FakeRelay, path: str, cause: str, silence: int, stays_on: bool
) -> None:
    """R20, point 5: the hold ends, VT's thresholds are not reached for ``silence`` seconds, then VT
    calls and waits its delay. Within a minute of the hold's end that delay is still the hold's
    gap: "Gives no heat" stays on to heat's start. Later it is an ordinary delay: a part of every
    start, off, as before W61 — the same after the outdoor cut-off with the guard off."""
    house, vt = await gap_house(rig, path, relay, cause)
    vt.set_threshold(False)
    end_the_hold(rig, cause)
    if silence:
        await house.run(silence, step=30 if silence > 300 else 10)
    vt.set_threshold(True)
    steps = await house.run(VT_DELAY_S + 60)
    waiting = [step for step in steps if "activation_delay" in step.reasons]
    assert waiting, "VT's delay was never the reason"
    assert {step.no_heat for step in waiting} == {"on" if stays_on else "off"}
    first_heat = next(step for step in steps if step.heats)
    assert first_heat.no_heat == "off"
    assert steps[-1].no_heat == "off"
