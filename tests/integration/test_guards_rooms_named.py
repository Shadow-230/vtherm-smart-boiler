"""W68 guard: the rooms in the assistants' tools' answers — a room exposed to the assistant is never
told by its entity ID alone (its name is beside it), and a room that is not exposed is nowhere,
nor its valves and relays, by ID or by name, in any nesting, in any of the tools.

Four settings that list rooms once gave entity IDs without names (``value_names``, and
``before_names`` and ``after_names`` in the journal are the names beside them): the tools' tests
had each looked at the fields they knew. Here every answer of every tool the plugin offers is
walked whole (``guards_support.ask_tools``), so a tool, a field or a journal kind added later is
covered without a change to this file. The houses have every place that can name a room switched
on: the limit of open valves with a small room, rooms that lift it near freezing, valves held and
valves that cannot be read, the least pause, every list of rooms of the settings, a journal with an
entry of every kind and a save that changed each list, and repairs of the rooms.

Written from the plan and the interfaces, not from the code.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from .guards_support import (
    JADE,
    ONYX,
    QUARTZ,
    Rich,
    ask_tools,
    lose_valves,
    rich_house,
    strings,
)
from .test_control import Rig, rig  # noqa: F401
from .test_llm import expose

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ALL_EXPOSED: dict[str, Any] = {}
HIDDEN_HOUSES = [
    pytest.param({"hidden": (QUARTZ,)}, id="a_room_on_a_valve_hidden"),
    pytest.param(
        {"hidden": (QUARTZ,), "hold_hidden": True}, id="the_held_valve_is_the_hidden_ones"
    ),
    pytest.param({"hidden": (ONYX,)}, id="a_room_on_a_relay_hidden"),
    pytest.param({"hidden": (QUARTZ, ONYX)}, id="two_rooms_hidden"),
]
HOUSES = [pytest.param(ALL_EXPOSED, id="all_exposed"), *HIDDEN_HOUSES]
# The settings' lists of rooms: the hidden rooms each holds, as the builder's house made them.
LISTS_OF_ROOMS = {
    "control.valve_guard_small_rooms": {ONYX},
    "control.valve_guard_frost_kept": set(),
    "circuits.1.outside_boiler": {ONYX},
    "circuits.1.underfloor": {ONYX},
    "circuits.1.convectors": {QUARTZ},
}


async def told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, **house: Any
) -> tuple[Rich, dict[str, dict[str, Any]]]:
    """The house, its valves that cannot be read let to show, and every tool's answer."""
    rich = await rich_house(rig, monkeypatch, **house)
    await lose_valves(rig, rich)
    return rich, await ask_tools(rig)


# --- a room not exposed appears nowhere ---------------------------------------------------------


@pytest.mark.parametrize("house", HIDDEN_HOUSES)
async def test_a_room_that_is_not_exposed_is_in_no_answer_by_id_or_name(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, house: dict[str, Any]
) -> None:
    rich, answers = await told(rig, monkeypatch, **house)
    words = rich.hidden_words()
    assert words
    for tool, answer in answers.items():
        for text in strings(answer):
            for word in words:
                assert word not in text.lower(), (tool, word, text)


@pytest.mark.parametrize("house", HIDDEN_HOUSES)
async def test_the_houses_reach_every_place_a_hidden_room_could_be_told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, house: dict[str, Any]
) -> None:
    """The guard is no empty one: the hidden room is there — in each list of rooms of the settings,
    counted where the status tool counts, in the journal's hold and save — and not named."""
    rich, answers = await told(rig, monkeypatch, **house)
    hidden = set(rich.hidden)
    settings = {
        row["field"]: row for group in answers["settings"]["groups"] for row in group["settings"]
    }
    for field_name, rooms in LISTS_OF_ROOMS.items():
        row = settings[field_name]
        assert row["value_names"].count(None) == len(rooms & hidden), field_name
        assert len(row["value"]) == len(row["value_names"]), field_name
    guard = answers["boiler_status"]["control"]["valve_guard"]
    # The bathroom is cold and lifts the limits, and its valve is lost; so is the hidden valve
    # room's, and it lifts them too unless its valve is the one held (then it is not cold).
    lifting_hidden = int(QUARTZ in hidden and not house.get("hold_hidden", False))
    lost_hidden = int(QUARTZ in hidden)
    assert guard["limits_lifted_by_count"] == 1 + lifting_hidden
    assert len(guard["limits_lifted_by"]) == 1
    assert guard["not_known_count"] == 1 + lost_hidden
    assert len(guard["not_known"]) == 1
    entries = answers["journal"]["entries"]
    holds = [entry for entry in entries if entry["kind"] == "valve_hold"]
    assert any("subject" not in hold for hold in holds)  # a hidden room's hold: told, not named
    saves = [entry for entry in entries if entry.get("changes")]
    assert saves
    for save in saves:
        for change in save["changes"]:
            if "before_names" in change:
                assert len(change["before"]) == len(change["before_names"])
                assert len(change["after"]) == len(change["after_names"])


# --- a room exposed is told with its name -------------------------------------------------------


def names_beside(holder: dict[str, Any], key: str, index: int | None, name: str) -> bool:
    """Whether the room's name stands beside the ID at ``holder[key]`` (at ``index`` where that is a
    list): as a text of the same mapping, or at the same place of a list beside it."""
    for other, value in holder.items():
        if other == key and index is None:
            continue
        if value == name or (isinstance(value, str) and name in value and other != key):
            return True
        if (
            isinstance(value, list)
            and other != key
            and index is not None
            and index < len(value)
            and value[index] == name
        ):
            return True
    return False


def ids_without_names(node: Any, rooms: dict[str, str], path: str) -> tuple[list[str], int]:
    """The places where a room's ID stands with no name beside it, and how many IDs were seen."""
    bad: list[str] = []
    seen = 0
    if isinstance(node, dict):
        for key, child in node.items():
            here = f"{path}.{key}"
            if isinstance(child, str):
                for entity, name in rooms.items():
                    if entity in child:
                        seen += 1
                        if not names_beside(node, key, None, name):
                            bad.append(f"{here}: {child}")
            elif isinstance(child, list):
                for index, item in enumerate(child):
                    if isinstance(item, str):
                        for entity, name in rooms.items():
                            if entity in item:
                                seen += 1
                                if not names_beside(node, key, index, name):
                                    bad.append(f"{here}[{index}]: {item}")
                    else:
                        found, count = ids_without_names(item, rooms, f"{here}[{index}]")
                        bad += found
                        seen += count
            else:
                found, count = ids_without_names(child, rooms, here)
                bad += found
                seen += count
    elif isinstance(node, list):
        for index, item in enumerate(node):
            found, count = ids_without_names(item, rooms, f"{path}[{index}]")
            bad += found
            seen += count
    return bad, seen


@pytest.mark.parametrize("house", HOUSES)
async def test_a_room_that_is_exposed_is_never_told_by_its_id_alone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, house: dict[str, Any]
) -> None:
    rich, answers = await told(rig, monkeypatch, **house)
    names = {
        entity: rig.zones.thermostats[room].name for room, entity in rich.shown_rooms().items()
    }
    bad: list[str] = []
    seen = 0
    for tool, answer in answers.items():
        found, count = ids_without_names(answer, names, tool)
        bad += found
        seen += count
    assert seen > 10, "the walk found hardly any room's ID: the guard would guard nothing"
    assert not bad, "a room's ID with no name beside it:\n" + "\n".join(bad)


def test_the_walk_finds_an_id_without_its_name() -> None:
    """The guard's own check: an ID alone is found, an ID with its name beside it is not."""
    rooms = {"climate.fake_bath": "fake bath"}
    alone = {"settings": [{"value": ["climate.fake_bath", "set, not exposed"], "value_names": []}]}
    assert ids_without_names(alone, rooms, "t")[0] == ["t.settings[0].value[0]: climate.fake_bath"]
    named = {"value": ["climate.fake_bath", "x"], "value_names": ["fake bath", None]}
    assert ids_without_names(named, rooms, "t") == ([], 1)
    shifted = {"value": ["x", "climate.fake_bath"], "value_names": ["fake bath", None]}
    assert ids_without_names(shifted, rooms, "t")[0] != []
    beside = {"room": "climate.fake_bath", "room_name": "fake bath"}
    assert ids_without_names(beside, rooms, "t") == ([], 1)
    assert ids_without_names({"room": "climate.fake_bath"}, rooms, "t")[0] != []


# --- a room under a parent that is not exposed --------------------------------------------------

# A room is named everywhere by its parent's name; where that parent is not exposed to the
# assistant asking and the room is, the room is told by its own thermostat's name.
UNDER_A_HIDDEN_PARENT = [
    pytest.param(("living",), id="the_held_valve_room"),
    pytest.param(("bath",), id="the_cold_room_with_the_lost_valve"),
    pytest.param(("living", "bath"), id="two_rooms_under_one_parent"),
    pytest.param(("living", "study", "bath", "attic"), id="every_room_under_it"),
]


@pytest.mark.parametrize("children", UNDER_A_HIDDEN_PARENT)
async def test_a_parent_that_is_not_exposed_is_in_no_answer_and_its_rooms_are_named_by_their_own(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, children: tuple[str, ...]
) -> None:
    rich, answers = await told(rig, monkeypatch, parent_over=children)
    assert rich.parent is not None
    words = rich.hidden_words()
    assert JADE in words
    for tool, answer in answers.items():
        for text in strings(answer):
            for word in words:
                assert word not in text.lower(), (tool, word, text)
    # The rooms are told, each by its own thermostat's name and never without it beside its ID.
    names = {
        entity: rig.zones.thermostats[room].name for room, entity in rich.shown_rooms().items()
    }
    assert set(names) >= {rich.rooms[room] for room in children}
    bad: list[str] = []
    seen = 0
    for tool, answer in answers.items():
        found, count = ids_without_names(answer, names, tool)
        bad += found
        seen += count
    assert seen > 10
    assert not bad, "a room's ID with no name beside it:\n" + "\n".join(bad)
    told_words = {text for answer in answers.values() for text in strings(answer)}
    for room in children:
        assert rig.zones.thermostats[room].name in told_words, room
    # The places that name a room are reached: the rooms' tool says so by name, the held valve of
    # the living room and the settings' list of its emitters by the room's own name too.
    rows = {row["entity_id"]: row for row in answers["rooms"]["rooms"]}
    assert rich.parent not in rows
    for room in children:
        assert rows[rich.rooms[room]]["room"] == rig.zones.thermostats[room].name
    held = answers["boiler_status"]["control"]["valve_guard"]
    assert held["limits_lifted_by"]
    assert set(held["limits_lifted_by"]) <= {
        rig.zones.thermostats[room].name for room in rich.rooms
    }


async def test_a_parent_that_is_exposed_names_its_rooms_as_before(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The parent's name stands for a room under it wherever the parent is exposed too; the room's
    own name is told in its own thermostat's row only."""
    rich, hidden_told = await told(rig, monkeypatch, parent_over=("living", "bath"))
    assert rich.parent is not None
    parent_name = rig.zones.thermostats[JADE].name
    convectors = "circuits.1.convectors"

    def names_of(answers: dict[str, dict[str, Any]], field_name: str) -> list[str | None]:
        row = next(
            row
            for group in answers["settings"]["groups"]
            for row in group["settings"]
            if row["field"] == field_name
        )
        return list(row["value_names"])

    assert names_of(hidden_told, convectors) == [rig.zones.thermostats["living"].name]
    expose(rig.hass, rich.parent)
    exposed_told = await ask_tools(rig)
    assert names_of(exposed_told, convectors) == [parent_name]
    assert {row["entity_id"] for row in exposed_told["rooms"]["rooms"]} >= {rich.parent}
    rows = {row["entity_id"]: row for row in exposed_told["rooms"]["rooms"]}
    assert rows[rich.rooms["living"]]["room"] == parent_name
    assert rows[rich.rooms["bath"]]["room"] == parent_name
    assert rows[rich.rooms["living"]]["name"] == rig.zones.thermostats["living"].name
