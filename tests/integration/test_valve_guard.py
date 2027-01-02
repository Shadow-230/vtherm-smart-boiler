"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``): the limit of open valves at
control's level, in Home Assistant — what the boiler is written and what the owner sees.

Written from the plan's rules (R1 to R20), not from the code. Each test says its rule. The rooms'
valves and relays, VT's zones and the boiler are fakes; both ways of driving the boiler are
tested, a gateway ("water") and a relay, and once an interface that knows heating off only as a
setpoint of 0. The lock's alarm, the warnings, the restart and VT told are in
``test_valve_guard_told.py``.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.signals import Signal

from .test_control import (  # the fixtures come with them
    FLOOR_ASKS,
    STRAIGHT_CIRCUIT,
    VT_DELAY,
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
    vt_waits,
)
from .valve_guard_house import (
    GUARD_WORDS,
    HAND_BACK,
    MINUTE,
    NOT_KNOWN,
    OPENING,
    PATHS,
    START,
    STOP,
    TOO_CLOSED,
    WAY,
    asking,
    head,
    lose,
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


# --- Too few valves open: no start ------------------------------------------------------------


@pytest.mark.parametrize("path", [*PATHS, "expiring"])
async def test_a_boiler_vt_calls_is_not_started_below_x_and_starts_at_x(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R3, R7: VT calls and the only valve stands at 40 %: nothing heats, on any path — not even
    a setpoint where 0 is the only "off". The owner is told why. At X the boiler starts."""
    valve_room(rig, "living", 40)
    house = await open_house(rig, path, relay)
    steps = await house.run(5 * MINUTE)
    assert rig.hass.states.get(rig.zones.helper).state == "on"  # VT calls throughout
    assert not house.lit()
    assert {step.mode for step in steps} == {"idle"}
    assert all(TOO_CLOSED in step.reasons for step in steps)
    assert house.call_reason() == TOO_CLOSED
    assert rig.state("binary_sensor", "boiler_called").state == "off"
    assert house.no_heat() == ("on", TOO_CLOSED)
    assert house.held().state == "on"
    assert {
        key: house.told(key)
        for key in (
            "reason",
            "may_start",
            "start_above",
            "stop_below",
            "openings_sum",
            "openings_not_known",
        )
    } == {
        "reason": TOO_CLOSED,
        "may_start": False,
        "start_above": START,
        "stop_below": STOP,
        "openings_sum": 40,
        "openings_not_known": 0,
    }
    rig.zones.set_valve("living", START)
    await house.run(20)
    assert house.heats()
    assert house.control_state().state == "heating"
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("may_start") is True
    assert house.told("openings_sum") == START
    assert house.no_heat()[0] == "off"
    assert not GUARD_WORDS & set(house.reasons())
    house.only_own_calls()


@both_paths
async def test_held_writes_what_vts_own_off_writes(rig: Rig, relay: FakeRelay, path: str) -> None:
    """R7, "held means off": the same commands as when nobody calls, no hand-back among them."""
    valve_room(rig, "living", 0, asks=False)
    house = await open_house(rig, path, relay)
    await house.run(5 * MINUTE)
    vts_off = set(map(str, house.record()))
    sent = house.mark()
    asking(rig, "living")
    await house.run(5 * MINUTE)
    assert set(map(str, house.record()[sent:])) <= vts_off
    assert ("setpoint", 0.0) not in rig.gateway.calls


@both_paths
@pytest.mark.parametrize(("opening", "starts"), [(49.9, False), (50, True), (50.1, True)])
async def test_x_exactly_reached_is_enough(
    rig: Rig, relay: FakeRelay, path: str, opening: float, starts: bool
) -> None:
    """R3: a start needs a sum at X or above, X itself included."""
    valve_room(rig, "living", opening)
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert house.heats() is starts
    assert house.lit() is starts


@both_paths
@pytest.mark.parametrize(("opening", "stops"), [(25, False), (24.9, True)])
async def test_a_burn_goes_on_at_exactly_y_and_ends_just_below(
    rig: Rig, relay: FakeRelay, path: str, opening: float, stops: bool
) -> None:
    """R3: while it heats, it goes on down to Y, Y itself included."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    assert house.heats()
    rig.zones.set_valve("living", opening)
    await house.run(10 * MINUTE)
    assert house.heats() is not stops
    assert house.held().state == ("on" if stops else "off")


@both_paths
@pytest.mark.parametrize("wait", [1, 2, 10])
async def test_below_y_heating_goes_on_through_the_wait_and_then_stops(
    rig: Rig, relay: FakeRelay, path: str, wait: int
) -> None:
    """R3: below Y for W without a break turns heating off; not a second earlier, and until then
    nothing is told as held."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, wait=wait)
    await house.run(MINUTE)
    sent = house.mark()
    rig.zones.set_valve("living", 10)
    waited = await house.run(wait * MINUTE)  # its first step is the first to see it
    assert all(step.heats for step in waited)
    assert all(step.held == "off" for step in waited)
    assert all(step.no_heat == "off" for step in waited)
    await house.run(20)
    assert not house.heats()
    assert house.control_state().state == "idle"
    assert TOO_CLOSED in house.reasons()
    assert house.held().state == "on"
    assert house.no_heat() == ("on", TOO_CLOSED)
    assert sent < house.mark()
    sent = house.mark()
    await house.run(10 * MINUTE)
    assert not house.lit(sent)


@both_paths
async def test_back_at_y_within_the_wait_nothing_stops_and_the_wait_begins_anew(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R3, "without a break": a valve back at Y for one step starts the wait from the beginning."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    for _ in range(3):
        rig.zones.set_valve("living", 10)
        assert all(step.heats for step in await house.run(110))
        rig.zones.set_valve("living", STOP)
        assert all(step.heats for step in await house.run(10))
    rig.zones.set_valve("living", 10)
    assert all(step.heats for step in await house.run(110))
    await house.run(30)
    assert not house.heats()


@both_paths
async def test_after_a_stop_x_is_asked_for_again(rig: Rig, relay: FakeRelay, path: str) -> None:
    """R3: stopped, a sum between Y and X is not enough, however long; X is."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.zones.set_valve("living", 0)
    await house.run(3 * MINUTE)
    assert not house.heats()
    sent = house.mark()
    rig.zones.set_valve("living", 40)
    await house.run(20 * MINUTE)
    assert not house.lit(sent)
    assert TOO_CLOSED in house.reasons()
    rig.zones.set_valve("living", 50)
    await house.run(20)
    assert house.heats()


@both_paths
async def test_after_vts_own_off_x_is_asked_for_too(rig: Rig, relay: FakeRelay, path: str) -> None:
    """R3: "so also after any stop": VT stops a burn that went on at 30 % and calls back. The
    boiler waits for X."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.zones.set_valve("living", 30)
    await house.run(5 * MINUTE)
    assert house.heats()
    quiet(rig, "living")
    await house.run(3 * MINUTE)
    assert not house.heats()
    sent = house.mark()
    asking(rig, "living")
    await house.run(5 * MINUTE)
    assert not house.lit(sent)
    assert house.no_heat() == ("on", TOO_CLOSED)
    rig.zones.set_valve("living", 50)
    await house.run(20)
    assert house.heats()


@both_paths
async def test_the_stop_is_not_held_back_by_the_hold_of_vts_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R7, "Who wins" 8 before 12: VT turns off while the burner burns, which alone is held for
    2 minutes; the valves too closed for W end heating within that hold."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, wait=1)
    rig.flame = True
    await house.run(MINUTE)
    rig.zones.set_valve("living", 0)
    await house.run(40)
    quiet(rig, "living")
    await house.run(10)
    assert house.heats()  # VT's "off" held, the wait not over
    await house.run(30)
    assert not house.heats()


@both_paths
async def test_the_stop_is_not_held_back_by_vts_activation_delay(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R7, "Who wins" 8 before 11: heating held on through VT's delay stops with the guard."""
    valve_room(rig, "living", 60)
    rig.zones.stand_in.entry_infos[VT_DELAY] = 300
    house = await open_house(rig, path, relay)
    rig.flame = True
    await house.run(MINUTE)
    rig.zones.set_helper("off")
    await house.run(30)
    await vt_waits(rig, 300)
    await house.run(MINUTE)
    assert house.heats()  # held through VT's delay
    rig.zones.set_valve("living", 0)
    await house.run(2 * MINUTE + 20)
    assert not house.heats()


@both_paths
async def test_vt_stopped_shows_vts_own_reason_while_the_sensor_still_says_held(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R17: a hold is the reason only while VT would call. The sensor does not look at whether
    VT calls: were it to call now, no heat would come."""
    valve_room(rig, "living", 10, asks=False)
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert house.control_state().state == "idle"
    assert "no_demand" in house.reasons()
    assert not GUARD_WORDS & set(house.reasons())
    assert house.call_reason() == "no_demand"
    assert house.no_heat()[0] == "off"  # nobody waits for heat
    assert house.held().state == "on"
    assert house.told("reason") == TOO_CLOSED
    assert house.told("may_start") is False


# --- Which openings count -----------------------------------------------------------------------


@both_paths
async def test_every_single_valve_counts_and_the_rooms_add_up(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R1: percent points add up: two valves of one room and one of another, 20 + 15 + 14 = 49;
    with one point more the boiler starts."""
    valve_room(rig, "living", 20)
    rig.zones.give_valves("living", [20, 15])
    valve_room(rig, "bath", 14, asks=False)
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert house.told("openings_sum") == 49
    assert not house.lit()
    rig.zones.set_valve("bath", 15)
    await house.run(20)
    assert house.heats()


async def test_a_valve_listed_twice_counts_once(rig: Rig) -> None:
    """R1: one valve at 30 % named twice by its room, and by a second room too, is 30, not 90."""
    valve = valve_room(rig, "living", 30)
    rig.zones.configure("living", underlying_entity_ids=[valve, valve])
    valve_room(rig, "bath", 0)
    rig.zones.configure("bath", underlying_entity_ids=[valve])
    house = await open_house(rig)
    await house.run(2 * MINUTE)
    assert house.told("openings_sum") == 30
    assert not house.lit()


@pytest.mark.parametrize(
    ("closing", "opening", "counted"),
    [
        (None, 5, 0),  # the low-flow warning's limit: shut
        (None, 5.1, 5),
        (90, 10, 0),  # VT's own closed position
        (90, 11, 11),
        ("wide", 10, 10),  # no number: as 100
        (0, 100, 0),  # VT never lets it open
    ],
)
async def test_a_valve_at_vts_closed_position_counts_as_shut(
    rig: Rig, closing: Any, opening: float, counted: int
) -> None:
    """R1, "Small openings": a valve at or below VT's closed position, or at or below 5 %, is 0;
    six such rooms must not add up to a way for the water."""
    for room in ("living", "bath", "den", "hall", "attic", "study"):
        valve_room(rig, room, 0, kind="over_climate_valve", asks=room == "living")
        rig.zones.configure(room, max_closing_degree=closing)
    rig.zones.set_valve("living", opening)
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.told("openings_sum") == counted
    for room in ("bath", "den", "hall", "attic", "study"):
        rig.zones.set_valve(room, opening)
    await house.run(MINUTE)
    if counted == 0:
        assert house.told("openings_sum") == 0
        assert not house.lit()


@both_paths
@pytest.mark.parametrize("reading", ["unavailable", "unknown", "abc", "nan", "-3", "101", None])
async def test_a_reading_that_is_no_opening_counts_nothing_and_starts_nothing(
    rig: Rig, relay: FakeRelay, path: str, reading: str | None
) -> None:
    """R4, negative: an opening that cannot be read, or its entity missing, is 0 at once, never
    its last value: VT calling, nothing starts, and the reason is the valve."""
    valve_room(rig, "living", reading)
    house = await open_house(rig, path, relay)
    await house.run(3 * MINUTE)
    assert not house.lit()
    assert house.told("openings_sum") == 0
    assert house.told("openings_not_known") == 1
    assert house.told("reason") == NOT_KNOWN
    assert NOT_KNOWN in house.reasons()
    assert house.call_reason() == NOT_KNOWN
    assert house.no_heat() == ("on", NOT_KNOWN)
    lose(rig, "living", "60")
    await house.run(20)
    assert house.heats()
    assert house.told("openings_not_known") == 0


@pytest.mark.parametrize("maximum", [0, -5, "wide", None, float("nan"), True])
async def test_a_largest_opening_that_is_no_number_counts_as_100(rig: Rig, maximum: Any) -> None:
    """ "The sum", negative: the valve entity's ``max`` of 0, missing or nonsense: the 100 of the
    low-flow warning's rule, never an error and never a division by it."""
    valve_room(rig, "living", 40, maximum=maximum)
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.told("openings_sum") == 40
    assert not house.lit()
    rig.zones.set_valve("living", 50)
    await house.run(20)
    assert house.heats()


async def test_a_valve_counts_over_its_own_maximum(rig: Rig) -> None:
    """ "Which openings count": an entity from 0 to 255 at 127 is 49.8 %, not 127 — and it is shown
    rounded down, so it never reads as if it had reached the 50 % it waits for."""
    valve_room(rig, "living", 127, maximum=255)
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.told("openings_sum") == 49
    assert not house.lit()  # 49.8: below X
    rig.zones.set_valve("living", 128)
    await house.run(20)
    assert house.heats()


@both_paths
async def test_one_valve_lost_beside_enough_others_locks_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R4, R5: one unreadable valve among others counts as 0; the others reach X: it heats."""
    valve_room(rig, "living", 60)
    valve_room(rig, "bath", "unavailable")
    house = await open_house(rig, path, relay)
    await house.run(5 * MINUTE)
    assert house.heats()
    assert house.held().state == "off"
    assert house.told("openings_not_known") == 1
    assert house.told("openings_sum") == 60
    assert house.alarm().state == "off"


@both_paths
async def test_a_dropout_shorter_than_the_wait_changes_nothing_in_a_burn(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R4: no last value is kept, but in a burn W bridges a valve lost for a moment."""
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    lose(rig, "living")
    assert all(step.heats for step in await house.run(110))
    lose(rig, "living", "60")
    assert all(step.heats for step in await house.run(5 * MINUTE))
    assert house.events == []


@both_paths
async def test_a_room_outside_the_boiler_counts_its_valve_and_never_calls(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "Which openings count": a room marked outside the boiler on purpose: water flows there,
    so its valve counts as it stands; but it asks for nothing, readable or not."""
    valve_room(rig, "living", 20)
    valve_room(rig, "stairs", 20, asks=False)
    stairs = rig.zones.entities["stairs"]
    rig.zones.configure("stairs", used_by_controls_central_boiler=False)

    def outside(entry_options: dict[str, Any]) -> None:
        entry_options["circuits"] = [{**STRAIGHT_CIRCUIT, "outside_boiler": [stairs]}]

    house = await open_house(rig, path, relay, change=outside)
    await house.run(MINUTE)
    assert house.told("openings_sum") == 40
    assert not house.lit()
    rig.zones.set_valve("stairs", 30)
    await house.run(20)
    assert house.heats()
    # Its valve lost while only it "asks": no lock, VT's rooms ask for nothing.
    quiet(rig, "living")
    asking(rig, "stairs")
    lose(rig, "stairs")
    await house.run(5 * MINUTE)
    assert not house.heats()
    assert house.told("reason") == TOO_CLOSED


# --- Relays -------------------------------------------------------------------------------------


@both_paths
@pytest.mark.parametrize(
    ("told", "field", "expected"),
    [
        (0, 3, 180),  # VT waits nothing: the plugin's own field
        (0, 0, 0),  # neither: a relay that is on is open
        (None, 1, 60),  # VT tells none
        (120, 10, 600),  # the field goes before a shorter VT delay, and counts whole
        (60, 3, 180),  # VT's short delay no longer shortens the time
        (240, 3, 240),  # VT's delay is the longer
        (180, 3, 180),
        (600, 1, 300),  # at most 5 minutes of it
        (600, 8, 480),  # the field above 5 minutes counts whole
        (120, 0, 120),  # the field at 0: VT's delay alone
        (-60, 3, 180),  # a negative delay is none
        ("soon", 2, 120),  # no number: the field
    ],
)
async def test_a_relay_counts_once_its_actuator_had_the_time_to_open(
    rig: Rig, relay: FakeRelay, path: str, told: Any, field: int, expected: float
) -> None:
    """R2: the opening time is the longer of VT's activation delay (at most 5 minutes of it) and
    the field. VT's helper is on all along here, as where the plugin's "no" did not reach VT."""
    device = relay_room(rig, "living", "off", asks=False)
    if told is None:
        rig.zones.stand_in.entry_infos.pop(VT_DELAY)
    else:
        rig.zones.stand_in.entry_infos[VT_DELAY] = told
    house = await open_house(rig, path, relay, opening=field)
    await house.run(MINUTE)
    relay_says(rig, device, "on")
    asking(rig, "living")
    rig.zones.set_helper("on")
    assert not house.lit()
    steps = await house.run(expected) if expected else []
    assert not house.lit()
    for step in steps:  # an ordinary start: no hold, no alarm, no cut in the heat
        assert OPENING in step.reasons, step
        assert step.held == "off", step
        assert step.no_heat == "off", step
        assert step.call == OPENING, step
    if steps:
        assert house.told("may_start") is False
        assert house.told("reason") is None
    await house.run(20)
    assert house.heats()
    assert house.told("openings_sum") == 100
    assert house.told("may_start") is True
    assert house.events == []


@both_paths
async def test_the_opening_time_and_vts_delay_run_together(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R12: a relay turns on, VT announces its delay of 2 minutes: the start comes as both end,
    never at their sum. The field is 0 here, so VT's delay is the opening time."""
    device = relay_room(rig, "living", "off", asks=False)
    rig.zones.stand_in.entry_infos[VT_DELAY] = 120
    house = await open_house(rig, path, relay, opening=0)
    await house.run(MINUTE)
    rig.zones.set_helper("off")
    relay_says(rig, device, "on")
    asking(rig, "living")
    await vt_waits(rig, 120)
    await house.run(120)
    assert not house.lit()
    rig.zones.set_helper("on")  # VT's delay is over
    await house.run(20)
    assert house.heats()


@both_paths
async def test_a_relay_on_for_less_than_its_time_never_starts_the_boiler(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R12, "What stays": on for 2 minutes of every 10 with an opening time of 3: no start in
    an hour, and nothing of it is a lock."""
    device = relay_room(rig, "living", "off")
    house = await open_house(rig, path, relay)
    rig.zones.set_helper("on")
    for _ in range(6):
        relay_says(rig, device, "on")
        await house.run(2 * MINUTE)
        relay_says(rig, device, "off")
        await house.run(8 * MINUTE)
    assert not house.lit()
    assert house.events == []
    assert house.told("reason") == TOO_CLOSED  # off is 0 at once


@both_paths
async def test_a_wait_of_ten_minutes_bridges_a_relays_off_part(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R2, R3: off is 0 at once, and a relay back on has to open anew; with W 10 the burn goes
    through an off part of under 3 minutes of a 10-minute cycle, and 3 to open. Everything shut
    for 3 minutes ends it, though W is 10 (rule 6b)."""
    device = relay_room(rig, "living", "on")
    house = await open_house(rig, path, relay, wait=10)
    rig.zones.set_helper("on")
    await house.run(4 * MINUTE)
    assert house.heats()
    for _ in range(3):
        relay_says(rig, device, "off")
        assert all(step.heats for step in await house.run(2.5 * MINUTE))
        relay_says(rig, device, "on")
        assert all(step.heats for step in await house.run(7.5 * MINUTE))
    relay_says(rig, device, "off")
    await house.run(3 * MINUTE + 20)
    assert not house.heats()


@both_paths
async def test_a_relay_off_for_four_minutes_holds_heating_at_three_though_w_is_ten(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Rule 6b: the only relay off, everything shut, W 10 minutes: heating goes on for the first
    3 minutes and is held after them, not at 10."""
    device = relay_room(rig, "living", "on")
    house = await open_house(rig, path, relay, wait=10)
    rig.zones.set_helper("on")
    await house.run(4 * MINUTE)
    assert house.heats()
    relay_says(rig, device, "off")
    assert all(step.heats for step in await house.run(2.5 * MINUTE))
    await house.run(MINUTE)
    assert not house.heats()
    assert house.held().state == "on"


@both_paths
async def test_a_relay_opening_after_a_hold_keeps_the_signal_on_until_heat_comes(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R20: "while only a relay is still opening it keeps its value": after a hold "Gives no
    heat" stays on through the 3 minutes of opening, and goes off with the heat, once."""
    device = relay_room(rig, "living", "off")
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert house.no_heat() == ("on", TOO_CLOSED)
    relay_says(rig, device, "on")
    steps = await house.run(4 * MINUTE)
    assert [step.no_heat for step in steps] == ["off" if step.heats else "on" for step in steps]
    assert house.heats()


@pytest.mark.parametrize("state", ["unavailable", "unknown", "open", None])
async def test_a_relay_that_reads_neither_on_nor_off_is_not_open(
    rig: Rig, state: str | None
) -> None:
    """R4, negative: a relay that cannot be read is 0, and its asking room locks heating."""
    device = relay_room(rig, "living", "on")
    house = await open_house(rig, opening=0)
    await house.run(MINUTE)
    assert house.heats()
    relay_says(rig, device, state)
    await house.run(2 * MINUTE + 20)
    assert not house.heats()
    assert house.told("reason") == NOT_KNOWN
    assert house.told("openings_not_known") == 1


async def test_an_inverted_relay_is_open_while_it_reads_off(rig: Rig) -> None:
    """ "Which openings count": VT's "inverted" respected: "on" is shut, "off" is open."""
    device = relay_room(rig, "living", "on", inverted=True)
    house = await open_house(rig, opening=1)
    await house.run(5 * MINUTE)
    assert not house.lit()
    assert house.told("openings_sum") == 0
    relay_says(rig, device, "off")
    await house.run(50)
    assert not house.lit()
    await house.run(40)
    assert house.heats()


async def test_relays_and_valves_in_percent_add_up(rig: Rig) -> None:
    """R1, R2: a valve at 30 % and a relay: still opening, the valve alone is the sum now; once
    open, 130."""
    valve_room(rig, "living", 30)
    device = relay_room(rig, "bath", "off")
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.told("reason") == TOO_CLOSED
    relay_says(rig, device, "on")
    await house.run(MINUTE)
    assert OPENING in house.reasons()
    assert house.held().state == "off"
    assert house.told("openings_sum") == 30
    assert not house.lit()
    await house.run(2 * MINUTE + 20)
    assert house.heats()
    assert house.told("openings_sum") == 130
    relay_says(rig, device, "off")  # between Y and X: the burn goes on
    assert all(step.heats for step in await house.run(10 * MINUTE))


@both_paths
async def test_a_plain_head_is_locked_alone_and_heats_beside_an_open_valve(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R5, "Which openings count": a plain thermostat head cannot tell its opening: calling alone
    it is locked; a valve at 40 % does not help, one at X does."""
    plain_room(rig, "living")
    valve_room(rig, "bath", 40, asks=False)
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert not house.lit()
    assert house.told("reason") == NOT_KNOWN
    assert house.told("openings_not_known") == 0  # nothing that tells is lost
    assert NOT_KNOWN in house.reasons()
    rig.zones.set_valve("bath", 50)
    await house.run(20)
    assert house.heats()


async def test_a_plain_head_beside_a_relay_that_is_opening_is_an_ordinary_start(
    rig: Rig,
) -> None:
    """R5: no lock while the sum would reach X with the relay counted in full, however long the
    relay needs: no alarm, no event."""
    plain_room(rig, "living")
    device = relay_room(rig, "bath", "off")
    house = await open_house(rig, opening=10, settle=True)
    assert house.told("reason") == NOT_KNOWN
    relay_says(rig, device, "on")
    steps = await house.run(10 * MINUTE)
    assert all(OPENING in step.reasons and step.held == "off" for step in steps)
    await house.run(20)
    assert house.heats()


async def test_a_plain_head_that_does_not_ask_locks_nothing(rig: Rig) -> None:
    """R5: only a room that asks locks."""
    plain_room(rig, "living", asks=False)
    valve_room(rig, "bath", 20)
    house = await open_house(rig)
    await house.run(2 * MINUTE)
    assert house.told("reason") == TOO_CLOSED
    head(rig, "living", True)
    await house.run(20)
    assert house.told("reason") == NOT_KNOWN
    head(rig, "living", False)
    await house.run(20)
    assert house.told("reason") == TOO_CLOSED


# --- Circuits run by other automation (R8) --------------------------------------------------------


@both_paths
@pytest.mark.parametrize("opening", [0, 30])
async def test_a_circuit_without_the_tick_waits_for_the_limit_as_the_rooms_do(
    rig: Rig, relay: FakeRelay, path: str, opening: int
) -> None:
    """R8: a tank asks by its entity and is not ticked: held while the rooms' valves are shut,
    with the limit's reason though no room calls; heated once they reach X."""
    valve_room(rig, "living", opening, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, circuits=with_tank())
    await house.run(5 * MINUTE)
    assert not house.lit()
    assert TOO_CLOSED in house.reasons()
    rig.zones.set_valve("living", 50)
    await house.run(20)
    assert house.heats()
    assert "circuit_asks" in house.reasons()


@both_paths
async def test_a_circuit_with_its_own_way_passes_the_limit(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R8: ticked "Has its own way for the water", it is heated with every room's valve shut. The
    rooms are held all the same, and nobody waits for heat it does not get."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    house = await open_house(rig, path, relay, circuits=with_tank(own_way=True))
    await house.run(2 * MINUTE)
    assert not house.lit()
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await house.run(30 * MINUTE, step=30)  # the water rises by 1 K a minute
    assert house.heats()
    assert house.control_state().state == "heating"
    assert "circuit_asks" in house.reasons()
    assert not GUARD_WORDS & set(house.reasons())
    assert house.held().state == "on"  # were VT to call, the rooms would get no heat of their own
    assert house.told("may_start") is False
    if path == "water":
        assert rig.gateway.setpoints()[-1] == 60.0
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(20)
    assert not house.heats()


@both_paths
async def test_rooms_between_y_and_x_do_not_keep_a_passing_circuits_burn(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R3, R8: the burn was the tank's: as it stops asking, the rooms at 40 % still need X for a
    start of their own, though they called all along."""
    valve_room(rig, "living", 40)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, circuits=with_tank(own_way=True))
    await house.run(5 * MINUTE)
    assert house.heats()
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(20)
    assert not house.heats()
    assert TOO_CLOSED in house.reasons()


@pytest.mark.parametrize("state", ["unavailable", "unknown", None])
@both_paths
async def test_a_passing_circuit_whose_request_is_lost_asks_for_nothing(
    rig: Rig, relay: FakeRelay, path: str, state: str | None
) -> None:
    """R8, negative: it passes only "while it asks"; a request that cannot be read is none."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, circuits=with_tank(own_way=True))
    await house.run(MINUTE)
    assert house.heats()
    relay_says(rig, FLOOR_ASKS, state)
    await house.run(20)
    assert not house.heats()


@both_paths
@pytest.mark.parametrize("state", ["on", "open"])
async def test_a_way_that_is_open_lets_the_circuit_pass(
    rig: Rig, relay: FakeRelay, path: str, state: str
) -> None:
    """R8: with "Its way is open" given, the request passes while that is on or open, and stops
    passing as it closes."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.hass.states.async_set(WAY, state)
    circuits = with_tank(own_way=True, own_way_entity=WAY)
    house = await open_house(rig, path, relay, circuits=circuits)
    await house.run(MINUTE)
    assert house.heats()
    rig.hass.states.async_set(WAY, "off")
    await house.run(20)
    assert not house.heats()
    assert house.told("reason") == TOO_CLOSED


@both_paths
@pytest.mark.parametrize("state", ["off", "closed", "opening", "closing", "wide", "1"])
async def test_a_way_that_is_not_open_holds_the_circuit(
    rig: Rig, relay: FakeRelay, path: str, state: str
) -> None:
    """R8, negative: anything but on and open is not open, "opening" too; a closed way is no
    lock."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.hass.states.async_set(WAY, state)
    circuits = with_tank(own_way=True, own_way_entity=WAY)
    house = await open_house(rig, path, relay, circuits=circuits)
    await house.run(5 * MINUTE)
    assert not house.lit()
    assert house.told("reason") == TOO_CLOSED
    rig.hass.states.async_set(WAY, "open")
    await house.run(20)
    assert house.heats()


@both_paths
@pytest.mark.parametrize("state", ["unavailable", "unknown", None])
async def test_a_way_that_cannot_be_read_locks(
    rig: Rig, relay: FakeRelay, path: str, state: str | None
) -> None:
    """R5, R8, negative: the way's entity unavailable, unknown or missing while the circuit
    asks: no heat, and the lock's reason, not "too few valves"."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    if state is not None:
        rig.hass.states.async_set(WAY, state)
    circuits = with_tank(own_way=True, own_way_entity=WAY)
    house = await open_house(rig, path, relay, circuits=circuits)
    await house.run(5 * MINUTE)
    assert not house.lit()
    assert house.told("reason") == NOT_KNOWN
    assert NOT_KNOWN in house.reasons()
    rig.hass.states.async_set(FLOOR_ASKS, "off")  # it asks no more: nothing to lock for
    await house.run(20)
    assert house.told("reason") == TOO_CLOSED


async def test_a_way_without_the_tick_is_not_looked_at(rig: Rig) -> None:
    """R8, "At a circuit": the entity belongs to the tick: an open way alone passes nothing, a
    lost one locks nothing."""
    valve_room(rig, "living", 0, asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.hass.states.async_set(WAY, "on")
    house = await open_house(rig, circuits=with_tank(own_way=False, own_way_entity=WAY))
    await house.run(2 * MINUTE)
    assert not house.lit()
    rig.hass.states.async_set(WAY, "unavailable")
    await house.run(2 * MINUTE)
    assert house.told("reason") == TOO_CLOSED


# --- Beside the boiler's other states -------------------------------------------------------------


@both_paths
async def test_hot_water_goes_on_while_the_rooms_are_held(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "Hot water is the boiler's own": a draw begins in a hold and goes on through the guard's
    stop of a burn: the plugin writes its heating alone, and nothing lights for the rooms."""
    valve_room(rig, "living", 0)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.dhw = True
    await house.run(5 * MINUTE)
    assert not house.lit()
    rig.dhw = False
    rig.zones.set_valve("living", 60)
    await house.run(MINUTE)
    assert house.heats()
    rig.dhw = True
    rig.zones.set_valve("living", 0)
    await house.run(2 * MINUTE + 20)
    assert not house.heats()
    house.only_own_calls()
    assert ("setpoint", 0.0) not in rig.gateway.calls  # no hand-back in the draw


@both_paths
async def test_beside_the_outdoor_cutoff_the_limit_is_named_first(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "Who wins" 8 before 9: both hold: the limit is named, and nothing heats until neither
    holds. The valves open: the cut-off is named, and heating is still held."""
    rig.outdoor = 25.0
    rig.live()
    valve_room(rig, "living", 10)
    house = await open_house(rig, path, relay, cutoff=True)
    await house.run(2 * MINUTE)
    assert not house.lit()
    assert TOO_CLOSED in house.reasons()
    assert "outdoor_cutoff" not in house.reasons()
    assert house.told("reason") == TOO_CLOSED
    assert house.no_heat() == ("on", TOO_CLOSED)
    rig.zones.set_valve("living", 60)
    await house.run(20)
    assert not house.lit()
    assert "outdoor_cutoff" in house.reasons()
    assert house.held().state == "on"
    assert house.told("reason") == "outdoor_cutoff"
    assert house.told("may_start") is False
    assert house.told("openings_sum") == 60
    assert house.no_heat() == ("on", "outdoor_cutoff")


@both_paths
async def test_at_the_boilers_fault_nothing_is_told_as_held(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "Who wins" 3 before 8: the boiler's own fault is the reason; the plugin holds nothing
    back then, and would not start either."""
    valve_room(rig, "living", 0)
    low, fault = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
    rig.hass.states.async_set(low, "off")
    rig.hass.states.async_set(fault, "off")

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {
            Signal.LOW_PRESSURE_FAULT.value: low,
            Signal.FAULT_INDICATION.value: fault,
        }

    house = await open_house(rig, path, relay, change=faults)
    await house.run(MINUTE)
    assert house.held().state == "on"
    rig.hass.states.async_set(fault, "on")
    rig.hass.states.async_set(low, "on")
    await house.run(6 * MINUTE)
    assert house.control_state().state == "boiler_fault"
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("may_start") is False
    assert not house.lit()
    assert house.call_reason() == "boiler_fault"


@both_paths
async def test_the_limit_holds_in_frost_for_a_room_on_the_list_that_keeps_the_limits(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """W67: the room is on the list of rooms that keep the limits near freezing (the owner's "the
    limit always holds" stays for it): −15 °C outside, a room at 6 °C that opens 40 % calls alone
    for two hours: no heat; the owner sees why."""
    rig.outdoor = -15.0
    rig.live()
    valve_room(rig, "living", 40)
    asking(rig, "living", 1.0, current_temperature=6.0, temperature=20.0)
    house = await open_house(
        rig, path, relay, valve_guard_frost_kept=[rig.zones.entities["living"]]
    )
    steps = await house.run(120 * MINUTE, step=60)
    assert not house.lit()
    assert all(step.held == "on" and TOO_CLOSED in step.reasons for step in steps)


@both_paths
async def test_a_cold_room_that_opens_its_valve_lifts_the_limits_in_frost(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """W67: the same room and house, nothing on the list: below 7 °C it lifts the limits, so the
    boiler heats it at once; the hold is not shown as held by the limits."""
    rig.outdoor = -15.0
    rig.live()
    valve_room(rig, "living", 40)
    asking(rig, "living", 1.0, current_temperature=6.0, temperature=20.0)
    house = await open_house(rig, path, relay)
    steps = await house.run(10 * MINUTE, step=60)
    assert house.lit()
    assert not any(TOO_CLOSED in step.reasons for step in steps)


@both_paths
async def test_with_control_switched_off_the_limit_holds_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "Who wins" 1: control off: nothing is written, the sensor is off with no answer to
    "would it start"; switched on again in the hold, nothing is lit."""
    valve_room(rig, "living", 10)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    await rig.switch(False)
    await house.run(MINUTE)
    sent = house.mark()
    await house.run(5 * MINUTE)
    assert house.mark() == sent
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("may_start") is None
    await rig.switch(True)
    await house.run(MINUTE)
    assert not house.lit(sent)
    assert house.held().state == "on"


@both_paths
@pytest.mark.parametrize(("own_way", "opening"), [(True, 0), (False, 60)])
async def test_a_circuit_on_a_warm_day_heats_where_the_limit_lets_it(
    rig: Rig, relay: FakeRelay, path: str, own_way: bool, opening: int
) -> None:
    """ "Who wins" 7 and 9: the outdoor cut-off holds the rooms: a tank with its own way passes
    the limit and the cut-off; one without it heats, as ever, once the valves are open enough."""
    rig.outdoor = 25.0
    rig.live()
    valve_room(rig, "living", opening)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    house = await open_house(rig, path, relay, cutoff=True, circuits=with_tank(own_way=own_way))
    await house.run(2 * MINUTE)
    assert house.heats()
    assert "circuit_asks" in house.reasons()
    if not own_way:
        rig.zones.set_valve("living", 0)
        await house.run(3 * MINUTE)
        assert not house.heats()


@both_paths
async def test_home_assistant_stopped_in_a_hold_hands_back(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """ "SB unloaded or removed, Home Assistant stopped": the hand-back as today: the thermostat
    has the boiler again, the relay rests."""
    valve_room(rig, "living", 10)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    await rig.hass.async_stop()
    if path == "water":
        assert rig.gateway.calls[-3:] == HAND_BACK
    else:
        assert relay.on is False


# --- All of it off --------------------------------------------------------------------------------


@both_paths
@pytest.mark.parametrize("guard", [False, None])
async def test_switched_off_no_valve_changes_what_the_boiler_is_written(
    rig: Rig, relay: FakeRelay, path: str, guard: bool | None
) -> None:
    """ "All of it off": with the option off, or never stored, the valves shut, lost or not told
    give the boiler, minute by minute, the writes it gets with them open; no reason, alarm,
    notice or event of the limit's, and "Heating held" stays off."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, guard=guard)
    await house.run(5 * MINUTE)
    assert house.heats()
    written: list[list[Any]] = []
    for reading in ("60", "0", "30", "unavailable", "abc", "-3", "101", None, "60"):
        lose(rig, "living", reading)
        sent = house.mark()
        steps = await house.run(3 * MINUTE)
        written.append(house.record()[sent:])
        assert all(step.heats and step.mode == "heating" for step in steps), reading
        assert not any(GUARD_WORDS & set(step.reasons) for step in steps), reading
        assert {step.no_heat for step in steps} == {"off"}, reading
    assert all(part == written[0] for part in written)
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert not house.has("alarm_valves_not_known")
    assert house.events == []
    for key in ("valves_not_known", "valve_opening_lost", "rooms_held_long"):
        assert house.issue(key) is None


async def test_with_the_outdoor_cutoff_alone_the_sensor_tells_only_of_it(rig: Rig) -> None:
    """ "What Smart Boiler gives out": the sensor is there where the cut-off is on too; with the
    limit off it has no X, Y or sum, and shut valves do not turn it on."""
    valve_room(rig, "living", 0)
    house = await open_house(rig, guard=False, cutoff=True)
    await house.run(2 * MINUTE)
    assert house.heats()
    assert house.held().state == "off"
    assert house.told("may_start") is True
    for key in ("reason", "start_above", "stop_below", "openings_sum", "openings_not_known"):
        assert house.told(key) is None, key
    assert not house.has("alarm_valves_not_known")
    rig.outdoor = 25.0
    await house.run(9 * 3600, step=300)  # the outdoor mean follows
    assert not house.heats()
    assert house.held().state == "on"
    assert house.told("reason") == "outdoor_cutoff"
    assert house.told("start_above") is None


@both_paths
@pytest.mark.parametrize(
    "stored",
    [
        {"guard": "yes"},
        {"start": "much"},
        {"start": float("nan")},
        {"start": 10},
        {"stop": 45},  # closer to X than 10
        {"start": 25, "stop": 50},  # swapped
        {"opening": -1},
        {"wait": 0},
        {"wait": True},
    ],
    ids=str,
)
async def test_a_stored_setting_that_cannot_be_used_switches_the_limit_off_and_says_so(
    rig: Rig, relay: FakeRelay, path: str, stored: dict[str, Any]
) -> None:
    """R9, negative: an unusable stored value switches the limit off, with a repair; control runs
    and the shut valve holds nothing."""
    valve_room(rig, "living", 0)
    house = await open_house(rig, path, relay, **stored)
    await house.run(5 * MINUTE)
    assert house.heats()
    assert house.control_state().state == "heating"
    assert not GUARD_WORDS & set(house.reasons())
    assert house.issue("valve_guard_invalid") is not None
    assert house.held().state == "off"
    assert house.events == []


# --- A room whose valve VT regulates, at a share of 0, with its valve open (L81, R27) -------------


def open_at_a_share_of_zero(rig: Rig, opening: Any = 60, share: float = 0.0) -> str:
    """The only room: an over_climate whose valve VT regulates, the valve reading ``opening`` %,
    VT's action "heating" and its device active, but the share VT applied ``share`` (0: VT 14 calls
    the boiler only with a share above 0; a minimum opening or a closed position keeps the valve
    open meanwhile). Returns the valve's entity."""
    valve = valve_room(rig, "living", opening, asks=False, kind="over_climate_valve")
    rig.zones.set(
        "living",
        "heat",
        hvac_action="heating",
        on_percent=share,
        valve_open_percent=round(share * 100),
        specific_states={"is_device_active": True},
    )
    return valve


@both_paths
async def test_a_regulated_room_at_a_share_of_zero_with_its_valve_open_gets_no_heat(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """L81: VT does not call for it and the plugin does not take its open valve and its "device
    active" for a call: nothing is lit in an hour, nobody is counted as calling, the reason is that
    nobody asks, the valve counts in the sum as it stands, and nothing holds or locks."""
    open_at_a_share_of_zero(rig)
    house = await open_house(rig, path, relay, settle=True)
    steps = await house.run(60 * MINUTE, step=60)
    assert not house.lit()
    assert all(not step.heats for step in steps)
    assert rig.state("sensor", "demand_count").state == "0"
    assert "no_demand" in house.reasons()
    assert not GUARD_WORDS & set(house.reasons())
    assert house.call_reason() == "no_demand"
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("openings_sum") == 60
    assert house.alarm().state == "off"
    assert house.issue(NOT_KNOWN) is None
    assert house.events == []


@both_paths
async def test_a_regulated_room_at_a_share_of_zero_whose_valve_is_lost_locks_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """L81, missing: its valve cannot be read, and the room asks for nothing: no lock, no alarm, no
    event and nothing lit; the valve counts 0 in the sum."""
    valve = open_at_a_share_of_zero(rig)
    house = await open_house(rig, path, relay, settle=True)
    rig.hass.states.async_set(valve, "unavailable")
    await house.run(20 * MINUTE, step=30)
    assert not house.lit()
    assert house.told("openings_sum") == 0
    assert house.told("openings_not_known") == 1
    assert house.alarm().state == "off"
    assert house.events == []
    assert NOT_KNOWN not in house.reasons()
    assert "no_demand" in house.reasons()


@both_paths
async def test_a_regulated_room_at_vts_closed_position_and_a_share_of_zero_adds_nothing(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """L81, B35: VT leaves the valve at its closed position, 20 %, at a share of 0: the room does
    not call, and the valve adds 0 to the sum; the reason of the call is the one of VT, "nobody
    calls"."""
    open_at_a_share_of_zero(rig, opening=20)
    rig.zones.configure("living", max_closing_degree=80)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(10 * MINUTE)
    assert not house.lit()
    assert house.told("openings_sum") == 0
    assert house.call_reason() == "no_demand"
    assert house.alarm().state == "off"
    assert house.events == []


@both_paths
@pytest.mark.parametrize("share", [0.01, 0.5, 1.0])
async def test_the_same_room_at_a_share_above_zero_calls_and_heats(
    rig: Rig, relay: FakeRelay, path: str, share: float
) -> None:
    """The contrast: any share above 0 is a call, and the open valve (60 %) lets the boiler
    start."""
    open_at_a_share_of_zero(rig, share=share)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(MINUTE)
    assert house.heats()
    assert rig.state("sensor", "demand_count").state == "1"
    assert house.call_reason() != "no_demand"
    assert house.told("openings_sum") == 60


@both_paths
async def test_a_room_that_drops_to_a_share_of_zero_ends_its_call_and_the_burn(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Mixed up: the room heats at a share of 0.5 and VT then applies 0 while its valve stays open
    (60 %): the call ends with it, and the boiler is sent "off" within the next steps."""
    open_at_a_share_of_zero(rig, share=0.5)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(MINUTE)
    assert house.heats()
    rig.zones.set(
        "living",
        "heat",
        hvac_action="heating",
        on_percent=0.0,
        valve_open_percent=0,
        specific_states={"is_device_active": True},
    )
    assert await house.off_within(5 * MINUTE) is not None
    sent = house.mark()
    await house.run(10 * MINUTE)
    assert not house.lit(sent)
    assert rig.state("sensor", "demand_count").state == "0"
