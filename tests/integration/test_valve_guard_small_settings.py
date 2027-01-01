"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, "The form") as W67 moved it
(``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "The form"): what "Control mode"
still says of the rooms too small to heat alone, once their list and its tick have gone to the tab
"Rooms and limits" (the tab's own tests are ``test_room_limits_form.py``).

Written from the plan, not from the code. "Control mode" has neither of W66's two fields and
judges no list; a stored list, and the old tick, stay as they are when it is saved; its note on
rooms that cannot reach the sum leaves out the rooms stored as small; the refusal's words stay in
both flows, in both languages.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from .guard_support import (
    SWITCH,
    WAIT,
    abort_open,
    fields_of,
    guard_text,
    names_room,
    open_mode,
    running,
    try_mode,
)
from .room_limits_support import (
    FROST_KEPT,
    FROST_ROOMS,
    NEVER,
    SMALL_ROOMS,
    house,
    limits_stored,
    try_limits,
)
from .test_control import Rig, rig  # noqa: F401
from .test_valve_guard_settings import (
    TEXTS,
    but_for_the_mode,
    clean_house,
    notes,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OLD_TICK = "valve_guard_small_frost"


async def test_control_mode_shows_neither_of_the_two_fields_though_both_lists_are_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath], FROST_KEPT: [living], OLD_TICK: False})
    form = await open_mode(rig)
    assert SWITCH in fields_of(form)
    assert not {SMALL_ROOMS, FROST_ROOMS, FROST_KEPT, OLD_TICK} & set(fields_of(form))
    abort_open(rig)


async def test_saving_control_mode_leaves_the_stored_lists_and_the_old_tick_where_they_are(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No migration: nothing of W61 or W66 is released. A change of anything else is taken."""
    living, bath = house(rig, monkeypatch)
    keys = {SMALL_ROOMS: [bath], FROST_KEPT: [living], OLD_TICK: False}
    entry = await running(rig, **{SWITCH: True}, **keys)
    before = copy.deepcopy(dict(entry.options["control"]))
    assert (await try_mode(rig)).saved
    assert (await try_mode(rig, **{WAIT: 7})).saved
    for key, value in keys.items():
        assert entry.options["control"][key] == value == before[key]
    assert but_for_the_mode(entry.options)["control"]


@pytest.mark.parametrize(
    "garbage", ["climate.fake_bath", 7, True, {"a": 1}, [None, 7, ""]], ids=repr
)
async def test_a_stored_list_that_cannot_be_used_never_stops_control_mode(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, garbage: Any
) -> None:
    house(rig, monkeypatch)
    await running(rig, **{SWITCH: True, SMALL_ROOMS: garbage, FROST_KEPT: garbage})
    assert (await try_mode(rig, **{WAIT: 7})).saved
    assert limits_stored(rig) == {SMALL_ROOMS: garbage, FROST_KEPT: garbage}


async def test_the_note_on_rooms_that_cannot_reach_the_sum_leaves_the_small_ones_out(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It asks for a lower sum: wrong advice for a room the user marked. Of two rooms that open to
    20 %, the unmarked one alone is named."""
    clean_house(rig, monkeypatch)
    bath = rig.zones.add("bath", hvac_action="idle")
    rig.zones.give_valves("bath", 20, kind="over_climate_valve")
    await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    for room in ("living", "bath"):
        rig.zones.configure(room, max_opening_degrees="20")
    both = await notes(rig)
    bath_name = rig.zones.thermostats["bath"].name
    living = rig.zones.entities["living"]
    living_name = rig.zones.thermostats["living"].name
    assert names_room(both, bath, bath_name)
    assert names_room(both, living, living_name)
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    text = await notes(rig)
    assert text != clean
    assert names_room(text, living, living_name)
    assert not names_room(text, bath, bath_name)


async def test_marking_a_room_brings_no_note_of_its_own(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True, WAIT: 10})
    before = await notes(rig)
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    assert await notes(rig) == before


async def test_unticking_a_room_brings_no_note_of_its_own_and_the_notes_hold_no_temperature(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, _bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True, WAIT: 10})
    form = await open_mode(rig)
    before = guard_text(form)
    abort_open(rig)
    assert (await try_limits(rig, **{FROST_ROOMS: [living]})).saved
    form = await open_mode(rig)
    assert guard_text(form) == before
    # The guard's own notes (the placeholder that holds them) name no temperature; the other
    # placeholders of the step, the cut-off's bounds, do.
    assert "°" not in str(form["description_placeholders"].get("guard_notes", ""))
    abort_open(rig)


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_refusal_has_its_words_at_setup_and_in_the_settings(language: str) -> None:
    texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))
    said = {
        "en": "Leave out at least one room that tells how far its valves are open: otherwise "
        "heating would never start.",
        "pl": "Zostaw poza listą co najmniej jeden pokój, który podaje otwarcie zaworów: inaczej "
        "grzanie nigdy by nie ruszyło.",
    }[language]
    for flow_name in ("options", "config"):
        assert texts[flow_name]["error"][NEVER] == said
