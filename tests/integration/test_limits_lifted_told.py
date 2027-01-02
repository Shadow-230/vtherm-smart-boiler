"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "Interfaces", "Told"): what
the owner is told while the limits are lifted near freezing — the attribute ``limits_lifted_by`` of
the sensor "Heating held" in each state, the diagnostics, the journal and the reasons.

Written from the plan, not from the code. The house: a cold bathroom on a valve that lets a little
water through asks for heat beside a living room whose valve is shut and asks for nothing, so the
openings together are 10 % where a start needs 50. VT calls. A room counts as near freezing below
7 °C until it is 9 °C, on a real reading only. The attribute holds climate entity IDs: empty where
none, ``None`` where the sensor knows nothing. No new reason code and no new journal entry.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import control as control_module

from .assistants_audit_support import BATH, lifted_house
from .assistants_audit_support import guard_of as tool_guard
from .room_limits_support import FROST_KEPT
from .test_control import Rig, rig, start  # noqa: F401
from .test_valve_guard_diagnostics import dumped, guard_of
from .test_valve_guard_journal import break_control, kinds_told
from .valve_guard_house import MINUTE, House, asking, quiet, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ATTRIBUTE = "limits_lifted_by"


def cold(rig: Rig, degrees: float, **more: Any) -> None:
    asking(rig, "bath", 1.0, current_temperature=degrees, temperature=20.0, **more)


async def lifted_by(house: House, seconds: float = 2 * MINUTE) -> Any:
    await house.run(seconds)
    return house.told(ATTRIBUTE)


# --- the sensor's attribute, in each state -------------------------------------------------------


async def test_a_cold_room_that_asks_lifts_the_limits_and_the_boiler_heats(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    assert await lifted_by(house) == [BATH]
    assert await house.heats_within(10 * MINUTE) is not None
    assert house.held().state == "off"  # nothing held back
    assert house.told("reason") is None
    assert house.told("may_start") is True
    assert kinds_told(rig) == []  # no entry of the journal: no new kind, no held hold


async def test_the_same_house_warm_holds_heating_back_and_names_nobody(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False, cold=12.0)
    assert await lifted_by(house, 10 * MINUTE) == []
    assert not house.heats()
    assert house.held().state == "on"
    assert house.told("reason") == "valves_too_closed"


@pytest.mark.parametrize(
    ("reading", "lifts"),
    [(-29.9, True), (0.0, True), (6.9, True), (7.0, False), (7.1, False), (12.0, False)],
)
async def test_the_limits_are_lifted_below_seven_degrees_and_not_at_seven(
    rig: Rig, reading: float, lifts: bool
) -> None:
    """Equal is equal: 7.0 °C is not below."""
    house = await lifted_house(rig, show_bath=False, cold=reading)
    assert await lifted_by(house) == ([BATH] if lifts else [])


async def test_a_room_stays_near_freezing_up_to_nine_degrees_and_no_further(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    assert await lifted_by(house) == [BATH]
    for degrees, lifts in ((7.5, True), (8.9, True), (9.0, False), (8.0, False)):
        cold(rig, degrees)
        assert await lifted_by(house, MINUTE) == ([BATH] if lifts else []), degrees


@pytest.mark.parametrize("reading", [None, "unavailable", "unknown", math.nan, 99.0, -99.0])
async def test_a_reading_that_is_none_or_out_of_range_lifts_nothing_at_once(
    rig: Rig, reading: Any
) -> None:
    """No reading is no frost: the limits hold as they would for a warm room."""
    house = await lifted_house(rig, show_bath=False, cold=12.0)
    cold(rig, reading)
    assert await lifted_by(house, 3 * MINUTE) == []
    assert not house.heats()


async def test_a_room_that_does_not_ask_lifts_nothing(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    quiet(rig, "bath", current_temperature=3.0, temperature=20.0)
    assert await lifted_by(house, 3 * MINUTE) == []


async def test_a_room_switched_off_in_vt_lifts_nothing_however_cold(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    rig.zones.set("bath", state="off", hvac_action="off", current_temperature=3.0)
    assert await lifted_by(house, 3 * MINUTE) == []
    assert not house.heats()


async def test_a_room_whose_own_valve_is_surely_shut_lifts_nothing(rig: Rig) -> None:
    """Heating with too little flow would not help it: its valve at 0 %, another's at 10 %."""
    house = await lifted_house(rig, show_bath=False, opening=0)
    rig.zones.set_valve("living", 10)
    assert await lifted_by(house, 3 * MINUTE) == []
    assert not house.heats()


async def test_a_room_on_the_list_of_rooms_that_keep_the_limits_lifts_nothing(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False, **{FROST_KEPT: [BATH]})
    assert await lifted_by(house, 3 * MINUTE) == []
    assert not house.heats()


@pytest.mark.parametrize(
    "stored", ["climate.fake_bath", 7, True, {BATH: True}, [None, 7, ""], [["x"]], math.nan]
)
async def test_a_list_of_exceptions_that_cannot_be_used_never_takes_the_lifting_away(
    rig: Rig, stored: Any
) -> None:
    """The limit is not put out of use, nor the lifting by a stored list that is garbage."""
    house = await lifted_house(rig, show_bath=False, **{FROST_KEPT: stored})
    assert await lifted_by(house, 3 * MINUTE) == [BATH]


async def test_with_the_limit_off_nothing_is_told_as_lifted(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False, guard=False)
    await house.run(3 * MINUTE)
    assert house.told(ATTRIBUTE) in ([], None)
    assert house.heats()  # the limit holds nothing, lifted or not


async def test_with_control_switched_off_the_sensor_holds_nothing_and_never_crashes(
    rig: Rig,
) -> None:
    """Switched off from the start, control holds nothing, so nothing is lifted: the attribute is
    an empty list (W68.7), not null and not a room, whatever is cold."""
    house = await lifted_house(rig, show_bath=False, on=False)
    await house.run(3 * MINUTE)
    assert house.told(ATTRIBUTE) == []
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.limits_lifted_by == ()
    assert not house.lit()


async def test_a_room_that_would_lift_the_limits_is_told_nowhere_while_control_is_off(
    rig: Rig,
) -> None:
    """W68.7: a cold room lifts the limits and the boiler heats; control is switched off: nothing
    holds, so nothing is lifted — the sensor's attribute, the unit's property, the diagnostics'
    field and the assistants' tool all say none, and nothing is written. Switched on again, the
    room lifts them again, in each."""
    house = await lifted_house(rig, show_bath=False)
    assert await lifted_by(house) == [BATH]
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control.limits_lifted_by == (BATH,)
    assert await house.heats_within(10 * MINUTE) is not None
    await rig.switch(False)
    await house.run(3 * MINUTE)
    sent = house.mark()
    await house.run(3 * MINUTE)
    assert house.mark() == sent
    assert house.told(ATTRIBUTE) == []
    assert control.limits_lifted_by == ()
    assert guard_of(await dumped(rig))["state"]["limits_lifted_by"] == []
    found = await tool_guard(rig)
    assert (found["limits_lifted_by"], found["limits_lifted_by_count"]) == ([], 0)
    await rig.switch(True)
    await house.run(2 * MINUTE)
    assert house.told(ATTRIBUTE) == [BATH]
    assert control.limits_lifted_by == (BATH,)
    [room] = guard_of(await dumped(rig))["state"]["limits_lifted_by"]
    assert room.startswith("entity_")
    assert (await tool_guard(rig))["limits_lifted_by_count"] == 1


@pytest.mark.parametrize("cold", [3.0, 6.9])
async def test_a_room_that_lifts_is_told_empty_at_once_when_control_is_switched_off(
    rig: Rig, cold: float
) -> None:
    """Not a step later: the first step after the switch already tells none, and the sensor is
    off, not unavailable."""
    house = await lifted_house(rig, show_bath=False, cold=cold)
    assert await lifted_by(house) == [BATH]
    await rig.switch(False)
    await house.run(10)
    assert house.told(ATTRIBUTE) == []
    assert house.held().state == "off"


async def test_the_attribute_holds_entity_ids_never_names(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=True)
    told = await lifted_by(house)
    assert told == [BATH]
    assert all(isinstance(room, str) and room.startswith("climate.") for room in told)
    json.dumps(house.held().attributes[ATTRIBUTE], allow_nan=False)


async def test_two_rooms_that_lift_are_both_told_sorted(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    valve_room(rig, "cellar", 20)
    asking(rig, "cellar", 1.0, current_temperature=2.0, temperature=20.0)
    assert await lifted_by(house, 3 * MINUTE) == sorted([BATH, "climate.fake_cellar"])
    cold(rig, 12.0)
    assert await lifted_by(house, 2 * MINUTE) == ["climate.fake_cellar"]


# --- the boiler goes back to the limits at 9 degrees, a burn is not cut at once -------------------


async def test_at_nine_degrees_the_limits_are_back_and_the_boiler_stops_after_the_wait(
    rig: Rig,
) -> None:
    house = await lifted_house(rig, show_bath=False)
    assert await house.heats_within(10 * MINUTE) is not None
    cold(rig, 9.0)
    await house.run(MINUTE)
    assert house.told(ATTRIBUTE) == []
    assert await house.off_within(10 * MINUTE) is not None  # the sum 10 is below the stop sum


# --- the reasons and the journal -----------------------------------------------------------------


async def test_no_new_reason_code_comes_of_it(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    steps = await house.run(10 * MINUTE)
    codes = {code for step in steps for code in step.reasons}
    codes |= {step.call for step in steps if step.call}
    for code in codes:
        for word in ("lift", "frost", "freez", "near"):
            assert word not in code, code
    assert kinds_told(rig) == []


# --- the diagnostics -----------------------------------------------------------------------------


def nothing_of_the_bathroom(result: dict[str, Any]) -> None:
    text = json.dumps(result)
    for needle in ("fake_bath", "fake bath", "switch.fake"):
        assert needle not in text, needle


async def test_the_diagnostics_tell_who_lifts_the_limits_redacted(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=False)
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    state = guard_of(result)["state"]
    [room] = state["limits_lifted_by"]
    assert room.startswith("entity_")
    assert state["near_freezing"] == [room]  # the same room under the same name
    assert state["status"] in ("free", "opening")
    assert list(state["small_rooms"]) == []
    assert state["all_pct"] is None
    nothing_of_the_bathroom(result)


@pytest.mark.parametrize(
    "garbage",
    ["climate.fake_bath", 7, math.nan, {"climate.fake_bath": True}, [None, 7, "climate.fake_bath"]],
    ids=repr,
)
async def test_a_stored_exception_list_that_cannot_be_used_leaves_the_file_whole_and_redacted(
    rig: Rig, garbage: Any
) -> None:
    house = await lifted_house(rig, show_bath=False, **{FROST_KEPT: garbage})
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    assert guard_of(result)["problem"] is None
    nothing_of_the_bathroom(result)


async def test_a_room_that_is_gone_is_redacted_everywhere_in_the_two_lists(rig: Rig) -> None:
    """Missing: no state and no registry entry any more; the stored options still name it."""
    from .room_limits_support import remove_room

    house = await lifted_house(rig, show_bath=False, **{FROST_KEPT: [BATH]})
    await house.run(MINUTE)
    await remove_room(rig, "bath")
    await house.run(5 * MINUTE)
    result = await dumped(rig)
    nothing_of_the_bathroom(result)
    assert guard_of(result)["state"]["limits_lifted_by"] == []


# --- W68: not known is told as not known, never as "none" -----------------------------------------


async def lit_through_the_lift(rig: Rig) -> House:
    """A cold room lifts the limits and the boiler heats: a burn that goes on through the lift."""
    house = await lifted_house(rig, show_bath=False)
    assert await lifted_by(house) == [BATH]
    assert await house.heats_within(10 * MINUTE) is not None
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.limits_lifted_by == (BATH,)
    return house


async def told_everywhere(rig: Rig) -> tuple[Any, Any, Any, Any]:
    """The unit's property, the diagnostics' list, the tool's list and its count."""
    assert rig.entry is not None
    state = guard_of(await dumped(rig))["state"]
    found = await tool_guard(rig)
    return (
        rig.entry.runtime_data.control.limits_lifted_by,
        "no state" if state is None else state["limits_lifted_by"],
        found["limits_lifted_by"],
        found["limits_lifted_by_count"],
    )


async def test_the_rooms_that_lift_are_not_known_while_control_waits_for_the_boiler_link(
    rig: Rig,
) -> None:
    """The boiler's data go stale while the burn goes on through the lift: the last command
    stands, nothing is written, and nobody is told "none" — the unit, the diagnostics and the
    assistants' tool say not known. The list is back once the link is."""
    house = await lit_through_the_lift(rig)
    rig.flow = None
    rig.live()
    await house.run(3 * MINUTE)
    assert house.control_state().state == "waiting_data"
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.status.held_known is False
    assert await told_everywhere(rig) == (None, None, None, None)
    assert house.held().state == "unavailable"  # the sensor knows nothing, and tells no list
    assert ATTRIBUTE not in house.held().attributes
    sent = house.mark()
    await house.run(MINUTE)
    assert house.mark() == sent  # what stands is left as it is: nothing is written
    assert await told_everywhere(rig) == (None, None, None, None)
    rig.flow = 35.0  # the link is back
    await house.run(2 * MINUTE)
    assert house.control_state().state != "waiting_data"
    control_told, diagnostics_told, tool_told, tool_count = await told_everywhere(rig)
    assert control_told == (BATH,)
    assert len(diagnostics_told) == 1
    assert diagnostics_told[0].startswith("entity_")
    assert (tool_told, tool_count) == ([], 1)  # the room is not exposed: counted, never named
    assert house.told(ATTRIBUTE) == [BATH]


async def test_the_list_is_back_at_once_when_the_boiler_link_is_back_within_the_wait(
    rig: Rig,
) -> None:
    house = await lit_through_the_lift(rig)
    rig.flow = None
    rig.live()
    await house.run(90)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.limits_lifted_by is None
    rig.flow = 35.0
    await house.run(30)
    assert rig.entry.runtime_data.control.limits_lifted_by == (BATH,)
    assert house.heats()


async def test_a_wait_for_data_with_nothing_lifted_is_not_known_either_never_empty(
    rig: Rig,
) -> None:
    """Not known is not "none", also where no room is near freezing: a warm house."""
    house = await lifted_house(rig, show_bath=False, cold=12.0)
    assert await lifted_by(house, 3 * MINUTE) == []
    rig.flow = None
    rig.live()
    await house.run(3 * MINUTE)
    assert house.control_state().state == "waiting_data"
    assert await told_everywhere(rig) == (None, None, None, None)
    rig.flow = 35.0
    await house.run(2 * MINUTE)
    assert await told_everywhere(rig) == ((), [], [], 0)


async def test_the_rooms_that_lift_are_not_known_after_a_failed_step_and_back_when_one_works(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    house = await lit_through_the_lift(rig)
    house.allow_error = True
    original = break_control(monkeypatch)
    await house.run(30)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert "control_error" in house.control_state().attributes["blockers"]
    assert control.limits_lifted_by is None
    state = guard_of(await dumped(rig))["state"]
    assert state is None  # the guard is not known after a failed step: no field, no "none"
    found = await tool_guard(rig)
    assert (found["limits_lifted_by"], found["limits_lifted_by_count"]) == (None, None)
    await house.run(5 * MINUTE)
    assert control.limits_lifted_by is None  # still, as long as the step fails
    monkeypatch.setattr(control_module, "loop_step", original)
    await house.run(MINUTE)
    # A step works again, known once more; the error still holds control, which holds nothing
    # (handed back until switched), so nothing is lifted: none, no longer not known.
    assert control.limits_lifted_by == ()
    await rig.switch(False)
    await house.run(MINUTE)
    assert control.limits_lifted_by == ()
    await rig.switch(True)
    await house.run(3 * MINUTE)
    assert "control_error" not in house.control_state().attributes["blockers"]
    assert control.limits_lifted_by == (BATH,)
    assert (await tool_guard(rig))["limits_lifted_by_count"] == 1


async def test_the_rooms_that_lift_are_not_known_before_control_has_made_its_first_step(
    rig: Rig,
) -> None:
    """Control waiting for its first data is no "none" either: the unit, at the start."""
    rig.flow = None
    rig.live()
    await start(rig)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control.limits_lifted_by is None
    assert control.limits_lifted_by != ()


async def test_control_switched_off_still_tells_none_and_not_not_known(rig: Rig) -> None:
    """The counterpart: off is a known state, the limits hold nothing and nothing is lifted."""
    house = await lit_through_the_lift(rig)
    await rig.switch(False)
    await house.run(3 * MINUTE)
    assert await told_everywhere(rig) == ((), [], [], 0)


async def test_a_wait_for_data_leaves_the_boiler_as_the_last_command_left_it(rig: Rig) -> None:
    """At control's level: the stale link changes what is told, never what is written."""
    house = await lit_through_the_lift(rig)
    lit_before = house.heats()
    sent = house.mark()
    rig.flow = None
    rig.live()
    await house.run(4 * MINUTE)
    assert house.control_state().state == "waiting_data"
    assert house.heats() == lit_before
    assert house.mark() == sent
