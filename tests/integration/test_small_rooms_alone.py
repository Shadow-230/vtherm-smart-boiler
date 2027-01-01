"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, "Settled while building", 6): a room
marked as too small to heat alone, where the plugin tells which rooms can start the boiler alone by
VT's thresholds — the repair "can never start the boiler alone", and the answer in the evidence of
frequent starts.

Written from the plan, not from the code. That it does not start the boiler alone is what the mark
is for, so the repair is not told of it, and the table has a word of its own. Both only while the
limit holds heating: with "alarm only" the list is hidden and acts nowhere. Information only:
nothing here is written to VT or to the boiler.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.websocket_api import installation_view

from .small_rooms_support import SMALL_FROST, SMALL_ROOMS
from .test_control import Rig, rig, start  # noqa: F401  (the rig fixture comes with them)
from .test_llm import answer, expose, exposure
from .test_rooms_cannot_call import (
    PICKED,
    H,
    all_issues,
    check,
    floor_loop,
    ignored,
    issue,
    issue_id,
    small_room,
)
from .test_rooms_cannot_call import raised as loop_raised
from .test_starts import burns, judged
from .test_starts import raised as starts_raised
from .test_valve_guard_journal import GUARD

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FLOOR, LIVING = "climate.fake_floor", "climate.fake_living"
MARKED = {**PICKED, **GUARD, SMALL_ROOMS: [FLOOR]}


async def saved(rig: Rig, **control: Any) -> None:
    """The user's settings saved with these keys changed (``None``: gone); the entry runs anew and
    looks at the rooms."""
    entry = rig.entry
    assert entry is not None
    section = {**entry.options["control"], **control}
    section = {key: value for key, value in section.items() if value is not None}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": section})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    check(rig)


# --- the repair "can never start the boiler alone" ------------------------------------------------


async def test_it_is_not_told_of_a_marked_room_and_still_of_any_other(rig: Rig) -> None:
    """Two rooms that waited alike: the one marked has no repair, the other has its own."""
    floor_loop(rig)
    small_room(rig, "hall")
    await start(rig, **MARKED)
    await rig.advance(3.5 * H, step=300)
    assert list(all_issues(rig)) == [issue_id(rig, "hall")]
    check(rig)
    assert list(all_issues(rig)) == [issue_id(rig, "hall")]


async def test_it_is_not_told_either_while_the_mark_is_ignored_near_freezing(rig: Rig) -> None:
    """The user's list counts, not only the marks that count now: the repair would come and go with
    the room's temperature."""
    floor_loop(rig)
    rig.zones.set("floor", hvac_action="heating", on_percent=1.0, current_temperature=5.0)
    await start(rig, **MARKED, **{SMALL_FROST: True})
    await rig.advance(3.5 * H, step=300)
    assert all_issues(rig) == {}


@pytest.mark.parametrize("dismissed", [False, True])
@pytest.mark.parametrize(
    "off", [{SMALL_ROOMS: []}, {SMALL_ROOMS: None}, {"valve_guard": False}], ids=repr
)
async def test_one_that_stands_goes_with_the_mark_and_comes_back_without_it(
    rig: Rig, off: dict[str, Any], dismissed: bool
) -> None:
    """Marked: gone, ignored by the user or not. The mark taken off, or the hold: the room still
    waits, so it is told again, and shown."""
    await loop_raised(rig, **PICKED, **GUARD)
    if dismissed:
        ir.async_ignore_issue(rig.hass, ir_domain(rig), issue_id(rig), True)
    await saved(rig, **{SMALL_ROOMS: [FLOOR]})
    assert all_issues(rig) == {}
    await rig.advance(600, step=300)
    assert all_issues(rig) == {}
    await saved(rig, **off)
    found = issue(rig)
    assert found is not None
    assert not ignored(found)


def ir_domain(rig: Rig) -> str:
    assert rig.entry is not None
    return rig.entry.domain


@pytest.mark.parametrize(
    "control",
    [
        {**MARKED, "valve_guard": False},  # alarm only: the list is hidden
        {**MARKED, "valve_guard": "yes"},  # a limit that cannot be used holds nothing
        {**MARKED, "valve_guard_start": "high"},
        {**MARKED, SMALL_ROOMS: FLOOR},  # no list: no marks
        {**MARKED, SMALL_ROOMS: ["Climate.Fake_Floor", "Floor", 7]},  # nothing that names a room
        {**MARKED, SMALL_ROOMS: [LIVING]},  # another room's mark
        {**PICKED, SMALL_ROOMS: [FLOOR]},  # the limit never chosen
    ],
    ids=[
        "alarm_only",
        "switch_no_word",
        "start_no_number",
        "no_list",
        "no_entity_id",
        "another_room",
        "no_limit",
    ],
)
async def test_where_no_mark_of_the_room_acts_it_is_told_as_today(
    rig: Rig, control: dict[str, Any]
) -> None:
    await loop_raised(rig, **control)
    assert list(all_issues(rig)) == [issue_id(rig)]


# --- the rooms VT's thresholds tile lists ---------------------------------------------------------


async def listed(rig: Rig) -> dict[str, tuple[str, bool]]:
    """Each room's answer and whether it is told as marked: by the page's command, and the same by
    the diagnostics, in which no room's entity stands."""
    assert rig.entry is not None
    view = json.loads(json.dumps(installation_view(rig.hass, rig.entry.runtime_data)))
    zones = {
        zone["entity_id"]: (zone["answer"], zone["marked"]) for zone in view["zones_call"]["zones"]
    }
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    told = result["zones_call"]["zones"]
    assert not set(told) & set(zones)
    kept = [(zone["call"]["answer"], zone["marked"]) for zone in told.values()]
    assert sorted(kept) == sorted(zones.values())
    return zones


@pytest.mark.parametrize("marks", [[FLOOR], [LIVING], [LIVING, FLOOR], [], ["climate.gone"]])
async def test_each_room_tells_whether_it_is_marked_beside_vts_own_answer(
    rig: Rig, marks: list[str]
) -> None:
    """The floor loop can never call, the living room from a share: both answers stay VT's own, mark
    or no mark."""
    floor_loop(rig)
    await start(rig, **PICKED, **GUARD, **{SMALL_ROOMS: marks})
    assert await listed(rig) == {
        FLOOR: ("never", FLOOR in marks),
        LIVING: ("from", LIVING in marks),
    }


@pytest.mark.parametrize(
    "change", [{"valve_guard": False}, {"valve_guard_start": "high"}], ids=repr
)
async def test_no_room_is_told_as_marked_while_the_limit_holds_nothing(
    rig: Rig, change: dict[str, Any]
) -> None:
    floor_loop(rig)
    await start(rig, **{**MARKED, **change})
    assert {marked for _answer, marked in (await listed(rig)).values()} == {False}


async def test_a_mark_ignored_near_freezing_is_still_told_in_the_list(rig: Rig) -> None:
    """The tile goes by the user's list: a word that came and went with the cold would puzzle."""
    floor_loop(rig)
    rig.zones.set("floor", hvac_action="heating", on_percent=1.0, current_temperature=5.0)
    await start(rig, **MARKED)
    await rig.advance(120)
    assert (await listed(rig))[FLOOR] == ("never", True)


# --- the answer in the evidence of frequent starts ------------------------------------------------


async def frequent(rig: Rig, devices: str, power: str, **control: Any) -> dict[str, Any]:
    """The living room's fifteen short calls, with VT's thresholds as given: what its row in the
    evidence says."""
    rig.zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
        cycle_min=5,
    )
    rig.zones.set("living", hvac_action="idle", on_percent=0.0)
    rig.hass.states.async_set("number.vt_devices", devices)
    rig.hass.states.async_set("number.vt_power", power, {"unit_of_measurement": "W"})
    await start(rig, **PICKED, **control)
    await rig.advance(600, step=30)
    await burns(rig, 15, calls=True)
    await judged(rig)
    why = starts_raised(rig).why
    assert why is not None
    [room] = [row for row in why.rows if row.key == LIVING]
    return {fact.key: fact.value for fact in room.facts}


@pytest.mark.parametrize(
    ("devices", "power", "plain", "share"),
    [
        ("1", "800", "yes", None),
        ("2", "750", "from", 50.0),
        ("2", "1600", "never", None),
    ],
)
@pytest.mark.parametrize("marked", [True, False])
async def test_a_marked_room_has_a_word_of_its_own_in_place_of_the_thresholds(
    rig: Rig, devices: str, power: str, plain: str, share: float | None, marked: bool
) -> None:
    """Only with others, and no share from which it would call; its other figures stay. Unmarked,
    the thresholds' answer, as today."""
    marks = {SMALL_ROOMS: [LIVING]} if marked else {}
    cells = await frequent(rig, devices, power, **GUARD, **marks)
    if marked:
        assert (cells["answer"], cells["from"]) == ("marked", None)
    else:
        assert cells["answer"] == plain
        assert cells["from"] == (None if share is None else pytest.approx(share))
    assert cells["calls"] == cells["alone"] >= 13
    assert cells["cycle"] == 300.0


@pytest.mark.parametrize(
    "control",
    [
        {**GUARD, SMALL_ROOMS: [LIVING], "valve_guard": False},
        {**GUARD, SMALL_ROOMS: [LIVING], "valve_guard_start": "high"},
        {**GUARD, SMALL_ROOMS: LIVING},
    ],
    ids=["alarm_only", "start_no_number", "no_list"],
)
async def test_where_the_mark_does_not_act_the_thresholds_answer_stays(
    rig: Rig, control: dict[str, Any]
) -> None:
    assert (await frequent(rig, "1", "800", **control))["answer"] == "yes"


@pytest.mark.parametrize("demand", [True, False])
async def test_an_answer_not_known_stays_not_known(rig: Rig, demand: bool) -> None:
    """With Zone Boiler Demand set up, or with thresholds that cannot be read, nobody knows whether
    the room could: the mark makes no answer of that."""
    if demand:
        MockConfigEntry(domain="vtherm_zone_boiler_demand").add_to_hass(rig.hass)
    limits = ("1", "800") if demand else ("unavailable", "unavailable")
    cells = await frequent(rig, *limits, **GUARD, **{SMALL_ROOMS: [LIVING]})
    assert (cells["answer"], cells["from"]) == ("unknown", None)


async def test_the_assistants_read_the_same_word(rig: Rig) -> None:
    """The evidence they are given has the page's words; the room only where it is exposed."""
    await frequent(rig, "1", "800", **GUARD, **{SMALL_ROOMS: [LIVING]})
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert "only with others" not in json.dumps(await answer(rig.hass, "journal", hours=3))
    expose(rig.hass, LIVING)
    found = json.dumps(await answer(rig.hass, "journal", hours=3))
    assert "only with others (your mark)" in found
    assert "why.answer" not in found
