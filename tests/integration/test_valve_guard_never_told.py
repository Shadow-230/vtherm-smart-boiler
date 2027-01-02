"""W61.13 (``plan-w61-enough-flow.md``; the fixes after the critique of the settings, the entities
and the alarm, ``research/2026-12-31-plan-w61/fixes-2-settings-told.md``, point 6): the lock of a
room that never tells its opening.

Where the lock names no valve, no relay and no circuit that cannot be read — only rooms VT has
started and names no valve or relay for, plain heads — the repair has words of its own, with and
without frost: these rooms never tell how far their valves are open, so alone they get no heat
while the limit is on. The same issue, the same button. Beside a valve that cannot be read, or a
circuit's way, or a room VT has not started, the ordinary words.

Written from the plan and the fixes' list, not from the code. The rig is the control tests'.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir

from .test_control import FakeRelay, Rig, relay, rig  # noqa: F401
from .test_control_resume import confirm_repair
from .valve_guard_house import (
    LOCK_ISSUE,
    MINUTE,
    PATHS,
    House,
    asking,
    lose,
    open_house,
    plain_room,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
HOUR = 60 * MINUTE
NEVER, NEVER_FROST = "valves_never_told", "valves_never_told_frost"
DEAD, DEAD_FROST = "valves_not_known", "valves_not_known_frost"


def cold_head(rig: Rig, temperature: float) -> None:
    """The plain head's room heats, its thermometer at ``temperature`` (a target of 20 °C); VT
    tells no share of it."""
    rig.zones.set(
        "living",
        hvac_action="heating",
        on_percent=None,
        current_temperature=temperature,
        temperature=20.0,
    )


async def told(house: House, key: str) -> ir.IssueEntry:
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    assert found.translation_key == key
    return found


@both_paths
async def test_plain_heads_alone_get_the_repair_of_rooms_that_never_tell(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A room on a plain head calls and the limit holds it: the lock is told after two minutes
    with its own words — the rooms, the sum and the start sum, no valve, no circuit — and still
    an error that can be fixed."""
    plain_room(rig, "living")
    house = await open_house(rig, path, relay, settle=True)
    assert house.alarm().state == "on"
    assert house.alarm().attributes["valves"] == []
    assert house.alarm().attributes["circuits"] == []
    found = await told(house, NEVER)
    assert found.severity is ir.IssueSeverity.ERROR
    assert found.is_fixable
    shown = found.translation_placeholders or {}
    assert "living" in shown["rooms"]
    assert (shown["sum"], shown["limit"]) == ("0", "50")
    assert shown.get("valves") in (None, "", "—")  # no valve to name
    assert shown.get("circuits") in (None, "", "—")
    assert not house.lit()


@both_paths
async def test_two_plain_heads_are_both_named(rig: Rig, relay: FakeRelay, path: str) -> None:
    plain_room(rig, "living")
    plain_room(rig, "bath")
    house = await open_house(rig, path, relay, settle=True)
    found = await told(house, NEVER)
    rooms = (found.translation_placeholders or {})["rooms"]
    assert "living" in rooms
    assert "bath" in rooms


@both_paths
async def test_near_freezing_a_plain_head_has_the_frost_words_of_rooms_that_never_tell(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A plain head's room at 4 °C over two hours, on the list that keeps the limits near freezing
    (W67: otherwise it lifts them): the frost words of the same repair; warm again, the ordinary
    ones; the lock's event told once."""
    plain_room(rig, "living")
    house = await open_house(
        rig, path, relay, settle=True, valve_guard_frost_kept=[rig.zones.entities["living"]]
    )
    await told(house, NEVER)
    rig.outdoor = -10.0
    rig.live()
    cold_head(rig, 4.0)
    await house.run(2 * HOUR, step=30)
    found = await told(house, NEVER_FROST)
    assert found.is_fixable
    assert found.severity is ir.IssueSeverity.ERROR
    cold_head(rig, 12.0)
    await house.run(MINUTE)
    await told(house, NEVER)
    assert house.kinds() == ["start"]


@both_paths
async def test_beside_a_valve_that_cannot_be_read_the_ordinary_words_stay(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A plain head and a room whose valve is dead, both calling: the lock names a valve that
    cannot be read, so it is not only about rooms that never tell — the ordinary repair, which
    says what to check first."""
    plain_room(rig, "living")
    valve_room(rig, "bath", 60)
    house = await open_house(rig, path, relay, settle=True)
    rig.zones.set_helper("on")
    lose(rig, "bath")
    await house.run(5 * MINUTE)
    found = await told(house, DEAD)
    shown = found.translation_placeholders or {}
    assert "bath" in shown["rooms"]
    assert "living" in shown["rooms"]  # the plain head is named too, in the ordinary words
    assert "bath" in shown["valves"]  # the valve that cannot be read, by its name
    assert "living" not in shown["valves"]  # a plain head has no valve to name
    assert not house.heats()  # the burn the open valve began ended in the lock


@both_paths
async def test_beside_a_valve_that_cannot_be_read_in_frost_the_ordinary_frost_words_stay(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """With the cold room on the list that keeps the limits (W67: otherwise it lifts them)."""
    plain_room(rig, "living")
    valve_room(rig, "bath", 60)
    house = await open_house(
        rig, path, relay, settle=True, valve_guard_frost_kept=[rig.zones.entities["bath"]]
    )
    rig.zones.set_helper("on")
    lose(rig, "bath")
    await house.run(5 * MINUTE)
    rig.outdoor = -10.0
    rig.live()
    asking(rig, "bath", 1.0, current_temperature=4.0, temperature=20.0)
    await house.run(2 * HOUR, step=30)
    await told(house, DEAD_FROST)


async def test_a_plain_head_and_a_circuit_whose_way_cannot_be_read_get_the_ordinary_words(
    rig: Rig,
) -> None:
    """The lock names a circuit: not only rooms that never tell."""
    from .valve_guard_house import FLOOR_ASKS, WAY, with_tank

    plain_room(rig, "living", asks=False)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    rig.hass.states.async_set(WAY, "on")
    house = await open_house(rig, circuits=with_tank(own_way=True, own_way_entity=WAY), settle=True)
    rig.hass.states.async_set(WAY, "unavailable")
    await house.run(5 * MINUTE)
    found = await told(house, DEAD)
    assert (found.translation_placeholders or {})["circuits"] == "Tank"


async def test_a_room_vt_has_not_started_alone_is_no_lock_and_no_words_at_all(rig: Rig) -> None:
    """A room whose thermostat VT has not started, with no other room known: nothing can ask for
    heat (no zone is known), so there is no lock, no alarm, no event, no repair and nothing lit."""
    plain_room(rig, "living")
    rig.zones.set("living", is_ready=False, hvac_action="heating", on_percent=None)
    house = await open_house(rig, "water", None, settle=True)
    await house.run(5 * MINUTE)
    assert house.issue(LOCK_ISSUE) is None
    assert house.alarm().state == "off"
    assert house.events == []
    assert not house.lit()


async def test_a_room_vt_has_not_started_is_never_told_as_one_that_never_tells(rig: Rig) -> None:
    """A room whose thermostat VT has not started may have a valve that is dead, for all the
    plugin can tell: beside a known quiet room it counts as asking once the start is over, and
    locks — but it is never put among the rooms that never tell. The ordinary words, the room
    named, no valve, no frost words."""
    valve_room(rig, "bath", 0, asks=False)
    plain_room(rig, "living")
    rig.zones.set("living", "heat", is_ready=None, specific_states=None, on_percent=None)
    rig.zones.set("living", "heat", is_ready=None, specific_states=None, hvac_action=None)
    house = await open_house(rig, "water", None, settle=True)
    await house.run(5 * MINUTE)
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    assert found.translation_key == DEAD
    assert "living" in (found.translation_placeholders or {})["rooms"]
    assert house.kinds() == ["start"]
    assert not house.lit()


async def test_vts_reload_does_not_change_words_once_told(rig: Rig) -> None:
    """Once the lock is told as about rooms that never tell, VT reloading its thermostats (the room
    not started for a while) does not make it the ordinary words."""
    plain_room(rig, "living")
    house = await open_house(rig, "water", None, settle=True)
    await told(house, NEVER)
    rig.zones.set("living", is_ready=False, hvac_action="heating", on_percent=None)
    await house.run(2 * MINUTE)
    found = house.issue(LOCK_ISSUE)
    assert found is None or found.translation_key == NEVER
    rig.zones.set("living", hvac_action="heating", on_percent=None)
    await house.run(2 * MINUTE)
    await told(house, NEVER)


async def test_the_words_follow_the_rooms_as_they_change(rig: Rig) -> None:
    """A second room, with a valve that cannot be read, calls while the plain head's lock stands:
    the words change to the ordinary ones, with no second event; the valve read again, and shut,
    the plain head alone locking, they change back."""
    plain_room(rig, "living")
    house = await open_house(rig, "water", None, settle=True)
    await told(house, NEVER)
    valve_room(rig, "bath", 60)
    rig.zones.set_helper("on")
    lose(rig, "bath")
    await house.run(3 * MINUTE)
    found = await told(house, DEAD)
    assert "bath" in (found.translation_placeholders or {})["valves"]
    lose(rig, "bath", "0")  # read again, and shut: the plain head alone keeps the lock
    await house.run(3 * MINUTE)
    found = await told(house, NEVER)
    shown = found.translation_placeholders or {}
    assert "living" in shown["rooms"]
    assert "bath" not in shown["rooms"]  # it tells its opening now, and is shut
    assert shown["valves"] == "—"
    assert house.kinds() == ["start"]
    assert house.alarm().state == "on"
    assert not house.lit()


@both_paths
async def test_the_button_of_the_new_words_switches_the_limit_off_as_the_old_one_does(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The same issue, the same button: confirmed, the limit is off in the options, the entry
    reloads and the plain head's room gets heat when VT calls."""
    plain_room(rig, "living")
    house = await open_house(rig, path, relay, settle=True)
    found = await told(house, NEVER)
    assert rig.entry is not None
    rig.zones.set_helper("on")
    sent = house.mark()
    done = await confirm_repair(rig.hass, found.issue_id)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.options["control"]["valve_guard"] is False
    await house.run(30)
    assert house.lit(sent)
    assert house.issue(LOCK_ISSUE) is None
