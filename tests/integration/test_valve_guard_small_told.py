"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``): a room too small to heat alone, in
Home Assistant at control's level — what is written to the boiler, what VT hears, and what the owner
is told, through a restart, a rename and a removal.

Written from the plan, not from the code. The house: a living room on a valve in percent, and a
bathroom on one relay, which the user marked. The start sum is 50, the stop sum 25, the wait 2
minutes. The marked relay counts only as much as the other rooms are open, so they need 25 % to
start with it. VT's side is the stand-in that asks the plugin and obeys it.
"""

# The control tests' ``rig`` and ``relay`` fixtures, and the decider tests' ``fresh_api``, are
# imported by name: each test's parameter of that name is the fixture pytest injects.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

from .small_rooms_support import (
    FROST,
    FROST_OVER,
    LONG_SMALL,
    SMALL_FROST,
    SMALL_ROOMS,
    WAIT_REASON,
    climates,
    remove_room,
    rename_room,
    small_house,
    small_stored,
)
from .test_boiler_decider import fresh_api  # noqa: F401
from .test_control import (  # the fixtures come with them
    FakeRelay,
    Rig,
    not_started,
    relay,  # noqa: F401
    rig,  # noqa: F401
)
from .test_valve_guard_diagnostics import dumped, guard_of
from .test_valve_guard_told import burn_left
from .valve_guard_house import (
    LOCK_ISSUE,
    LONG_ISSUE,
    MINUTE,
    PATHS,
    SETTLED_S,
    TOO_CLOSED,
    House,
    asking,
    lose,
    obeying_vt,
    quiet,
    relay_room,
    relay_says,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
HOUR = 60 * MINUTE
RELAY = "switch.fake_bath_relay_0"


def short(rig: Rig, room: str, degrees: float = 3.0) -> None:
    """The room asks and is this much below its set temperature."""
    asking(rig, room, current_temperature=21.0 - degrees, temperature=21.0)


def long_told(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The plugin's own lines that the limit has kept heating off for long."""
    return [
        record.getMessage()
        for record in caplog.records
        if "vtherm_smart_boiler" in record.name
        and "limit of open valves has kept heating off" in record.getMessage()
    ]


def held_for_it(house: House) -> None:
    """Held for the marked room alone: the boiler off, and every sensor gives the one code."""
    assert not house.heats()
    assert house.reasons().count(WAIT_REASON) == 1
    assert house.call_reason() == WAIT_REASON
    assert house.no_heat() == ("on", WAIT_REASON)
    assert house.held().state == "on"
    assert house.told("reason") == WAIT_REASON
    assert house.told("may_start") is False


# --- a marked relay calls alone -------------------------------------------------------------------


@both_paths
async def test_a_marked_relay_alone_lights_nothing_and_vt_hears_no(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Its relay open alone: for an hour nothing is written that heats, VT hears "no" and turns its
    helper off, and every sensor gives the one reason, without a swing."""
    vt = obeying_vt(rig)
    house = await small_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(30)
    steps = await house.run(HOUR, step=20)
    assert not house.lit()
    assert {(s.heats, WAIT_REASON in s.reasons, s.call, s.no_heat, s.held) for s in steps} == {
        (False, True, WAIT_REASON, "on", "on")
    }
    held_for_it(house)
    assert house.told("openings_sum") == 0  # the sum that counts, not the relay's 100
    helper = rig.hass.states.get(rig.zones.helper)
    assert helper is not None
    assert helper.state == "off"
    assert vt.answers[-1] is False
    assert house.events == []  # no lock
    assert house.issue(LOCK_ISSUE) is None
    house.only_own_calls()


@both_paths
async def test_vt_calling_through_the_relays_whole_cycle_gives_one_reason_all_the_time(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """VT by power goes on calling in the relay's off part, as the room still asks (its share above
    0, its action idle then, as VT shows it). Six cycles of 10 minutes, on for three: nothing is
    lit, and the sensors give the one reason in both parts, never the valves' own."""
    vt = obeying_vt(rig)
    house = await small_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(30)
    for _ in range(6):
        for state, action, minutes in (("on", "heating", 3), ("off", "idle", 7)):
            relay_says(rig, RELAY, state)
            asking(rig, "bath", 0.3, hvac_action=action)
            steps = await house.run(minutes * MINUTE)
            found = {(s.heats, WAIT_REASON in s.reasons, s.call, s.no_heat) for s in steps}
            assert found == {(False, True, WAIT_REASON, "on")}, state
            assert not any(TOO_CLOSED in s.reasons for s in steps), state
            held_for_it(house)
            assert vt.answers[-1] is False
    assert not house.lit()
    assert house.events == []  # no lock
    house.only_own_calls()


@both_paths
async def test_another_room_opens_to_half_the_start_and_heating_starts(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """24 % is not enough, 25 % is: 25 and the marked relay counted as 25. The other room shuts in
    the burn: off after the wait, and VT hears "no" again."""
    vt = obeying_vt(rig)
    house = await small_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(5 * MINUTE)
    rig.zones.set_valve("living", 24)
    await house.run(5 * MINUTE)
    assert not house.lit()
    assert house.told("openings_sum") == 48
    held_for_it(house)
    rig.zones.set_valve("living", 25)
    waited = await house.heats_within(MINUTE)
    assert waited is not None
    await house.run(30)
    assert vt.answers[-1] is not False
    assert house.held().state == "off"
    assert house.no_heat()[0] == "off"
    assert WAIT_REASON not in house.reasons()
    assert house.told("openings_sum") == 50
    assert all(step.heats for step in await house.run(20 * MINUTE))
    rig.zones.set_valve("living", 0)
    steps = await house.run(100)
    assert all(step.heats for step in steps)  # the wait of 2 minutes
    off = await house.off_within(MINUTE)
    assert off is not None
    sent = house.mark()
    await house.run(10 * MINUTE)
    assert not house.lit(sent)
    held_for_it(house)
    assert vt.answers[-1] is False


@both_paths
async def test_the_same_house_with_no_room_marked_heats_as_today(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """No mark: the relay counts as 100 and starts the boiler once it has opened."""
    house = await small_house(rig, path, relay, marked=())
    await house.run(5 * MINUTE)
    assert house.heats()
    assert house.told("openings_sum") == 100
    assert house.held().state == "off"


@both_paths
async def test_an_unmarked_room_whose_valve_is_lost_while_it_asks_frees_the_bathroom(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """S3: the living room asks and its valve cannot be read: no mark counts, the bathroom's relay
    lets the boiler heat, as today, and no lock comes of it. Once it asks no more, it waits."""
    house = await small_house(rig, path, relay, settle=True)
    assert not house.heats()
    lose(rig, "living")
    asking(rig, "living")
    await house.run(MINUTE)
    assert house.heats()
    await house.run(10 * MINUTE)
    assert house.heats()
    assert house.events == []
    quiet(rig, "living")
    await house.run(4 * MINUTE)
    assert not house.heats()


async def test_a_marked_valve_too_closed_by_itself_gives_the_old_reason(rig: Rig) -> None:
    """A marked valve at 40 % would not reach 50 with no mark either: it is the valves, not the
    mark, that keep heating back."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig)
    await house.run(5 * MINUTE)
    assert not house.heats()
    assert house.told("reason") == TOO_CLOSED
    assert WAIT_REASON not in house.reasons()


async def test_where_vts_own_threshold_is_not_reached_vts_reason_is_told(rig: Rig) -> None:
    """The code is named only while it keeps a call back: below VT's threshold VT calls for
    nothing, mark or no mark."""
    vt = obeying_vt(rig)
    house = await small_house(rig)
    house.before_step = vt.tick
    vt.set_threshold(False)
    await house.run(5 * MINUTE)
    assert WAIT_REASON not in house.reasons()
    assert house.call_reason() == "below_threshold"
    assert house.held().state == "on"
    vt.set_threshold(True)
    await house.run(20)
    held_for_it(house)
    assert not house.lit()


# --- near freezing --------------------------------------------------------------------------------


@both_paths
async def test_below_seven_degrees_the_bathroom_heats_alone_until_nine(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Warm at first: a room first read between 7 and 9 °C counts as near freezing (S4)."""
    vt = obeying_vt(rig)
    house = await small_house(rig, path, relay)
    house.before_step = vt.tick
    await house.run(MINUTE)
    asking(rig, "bath", 1.0, current_temperature=FROST, temperature=20.0)
    await house.run(5 * MINUTE)
    assert not house.lit()
    asking(rig, "bath", 1.0, current_temperature=FROST - 0.1, temperature=20.0)
    assert await house.heats_within(MINUTE) is not None
    await house.run(30)
    assert house.held().state == "off"
    assert vt.answers[-1] is not False
    asking(rig, "bath", 1.0, current_temperature=FROST_OVER - 0.1, temperature=20.0)
    assert all(step.heats for step in await house.run(10 * MINUTE))
    asking(rig, "bath", 1.0, current_temperature=FROST_OVER, temperature=20.0)
    assert await house.off_within(3 * MINUTE) is not None
    sent = house.mark()
    asking(rig, "bath", 1.0, current_temperature=FROST + 0.5, temperature=20.0)
    await house.run(10 * MINUTE)
    assert not house.lit(sent)  # not below 7 again: the mark counts
    held_for_it(house)


@both_paths
async def test_with_the_tick_off_it_waits_however_cold(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    house = await small_house(rig, path, relay, **{SMALL_FROST: False})
    asking(rig, "bath", 1.0, current_temperature=3.0, temperature=20.0)
    await house.run(70 * MINUTE, step=20)
    assert not house.lit()
    held_for_it(house)


async def test_near_freezing_vt_must_still_call(rig: Rig) -> None:
    """At 4 °C with VT's threshold not reached nothing heats, and the reason is VT's own."""
    vt = obeying_vt(rig)
    house = await small_house(rig)
    house.before_step = vt.tick
    vt.set_threshold(False)
    asking(rig, "bath", 1.0, current_temperature=4.0, temperature=20.0)
    await house.run(10 * MINUTE)
    assert not house.lit()
    assert house.call_reason() == "below_threshold"
    vt.set_threshold(True)
    assert await house.heats_within(MINUTE) is not None


# --- the long hold's repair -----------------------------------------------------------------------


async def test_with_the_other_rooms_off_the_repair_names_the_bathroom_after_twelve_hours(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """As in summer: the living room off, its valve shut: the bathroom waits with no end. A wait of
    hours is what its mark means; after twelve a warning says why and what to do. Heat ends it."""
    house = await small_house(rig)
    rig.zones.set("living", "off", hvac_action="off", on_percent=0.0, valve_open_percent=0)
    short(rig, "bath")
    await house.run(12 * HOUR - 2 * MINUTE, step=120)
    assert house.issue(LONG_ISSUE) is None
    assert long_told(caplog) == []
    await house.run(4 * MINUTE)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert told.translation_key == LONG_SMALL
    assert (told.severity, told.is_fixable) == (ir.IssueSeverity.WARNING, False)
    shown = told.translation_placeholders or {}
    assert set(shown) == {"rooms", "limit", "short", "small", "small_wait"}
    assert "bath" in shown["rooms"]
    assert shown["small"] == shown["rooms"]
    assert shown["limit"] == "50"
    assert shown["small_wait"] == "12 h"
    [line] = long_told(caplog)
    assert "for an hour" not in line  # it was twelve
    await house.run(HOUR, step=120)
    assert not house.lit()
    assert house.issue(LONG_ISSUE) is not None
    rig.zones.set_valve("living", 60)
    await house.run(30)
    assert house.heats()
    assert house.issue(LONG_ISSUE) is None


async def test_the_repair_names_each_room_and_among_them_the_small_one(rig: Rig) -> None:
    """Both rooms wait: after an hour the living room alone is named, in today's words, though the
    bathroom's mark is what holds; after twelve both are, and only the marked one as too small."""
    house = await small_house(rig, opening=10)
    short(rig, "living")
    short(rig, "bath")
    await house.run(59 * MINUTE, step=20)
    assert house.issue(LONG_ISSUE) is None
    await house.run(3 * MINUTE)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert house.told("reason") == WAIT_REASON
    assert told.translation_key == LONG_ISSUE
    shown = told.translation_placeholders or {}
    assert set(shown) == {"rooms", "limit", "short"}
    assert "living" in shown["rooms"]
    assert "bath" not in shown["rooms"]
    await house.run(11 * HOUR, step=120)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert told.translation_key == LONG_SMALL
    shown = told.translation_placeholders or {}
    assert "living" in shown["rooms"]
    assert "bath" in shown["rooms"]
    assert "bath" in shown["small"]
    assert "living" not in shown["small"]


async def test_the_repair_of_an_unmarked_room_keeps_todays_words(rig: Rig) -> None:
    """A mark elsewhere in the house changes nothing for it, its placeholders either."""
    relay_room(rig, "bath", "off", asks=False)
    house = await small_house(rig, opening=40)
    short(rig, "living")
    await house.run(62 * MINUTE, step=20)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert told.translation_key == LONG_ISSUE
    shown = told.translation_placeholders or {}
    assert set(shown) == {"rooms", "limit", "short"}
    assert "bath" not in shown["rooms"]


async def test_the_repairs_words_follow_the_hold_while_it_stands(rig: Rig) -> None:
    """The bathroom on a valve. At 60 % it is its mark that holds: the small room's words; at 40 %
    it would not do with no mark either: today's; at 60 % again the small room's. One repair all
    along, never gone in between."""
    valve_room(rig, "bath", 60)
    house = await small_house(rig)
    short(rig, "bath")
    await house.run(12 * HOUR + 4 * MINUTE, step=120)

    def key() -> str | None:
        told = house.issue(LONG_ISSUE)
        assert told is not None
        small = {"small", "small_wait"} & set(told.translation_placeholders or {})
        assert len(small) == (2 if told.translation_key == LONG_SMALL else 0)
        return told.translation_key

    for opening, reason, words in (
        (60, WAIT_REASON, LONG_SMALL),
        (40, TOO_CLOSED, LONG_ISSUE),
        (60, WAIT_REASON, LONG_SMALL),
    ):
        rig.zones.set_valve("bath", opening)
        for _ in range(6):
            await house.run(10)
            key()  # there all the time
        assert house.told("reason") == reason
        assert key() == words
    assert not house.lit()


async def test_a_marked_room_is_told_after_an_hour_once_its_mark_counts_no_more(rig: Rig) -> None:
    """Its valve at 40 %, held either way: two hours are no warning while the mark counts; below
    7 °C it does not, so the room has waited longer than any other may: told at once, in today's
    words."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig)
    short(rig, "bath")
    await house.run(2 * HOUR, step=30)
    assert house.issue(LONG_ISSUE) is None
    asking(rig, "bath", current_temperature=5.0, temperature=21.0)
    await house.run(MINUTE)
    told = house.issue(LONG_ISSUE)
    assert told is not None
    assert told.translation_key == LONG_ISSUE
    assert "bath" in (told.translation_placeholders or {})["rooms"]
    assert not house.lit()


async def test_a_mark_that_counts_not_for_a_moment_keeps_its_twelve_hours(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """The bathroom on a valve at 40 % has waited five hours; the living room's valve cannot be read
    for half a minute while it asks, so no mark counts then. The list says whose twelve hours they
    are: no repair flashes up, and the log has no warning."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig)
    short(rig, "bath")
    await house.run(5 * HOUR, step=120)
    asking(rig, "living")
    lose(rig, "living")
    for _ in range(3):
        await house.run(10)
        assert list(guard_of(await dumped(rig))["state"]["small_rooms"]) == []  # it is that moment
        assert house.issue(LONG_ISSUE) is None
    rig.zones.set_valve("living", 0)
    quiet(rig, "living")
    await house.run(10 * MINUTE)
    assert len(guard_of(await dumped(rig))["state"]["small_rooms"]) == 1
    assert house.issue(LONG_ISSUE) is None
    assert long_told(caplog) == []
    assert not house.lit()


@pytest.mark.parametrize("tick", [True, False])
async def test_a_marked_room_near_freezing_is_told_after_one_hour_as_any_other(
    rig: Rig, tick: bool
) -> None:
    """Cold all along, its valve at 40 %: with the tick on its mark is ignored, so it is named after
    the hour, in today's words; with the tick off the mark holds, and two hours are no warning."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig, **{SMALL_FROST: tick})
    asking(rig, "bath", current_temperature=5.0, temperature=21.0)
    await house.run(58 * MINUTE, step=20)
    assert house.issue(LONG_ISSUE) is None
    await house.run(4 * MINUTE)
    told = house.issue(LONG_ISSUE)
    if tick:
        assert told is not None
        assert told.translation_key == LONG_ISSUE
        assert "bath" in (told.translation_placeholders or {})["rooms"]
    else:
        assert told is None
        await house.run(HOUR, step=120)
        assert house.issue(LONG_ISSUE) is None
    assert not house.lit()


# --- the sum a user is shown ----------------------------------------------------------------------


@both_paths
async def test_a_lock_shows_the_sum_with_no_mark(rig: Rig, relay: FakeRelay, path: str) -> None:
    """A second marked room asks and its valve cannot be read: a lock, the marks counting still. The
    bathroom's valve at 30 % is in the sum the sensor, the repair and the event give, though none
    of it counts; and nothing is lit."""
    valve_room(rig, "bath", 30)
    valve_room(rig, "wc", "unavailable")
    house = await small_house(rig, path, relay, marked=("bath", "wc"), settle=True)
    await house.run(3 * MINUTE)
    state = guard_of(await dumped(rig))["state"]
    assert (state["status"], state["sum"], state["all_pct"]) == ("locked", 0, 30)
    assert len(state["small_rooms"]) == 2
    assert house.told("reason") == "valves_not_known"
    assert house.told("openings_sum") == 30
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    assert (found.translation_placeholders or {})["sum"] == "30"
    [begun] = [event for event in house.events if event["type"] == "start"]
    assert begun["sum"] == 30
    assert not house.lit()


@both_paths
@pytest.mark.parametrize(
    ("living", "bath", "reason", "shown"),
    [
        (0, 40, TOO_CLOSED, 40),  # 0 beside an open valve would puzzle
        (20, 20, TOO_CLOSED, 40),
        (10, 30, TOO_CLOSED, 40),  # 10 and a cap of 10 count
        (0, 60, WAIT_REASON, 0),  # the mark alone holds: what counts
        (10, 60, WAIT_REASON, 20),
        (24, 100, WAIT_REASON, 48),
    ],
)
async def test_the_sum_shown_is_the_one_that_explains_the_hold(
    rig: Rig, relay: FakeRelay, path: str, living: int, bath: int, reason: str, shown: int
) -> None:
    """Too few valves open whatever the marks: the marked room's valve is in it in full. Held by
    the marks alone: the sum that counts. Nothing is lit either way, whatever is shown."""
    valve_room(rig, "bath", bath)
    house = await small_house(rig, path, relay, opening=living)
    await house.run(5 * MINUTE)
    assert house.told("reason") == reason
    assert house.told("openings_sum") == shown
    assert house.told("may_start") is False
    assert not house.lit()


async def test_a_shown_sum_never_starts_the_boiler(rig: Rig) -> None:
    """15 beside a marked 34: 49 is shown, 30 counts. The living room at 26 is the start (52)."""
    valve_room(rig, "bath", 34)
    house = await small_house(rig, opening=15)
    await house.run(5 * MINUTE)
    assert house.told("openings_sum") == 49
    assert not house.lit()
    rig.zones.set_valve("living", 26)
    assert await house.heats_within(MINUTE) is not None
    assert house.told("openings_sum") == 52


# --- a restart ------------------------------------------------------------------------------------


async def restarted(
    rig: Rig, path: str, relay: FakeRelay, storage: dict[str, Any], *, heating: bool
) -> House:
    """Home Assistant starting, VT's thermostats not started, control resuming its last command,
    the bathroom marked."""
    valve_room(rig, "living", 0, asks=False)
    relay_room(rig, "bath", "on")
    rig.hass.set_state(CoreState.starting)
    not_started(rig, "living")
    not_started(rig, "bath")
    if path == "relay":
        relay.on = heating
        relay.publish()

    def whole(entry_options: dict[str, Any]) -> None:
        # As the migrations leave a section: the restart compares the stored one with it.
        entry_options["control"] = section_as_migrated(entry_options["control"])

    return await small_house(
        rig, path, relay, on=False, stored=burn_left(storage, heating=heating), change=whole
    )


@both_paths
async def test_a_restart_in_the_middle_of_the_hold_lights_nothing(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """The mark is known from the first step, before VT has started a room: the start counts the
    living room as there."""
    house = await restarted(rig, path, relay, hass_storage, heating=False)
    await house.run(MINUTE)
    assert not house.heats()
    rig.hass.set_state(CoreState.running)
    quiet(rig, "living")
    asking(rig, "bath")
    await house.run(30 * MINUTE, step=20)
    assert not house.lit()
    held_for_it(house)


@both_paths
async def test_a_burn_kept_through_a_restart_ends_after_the_wait_for_the_bathroom_alone(
    rig: Rig, relay: FakeRelay, path: str, hass_storage: dict[str, Any]
) -> None:
    """Heating for both as Home Assistant went down; back again only the bathroom is open: the burn
    goes on for the wait, is ended, and no start follows."""
    house = await restarted(rig, path, relay, hass_storage, heating=True)
    await house.run(30)
    rig.hass.set_state(CoreState.running)
    quiet(rig, "living")
    asking(rig, "bath")
    assert await house.off_within(SETTLED_S) is not None
    sent = house.mark()
    await house.run(30 * MINUTE, step=20)
    assert not house.lit(sent)
    held_for_it(house)


# --- renamed, removed -----------------------------------------------------------------------------


def removal(rig: Rig, entity: str) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"entity_removed_{rig.entry.entry_id}_{entity}"
    )


@both_paths
async def test_a_marked_room_renamed_keeps_its_mark(rig: Rig, relay: FakeRelay, path: str) -> None:
    """The list follows the new entity ID; the room is still held, nothing is lit on the way, and no
    repair says it is gone."""
    valve_room(rig, "wc", 0, asks=False)
    house = await small_house(rig, path, relay, marked=("bath", "wc"), settle=True)
    old, wc = climates(rig, "bath", "wc")
    await rename_room(rig, "bath", "climate.small_bathroom")
    asking(rig, "bath")
    assert sorted(small_stored(rig)[SMALL_ROOMS]) == sorted(["climate.small_bathroom", wc])
    assert removal(rig, old) is None
    await house.run(20 * MINUTE, step=20)
    assert not house.lit(handed_back=True)
    held_for_it(house)


async def test_another_room_renamed_leaves_the_list_as_it_is(rig: Rig) -> None:
    house = await small_house(rig, settle=True)
    before = small_stored(rig)
    await rename_room(rig, "living", "climate.lounge")
    await house.run(5 * MINUTE)
    assert small_stored(rig) == before
    assert not house.lit(handed_back=True)


@both_paths
async def test_a_marked_room_removed_is_told_and_the_others_heat(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Its mark does nothing any more: the repair of a removed entity names the list, and the living
    room heats as on any day."""
    house = await small_house(rig, path, relay, settle=True)
    bath = await remove_room(rig, "bath")
    relay_says(rig, RELAY, None)
    found = removal(rig, bath)
    assert found is not None
    assert found.translation_key == "entity_removed"
    shown = found.translation_placeholders or {}
    assert shown["entity"] == bath
    assert SMALL_ROOMS in shown["field"]
    await house.run(5 * MINUTE)
    assert not house.heats()
    rig.zones.set_valve("living", 60)
    asking(rig, "living")
    await house.run(MINUTE)
    assert house.heats()
    rig.zones.set_valve("living", 10)
    assert await house.off_within(5 * MINUTE) is not None
    await house.run(2 * MINUTE)
    assert house.told("reason") == TOO_CLOSED  # held by the limit itself


async def test_while_the_hold_is_off_the_hidden_list_names_nothing(rig: Rig) -> None:
    """A list hidden with "alarm only" is no part of what runs: a rename is not followed into it, a
    removal raises no repair, and the bathroom heats as on any day."""
    valve_room(rig, "wc", 0, asks=False)
    house = await small_house(rig, marked=("bath", "wc"), guard=False, settle=True)
    assert house.heats()
    before = small_stored(rig)
    bath = climates(rig, "bath")[0]
    await rename_room(rig, "bath", "climate.small_bathroom")
    asking(rig, "bath")
    wc = await remove_room(rig, "wc")
    await house.run(5 * MINUTE)
    assert small_stored(rig) == before
    assert before[SMALL_ROOMS] == [bath, wc]
    for entity in (bath, wc, "climate.small_bathroom"):
        assert removal(rig, entity) is None
    assert house.heats()


@both_paths
async def test_the_only_other_room_removed_leaves_the_bathroom_its_heat(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """S3: no room is left to wait for, so the mark does not count: a house must not stay cold for
    a list nobody put right."""
    house = await small_house(rig, path, relay, settle=True)
    assert not house.lit()
    await remove_room(rig, "living")
    asking(rig, "bath")
    assert await house.heats_within(SETTLED_S) is not None
    await house.run(10 * MINUTE)
    assert house.heats()
    assert house.held().state == "off"
    assert small_stored(rig) == {SMALL_ROOMS: climates(rig, "bath")}  # the user's list is his
