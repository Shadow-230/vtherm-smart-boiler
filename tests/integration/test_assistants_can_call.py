"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "The assistants' tools"):
the Rooms tool tells whether a room can start Versatile Thermostat's central boiler by itself
(``can_call_alone``, ``can_call_alone_from_percent``), as the thresholds tile does; and the status
tool's ``alarm_cannot_come_because`` tells, each alone and none, what keeps the low-flow alarm
from ever coming.

Written from the plan and the tools' table, not from the code. Nothing is written to the boiler or
to VT's thresholds by a tool: they only read. A room not exposed to the assistant is never named.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from .assistants_audit_support import found_in, lifted_house
from .guard_support import asks_decider
from .test_control import Rig, rig, start  # noqa: F401
from .test_llm import answer, expose, exposure
from .test_rooms_cannot_call import PICKED, floor_loop

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def rooms(rig: Rig, *, show: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    """The Rooms tool's answer by room's entity ID, with the rooms of ``show`` exposed."""
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    for zone in show:
        expose(rig.hass, rig.zones.entities[zone])
    found = await answer(rig.hass, "rooms")
    return {room["entity_id"]: room for room in found["rooms"]}


async def test_a_room_that_can_never_reach_vts_thresholds_says_it_cannot_call_alone(
    rig: Rig,
) -> None:
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(60)
    told = await rooms(rig, show=("living", "floor"))
    floor = told[rig.zones.entities["floor"]]
    living = told[rig.zones.entities["living"]]
    assert floor["can_call_alone"] == "never"
    assert living["can_call_alone"] != "never"
    assert isinstance(living["can_call_alone_from_percent"], int | float | None)


async def test_with_the_thresholds_not_picked_the_answer_is_null_never_a_guess(rig: Rig) -> None:
    floor_loop(rig)
    await start(rig)
    await rig.advance(60)
    told = await rooms(rig, show=("living", "floor"))
    for room in told.values():
        # null, or "unknown" (the tile's word for a threshold not picked): never yes or never
        assert room["can_call_alone"] in (None, "unknown")
        assert room["can_call_alone_from_percent"] is None


async def test_a_room_not_exposed_is_never_named_with_its_answer(rig: Rig) -> None:
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(60)
    told = await rooms(rig, show=("living",))
    assert rig.zones.entities["floor"] not in told
    assert "floor" not in str(told)


@pytest.mark.parametrize("value", ["unavailable", "unknown", "nan", "abc", ""])
async def test_thresholds_that_cannot_be_read_never_crash_the_tool(rig: Rig, value: str) -> None:
    """VT's threshold entity unavailable or with garbage: the tool answers, each room with one of
    the tile's words or null, never another value (the plan leaves open whether "never" may be
    told by the device threshold alone)."""
    floor_loop(rig)
    await start(rig, **PICKED)
    rig.hass.states.async_set("number.vt_power", value)
    await rig.advance(60)
    told = await rooms(rig, show=("living", "floor"))
    words = {None, "yes", "from", "above", "never", "only_with_others", "unknown"}
    for room in told.values():
        assert room["can_call_alone"] in words


async def marked_loop(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, *, devices: str = "2", power: str = "800"
) -> None:
    """The floor loop's house with the floor marked as too small to heat alone, the limit on."""
    asks_decider(monkeypatch, True)
    floor_loop(rig)
    rig.hass.states.async_set("number.vt_devices", devices)
    rig.hass.states.async_set("number.vt_power", power, {"unit_of_measurement": "W"})
    await start(
        rig,
        **PICKED,
        valve_guard=True,
        valve_guard_small_rooms=[rig.zones.entities["floor"]],
    )
    await rig.advance(60)


async def test_a_marked_room_calls_only_with_others_whatever_the_thresholds_say(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With VT's device threshold at 1 the floor loop alone would call (answer "yes"), but the
    user marked it as too small to heat alone: it answers "only with others", with no share of its
    demand; the room not marked keeps VT's own answer."""
    await marked_loop(rig, monkeypatch, devices="1", power="0")
    told = await rooms(rig, show=("living", "floor"))
    floor = told[rig.zones.entities["floor"]]
    living = told[rig.zones.entities["living"]]
    assert floor["can_call_alone"] == "only_with_others"
    assert floor["can_call_alone_from_percent"] is None
    assert living["can_call_alone"] != "only_with_others"


async def test_a_marked_room_the_thresholds_cannot_judge_stays_unknown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Thresholds that cannot be read: the mark does not turn "unknown" into an answer."""
    await marked_loop(rig, monkeypatch)
    rig.hass.states.async_set("number.vt_power", "unavailable")
    rig.hass.states.async_set("number.vt_devices", "unavailable")
    await rig.advance(60)
    told = await rooms(rig, show=("floor",))
    assert told[rig.zones.entities["floor"]]["can_call_alone"] == "unknown"


# --- alarm_cannot_come_because -------------------------------------------------------------------


async def because(rig: Rig) -> list[str]:
    [found] = found_in(await answer_status(rig), "alarm_cannot_come_because")
    assert isinstance(found, list)
    return list(found)


async def answer_status(rig: Rig) -> dict[str, Any]:
    return await answer(rig.hass, "boiler_status")


async def test_a_bypass_is_told_alone(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False, bypass=True)
    assert await because(rig) == ["bypass"]


async def test_the_codes_are_each_told_once_and_no_bypass_is_told_without_one(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False)
    told = await because(rig)
    assert "bypass" not in told
    assert len(told) == len(set(told))
    assert set(told) <= {"no_pump_signal", "rooms_never_tell", "no_hot_water_signal"}


@pytest.mark.parametrize("dhw", ["storage", "combi"])
async def test_a_boiler_with_hot_water_and_no_signal_of_it_is_told_so(rig: Rig, dhw: str) -> None:
    await lifted_house(rig, show_bath=False, dhw=dhw, hot_water_signal=False)
    assert "no_hot_water_signal" in await because(rig)


async def test_a_boiler_with_its_hot_water_signal_or_none_to_heat_is_not_told_so(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False, dhw="combi", hot_water_signal=True)
    assert "no_hot_water_signal" not in await because(rig)


async def test_a_boiler_with_no_hot_water_never_names_its_signal(
    rig: Rig,
) -> None:
    await lifted_house(rig, show_bath=False, dhw="none", hot_water_signal=False)
    assert "no_hot_water_signal" not in await because(rig)


# --- the Rooms tool where nothing of the limit can be told ----------------------------------------

NULLS = (
    "too_small_to_heat_alone",
    "limits_ignored_near_freezing",
    "near_freezing",
    "can_call_alone",
    "can_call_alone_from_percent",
)


async def test_with_no_control_set_up_the_rooms_tell_no_limit_at_all(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await lifted_house(rig, show_bath=True)
    assert rig.entry is not None
    monkeypatch.setattr(rig.entry.runtime_data, "control", None)
    told = await rooms(rig, show=("bath",))
    room = told[rig.zones.entities["bath"]]
    # the thresholds are not picked here: the tile says "unknown" or nothing, never an answer
    assert {key: room[key] for key in NULLS if not key.startswith("can_call")} == dict.fromkeys(
        [key for key in NULLS if not key.startswith("can_call")]
    )
    assert room["can_call_alone"] in (None, "unknown")
    assert room["can_call_alone_from_percent"] is None


async def test_with_control_only_handing_back_the_rooms_tell_no_limit_at_all(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await lifted_house(rig, show_bath=True)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control is not None
    monkeypatch.setattr(control, "hand_back_only", True)
    told = await rooms(rig, show=("bath",))
    room = told[rig.zones.entities["bath"]]
    assert {key: room[key] for key in NULLS if key not in ("can_call_alone",)} == dict.fromkeys(
        [key for key in NULLS if key != "can_call_alone"]
    )


async def test_a_look_at_the_thresholds_that_fails_leaves_the_rooms_told_and_the_answer_null(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler import llm as plugin_llm

    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(60)

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("the thresholds could not be read")

    monkeypatch.setattr(plugin_llm, "zones_call_view", broken)
    told = await rooms(rig, show=("living", "floor"))
    assert set(told) == {rig.zones.entities["living"], rig.zones.entities["floor"]}
    for room in told.values():
        assert room["can_call_alone"] is None
        assert room["can_call_alone_from_percent"] is None


@pytest.mark.parametrize("domain", ["vtherm_zone_boiler_demand", "vtherm_fine_grained_demand"])
async def test_with_zone_boiler_demand_set_up_no_room_says_whether_it_can_call_alone(
    rig: Rig, domain: str
) -> None:
    """Zone Boiler Demand decides which room calls: the tool never guesses for it."""
    from pytest_homeassistant.common import MockConfigEntry

    floor_loop(rig)
    await start(rig, **PICKED)
    MockConfigEntry(domain=domain).add_to_hass(rig.hass)
    await rig.advance(600, step=300)
    told = await rooms(rig, show=("living", "floor"))
    assert told
    for room in told.values():
        assert room["can_call_alone"] is None
        assert room["can_call_alone_from_percent"] is None


async def test_a_room_that_never_tells_an_opening_is_told_only_while_vt_holds_it(
    rig: Rig,
) -> None:
    """A room on a plain head tells no opening: "rooms_never_tell" while VT holds its thermostat;
    once VT has stopped it — disabled, its climate still in the registry — and another room is
    held, it is not; handed over again, it is."""
    from .valve_guard_house import open_house, plain_room, valve_room

    valve_room(rig, "living", 40)
    plain_room(rig, "head")
    await open_house(rig, "water", None)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert "rooms_never_tell" in await because(rig)
    rig.zones.stop("head")
    assert "rooms_never_tell" not in await because(rig)
    await rig.advance(60)
    assert "rooms_never_tell" not in await because(rig)
    rig.zones.hand("head")
    assert "rooms_never_tell" in await because(rig)


async def test_with_no_pump_signal_mapped_it_is_told(rig: Rig) -> None:
    """The house of these tests maps no pump or central-heating-active signal: that is the
    reason the low-flow alarm cannot come, and it is named."""
    await lifted_house(rig, show_bath=False)
    assert "no_pump_signal" in await because(rig)
