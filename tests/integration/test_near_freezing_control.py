"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``): the limits near freezing in
Home Assistant at control's level, on both write paths — what the boiler is told, whether VT's call
heats and VT hears no "no", and which alarm is on.

Written from the plan ("Tests": "On a real Home Assistant"), not from the code. The house: ``cold``
on a valve in percent, asking (its share 1), at 6 °C unless a test says otherwise, its valve at
10 %; ``hall`` on a valve, shut, asking nothing. X is 50, Y 25, the wait 2 minutes, a relay's
opening time 3 minutes. VT's side is the stand-in that asks the plugin and obeys it. A room near
freezing (below 7 °C, until 9 °C) that asks, is not on the list of rooms that keep the limits and
whose own valve is not surely shut lifts the limits; VT must still call.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.util import dt as dt_util

from .small_rooms_support import FROST_KEPT, WAIT_REASON, climates, small_house
from .test_control import START, FakeRelay, Rig, relay, rig  # noqa: F401
from .test_valve_guard_told import restarted, saved
from .valve_guard_house import (
    LOCK_ISSUE,
    LOST_ISSUE,
    MINUTE,
    OPENING,
    PATHS,
    TOO_CLOSED,
    WAIT_S,
    House,
    asking,
    lose,
    obeying_vt,
    open_house,
    quiet,
    relay_room,
    relay_says,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
HOUR = 60 * MINUTE


async def cold_house(
    rig: Rig,
    path: str,
    relay: FakeRelay | None,
    *,
    temperature: float = 6.0,
    opening: Any = 10,
    kept: tuple[str, ...] = (),
    **settings: Any,
) -> House:
    """``cold`` asks at ``temperature`` with its valve at ``opening``; ``kept``: the rooms on the
    list of those that keep the limits near freezing."""
    valve_room(rig, "living", 0, asks=False)  # the rig's own room: shut, asking nothing
    valve_room(rig, "cold", opening)
    valve_room(rig, "hall", 0, asks=False)
    asking(rig, "cold", 1.0, current_temperature=temperature, temperature=20.0)
    keeping = {FROST_KEPT: climates(rig, *kept)} if kept else {}
    return await open_house(rig, path, relay, **keeping, **settings)


def held_by_the_limit(house: House, vt: Any | None = None) -> None:
    """Nothing heats: VT's call is held by the limit's own reason, and nothing is lifted."""
    assert not house.heats()
    assert house.held().state == "on"
    assert house.told("reason") == TOO_CLOSED
    assert house.told("may_start") is False
    assert house.told("limits_lifted_by") == []
    if vt is not None:
        assert vt.answers[-1] is False


# --- a room at 6 °C with its valve at 10 %, VT calling ------------------------------------------


@both_paths
async def test_a_room_at_6_with_its_valve_at_10_heats_and_vt_hears_no_no(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The sum is 10, far below X: with no lift nothing would start. Lifted, the boiler heats, goes
    on heating for twenty minutes below Y, and VT's helper stays on."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay)
    house.before_step = vt.tick
    assert await house.heats_within(2 * MINUTE) is not None
    await house.run(30)
    assert vt.answers
    assert vt.answers[-1] is not False
    assert all(step.heats for step in await house.run(20 * MINUTE))
    assert house.held().state == "off"
    assert house.told("may_start") is True
    assert house.told("openings_sum") == 10
    assert house.told("limits_lifted_by") == climates(rig, "cold")
    helper = rig.hass.states.get(rig.zones.helper)
    assert helper is not None
    assert helper.state == "on"
    house.only_own_calls()


@both_paths
@pytest.mark.parametrize("temperature", [7.0, 7.1, 20.0])
async def test_from_7_degrees_up_the_limit_holds_as_ever(
    rig: Rig, relay: FakeRelay, path: str, temperature: float
) -> None:
    """Nothing known before: 7 °C is not below 7, so VT hears "no" and nothing is lit."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay, temperature=temperature)
    house.before_step = vt.tick
    await house.run(10 * MINUTE, step=20)
    assert not house.lit()
    held_by_the_limit(house, vt)


@both_paths
async def test_at_9_degrees_the_limits_are_back_and_the_burn_ends_after_the_wait(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Between 7 and 9 °C it stays near, as it was; at 9 °C the sum stands below Y and the burn ends
    after the wait — not at once —; at 8 °C afterwards it does not lift again."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay)
    house.before_step = vt.tick
    assert await house.heats_within(2 * MINUTE) is not None
    asking(rig, "cold", 1.0, current_temperature=8.9, temperature=20.0)
    assert all(step.heats for step in await house.run(10 * MINUTE))
    asking(rig, "cold", 1.0, current_temperature=9.0, temperature=20.0)
    assert all(step.heats for step in await house.run(100))  # the wait of 2 minutes
    assert await house.off_within(2 * MINUTE) is not None
    sent = house.mark()
    asking(rig, "cold", 1.0, current_temperature=8.0, temperature=20.0)
    await house.run(10 * MINUTE)
    assert not house.lit(sent)
    held_by_the_limit(house, vt)


@both_paths
async def test_vt_not_calling_nothing_heats_at_3_degrees(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The lift takes no call into its own hands: VT's thresholds not reached, the reason is VT's,
    and it is not the plugin that says "no". Once VT calls, the room heats."""
    vt = obeying_vt(rig)
    vt.threshold = False  # VT's thresholds are not reached from the start
    house = await cold_house(rig, path, relay, temperature=3.0)
    house.before_step = vt.tick
    await house.run(10 * MINUTE)
    assert not house.lit()
    assert house.call_reason() == "below_threshold"
    assert vt.answers[-1] is not False
    vt.set_threshold(True)
    assert await house.heats_within(MINUTE) is not None


# --- rooms that do not lift ---------------------------------------------------------------------


@both_paths
async def test_the_garage_on_the_list_keeps_the_limits_all_winter(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A room always below 7 °C, on the list: at 3 °C with its valve at 10 % and VT calling, nothing
    is lit for more than an hour, and VT hears "no"."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay, temperature=3.0, kept=("cold",))
    house.before_step = vt.tick
    await house.run(70 * MINUTE, step=30)
    assert not house.lit()
    held_by_the_limit(house, vt)


async def test_a_list_that_names_another_room_keeps_nothing_of_this_one(rig: Rig) -> None:
    house = await cold_house(rig, "water", None, temperature=3.0, kept=("hall",))
    assert await house.heats_within(2 * MINUTE) is not None
    assert house.told("limits_lifted_by") == climates(rig, "cold")


@both_paths
async def test_a_room_switched_off_at_3_degrees_lifts_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Off in VT it gets no water, so heating with too little flow would not help it: another room
    calls, its valve at 25 %, the cold room's at 10: 35, below X, held."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 10, asks=False)
    valve_room(rig, "hall", 25)
    rig.zones.set(
        "cold",
        "off",
        hvac_action="off",
        on_percent=0.0,
        valve_open_percent=0,
        current_temperature=3.0,
    )
    house = await open_house(rig, path, relay)
    await house.run(10 * MINUTE, step=20)
    assert not house.lit()
    held_by_the_limit(house)


@both_paths
async def test_a_room_at_its_setpoint_at_3_degrees_lifts_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """It asks nothing (a share of 0): another room calls at 25 % of its valve; 35 is held."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 10, asks=False)
    valve_room(rig, "hall", 25)
    rig.zones.set(
        "cold", hvac_action="idle", on_percent=0.0, valve_open_percent=0, current_temperature=3.0
    )
    house = await open_house(rig, path, relay)
    await house.run(10 * MINUTE, step=20)
    assert not house.lit()
    held_by_the_limit(house)


@both_paths
async def test_all_valves_shut_nothing_starts_at_3_degrees(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The cold room's own valve surely shut (at 5 % or less): no way for the water, the limit
    stands, the boiler is not started against nothing."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay, temperature=3.0, opening=0)
    house.before_step = vt.tick
    await house.run(30 * MINUTE, step=30)
    assert not house.lit()
    held_by_the_limit(house, vt)
    rig.zones.set_valve("cold", 5)
    await house.run(5 * MINUTE)
    assert not house.lit()
    rig.zones.set_valve("cold", 6)
    assert await house.heats_within(MINUTE) is not None


# --- a relay, just on ---------------------------------------------------------------------------


@both_paths
async def test_a_cold_room_on_a_relay_heats_once_the_relay_has_opened(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Its way is opening: an ordinary start, after the relay's 3 minutes, and then it goes on."""
    relay_room(rig, "cold", "on")
    valve_room(rig, "hall", 0, asks=False)
    asking(rig, "cold", 1.0, current_temperature=6.0, temperature=20.0)
    house = await open_house(rig, path, relay)
    await house.run(150)
    assert not house.heats()
    assert await house.heats_within(90) is not None
    assert all(step.heats for step in await house.run(15 * MINUTE))
    assert house.told("limits_lifted_by") == climates(rig, "cold")


# --- the lock -----------------------------------------------------------------------------------


@both_paths
async def test_the_lock_lifted_its_alarm_goes_also_where_vt_does_not_call(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Another room asks and its valve cannot be read: a lock, told after two minutes. The cold
    room's own valve is shut: still a lock. It opens, and the room is below 7 °C: the limit keeps
    nothing back, the lock ends, and with it its alarm, though VT does not call."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 0)
    valve_room(rig, "hall", "unavailable")
    asking(rig, "cold", 1.0, current_temperature=15.0, temperature=20.0)
    house = await open_house(rig, path, relay, settle=True)
    house.before_step = vt.tick
    vt.set_threshold(False)
    await house.run(4 * MINUTE)
    assert house.alarm().state == "on"
    assert house.issue(LOCK_ISSUE) is not None
    assert not house.lit()
    rig.zones.set_valve("cold", 10)
    asking(rig, "cold", 1.0, current_temperature=6.0, temperature=20.0)
    # The alarm ends as a lock's alarm does: once the lock has been away for ten minutes (the hall's
    # valve still cannot be read), not the moment it ends.
    await house.run(11 * MINUTE)
    assert house.alarm().state == "off"
    assert house.issue(LOCK_ISSUE) is None
    assert house.kinds() == ["start", "end"]
    assert house.told("limits_lifted_by") == climates(rig, "cold")
    assert not house.lit()  # VT does not call: that is VT's
    assert house.call_reason() == "below_threshold"


@both_paths
async def test_the_lock_stands_where_the_cold_rooms_own_valve_is_shut(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """At 3 °C the cold room's own valve at 5 %: not surely open, so the lock of the other room's
    dead valve goes on, its alarm on."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 5)
    valve_room(rig, "hall", "unavailable")
    asking(rig, "cold", 1.0, current_temperature=3.0, temperature=20.0)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(5 * MINUTE)
    assert house.alarm().state == "on"
    assert not house.lit()
    assert house.told("limits_lifted_by") == []
    lose(rig, "hall", "0")
    await house.run(3 * MINUTE)
    assert house.alarm().state == "off"


# --- what stays ---------------------------------------------------------------------------------


@both_paths
async def test_the_least_pause_still_waits(rig: Rig, relay: FakeRelay, path: str) -> None:
    """VT drops its call, and calls again one minute later: the boiler waits the five minutes,
    then heats."""
    house = await cold_house(rig, path, relay, least_pause=True, least_pause_min=5)
    rig.zones.set_helper("on")
    assert await house.heats_within(2 * MINUTE) is not None
    quiet(rig, "cold", current_temperature=6.0)
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    asking(rig, "cold", 1.0, current_temperature=6.0, temperature=20.0)
    rig.zones.set_helper("on")
    sent = house.mark()
    await house.run(4 * MINUTE)
    assert not house.lit(sent)
    assert await house.heats_within(2 * MINUTE) is not None


# --- no reading: the hour -----------------------------------------------------------------------


@both_paths
async def test_a_thermometer_that_turns_unavailable_gives_the_limits_back_after_an_hour(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Read at 6 °C, then unavailable while VT's last measurement stays where it was: the room is
    taken as near for the hour since, and the burn goes on; after it the limit counts again, and the
    burn ends after the wait."""
    vt = obeying_vt(rig)
    house = await cold_house(rig, path, relay)
    house.before_step = vt.tick
    assert await house.heats_within(2 * MINUTE) is not None
    thermostat = rig.zones.thermostats["cold"]
    thermostat.measured = dt_util.utcnow()
    rig.hass.states.async_set(thermostat.thermometer, "unavailable")
    assert all(step.heats for step in await house.run(55 * MINUTE, step=30))
    assert house.told("limits_lifted_by") == climates(rig, "cold")
    assert await house.off_within(12 * MINUTE) is not None
    await house.run(5 * MINUTE)
    assert not house.heats()
    held_by_the_limit(house, vt)


@both_paths
async def test_a_thermometer_unavailable_from_the_start_is_no_frost(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Nothing read ever and VT measured it long ago: nothing known, so not near."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 10)
    valve_room(rig, "hall", 0, asks=False)
    asking(rig, "cold", 1.0, current_temperature=3.0, temperature=20.0)
    thermostat = rig.zones.thermostats["cold"]
    thermostat.measured = START - timedelta(hours=3)
    rig.hass.states.async_set(thermostat.thermometer, "unavailable")
    house = await open_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(10 * MINUTE, step=20)
    assert not house.lit()
    held_by_the_limit(house, vt)


@both_paths
@pytest.mark.parametrize(("minutes", "heats"), [(10, True), (50, True), (70, False), (180, False)])
async def test_a_restart_with_the_room_at_6_measured_before_it(
    rig: Rig, relay: FakeRelay, path: str, minutes: int, heats: bool
) -> None:
    """VT has not measured the room since the plugin started, so its thermometer is not trusted;
    its last measurement, less than an hour before, still tells that it is cold: the room lifts the
    limits at the first step. Older than an hour it tells nothing."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", 10)
    valve_room(rig, "hall", 0, asks=False)
    asking(rig, "cold", 1.0, current_temperature=6.0, temperature=20.0)
    rig.zones.thermostats["cold"].measured = START - timedelta(minutes=minutes)
    house = await open_house(rig, path, relay)
    house.before_step = vt.tick
    reached = await house.heats_within(90)
    assert (reached is not None) is heats
    if heats:
        assert house.told("limits_lifted_by") == climates(rig, "cold")
    else:
        await house.run(5 * MINUTE, step=20)
        assert not house.lit()
        held_by_the_limit(house, vt)


# --- L63: several cold rooms on relays that take turns -------------------------------------------

BURN_LOW_AT = 90.0  # seconds: from here the third room's valve is at 8 %
OPEN_S = 180.0  # a relay's opening time, 3 minutes


async def take_turns(
    rig: Rig,
    house: House,
    devices: list[str],
    until: float,
    *,
    clock: float = 0.0,
    on_s: float = 90.0,
    steady: str | None = None,
    steady_at: float = 0.0,
) -> tuple[float, list[tuple[float, Any]]]:
    """The relays of ``devices`` on for ``on_s`` seconds each, in turn, and the hall's valve at 8 %
    from ``BURN_LOW_AT``; ``steady``: one more relay that is on for good from ``steady_at``. Runs
    from ``clock`` to ``until``; gives the new clock and each step's time and what it left."""
    found: list[tuple[float, Any]] = []
    while clock < until:
        turn = int(clock // on_s) % len(devices)
        for number, device in enumerate(devices):
            relay_says(rig, device, "on" if number == turn else "off")
        if steady is not None:
            relay_says(rig, steady, "on" if clock >= steady_at else "off")
        if clock >= BURN_LOW_AT:
            rig.zones.set_valve("hall", 8)
        (step,) = await house.run(10)
        clock += 10.0
        found.append((clock, step))
    return clock, found


async def turns_house(
    rig: Rig, path: str, relay: FakeRelay | None, wait: int, steady: bool = False
):
    """Two cold rooms (6 °C) on relays, a hall on a valve at 60 % that asks; VT calls for them. With
    ``steady``, a third cold room on a relay."""
    valve_room(rig, "living", 0, asks=False)
    devices = [relay_room(rig, name, "off") for name in ("cold1", "cold2")]
    valve_room(rig, "hall", 60)
    names = ["cold1", "cold2"]
    if steady:
        devices.append(relay_room(rig, "steady", "off"))
        names.append("steady")
    for name in names:
        asking(rig, name, 1.0, current_temperature=6.0, temperature=20.0)
    house = await open_house(rig, path, relay, wait=wait)
    return house, devices


@both_paths
@pytest.mark.parametrize("wait", [2, 10])
async def test_cold_rooms_on_relays_that_take_turns_end_the_burn_and_the_boiler_is_sent_off(
    rig: Rig, relay: FakeRelay, path: str, wait: int
) -> None:
    """Two rooms at 6 °C, their relays on 90 seconds and off 90 in turn, so none ever has the 3
    minutes it needs to open; the third valve at 60 %, then at 8 %. The boiler is sent "heat" at the
    start and through the wait, "off" by the wait and one opening time at the latest, and is never
    lit again for the rest of the hour. The owner sees why: the relay is opening."""
    house, devices = await turns_house(rig, path, relay, wait)
    wait_s = wait * 60.0
    held_by = BURN_LOW_AT + wait_s + OPEN_S
    clock, early = await take_turns(rig, house, devices[:2], held_by + 30.0)
    assert all(step.heats for at, step in early if at <= BURN_LOW_AT + wait_s - 20.0)
    assert not any(step.heats for at, step in early if at >= held_by + 20.0)
    assert OPENING in house.reasons()
    assert house.told("limits_lifted_by") != []
    sent = house.mark()
    _, late = await take_turns(rig, house, devices[:2], HOUR, clock=clock)
    assert not house.lit(sent)
    assert not any(step.heats for _at, step in late)
    assert house.told("may_start") is False
    assert house.call_reason() is not None
    house.only_own_calls()


@both_paths
async def test_a_cold_rooms_relay_that_stays_on_for_its_whole_opening_time_keeps_the_burn(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The other side: a third cold room's relay is switched on just before the wait ends and stays
    on. It opens before the hold would come; a way is there, and the boiler is sent "heat" for the
    whole hour, with no "off" between."""
    house, devices = await turns_house(rig, path, relay, 2, steady=True)
    steady_at = BURN_LOW_AT + WAIT_S - 10.0
    _, found = await take_turns(
        rig, house, devices[:2], HOUR, steady=devices[2], steady_at=steady_at
    )
    assert all(step.heats for _at, step in found)
    assert house.told("limits_lifted_by") != []
    if path == "relay":
        assert False not in relay.calls
    else:
        assert ("ch", False) not in rig.gateway.calls


# --- L60: a restart or a save when the room already has 8 °C ------------------------------------


@both_paths
async def test_a_restart_with_the_room_at_8_does_not_remember_it_was_cold(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """The plugin keeps "near freezing" only while it runs (the plan, F1): after a restart a room at
    8 °C, whose measurement VT made ten minutes before, is no cold room. The kept burn goes on into
    the start; the limits count at once, the sum of 10 is below Y, and the burn ends after the wait,
    named as the limit holds it, with nothing lifted."""
    valve_room(rig, "living", 10)
    rig.zones.thermostats["living"].measured = START - timedelta(minutes=10)
    house = await restarted(rig, path, relay, hass_storage)
    asking(rig, "living", 1.0, current_temperature=8.0, temperature=20.0)
    await house.run(MINUTE)
    assert house.heats()
    assert house.told("limits_lifted_by") == []
    await house.run(2 * MINUTE + 20)
    assert not house.heats()
    assert house.held().state == "on"
    assert house.told("reason") == TOO_CLOSED
    assert house.told("limits_lifted_by") == []
    sent = house.mark()
    await house.run(10 * MINUTE)
    assert not house.lit(sent)


@both_paths
async def test_a_restart_with_the_room_at_6_keeps_the_limits_lifted(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """The same restart with the room at 6 °C, measured ten minutes before: lifted from the first
    step; the burn goes on for twenty minutes."""
    valve_room(rig, "living", 10)
    rig.zones.thermostats["living"].measured = START - timedelta(minutes=10)
    house = await restarted(rig, path, relay, hass_storage)
    asking(rig, "living", 1.0, current_temperature=6.0, temperature=20.0)
    steps = await house.run(20 * MINUTE)
    assert all(step.heats for step in steps)
    assert house.told("limits_lifted_by") == climates(rig, "living")


@both_paths
async def test_saving_the_settings_with_the_room_at_8_gives_the_limits_back(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A room lifts the limits at 6 °C and heats; it warms to 8 °C, still lifting. The settings are
    saved: the plugin starts anew and does not know the room was cold. Nothing lifts, the sum of 10
    is below Y. On a gateway the saved burn goes on for the wait and ends, named as the limit holds
    it; a relay rests at a save and is not lit again."""
    house = await cold_house(rig, path, relay)
    assert await house.heats_within(2 * MINUTE) is not None
    asking(rig, "cold", 1.0, current_temperature=8.0, temperature=20.0)
    await house.run(MINUTE)
    assert house.told("limits_lifted_by") == climates(rig, "cold")
    sent = house.mark()
    await saved(rig, valve_guard_wait_min=3)
    steps = await house.run(MINUTE)
    assert house.told("limits_lifted_by") == []
    if path == "water":
        assert all(step.heats for step in steps)
        assert await house.off_within(4 * MINUTE) is not None
    else:
        assert not house.lit(sent)
    await house.run(MINUTE)
    sent = house.mark()
    await house.run(10 * MINUTE)
    assert not house.lit(sent, handed_back=True)
    assert not house.heats()
    assert house.held().state == "on"
    assert house.told("reason") == TOO_CLOSED
    assert house.told("limits_lifted_by") == []


@both_paths
async def test_saving_the_settings_with_the_room_at_6_keeps_it_lifting(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """At 6 °C, VT's measurement fresh: the save changes nothing for the room; the limits stay
    lifted and the boiler heats for it again at once, on both paths."""
    house = await cold_house(rig, path, relay)
    assert await house.heats_within(2 * MINUTE) is not None
    await saved(rig, valve_guard_wait_min=3)
    assert await house.heats_within(2 * MINUTE) is not None
    await house.run(10 * MINUTE)
    assert house.heats()
    assert house.told("limits_lifted_by") == climates(rig, "cold")


# --- L55: a cold room whose valve cannot be read --------------------------------------------------


@both_paths
async def test_a_cold_room_whose_valve_cannot_be_read_ends_the_locks_alarm_and_names_the_valve(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A room at 15 °C asks, its valve cannot be read: a lock, its alarm and repair after two
    minutes, one "start". The room falls to 6 °C and VT calls: the boiler heats (its valve may be
    open), the lock is over, its alarm ends as a lock's does, ten minutes after, with one "end" and
    without a repair of the lock; what stays is the repair for the valve that cannot be read. It is
    read again: that goes too."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "cold", "unavailable")
    asking(rig, "cold", 1.0, current_temperature=15.0, temperature=20.0)
    house = await open_house(rig, path, relay, settle=True)
    house.before_step = vt.tick
    await house.run(4 * MINUTE)
    assert house.alarm().state == "on"
    assert house.issue(LOCK_ISSUE) is not None
    assert house.kinds() == ["start"]
    assert not house.lit()
    asking(rig, "cold", 1.0, current_temperature=6.0, temperature=20.0)
    assert await house.heats_within(MINUTE) is not None
    steps = await house.run(11 * MINUTE)
    assert all(step.heats for step in steps)
    assert vt.answers[-1] is not False
    assert house.alarm().state == "off"
    assert house.issue(LOCK_ISSUE) is None
    assert house.kinds() == ["start", "end"]
    lost = house.issue(LOST_ISSUE)
    assert lost is not None
    assert "cold" in (lost.translation_placeholders or {})["valves"]
    assert house.told("limits_lifted_by") == climates(rig, "cold")
    lose(rig, "cold", "10")
    await house.run(30)
    assert house.issue(LOST_ISSUE) is None
    assert house.heats()


# --- W66's mark beside the lift -----------------------------------------------------------------


@both_paths
@pytest.mark.parametrize("kept", [False, True], ids=["lifting", "kept"])
async def test_a_marked_relay_alone_at_5_degrees_heats_unless_it_keeps_the_limits(
    rig: Rig, relay: FakeRelay, path: str, kept: bool
) -> None:
    """The mark "too small to heat alone" does not count where the room lifts the limits; on the
    list its mark holds, by the mark's own reason."""
    relay_room(rig, "bath", "on")
    asking(rig, "bath", 1.0, current_temperature=5.0, temperature=20.0)
    vt = obeying_vt(rig)
    house = await small_house(rig, path, relay, kept=("bath",) if kept else ())
    house.before_step = vt.tick
    if kept:
        await house.run(10 * MINUTE, step=20)
        assert not house.lit()
        assert house.told("reason") == WAIT_REASON
        assert vt.answers[-1] is False
    else:
        assert await house.heats_within(5 * MINUTE) is not None
        assert WAIT_REASON not in house.reasons()
        assert vt.answers[-1] is not False
        assert house.told("limits_lifted_by") == climates(rig, "bath")
