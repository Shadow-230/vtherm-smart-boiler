"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, S6 and "Interfaces"): a room too
small to heat alone in the journal, the history, the diagnostics download and the assistants' tools.

Written from the plan, not from the code. The journal tells its hold only after 30 minutes, dated
when it began, with no figures: a relay calls and stops with each VT cycle, and "together 0 %"
beside an open relay would puzzle. The diagnostics name no room; the assistants name one only where
the user exposed its thermostat, and always count.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.history import HoldKind
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .room_limits_support import FROST_KEPT
from .small_rooms_support import (
    SMALL_ROOMS,
    WAIT_REASON,
    climates,
    remove_room,
    small_house,
)
from .test_control import Rig, rig  # noqa: F401
from .test_llm import answer, expose, exposure, settings_of, tools
from .test_valve_guard_assistants import guard, never_says_vt_does_not_call, status, worked
from .test_valve_guard_diagnostics import STATE_KEYS, dumped, guard_of
from .test_valve_guard_history import history, kinds
from .test_valve_guard_history import now as clock
from .test_valve_guard_history_copy import (
    Recorder,
    again,
    recorded,  # noqa: F401
    registered,
    row,
    unload,
    values,
)
from .test_valve_guard_journal import END, START, all_entries, kinds_told, now, told
from .valve_guard_house import MINUTE, House, asking, quiet, relay_says, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

RELAY = "switch.fake_bath_relay_0"
HALF_HOUR = 30 * MINUTE


# --- the journal ----------------------------------------------------------------------------------


async def told_house(rig: Rig, **settings: Any) -> House:
    """The bathroom alone has waited for half an hour: told once."""
    house = await small_house(rig, **settings)
    await house.run(HALF_HOUR + 20)
    assert kinds_told(rig) == [START]
    return house


async def test_the_wait_is_told_after_thirty_minutes_dated_when_it_began(rig: Rig) -> None:
    began = now(rig)
    house = await small_house(rig)
    await house.run(HALF_HOUR - 20)
    assert told(rig) == []
    await house.run(40)
    [start] = told(rig)
    assert start["kind"] == START
    assert start["cause"] == "small_rooms"
    assert start["at"] == pytest.approx(began, abs=20.0)
    assert start.get("value") is None
    assert start.get("threshold") is None
    await house.run(2 * 60 * MINUTE, step=30)
    assert kinds_told(rig) == [START]


async def test_its_end_is_at_once_and_has_no_figures_either(rig: Rig) -> None:
    await told_house(rig)
    rig.zones.set_valve("living", 60)
    opened = now(rig)
    await rig.advance(10)
    start, end = told(rig)
    assert end["kind"] == END
    assert end["cause"] == "small_rooms"
    assert end["at"] == pytest.approx(opened, abs=20.0)
    assert end["duration"] == pytest.approx(end["at"] - start["at"], abs=1.0)
    assert end.get("value") is None
    assert end.get("threshold") is None


async def test_a_wait_under_thirty_minutes_leaves_no_entry(rig: Rig) -> None:
    house = await small_house(rig)
    await house.run(HALF_HOUR - 30)
    rig.zones.set_valve("living", 60)
    await house.run(5 * MINUTE)
    assert house.heats()
    assert told(rig) == []
    assert "took_over" in [entry["kind"] for entry in all_entries(rig)]


async def test_a_relay_that_calls_with_each_cycle_of_vt_tells_nothing(rig: Rig) -> None:
    """Two hours of a 10-minute cycle, on for three: VT switches the relay off and the room asks for
    nothing until the next: each wait is short, and the journal stays clear."""
    house = await small_house(rig)
    for _ in range(12):
        relay_says(rig, RELAY, "on")
        asking(rig, "bath")
        await house.run(3 * MINUTE, step=20)
        relay_says(rig, RELAY, "off")
        quiet(rig, "bath")
        await house.run(7 * MINUTE, step=20)
    assert told(rig) == []
    assert not house.lit()


async def test_vt_calling_through_the_relays_whole_cycle_is_told_once(rig: Rig) -> None:
    """VT by power calls in the relay's off part too, the room asking all along: one wait, told
    once, after 30 minutes, dated when it began, whichever part the relay is in."""
    began = now(rig)
    house = await small_house(rig)
    for cycle in range(12):
        for state, action, minutes in (("on", "heating", 3), ("off", "idle", 7)):
            relay_says(rig, RELAY, state)
            asking(rig, "bath", 0.3, hvac_action=action)
            await house.run(minutes * MINUTE, step=20)
        if cycle == 1:
            assert told(rig) == []
    [start] = told(rig)
    assert (start["kind"], start["cause"]) == (START, "small_rooms")
    assert start["at"] == pytest.approx(began, abs=30.0)
    assert not house.lit()


async def test_the_limits_other_cause_keeps_its_two_minutes(rig: Rig) -> None:
    """A marked valve at 40 % would not do alone with no mark either: told as today, with its
    figures, and after two minutes."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig)
    await house.run(140)
    [start] = told(rig)
    assert start["cause"] == "too_closed"
    assert start["threshold"] == pytest.approx(50.0)
    assert start["value"] == pytest.approx(40.0)  # the valve that is open, not the 0 that counts


# --- the history ----------------------------------------------------------------------------------


async def test_the_wait_is_a_hold_that_kept_wanted_heat_back_also_from_the_copy(
    rig: Rig, recorded: Recorder
) -> None:
    """The analyses take it as the limit's hold: its time counts, and a reload keeps it. The
    recorder reaches back past the copy, else the copy is not used."""
    recorded.set({Signal.FLAME: True})
    rig.freezer.tick(300)
    recorded.set({Signal.FLAME: False})
    house = await small_house(rig)
    await house.run(10 * MINUTE)
    assert kinds(rig)[-1] is HoldKind.SMALL
    at = clock()
    assert history(rig).held_back(at)
    assert history(rig).held_wanted_s(at - 300, at) == pytest.approx(300, abs=15)
    await unload(rig)
    await again(rig, copy=True)
    assert "small" in values(rig)
    assert history(rig).held_back(at - 60)
    assert history(rig).held_wanted_s(at - 300, at) == pytest.approx(300, abs=15)


async def test_the_live_kind_follows_what_holds(rig: Rig) -> None:
    """Held by the mark: "small"; by too few valves whatever the marks: "held"; by neither: none.
    With nobody asking, a hold nobody wanted heat in, mark or no mark."""
    valve_room(rig, "bath", 60)
    house = await small_house(rig)
    for opening, kind in ((60, HoldKind.SMALL), (40, HoldKind.HELD), (60, HoldKind.SMALL)):
        rig.zones.set_valve("bath", opening)
        await house.run(MINUTE)
        assert kinds(rig)[-1] is kind
    quiet(rig, "bath")
    rig.zones.set_helper("off")
    await house.run(MINUTE)
    assert kinds(rig)[-1] is HoldKind.IDLE
    asking(rig, "bath")
    rig.zones.set_helper("on")
    rig.zones.set_valve("living", 60)
    await house.run(MINUTE)
    assert kinds(rig)[-1] is HoldKind.NONE


async def test_a_recorded_wait_is_read_by_who_wanted_heat(rig: Rig, recorded: Recorder) -> None:
    """Rebuilt from the recorder: with VT's helper on, a small room's wait that kept wanted heat
    back; with it off, a hold nobody wanted heat in; the limit's other hold stays what it was."""
    entity = await registered(rig)
    helper, t0, hour = rig.zones.helper, clock(), 3600.0
    small, closed = {"reason": WAIT_REASON}, {"reason": "valves_too_closed"}
    row(recorded, entity, t0 - 8 * hour, "off")
    row(recorded, helper, t0 - 8 * hour, "off")
    row(recorded, entity, t0 - 7 * hour, "on", small)
    row(recorded, entity, t0 - 6 * hour, "off")
    row(recorded, helper, t0 - 5 * hour, "on")
    row(recorded, entity, t0 - 4 * hour, "on", small)
    row(recorded, entity, t0 - 3 * hour, "on", closed)
    row(recorded, entity, t0 - 2 * hour, "off")
    await again(rig, copy=False)
    found = history(rig)
    assert found.hold_at(t0 - 6.5 * hour) is HoldKind.IDLE
    assert found.hold_at(t0 - 3.5 * hour) is HoldKind.SMALL
    assert found.hold_at(t0 - 2.5 * hour) is HoldKind.HELD
    assert found.hold_at(t0 - 1.5 * hour) is HoldKind.NONE
    wanted = found.held_wanted_s(t0 - 8 * hour, t0 - hour)
    assert wanted == pytest.approx(2 * hour, abs=5)


# --- the diagnostics ------------------------------------------------------------------------------


def nothing_of_the_bathroom(result: dict[str, Any]) -> None:
    """Neither the room's entity, its name nor its relay, anywhere in the file."""
    text = json.dumps(result)
    for needle in ("fake_bath", "fake bath", "switch.fake"):
        assert needle not in text, needle


async def test_the_download_tells_the_marks_redacted(rig: Rig) -> None:
    house = await small_house(rig)
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    found = guard_of(result)
    assert "small_frost_alone" not in found["settings"]  # W67: the tick is gone
    assert list(found["settings"]["frost_kept"]) == []
    [marked] = found["settings"]["small_rooms"]
    assert marked.startswith("entity_")
    assert set(found["state"]) == STATE_KEYS
    assert found["state"]["status"] == "small_rooms"
    assert found["state"]["small_rooms"] == [marked]  # the same room under the same name
    assert found["state"]["sum"] == 0
    assert found["state"]["all_pct"] == 100
    assert found["state"]["limits_lifted_by"] == []
    assert found["state"]["near_freezing"] == []
    assert (found["held"], found["held_known"], found["may_start"]) == (WAIT_REASON, True, False)
    nothing_of_the_bathroom(result)


async def test_a_room_that_lifts_the_limits_is_told_redacted_and_no_mark_counts_then(
    rig: Rig,
) -> None:
    """The setting names the room, and so do the lists of those near freezing and of those that
    lift the limits, redacted the same; the marks that count are none. Warm again it is the other
    way round."""
    house = await small_house(rig)
    asking(rig, "bath", 1.0, current_temperature=5.0, temperature=20.0)
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    found = guard_of(result)
    [marked] = found["settings"]["small_rooms"]
    assert marked.startswith("entity_")
    assert found["state"]["near_freezing"] == [marked]
    assert found["state"]["limits_lifted_by"] == [marked]
    assert list(found["state"]["small_rooms"]) == []
    assert found["state"]["all_pct"] is None
    assert found["state"]["status"] == "free"
    nothing_of_the_bathroom(result)
    asking(rig, "bath", 1.0, current_temperature=9.0, temperature=20.0)
    await house.run(MINUTE)
    state = guard_of(await dumped(rig))["state"]
    assert (state["near_freezing"], state["limits_lifted_by"]) == ([], [])
    assert list(state["small_rooms"]) == [marked]


async def test_a_room_that_keeps_the_limits_is_near_freezing_and_lifts_nothing(rig: Rig) -> None:
    """All rooms are followed, those on the list too, so the download tells them."""
    house = await small_house(rig, **{FROST_KEPT: ["climate.fake_bath"]})
    asking(rig, "bath", 1.0, current_temperature=3.0, temperature=20.0)
    await house.run(5 * MINUTE)
    found = guard_of(await dumped(rig))
    [kept] = found["settings"]["frost_kept"]
    assert kept.startswith("entity_")
    assert found["state"]["near_freezing"] == [kept]
    assert found["state"]["limits_lifted_by"] == []
    assert len(found["state"]["small_rooms"]) == 1


async def test_the_diagnostics_keep_both_sums_where_too_few_valves_are_open(rig: Rig) -> None:
    """What counts and what would with no mark, each by its own name, whatever a user is shown."""
    valve_room(rig, "bath", 40)
    house = await small_house(rig)
    await house.run(5 * MINUTE)
    state = guard_of(await dumped(rig))["state"]
    assert (state["status"], state["sum"], state["all_pct"]) == ("held", 0, 40)


async def test_a_marked_room_that_is_gone_is_redacted_everywhere_it_stands(rig: Rig) -> None:
    """Negative (missing): no state and no registry entry any more; the stored options still name
    it, and the file does not."""
    house = await small_house(rig)
    await remove_room(rig, "bath")
    relay_says(rig, RELAY, None)
    await house.run(5 * MINUTE)
    nothing_of_the_bathroom(await dumped(rig))


@pytest.mark.parametrize(
    "garbage",
    ["climate.fake_bath", 7, math.nan, {"climate.fake_bath": True}, [None, 7, "climate.fake_bath"]],
    ids=repr,
)
async def test_a_stored_list_that_cannot_be_used_leaves_the_file_whole_and_redacted(
    rig: Rig, garbage: Any
) -> None:
    house = await small_house(rig, marked=garbage)
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    assert guard_of(result)["problem"] is None
    nothing_of_the_bathroom(result)


# --- the assistants' tools ------------------------------------------------------------------------


async def assisted(rig: Rig, *, show_bath: bool, **settings: Any) -> House:
    """The bathroom waiting, "Control state" exposed to the assistant, its thermostat or not."""
    house = await small_house(rig, **settings)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    if show_bath:
        expose(rig.hass, climates(rig, "bath")[0])
    await house.run(5 * MINUTE)
    return house


async def test_a_room_not_exposed_is_only_counted(rig: Rig) -> None:
    await assisted(rig, show_bath=False)
    found = await guard(rig)
    assert (found["small_rooms"], found["small_rooms_count"]) == ([], 1)
    for tool in ("boiler_status", "journal"):
        text = json.dumps(await answer(rig.hass, tool)).lower()
        assert "bath" not in text, tool


async def test_an_exposed_room_is_named_and_the_wait_told_in_words(rig: Rig) -> None:
    await assisted(rig, show_bath=True)
    found = await guard(rig)
    assert found["small_rooms_count"] == 1
    [name] = found["small_rooms"]
    assert "bath" in name
    assert (found["held"], found["reason"], found["may_start"]) == (True, WAIT_REASON, False)
    assert found["reason_text"] == "A room too small to heat alone waits for other rooms"
    assert found["problem"] is None
    assert found["heat_wanted"] is True
    assert (found["locked_rooms_count"], found["not_known_count"]) == (0, 0)
    assert (await worked(rig))["valve_guard_status"]["value"] == "small_rooms"
    never_says_vt_does_not_call(await status(rig))


async def test_near_freezing_the_status_counts_no_mark_and_names_who_lifts_the_limits(
    rig: Rig,
) -> None:
    """The status gives the rooms whose mark counts now, the settings tool the whole list."""
    house = await assisted(rig, show_bath=True)
    assert (await guard(rig))["small_rooms_count"] == 1
    assert (await guard(rig))["limits_lifted_by_count"] == 0
    asking(rig, "bath", 1.0, current_temperature=5.0, temperature=20.0)
    await house.run(5 * MINUTE)
    found = await guard(rig)
    assert (found["small_rooms"], found["small_rooms_count"]) == ([], 0)
    assert (found["held"], found["reason"]) == (False, None)
    assert found["limits_lifted_by_count"] == 1
    [lifted] = found["limits_lifted_by"]
    assert "bath" in lifted.lower()
    rows = settings_of(await answer(rig.hass, "settings"))
    assert "bath" in json.dumps(rows[f"control.{SMALL_ROOMS}"]["value"])


@pytest.mark.parametrize(
    ("bath", "reason", "shown"), [(40, "valves_too_closed", 40), (60, WAIT_REASON, 0)]
)
async def test_the_assistants_are_told_the_sum_the_sensor_shows(
    rig: Rig, bath: int, reason: str, shown: int
) -> None:
    """In the status and among the values worked out: the marked room's open valve where too few
    are open whatever the marks, the sum that counts where the mark alone holds."""
    valve_room(rig, "bath", bath)
    house = await assisted(rig, show_bath=True)
    assert (house.told("reason"), house.told("openings_sum")) == (reason, shown)
    found = await guard(rig)
    assert (found["reason"], found["openings_sum"]) == (reason, shown)
    assert (await worked(rig))["valve_guard_sum"]["value"] == shown


async def test_no_room_marked_is_told_as_an_empty_list(rig: Rig) -> None:
    await assisted(rig, show_bath=True, marked=())
    found = await guard(rig)
    assert (found["small_rooms"], found["small_rooms_count"]) == ([], 0)


async def test_with_the_limit_off_the_marks_are_null(rig: Rig) -> None:
    """Nothing of a hidden list is told as if it acted."""
    await assisted(rig, show_bath=True, guard=False)
    found = await guard(rig)
    assert found["on"] is False
    assert (found["small_rooms"], found["small_rooms_count"]) == (None, None)


async def test_the_settings_tool_gives_the_list_and_no_tick_any_more(rig: Rig) -> None:
    """The list names an exposed room. W67: the tick of W66 is gone, and nothing of it is told."""
    await assisted(rig, show_bath=True)
    rows = settings_of(await answer(rig.hass, "settings"))
    marked = rows[f"control.{SMALL_ROOMS}"]
    assert marked["name"] == "Rooms too small to heat alone"
    assert "bath" in json.dumps(marked["value"])
    assert marked["source"] == "yours"
    assert "control.valve_guard_small_frost" not in rows


async def test_the_settings_tool_names_no_room_that_is_not_exposed(rig: Rig) -> None:
    await assisted(rig, show_bath=False, **{FROST_KEPT: ["climate.fake_bath"]})
    found = await answer(rig.hass, "settings")
    assert "fake_bath" not in json.dumps(found)
    assert "fake bath" not in json.dumps(found)
    kept = settings_of(found)[f"control.{FROST_KEPT}"]
    assert kept["name"] == "Rooms that keep the limits near freezing"
    assert kept["source"] == "yours"


async def test_the_journal_tool_tells_the_cause_without_figures(rig: Rig) -> None:
    house = await assisted(rig, show_bath=False)
    await house.run(HALF_HOUR, step=20)
    found = await answer(rig.hass, "journal", hours=2)
    [start] = [entry for entry in found["entries"] if entry["kind"] == START]
    assert start["cause"] == "small_rooms"
    assert start.get("value") is None
    assert start.get("threshold") is None


async def test_the_tools_descriptions_name_the_new_reason_and_cause(rig: Rig) -> None:
    """An assistant must know what the code means before it reads one."""
    await assisted(rig, show_bath=False)
    found = tools(rig.hass)
    said = {name: (tool.description or "").lower() for name, tool in found.items()}
    [boiler] = [text for name, text in said.items() if name.endswith("boiler_status")]
    [journal] = [text for name, text in said.items() if name.endswith("journal")]
    for word in (WAIT_REASON, "small_rooms_count"):
        assert word in boiler
    assert "small_rooms" in journal
